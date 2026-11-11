import json
import os
from pathlib import Path

from jsonschema import Draft202012Validator


def load_config() -> dict:
    root = Path(__file__).resolve().parent.parent
    path = Path(os.getenv("CONFIG_PATH", root / "config" / "config.json"))
    config = json.loads(path.read_text())
    schema = json.loads((path.parent / "config.schema.json").read_text())
    runtime = {key: value for key, value in config.items() if key != "$schema"}
    Draft202012Validator(schema).validate(runtime)
    return runtime
