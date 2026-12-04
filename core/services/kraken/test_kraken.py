import os
import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest

_KRAKEN_DIR = str(Path(__file__).resolve().parent)
sys.path.insert(0, _KRAKEN_DIR)
# Root pytest also collects the other services, whose top-level `config` and
# `settings` modules would otherwise be the ones imported here.
_saved = {module_name: sys.modules.get(module_name) for module_name in ("config", "settings", "utils")}
for module_name in _saved:
    sys.modules.pop(module_name, None)

from extension.extension import Extension  # noqa: E402
from kraken import Kraken  # noqa: E402

for module_name, module in _saved.items():
    if module is not None:
        sys.modules[module_name] = module
    else:
        sys.modules.pop(module_name, None)


@pytest.mark.parametrize("version", ["v1", "v2"])
def test_api_root_redirects_to_relative_docs(version: str, tmp_path: Path) -> None:
    service_path = Path(__file__).parent
    environment = {key: value for key, value in os.environ.items() if not key.startswith("COV_CORE_")} | {
        "PYTHONPATH": str(service_path / "api" / version / "routers"),
        "XDG_CONFIG_HOME": str(tmp_path),
    }
    script = 'import asyncio; from index import root; print(asyncio.run(root()).headers["location"])'

    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=service_path,
        env=environment,
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    )

    assert result.stdout == "docs\n"


@pytest.mark.parametrize(
    "attempts, waited, can_start",
    [
        (1, 11, False),
        (1, 13, True),
        (5, 41, False),
        (5, 43, True),
        (8, 599, False),
        (8, 601, True),
    ],
)
def test_failed_extension_start_backs_off_up_to_ten_minutes(attempts: int, waited: int, can_start: bool) -> None:
    extension = mock.Mock(identifier="wingxtra.cockpit", tag="1.0.0", enabled=True)
    extension.container_name.return_value = "extension-wingxtracockpit100"
    last_attempt = 1000

    with mock.patch.dict(Extension.start_attempts, {"wingxtra.cockpit1.0.0": (attempts, last_attempt)}):
        with mock.patch("kraken.time.monotonic", return_value=last_attempt + waited):
            assert Kraken._extension_start_try_valid(mock.Mock(), extension) is can_start
