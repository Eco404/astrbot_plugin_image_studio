"""Reusable WebUI references remain separate from durable history retention."""

from __future__ import annotations

import asyncio
import time
from dataclasses import replace

import pytest

from astrbot_plugin_image_studio.backend.config import HistorySettings, RuntimeSettings
from astrbot_plugin_image_studio.backend.gallery.store import GenerationStore
from astrbot_plugin_image_studio.backend.generation.service import (
    ImageGenerationService,
)
from astrbot_plugin_image_studio.backend.models import ImageProvider
from astrbot_plugin_image_studio.backend.providers.executor import ProviderError
from astrbot_plugin_image_studio.tests.support.comfy_runtime import (
    image,
    runtime_fixture,
    workflow,
)


@pytest.mark.parametrize(
    "history,retain", [(True, True), (True, False), (False, False)]
)
@pytest.mark.parametrize("outcome", ["success", "partial", "failure"])
def test_webui_uploaded_references_can_generate_again_then_expire(
    tmp_path, history, retain, outcome
):
    async def run():
        store = GenerationStore(tmp_path)
        await store.initialize()
        raw = image("yellow").data
        calls = []

        class Executor:
            async def generate(self, provider, request):
                calls.append(request)
                if outcome == "partial" and len(calls) == 2:
                    raise ProviderError("one batch failed")
                if outcome == "failure" and len(calls) == 1:
                    raise ProviderError("generation failed")
                return (image("blue"),)

        provider = ImageProvider.from_mapping(
            {
                "id": "local",
                "kind": "openai_images",
                "models": [{"id": "image", "supports_img2img": True}],
            }
        )
        settings = RuntimeSettings(
            enable_llm_tool=True,
            providers=(provider,),
            history=HistorySettings(history, 0, 0, retain),
            revision=0,
            default_page_img2img_model_ref="local:image",
        )
        service = ImageGenerationService(
            settings=settings, executor=Executor(), store=store
        )
        try:
            staged = await store.stage_reference(
                filename="input.png", content=raw, mime_type="image/png"
            )
            for attempt in range(2):
                references = await store.load_staged_references([staged["id"]])
                assert references[0].data == raw
                request = service.generate(
                    mode="img2img",
                    provider_id="local",
                    prompt="fixture",
                    source="webui",
                    references=references,
                    count=2 if outcome == "partial" else 1,
                )
                if outcome == "failure" and attempt == 0:
                    with pytest.raises(ProviderError):
                        await request
                    continue
                result = await request
                assert result.images
                assert result.partial == (outcome == "partial" and attempt == 0)
                if history:
                    detail = await store.generation_detail(result.generation_id)
                    assert len(detail["references"]) == (1 if retain else 0)
                else:
                    assert not result.generation_id
            assert all(call.references[0].id == staged["id"] for call in calls)
            assert (await store.load_staged_references([staged["id"]]))[0].data == raw
            await asyncio.to_thread(
                store.maintenance.cleanup_stale_files, time.time() + 24 * 3600 + 1
            )
            with pytest.raises(ValueError, match="参考图已不存在"):
                await store.load_staged_references([staged["id"]])
        finally:
            await store.close()

    asyncio.run(run())


@pytest.mark.parametrize("source", ["command", "llm_tool"])
def test_non_webui_generation_still_discards_one_shot_staging(tmp_path, source):
    async def run():
        store = GenerationStore(tmp_path)
        await store.initialize()

        class Executor:
            async def generate(self, provider, request):
                return (image("blue"),)

        provider = ImageProvider.from_mapping(
            {
                "id": "local",
                "kind": "openai_images",
                "models": [{"id": "image", "supports_img2img": True}],
            }
        )
        settings = RuntimeSettings(
            enable_llm_tool=True,
            providers=(provider,),
            history=HistorySettings(False, 0, 0, False),
            revision=0,
            default_page_img2img_model_ref="local:image",
            default_tool_img2img_model_ref="local:image",
        )
        service = ImageGenerationService(
            settings=settings, executor=Executor(), store=store
        )
        try:
            staged = await store.stage_reference(
                filename="input.png",
                content=image("yellow").data,
                mime_type="image/png",
            )
            references = await store.load_staged_references([staged["id"]])
            await service.generate(
                mode="img2img",
                provider_id="local",
                prompt="fixture",
                source=source,
                references=references,
            )
            with pytest.raises(ValueError, match="参考图已不存在"):
                await store.load_staged_references([staged["id"]])
        finally:
            await store.close()

    asyncio.run(run())


@pytest.mark.parametrize("retain", [True, False])
def test_comfyui_completed_jobs_preserve_uploaded_webui_references(
    tmp_path, monkeypatch, retain
):
    async def run():
        runtime, service, _, client = await runtime_fixture(
            tmp_path, monkeypatch, config=workflow(reference_count=1)
        )
        service.update_settings(
            replace(
                service.settings,
                history=replace(
                    service.settings.history, retain_reference_images=retain
                ),
            )
        )
        try:
            raw = image("yellow").data
            staged = await service.store.stage_reference(
                filename="input.png", content=raw, mime_type="image/png"
            )
            for _ in range(2):
                references = await service.store.load_staged_references([staged["id"]])
                result = await service.generate(
                    mode="img2img",
                    provider_id="comfy",
                    prompt="",
                    source="webui",
                    references=references,
                )
                assert result.images
            uploads = [call for call in client.calls if call[0] == "upload"]
            assert len(uploads) == 2 and all(call[1][0].data == raw for call in uploads)
            assert (await service.store.load_staged_references([staged["id"]]))[
                0
            ].data == raw
        finally:
            await runtime.close()
            await service.store.close()

    asyncio.run(run())
