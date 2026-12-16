"""Owned httpx clients. Only safe GET requests retry; jobs/generation never replay."""

import asyncio
import json
import time
from typing import Literal
import httpx
from pydantic import BaseModel, ConfigDict, Field


class ForgeError(RuntimeError):
    def __init__(self, status_code, detail):
        self.status_code, self.detail = status_code, detail
        super().__init__(f"Forge HTTP {status_code}: {detail}")


class AuthenticationError(ForgeError):
    pass


class Message(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1, max_length=16000)


class GenerationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: str = "Qwen/Qwen2.5-0.5B-Instruct"
    messages: list[Message] = Field(min_length=1, max_length=32)
    max_tokens: int = Field(default=128, ge=1, le=512)
    temperature: float = Field(default=0.7, ge=0, le=2)
    stream: bool = False
    top_p: float = Field(default=0.9, gt=0, le=1)
    top_k: int = Field(default=50, ge=0, le=1000)
    repetition_penalty: float = Field(default=1.05, gt=0, le=2)
    prompt_id: str | None = None
    prompt_version: int | None = None
    prompt_variables: dict = Field(default_factory=dict)


def check(response):
    if response.is_error:
        try:
            detail = response.json().get("detail", response.reason_phrase)
        except ValueError:
            detail = response.reason_phrase
        error = AuthenticationError if response.status_code in (401, 403) else ForgeError
        raise error(response.status_code, detail)


def event(line):
    if not line.startswith("data:"):
        return None
    value = line[5:].strip()
    if value == "[DONE]":
        return "DONE"
    if len(value) > 1024 * 1024:
        raise ValueError("SSE event exceeds SDK limit")
    return json.loads(value) if value else None


class ForgeClient:
    def __init__(self, api_key, base_url="http://127.0.0.1:8000", timeout=30, retries=2, transport=None):
        if not 0 <= retries <= 5:
            raise ValueError("Retries must be 0..5")
        self.retries = retries
        self.http = httpx.Client(
            base_url=base_url,
            timeout=timeout,
            transport=transport,
            headers={"Authorization": "Bearer " + api_key},
        )

    def request(self, method, path, payload=None):
        attempts = self.retries + 1 if method == "GET" else 1
        for attempt in range(attempts):
            response = self.http.request(method, path, json=payload)
            if method == "GET" and response.status_code in (502, 503, 504) and attempt + 1 < attempts:
                time.sleep(0.1 * 2**attempt)
                continue
            check(response)
            return response.json()

    def models(self):
        return self.request("GET", "/api/v1/models")

    def chat(self, request: GenerationRequest):
        if request.stream:
            raise ValueError("Use stream() for streaming requests")
        return self.request("POST", "/api/v1/chat/completions", request.model_dump())

    def search(self, query, top_k=5):
        return self.request("POST", "/api/v1/rag/search", {"query": query, "top_k": top_k})

    def structured(self, request: GenerationRequest, schema: type[BaseModel]):
        response = self.chat(request)
        return schema.model_validate_json(response["choices"][0]["message"]["content"])

    def agent(self, query):
        return self.request("POST", "/api/v1/agents/run", {"query": query})

    def benchmark(self, config):
        return self.request("POST", "/api/v1/benchmark/run", config)

    def stream(self, request: GenerationRequest):
        with self.http.stream(
            "POST", "/api/v1/chat/completions", json=request.model_dump() | {"stream": True}
        ) as response:
            if response.is_error:
                response.read()
                check(response)
            for line in response.iter_lines():
                value = event(line)
                if value == "DONE":
                    return
                if value is not None:
                    yield value

    def close(self):
        self.http.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class AsyncForgeClient:
    def __init__(self, api_key, base_url="http://127.0.0.1:8000", timeout=30, retries=2, transport=None):
        if not 0 <= retries <= 5:
            raise ValueError("Retries must be 0..5")
        self.retries = retries
        self.http = httpx.AsyncClient(
            base_url=base_url,
            timeout=timeout,
            transport=transport,
            headers={"Authorization": "Bearer " + api_key},
        )

    async def request(self, method, path, payload=None):
        attempts = self.retries + 1 if method == "GET" else 1
        for attempt in range(attempts):
            response = await self.http.request(method, path, json=payload)
            if method == "GET" and response.status_code in (502, 503, 504) and attempt + 1 < attempts:
                await asyncio.sleep(0.1 * 2**attempt)
                continue
            check(response)
            return response.json()

    async def models(self):
        return await self.request("GET", "/api/v1/models")

    async def chat(self, request: GenerationRequest):
        if request.stream:
            raise ValueError("Use stream()")
        return await self.request("POST", "/api/v1/chat/completions", request.model_dump())

    async def search(self, query, top_k=5):
        return await self.request("POST", "/api/v1/rag/search", {"query": query, "top_k": top_k})

    async def structured(self, request: GenerationRequest, schema: type[BaseModel]):
        response = await self.chat(request)
        return schema.model_validate_json(response["choices"][0]["message"]["content"])

    async def agent(self, query):
        return await self.request("POST", "/api/v1/agents/run", {"query": query})

    async def benchmark(self, config):
        return await self.request("POST", "/api/v1/benchmark/run", config)

    async def stream(self, request: GenerationRequest):
        async with self.http.stream(
            "POST", "/api/v1/chat/completions", json=request.model_dump() | {"stream": True}
        ) as response:
            if response.is_error:
                await response.aread()
                check(response)
            async for line in response.aiter_lines():
                value = event(line)
                if value == "DONE":
                    return
                if value is not None:
                    yield value

    async def close(self):
        await self.http.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        await self.close()
