import sys
from pathlib import Path
from typing import Any, List
from unittest import mock

import pytest

_KRAKEN_DIR = str(Path(__file__).resolve().parent)
sys.path.insert(0, _KRAKEN_DIR)
# Root pytest also collects the other services, whose top-level `config` and
# `settings` modules would otherwise be the ones imported here.
_saved = {module_name: sys.modules.get(module_name) for module_name in ("config", "settings", "utils")}
for module_name in _saved:
    sys.modules.pop(module_name, None)

from extension.exceptions import ExtensionPullFailed  # noqa: E402
from extension.extension import Extension  # noqa: E402
from extension.models import ExtensionSource  # noqa: E402

for module_name, module in _saved.items():
    if module is not None:
        sys.modules[module_name] = module
    else:
        sys.modules.pop(module_name, None)

pytestmark = pytest.mark.asyncio

DIGEST = "sha256:" + "1" * 64


def make_source(docker: str = "bluerobotics/blueos-ping-viewer-next", tag: str = "1.0.0") -> ExtensionSource:
    return ExtensionSource(
        identifier="blueos-ping-viewer-next",
        tag=tag,
        name="Ping Viewer",
        docker=docker,
        enabled=False,
        permissions="{}",
    )


async def progress() -> Any:
    yield {"status": "Pulling"}


def pull_client() -> Any:
    """A DockerCtx stand-in that records the pull request instead of making it."""
    client = mock.MagicMock()
    client.images.pull = mock.MagicMock(side_effect=lambda *_args, **_kwargs: progress())
    client.images.tag = mock.AsyncMock()

    context = mock.MagicMock()
    context.__aenter__ = mock.AsyncMock(return_value=client)
    context.__aexit__ = mock.AsyncMock(return_value=None)
    return context, client


async def drain(extension: Extension) -> List[bytes]:
    return [line async for line in extension._pull_docker_image(None)]


async def test_pull_sends_a_single_reference() -> None:
    """`repo` and `tag` alongside a tagged `fromImage` ask Podman for `repo:tag:tag`."""
    context, client = pull_client()
    with mock.patch("extension.extension.DockerCtx", return_value=context):
        await drain(Extension(make_source()))

    assert client.images.pull.call_args.args == ("bluerobotics/blueos-ping-viewer-next:1.0.0",)
    assert client.images.pull.call_args.kwargs == {"auth": None, "stream": True}


async def test_pull_pins_a_digest_in_the_reference() -> None:
    context, client = pull_client()
    with mock.patch("extension.extension.DockerCtx", return_value=context):
        await drain(Extension(make_source(), digest=DIGEST))

    assert client.images.pull.call_args.args == (f"bluerobotics/blueos-ping-viewer-next:1.0.0@{DIGEST}",)


async def test_digest_pull_is_tagged_for_the_settings_entry() -> None:
    """A digest pull leaves the image untagged, and the settings name the tag."""
    context, client = pull_client()
    with mock.patch("extension.extension.DockerCtx", return_value=context):
        await drain(Extension(make_source(), digest=DIGEST))

    client.images.tag.assert_awaited_once_with(
        f"bluerobotics/blueos-ping-viewer-next:1.0.0@{DIGEST}",
        "bluerobotics/blueos-ping-viewer-next",
        tag="1.0.0",
    )


async def test_pull_has_no_timeout() -> None:
    """aiohttp's default 5 minute total timeout aborts large pulls on slow vehicle links."""
    context, _client = pull_client()
    with mock.patch("extension.extension.DockerCtx", return_value=context) as docker_ctx:
        await drain(Extension(make_source()))

    docker_ctx.assert_called_once_with(timeout=0)


async def test_tagged_pull_is_not_tagged_again() -> None:
    context, client = pull_client()
    with mock.patch("extension.extension.DockerCtx", return_value=context):
        await drain(Extension(make_source()))

    client.images.tag.assert_not_awaited()


class InstallSteps:
    """Records the order in which install pulls the new version and stops the running one."""

    def __init__(self, extension: Extension, running: bool, pull_fails: bool = False) -> None:
        self.steps: List[str] = []
        self.running = mock.MagicMock() if running else None
        if self.running is not None:
            self.running.disable = mock.AsyncMock(side_effect=lambda: self.steps.append("stop running version"))
        self.pull_fails = pull_fails
        self.patches: List[Any] = [
            mock.patch.object(extension, "_running_extension", mock.AsyncMock(return_value=self.running)),
            mock.patch.object(extension, "_pull_docker_image", self.pull),
            mock.patch.object(extension, "_image_is_available_locally", mock.AsyncMock(return_value=False)),
            mock.patch.object(extension, "_create_extension_settings", lambda: self.steps.append("save new version")),
            mock.patch.object(extension, "_clear_remaining_tags", mock.AsyncMock()),
        ]

    async def pull(self, _auth: Any) -> Any:
        self.steps.append("pull")
        if self.pull_fails:
            raise RuntimeError("network unreachable")
        yield b"{}"

    def __enter__(self) -> "InstallSteps":
        for patch in self.patches:
            patch.start()
        return self

    def __exit__(self, *_args: Any) -> None:
        for patch in self.patches:
            patch.stop()


async def install(extension: Extension, atomic: bool = False) -> None:
    async for _line in extension.install(atomic=atomic):
        pass


async def test_install_pulls_before_stopping_the_running_version() -> None:
    """A VPN extension that stops first cuts the vehicle off for the whole download."""
    extension = Extension(make_source(tag="2.0.0"))
    with InstallSteps(extension, running=True) as install_steps:
        await install(extension)

    assert install_steps.steps == ["pull", "stop running version", "save new version"]


@pytest.mark.parametrize("atomic", [True, False])
async def test_failed_pull_keeps_the_running_version(atomic: bool) -> None:
    extension = Extension(make_source(tag="2.0.0"))
    with InstallSteps(extension, running=True, pull_fails=True) as install_steps:
        with pytest.raises(ExtensionPullFailed):
            await install(extension, atomic)

    assert install_steps.steps == ["pull"]


async def test_failed_first_install_is_left_for_the_main_loop_to_retry() -> None:
    extension = Extension(make_source())
    with InstallSteps(extension, running=False, pull_fails=True) as install_steps:
        await install(extension)

    assert install_steps.steps == ["pull", "save new version"]


async def test_failed_atomic_first_install_saves_nothing() -> None:
    extension = Extension(make_source())
    with InstallSteps(extension, running=False, pull_fails=True) as install_steps:
        with pytest.raises(ExtensionPullFailed):
            await install(extension, atomic=True)

    assert install_steps.steps == ["pull"]
