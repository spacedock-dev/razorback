"""Spike: the codex agent carries a native Codex config (route + supports_websockets) through rk."""
import json
from razorback.agents.registry import CodexAgentConfig
from razorback.agents._runtime.codex import _CODEX_SUPPORTED_KWARGS, _codex_kwargs


def test_supported_kwargs_come_from_harbor_options_and_include_config():
    assert {"config", "reasoning_effort"} <= _CODEX_SUPPORTED_KWARGS


def test_config_passthrough_is_honored_not_dropped():
    cfg = {"model_provider": "llm", "model_providers": {"llm": {"base_url": "https://llm.int.exe.xyz/v1", "wire_api": "responses", "supports_websockets": False}}}
    kw = _codex_kwargs({"config": json.dumps(cfg), "reasoning_effort": "xhigh"})
    assert json.loads(kw["config"]) == cfg and kw["reasoning_effort"] == "xhigh"
    assert CodexAgentConfig(model="m", config=cfg).config == cfg
