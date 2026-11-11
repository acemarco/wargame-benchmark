import json
from copy import deepcopy
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[1]


def test_service_configs_use_single_topic_exchange_and_no_reply_queue():
    configs = list((ROOT / "services").glob("*/config/config.json"))
    rabbit_configs = []
    for path in configs:
        config = json.loads(path.read_text())
        if "rabbitmq" in config:
            rabbit_configs.append(config["rabbitmq"])
    assert len(rabbit_configs) == 8
    assert {item["exchange"] for item in rabbit_configs} == {"wargame.events"}
    assert all("reply_to" not in item and "correlation_id" not in item for item in rabbit_configs)


def test_every_backend_is_self_contained():
    backends = [path for path in (ROOT / "services").iterdir() if path.name != "frontend"]
    for service in backends:
        assert (service / "Dockerfile").is_file(), service.name
        assert (service / "requirements.txt").is_file(), service.name
        assert (service / "api" / "asyncapi.yaml").is_file(), service.name
        assert (service / "api" / "openapi.yaml").is_file(), service.name


def test_statistics_feature_requires_login_but_not_history():
    schema = json.loads((ROOT / "services/websocket-service/config/config.schema.json").read_text())
    card = yaml.safe_load((ROOT / "cards/resource/config/web-socket-server-config.yaml").read_text())
    assert card["schema"] == schema

    config = json.loads((ROOT / "services/websocket-service/config/config.json").read_text())
    config["features"].update({
        "statistics": True, "history": False, "user_login": True,
        "online_pvp": False, "online_pvp_ranked": False, "leaderboard": False,
    })
    validator = Draft202012Validator(schema)
    assert validator.is_valid(config)

    unauthenticated = deepcopy(config)
    unauthenticated["features"]["user_login"] = False
    assert not validator.is_valid(unauthenticated)

    history_without_login = deepcopy(unauthenticated)
    history_without_login["features"].update({"history": True, "statistics": False})
    assert not validator.is_valid(history_without_login)
