import asyncio
import os
from typing import Any

import httpx
from openai import AsyncOpenAI


class InfraiError(Exception):
    def __init__(self, code: str, detail: dict[str, Any], status_code: int) -> None:
        super().__init__(detail.get("message", code))
        self.code = code
        self.detail = detail
        self.status_code = status_code


class InfraiClient:
    def __init__(self, api_key: str | None = None) -> None:
        key = api_key or os.environ["INFRAI_API_KEY"]
        self._headers = {"Authorization": f"Bearer {key}"}
        self._http = httpx.AsyncClient(base_url="https://api.infrai.cc", timeout=30.0)
        self._openai = AsyncOpenAI(
            api_key=key,
            base_url="https://api.infrai.cc/v1",
            max_retries=3,
        )

    async def close(self) -> None:
        await self._http.aclose()
        await self._openai.close()

    async def embeddings(self, texts: list[str]) -> list[list[float]]:
        response = await self._openai.embeddings.create(model="text-embedding-3-small", input=texts)
        return [item.embedding for item in response.data]

    async def create_collection(self, collection: str, dimension: int) -> dict[str, Any]:
        return await self._post(
            "/v1/vector/collection/create",
            {"collection": collection, "dimension": dimension, "metric": "cosine", "metadata": {"domain": "logistics-research"}},
            idempotency_key=f"collection:{collection}",
        )

    async def delete_collection(self, collection: str) -> dict[str, Any]:
        return await self._request("DELETE", "/v1/vector/collection/delete", {"collection": collection})

    async def upsert(self, collection: str, vectors: list[dict[str, Any]], batch_id: str) -> dict[str, Any]:
        return await self._post(
            "/v1/vector/upsert",
            {"collection": collection, "vectors": vectors},
            idempotency_key=f"citations:{batch_id}",
        )

    async def query(self, collection: str, embedding: list[float], top_k: int) -> dict[str, Any]:
        return await self._post(
            "/v1/vector/query",
            {"collection": collection, "embedding": embedding, "top_k": top_k, "filter": {}, "include_metadata": True},
        )

    async def rerank(self, query: str, candidates: list[str], top_k: int) -> dict[str, Any]:
        return await self._post(
            "/v1/ai/rerank",
            {"query": query, "candidates": candidates, "top_k": top_k, "model": "auto"},
        )

    async def _post(
        self,
        path: str,
        payload: dict[str, Any],
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        return await self._request("POST", path, payload, idempotency_key)

    async def _request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any],
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = dict(self._headers)
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key

        for attempt in range(4):
            response = await self._http.request(method=method, url=path, json=payload, headers=headers)
            try:
                envelope = response.json()
            except ValueError:
                response.raise_for_status()
                raise RuntimeError("Infrai returned a non-JSON response")

            if response.status_code == 429 and attempt < 3:
                retry_after = response.headers.get("Retry-After")
                delay = float(retry_after) if retry_after else 0.5 * (2**attempt)
                await asyncio.sleep(delay)
                continue
            if not envelope.get("ok"):
                error = envelope.get("error") or {"code": "REQUEST_REJECTED", "message": "Request rejected"}
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, response.status_code)
            response.raise_for_status()
            return envelope["data"]
        raise RuntimeError("Retry budget exhausted")
