import base64
import json

from starlette.testclient import TestClient

from skydive_agent.agent.runtime import SkyDiveRuntime
from skydive_agent.api.server import create_app
from skydive_agent.config import AppConfig
from skydive_agent.context.history_store import HistoryStore
from skydive_agent.llm.client import LLMCallResult


class StubLLM:
    def __init__(self):
        self.last_usage = {}
        self.last_ttft_ms = 4.0

    async def stream_fast_action(self, messages):
        self.last_usage = {"prompt_tokens": 500}
        yield 'click 300 400\ndone "clicked"\n'

    async def reflect_low_thinking(self, messages) -> LLMCallResult:
        return LLMCallResult(
            content=json.dumps({
                "task_completed": True,
                "should_continue": False,
                "next_action_plan": "",
                "reason": "Completed click",
                "confidence": 0.96,
            }),
            reasoning_content="ok",
            elapsed_ms=6.0,
            usage={"prompt_tokens": 600},
        )

    async def aclose(self):
        return None


def test_http_and_websocket_endpoints(tmp_path):
    rt = SkyDiveRuntime(
        AppConfig(),
        llm=StubLLM(),
        history=HistoryStore(tmp_path, session_id="api-test"),
    )
    app = create_app(runtime=rt)
    with TestClient(app) as client:
        h = client.get("/health")
        assert h.status_code == 200 and h.json()["model"] == "your-vision-model"

        cfg_get = client.get("/v1/config")
        assert cfg_get.status_code == 200 and cfg_get.json()["model"] == "your-vision-model"
        # Flat shorthand (`url`, `model`, `token`)
        cfg_flat = client.post(
            "/v1/config",
            json={
                "url": "https://flat.example.com/v1",
                "model": "vision-model-v1",
                "token": "sk-flat-token",
            },
        )
        assert cfg_flat.status_code == 200
        assert cfg_flat.json()["url"] == "https://flat.example.com/v1"
        assert cfg_flat.json()["model"] == "vision-model-v1"
        assert cfg_flat.json()["has_token"] is True
        # Nested format also works
        cfg_set = client.post(
            "/v1/config",
            json={
                "llm": {"base_url": "https://api.example.com/v1", "model": "vision-model-v2", "api_key": "sk-test"},
            },
        )
        assert cfg_set.status_code == 200
        assert cfg_set.json()["llm"]["base_url"] == "https://api.example.com/v1"
        assert cfg_set.json()["llm"]["has_api_key"] is True

        img = base64.b64encode(b"\xff\xd8jpeg").decode("ascii")
        assert client.post("/v1/input/frame", json={"image_base64": img, "width": 896, "height": 560}).status_code == 200

        res = client.post("/v1/input/text", json={"text": "Click confirm", "wait": True})
        assert res.status_code == 200
        assert res.json()["status"] == "completed"

        hist = client.get("/v1/history")
        assert hist.status_code == 200 and "FAST_ACTION" in hist.text

        with client.websocket_connect("/v1/stream") as ws:
            assert ws.receive_json()["type"] == "hello"
            ws.send_json({"type": "text", "text": "Continue clicking"})
            types = []
            for _ in range(10):
                ev = ws.receive_json()
                types.append(ev["type"])
                if ev["type"] == "task.completed":
                    break
            assert "action.emit" in types
            assert "reflection.json" in types
            assert "task.completed" in types


def test_llm_api_key(tmp_path, monkeypatch):
    import asyncio
    import httpx
    from skydive_agent.llm.client import UnifiedDualModeLLM

    monkeypatch.setenv("SKYDIVE_LLM_API_KEY", "sk-env-llm-initial")

    cfg = AppConfig()
    rt = SkyDiveRuntime(
        cfg,
        llm=StubLLM(),
        history=HistoryStore(tmp_path, session_id="keys-test"),
    )
    app = create_app(runtime=rt)
    with TestClient(app) as client:
        # Both start independent from their own env vars
        r0 = client.get("/v1/config").json()
        assert r0["llm"]["has_api_key"] is True
        assert rt.cfg.llm.api_key() == "sk-env-llm-initial"

        r1 = client.post("/v1/config", json={"llm_api_key": "sk-vision-999"}).json()
        assert r1["llm"]["has_api_key"] is True
        assert rt.cfg.llm.api_key() == "sk-vision-999"
        # Verify actual HTTP Authorization headers are completely independent
        seen_headers: dict[str, str | None] = {}

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/chat/completions"):
                seen_headers["llm"] = request.headers.get("authorization")
                return httpx.Response(200, json={"choices": [{"message": {"content": '{"task_completed":true,"should_continue":false,"next_action_plan":""}'}}]})
            return httpx.Response(404)

        async def _verify_headers() -> None:
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as hc:
                llm_c = UnifiedDualModeLLM(rt.cfg.llm, http_client=hc)
                await llm_c.reflect_low_thinking([{"role": "user", "content": "ok"}])

        asyncio.run(_verify_headers())
        assert seen_headers["llm"] == "Bearer sk-vision-999"
        # Clear ONLY LLM key -> both cleared
        r4 = client.post("/v1/config", json={"llm": {"api_key": ""}}).json()
        assert r4["llm"]["has_api_key"] is False
        assert rt.cfg.llm.api_key() is None


def test_no_audio_endpoint_or_recognizer(tmp_path):
    cfg = AppConfig()
    cfg.context.runs_dir = str(tmp_path)
    runtime = SkyDiveRuntime(cfg, llm=StubLLM())
    with TestClient(create_app(runtime=runtime)) as client:
        assert client.post("/v1/input/audio", json={}).status_code == 404
        for path in ("/health", "/v1/config"):
            data = client.get(path).json()
            assert not any(key.startswith(("vad", "asr")) for key in data)
        assert not hasattr(runtime, "asr")
        assert not hasattr(runtime, "vad")
