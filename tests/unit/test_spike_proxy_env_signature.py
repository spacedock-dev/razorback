"""Spike regression: the proxy-separated Docker environment must not re-implement Harbor's compose exec."""
import inspect

from harbor.environments.docker.docker import DockerEnvironment
from razorback.environments.docker import ProxySeparatedDockerEnvironment


def test_compose_exec_is_harbors():
    assert "_run_docker_compose_command" not in ProxySeparatedDockerEnvironment.__dict__
    base = inspect.signature(DockerEnvironment._run_docker_compose_command)
    assert "on_output" in base.parameters and "stdin_data" in base.parameters


def test_build_proxy_vars_stripped_via_hook(monkeypatch):
    env = ProxySeparatedDockerEnvironment.__new__(ProxySeparatedDockerEnvironment)
    monkeypatch.setattr(
        DockerEnvironment, "_compose_env_vars",
        lambda self, include_os_env=True: {"HTTPS_PROXY": "http://p:1", "PATH": "/bin"},
    )
    out = env._compose_env_vars(include_os_env=True)
    assert "HTTPS_PROXY" not in out and out["PATH"] == "/bin"
