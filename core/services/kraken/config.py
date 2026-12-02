# This file is used to define general configurations for the app

from typing import Dict, List

SERVICE_NAME = "kraken"

DEFAULT_MANIFESTS = [
    {
        "identifier": "wingxtra-production",
        "name": "FlightOS Extensions (Wingxtra)",
        "url": "https://raw.githubusercontent.com/Wingxtra-Aerospace/FlightOS-Extensions/main/manifest.json",
    },
    {
        "identifier": "bluerobotics-production",
        "name": "BlueOS Extensions Repository",
        "url": "https://bluerobotics.github.io/BlueOS-Extensions-Repository/manifest.json",
    },
]

DEFAULT_EXTENSIONS: List[Dict[str, str]] = []

DEFAULT_INJECTED_ENV_VARIABLES = [
    "MAV_SYSTEM_ID",
]

__all__ = ["SERVICE_NAME", "DEFAULT_MANIFESTS", "DEFAULT_EXTENSIONS", "DEFAULT_INJECTED_ENV_VARIABLES"]
