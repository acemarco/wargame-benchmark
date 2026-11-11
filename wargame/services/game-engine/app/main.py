import asyncio
import json
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import aio_pika
from aio_pika import DeliveryMode, ExchangeType, Message
from fastapi import FastAPI, Response
from redis.asyncio import Redis

from .config import load_config
from .engine import GameEngine

config = load_config()
logging.basicConfig(level=config["log_level"].upper())
log = logging.getLogger("game-engine")
state = {"rabbitmq": False, "redis": False}
connection = channel = exchange = consumer_task = None
redis = Redis.from_url(config["redis"]["url"], decode_responses=True)


async def publish(routing_key: str, event: dict) -> None:
    if exchange is None:
        raise RuntimeError("RabbitMQ is unavailable")
    await exchange.publish(Message(json.dumps(event).encode(), content_type="application/json", delivery_mode=DeliveryMode.PERSISTENT), routing_key)


async def consume() -> None:
    global connection, channel, exchange
    rabbit = config["rabbitmq"]
    while True:
        try:
            connection = await aio_pika.connect_robust(rabbit["url"], heartbeat=rabbit.get("connection_heartbeat_seconds", 30))
            channel = await connection.channel()
            await channel.set_qos(prefetch_count=rabbit.get("prefetch_count", 50))
            exchange = await channel.declare_exchange(rabbit["exchange"], ExchangeType.TOPIC, durable=True)
            dlx = await channel.declare_exchange(rabbit.get("dead_letter_exchange", "wargame.events.dlx"), ExchangeType.TOPIC, durable=True)
            queue = await channel.declare_queue(rabbit["queue_name"], durable=True, arguments={"x-dead-letter-exchange": dlx.name, "x-dead-letter-routing-key": "game-engine.dlq"})
            for binding in ("game.*.match.create.requested", "game.*.move.submitted", "agent.*.move.decided", "matchmaking.*.queue.join.requested", "matchmaking.*.queue.leave.requested"):
                await queue.bind(exchange, binding)
            state["rabbitmq"] = True
            engine = GameEngine(config, redis, publish)

            async def callback(message: aio_pika.IncomingMessage) -> None:
                async with message.process(requeue=False):
                    event = json.loads(message.body)
                    if event.get("event_type") != message.routing_key:
                        raise ValueError("event_type does not match routing key")
                    await engine.handle(event)

            await queue.consume(callback)
            await connection.closed()
        except asyncio.CancelledError:
            raise
        except Exception:
            state["rabbitmq"] = False
            log.exception("RabbitMQ consumer disconnected")
            await asyncio.sleep(2)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global consumer_task
    try:
        await redis.ping()
        state["redis"] = True
    except Exception:
        log.exception("Redis unavailable at startup")
    consumer_task = asyncio.create_task(consume())
    yield
    consumer_task.cancel()
    await asyncio.gather(consumer_task, return_exceptions=True)
    if connection:
        await connection.close()
    await redis.aclose()


app = FastAPI(title="Game Engine Service", lifespan=lifespan)


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


@app.get("/health")
async def health():
    return {"status": "ok", "service": "game-engine", "timestamp": timestamp()}


@app.get("/ready")
async def ready(response: Response):
    try:
        state["redis"] = bool(await redis.ping())
    except Exception:
        state["redis"] = False
    checks = {name: "ok" if value else "down" for name, value in state.items()}
    is_ready = all(state.values())
    if not is_ready:
        response.status_code = 503
    return {"status": "ready" if is_ready else "not_ready", "service": "game-engine", "timestamp": timestamp(), "checks": checks}
