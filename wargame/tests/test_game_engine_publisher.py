import asyncio
import importlib
import os
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_publish_uses_robust_exchange_public_api():
    original_config_path = os.environ.get("CONFIG_PATH")
    os.environ["CONFIG_PATH"] = str(ROOT / "services" / "game-engine" / "config" / "config.json")
    sys.path.insert(0, str(ROOT / "services" / "game-engine"))
    try:
        main = importlib.import_module("app.main")
    finally:
        sys.path.pop(0)
        if original_config_path is None:
            os.environ.pop("CONFIG_PATH", None)
        else:
            os.environ["CONFIG_PATH"] = original_config_path

    published = []

    class Exchange:
        async def publish(self, message, routing_key):
            published.append((message, routing_key))

    original_exchange = main.exchange
    main.exchange = Exchange()
    try:
        asyncio.run(main.publish("game.tictactoe.match.created", {"event_type": "test"}))
    finally:
        main.exchange = original_exchange

    assert published[0][1] == "game.tictactoe.match.created"
