# ABOUTME: Razorback Docker environment wrapper for build/runtime env separation.
# ABOUTME: Keeps Harbor Docker behavior while letting image builds reach the network.

from harbor.environments.docker.docker import DockerEnvironment

from razorback.agents.proxy import PROXY_BLOCK_ENV


_BUILD_PROXY_ENV_KEYS = frozenset(
    key for key in PROXY_BLOCK_ENV if "proxy" in key.lower()
)


class ProxySeparatedDockerEnvironment(DockerEnvironment):
    """Keep runtime proxy restrictions out of the host compose process."""

    def _compose_env_vars(self, include_os_env: bool = True) -> dict[str, str]:
        env = super()._compose_env_vars(include_os_env)
        for key in _BUILD_PROXY_ENV_KEYS:
            env.pop(key, None)
        return env
