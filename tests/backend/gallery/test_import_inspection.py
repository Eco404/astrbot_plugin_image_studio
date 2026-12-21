from __future__ import annotations

import asyncio

import httpx
import pytest

from astrbot_plugin_image_studio.tests.backend.gallery.test_gallery_api import (
    PREFIX,
    prepare,
)
from astrbot_plugin_image_studio.tests.fixtures.image_metadata import image_bytes
from astrbot_plugin_image_studio.tests.support.webui_harness import create_app


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("novelai", "novelai"),
        ("novelai-stealth", "novelai"),
        ("comfyui", "comfyui"),
        ("comfyui-webp", "comfyui"),
        ("a1111", "a1111"),
        ("plain", "unknown"),
    ],
)
def test_original_image_inspection_matches_import_without_staging(
    tmp_path, kind, expected
):
    async def run():
        app = await create_app(tmp_path, seed=False)
        plugin = app.state.plugin
        data = image_bytes(kind)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post(
                PREFIX + "imports/inspect-image", files={"file": ("image", data)}
            )
            assert response.status_code == 200, response.text
            inspected = response.json()
            assert inspected["format"] == expected
            assert inspected["normalized"]["file_dimensions"] == {
                "width": 96,
                "height": 128,
            }
            if expected != "unknown":
                assert inspected["normalized"]["prompt"]
                assert inspected["normalized"]["model"]
                assert inspected["normalized"]["seed"] == 1234
            if kind == "novelai-stealth":
                assert (
                    inspected["raw"]["StealthMetadata"]["protocol"] == "stealth_pngcomp"
                )
            assert (await client.get(PREFIX + "gallery/list")).json()["total"] == 0
            assert not list(plugin.store.imports_dir.iterdir())
            assert not plugin._import_api().uploads
            assert not plugin._import_api().groups

            prepared = await prepare(client, "original", data=data)
            uploaded = await client.post(
                PREFIX + prepared["items"][0]["upload_endpoint"],
                files={"file": ("image", data)},
            )
            assert uploaded.status_code == 200, uploaded.text
            committed = await client.post(PREFIX + prepared["commit_endpoint"], json={})
            assert committed.status_code == 200, committed.text
            detail = (
                await client.get(
                    PREFIX + "gallery/detail/" + committed.json()["generation_id"],
                    params={"assets": 0},
                )
            ).json()
            saved = detail["images"][0]["metadata"]
            assert saved == inspected
        await plugin.store.close()

    asyncio.run(run())


def test_inspection_failure_is_an_error_not_an_unknown_format(tmp_path):
    async def run():
        app = await create_app(tmp_path, seed=False)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            missing = await client.post(PREFIX + "imports/inspect-image", json={})
            assert missing.status_code == 400
            broken = await client.post(
                PREFIX + "imports/inspect-image",
                files={"file": ("image.png", b"not an image", "image/png")},
            )
            assert broken.status_code == 400
            assert "format" not in broken.json()
            assert not list(app.state.plugin.store.imports_dir.iterdir())
        await app.state.plugin.store.close()

    asyncio.run(run())
