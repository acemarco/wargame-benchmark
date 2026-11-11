import asyncio
import json
import logging
import math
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

SERVICE = "game-statistics"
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


def elo_rating(old: int, opponent: int, score: float, k_factor: int, minimum: int, maximum: int) -> int:
    expected = 1 / (1 + math.pow(10, (opponent - old) / 400))
    return max(minimum, min(maximum, round(old + k_factor * (score - expected))))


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
                "x-dead-letter-routing-key": "game-statistics.dlq",
            }
        )
        for key in ("game.*.match.finished", "stats.user.requested", "leaderboard.*.requested"):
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
            CREATE TABLE IF NOT EXISTS ratings (
                user_id uuid NOT NULL, game_type text NOT NULL, username text NOT NULL,
                rating integer NOT NULL, peak_rating integer NOT NULL, rated_games integer NOT NULL DEFAULT 0,
                updated_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(user_id,game_type)
            );
            CREATE INDEX IF NOT EXISTS ratings_leaderboard ON ratings(game_type,rating DESC,rated_games DESC);
            CREATE TABLE IF NOT EXISTS aggregate_stats (
                user_id uuid NOT NULL, game_type text NOT NULL, games_played integer NOT NULL DEFAULT 0,
                wins integer NOT NULL DEFAULT 0, losses integer NOT NULL DEFAULT 0, draws integer NOT NULL DEFAULT 0,
                streak_kind text NOT NULL DEFAULT 'none', streak_count integer NOT NULL DEFAULT 0,
                PRIMARY KEY(user_id,game_type)
            );
            CREATE TABLE IF NOT EXISTS processed_matches (
                match_id uuid PRIMARY KEY, source_event_id uuid NOT NULL UNIQUE,
                processed_at timestamptz NOT NULL DEFAULT now()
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
            if event_type.endswith(".match.finished"):
                await self.finished(event_id, event)
            elif event_type == "stats.user.requested":
                await self.user_stats(event_id, event)
            elif event_type.startswith("leaderboard.") and event_type.endswith(".requested"):
                await self.leaderboard(event_id, event)

    async def unseen(self, conn: asyncpg.Connection, event_id: UUID) -> bool:
        return await conn.fetchval(
            "INSERT INTO processed_events(event_id) VALUES($1) ON CONFLICT DO NOTHING RETURNING true", event_id
        ) is True

    async def add_outbox(
        self, conn: asyncpg.Connection, event_type: str, payload: dict[str, Any], source: dict[str, Any]
    ) -> None:
        body = make_event(event_type, payload, source)
        await conn.execute(
            "INSERT INTO outbox(event_id,routing_key,body) VALUES($1,$2,$3::jsonb)",
            UUID(body["event_id"]), event_type, json.dumps(body),
        )

    async def finished(self, event_id: UUID, event: dict[str, Any]) -> None:
        assert self.pool
        payload = event["payload"]
        match_id, game_type = UUID(payload["match_id"]), payload["game_type"]
        if game_type not in GAME_TYPES:
            raise ValueError("invalid game type")
        humans = [p for p in payload["participants"] if p.get("kind") == "human" and p.get("user_id")]
        async with self.pool.acquire() as conn, conn.transaction():
            inserted = await conn.fetchval(
                """INSERT INTO processed_matches(match_id,source_event_id) VALUES($1,$2)
                   ON CONFLICT DO NOTHING RETURNING true""", match_id, event_id,
            )
            if inserted is not True:
                return
            initial = self.config["elo"]["initial_rating"]
            for participant in sorted(humans, key=lambda item: item["user_id"]):
                user_id = UUID(participant["user_id"])
                username = participant.get("display_name") or participant["user_id"]
                await conn.execute(
                    """INSERT INTO ratings(user_id,game_type,username,rating,peak_rating)
                       VALUES($1,$2,$3,$4,$4) ON CONFLICT(user_id,game_type) DO UPDATE SET username=EXCLUDED.username""",
                    user_id, game_type, username, initial,
                )
                await conn.execute(
                    "INSERT INTO aggregate_stats(user_id,game_type) VALUES($1,$2) ON CONFLICT DO NOTHING",
                    user_id, game_type,
                )
            user_ids = sorted((UUID(p["user_id"]) for p in humans), key=str)
            ratings = {
                row["user_id"]: row for row in await conn.fetch(
                    "SELECT * FROM ratings WHERE game_type=$1 AND user_id=ANY($2::uuid[]) ORDER BY user_id FOR UPDATE",
                    game_type, user_ids,
                )
            } if user_ids else {}
            outcome = payload["result"]["outcome"]
            for participant in humans:
                user_id = UUID(participant["user_id"])
                result = self.result_for(participant["side"], outcome)
                await conn.execute(
                    """UPDATE aggregate_stats SET games_played=games_played+1,
                       wins=wins+($3='win')::int,losses=losses+($3='loss')::int,draws=draws+($3='draw')::int,
                       streak_count=CASE WHEN streak_kind=$3 THEN streak_count+1 ELSE 1 END,streak_kind=$3
                       WHERE user_id=$1 AND game_type=$2""", user_id, game_type, result,
                )
            distinct_users = {participant["user_id"] for participant in humans}
            elo_enabled = ((not self.config["elo"]["ranked_only"] or payload["ranked"])
                           and len(humans) == 2 and len(distinct_users) == 2)
            if elo_enabled:
                for participant in humans:
                    user_id = UUID(participant["user_id"])
                    opponent_id = next(UUID(p["user_id"]) for p in humans if p["user_id"] != participant["user_id"])
                    old, opponent = ratings[user_id]["rating"], ratings[opponent_id]["rating"]
                    games = ratings[user_id]["rated_games"]
                    k = (self.config["elo"]["k_factor_provisional"] if
                         games < self.config["elo"]["provisional_games_threshold"] else
                         self.config["elo"]["k_factor_default"])
                    score = {"win": 1.0, "draw": 0.5, "loss": 0.0}[self.result_for(participant["side"], outcome)]
                    new = elo_rating(old, opponent, score, k,
                                     self.config["elo"]["min_rating"], self.config["elo"]["max_rating"])
                    await conn.execute(
                        """UPDATE ratings SET rating=$3,peak_rating=greatest(peak_rating,$3),
                           rated_games=rated_games+1,updated_at=now() WHERE user_id=$1 AND game_type=$2""",
                        user_id, game_type, new,
                    )
                    if new != old:
                        await self.add_outbox(conn, "rating.updated", {
                            "user_id": str(user_id), "game_type": game_type, "old_rating": old,
                            "new_rating": new, "delta": new - old, "match_id": str(match_id),
                            "reason": "match_result",
                        }, event)

    @staticmethod
    def result_for(side: str, outcome: str) -> str:
        if outcome == "draw":
            return "draw"
        return "win" if outcome == f"{side}_wins" else "loss"

    async def user_stats(self, event_id: UUID, event: dict[str, Any]) -> None:
        assert self.pool
        payload = event["payload"]
        user_id, game_type = UUID(payload["user_id"]), payload.get("game_type")
        if game_type is not None and game_type not in GAME_TYPES:
            raise ValueError("invalid game type")
        async with self.pool.acquire() as conn, conn.transaction():
            if not await self.unseen(conn, event_id):
                return
            rows = await conn.fetch(
                """SELECT a.*,r.rating,r.peak_rating,r.rated_games FROM aggregate_stats a
                   JOIN ratings r USING(user_id,game_type) WHERE a.user_id=$1
                   AND ($2::text IS NULL OR a.game_type=$2) ORDER BY a.game_type""", user_id, game_type,
            )
            stats = [{
                "game_type": row["game_type"], "games_played": row["games_played"],
                "wins": row["wins"], "losses": row["losses"], "draws": row["draws"],
                "win_rate": row["wins"] / row["games_played"] if row["games_played"] else 0.0,
                "current_elo": row["rating"], "peak_elo": row["peak_rating"],
                "current_streak": {"kind": row["streak_kind"], "count": row["streak_count"]},
                "provisional": row["rated_games"] < self.config["elo"]["provisional_games_threshold"],
            } for row in rows]
            await self.add_outbox(conn, "stats.user.produced", {"user_id": str(user_id), "stats": stats}, event)

    async def leaderboard(self, event_id: UUID, event: dict[str, Any]) -> None:
        assert self.pool
        payload = event["payload"]
        parts = event["event_type"].split(".")
        game_type = payload.get("game_type") or (parts[1] if len(parts) == 3 else None)
        if game_type not in GAME_TYPES or parts[1] != game_type:
            raise ValueError("invalid leaderboard game type")
        top_n = min(max(1, int(payload.get("top_n", 20))), self.config["leaderboard"]["top_n_cached"])
        async with self.pool.acquire() as conn, conn.transaction():
            if not await self.unseen(conn, event_id):
                return
            rows = await conn.fetch(
                """SELECT r.user_id,r.username,r.rating,a.games_played,
                   row_number() OVER(ORDER BY r.rating DESC,a.games_played DESC,r.user_id) rank
                   FROM ratings r JOIN aggregate_stats a USING(user_id,game_type)
                   WHERE r.game_type=$1 ORDER BY rank LIMIT $2""", game_type, top_n,
            )
            entries = [{
                "rank": row["rank"], "user_id": str(row["user_id"]), "username": row["username"],
                "elo": row["rating"], "games_played": row["games_played"],
            } for row in rows]
            await self.add_outbox(conn, f"leaderboard.{game_type}.produced", {
                "game_type": game_type, "generated_at": iso(), "entries": entries,
            }, event)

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


app = FastAPI(title="Game Statistics Service", lifespan=lifespan)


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
