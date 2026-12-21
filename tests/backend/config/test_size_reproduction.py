"""Saved request sizes round-trip through the current model's controls."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace

import pytest

from astrbot_plugin_image_studio.backend.gallery.store import GenerationStore
from astrbot_plugin_image_studio.backend.generation.service import (
    ImageGenerationService,
)
from astrbot_plugin_image_studio.backend.parameters.exchange import resolve_parameters
from astrbot_plugin_image_studio.backend.models import ImageProvider, ReferenceImage
from astrbot_plugin_image_studio.tests.backend.config.test_parameter_policy import (
    CapturingExecutor,
    policy_provider,
    policy_settings,
    studio_content,
)


@pytest.mark.parametrize("source", ["webui", "llm_tool", "command"])
@pytest.mark.parametrize("mode", ["text2img", "img2img"])
@pytest.mark.parametrize("size", ["1K", "2K", "4K", "1024x1536", None])
def test_generation_size_reproduces_without_schema_changes(
    tmp_path, source, mode, size
):
    descriptor = {
        "type": "select",
        "request_key": "size",
        "default": "1K",
        "choices": ["1K", "2K", "4K", "1024x1536"],
        "nullable": True,
        "mode_overrides": {"img2img": {"default": "2K"}},
    }
    provider = policy_provider({"resolution": descriptor})
    provider = replace(provider, models=(replace(provider.models[0], img2img=True),))

    async def run():
        store = GenerationStore(tmp_path)
        await store.initialize()
        executor = CapturingExecutor()
        service = ImageGenerationService(
            settings=policy_settings(provider), executor=executor, store=store
        )
        result = await service.generate(
            mode=mode,
            provider_id="policy",
            model_ref="policy:paint",
            prompt="test image",
            parameters={"resolution": size},
            source=source,
            references=(
                ReferenceImage("ref", "ref.png", executor.image.data, "image/png"),
            )
            if mode == "img2img"
            else (),
        )
        draft = await service.reproduction_plan(result.generation_id)
        assert draft["parameters"]["resolution"] == size
        assert draft["size"] == size
        assert "size 不符合" not in draft.get("notice", "")

    asyncio.run(run())


@pytest.mark.parametrize("mode", ["text2img", "img2img"])
@pytest.mark.parametrize(
    "model_id,size",
    [
        ("agnes-image-2.0-flash", "1024x768"),
        ("agnes-image-2.1-flash", "2K"),
        ("agnes-image-2.5-flash", "4K"),
    ],
)
def test_agnes_builtin_model_size_roundtrip(tmp_path, mode, model_id, size):
    provider = ImageProvider.from_mapping(
        {
            "id": "agnes",
            "kind": "agnes",
            "base_url": "https://example.test",
            "models": [
                {
                    "id": model_id,
                    "supports_text2img": True,
                    "supports_img2img": True,
                    "max_reference_images": 1,
                }
            ],
        }
    )

    async def run():
        store = GenerationStore(tmp_path)
        await store.initialize()
        executor = CapturingExecutor()
        service = ImageGenerationService(
            settings=policy_settings(provider), executor=executor, store=store
        )
        result = await service.generate(
            mode=mode,
            provider_id="agnes",
            model_ref=f"agnes:{model_id}",
            prompt="test image",
            parameters={"size": size},
            source="llm_tool",
            references=(
                ReferenceImage("ref", "ref.png", executor.image.data, "image/png"),
            )
            if mode == "img2img"
            else (),
        )
        draft = await service.reproduction_plan(result.generation_id)
        assert draft["size"] == size
        assert draft["parameters"]["size"] == size
        assert "size" not in draft["unmapped"]
        assert not any("size 不符合" in warning for warning in draft["warnings"])

    asyncio.run(run())


@pytest.mark.parametrize(
    "saved_size,expected",
    [("2k", "2K"), ("1024x1536", "1024X1536"), ("", None)],
)
def test_saved_wire_size_matches_equivalent_schema_choice(saved_size, expected):
    provider = policy_provider(
        {"size": {"type": "select", "default": None, "choices": ["2K", "1024X1536"]}}
    )
    result = resolve_parameters(
        studio_content(size=saved_size),
        policy_settings(provider),
        for_reproduction=True,
    )
    assert result["draft"]["size"] == expected
    assert result["unmapped"] == {}


def test_empty_unused_size_does_not_create_a_reproduction_warning():
    result = resolve_parameters(
        studio_content(size=""),
        policy_settings(
            policy_provider({"quality": {"type": "text", "default": "high"}})
        ),
        for_reproduction=True,
    )
    assert "size" not in result["unmapped"]
    assert result["warnings"] == []


@pytest.mark.parametrize("choice", [" 2K ", "1024X1536 "])
def test_size_choice_whitespace_removed_on_submission_is_restored(choice):
    provider = policy_provider(
        {"size": {"type": "select", "default": None, "choices": [choice]}}
    )
    result = resolve_parameters(
        studio_content(size=choice.strip().lower()),
        policy_settings(provider),
        for_reproduction=True,
    )
    assert result["draft"]["size"] == choice
    assert result["unmapped"] == {}


def test_different_size_still_reports_incompatibility():
    provider = policy_provider(
        {"size": {"type": "select", "choices": ["1K"], "default": "1K"}}
    )
    result = resolve_parameters(
        studio_content(size="2k"), policy_settings(provider), for_reproduction=True
    )
    assert result["draft"]["size"] == "1K"
    assert result["unmapped"]["size"] == "2k"
    assert any("size 不符合" in warning for warning in result["warnings"])


@pytest.mark.parametrize(
    "width,height,label",
    [
        (832, 1216, "竖图"),
        (1088, 1600, "2K竖图"),
        (1600, 1088, "2K横图"),
        (1344, 1344, "2K方图"),
        (1344, 1984, "4K竖图"),
        (1984, 1344, "4K横图"),
        (1728, 1728, "4K方图"),
    ],
)
def test_nai_imported_dimensions_match_configured_size_labels(width, height, label):
    provider = replace(
        policy_provider(
            {"size": {"type": "select", "choices": ["方图", label], "default": "方图"}}
        ),
        kind="nai_direct",
    )
    content = json.dumps(
        {
            "format": "image_studio",
            "version": 1,
            "generation_engine": "novelai",
            "has_request_snapshot": False,
            "data": {"model_ref": "policy:paint", "mode": "text2img"},
            "metadata": {
                "format": "novelai",
                "normalized": {"width": width, "height": height},
            },
        }
    )
    result = resolve_parameters(
        content, policy_settings(provider), for_reproduction=True
    )
    assert result["draft"]["size"] == label
    assert "size" not in result["unmapped"]
