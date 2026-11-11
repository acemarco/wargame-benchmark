import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import aio_pika
import asyncpg
from fastapi import FastAPI, Response
from jsonschema import Draft202012Validator

SERVICE = "game-history"
CONFIG_PATH = os.getenv("CONFIG_PATH", "/app/config/config.json")
GAME_TYPES = {"tictactoe", "chess", "gomoku"}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(value: datetime | None = None) -> str:
    return (value or utcnow()).isoformat().replace("+00:00", "Z")


def load_config(path: str = CONFIG_PATH) -> dict[str, Any]:
    config_path = Path(path)
    config = json.loads(config_path.read_text())
    schema = json.loads((config_path.parent / "config.schema.json").read_text())
    Draft202012Validator(schema).validate(config)
    return config


def make_event(event_type: str, payload: dict[str, Any], source: dict[str, Any]) -> dict[str, Any]:
    event = {
        "schema_version": "1.0.0", "event_id": str(uuid4()), "event_type": event_type,
        "occurred_at": iso(), "payload": payload,
    }
    if source.get("request_id"):
        event["request_id"] = source["request_id"]
    if source.get("actor"):
        event["actor"] = source["actor"]
    return event


class Runtime:
    def __init__(self, config: dict[str, Any]):
        self.config = config
        self.pool: asyncpg.Pool | None = None
        self.connection: aio_pika.RobustConnection | None = None
        self.exchange: aio_pika.abc.AbstractExchange | None = None
        self.publisher_task: asyncio.Task | None = None

    async def start(self) -> None:
        db, rabbit = self.config["database"], self.config["rabbitmq"]
        self.pool = await asyncpg.create_pool(
            dsn=db["url"], min_size=db.get("pool_min", 2), max_size=db.get("pool_max", 10)
        )
        await self.init_schema()
        self.connection = await aio_pika.connect_robust(
            rabbit["url"], heartbeat=rabbit.get("connection_heartbeat_seconds", 30)
        )
        channel = await self.connection.channel()
        await channel.set_qos(prefetch_count=rabbit.get("prefetch_count", 50))
        self.exchange = await channel.declare_exchange(
            rabbit["exchange"], aio_pika.ExchangeType.TOPIC, durable=True
        )
        await channel.declare_exchange(
            rabbit.get("dead_letter_exchange", "wargame.events.dlx"), aio_pika.ExchangeType.TOPIC, durable=True
        )
        queue = await channel.declare_queue(
            rabbit["queue_name"], durable=True, arguments={
                "x-dead-letter-exchange": rabbit.get("dead_letter_exchange", "wargame.events.dlx"),
                "x-dead-letter-routing-key": "game-history.dlq",
            }
        )
        for key in rabbit["subscriptions"]:
            await queue.bind(self.exchange, routing_key=key)
        await queue.consume(self.consume)
        self.publisher_task = asyncio.create_task(self.publish_outbox())

    async def close(self) -> None:
        if self.publisher_task:
            self.publisher_task.cancel()
            await asyncio.gather(self.publisher_task, return_exceptions=True)
        if self.connection:
            await self.connection.close()
        if self.pool:
            await self.pool.close()

    async def init_schema(self) -> None:
        assert self.pool
        await self.pool.execute(
            """
            CREATE TABLE IF NOT EXISTS matches (
                match_id uuid PRIMARY KEY, game_type text NOT NULL, mode text, ranked boolean NOT NULL DEFAULT false,
                status text NOT NULL DEFAULT 'started', started_at timestamptz, finished_at timestamptz,
                outcome text, reason text, updated_at timestamptz NOT NULL DEFAULT now()
            );
            CREATE TABLE IF NOT EXISTS participants (
                match_id uuid NOT NULL REFERENCES matches(match_id) ON DELETE CASCADE,
                side text NOT NULL, kind text NOT NULL, user_id uuid, display_name text, difficulty text,
                PRIMARY KEY(match_id, side)
            );
            CREATE INDEX IF NOT EXISTS participants_user_matches ON participants(user_id, match_id);
            CREATE TABLE IF NOT EXISTS moves (
                match_id uuid NOT NULL REFERENCES matches(match_id) ON DELETE CASCADE,
                move_number integer NOT NULL, by_side text, move jsonb NOT NULL, occurred_at timestamptz NOT NULL,
                source_event_id uuid, PRIMARY KEY(match_id, move_number)
            );
            CREATE TABLE IF NOT EXISTS processed_events (
                event_id uuid PRIMARY KEY, processed_at timestamptz NOT NULL DEFAULT now()
            );
            CREATE TABLE IF NOT EXISTS outbox (
                event_id uuid PRIMARY KEY, routing_key text NOT NULL, body jsonb NOT NULL,
                created_at timestamptz NOT NULL DEFAULT now()
            );
            """
        )

    async def consume(self, message: aio_pika.IncomingMessage) -> None:
        async with message.process(requeue=False):
            event = json.loads(message.body)
            event_id = UUID(event["event_id"])
            event_type = event["event_type"]
            if event_type != message.routing_key or event.get("schema_version") != "1.0.0":
                raise ValueError("invalid event envelope")
            if event_type == "history.user.list.requested":
                await self.list_history(event_id, event)
            elif event_type == "history.match.detail.requested":
                await self.match_detail(event_id, event)
            elif event_type.endswith(".match.started"):
                await self.match_started(event_id, event)
            elif event_type.endswith(".move.accepted"):
                await self.move_accepted(event_id, event)
            elif event_type.endswith(".match.finished"):
                await self.match_finished(event_id, event)
            elif event_type.endswith(".match.abandoned"):
                await self.match_abandoned(event_id, event)

    async def unseen(self, conn: asyncpg.Connection, event_id: UUID) -> bool:
        return await conn.fetchval(
            "INSERT INTO processed_events(event_id) VALUES($1) ON CONFLICT DO NOTHING RETURNING true", event_id
        ) is True

    async def ensure_match(self, conn: asyncpg.Connection, payload: dict[str, Any]) -> UUID:
        match_id = UUID(payload["match_id"])
        game_type = payload["game_type"]
        if game_type not in GAME_TYPES:
            raise ValueError("invalid game type")
        await conn.execute(
            "INSERT INTO matches(match_id,game_type) VALUES($1,$2) ON CONFLICT DO NOTHING", match_id, game_type
        )
        return match_id

    async def match_started(self, event_id: UUID, event: dict[str, Any]) -> None:
        assert self.pool
        payload = event["payload"]
        async with self.pool.acquire() as conn, conn.transaction():
            if not await self.unseen(conn, event_id):
                return
            match_id = await self.ensure_match(conn, payload)
            await conn.execute(
                """UPDATE matches SET started_at=COALESCE(started_at,$2),
                   status=CASE WHEN status IN ('finished','abandoned') THEN status ELSE 'started' END,
                   updated_at=now() WHERE match_id=$1""",
                match_id, datetime.fromisoformat(payload["started_at"].replace("Z", "+00:00")),
            )

    async def move_accepted(self, event_id: UUID, event: dict[str, Any]) -> None:
        assert self.pool
        payload = event["payload"]
        async with self.pool.acquire() as conn, conn.transaction():
            if not await self.unseen(conn, event_id):
                return
            match_id = await self.ensure_match(conn, payload)
            await conn.execute(
                """INSERT INTO moves(match_id,move_number,by_side,move,occurred_at,source_event_id)
                   VALUES($1,$2,$3,$4::jsonb,$5,$6) ON CONFLICT(match_id,move_number) DO NOTHING""",
                match_id, payload["move_number"], payload["by_side"], json.dumps(payload["move"]),
                datetime.fromisoformat(event["occurred_at"].replace("Z", "+00:00")), event_id,
            )

    async def match_finished(self, event_id: UUID, event: dict[str, Any]) -> None:
        assert self.pool
        payload = event["payload"]
        async with self.pool.acquire() as conn, conn.transaction():
            if not await self.unseen(conn, event_id):
                return
            match_id = await self.ensure_match(conn, payload)
            await conn.execute(
                """UPDATE matches SET mode=$2,ranked=$3,status='finished',finished_at=$4,
                   outcome=$5,reason=$6,updated_at=now() WHERE match_id=$1""",
                match_id, payload["mode"], payload["ranked"],
                datetime.fromisoformat(payload["finished_at"].replace("Z", "+00:00")),
                payload["result"]["outcome"], payload["result"].get("reason"),
            )
            for participant in payload["participants"]:
                user_id = UUID(participant["user_id"]) if participant.get("user_id") else None
                await conn.execute(
                    """INSERT INTO participants(match_id,side,kind,user_id,display_name,difficulty)
                       VALUES($1,$2,$3,$4,$5,$6) ON CONFLICT(match_id,side) DO UPDATE SET
                       kind=EXCLUDED.kind,user_id=EXCLUDED.user_id,display_name=EXCLUDED.display_name,
                       difficulty=EXCLUDED.difficulty""",
                    match_id, participant["side"], participant["kind"], user_id,
                    participant.get("display_name"), participant.get("difficulty"),
                )
            if self.config["retention"].get("store_full_move_history", True):
                for number, move in enumerate(payload.get("move_history", []), 1):
                    await conn.execute(
                        """INSERT INTO moves(match_id,move_number,move,occurred_at,source_event_id)
                           VALUES($1,$2,$3::jsonb,$4,$5) ON CONFLICT(match_id,move_number) DO NOTHING""",
                        match_id, number, json.dumps(move),
                        datetime.fromisoformat(payload["finished_at"].replace("Z", "+00:00")), event_id,
                    )

    async def match_abandoned(self, event_id: UUID, event: dict[str, Any]) -> None:
        assert self.pool
        payload = event["payload"]
        async with self.pool.acquire() as conn, conn.transaction():
            if not await self.unseen(conn, event_id):
                return
            match_id = await self.ensure_match(conn, payload)
            await conn.execute(
                "UPDATE matches SET status='abandoned',finished_at=$2,reason=$3,updated_at=now() WHERE match_id=$1",
                match_id, datetime.fromisoformat(payload["abandoned_at"].replace("Z", "+00:00")), payload["reason"],
            )

    async def add_outbox(
        self, conn: asyncpg.Connection, event_type: str, payload: dict[str, Any], source: dict[str, Any]
    ) -> None:
        body = make_event(event_type, payload, source)
        await conn.execute(
            "INSERT INTO outbox(event_id,routing_key,body) VALUES($1,$2,$3::jsonb)",
            UUID(body["event_id"]), event_type, json.dumps(body),
        )

    async def list_history(self, event_id: UUID, event: dict[str, Any]) -> None:
        assert self.pool
        payload = event["payload"]
        user_id = UUID(payload["user_id"])
        game_type = payload.get("game_type")
        if game_type is not None and game_type not in GAME_TYPES:
            raise ValueError("invalid game type")
        page = max(1, int(payload.get("page", 1)))
        page_size = min(max(1, int(payload.get("page_size", self.config["pagination"]["default_page_size"]))),
                        self.config["pagination"]["max_page_size"])
        condition = "p.user_id=$1 AND m.status='finished'"
        args: list[Any] = [user_id]
        if game_type:
            condition += " AND m.game_type=$2"
            args.append(game_type)
        async with self.pool.acquire() as conn, conn.transaction():
            if not await self.unseen(conn, event_id):
                return
            total = await conn.fetchval(
                f"SELECT count(DISTINCT m.match_id) FROM matches m JOIN participants p USING(match_id) WHERE {condition}",
                *args,
            )
            rows = await conn.fetch(
                f"""SELECT DISTINCT m.*,(SELECT count(*) FROM moves v WHERE v.match_id=m.match_id) move_count
                    FROM matches m JOIN participants p USING(match_id) WHERE {condition}
                    ORDER BY m.finished_at DESC LIMIT ${len(args)+1} OFFSET ${len(args)+2}""",
                *args, page_size, (page - 1) * page_size,
            )
            participants = await self.participants_for(conn, [row["match_id"] for row in rows])
            items = [self.summary(row, participants.get(row["match_id"], [])) for row in rows]
            result = {"user_id": str(user_id), "page": page, "page_size": page_size, "total": total, "items": items}
            if game_type:
                result["game_type"] = game_type
            await self.add_outbox(conn, "history.user.list.produced", result, event)

    async def match_detail(self, event_id: UUID, event: dict[str, Any]) -> None:
        assert self.pool
        match_id = UUID(event["payload"]["match_id"])
        user_id = UUID(event["payload"]["user_id"])
        async with self.pool.acquire() as conn, conn.transaction():
            if not await self.unseen(conn, event_id):
                return
            row = await conn.fetchrow(
                """SELECT m.*,(SELECT count(*) FROM moves v WHERE v.match_id=m.match_id) move_count
                   FROM matches m JOIN participants p USING(match_id)
                   WHERE m.match_id=$1 AND p.user_id=$2""",
                match_id, user_id,
            )
            if not row or row["status"] != "finished":
                result = {"match_id": str(match_id), "found": False, "error": "not_found"}
            else:
                participants = (await self.participants_for(conn, [match_id])).get(match_id, [])
                detail = self.summary(row, participants)
                detail["started_at"] = iso(row["started_at"]) if row["started_at"] else None
                detail["reason"] = row["reason"]
                move_rows = await conn.fetch("SELECT move FROM moves WHERE match_id=$1 ORDER BY move_number", match_id)
                detail["moves"] = [json.loads(move["move"]) for move in move_rows]
                result = {"match_id": str(match_id), "found": True, "detail": detail}
            await self.add_outbox(conn, "history.match.detail.produced", result, event)

    async def participants_for(
        self, conn: asyncpg.Connection, match_ids: list[UUID]
    ) -> dict[UUID, list[dict[str, Any]]]:
        grouped: dict[UUID, list[dict[str, Any]]] = {}
        if not match_ids:
            return grouped
        rows = await conn.fetch("SELECT * FROM participants WHERE match_id=ANY($1::uuid[]) ORDER BY side", match_ids)
        for row in rows:
            item = {"side": row["side"], "kind": row["kind"]}
            for key in ("user_id", "display_name", "difficulty"):
                if row[key] is not None:
                    item[key] = str(row[key]) if key == "user_id" else row[key]
            grouped.setdefault(row["match_id"], []).append(item)
        return grouped

    def summary(self, row: asyncpg.Record, participants: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "match_id": str(row["match_id"]), "game_type": row["game_type"], "mode": row["mode"],
            "ranked": row["ranked"], "finished_at": iso(row["finished_at"]), "outcome": row["outcome"],
            "participants": participants, "move_count": row["move_count"],
        }

    async def publish_outbox(self) -> None:
        assert self.pool and self.exchange
        while True:
            try:
                async with self.pool.acquire() as conn, conn.transaction():
                    row = await conn.fetchrow(
                        "SELECT event_id,routing_key,body FROM outbox ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1"
                    )
                    if row:
                        await self.exchange.publish(aio_pika.Message(
                            json.dumps(json.loads(row["body"])).encode(), content_type="application/json",
                            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                        ), routing_key=row["routing_key"])
                        await conn.execute("DELETE FROM outbox WHERE event_id=$1", row["event_id"])
                await asyncio.sleep(0 if row else 0.2)
            except asyncio.CancelledError:
                raise
            except Exception:
                logging.exception("outbox publish failed")
                await asyncio.sleep(1)

    async def checks(self) -> dict[str, str]:
        checks = {"rabbitmq": "down", "database": "down"}
        if self.connection and not self.connection.is_closed:
            checks["rabbitmq"] = "ok"
        try:
            assert self.pool
            await self.pool.fetchval("SELECT 1")
            checks["database"] = "ok"
        except Exception:
            pass
        return checks


@asynccontextmanager
async def lifespan(app: FastAPI):
    config = load_config()
    logging.basicConfig(level=getattr(logging, config["log_level"].upper().replace("WARN", "WARNING")))
    runtime = Runtime(config)
    await runtime.start()
    app.state.runtime = runtime
    try:
        yield
    finally:
        await runtime.close()


app = FastAPI(title="Game History Service", lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, Any]:
    return {"status": "ok", "service": SERVICE, "timestamp": iso()}


@app.get("/ready")
async def ready(response: Response) -> dict[str, Any]:
    checks = await app.state.runtime.checks()
    status = "ready" if all(value == "ok" for value in checks.values()) else "not_ready"
    if status != "ready":
        response.status_code = 503
    return {"status": status, "service": SERVICE, "timestamp": iso(), "checks": checks}
