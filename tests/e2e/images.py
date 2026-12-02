import os

CORE = os.environ.get("E2E_CORE_IMAGE", "wingxtra/blueos-core:master")
BOOTSTRAP = os.environ.get("E2E_BOOTSTRAP_IMAGE", "wingxtra/blueos-bootstrap:master")
