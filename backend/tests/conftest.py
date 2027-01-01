"""Test helpers that exercise ASGI without Starlette's deprecated TestClient path."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
import pytest
from clinicalvault.api import app as api_module


@pytest.fixture
def api_request():
    def request(method: str, path: str, payload: dict[str, Any] | None = None) -> httpx.Response:
        async def send() -> httpx.Response:
            transport = httpx.ASGITransport(app=api_module.app)
            async with httpx.AsyncClient(
                transport=transport, base_url="http://testserver"
            ) as client:
                return await client.request(method, path, json=payload)

        return asyncio.run(send())

    return request
