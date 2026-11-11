import json
import os
from pathlib import Path

from jsonschema import Draft202012Validator


def load_config() -> dict:
    root = Path(__file__).resolve().parent.parent
    path = Path(os.getenv("CONFIG_PATH", root / "config" / "config.json"))
    schema_path = path.parent / "config.schema.json"
    config = json.loads(path.read_text())
    schema = json.loads(schema_path.read_text())
    # $schema is editor metadata; the service schema intentionally describes runtime keys only.
    runtime_config = {key: value for key, value in config.items() if key != "$schema"}
    Draft202012Validator(schema).validate(runtime_config)
    return runtime_config
