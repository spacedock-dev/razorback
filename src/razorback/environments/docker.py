# ABOUTME: Razorback Docker environment wrapper for build/runtime env separation.
# ABOUTME: Keeps Harbor Docker behavior while letting image builds reach the network.

import asyncio
import asyncio.subprocess

from harbor.environments.base import ExecResult
from harbor.environments.docker.docker import (
    DockerEnvironment,
    _sanitize_docker_compose_project_name,
)

from razorback.agents.proxy import PROXY_BLOCK_ENV


_BUILD_PROXY_ENV_KEYS = frozenset(
    key for key in PROXY_BLOCK_ENV if "proxy" in key.lower()
)

_BUILD_OR_PULL_COMPOSE_COMMANDS = frozenset({"build", "create", "pull", "run", "up"})


class ProxySeparatedDockerEnvironment(DockerEnvironment):
    """DockerEnvironment that does not pass runtime proxy blocks to builds."""

    def _compose_command_may_build_or_pull(self, command: list[str]) -> bool:
        return bool(command and command[0] in _BUILD_OR_PULL_COMPOSE_COMMANDS)

    def _compose_subprocess_env(self, command: list[str]) -> dict[str, str]:
        env = self._env_vars.to_env_dict(include_os_env=True)
        if self._compose_task_env:
            env.update(self._compose_task_env)
        if self._persistent_env:
            env.update(self._persistent_env)
        if self._compose_command_may_build_or_pull(command):
            for key in _BUILD_PROXY_ENV_KEYS:
                env.pop(key, None)
        if self._windows_container_name:
            env["HARBOR_CONTAINER_NAME"] = self._windows_container_name
        return env

    def _compose_env_vars(self, include_os_env: bool = True) -> dict[str, str]:
        """Harbor >=0.28 hook: Harbor's compose environment minus build-time proxy variables.

        Harbor's own compose exec is reused unchanged (it streams output via ``on_output`` and feeds
        ``stdin_data``); re-implementing the exec here broke on Harbor 0.28's signature.
        """
        env = super()._compose_env_vars(include_os_env)
        if self._compose_task_env:
            env.update(self._compose_task_env)
        if self._persistent_env:
            env.update(self._persistent_env)
        if self._compose_command_may_build_or_pull(["build"]):
            for key in _BUILD_PROXY_ENV_KEYS:
                env.pop(key, None)
        if self._windows_container_name:
            env["HARBOR_CONTAINER_NAME"] = self._windows_container_name
        return env
