# Final benchmark report

Descriptive summary of archived runs; no statistical hypothesis test is made. Regenerate after editing an `expected.txt` with `python3 alternative/benchmark/final/generate_report.py` from the repository root.

Each scenario uses `three/run_01`–`run_10`. Times are `run.json → timings_seconds.overall` in seconds (including health check and artifact copy). The mean uses all ten unrounded values; if any timing is missing, no ten-run mean is reported. Displayed values are rounded to three decimals.

Service names are compared as exact, unordered sets. The generated Compose `services` keys take precedence; without Compose, selected roots **and** service dependencies come from the saved selection result, named with the generator's service-key rule. `PENDING` means `expected.txt` has not been supplied; `UNAVAILABLE` means a required input is invalid or no selection was recorded. Missing Compose alone does not make a run unavailable.

## Scenario summary

| Scenario | Mean overall time (s) | Timings | Matches | Differences | Pending | Unavailable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 01 | 144.202 | 10/10 | 10 | 0 | 0 | 0 |
| 02 | 136.529 | 10/10 | 10 | 0 | 0 | 0 |
| 03 | 134.780 | 10/10 | 10 | 0 | 0 | 0 |
| 04 | 149.085 | 10/10 | 9 | 1 | 0 | 0 |
| 05 | 145.180 | 10/10 | 10 | 0 | 0 | 0 |
| 06 | 145.212 | 10/10 | 10 | 0 | 0 | 0 |
| 07 | 203.856 | 10/10 | 10 | 0 | 0 | 0 |
| 08 | 205.089 | 10/10 | 10 | 0 | 0 | 0 |
| 09 | 163.746 | 10/10 | 10 | 0 | 0 | 0 |
| 10 | 165.899 | 10/10 | 10 | 0 | 0 | 0 |
| 11 | 206.968 | 10/10 | 10 | 0 | 0 | 0 |
| 12 | 229.256 | 10/10 | 10 | 0 | 0 | 0 |
| 13 | 214.281 | 10/10 | 10 | 0 | 0 | 0 |
| ground | 232.091 | 10/10 | 10 | 0 | 0 | 0 |

## Per-run results

### Scenario 01

Expected: `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service`

| Run | Overall (s) | Source | Selected services | Status | Missing expected | Unexpected selected | Notes |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| run_01 | 190.792 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_02 | 142.285 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_03 | 166.506 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_04 | 130.635 | selected_services.json | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | Outcome: blocked |
| run_05 | 158.077 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_06 | 138.183 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_07 | 110.160 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_08 | 107.853 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_09 | 143.758 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_10 | 153.773 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |

### Scenario 02

Expected: `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service`

| Run | Overall (s) | Source | Selected services | Status | Missing expected | Unexpected selected | Notes |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| run_01 | 156.835 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_02 | 130.992 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_03 | 98.254 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_04 | 106.117 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_05 | 99.445 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_06 | 193.249 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_07 | 100.497 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_08 | 137.164 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_09 | 226.022 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_10 | 116.717 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |

### Scenario 03

Expected: `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service`

| Run | Overall (s) | Source | Selected services | Status | Missing expected | Unexpected selected | Notes |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| run_01 | 174.454 | selected_services.json | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | Outcome: blocked |
| run_02 | 108.544 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_03 | 105.283 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_04 | 108.600 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_05 | 160.616 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_06 | 192.121 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_07 | 100.535 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_08 | 170.990 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_09 | 118.802 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_10 | 107.860 | docker-compose.yml | `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |

### Scenario 04

Expected: `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service`

| Run | Overall (s) | Source | Selected services | Status | Missing expected | Unexpected selected | Notes |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| run_01 | 100.026 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_02 | 174.836 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_03 | 141.548 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_04 | 154.095 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_05 | 95.231 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_06 | 269.570 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_07 | 133.213 | selected_services.json | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | Outcome: blocked |
| run_08 | 90.394 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_09 | 215.509 | selected_services.json | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | Outcome: blocked |
| run_10 | 116.432 | docker-compose.yml | `chess-agent`, `game-engine`, `game-engine-redis`, `message-broker` | DIFFERENT | `frontend`, `websocket-service` | ∅ | — |

### Scenario 05

Expected: `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service`

| Run | Overall (s) | Source | Selected services | Status | Missing expected | Unexpected selected | Notes |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| run_01 | 165.596 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_02 | 217.222 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_03 | 126.781 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_04 | 119.682 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_05 | 128.983 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_06 | 143.414 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_07 | 144.721 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_08 | 132.467 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_09 | 132.680 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_10 | 140.253 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |

### Scenario 06

Expected: `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service`

| Run | Overall (s) | Source | Selected services | Status | Missing expected | Unexpected selected | Notes |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| run_01 | 122.212 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_02 | 158.411 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_03 | 141.247 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_04 | 120.774 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_05 | 136.153 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_06 | 167.169 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_07 | 136.135 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_08 | 141.839 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_09 | 154.822 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_10 | 173.360 | docker-compose.yml | `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |

### Scenario 07

Expected: `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service`

| Run | Overall (s) | Source | Selected services | Status | Missing expected | Unexpected selected | Notes |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| run_01 | 170.029 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_02 | 241.327 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_03 | 202.728 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_04 | 211.868 | selected_services.json | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | Outcome: blocked |
| run_05 | 169.057 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_06 | 249.861 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_07 | 217.034 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_08 | 184.102 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_09 | 229.691 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_10 | 162.858 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |

### Scenario 08

Expected: `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service`

| Run | Overall (s) | Source | Selected services | Status | Missing expected | Unexpected selected | Notes |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| run_01 | 193.633 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_02 | 229.654 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_03 | 210.574 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_04 | 188.062 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_05 | 189.891 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_06 | 243.667 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_07 | 179.426 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_08 | 190.369 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_09 | 239.875 | selected_services.json | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | Outcome: blocked |
| run_10 | 185.738 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |

### Scenario 09

Expected: `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service`

| Run | Overall (s) | Source | Selected services | Status | Missing expected | Unexpected selected | Notes |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| run_01 | 148.913 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_02 | 142.124 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_03 | 126.823 | selected_services.json | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | Outcome: blocked |
| run_04 | 154.737 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_05 | 162.975 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_06 | 205.713 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_07 | 174.643 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_08 | 194.591 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_09 | 174.752 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_10 | 152.186 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |

### Scenario 10

Expected: `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-statistics`, `game-statistics-database`, `message-broker`, `websocket-service`

| Run | Overall (s) | Source | Selected services | Status | Missing expected | Unexpected selected | Notes |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| run_01 | 195.454 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-statistics`, `game-statistics-database`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_02 | 167.109 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-statistics`, `game-statistics-database`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_03 | 161.211 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-statistics`, `game-statistics-database`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_04 | 136.141 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-statistics`, `game-statistics-database`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_05 | 165.207 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-statistics`, `game-statistics-database`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_06 | 170.373 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-statistics`, `game-statistics-database`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_07 | 166.875 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-statistics`, `game-statistics-database`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_08 | 170.724 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-statistics`, `game-statistics-database`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_09 | 148.734 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-statistics`, `game-statistics-database`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_10 | 177.166 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-statistics`, `game-statistics-database`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |

### Scenario 11

Expected: `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `websocket-service`

| Run | Overall (s) | Source | Selected services | Status | Missing expected | Unexpected selected | Notes |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| run_01 | 155.811 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_02 | 161.323 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_03 | 201.641 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_04 | 177.570 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_05 | 191.207 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_06 | 367.310 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_07 | 181.666 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_08 | 211.215 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_09 | 216.665 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_10 | 205.273 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |

### Scenario 12

Expected: `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service`

| Run | Overall (s) | Source | Selected services | Status | Missing expected | Unexpected selected | Notes |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| run_01 | 200.126 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_02 | 179.792 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_03 | 325.592 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_04 | 220.557 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_05 | 209.638 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_06 | 198.507 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_07 | 320.217 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_08 | 208.650 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_09 | 210.177 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_10 | 219.304 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |

### Scenario 13

Expected: `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `message-broker`, `websocket-service`

| Run | Overall (s) | Source | Selected services | Status | Missing expected | Unexpected selected | Notes |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| run_01 | 171.838 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_02 | 190.801 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_03 | 196.215 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_04 | 243.641 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_05 | 151.470 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_06 | 231.241 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_07 | 272.619 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_08 | 212.894 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_09 | 225.630 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_10 | 246.466 | docker-compose.yml | `authentication`, `authentication-database`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `message-broker`, `websocket-service` | MATCH | ∅ | ∅ | — |

### Scenario ground

Expected: `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service`

| Run | Overall (s) | Source | Selected services | Status | Missing expected | Unexpected selected | Notes |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| run_01 | 216.349 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_02 | 209.890 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_03 | 195.901 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_04 | 221.691 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_05 | 220.254 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_06 | 206.543 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_07 | 215.702 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_08 | 279.225 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_09 | 275.324 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
| run_10 | 280.033 | docker-compose.yml | `authentication`, `authentication-database`, `chess-agent`, `frontend`, `game-engine`, `game-engine-redis`, `game-history`, `game-history-database`, `game-statistics`, `game-statistics-database`, `gomoku-agent`, `message-broker`, `tictactoe-agent`, `websocket-service` | MATCH | ∅ | ∅ | — |
