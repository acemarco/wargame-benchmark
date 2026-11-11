# Adaptive Wargame — Architecture & Decision Log

## 1. Purpose

The Adaptive Wargame is a demonstration platform for TicTacToe, Chess, and GoMoku that showcases service isolation in a microservice architecture. The guiding principle is:

> **Services within the system are self-contained units; they work together without knowing each other.**

Every service owns its own configuration, its own data store, and its own API documentation. Cross-service coupling is minimised by using a shared event bus and fact-shaped messages.

## 2. High-level architecture

```
                      ┌─────────────────────────┐
                      │     Frontend (Vue)      │
                      │   adaptive UI, pulls    │
                      │   feature catalog on    │
                      │     connect             │
                      └───────────┬─────────────┘
                                  │ WebSocket (wss)
                                  ▼
                      ┌─────────────────────────┐
                      │   WebSocket Service     │  single replica
                      │   (single client entry) │  in-memory
                      │   request_id ↔ conn map │  pending map
                      └───────────┬─────────────┘
                                  │ AMQP
                                  ▼
          ┌───────────────────────────────────────────────┐
          │          RabbitMQ (topic exchange)             │
          │               wargame.events                   │
          │               wargame.events.dlx (DLX)         │
          └──┬────────┬────────┬────────┬────────┬────────┘
             │        │        │        │        │
             ▼        ▼        ▼        ▼        ▼
      ┌──────────┐┌─────────┐┌────────┐┌────────┐┌───────────────┐
      │   Auth   ││  Game   ││ Game   ││ Game   ││ Agents        │
      │ Service  ││ Engine  ││History ││ Stats  ││ chess         │
      │ (JWT)    ││ (live   ││ (facts ││ (Elo + ││ tictactoe     │
      │          ││  state) ││  only) ││  aggr) ││ gomoku        │
      └────┬─────┘└────┬────┘└───┬────┘└───┬────┘└──────┬────────┘
           │           │         │         │            │
           ▼           ▼         ▼         ▼            ▼
       Postgres     Redis    Postgres   Postgres     (stateless)
       (users)   (live games)(history) (stats)
```

### Service summary

| Service | Role | Store | Entry? |
|---|---|---|---|
| Frontend | Vue SPA; adaptive UI from feature catalog | — | user browser |
| WebSocket Service | Single client entry point; publishes client intents, pushes response events; holds `request_id → connection` map | — (in-memory only) | yes (WSS) |
| Game Engine | Rules + live match state; matchmaking | Redis | no |
| Authentication | Register, login, JWT issue/validate | PostgreSQL | no |
| Game History | Records finished matches + moves | PostgreSQL | no |
| Game Statistics | Aggregates stats; owns Elo + leaderboards | PostgreSQL | no |
| Chess Agent | Stockfish-backed agent, 4 difficulties | — | no |
| TicTacToe Agent | Pure-Python minimax agent | — | no |
| GoMoku Agent | Pure-Python heuristic/MCTS agent | — | no |

## 3. Communication model

All inter-service communication flows through RabbitMQ using a **single topic exchange** `wargame.events` with **pure pub/sub semantics**:

- Every message is a **fact** describing something that happened or was requested.
- Services publish events without knowing who (if anyone) consumes them.
- Services subscribe to the routing keys they care about by binding their own queues.
- **No RPC**: `reply_to` and the AMQP `correlation_id` property are never used.
- **Correlation** between a request event and its result event is a payload field `request_id` (UUIDv4). Only the WebSocket Service uses it to route a result back to the originating connection.

### Message envelope (every message)

```json
{
  "schema_version": "1.0.0",
  "event_id": "<uuid v4>",
  "event_type": "<routing key>",
  "occurred_at": "<ISO-8601 UTC>",
  "request_id": "<uuid v4, optional>",
  "actor": {
    "user_id": "<optional>",
    "connection_id": "<optional>"
  },
  "payload": { }
}
```

- `schema_version` evolves per routing key independently; consumers tolerate unknown fields.
- `event_id` is unique per message (idempotency key for consumers).
- `request_id` is present only on request-triggered events and their result events.
- `actor.connection_id` is set by WebSocket Service when the event originates from a client.

### Routing-key convention

```
<domain>.<game_type>.<action>.<state>
```

- `domain` ∈ `{auth, game, matchmaking, agent, history, stats, leaderboard, rating}`
- `game_type` ∈ `{tictactoe, chess, gomoku}` where applicable, otherwise omitted
- `action` ∈ e.g. `{login, register, match, move, list, detail, create, submit, finish}`
- `state` ∈ fact-shaped words: `requested`, `produced`, `succeeded`, `failed`, `created`, `started`, `accepted`, `rejected`, `finished`, `abandoned`, `updated`, `decided`, `validated`, `queued`, `matched`, `timeout`

Never use `responded` — that implies RPC semantics.

### Exchanges and queues

| Exchange | Type | Durable | Purpose |
|---|---|---|---|
| `wargame.events` | `topic` | yes | all business events |
| `wargame.events.dlx` | `topic` | yes | dead-letter target |

Each service declares its own durable queue(s) with explicit bindings. Example (Game History):

```
queue:    game-history.ingress
bindings: game.*.match.started
          game.*.move.accepted
          game.*.match.finished
          game.*.match.abandoned
          history.user.list.requested
          history.match.detail.requested
dlx:      wargame.events.dlx with routing key game-history.dlq
```

### Request/response flows under pure pub/sub

Client-visible queries (login, history list, user stats, leaderboard) are modelled as **two independent events**:

```
Frontend ──WSS──► WS Service ──publish── <domain>.<action>.requested  (request_id=R)
                                                 │
                                                 ▼
                                           target service
                                                 │
                                                 ▼ publish
                                     <domain>.<action>.produced | .succeeded | .failed
                                                 │          (request_id=R)
                                                 ▼
                                           WS Service consumes
                                                 │
                                                 ▼ lookup request_id → connection
                                           push to Frontend over WSS
```

The result event is **not addressed** to WS Service — it is a public fact on the exchange. WS Service happens to be the only subscriber today.

**Timeouts** are enforced by the WebSocket Service via a background sweeper over its in-memory `request_id → {connection_id, deadline}` map. On expiry, WS Service pushes a timeout error to the connection and discards any late result.

## 4. Service directory layout

Each service directory is fully self-contained:

```
services/<service>/
├── config/
│   ├── config.json           # the live configuration
│   └── config.schema.json    # JSON Schema (Draft 2020-12) with cross-field constraints
└── api/
    ├── asyncapi.yaml         # AsyncAPI 3.0.0 for event ops
    └── openapi.yaml          # OpenAPI 3.1 for /health + /ready only
```

Frontend has only `config/`.

**No cross-service `$ref`.** Each AsyncAPI document inlines every message schema it needs — duplication is deliberate; it preserves isolation. The same applies to config schemas (no shared `$defs` libraries).

## 5. Features & feature catalog

The WebSocket Service's config `features` block is the **single source of truth** for which features are available to the frontend. The frontend fetches this catalog on connect and renders adaptively.

| Feature flag | Depends on |
|---|---|
| `local_pvp` | — |
| `local_vs_agent` | at least one `agent_difficulties_enabled`; corresponding agent service deployed |
| `user_login` | authentication service deployed |
| `online_pvp` | `user_login` |
| `online_pvp_ranked` | `online_pvp`, `statistics` |
| `history` | `user_login` |
| `statistics` | `user_login` |
| `leaderboard` | `statistics` |

Dependencies are enforced in `services/websocket-service/config/config.schema.json` via `if/then/else`.

## 6. Data ownership

Hard rule: a service may only read/write its own database. There is **no cross-database query**; everything moves via events.

| Service | DB tech | Owns |
|---|---|---|
| Authentication | PostgreSQL | `users`, `refresh_tokens` |
| Game Engine | Redis | `match:{id}` live state, `queue:{game_type}` matchmaking |
| Game History | PostgreSQL | `matches`, `moves`, `participants` |
| Game Statistics | PostgreSQL | `ratings`, `aggregate_stats`, `leaderboard_cache` |

Each service runs its own database container; no shared instance.

## 7. Security model

- **Vhost is the security boundary.** Any service with broker credentials on the `/wargame` vhost may bind to any routing key. Routing-key filtering is not an authorization mechanism.
- **Login tokens are broadcast.** `auth.login.succeeded` carries the JWT in the payload. We assume no service other than WebSocket Service binds to `auth.*.succeeded`. This is a documented assumption, not an enforced control (ADR-018).
- **JWT algorithm:** HS256 with a shared secret file mounted into Auth and (read-only) into services that validate tokens locally. Simpler than RS256; adequate for this demo.
- **Health endpoints** (`/health`, `/ready`) are the only HTTP surface and are not authenticated.

## 8. Scaling model

- Single replica of WebSocket Service (in-memory pending-request map).
- Other services may scale horizontally; competing consumers on the same queue achieve round-robin automatically.
- Multi-replica WebSocket Service is explicitly out of scope (see ADR-019).

## 9. Deployment

- Docker Compose; one container per service + per database.
- Each container mounts `services/<service>/config/config.json` read-only.
- Secrets (JWT HS256 key, DB passwords) mounted as separate files, not in `config.json`.
- RabbitMQ management UI exposed for debugging.

---

