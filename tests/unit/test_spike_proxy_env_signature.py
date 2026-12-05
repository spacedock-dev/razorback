"""Spike regression: the proxy-separated Docker environment must not re-implement Harbor's compose exec."""
import inspect

import pytest
from harbor.environments.docker.docker import DockerEnvironment
from razorback.environments.docker import ProxySeparatedDockerEnvironment


def test_compose_exec_is_harbors():
    assert "_run_docker_compose_command" not in ProxySeparatedDockerEnvironment.__dict__
    base = inspect.signature(DockerEnvironment._run_docker_compose_command)
    if not hasattr(DockerEnvironment, "_compose_env_vars"):
        pytest.skip("rk venv still pins Harbor 0.6.6 (no hook); judged under the 0.28 executor")
    assert "on_output" in base.parameters and "stdin_data" in base.parameters


def test_build_proxy_vars_stripped_via_hook(monkeypatch):
    env = ProxySeparatedDockerEnvironment.__new__(ProxySeparatedDockerEnvironment)
    monkeypatch.setattr(DockerEnvironment, "_compose_env_vars", lambda self, include_os_env=True: {"HTTPS_PROXY": "http://p:1", "PATH": "/bin"}, raising=False)
    env._compose_task_env = {}; env._persistent_env = None; env._windows_container_name = None
    monkeypatch.setattr(ProxySeparatedDockerEnvironment, "_compose_command_may_build_or_pull", lambda self, cmd: True)
    out = env._compose_env_vars(include_os_env=True)
    assert "HTTPS_PROXY" not in out and out["PATH"] == "/bin"
