#!/usr/bin/env python3
import json
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[1]
SERVICES = ROOT / "services"


def main() -> None:
    config_count = 0
    asyncapi_count = 0
    openapi_count = 0
    for service in sorted(path for path in SERVICES.iterdir() if path.is_dir()):
        config_path = service / "config" / "config.json"
        schema_path = service / "config" / "config.schema.json"
        if config_path.exists():
            schema = json.loads(schema_path.read_text())
            Draft202012Validator.check_schema(schema)
            Draft202012Validator(schema).validate(json.loads(config_path.read_text()))
            config_count += 1

        asyncapi_path = service / "api" / "asyncapi.yaml"
        if asyncapi_path.exists():
            document = yaml.safe_load(asyncapi_path.read_text())
            assert document["asyncapi"] == "3.0.0", asyncapi_path
            assert document.get("channels"), asyncapi_path
            assert document.get("operations"), asyncapi_path
            asyncapi_count += 1

        openapi_path = service / "api" / "openapi.yaml"
        if openapi_path.exists():
            document = yaml.safe_load(openapi_path.read_text())
            assert document["openapi"] == "3.1.0", openapi_path
            assert set(document["paths"]) == {"/health", "/ready"}, openapi_path
            openapi_count += 1

    assert config_count == 9
    assert asyncapi_count == 8
    assert openapi_count == 8
    print(f"validated {config_count} configs, {asyncapi_count} AsyncAPI docs, {openapi_count} OpenAPI docs")


if __name__ == "__main__":
    main()
