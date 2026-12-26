#!/usr/bin/env python3
"""Fetch HN story links for DHH HEY posts — stdout only (never writes plugin files)."""

import importlib.util
import json
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "build", PLUGIN / "bin" / "build-quote-catalog.py"
)
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)  # type: ignore[arg-type]

hn = build.build_hn_index()
print(json.dumps({"discussions": hn}))