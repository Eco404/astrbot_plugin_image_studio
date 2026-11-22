from __future__ import annotations

import asyncio
import copy

import pytest

from astrbot_plugin_image_studio.backend.models import ImageProvider
from astrbot_plugin_image_studio.tests.backend.config.test_model_batches import (
    KINDS,
    SOURCES,
    BatchExecutor,
    provider,
)
from astrbot_plugin_image_studio.tests.backend.providers.test_nai_batches import service


@pytest.mark.parametrize("kind", [*KINDS, "agnes", "novelai_official", "comfyui"])
def test_default_total_count_is_twenty_independent_of_native_batch_and_concurrency(
    kind,
):
    model = provider(kind, native_batch_size=3, max_concurrent_requests=2).models[0]
    assert model.parameters["count"]["max"] == 20
    assert model.native_batch_size == (1 if kind in {"nai_direct", "agnes"} else 3)
    assert model.max_concurrent_requests == 2


@pytest.mark.parametrize("maximum", [4, 16])
@pytest.mark.parametrize("with_description", [False, True])
def test_saved_builtin_count_presets_upgrade_and_keep_parameter_policies(
    maximum, with_description
):
    descriptor = {
        "type": "number" if maximum == 4 else "integer",
        "label": "数量" if maximum == 4 else "生图张数",
        "default": 1,
        "min": 1,
        "max": maximum,
        "step": 1,
        "request_key": "count",
        "webui_visible": False,
        "record_in_history": False,
        "refill_from_history": True,
    }
    if with_description:
        descriptor["description"] = (
            "本次希望生成的总图片数；按模型原生批次上限自动拆分请求，实际返回取决于上游。"
            f"取值范围：[1, {maximum}]。"
        )
    original = copy.deepcopy(descriptor)
    configured = provider(parameters={"count": descriptor})
    updated = configured.models[0].parameters["count"]
    assert updated["max"] == 20
    assert "[1, 20]" in updated["description"]
    for name in ("webui_visible", "record_in_history", "refill_from_history"):
        assert updated[name] == descriptor[name]
    assert descriptor == original
    restored = ImageProvider.from_mapping(configured.public_dict())
    assert restored.models[0].parameters == configured.models[0].parameters


@pytest.mark.parametrize(
    "overrides",
    [
        {"default": 2},
        {"max": 8},
        {"description": "每次最多四张"},
        {"label": "自定义张数"},
        {"step": 2},
        {"modes": ["text2img"]},
        {"mode_overrides": {"img2img": {"max": 2}}},
    ],
)
def test_custom_count_limits_and_mode_overrides_are_preserved(overrides):
    descriptor = {
        "type": "number",
        "label": "数量",
        "default": 1,
        "min": 1,
        "max": 4,
        "step": 1,
        "request_key": "count",
        **overrides,
    }
    model = provider(parameters={"count": descriptor}).models[0]
    assert model.parameters["count"]["max"] == descriptor["max"]
    if "mode_overrides" in descriptor:
        assert model.for_mode("img2img").parameters["count"]["max"] == 2


@pytest.mark.parametrize(
    "label,description",
    [
        (
            "生图张数",
            "本次批次生成的图片数量；每张图片独立请求和计费。取值范围：[1, 16]。",
        ),
        (
            "生图张数",
            "本次生成的总图片数量，插件根据模型单次请求图片上限自动分批。取值范围：[1, 16]。",
        ),
        (
            "生图张数",
            "本次目标总张数，按工作流单次出图张数安排执行轮次。每轮只保留计划张数，超出截断，不足不补。",
        ),
        (
            "本次总张数",
            "本次期望获取的总图片数；按每轮出图张数安排固定轮次，超量截断，不足时不自动补齐，不修改工作流节点参数。",
        ),
    ],
)
def test_saved_page_and_workflow_count_presets_upgrade(label, description):
    model = provider(
        parameters={
            "count": {
                "type": "integer",
                "label": label,
                "description": description,
                "default": 1,
                "min": 1,
                "max": 16,
                "step": 1,
                "request_key": "count",
            }
        }
    ).models[0]
    assert model.parameters["count"]["max"] == 20
    assert "[1, 16]" not in model.parameters["count"]["description"]


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("source", SOURCES)
@pytest.mark.parametrize("requested", [20, 21])
def test_twenty_images_are_queued_in_native_batches_with_shared_concurrency(
    kind, source, requested
):
    async def run():
        executor = BatchExecutor()
        configured = provider(kind, native_batch_size=4, limit=2)
        subject = service([configured], executor=executor)
        result = await subject.generate(
            mode="text2img",
            provider_id="studio",
            model_ref="studio:paint",
            prompt="A lake in the mountains",
            count=requested,
            source=source,
        )
        assert result.request.count == len(result.images) == 20
        expected = [1] * 20 if kind == "nai_direct" else [4] * 5
        assert [request.count for _, request in executor.calls] == expected
        assert executor.peak["studio"] <= 2
        assert len(subject.store.history) == 1

    asyncio.run(run())
