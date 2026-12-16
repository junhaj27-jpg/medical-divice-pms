import asyncio
import httpx
import pytest
from medllm_forge import ForgeClient, AsyncForgeClient, AuthenticationError, GenerationRequest
from backend.app.main import app


def test_sync_contract_against_real_api(client):
    # TestClient dispatches the real ASGI application; no fabricated model responses.
    def dispatch(request):
        response = client.request(
            request.method, str(request.url), headers=dict(request.headers), content=request.content
        )
        return httpx.Response(response.status_code, headers=response.headers, content=response.content)

    with ForgeClient("test-api-key", transport=httpx.MockTransport(dispatch)) as sdk:
        assert isinstance(sdk.models(), list)
        assert sdk.search("synthetic")["mode"] == "BM25"
    with ForgeClient("invalid", transport=httpx.MockTransport(dispatch), retries=0) as sdk:
        with pytest.raises(AuthenticationError):
            sdk.models()


def test_async_contract_and_stream_parser(client):
    async def run():
        async with AsyncForgeClient("test-api-key", transport=httpx.ASGITransport(app=app)) as sdk:
            assert isinstance(await sdk.models(), list)
            assert (await sdk.search("synthetic"))["mode"] == "BM25"

        # Protocol-only SSE fixture tests parsing, not an inference performance claim.
        def sse(request):
            return httpx.Response(
                200, text='data: {"choices":[{"delta":{"content":"test"}}]}\n\ndata: [DONE]\n\n'
            )

        async with AsyncForgeClient("key", transport=httpx.MockTransport(sse)) as sdk:
            rows = [
                row
                async for row in sdk.stream(GenerationRequest(messages=[{"role": "user", "content": "test"}]))
            ]
            assert len(rows) == 1 and rows[0]["choices"][0]["delta"]["content"] == "test"

    asyncio.run(run())


def test_post_never_retried():
    calls = []

    def handler(request):
        calls.append(request.method)
        return httpx.Response(503, json={"detail": "unavailable"})

    from medllm_forge import ForgeError

    with ForgeClient("key", retries=2, transport=httpx.MockTransport(handler)) as sdk:
        with pytest.raises(ForgeError):
            sdk.benchmark({})
    assert calls == ["POST"]
