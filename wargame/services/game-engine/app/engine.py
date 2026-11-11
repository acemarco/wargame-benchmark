from __future__ import annotations

import json
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable
from uuid import uuid4

from redis.asyncio import Redis

from .rules import RuleError, apply_move, initial_state

Publisher = Callable[[str, dict[str, Any]], Awaitable[None]]
GAMES = {"tictactoe", "chess", "gomoku"}
MODES = {"local_pvp", "local_vs_agent", "online_pvp", "online_pvp_ranked"}


def now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def envelope(event_type: str, payload: dict[str, Any], source: dict[str, Any] | None = None) -> dict[str, Any]:
    event = {
        "schema_version": "1.0.0",
        "event_id": str(uuid4()),
        "event_type": event_type,
        "occurred_at": now(),
        "payload": payload,
    }
    if source:
        if source.get("request_id"):
            event["request_id"] = source["request_id"]
        if source.get("actor"):
            event["actor"] = source["actor"]
    return event


class GameEngine:
    def __init__(self, config: dict[str, Any], redis: Redis, publish: Publisher):
        self.config, self.redis, self.publish = config, redis, publish
        self.prefix = config["redis"].get("key_prefix", "game-engine:")
        self.ttl = config["redis"].get("live_match_ttl_seconds", 86400)

    def match_key(self, match_id: str) -> str:
        return f"{self.prefix}match:{match_id}"

    @asynccontextmanager
    async def _match_lock(self, match_id: str):
        lock = self.redis.lock(f"{self.prefix}lock:match:{match_id}", timeout=30, blocking_timeout=10)
        if not await lock.acquire():
            raise RuntimeError("could not acquire match lock")
        try:
            yield
        finally:
            await lock.release()

    async def handle(self, event: dict[str, Any]) -> None:
        event_type = event.get("event_type", "")
        if event_type.startswith("game.") and event_type.endswith(".match.create.requested"):
            await self.create_match(event)
        elif event_type.startswith("game.") and event_type.endswith(".move.submitted"):
            await self.submit_move(event, agent=False)
        elif event_type.startswith("agent.") and event_type.endswith(".move.decided"):
            await self.submit_move(event, agent=True)
        elif event_type.startswith("matchmaking.") and event_type.endswith(".queue.join.requested"):
            await self.join_queue(event)
        elif event_type.startswith("matchmaking.") and event_type.endswith(".queue.leave.requested"):
            await self.leave_queue(event)
        else:
            raise ValueError(f"unsupported event_type: {event_type}")

    async def create_match(self, source: dict[str, Any], *, match_id: str | None = None) -> dict[str, Any]:
        payload = source.get("payload", {})
        game_type, mode = payload.get("game_type"), payload.get("mode")
        if game_type not in GAMES or mode not in MODES:
            raise ValueError("invalid game_type or mode")
        settings = self.config["games"][game_type]
        if not settings["enabled"]:
            raise ValueError("game is disabled")
        if mode == "local_vs_agent" and not settings["allow_agent_opponent"]:
            raise ValueError("agent opponents are disabled")
        if mode.startswith("online_pvp") and not settings["allow_online_pvp"]:
            raise ValueError("online PvP is disabled")
        if mode == "online_pvp_ranked" and not settings["allow_ranked"]:
            raise ValueError("ranked play is disabled")
        difficulty = payload.get("difficulty", "medium")
        if mode == "local_vs_agent" and difficulty not in {"easy", "medium", "hard", "expert"}:
            raise ValueError("invalid agent difficulty")
        board_size = payload.get("board_size", settings["board_size"])
        if game_type != "gomoku":
            board_size = settings["board_size"]
        if game_type == "gomoku" and board_size not in (15, 19):
            raise ValueError("gomoku board_size must be 15 or 19")

        requesters = payload.get("requesters") or [{"kind": "human"}]
        if not isinstance(requesters, list) or not 1 <= len(requesters) <= 2:
            raise ValueError("requesters must contain one or two participants")
        if mode.startswith("online_pvp") and len(requesters) != 2:
            raise ValueError("online matches require two participants")
        participants = []
        for index in range(2):
            requester = requesters[index] if index < len(requesters) else {}
            kind = "agent" if mode == "local_vs_agent" and index == 1 else "human"
            participant = {"side": f"player_{index + 1}", "kind": kind}
            for field in ("user_id", "display_name"):
                if requester.get(field):
                    participant[field] = requester[field]
            if kind == "agent":
                participant["difficulty"] = difficulty
            participants.append(participant)
        created_at, match_id = now(), match_id or str(uuid4())
        match = {
            "match_id": match_id,
            "game_type": game_type,
            "mode": mode,
            "ranked": mode == "online_pvp_ranked",
            "participants": participants,
            "board_size": board_size,
            "board_state": initial_state(game_type, board_size),
            "to_move": "player_1",
            "move_count": 0,
            "move_history": [],
            "status": "active",
            "created_at": created_at,
            "started_at": created_at,
        }
        await self.redis.set(self.match_key(match_id), json.dumps(match), ex=self.ttl)
        await self._emit(f"game.{game_type}.match.created", {
            "match_id": match_id, "game_type": game_type, "mode": mode,
            "participants": participants, "board_size": board_size, "created_at": created_at,
        }, source)
        await self._emit(f"game.{game_type}.match.started", {
            "match_id": match_id, "game_type": game_type, "started_at": created_at, "to_move": "player_1",
        }, source)
        await self._request_agent_if_needed(match, source)
        return match

    async def submit_move(self, source: dict[str, Any], agent: bool) -> None:
        payload = source.get("payload", {})
        match_id = payload.get("match_id")
        game_type = payload.get("game_type") or source.get("event_type", "").split(".")[1]
        if not isinstance(match_id, str) or game_type not in GAMES:
            raise ValueError("invalid move event")
        async with self._match_lock(match_id):
            raw = await self.redis.get(self.match_key(match_id))
            if not raw:
                await self._reject(match_id, game_type, "match_not_found", "match does not exist", source)
                return
            match = json.loads(raw)
            if match["game_type"] != game_type:
                await self._reject(match_id, game_type, "match_not_found", "game type does not match", source)
                return
            if match["status"] != "active":
                await self._reject(match_id, game_type, "match_finished", "match has finished", source)
                return
            side = match["to_move"]
            participant = next(item for item in match["participants"] if item["side"] == side)
            submitted = payload.get("submitted_by", {})
            if agent:
                if participant["kind"] != "agent":
                    await self._reject(match_id, game_type, "not_your_turn", "no agent move is expected", source)
                    return
            else:
                claimed_side = submitted.get("side")
                user_id = submitted.get("user_id")
                if participant["kind"] != "human" or (claimed_side and claimed_side != side) or (participant.get("user_id") and user_id != participant["user_id"]):
                    await self._reject(match_id, game_type, "not_your_turn", "submitter does not own the active side", source)
                    return
            move = payload.get("move")
            try:
                board_state, result = apply_move(game_type, match["board_state"], side, move)
            except RuleError as exc:
                await self._reject(match_id, game_type, exc.reason, str(exc), source)
                return
            match["board_state"] = board_state
            match["move_count"] += 1
            match["move_history"].append(move)
            match["to_move"] = "none" if result else ("player_2" if side == "player_1" else "player_1")
            if result:
                match["status"] = "finished"
                match["finished_at"] = now()
                match["result"] = result
            await self.redis.set(self.match_key(match_id), json.dumps(match), ex=self.ttl)
            accepted = {
                "match_id": match_id, "game_type": game_type, "move": move,
                "move_number": match["move_count"], "by_side": side,
                "next_to_move": match["to_move"], "board_state": board_state,
            }
            await self._emit(f"game.{game_type}.move.accepted", accepted, source)
            await self._emit(f"game.{game_type}.state.updated", {
                "match_id": match_id, "game_type": game_type, "board_state": board_state,
                "to_move": match["to_move"], "move_count": match["move_count"],
            }, source)
            if result:
                await self._emit(f"game.{game_type}.match.finished", {
                    "match_id": match_id, "game_type": game_type, "mode": match["mode"],
                    "finished_at": match["finished_at"], "result": result,
                    "participants": match["participants"], "ranked": match["ranked"],
                    "move_history": match["move_history"],
                }, source)
            else:
                await self._request_agent_if_needed(match, source)

    async def _request_agent_if_needed(self, match: dict[str, Any], source: dict[str, Any]) -> None:
        participant = next(item for item in match["participants"] if item["side"] == match["to_move"])
        if participant["kind"] != "agent":
            return
        state = match["board_state"]
        payload = {
            "match_id": match["match_id"], "game_type": match["game_type"],
            "difficulty": participant.get("difficulty", "medium"), "board_state": state,
            "to_move": match["to_move"], "move_history": match["move_history"],
        }
        if match["game_type"] == "chess":
            payload["position_fen"] = state["position_fen"]
            payload["move_history"] = [move["uci"] for move in match["move_history"]]
        else:
            payload["board"] = state["board"]
            if match["game_type"] == "gomoku":
                payload["board_size"] = match["board_size"]
                payload["last_move"] = state.get("last_move")
        await self._emit(f"agent.{match['game_type']}.move.requested", payload, source)

    async def join_queue(self, source: dict[str, Any]) -> None:
        payload = source.get("payload", {})
        game_type, user_id = payload.get("game_type"), payload.get("user_id")
        ranked = bool(payload.get("ranked"))
        if game_type not in GAMES or not isinstance(user_id, str):
            raise ValueError("invalid matchmaking request")
        settings = self.config["games"][game_type]
        if not settings["enabled"] or not settings["allow_online_pvp"] or (ranked and not settings["allow_ranked"]):
            raise ValueError("requested matchmaking mode is disabled")
        key = f"{self.prefix}queue:{game_type}:{'ranked' if ranked else 'casual'}"
        lock = self.redis.lock(f"{key}:lock", timeout=10, blocking_timeout=5)
        async with lock:
            entries = [json.loads(item) for item in await self.redis.lrange(key, 0, -1)]
            entries = [item for item in entries if item["user_id"] != user_id]
            elo = payload.get("current_elo", 1200)
            if isinstance(elo, bool) or not isinstance(elo, int):
                raise ValueError("current_elo must be an integer")
            match_index = next((index for index, item in enumerate(entries) if self._elo_compatible(elo, item)), None)
            opponent = entries.pop(match_index) if match_index is not None else None
            await self.redis.delete(key)
            if entries:
                await self.redis.rpush(key, *(json.dumps(item) for item in entries))
            if opponent is None:
                ticket = {
                    "user_id": user_id,
                    "display_name": payload.get("display_name") or user_id,
                    "elo": elo,
                    "joined_at": now(),
                }
                await self.redis.rpush(key, json.dumps(ticket))
                await self.redis.expire(key, self.config["matchmaking"]["max_wait_seconds"])
                await self._emit(f"matchmaking.{game_type}.queued", {
                    "user_id": user_id, "game_type": game_type, "position": len(entries) + 1,
                    "estimated_wait_seconds": self.config["matchmaking"]["queue_check_interval_ms"] // 1000,
                }, source)
                return
        match_id = str(uuid4())
        mode = "online_pvp_ranked" if ranked else "online_pvp"
        create_source = {**source, "payload": {"game_type": game_type, "mode": mode, "requesters": [
            {
                "kind": "human",
                "user_id": opponent["user_id"],
                "display_name": opponent.get("display_name") or opponent["user_id"],
            },
            {
                "kind": "human",
                "user_id": user_id,
                "display_name": payload.get("display_name") or user_id,
            },
        ]}}
        match = await self.create_match(create_source, match_id=match_id)
        await self._emit(f"matchmaking.{game_type}.matched", {
            "game_type": game_type, "match_id": match_id, "participants": match["participants"], "ranked": ranked,
        }, source)

    async def leave_queue(self, source: dict[str, Any]) -> None:
        payload = source.get("payload", {})
        game_type, user_id = payload.get("game_type"), payload.get("user_id")
        if game_type not in GAMES or not isinstance(user_id, str):
            raise ValueError("invalid matchmaking leave request")
        for suffix in ("casual", "ranked"):
            key = f"{self.prefix}queue:{game_type}:{suffix}"
            lock = self.redis.lock(f"{key}:lock", timeout=10, blocking_timeout=5)
            async with lock:
                entries = [json.loads(item) for item in await self.redis.lrange(key, 0, -1)]
                await self.redis.delete(key)
                remaining = [item for item in entries if item["user_id"] != user_id]
                if remaining:
                    await self.redis.rpush(key, *(json.dumps(item) for item in remaining))

    def _elo_compatible(self, elo: int, candidate: dict[str, Any]) -> bool:
        joined_at = datetime.fromisoformat(candidate["joined_at"].replace("Z", "+00:00"))
        waited = max(0.0, (datetime.now(timezone.utc) - joined_at).total_seconds())
        settings = self.config["matchmaking"]
        gap = settings["max_elo_gap_initial"] + waited * settings["max_elo_gap_expansion_per_sec"]
        return abs(elo - candidate["elo"]) <= gap

    async def _reject(self, match_id: str, game_type: str, reason: str, message: str, source: dict[str, Any]) -> None:
        await self._emit(f"game.{game_type}.move.rejected", {
            "match_id": match_id, "game_type": game_type, "reason": reason, "message": message,
        }, source)

    async def _emit(self, event_type: str, payload: dict[str, Any], source: dict[str, Any]) -> None:
        await self.publish(event_type, envelope(event_type, payload, source))
