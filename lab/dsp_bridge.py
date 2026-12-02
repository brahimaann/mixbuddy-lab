"""
Load MixBuddy's dsp.py so the lab measures audio exactly like MixBuddy does.

Point MIXBUDDY_REPO at your MixBuddy checkout (the folder that contains
mcp_server/), or pass --mixbuddy on the command line.
"""
from __future__ import annotations

import importlib.util
import os
import sys

_CANDIDATES = [
    os.environ.get("MIXBUDDY_REPO", ""),
    os.path.join(os.path.dirname(__file__), "..", "..", "mixbuddyfl"),
    os.path.join(os.path.dirname(__file__), "..", "..", "mix-buddy"),
    os.path.join(os.path.expanduser("~"), "mix-buddy"),
]


def _load():
    for root in _CANDIDATES:
        path = os.path.join(root, "mcp_server", "dsp.py") if root else ""
        if path and os.path.isfile(path):
            spec = importlib.util.spec_from_file_location("mixbuddy_dsp", path)
            mod = importlib.util.module_from_spec(spec)
            sys.modules["mixbuddy_dsp"] = mod
            spec.loader.exec_module(mod)
            return mod
    raise ImportError(
        "Can't find MixBuddy's mcp_server/dsp.py. Set MIXBUDDY_REPO to your "
        "MixBuddy folder, e.g. set MIXBUDDY_REPO=C:\\Users\\you\\mix-buddy")


dsp = _load()
