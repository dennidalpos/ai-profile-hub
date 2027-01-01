"""Keep every test away from the real user profile, data folder and registry-backed locations."""

import os
from pathlib import Path
import tempfile

_ROOT = Path(tempfile.mkdtemp(prefix="ai-hub-tests-"))
for _name, _folder in (("HOME", "home"), ("USERPROFILE", "home"), ("LOCALAPPDATA", "local"),
                       ("APPDATA", "roaming"), ("XDG_DATA_HOME", "xdg")):
    (_ROOT / _folder).mkdir(exist_ok=True)
    os.environ[_name] = str(_ROOT / _folder)

os.environ.pop("XDG_CONFIG_HOME", None)  # Linux: back to .config in the test home.

# A developer shell may route its own client through a gateway; launches refuse those, so tests start without them.
from profile_switch.launch import GATEWAY_OVERRIDES  # noqa: E402  (after the folders above are redirected)

for _name in {name for names in GATEWAY_OVERRIDES.values() for name in names}:
    os.environ.pop(_name, None)
