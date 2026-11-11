# Adaptive Wargame

![Demo](image.png)
Event-driven TicTacToe, Chess, and GoMoku built as isolated microservices. Business communication uses RabbitMQ topic pub/sub; REST is limited to health checks.

## Run

Requirements: Docker Engine with Compose v2.

```bash
docker compose up --build
```

Open:

- Frontend: <http://localhost:3000>
- WebSocket health: <http://localhost:8081/ready>
- RabbitMQ management: <http://localhost:15672> (`wargame` / `wargame`)

The checked-out `secrets/jwt_hs256_secret.txt` is ignored by Git and intended only for local development. Replace it with a random value of at least 32 characters before any shared deployment.

## Services

| Service | Store | Event role |
|---|---|---|
| WebSocket Service | memory | browser gateway and event correlation |
| Game Engine | isolated Redis | match rules, state, matchmaking |
| Authentication | isolated PostgreSQL | users and HS256 JWTs |
| Game History | isolated PostgreSQL | immutable match history |
| Game Statistics | isolated PostgreSQL | aggregates, Elo, leaderboards |
| Chess Agent | stateless | Stockfish move decisions |
| TicTacToe Agent | stateless | random/heuristic/minimax decisions |
| GoMoku Agent | stateless | random/pattern/minimax/MCTS decisions |

Each service owns its config schema, sample config, AsyncAPI document, and OpenAPI health document. See [`architecture.md`](architecture.md) for event flows and decisions.

## Development checks

```bash
python -m pip install -r requirements-dev.txt
python tests/validate_artifacts.py
python -m pytest tests
npm --prefix services/frontend run build
docker compose config --quiet
```

## Reset state

```bash
docker compose down -v
```
