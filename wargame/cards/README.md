# Catalogue Card Model

This directory contains catalogue metadata for independently discovering,
understanding, configuring, and deploying the services that make up Adaptive
Wargame. The cards preserve the services' original deployment defaults while
describing software capabilities independently enough for reuse in other
systems.

The current model combines two vocabularies:

- `kind` follows the Backstage Software Catalog entity model.
- `type` follows the Docker Compose resource model where possible.

Only `kind: Component` cards are intended for semantic vector search. Resource
and API cards are retrieved by following URI references after candidate
Components have been selected.

## Directory Layout

```text
cards/
├── api/                 # OpenAPI and AsyncAPI documents
├── component/           # Searchable software services
└── resource/
    ├── config/          # Service configuration JSON Schemas
    ├── secret/          # File-backed Compose secrets
    ├── service/         # Infrastructure containers
    └── volume/          # Named Compose volumes
```

The Wargame deck currently contains:

- 8 Components
- 16 API cards: one OpenAPI and one AsyncAPI card for every backend Component
  and the WebSocket Server resource
- 9 Config cards: one for every Component and the WebSocket Server resource
- 6 infrastructure Service resources
- 5 named Volume resources
- 1 file-backed Secret resource

The frontend has no API card because it exposes no application-owned HTTP or
event API. It is a static client of the WebSocket gateway.

## Entity Kinds

### Component

A Component is a deployable piece of application software. Components are the
only cards indexed for vector search because they represent user-selectable
capabilities.

Current shape:

```yaml
kind: Component
type: Service
category: Backend

uri: "component:service:backend:example-service"

metadata:
  title: Example Service
  description: >-
    Capability-oriented semantic-search description.

dependency:
  - "resource:service:messagebroker:example-message-broker"

config:
  - "resource:config:json-schema:example-service-configuration"

api:
  - "api:openapi:example-service-openapi-spec"
  - "api:asyncapi:example-service-asyncapi-spec"

deploy:
  build: ./services/example
  port:
    - host-port: null
      container-port: 8080
      description: Internal HTTP port for liveness and readiness probes.
  environment: null
```

Component descriptions are deliberately capability-based and
infrastructure-brand-neutral. They should answer these retrieval questions:

- What user or system problem does the component solve?
- What operations and outcomes does it provide?
- Which domain objects, protocols, or data shapes are relevant?
- Which common synonyms could appear in a user request?
- Is it synchronous, event-driven, interactive, stateful, or stateless?

Descriptions should not bind reusable software to a particular broker,
database vendor, exchange name, container image, or original system topology.
Those facts belong in Resource, API, Config, and deployment fields. Protocol
and domain terms such as WebSocket, JWT, Elo, FEN, UCI, and minimax are useful
retrieval concepts and should remain when they describe the capability.

### Resource

A Resource is deployment infrastructure required by a Component or another
Resource. Resource cards are not vector-search candidates. They are loaded by
following a selected Component's `dependency` references recursively.

A bespoke, application-aware gateway can be a `Resource:Service` when it
provides transport and integration infrastructure but no independently
searchable end-user capability. The WebSocket Server follows this rule and is
retrieved through the Frontend Component's dependency graph.

Supported Resource types are:

| Type | Purpose |
| --- | --- |
| `Service` | Infrastructure container such as a message broker, relational datastore, or key-value datastore |
| `Volume` | Docker Compose named volume or bind mount |
| `Config` | Service configuration contract represented by an embedded JSON Schema |
| `Secret` | File-backed Docker Compose secret or secret bind mount |
| `Network` | Reserved for future use; not used by Wargame |

`category` is contextual metadata rather than a controlled global vocabulary.
Current examples include `datastore`, `MessageBroker`, `VolumeMount`, and
`BindMount`. A generic `datastore` category is intentionally sufficient for
both relational and key-value stores at this stage.

#### Infrastructure Service

```yaml
kind: Resource
type: Service
category: datastore

uri: "resource:service:datastore:example-database"

metadata:
  title: Example Database
  description: Database responsibility and owned data.

dependency:
  - "resource:volume:volumemount:example-database-data"

config: null
api: null

deploy:
  image: postgres
  tag: 17-alpine
  port:
    - host-port: null
      container-port: 5432
      description: Internal database client port used by dependent services.
  environment:
    - name: POSTGRES_DB
      value: example
      description: Database created during initialization.
```

A `Resource` with `type: Service` may reference API cards when the
infrastructure service exposes an API that is relevant to composition.

#### Volume

```yaml
kind: Resource
type: Volume
category: VolumeMount

uri: "resource:volume:volumemount:example-data"

metadata:
  title: Example Data
  description: Data persisted by the volume.

name: example-data
container-path: /var/lib/example
```

`VolumeMount` identifies a Compose named volume. `BindMount` is available for
host-backed filesystem mounts.

#### Config

```yaml
kind: Resource
type: Config

uri: "resource:config:json-schema:example-configuration"

metadata:
  title: Example Configuration
  description: Configuration domains controlled by the schema.

host-path: ./services/example/config
container-path: /app/config

schema:
  $schema: https://json-schema.org/draft/2020-12/schema
  type: object
  # Complete JSON Schema omitted from this example.
```

Config has no `category` field. The `json-schema` URI segment identifies the
contract format without creating another controlled card category.

Each Config card embeds the complete service-owned JSON Schema under `schema`.
This lets the catalogue or an LLM:

1. Discover required configuration fields.
2. Ask the user only for values that cannot be inferred.
3. Validate generated configuration before deployment.
4. Apply defaults, enums, ranges, patterns, and cross-field constraints.
5. Mount the generated configuration using the original application's default
   `host-path` and `container-path`.

The paths are deployment defaults from the original Wargame Compose
application. They may be changed when a retrieved service is composed into a
different application.

#### Secret

```yaml
kind: Resource
type: Secret
category: BindMount

uri: "resource:secret:bindmount:example-signing-secret"

metadata:
  title: Example Signing Secret
  description: Purpose of the secret without exposing its value.

name: example_signing_secret
host-path: ./secrets/example_signing_secret.txt
container-path: /run/secrets/example_signing_secret
```

Secret cards describe how a secret is mounted but never embed the secret
value. The current model uses file-backed Compose secrets.

### API

An API card contains a Component's machine-readable interface contract. It is
not independently searched; it is loaded through the Component's `api` list
after semantic retrieval narrows the candidate services.

```yaml
kind: API
type: asyncapi

uri: "api:asyncapi:example-service-asyncapi-spec"

metadata:
  title: Example Service AsyncAPI spec
  description: Concise scope of the event contract.

definition:
  asyncapi: 3.0.0
  # Complete AsyncAPI document follows.
```

API `type` values currently are:

- `openapi` for HTTP operations, health checks, and readiness checks.
- `asyncapi` for WebSocket and message-broker channels, operations, and message
  schemas.

The complete service-owned API document is embedded under `definition`. The
Wargame contracts retain their original server and broker bindings for now.
Cross-system wiring and binding replacement are intentionally deferred.

## Common Fields

### URI

Every card has a globally unique logical URI:

```text
<kind>:<type>:<classification>:<name>
```

URI segments use lowercase identifiers. Existing examples:

```text
component:service:backend:wargaming-game-engine-service
resource:service:datastore:wargaming-game-history-database
resource:volume:volumemount:wargaming-game-history-database-data
resource:config:json-schema:wargaming-game-history-configuration
api:asyncapi:wargaming-game-history-asyncapi-spec
```

The URI is the relationship key. File paths are storage details and must not be
used as cross-card references.

### Metadata

All cards contain:

```yaml
metadata:
  title: Human-readable name
  description: Human- and machine-readable purpose
```

Descriptions are never placeholders. Component descriptions receive the most
detail because they are embedded for vector search. Resource and API
descriptions are narrower and explain what the referenced card contributes
after graph expansion.

### Dependency

`dependency` is always singular and always contains a list:

```yaml
dependency:
  - "resource:service:messagebroker:example-message-broker"
  - "resource:service:datastore:example-database"
```

It describes runtime prerequisites that must be included when deploying the
card. Dependencies may themselves have dependencies, such as a datastore
depending on a persistent volume.

Event producers and consumers do not directly depend on each other merely
because they share topics. They depend on the message broker. Their
compatibility is evaluated from AsyncAPI contracts. A direct client protocol,
such as the frontend connecting to the WebSocket gateway, is represented as a
Component dependency because the client cannot operate without that endpoint.

### Config and API References

`config` and `api` are lists when present, even when they contain one item:

```yaml
config:
  - "resource:config:json-schema:example-configuration"

api:
  - "api:openapi:example-openapi-spec"
  - "api:asyncapi:example-asyncapi-spec"
```

Use `null` when the relationship is explicitly absent, as with the frontend's
API or an infrastructure datastore's Config and API. A referenced URI must
resolve to exactly one card.

### Deploy

`deploy` preserves enough of the original Docker Compose service definition to
reconstruct a default deployment.

Application Components built from local source use:

```yaml
deploy:
  build: ./services/example
```

Infrastructure images use separate image and tag fields:

```yaml
deploy:
  image: redis
  tag: 8-alpine
```

Ports always use a list so single-port and multi-port services have the same
shape:

```yaml
port:
  - host-port: 8080
    container-port: 8080
    description: Published application endpoint for client traffic.
  - host-port: null
    container-port: 8081
    description: Internal HTTP endpoint for liveness and readiness probes.
```

A null host port means the listener is not published to the host. It may be
used by dependent services on the Compose network or only by a self-health
probe inside the container. Every port entry includes a `description` that
states its actual role. `environment` is either a list of `{name, value,
description}` objects or `null`. Optional image-specific fields such as
`command` may also be retained.

There are no `TBD` deployment values. Unknown or inapplicable optional values
are represented by `null` or omitted.

## Catalogue Retrieval and Composition Flow

The cards support a staged retrieval workflow that limits how much context an
LLM must inspect.

### 1. Index Components

The Catalogue Service creates vector embeddings from Component metadata,
primarily `metadata.title` and `metadata.description`. It does not embed every
API schema, infrastructure detail, or deployment field into the first-pass
search index.

This makes queries such as these retrieve capability-level candidates:

- "I need user login and token verification."
- "Add an unbeatable tic tac toe opponent."
- "Store replayable match history."
- "Calculate Elo ratings and a leaderboard."
- "Expose asynchronous game services to browser clients."

### 2. Rank Candidate Components

Semantic similarity identifies a small set of Components. Capability-oriented
descriptions include domain terms and synonyms while avoiding accidental
coupling to the original infrastructure vendor.

### 3. Expand the Card Graph

For each selected Component, the Catalogue Service resolves:

- `dependency` recursively for required infrastructure and secrets.
- `config` for configuration generation and validation.
- `api` for detailed contract selection and compatibility analysis.

URI resolution turns a semantic-search result into a deployable subgraph.

### 4. Inspect Contracts

The LLM examines only the selected Components' OpenAPI and AsyncAPI documents.
It can identify required operations, message channels, payload schemas,
correlation fields, authentication requirements, and health endpoints without
loading unrelated service contracts.

### 5. Configure Services

The Config JSON Schemas guide value generation. Existing defaults and original
mount paths provide a known working baseline. The user can override connection
URLs, credentials, ports, game options, and operational limits for the new
composition.

### 6. Produce Docker Compose

The generator combines:

- Component and infrastructure `deploy` blocks.
- Recursively resolved dependencies.
- Config, Secret, and Volume mount paths.
- Required internal and published ports.
- Generated configuration validated against each embedded JSON Schema.

The result should preserve the original service defaults unless the target
composition requires an override.

### 7. Adapt Contracts in the Future

The current model records each service's original contracts and broker
bindings. A later composition layer can compare selected AsyncAPI contracts,
replace message-broker dependencies, map topic names, and insert N8N transform
nodes where message envelopes or payloads do not align. That wiring model is
not implemented in the current cards.

## Current Wargame Graph

The searchable Components are:

| Component | Primary capability |
| --- | --- |
| Authentication | Registration, login, JWT issuance, and token validation |
| Frontend | Interactive browser client for games and account/statistics workflows |
| Game Engine | Matchmaking, authoritative rules, match lifecycle, and move handling |
| Game History | Durable match archive, player history, and match detail |
| Game Statistics | Aggregates, Elo ratings, rating updates, and leaderboards |
| Chess Agent | Difficulty-controlled Chess move selection |
| TicTacToe Agent | Random through perfect-minimax TicTacToe move selection |
| GoMoku Agent | Pattern, minimax, and Monte Carlo GoMoku move selection |

The infrastructure graph contains:

- One message broker and its named volume.
- One client-facing WebSocket gateway and event bridge.
- Three relational datastores and their named volumes.
- One live game-state datastore and its named volume.
- One file-backed JWT signing Secret.

## Authoring Rules

When adding or updating cards:

1. Create a Component for independently retrievable application capabilities;
   model supporting gateways and infrastructure as Resources.
2. Keep Component descriptions capability-focused and brand-agnostic.
3. Use `dependency`, never `dependencies`.
4. Store relationships as URI lists, not file paths.
5. Give every card a unique URI and ensure every referenced URI resolves.
6. Model infrastructure containers as `Resource: Service`, not Components.
7. Add one Config card per configurable Component or Service resource and embed
   the complete source JSON Schema.
8. Add API cards only for interfaces owned by the Component or infrastructure
   Service and embed the complete source specification.
9. Preserve original host/container mount paths and deployment defaults.
10. Use lists for ports, dependencies, Config references, API references, and
    environment variables, and describe the purpose of every port entry.
11. Use `null` or omit optional values; never commit `TBD` placeholders.
12. Never place a secret value in a card.

## Validation Expectations

A complete card deck should satisfy all of these checks:

- Every YAML file parses to one mapping.
- Every card has `kind`, `type`, `uri`, `metadata.title`, and a non-empty
  `metadata.description`.
- Every URI is unique.
- Every `dependency`, `config`, and `api` URI resolves exactly once.
- Every software service in Docker Compose has one Component or Service
  resource card according to its retrieval role.
- Every Component or configurable Service resource Config card embeds a valid
  JSON Schema.
- Every backend Component or API-owning Service resource definition parses as
  OpenAPI or AsyncAPI and matches its service-owned source document.
- Every Compose named volume and secret referenced by a selected subgraph has a
  Resource card.
- Component descriptions do not name replaceable infrastructure products.
- No card contains unresolved `TBD` values.

## Backlog Recommendations

These refinements are intentionally deferred until retrieval and generated
Compose experiments provide evidence for them:

1. Define and validate the card format with a formal JSON Schema.
2. Decide whether `category` needs a controlled vocabulary or remains
   catalogue-specific free text.
3. Add explicit card and contract versions so multiple compatible releases can
   coexist.
4. Add source provenance and content hashes for embedded Config and API
   documents.
5. Generate embedded schemas and API definitions automatically to prevent drift
   from service-owned source files.
6. Separate reusable service metadata from application-specific deployment and
   wiring overlays if cross-system composition proves difficult.
7. Define an explicit message-broker wiring model for server bindings, topic
   remapping, and N8N transformation nodes.
8. Replace local-development credential environment values with Secret
   references throughout the infrastructure cards.
9. Model health checks, restart policy, dependency readiness conditions,
   resource limits, and image provenance if generated Compose files require
   stronger operational parity.
10. Add structured semantic-search metadata such as capabilities, domain tags,
    protocols, inputs, outputs, and quality signals if free-text descriptions
    alone do not rank services reliably.
11. Decide whether a standalone API can become a search target for API-first
    discovery while retaining Components as the default search entity.
