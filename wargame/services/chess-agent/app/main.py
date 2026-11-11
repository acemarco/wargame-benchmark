import asyncio
import json
import logging
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from uuid import uuid4

import aio_pika
from aio_pika import DeliveryMode, ExchangeType, Message
from fastapi import FastAPI, Response

from .config import load_config
from .strategy import choose_move

SERVICE, GAME = "chess-agent", "chess"
config = load_config()
logging.basicConfig(level=config["log_level"].upper())
log = logging.getLogger(SERVICE)
ready_state = False
connection = channel = exchange = task = None
semaphore = asyncio.Semaphore(config["agent"]["max_concurrent_requests"])


def timestamp():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


async def consumer_loop():
    global connection, channel, exchange, ready_state
    rabbit = config["rabbitmq"]
    while True:
        try:
            connection = await aio_pika.connect_robust(rabbit["url"], heartbeat=rabbit.get("connection_heartbeat_seconds", 30))
            channel = await connection.channel()
            await channel.set_qos(prefetch_count=rabbit.get("prefetch_count", 4))
            exchange = await channel.declare_exchange(rabbit["exchange"], ExchangeType.TOPIC, durable=True)
            dlx = await channel.declare_exchange(rabbit.get("dead_letter_exchange", "wargame.events.dlx"), ExchangeType.TOPIC, durable=True)
            queue = await channel.declare_queue(rabbit["queue_name"], durable=True, arguments={"x-dead-letter-exchange": dlx.name, "x-dead-letter-routing-key": f"{SERVICE}.dlq"})
            await queue.bind(exchange, f"agent.{GAME}.move.requested")
            ready_state = True

            async def callback(message: aio_pika.IncomingMessage):
                async with message.process(requeue=False), semaphore:
                    started = time.monotonic()
                    event = json.loads(message.body)
                    if event.get("event_type") != message.routing_key:
                        raise ValueError("event_type does not match routing key")
                    payload = event.get("payload", {})
                    level = config["difficulties"].get(payload.get("difficulty"))
                    if not level or not level["enabled"]:
                        raise ValueError("difficulty is disabled or invalid")
                    move, evaluation = await asyncio.wait_for(asyncio.to_thread(choose_move, payload.get("position_fen"), level, config["stockfish"]), config["agent"]["request_timeout_seconds"])
                    result_payload = {"match_id": payload["match_id"], "game_type": GAME, "move": move, "think_time_ms": int((time.monotonic() - started) * 1000)}
                    if evaluation is not None:
                        result_payload["evaluation_cp"] = evaluation
                    result = {"schema_version": "1.0.0", "event_id": str(uuid4()), "event_type": f"agent.{GAME}.move.decided", "occurred_at": timestamp(), "payload": result_payload}
                    if event.get("request_id"):
                        result["request_id"] = event["request_id"]
                    if event.get("actor"):
                        result["actor"] = event["actor"]
                    await exchange.publish(Message(json.dumps(result).encode(), content_type="application/json", delivery_mode=DeliveryMode.PERSISTENT), result["event_type"])

            await queue.consume(callback)
            await connection.closed()
        except asyncio.CancelledError:
            raise
        except Exception:
            ready_state = False
            log.exception("RabbitMQ consumer disconnected")
            await asyncio.sleep(2)


@asynccontextmanager
async def lifespan(app):
    global task
    task = asyncio.create_task(consumer_loop())
    yield
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    if connection:
        await connection.close()


app = FastAPI(title="Chess Agent Service", lifespan=lifespan)


@app.get("/health")
async def health():
    return {"status": "ok", "service": SERVICE, "timestamp": timestamp()}


@app.get("/ready")
async def ready(response: Response):
    if not ready_state:
        response.status_code = 503
    return {"status": "ready" if ready_state else "not_ready", "service": SERVICE, "timestamp": timestamp(), "checks": {"rabbitmq": "ok" if ready_state else "down"}}
