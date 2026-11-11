import importlib.util
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SERVICE = ROOT / "services" / "websocket-service"
os.environ["CONFIG_PATH"] = str(SERVICE / "config" / "config.json")
spec = importlib.util.spec_from_file_location("websocket_service_main", SERVICE / "main.py")
module = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(module)


def test_gateway_replaces_client_identity_with_authenticated_identity():
    data = {"user_id": "spoofed"}
    module.Gateway._apply_authenticated_identity("history.list", data, "trusted")
    assert data["user_id"] == "trusted"


def test_gateway_removes_spoofed_identity_from_anonymous_move():
    data = {"submitted_by": {"kind": "human", "side": "player_1", "user_id": "spoofed"}}
    module.Gateway._apply_authenticated_identity("game.move.submit", data, None)
    assert data["submitted_by"] == {"kind": "human", "side": "player_1"}


def test_gateway_disallows_bypassing_online_matchmaking():
    data = {"game_type": "chess", "mode": "online_pvp", "requesters": []}
    assert "matchmaking" in module.gateway._validate_allowed("game.match.create", data).lower()


def test_gateway_replaces_client_display_name_with_authenticated_username():
    data = {"game_type": "tictactoe", "display_name": "spoofed"}
    module.Gateway._apply_authenticated_identity("matchmaking.join", data, "trusted-id", "trusted-name")
    assert data["user_id"] == "trusted-id"
    assert data["display_name"] == "trusted-name"
