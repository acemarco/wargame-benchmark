import asyncio
import hashlib
import json
import logging
import os
import re
import secrets
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import aio_pika
import asyncpg
import jwt
from fastapi import FastAPI, Response
from jsonschema import Draft202012Validator
from passlib.context import CryptContext

SERVICE = "authentication"
CONFIG_PATH = os.getenv("CONFIG_PATH", "/app/config/config.json")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,32}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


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


def envelope(event_type: str, payload: dict[str, Any], source: dict[str, Any]) -> dict[str, Any]:
    result = {
        "schema_version": "1.0.0",
        "event_id": str(uuid4()),
        "event_type": event_type,
        "occurred_at": iso(),
        "payload": payload,
    }
    if source.get("request_id"):
        result["request_id"] = source["request_id"]
    if source.get("actor"):
        result["actor"] = source["actor"]
    return result


class Runtime:
    def __init__(self, config: dict[str, Any]):
        self.config = config
        self.pool: asyncpg.Pool | None = None
        self.connection: aio_pika.RobustConnection | None = None
        self.channel: aio_pika.abc.AbstractChannel | None = None
        self.exchange: aio_pika.abc.AbstractExchange | None = None
        self.publisher_task: asyncio.Task | None = None
        self.passwords = CryptContext(
            schemes=["bcrypt_sha256"], bcrypt_sha256__rounds=config["password_policy"]["bcrypt_cost"]
        )
        self.secret = ""
        self.attempts: dict[str, deque[float]] = defaultdict(deque)
        self.attempt_lock = asyncio.Lock()

    async def start(self) -> None:
        db = self.config["database"]
        self.pool = await asyncpg.create_pool(
            dsn=db["url"], min_size=db.get("pool_min", 2), max_size=db.get("pool_max", 10)
        )
        await self.init_schema()
        self.secret = Path(self.config["jwt"]["secret_file"]).read_text().strip()
        if len(self.secret) < 32:
            raise ValueError("JWT secret must contain at least 32 characters")
        rabbit = self.config["rabbitmq"]
        self.connection = await aio_pika.connect_robust(
            rabbit["url"], heartbeat=rabbit.get("connection_heartbeat_seconds", 30)
        )
        self.channel = await self.connection.channel()
        await self.channel.set_qos(prefetch_count=rabbit.get("prefetch_count", 20))
        self.exchange = await self.channel.declare_exchange(
            rabbit["exchange"], aio_pika.ExchangeType.TOPIC, durable=True
        )
        await self.channel.declare_exchange(
            rabbit.get("dead_letter_exchange", "wargame.events.dlx"),
            aio_pika.ExchangeType.TOPIC,
            durable=True,
        )
        queue = await self.channel.declare_queue(
            rabbit["queue_name"],
            durable=True,
            arguments={
                "x-dead-letter-exchange": rabbit.get("dead_letter_exchange", "wargame.events.dlx"),
                "x-dead-letter-routing-key": "authentication.dlq",
            },
        )
        for key in ("auth.login.requested", "auth.register.requested", "auth.token.validate.requested"):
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
            CREATE TABLE IF NOT EXISTS users (
                id uuid PRIMARY KEY, username text NOT NULL, username_key text NOT NULL UNIQUE,
                email text, password_hash text NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
            );
            CREATE UNIQUE INDEX IF NOT EXISTS users_email_key
                ON users (lower(email)) WHERE email IS NOT NULL;
            CREATE TABLE IF NOT EXISTS refresh_tokens (
                token_hash text PRIMARY KEY, user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                expires_at timestamptz NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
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

    async def limited(self, kind: str, key: str, limit: int, seconds: int) -> bool:
        now = asyncio.get_running_loop().time()
        bucket_key = f"{kind}:{key.lower()}"
        async with self.attempt_lock:
            bucket = self.attempts[bucket_key]
            while bucket and bucket[0] <= now - seconds:
                bucket.popleft()
            if len(bucket) >= limit:
                return True
            bucket.append(now)
            return False

    async def consume(self, message: aio_pika.IncomingMessage) -> None:
        async with message.process(requeue=False):
            event = json.loads(message.body)
            event_id = str(UUID(event["event_id"]))
            event_type = event["event_type"]
            if event_type != message.routing_key or event.get("schema_version") != "1.0.0":
                raise ValueError("invalid event envelope")
            if event_type == "auth.register.requested":
                await self.register(event_id, event)
            elif event_type == "auth.login.requested":
                await self.login(event_id, event)
            elif event_type == "auth.token.validate.requested":
                await self.validate(event_id, event)

    async def queue_result(
        self, conn: asyncpg.Connection, source: dict[str, Any],
        event_type: str, payload: dict[str, Any]
    ) -> None:
        body = envelope(event_type, payload, source)
        await conn.execute(
            "INSERT INTO outbox(event_id, routing_key, body) VALUES($1, $2, $3::jsonb)",
            UUID(body["event_id"]), event_type, json.dumps(body),
        )

    async def unseen(self, conn: asyncpg.Connection, event_id: str) -> bool:
        return await conn.fetchval(
            "INSERT INTO processed_events(event_id) VALUES($1) ON CONFLICT DO NOTHING RETURNING true",
            UUID(event_id),
        ) is True

    async def register(self, event_id: str, event: dict[str, Any]) -> None:
        assert self.pool
        payload = event.get("payload", {})
        username, password, email = payload.get("username"), payload.get("password"), payload.get("email")
        limits = self.config["rate_limiting"]
        if not isinstance(username, str) or await self.limited(
            "register", username or "invalid", limits["register_attempts_per_hour"], 3600
        ):
            result = ("auth.register.failed", {"reason": "rate_limited"})
        else:
            error = self.password_error(password)
            if not USERNAME_RE.fullmatch(username):
                result = ("auth.register.failed", {"reason": "username_taken", "message": "invalid username"})
            elif error:
                result = ("auth.register.failed", {"reason": "invalid_password", "message": error})
            elif email is not None and (not isinstance(email, str) or not EMAIL_RE.fullmatch(email)):
                result = ("auth.register.failed", {"reason": "invalid_email"})
            else:
                password_hash = await asyncio.to_thread(self.passwords.hash, password)
                user_id = uuid4()
                async with self.pool.acquire() as conn, conn.transaction():
                    if not await self.unseen(conn, event_id):
                        return
                    inserted = await conn.fetchval(
                        """INSERT INTO users(id, username, username_key, email, password_hash)
                           VALUES($1,$2,$3,$4,$5) ON CONFLICT DO NOTHING RETURNING id""",
                        user_id, username, username.lower(), email, password_hash,
                    )
                    if inserted:
                        await self.queue_result(conn, event, "auth.register.succeeded", {
                            "user_id": str(user_id), "username": username
                        })
                    else:
                        await self.queue_result(conn, event, "auth.register.failed", {
                            "reason": "username_taken", "message": "username or email already registered"
                        })
                return
        async with self.pool.acquire() as conn, conn.transaction():
            if await self.unseen(conn, event_id):
                await self.queue_result(conn, event, *result)

    def password_error(self, password: Any) -> str | None:
        policy = self.config["password_policy"]
        if not isinstance(password, str) or not policy["min_length"] <= len(password) <= 128:
            return f"password must be {policy['min_length']}-128 characters"
        if policy.get("require_uppercase") and not any(c.isupper() for c in password):
            return "password must contain an uppercase character"
        if policy.get("require_digit") and not any(c.isdigit() for c in password):
            return "password must contain a digit"
        if policy.get("require_symbol") and not any(not c.isalnum() for c in password):
            return "password must contain a symbol"
        return None

    async def login(self, event_id: str, event: dict[str, Any]) -> None:
        assert self.pool
        payload = event.get("payload", {})
        username, password = payload.get("username"), payload.get("password")
        limits = self.config["rate_limiting"]
        blocked = not isinstance(username, str) or await self.limited(
            "login", username or "invalid", limits["login_attempts_per_minute"], 60
        )
        async with self.pool.acquire() as conn:
            if await conn.fetchval("SELECT 1 FROM processed_events WHERE event_id=$1", UUID(event_id)):
                return
            user = None if blocked else await conn.fetchrow(
                "SELECT id, username, password_hash FROM users WHERE username_key=$1", username.lower()
            )
            valid = bool(user and isinstance(password, str) and await asyncio.to_thread(
                self.passwords.verify, password, user["password_hash"]
            ))
            async with conn.transaction():
                if not await self.unseen(conn, event_id):
                    return
                if blocked:
                    await self.queue_result(conn, event, "auth.login.failed", {"reason": "rate_limited"})
                elif not valid:
                    await self.queue_result(conn, event, "auth.login.failed", {
                        "reason": "invalid_credentials", "message": "invalid username or password"
                    })
                else:
                    expires = utcnow() + timedelta(seconds=self.config["jwt"]["access_token_ttl_seconds"])
                    token = jwt.encode({
                        "sub": str(user["id"]), "username": user["username"],
                        "iss": self.config["jwt"]["issuer"], "iat": utcnow(), "exp": expires,
                    }, self.secret, algorithm="HS256")
                    refresh = secrets.token_urlsafe(48)
                    refresh_expires = utcnow() + timedelta(seconds=self.config["jwt"]["refresh_token_ttl_seconds"])
                    await conn.execute(
                        "INSERT INTO refresh_tokens(token_hash,user_id,expires_at) VALUES($1,$2,$3)",
                        hashlib.sha256(refresh.encode()).hexdigest(), user["id"], refresh_expires,
                    )
                    await self.queue_result(conn, event, "auth.login.succeeded", {
                        "user_id": str(user["id"]), "username": user["username"],
                        "access_token": token, "refresh_token": refresh, "expires_at": iso(expires),
                    })

    async def validate(self, event_id: str, event: dict[str, Any]) -> None:
        assert self.pool
        token = event.get("payload", {}).get("access_token")
        result_type, result_payload = "auth.token.rejected", {"reason": "malformed"}
        try:
            claims = jwt.decode(token, self.secret, algorithms=["HS256"], issuer=self.config["jwt"]["issuer"])
            user_id = UUID(claims["sub"])
            async with self.pool.acquire() as conn:
                user = await conn.fetchrow("SELECT username FROM users WHERE id=$1", user_id)
            if user:
                result_type, result_payload = "auth.token.validated", {
                    "user_id": str(user_id), "username": user["username"],
                    "expires_at": iso(datetime.fromtimestamp(claims["exp"], timezone.utc)),
                }
            else:
                result_payload = {"reason": "unknown_user"}
        except jwt.ExpiredSignatureError:
            result_payload = {"reason": "expired"}
        except jwt.InvalidSignatureError:
            result_payload = {"reason": "bad_signature"}
        except (jwt.InvalidTokenError, TypeError, ValueError, KeyError):
            pass
        async with self.pool.acquire() as conn, conn.transaction():
            if await self.unseen(conn, event_id):
                await self.queue_result(conn, event, result_type, result_payload)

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


app = FastAPI(title="Authentication Service", lifespan=lifespan)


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
