import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import aio_pika
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from jsonschema import Draft202012Validator


CONFIG_PATH = Path(os.getenv("CONFIG_PATH", "config/config.json"))
with CONFIG_PATH.open(encoding="utf-8") as config_file:
    CONFIG = json.load(config_file)
with (CONFIG_PATH.parent / "config.schema.json").open(encoding="utf-8") as schema_file:
    Draft202012Validator(json.load(schema_file)).validate(CONFIG)

logging.basicConfig(
    level=getattr(logging, CONFIG.get("log_level", "info").upper()),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("websocket-service")

FRAME_ROUTES = {
    "auth.login": "auth.login.requested",
    "auth.register": "auth.register.requested",
    "auth.token.validate": "auth.token.validate.requested",
    "game.match.create": "game.{game_type}.match.create.requested",
    "game.move.submit": "game.{game_type}.move.submitted",
    "matchmaking.join": "matchmaking.{game_type}.queue.join.requested",
    "matchmaking.leave": "matchmaking.{game_type}.queue.leave.requested",
    "history.list": "history.user.list.requested",
    "history.detail": "history.match.detail.requested",
    "stats.user": "stats.user.requested",
    "leaderboard": "leaderboard.{game_type}.requested",
}

FEATURE_FOR_FRAME = {
    "auth.login": "user_login",
    "auth.register": "user_login",
    "auth.token.validate": "user_login",
    "matchmaking.join": "online_pvp",
    "matchmaking.leave": "online_pvp",
    "history.list": "history",
    "history.detail": "history",
    "stats.user": "statistics",
    "leaderboard": "leaderboard",
}

AUTHENTICATED_FRAMES = {
    "matchmaking.join",
    "matchmaking.leave",
    "history.list",
    "history.detail",
    "stats.user",
    "leaderboard",
}

INGRESS_BINDINGS = (
    "auth.login.succeeded",
    "auth.login.failed",
    "auth.register.succeeded",
    "auth.register.failed",
    "auth.token.validated",
    "auth.token.rejected",
    "game.*.state.updated",
    "game.*.match.created",
    "game.*.match.started",
    "game.*.match.finished",
    "game.*.match.abandoned",
    "game.*.move.accepted",
    "game.*.move.rejected",
    "matchmaking.*.queued",
    "matchmaking.*.matched",
    "history.user.list.produced",
    "history.match.detail.produced",
    "stats.user.produced",
    "leaderboard.*.produced",
    "rating.updated",
)


@dataclass
class PendingRequest:
    connection_id: str
    original_type: str
    deadline: float


class Gateway:
    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.connections: dict[str, WebSocket] = {}
        self.user_connections: dict[str, str] = {}
        self.connection_users: dict[str, str] = {}
        self.connection_usernames: dict[str, str] = {}
        self.match_connections: dict[str, set[str]] = {}
        self.pending: dict[str, PendingRequest] = {}
        self.connection: aio_pika.RobustConnection | None = None
        self.channel: aio_pika.abc.AbstractRobustChannel | None = None
        self.exchange: aio_pika.abc.AbstractRobustExchange | None = None
        self.broker_task: asyncio.Task[None] | None = None
        self.sweeper_task: asyncio.Task[None] | None = None
        self.stopping = asyncio.Event()

    @property
    def broker_ready(self) -> bool:
        return bool(
            self.connection
            and not self.connection.is_closed
            and self.channel
            and not self.channel.is_closed
            and self.exchange
        )

    async def start(self) -> None:
        self.stopping.clear()
        self.broker_task = asyncio.create_task(self._broker_loop(), name="broker-loop")
        self.sweeper_task = asyncio.create_task(self._sweep_pending(), name="pending-sweeper")

    async def stop(self) -> None:
        self.stopping.set()
        for task in (self.broker_task, self.sweeper_task):
            if task:
                task.cancel()
        await asyncio.gather(
            *(task for task in (self.broker_task, self.sweeper_task) if task),
            return_exceptions=True,
        )
        if self.connection and not self.connection.is_closed:
            await self.connection.close()

    async def _broker_loop(self) -> None:
        rabbit = self.config["rabbitmq"]
        while not self.stopping.is_set():
            try:
                self.connection = await aio_pika.connect_robust(
                    rabbit["url"], heartbeat=rabbit.get("connection_heartbeat_seconds", 30)
                )
                self.channel = await self.connection.channel()
                await self.channel.set_qos(prefetch_count=rabbit.get("prefetch_count", 50))
                self.exchange = await self.channel.declare_exchange(
                    rabbit["exchange"], aio_pika.ExchangeType.TOPIC, durable=True
                )
                dlx_name = rabbit.get("dead_letter_exchange", "wargame.events.dlx")
                await self.channel.declare_exchange(dlx_name, aio_pika.ExchangeType.TOPIC, durable=True)
                queue = await self.channel.declare_queue(
                    rabbit.get("queue_name", "websocket-service.ingress"),
                    durable=True,
                    arguments={
                        "x-dead-letter-exchange": dlx_name,
                        "x-dead-letter-routing-key": "websocket-service.dlq",
                    },
                )
                for binding in INGRESS_BINDINGS:
                    await queue.bind(self.exchange, routing_key=binding)
                await queue.consume(self._consume_event)
                logger.info("RabbitMQ consumer ready with %d bindings", len(INGRESS_BINDINGS))
                await self.connection.closed()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("RabbitMQ unavailable; retrying")
            self.exchange = None
            self.channel = None
            self.connection = None
            if not self.stopping.is_set():
                await asyncio.sleep(2)

    async def connect_client(self, websocket: WebSocket) -> str | None:
        maximum = self.config["server"].get("max_connections", 1000)
        if len(self.connections) >= maximum:
            await websocket.close(code=1013, reason="connection limit reached")
            return None
        await websocket.accept()
        connection_id = str(uuid4())
        self.connections[connection_id] = websocket
        await websocket.send_json(
            {
                "type": "server.features",
                "data": {
                    "features": self.config["features"],
                    "games_enabled": self.config["games_enabled"],
                    "agent_difficulties_enabled": self.config.get(
                        "agent_difficulties_enabled", []
                    ),
                },
            }
        )
        return connection_id

    def disconnect_client(self, connection_id: str) -> None:
        self.connections.pop(connection_id, None)
        self.connection_users.pop(connection_id, None)
        self.connection_usernames.pop(connection_id, None)
        self.user_connections = {
            user_id: owner for user_id, owner in self.user_connections.items() if owner != connection_id
        }
        for match_id, owners in list(self.match_connections.items()):
            owners.discard(connection_id)
            if not owners:
                self.match_connections.pop(match_id, None)
        stale = [key for key, value in self.pending.items() if value.connection_id == connection_id]
        for request_id in stale:
            self.pending.pop(request_id, None)

    async def handle_frame(self, connection_id: str, frame: Any) -> None:
        if not isinstance(frame, dict):
            return await self._send_error(connection_id, None, "invalid_frame", "Frame must be an object")
        frame_type = frame.get("type")
        request_id = frame.get("request_id")
        data = frame.get("data", {})
        if frame_type not in FRAME_ROUTES:
            return await self._send_error(connection_id, request_id, "invalid_type", "Unknown frame type")
        try:
            parsed_request_id = UUID(str(request_id))
            if parsed_request_id.version != 4:
                raise ValueError("not a UUIDv4")
        except (ValueError, TypeError, AttributeError):
            return await self._send_error(connection_id, request_id, "invalid_request_id", "request_id must be a UUIDv4")
        if request_id in self.pending:
            return await self._send_error(connection_id, request_id, "duplicate_request_id", "request_id is already pending")
        if not isinstance(data, dict):
            return await self._send_error(connection_id, request_id, "invalid_data", "data must be an object")

        data = dict(data)
        user_id = self.connection_users.get(connection_id)
        username = self.connection_usernames.get(connection_id)
        if frame_type in AUTHENTICATED_FRAMES and not user_id:
            return await self._send_error(
                connection_id, request_id, "authentication_required", "Sign in before using this feature"
            )
        self._apply_authenticated_identity(frame_type, data, user_id, username)

        error = self._validate_allowed(frame_type, data)
        if error:
            return await self._send_error(connection_id, request_id, "not_allowed", error)
        if not self.broker_ready:
            return await self._send_error(connection_id, request_id, "broker_unavailable", "Event broker is not ready")

        game_type = data.get("game_type")
        route = FRAME_ROUTES[frame_type].format(game_type=game_type)
        timeout_ms = self.config["pending_request_timeout_ms"]
        self.pending[request_id] = PendingRequest(
            connection_id=connection_id,
            original_type=frame_type,
            deadline=asyncio.get_running_loop().time() + timeout_ms / 1000,
        )
        actor: dict[str, str] = {"connection_id": connection_id}
        if user_id:
            actor["user_id"] = user_id
        envelope = {
            "schema_version": "1.0.0",
            "event_id": str(uuid4()),
            "event_type": route,
            "occurred_at": datetime.now(timezone.utc).isoformat(),
            "request_id": request_id,
            "actor": actor,
            "payload": data,
        }
        try:
            assert self.exchange is not None
            await self.exchange.publish(
                aio_pika.Message(
                    body=json.dumps(envelope).encode(),
                    content_type="application/json",
                    delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                ),
                routing_key=route,
            )
        except Exception:
            self.pending.pop(request_id, None)
            logger.exception("Could not publish %s", route)
            await self._send_error(connection_id, request_id, "publish_failed", "Could not publish event")

    @staticmethod
    def _apply_authenticated_identity(
        frame_type: str, data: dict[str, Any], user_id: str | None, username: str | None = None
    ) -> None:
        data.pop("user_id", None)
        if frame_type == "game.move.submit":
            submitted = dict(data.get("submitted_by") or {})
            submitted["kind"] = "human"
            submitted.pop("user_id", None)
            if user_id:
                submitted["user_id"] = user_id
            data["submitted_by"] = submitted
        elif frame_type == "game.match.create":
            requesters = [dict(item) for item in data.get("requesters", []) if isinstance(item, dict)]
            for requester in requesters:
                requester.pop("user_id", None)
            if requesters:
                requesters[0]["kind"] = "human"
                if user_id:
                    requesters[0]["user_id"] = user_id
                if username:
                    requesters[0]["display_name"] = username
                data["requesters"] = requesters
        if not user_id:
            return
        if frame_type in {
            "matchmaking.join", "matchmaking.leave", "history.list", "history.detail", "stats.user"
        }:
            data["user_id"] = user_id
        if frame_type == "matchmaking.join" and username:
            data["display_name"] = username

    def _validate_allowed(self, frame_type: str, data: dict[str, Any]) -> str | None:
        required_feature = FEATURE_FOR_FRAME.get(frame_type)
        if required_feature and not self.config["features"].get(required_feature, False):
            return f"Feature {required_feature} is disabled"
        game_type = data.get("game_type")
        if frame_type in {"game.match.create", "game.move.submit", "matchmaking.join", "matchmaking.leave", "leaderboard"}:
            if game_type not in self.config["games_enabled"]:
                return "Game is not enabled"
        if frame_type == "game.match.create":
            mode = data.get("mode")
            if mode not in {"local_pvp", "local_vs_agent", "online_pvp", "online_pvp_ranked"}:
                return "Unknown game mode"
            if not self.config["features"].get(mode, False):
                return f"Feature {mode} is disabled"
            if mode in {"online_pvp", "online_pvp_ranked"}:
                return "Online matches must be created through matchmaking"
            difficulty = data.get("difficulty")
            if mode == "local_vs_agent" and difficulty not in self.config.get("agent_difficulties_enabled", []):
                return "Agent difficulty is not enabled"
        return None

    async def _consume_event(self, message: aio_pika.IncomingMessage) -> None:
        async with message.process(requeue=False):
            try:
                event = json.loads(message.body)
                event_type = event["event_type"]
                payload = event.get("payload", {})
            except (json.JSONDecodeError, KeyError, TypeError):
                logger.warning("Discarding malformed event on %s", message.routing_key)
                return

            request_id = event.get("request_id")
            pending = self.pending.pop(request_id, None) if request_id else None
            connection_id = pending.connection_id if pending else event.get("actor", {}).get("connection_id")
            if event_type in {"auth.login.succeeded", "auth.token.validated"} and connection_id:
                user_id = payload.get("user_id")
                if user_id:
                    self.user_connections[str(user_id)] = connection_id
                    self.connection_users[connection_id] = str(user_id)
                    if payload.get("username"):
                        self.connection_usernames[connection_id] = str(payload["username"])

            recipients: set[str] = {connection_id} if connection_id else set()
            participants = payload.get("participants", [])
            for participant in participants if isinstance(participants, list) else []:
                owner = self.user_connections.get(str(participant.get("user_id")))
                if owner:
                    recipients.add(owner)
            match_id = payload.get("match_id")
            if match_id and participants:
                self.match_connections.setdefault(str(match_id), set()).update(recipients)
            if match_id:
                recipients.update(self.match_connections.get(str(match_id), set()))

            recipients.intersection_update(self.connections)
            if not recipients:
                logger.debug("No connected client for event %s", event_type)
                return
            frame = {"type": event_type, "request_id": request_id, "data": payload}
            await asyncio.gather(*(self._send(recipient, frame) for recipient in recipients))
            if event_type.endswith(".match.finished") or event_type.endswith(".match.abandoned"):
                self.match_connections.pop(str(match_id), None)

    async def _sweep_pending(self) -> None:
        interval = self.config.get("pending_request_sweeper_interval_ms", 1000) / 1000
        timeout_ms = self.config["pending_request_timeout_ms"]
        while True:
            await asyncio.sleep(interval)
            now = asyncio.get_running_loop().time()
            expired = [(key, value) for key, value in self.pending.items() if value.deadline <= now]
            for request_id, pending in expired:
                self.pending.pop(request_id, None)
                await self._send(
                    pending.connection_id,
                    {
                        "type": "server.timeout",
                        "request_id": request_id,
                        "data": {
                            "original_type": pending.original_type,
                            "timeout_ms": timeout_ms,
                            "message": "No result event arrived before the deadline",
                        },
                    },
                )

    async def _send_error(self, connection_id: str, request_id: Any, code: str, message: str) -> None:
        await self._send(
            connection_id,
            {"type": "server.error", "request_id": request_id, "data": {"code": code, "message": message}},
        )

    async def _send(self, connection_id: str, frame: dict[str, Any]) -> None:
        websocket = self.connections.get(connection_id)
        if not websocket:
            return
        try:
            await websocket.send_json(frame)
        except Exception:
            self.disconnect_client(connection_id)


gateway = Gateway(CONFIG)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await gateway.start()
    yield
    await gateway.stop()


app = FastAPI(title="Adaptive Wargame WebSocket Service", lifespan=lifespan)
health_app = FastAPI(title="Adaptive Wargame WebSocket Service Health")


def health_payload() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "websocket-service",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def readiness_response() -> JSONResponse:
    ready = gateway.broker_ready
    body = {
        "status": "ready" if ready else "not_ready",
        "service": "websocket-service",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "checks": {"rabbitmq": "ok" if ready else "down", "websocket_listener": "ok"},
    }
    return JSONResponse(body, status_code=200 if ready else 503)


@app.get("/health")
@health_app.get("/health")
async def health() -> dict[str, str]:
    return health_payload()


@app.get("/ready")
@health_app.get("/ready")
async def ready() -> JSONResponse:
    return readiness_response()


@app.websocket(CONFIG["server"].get("path", "/ws"))
async def websocket_endpoint(websocket: WebSocket) -> None:
    connection_id = await gateway.connect_client(websocket)
    if not connection_id:
        return
    try:
        while True:
            await gateway.handle_frame(connection_id, await websocket.receive_json())
    except WebSocketDisconnect:
        pass
    except ValueError:
        await gateway._send_error(connection_id, None, "invalid_json", "Frame must contain valid JSON")
    finally:
        gateway.disconnect_client(connection_id)


async def serve() -> None:
    server = CONFIG["server"]
    ws_server = uvicorn.Server(
        uvicorn.Config(app, host=server["host"], port=server["port"], lifespan="on")
    )
    health_server = uvicorn.Server(
        uvicorn.Config(
            health_app,
            host=server["host"],
            port=server.get("health_port", server["port"]),
            lifespan="off",
        )
    )
    await asyncio.gather(ws_server.serve(), health_server.serve())


if __name__ == "__main__":
    asyncio.run(serve())
