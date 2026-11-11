"""Keep catalogue configuration contracts aligned with the Wargame services."""

import json
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[1]
CONFIG_CARDS = ROOT / "cards" / "resource" / "config"

CONFIGS = (
    ("authentication", "authentication-config"),
    ("chess-agent", "chess-agent-config"),
    ("frontend", "frontend-config"),
    ("game-engine", "game-engine-config"),
    ("game-history", "game-history-config"),
    ("game-statistics", "game-statistics-config"),
    ("gomoku-agent", "gomoku-agent-config"),
    ("tictactoe-agent", "tictactoe-agent-config"),
    ("websocket-service", "web-socket-server-config"),
)


def _assert_sample_defaults(schema: dict, sample: dict, service: str) -> None:
    for key, value in sample.items():
        field = schema.get("properties", {}).get(key)
        if field is None:
            continue
        # This existing annotation describes a disabled-feature baseline, rather
        # than the all-features-enabled Wargame sample deployment.
        if "default" in field and not (service == "websocket-service" and key == "agent_difficulties_enabled"):
            assert field["default"] == value, (service, key)
        if isinstance(value, dict):
            _assert_sample_defaults(field, value, service)
            if "if" in field and Draft202012Validator(field["if"]).is_valid(value):
                _assert_sample_defaults(field.get("then", {}), value, service)


@pytest.mark.parametrize("service,card_name", CONFIGS)
def test_service_and_catalogue_schemas_agree_on_valid_sample_defaults(service: str, card_name: str) -> None:
    config_dir = ROOT / "services" / service / "config"
    schema = json.loads((config_dir / "config.schema.json").read_text(encoding="utf-8"))
    sample = json.loads((config_dir / "config.json").read_text(encoding="utf-8"))
    card = yaml.safe_load((CONFIG_CARDS / f"{card_name}.yaml").read_text(encoding="utf-8"))

    assert card["schema"] == schema
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(sample)
    _assert_sample_defaults(schema, sample, service)


def test_game_and_difficulty_defaults_do_not_choose_enabled_features() -> None:
    engine = json.loads((ROOT / "services/game-engine/config/config.schema.json").read_text())
    games = engine["properties"]["games"]["properties"]
    assert {game: games[game]["properties"]["board_size"]["default"] for game in games} == {
        "tictactoe": 3, "chess": 8, "gomoku": 15,
    }
    for game in games.values():
        assert all("default" not in game["properties"][field]
                   for field in ("enabled", "allow_agent_opponent", "allow_online_pvp", "allow_ranked"))

    for service in ("chess-agent", "tictactoe-agent", "gomoku-agent"):
        schema = json.loads((ROOT / "services" / service / "config/config.schema.json").read_text())
        for level in schema["properties"]["difficulties"]["properties"].values():
            assert "default" not in level
            assert "enabled" not in level.get("properties", {})
        assert "default" not in schema["properties"]["rabbitmq"]["properties"]["url"]

    assert "default" not in engine["properties"]["redis"]["properties"]["url"]
