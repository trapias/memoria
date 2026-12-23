---
updated: "2026-12-23"
---

# MCP Memoria

MCP Memoria gives your AI assistants a shared, searchable memory across sessions. Save a deployment procedure in Claude Code, recall it in Codex and link it to the incident that prompted it. Each client keeps its own working context.

The default Docker setup stores memories in Qdrant and uses Ollama on your machine for embeddings. PostgreSQL adds a knowledge graph and work tracking. A local language model is optional for reflection and observation.

[Quick start](#quick-start) · [MCP tools](#available-tools) · [Configuration](#configuration) · [Backup and restore](#backup-and-restore) · [Latest release](https://github.com/trapias/memoria/releases/latest)

**[▶ Watch the 53-second terminal demo](https://raw.githubusercontent.com/trapias/memoria/main/.github/assets/memoria-with-github-skill.mp4)**

A local assistant saves a note on Monday and recalls it in a fresh session on Friday after a Docker restart. The demo then shows how the `github-issue` workflow records time in Memoria and updates GitHub Projects.

[![Terminal showing the assistant recalling the podcast location, time and equipment after a restart](.github/assets/memoria-demo.png)](https://raw.githubusercontent.com/trapias/memoria/main/.github/assets/memoria-with-github-skill.mp4)

[![Support MCP Memoria on Buy Me a Coffee](https://bmc-cdn.nyc3.digitaloceanspaces.com/BMC-button-images/custom_images/orange_img.png)](https://www.buymeacoffee.com/trapias)

-----

## Why MCP Memoria?

- **Unlimited storage** — no caps, no quotas, no plan tiers
- **Local inference** — run embeddings and optional language models on your own hardware
- **MCP clients** — connect Claude Code, Codex, Cursor, OpenCode or other compatible clients over stdio
- **Knowledge Graph** — typed relationships between memories with graph traversal
- **Built-in Time Tracking** — track work sessions per client and project directly from your AI assistant
- **Web UI included** — browser-based memory explorer and graph visualization
- **Free and open source** — Apache 2.0 license, no subscriptions

-----

## Quick start

> **Upgrading from an earlier version?** [Version 1.10.0](https://github.com/trapias/memoria/releases/tag/v1.10.0) fixes a loop that could exhaust memory when saving long text without separators. [Update the server image](#update) and restart your MCP session. You can keep your existing vectors and embedding model.

### Prerequisites

- [Docker](https://docs.docker.com/get-docker/) and Docker Compose
- [Ollama](https://ollama.com/download) with the `nomic-embed-text` model

```bash
# Install and start Ollama (if not already running)
# macOS: brew install ollama
# Linux: curl -fsSL https://ollama.com/install.sh | sh
ollama serve &
ollama pull nomic-embed-text
```

### Step 1 — Start the backend services

```bash
mkdir -p memoria && cd memoria

curl -O https://raw.githubusercontent.com/trapias/memoria/main/docker/docker-compose.server.yml

docker compose -f docker-compose.server.yml up -d
```

This starts:

|Service   |Port|Description                        |
|----------|----|-----------------------------------|
|Qdrant    |6333, 6334|Vector database (REST and gRPC)|
|PostgreSQL|5433|Knowledge Graph + Time Tracking    |
|Web UI    |3000|Browser-based memory explorer      |
|REST API  |8765|Custom integrations                |

### Step 2 — Configure your MCP client

Each client starts its own Memoria process with `docker run`. The examples below use the development password from the Compose file. If you set `POSTGRES_PASSWORD`, update `MEMORIA_DATABASE_URL` in your client too. Keep this setup on a trusted network.

**Claude Code** (CLI):

```bash
claude mcp add --scope user memoria -- \
  docker run --rm -i \
  --network memoria-network \
  -e MEMORIA_QDRANT_HOST=qdrant \
  -e MEMORIA_QDRANT_PORT=6333 \
  -e MEMORIA_DATABASE_URL=postgresql://memoria:memoria_dev@postgres:5432/memoria \
  -e MEMORIA_OLLAMA_HOST=http://host.docker.internal:11434 \
  -e MEMORIA_LOG_LEVEL=WARNING \
  ghcr.io/trapias/memoria:latest
```

**Claude Code / Claude Desktop** (`~/.claude.json` or `claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "memoria": {
      "command": "docker",
      "args": [
        "run", "-i", "--rm",
        "--network", "memoria-network",
        "-e", "MEMORIA_QDRANT_HOST=qdrant",
        "-e", "MEMORIA_QDRANT_PORT=6333",
        "-e", "MEMORIA_DATABASE_URL=postgresql://memoria:memoria_dev@postgres:5432/memoria",
        "-e", "MEMORIA_OLLAMA_HOST=http://host.docker.internal:11434",
        "-e", "MEMORIA_LOG_LEVEL=WARNING",
        "ghcr.io/trapias/memoria:latest"
      ]
    }
  }
}
```

> **Config file locations:**
>
> - Claude Desktop (macOS): `~/Library/Application Support/Claude/claude_desktop_config.json`
> - Claude Desktop (Windows): `%APPDATA%\Claude\claude_desktop_config.json`

**OpenCode** (`opencode.json`):

```json
{
  "mcp": {
    "memoria": {
      "type": "local",
      "command": [
        "docker", "run", "--rm", "-i",
        "--network", "memoria-network",
        "-e", "MEMORIA_QDRANT_HOST=qdrant",
        "-e", "MEMORIA_QDRANT_PORT=6333",
        "-e", "MEMORIA_DATABASE_URL=postgresql://memoria:memoria_dev@postgres:5432/memoria",
        "-e", "MEMORIA_OLLAMA_HOST=http://host.docker.internal:11434",
        "-e", "MEMORIA_LOG_LEVEL=WARNING",
        "ghcr.io/trapias/memoria:latest"
      ],
      "enabled": true
    }
  }
}
```

**Codex** (CLI):

```bash
codex mcp add memoria \
  --env MEMORIA_QDRANT_HOST=qdrant \
  --env MEMORIA_QDRANT_PORT=6333 \
  --env "MEMORIA_DATABASE_URL=postgresql://memoria:memoria_dev@postgres:5432/memoria" \
  --env "MEMORIA_OLLAMA_HOST=http://host.docker.internal:11434" \
  --env MEMORIA_LOG_LEVEL=WARNING \
  -- docker run --rm -i --network memoria-network \
  -e MEMORIA_DATABASE_URL -e MEMORIA_QDRANT_HOST \
  -e MEMORIA_QDRANT_PORT -e MEMORIA_OLLAMA_HOST \
  -e MEMORIA_LOG_LEVEL ghcr.io/trapias/memoria:latest
```

**Codex** (desktop app for macOS — `~/.codex/config.toml`):

```toml
[mcp_servers.memoria]
command = "docker"
args = [
  "run",
  "--rm",
  "-i",
  "--network",
  "memoria-network",
  "-e",
  "MEMORIA_DATABASE_URL",
  "-e",
  "MEMORIA_QDRANT_HOST",
  "-e",
  "MEMORIA_QDRANT_PORT",
  "-e",
  "MEMORIA_OLLAMA_HOST",
  "-e",
  "MEMORIA_LOG_LEVEL",
  "ghcr.io/trapias/memoria:latest",
]
enabled = true

[mcp_servers.memoria.env]
MEMORIA_DATABASE_URL = "postgresql://memoria:memoria_dev@postgres:5432/memoria"
MEMORIA_LOG_LEVEL = "WARNING"
MEMORIA_OLLAMA_HOST = "http://host.docker.internal:11434"
MEMORIA_QDRANT_HOST = "qdrant"
MEMORIA_QDRANT_PORT = "6333"
```

**Other MCP clients** — Use the Docker command above, adapting it to your client's configuration format. The key parameters:
- **Command**: `docker run --rm -i --network memoria-network ... ghcr.io/trapias/memoria:latest`
- **Transport**: stdio (each session gets its own container)
- **Network**: `memoria-network` (to reach Qdrant and PostgreSQL)

> **Why `docker run` per session?** Memoria maintains in-memory WorkingMemory (current project context, session history, memory cache) that is **per-process**. A shared persistent MCP container would mix context between concurrent Claude sessions. The per-session approach ensures complete isolation.

### Step 3 — Verify

Open your client and type:

```
Call memoria_stats and show me the number of memories and Qdrant points.
```

If you see statistics, Memoria is working. Also visit <http://localhost:3000> for the Web UI.

### Managing Services

```bash
# Check status
docker compose -f docker-compose.server.yml ps

# View logs
docker compose -f docker-compose.server.yml logs -f

# Stop services (data is preserved)
docker compose -f docker-compose.server.yml down

# Stop and DELETE all data (irreversible!)
docker compose -f docker-compose.server.yml down -v
```

### Update

```bash
# Update backend services
docker compose -f docker-compose.server.yml pull
docker compose -f docker-compose.server.yml up -d

# Refresh the separate image used by stdio clients
docker pull ghcr.io/trapias/memoria:latest
```

Restart the MCP session to use the downloaded image. To pin a release, use the same numeric tag in both the client configuration and the Compose file, for example `ghcr.io/trapias/memoria:1.10.0` and `ghcr.io/trapias/memoria-ui:1.10.0`. See the [changelog](CHANGELOG.md) for release details.

-----

## Real-world use cases

### Developer across multiple projects

You work on three projects in parallel. With Memoria you can tell Claude *"Set project context to ecommerce-api"* and it will remember the stack, endpoints, conventions, and past architectural decisions — no re-explaining needed.

### Multi-tool workflow

Define requirements in Claude Desktop, write code in Cursor, debug in Windsurf. With Memoria you share the same persistent context across all tools, because memories are stored centrally in Qdrant.

### Freelancers and consultants

Track time per project and client directly from Claude: *"Start working on fixing the login bug for ClientX"* — and at the end of the week: *"Show me my work report for this week"*. Parallel sessions supported.

### Research and knowledge management

Accumulate knowledge on a domain over time. Use *Reflection* to synthesize insights, build decision timelines, compare approaches — like a second brain, always available.

-----

## Core features

### Three memory types

|Type          |Description             |Examples                                         |
|--------------|------------------------|-------------------------------------------------|
|**Episodic**  |Events and conversations|"Deployed v2.1.0 today", "Meeting about new auth"|
|**Semantic**  |Facts and knowledge     |API endpoints, terminology, best practices         |
|**Procedural**|Workflows and procedures|How to deploy, dev environment setup             |

### Advanced hybrid search

Combines semantic vector search, keyword matching, and graph traversal using **Reciprocal Rank Fusion (RRF)** — finds memories even when you use different words than you used when saving them.

### Knowledge Graph

Create typed relationships between memories and navigate your knowledge like a graph:

|Relation    |Meaning              |
|------------|---------------------|
|`causes`    |A leads to B         |
|`fixes`     |A resolves B         |
|`supports`  |A confirms B         |
|`opposes`   |A contradicts B      |
|`follows`   |A comes after B      |
|`supersedes`|A replaces B         |
|`derives`   |A is derived from B  |
|`part_of`   |A is a component of B|
|`related`   |Generic connection   |

### Reflection & Observation

LLM-powered tools to reason over your memories — not just storage, but real cognitive processing:

- **synthesis**: unified summary merging all relevant memories (default)
- **timeline**: chronological narrative of events
- **comparison**: side-by-side contrast of different approaches
- **analysis**: deep pattern analysis with insights

### Content Chunking

A long memory has one logical ID but can occupy several Qdrant points. Each point stores an embedding for one chunk. Search can match any chunk, and recall groups matches by `parent_id` so you see one result per memory.

Memoria prefers paragraph, sentence and word boundaries. When there is no separator, it uses windows of `MEMORIA_CHUNK_SIZE` characters (default 500) with `MEMORIA_CHUNK_OVERLAP` characters in common (default 50). For example, 501 continuous characters produce two windows covering characters 1–500 and 451–501. Splitting stops at the end of the text.

- **Read** a complete memory with `memoria_get` and its logical UUID.
- **Update** prepares the new chunks and embeddings before replacing old points. Metadata changes apply to every chunk.
- **Delete** removes all points for the logical memory.
- **Inspect** `memoria_stats` to distinguish logical memories from stored points and identify groups missing their first chunk. See [repairing incomplete memories](#repairing-incomplete-memories).

### Time Tracking

Directly from Claude, no external tools needed:

```
Start working on fixing the auth bug for ClientX
Note: Found the issue — JWT expiry was set to 10s
Stop working — fixed, timeout now 30s

Show me my work report for this week
```

Supports parallel sessions, categories (coding, review, meeting, research...), GitHub issue and PR links, pause/resume.

### Web UI

Browser interface at [localhost:3000](http://localhost:3000) with:

- **Dashboard**: Overview of memory statistics, recent activity, and quick actions
- **Knowledge Graph Explorer**: Interactive force-directed graph visualization
  - Click nodes to view memory details
  - Drag to rearrange the layout
  - Filter by relation type
  - Zoom and pan navigation
- **Memory Browser**: Search and filter all memories
  - Semantic search with filters
  - Filter by memory type (episodic, semantic, procedural)
  - Sort by date, importance, or relevance
- **Relation Management**: Create, view, and delete relationships between memories
- **AI Suggestions**: Get recommended relations based on content similarity
- **Data Management**: Browse and manage PostgreSQL data (requires PostgreSQL)
  - **Sessions**: View, create, edit, and delete work sessions with filters (date range, category, client, project, status, text search), summary cards (total hours, session count, average duration), and CSV export
  - **Clients**: Manage clients with aggregate stats (project count, session count, total hours, last activity) and JSON metadata
  - **Projects**: Manage projects linked to clients, with GitHub repo links and automatic client propagation to unlinked sessions
  - **Relations**: Browse memory relations with enriched previews from Qdrant, filter by type/creator/memory, and clean up orphaned relations

### More features

- **Memory consolidation** — preview duplicates and merge only candidates with identical full text
- **Forgetting Curve** — natural decay of unused, low-importance memories
- **Backup & Restore** — full export/import including vectors
- **Multi-node Sync** — incremental bidirectional sync between machines
- **Temporal filters** — natural language date filters in English and Italian: "last week", "last 3 days", "ultima settimana"
- **Compact Mode** — token-efficient recall that returns summaries instead of full content

-----

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      Your Machine                            │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │  Ollama (native)                                      │   │
│  │  http://localhost:11434                               │   │
│  │  Provides: nomic-embed-text (embeddings)              │   │
│  │            + LLM model (reflect/observe)              │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │  Docker Services                                      │   │
│  │  ┌─────────────┐ ┌─────────────┐ ┌────────────────┐  │   │
│  │  │   Qdrant    │ │ PostgreSQL  │ │    Web UI      │  │   │
│  │  │   :6333     │ │   :5433     │ │    :3000       │  │   │
│  │  │  (vectors)  │ │  (relations)│ │   (browser)    │  │   │
│  │  └─────────────┘ └─────────────┘ └────────────────┘  │   │
│  └──────────────────────────────────────────────────────┘   │
│                           ▲                                  │
│  ┌────────────────────────┼─────────────────────────────┐   │
│  │  Any MCP Client                                       │   │
│  │  (Claude Code, OpenCode, Cursor, Windsurf…)           │   │
│  │       ┌──────────────────────────────┐                │   │
│  │       │  Memoria Container (stdio)   │                │   │
│  │       │  one per session, isolated   │                │   │
│  │       └──────────────────────────────┘                │   │
│  └──────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

> **Why one container per session?** Memoria maintains an in-memory WorkingMemory per session — this includes the current project context, recent session history, active memory cache, and any state built up during the conversation. If a single shared container served all clients simultaneously, concurrent Claude sessions (e.g. one in Claude Code and one in Cursor) would bleed into each other's context, causing unpredictable and confusing behavior. Spawning a fresh container per session via `docker run` guarantees complete isolation: each session starts clean, builds its own context independently, and terminates without affecting anything else. The persistent data (memories, relations, time tracking) lives safely in Qdrant and PostgreSQL, shared across sessions by design — only the ephemeral in-process state is isolated.

-----

## Available tools

### Memory Tools

|Tool                 |Description                                                          |
|---------------------|---------------------------------------------------------------------|
|`memoria_store`      |Store new memories                                                   |
|`memoria_get`        |Get a single memory by its exact UUID                                |
|`memoria_recall`     |Recall memories by semantic similarity (supports `text_match` keyword filter)|
|`memoria_search`     |Advanced search with filters (supports `text_match` keyword filter)  |
|`memoria_update`     |Update existing memories                                             |
|`memoria_delete`     |Delete memories                                                      |
|`memoria_consolidate`|Preview duplicate merges and forgetting with `dry_run=true`            |
|`memoria_export`     |Export to JSON/JSONL (optional vector export)                        |
|`memoria_import`     |Import from file (merge or replace mode)                             |
|`memoria_stats`      |Count logical memories, Qdrant points and groups missing chunk zero    |
|`memoria_set_context`|Set current project/file context                                     |
|`memoria_reflect`    |LLM reasoning over memories (synthesis, timeline, comparison, analysis)|
|`memoria_observe`    |Find memory clusters and generate higher-level observations          |

### Optional recall explanations

Pass `explain: true` to `memoria_recall` to append an `Explanation` JSON line
to each result. The rank is one-based. `similarity` is the cosine score when
available. Hybrid recall orders results by `rrf_score`, the sum of the
semantic, keyword and graph contributions shown for that hit. The legacy
`score` field keeps its original meaning. Compact mode omits the excerpt.
Only channels that returned the authorized memory appear in `found_by`.

By default ties keep their original order. To prefer a reviewed procedure
on equal scores, set `MEMORIA_VERIFIED_PROCEDURES` to a JSON object mapping
`sha256((memory_id + "\n" + full_text).encode("utf-8")).hexdigest()` to an
ISO 8601 review timestamp. Only the exact reviewed ID and content qualify.
A date supplied in memory metadata alone cannot affect ranking. Remove the
entry to revoke the preference and reload the server configuration.

### Knowledge Graph Tools *(require PostgreSQL)*

|Tool                   |Description                               |
|-----------------------|------------------------------------------|
|`memoria_link`         |Create a relationship between two memories|
|`memoria_unlink`       |Remove a relationship                     |
|`memoria_related`      |Find memories connected through the graph |
|`memoria_path`         |Find shortest path between two memories   |
|`memoria_suggest_links`|Get AI-powered relation suggestions       |

### Time Tracking Tools *(require PostgreSQL)*

|Tool                 |Description                                                                    |
|---------------------|-------------------------------------------------------------------------------|
|`memoria_work_start` |Start tracking a work session (supports parallel sessions)                     |
|`memoria_work_stop`  |Stop a session and record duration (specify `session_id` if multiple active)   |
|`memoria_work_status`|Show all active/paused sessions with warnings                                  |
|`memoria_work_pause` |Pause a session (specify `session_id` if multiple active)                      |
|`memoria_work_resume`|Resume a paused session (specify `session_id` if multiple paused)              |
|`memoria_work_note`  |Add notes to a session (specify `session_id` if multiple active)               |
|`memoria_work_report`|Generate time reports by period/client/project                                 |

-----

## Example interactions

### Storing Different Memory Types

**Semantic memories** (facts and knowledge):
```
Remember that the API endpoint for users is /api/v1/users
Store this: The database password is rotated every 30 days
```

**Episodic memories** (events and experiences):
```
Log this event: Deployed version 2.1.0 to production today
Remember that we had a meeting about the new auth system
```

**Procedural memories** (how-to and workflows):
```
Save this procedure: To deploy, run ./scripts/deploy.sh --env prod
Remember the steps to set up the dev environment
```

### Recalling Memories

```
# Semantic search - finds relevant memories by meaning
What do you know about the database?
How do we handle authentication?

# Hybrid search (combines semantic + keyword + graph)
Search memories about deployment using hybrid mode

# Temporal filters (English and Italian)
What happened last week?
Search memories from the last 3 days
Cerca nelle memorie di questa settimana

# Compact mode (saves tokens in long conversations)
Recall memories about authentication with compact=true

# With filters
Search memories about deployment from last week
Find all procedural memories about testing
```

### Project Context

Set context to associate memories with a specific project:

```
Set the project context to "ecommerce-api"
Now remember that this project uses Stripe for payments
```

Later, when working on the same project:
```
What do you remember about the ecommerce-api project?
```

### Knowledge Graph

```
# Create a relationship
Link memory [problem-id] to [solution-id] with type "fixes"

# Find related memories
What memories are related to [memory-id]?
Show me all memories that this one causes

# Find connections
Is there a path between [memory-a] and [memory-b]?

# Get suggestions
Suggest relationships for memory [id]
```

### Reflection and Observation

```
# Synthesize insights from related memories
Reflect on what we know about the authentication system

# Build a timeline of events
Reflect on the deployment history with style=timeline

# Compare approaches
Reflect on the pros and cons of our caching strategies with style=comparison

# Deep analysis
Reflect deeply on the project architecture with depth=deep

# Find memory clusters and generate observations (dry run first)
Observe patterns in my semantic memories

# Generate and store observations
Observe my episodic memories with dry_run=false
```

### Memory Management

```
# Update a memory
Update memory [id] to include the new API version

# Delete memories
Delete all memories about the old authentication system
Forget the deprecated deployment process

# Preview consolidation before applying changes
Run memoria_consolidate with dry_run=true and show me what would change.

# Export/Import
Export all memories to backup.json
Import memories from shared-knowledge.json
```

### Time Tracking

```
# Start tracking work
Start working on fixing the login timeout issue for AuthService

# Start a second parallel session
Start working on reviewing PR #42 for Memoria

# Check status — shows all active sessions
What am I working on?

# Add a note (auto-targets if only 1 session, asks if multiple)
Note: Found the bug - timeout was set to 10s instead of 30s

# Take a break
Pause work for lunch

# Resume
Resume working

# Stop a specific session when multiple are active
Stop working on the login fix - increased timeout to 30s

# Get reports
Show me my work report for this week
How much time did I spend on AuthService this month?
```

Time tracking supports:
- **Parallel sessions**: Run up to 5 active/paused sessions by default (configurable limit)
  - **Confirmation beyond 3**: Before opening a fourth or fifth session, `memoria_work_start` lists the already open sessions and asks the assistant to obtain your confirmation. After your explicit consent, the assistant retries with `confirm_parallel=true`. No session, client or project is created while confirmation is pending. Confirmation never overrides the configured maximum.
  - **Hybrid disambiguation**: With 1 session, everything works without `session_id` — fully transparent. With multiple sessions, the system asks you to specify which one
  - **Smart warnings**: Alerts for sessions open too long, duplicate sessions on the same project, and approaching the parallel limit
- **Categories**: coding, review, meeting, support, research, documentation, devops
- **Clients and Projects**: Track billable hours per client/project
- **GitHub integration**: Link sessions to issues and PRs
- **Pause/Resume**: Exclude breaks from work time
- **Reports**: Aggregate by period, client, project, or category

-----

## Tips for Effective Use

1. **Be specific**: "Remember the PostgreSQL connection string is postgres://..." is better than "Remember the database info"

2. **Use context**: Set project context when working on specific projects to keep memories organized

3. **Review duplicates** with `memoria_consolidate` in dry-run mode. Similarity identifies candidates. Only matching full text qualifies for a merge.

4. **Importance levels**: Mention importance for critical information: "This is important: never delete the production database"

5. **Natural language**: You don't need special syntax — just talk naturally about what you want to remember or recall

-----

## Configuration

All settings via environment variables with the `MEMORIA_` prefix:

### Core

|Variable                       |Default                 |Description                                     |
|-------------------------------|------------------------|-------------------------------------------------|
|`MEMORIA_QDRANT_HOST`          |—                       |Qdrant server host                               |
|`MEMORIA_QDRANT_PORT`          |`6333`                  |Qdrant port                                      |
|`MEMORIA_QDRANT_PATH`          |`~/.mcp-memoria/qdrant` |Local Qdrant storage path (if no host)            |
|`MEMORIA_OLLAMA_HOST`          |`http://localhost:11434`|Ollama server URL                                |
|`MEMORIA_EMBEDDING_MODEL`      |`nomic-embed-text`      |Embedding model                                  |
|`MEMORIA_EMBEDDING_DIMENSIONS` |`768`                   |Embedding vector dimensions                      |
|`MEMORIA_LLM_MODEL`            |`llama3.2`              |LLM for reflect and observe tools                |
|`MEMORIA_CACHE_ENABLED`        |`true`                  |Enable embedding cache                            |
|`MEMORIA_CACHE_PATH`           |`~/.mcp-memoria/cache`  |Path for embedding cache                          |
|`MEMORIA_CHUNK_SIZE`           |`500`                   |Target size in characters                          |
|`MEMORIA_CHUNK_OVERLAP`        |`50`                    |Hard split overlap, from 0 to chunk size minus 1                |
|`MEMORIA_DATABASE_URL`         |—                       |PostgreSQL URL (Knowledge Graph + Time Tracking)  |
|`MEMORIA_LOG_LEVEL`            |`INFO`                  |Logging level (DEBUG, INFO, WARNING, ERROR)       |
|`MEMORIA_LOG_FILE`             |—                       |Path to log file (in addition to stderr)          |
|`MEMORIA_HTTP_PORT`            |—                       |HTTP port (enables HTTP mode)                     |
|`MEMORIA_HTTP_HOST`            |`0.0.0.0`               |HTTP host to bind to                              |
|`MEMORIA_SKIP_UPDATE_CHECK`    |`false`                 |Disable startup update check                      |

### Inference backend (Ollama / MLX)

Embeddings and chat (used by `reflect`/`observe`) can each run on **Ollama** (default) or on an **OpenAI-compatible local server** such as `omlx` / `mlx_lm.server` — useful on Apple Silicon. The MLX backend is a plain HTTP client (no `mlx` libraries are imported), so it only activates when explicitly selected.

|Variable                          |Default                       |Description                                          |
|----------------------------------|------------------------------|-----------------------------------------------------|
|`MEMORIA_EMBEDDING_BACKEND`       |`ollama`                      |Embedding backend: `ollama` or `mlx`                 |
|`MEMORIA_LLM_BACKEND`             |`ollama`                      |Chat backend: `ollama` or `mlx`                      |
|`MEMORIA_MLX_HOST`                |`http://127.0.0.1:8000/v1`    |OpenAI-compatible server URL (must end with `/v1`)   |
|`MEMORIA_MLX_API_KEY`             |—                             |Bearer API key for the MLX server                    |
|`MEMORIA_MLX_EMBEDDING_MODEL`     |`multilingual-e5-base-mlx`    |Embedding model id on the MLX server                 |
|`MEMORIA_MLX_EMBEDDING_DIMENSIONS`|`768`                         |Embedding dimensions for the MLX model               |
|`MEMORIA_MLX_LLM_MODEL`           |`mlx-community--Llama-3.2-3B-Instruct-4bit`|Chat model id on the MLX server         |

> **MLX requires Apple Silicon** and is not available inside Docker/Linux or on Windows — though a container *can* reach an omlx server running on the host (e.g. `http://host.docker.internal:8000/v1`).
>
> **Switching the embedding model invalidates existing vectors.** Different models produce incompatible vector spaces, so existing memories must be re-embedded after changing `MEMORIA_EMBEDDING_MODEL`/backend. The two backends can be mixed (e.g. embeddings on MLX, chat on Ollama).

### Advanced tuning

|Variable                            |Default|Description                             |
|------------------------------------|-------|----------------------------------------|
|`MEMORIA_DEFAULT_MEMORY_TYPE`       |`episodic`|Default memory type for storage      |
|`MEMORIA_DEFAULT_RECALL_LIMIT`      |`5`    |Default number of results for recall    |
|`MEMORIA_MIN_SIMILARITY_SCORE`      |`0.5`  |Minimum similarity threshold for recall |
|`MEMORIA_CONSOLIDATION_THRESHOLD`   |`0.9`  |Similarity threshold for duplicate candidates  |
|`MEMORIA_FORGETTING_DAYS`           |`30`   |Days before forgetting unused memories  |
|`MEMORIA_MIN_IMPORTANCE_THRESHOLD`  |`0.3`  |Minimum importance to retain during forgetting|
|`MEMORIA_DB_MIGRATE`                |`true` |Run database migrations on startup      |
|`MEMORIA_DB_POOL_MIN`               |`2`    |Minimum database connection pool size   |
|`MEMORIA_DB_POOL_MAX`               |`10`   |Maximum database connection pool size   |
|`MEMORIA_WORK_MAX_PARALLEL_SESSIONS`|`5`    |Max parallel active/paused work sessions (0 = unlimited; confirmation still required beyond 3)|
|`MEMORIA_WORK_SESSION_WARNING_HOURS`|`8.0`  |Hours before a session triggers a forgotten-session warning|

-----

## Memory Types

### Episodic Memory
For events and experiences:
- Conversations
- Decisions made
- Problems encountered
- Meeting notes

### Semantic Memory
For facts and knowledge:
- Project configurations
- API endpoints
- Best practices
- Technical documentation

### Procedural Memory
For skills and procedures:
- Deployment workflows
- Build commands
- Testing procedures
- Common code patterns

-----

## Ollama Models

Memoria uses Ollama for two distinct purposes:

### Embedding Model (always active)

The embedding model converts text into vector representations for semantic search. It runs on every store, recall, and search operation.

| Variable | Default | Purpose |
|----------|---------|---------|
| `MEMORIA_EMBEDDING_MODEL` | `nomic-embed-text` | Text-to-vector conversion |

**Recommended:** `nomic-embed-text` is the best balance of quality and speed. Other supported models: `mxbai-embed-large` (1024d, higher quality), `bge-m3` (1024d, multilingual), `all-minilm` (384d, fastest).

> **Important**: Changing the embedding model after storing memories requires re-embedding all existing data (different models produce incompatible vectors). Stick with one model.

### LLM Model (reflect and observe only)

The LLM model is used exclusively by `memoria_reflect` and `memoria_observe` to generate natural language synthesis from retrieved memories. It is **not** used for basic store/recall/search operations.

| Variable | Default | Purpose |
|----------|---------|---------|
| `MEMORIA_LLM_MODEL` | `llama3.2` | Text generation for reflect/observe |

You can also override the model per-call using the `llm_model` parameter in either tool.

**Recommended models by hardware:**

| Model | Size | RAM | Quality | Speed | Best for |
|-------|------|-----|---------|-------|----------|
| `llama3.2` | 3B | ~4 GB | Good | Fast | Default, CPU-friendly |
| `gemma3:4b` | 4B | ~5 GB | Good | Fast | Alternative lightweight |
| `llama3.1:8b` | 8B | ~8 GB | Better | Medium | Better synthesis quality |
| `qwen2.5:7b` | 7B | ~7 GB | Better | Medium | Good multilingual support |
| `llama3.1:70b` | 70B | ~40 GB | Best | Slow | Maximum quality (GPU required) |

**Setup example:**

```bash
# Pull the embedding model (required)
ollama pull nomic-embed-text

# Pull an LLM model for reflect/observe (optional, only needed if you use these tools)
ollama pull llama3.2
```

**Docker configuration with custom LLM model:**

```bash
claude mcp add --scope user memoria -- \
  docker run --rm -i \
  --network memoria-network \
  -e MEMORIA_QDRANT_HOST=qdrant \
  -e MEMORIA_QDRANT_PORT=6333 \
  -e MEMORIA_DATABASE_URL=postgresql://memoria:memoria_dev@postgres:5432/memoria \
  -e MEMORIA_OLLAMA_HOST=http://host.docker.internal:11434 \
  -e MEMORIA_LLM_MODEL=llama3.1:8b \
  -e MEMORIA_LOG_LEVEL=WARNING \
  ghcr.io/trapias/memoria:latest
```

-----

## CLI Options

```bash
mcp-memoria                    # Start MCP server (stdio)
mcp-memoria --version          # Show version
mcp-memoria --update           # Update to latest version (native install only)
mcp-memoria --skip-update-check  # Start without checking for updates
```

Environment variable: `MEMORIA_SKIP_UPDATE_CHECK=true` disables the startup update check.

-----

## Alternative setups

### Local Python + Docker backend

Use Python 3.11 or newer. Install the `postgres` extra for graph and time tracking. The base package supports both MCP Python SDK 1.x (from 1.25) and 2.x. Version 1.10.0 was tested with 1.30.0, 2.3.0 and 2.4.0.

```bash
git clone https://github.com/trapias/memoria.git
cd memoria
python -m pip install -e ".[postgres]"

cd docker
docker network create memoria-network 2>/dev/null || true
docker compose -f docker-compose.central.yml up -d
```

**Claude Code** (CLI):

```bash
claude mcp add --scope user memoria \
  -e MEMORIA_QDRANT_HOST=localhost \
  -e MEMORIA_QDRANT_PORT=6333 \
  -e MEMORIA_DATABASE_URL=postgresql://memoria:memoria_dev@localhost:5433/memoria \
  -e MEMORIA_OLLAMA_HOST=http://localhost:11434 \
  -- python -m mcp_memoria
```

**Claude Code / Claude Desktop** (JSON):

```json
{
  "mcpServers": {
    "memoria": {
      "command": "python",
      "args": ["-m", "mcp_memoria"],
      "env": {
        "MEMORIA_QDRANT_HOST": "localhost",
        "MEMORIA_QDRANT_PORT": "6333",
        "MEMORIA_DATABASE_URL": "postgresql://memoria:memoria_dev@localhost:5433/memoria",
        "MEMORIA_OLLAMA_HOST": "http://localhost:11434"
      }
    }
  }
}
```

<details>
<summary><strong>OpenCode</strong> (opencode.json)</summary>

```json
{
  "mcp": {
    "memoria": {
      "type": "local",
      "command": ["python", "-m", "mcp_memoria"],
      "enabled": true,
      "environment": {
        "MEMORIA_QDRANT_HOST": "localhost",
        "MEMORIA_QDRANT_PORT": "6333",
        "MEMORIA_DATABASE_URL": "postgresql://memoria:memoria_dev@localhost:5433/memoria",
        "MEMORIA_OLLAMA_HOST": "http://localhost:11434"
      }
    }
  }
}
```

</details>

<details>
<summary><strong>Codex</strong> (CLI)</summary>

```bash
codex mcp add memoria --env MEMORIA_QDRANT_HOST=localhost --env MEMORIA_QDRANT_PORT=6333 --env "MEMORIA_DATABASE_URL=postgresql://memoria:memoria_dev@localhost:5433/memoria" --env "MEMORIA_OLLAMA_HOST=http://localhost:11434" -- python -m mcp_memoria
```

</details>

<details>
<summary><strong>Codex</strong> (desktop app for macOS — <code>~/.codex/config.toml</code>)</summary>

```toml
[mcp_servers.memoria]
command = "python"
args = ["-m", "mcp_memoria"]
enabled = true

[mcp_servers.memoria.env]
MEMORIA_QDRANT_HOST = "localhost"
MEMORIA_QDRANT_PORT = "6333"
MEMORIA_DATABASE_URL = "postgresql://memoria:memoria_dev@localhost:5433/memoria"
MEMORIA_OLLAMA_HOST = "http://localhost:11434"
```

</details>

To update a source checkout, run `git pull --ff-only && python -m pip install -e ".[postgres]"` from the repository root.

### Qdrant only (minimal setup)

For quick testing, without Knowledge Graph or Time Tracking.

```bash
mkdir -p memoria && cd memoria
curl -O https://raw.githubusercontent.com/trapias/memoria/main/docker/docker-compose.qdrant-only.yml
docker compose -f docker-compose.qdrant-only.yml up -d
```

Configure your MCP client (Docker or Python, without `MEMORIA_DATABASE_URL`):

```json
{
  "mcpServers": {
    "memoria": {
      "command": "docker",
      "args": [
        "run", "-i", "--rm",
        "--network", "memoria-network",
        "-e", "MEMORIA_QDRANT_HOST=qdrant",
        "-e", "MEMORIA_QDRANT_PORT=6333",
        "-e", "MEMORIA_OLLAMA_HOST=http://host.docker.internal:11434",
        "-e", "MEMORIA_LOG_LEVEL=WARNING",
        "ghcr.io/trapias/memoria:latest"
      ]
    }
  }
}
```

### HTTP/SSE Transport

> **Warning**: HTTP mode is for testing/development only. It shares WorkingMemory across all connected clients, which can cause context confusion.

For scenarios where you can't spawn processes (web apps, remote access):

```bash
# Start HTTP server
cd docker && docker compose -f docker-compose.http.yml up -d
```

Add the SSE URL to your client configuration.

```json
{
  "mcpServers": {
    "memoria": {
      "url": "http://localhost:8765/sse"
    }
  }
}
```

**Endpoints:**
- `GET /sse` — SSE connection endpoint
- `POST /messages/` — Message endpoint
- `GET /health` — Health check

-----

## Backup and restore

### Repairing incomplete memories

Earlier versions could leave long memories without chunk zero after consolidation. If `memoria_stats` reports these groups, [back up Qdrant](#manual-backup) first. From a source checkout, use the same Qdrant connection, chunk settings and embedding model as the server.

```bash
# Preview repairs without writing any points
python scripts/repair_missing_chunk0.py
```

Review the report before adding `--apply`. The script only recreates the first chunk when it can reproduce the surviving chunks exactly.

### Manual backup

Run the following commands from a source checkout. These backups cover Qdrant. Back up PostgreSQL separately to preserve graph relations and work sessions.

```bash
# Full backup with vectors (recommended)
uv run scripts/backup_memoria.py

# Custom output directory, keep last 5 backups
uv run scripts/backup_memoria.py --output-dir /path/to/backups --keep 5

# Connect to non-default Qdrant
uv run scripts/backup_memoria.py --host 192.168.1.100 --port 6333
```

Backup files are named `memoria-backup-YYYYMMDD-HHMMSS.json` and include all three collections (episodic, semantic, procedural) with vectors.

### Automated backup (macOS)

Use a LaunchAgent to schedule automatic backups. Create `~/Library/LaunchAgents/com.memoria.backup.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.memoria.backup</string>
    <key>ProgramArguments</key>
    <array>
        <string>/opt/homebrew/bin/uv</string>
        <string>run</string>
        <string>--directory</string>
        <string>/path/to/mcp-memoria</string>
        <string>scripts/backup_memoria.py</string>
        <string>--keep</string>
        <string>20</string>
    </array>
    <key>StartCalendarInterval</key>
    <array>
        <dict><key>Hour</key><integer>1</integer><key>Minute</key><integer>0</integer></dict>
        <dict><key>Hour</key><integer>7</integer><key>Minute</key><integer>0</integer></dict>
        <dict><key>Hour</key><integer>13</integer><key>Minute</key><integer>0</integer></dict>
        <dict><key>Hour</key><integer>19</integer><key>Minute</key><integer>0</integer></dict>
    </array>
    <key>StandardOutPath</key>
    <string>/Users/you/.mcp-memoria/backups/backup.log</string>
    <key>StandardErrorPath</key>
    <string>/Users/you/.mcp-memoria/backups/backup-error.log</string>
</dict>
</plist>
```

Load with: `launchctl load ~/Library/LaunchAgents/com.memoria.backup.plist`

On Linux, use a cron job instead:

```bash
# Every 6 hours
0 1,7,13,19 * * * cd /path/to/mcp-memoria && uv run scripts/backup_memoria.py --keep 20
```

### Restore

> **Note**: Full restore requires a backup created with `include_vectors: true` (the default for `backup_memoria.py`). Backups created via `memoria_export` without `include_vectors` cannot be restored directly — they would need re-embedding.

```
# From Claude
Import memories from ~/.mcp-memoria/backups/memoria-backup-20260207-130120.json

# Via Python script
python -c "
from qdrant_client import QdrantClient
import json

client = QdrantClient(host='localhost', port=6333)
backup = json.load(open('path/to/backup.json'))

for coll, items in backup['collections'].items():
    points = [{'id': p['id'], 'vector': p['vector'], 'payload': p['payload']} for p in items]
    # Upsert in batches of 100
    for i in range(0, len(points), 100):
        client.upsert(collection_name=coll, points=points[i:i+100])
"
```

### Multi-machine sync

```bash
# Incremental bidirectional sync
python scripts/sync_qdrant.py

# Dry run (preview without changes)
python scripts/sync_qdrant.py --dry-run

# Verbose output
python scripts/sync_qdrant.py -v

# Reset sync state (treat all points as new, no deletions)
python scripts/sync_qdrant.py --reset-state
```

Edit the script to set your node addresses:

```python
LOCAL_URL = "http://localhost:6333"
REMOTE_URL = "http://your-server.local:6333"
```

**Safety features:**

The sync script includes multiple layers of protection against accidental data loss:

1. **Pre-sync backup**: A full snapshot of local data is saved to `~/.mcp-memoria/backups/pre-sync/` before every sync run (last 5 kept)
2. **Fetch error detection**: If a node fails to respond, the sync aborts instead of treating it as "all data deleted"
3. **Empty-vs-full asymmetry check**: If one side has 0 points and the other has many, the sync skips that collection (likely a connectivity issue, not a real deletion)
4. **Deletion cap**: Maximum 20 deletions per sync run; anything above aborts with a warning

#### Automated sync (macOS)

Create `~/Library/LaunchAgents/com.memoria.qdrant-sync.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.memoria.qdrant-sync</string>
    <key>ProgramArguments</key>
    <array>
        <string>/path/to/mcp-memoria/.venv/bin/python</string>
        <string>/path/to/mcp-memoria/scripts/sync_qdrant.py</string>
    </array>
    <key>StartInterval</key>
    <integer>3600</integer>
    <key>StandardOutPath</key>
    <string>/tmp/qdrant-sync.log</string>
    <key>StandardErrorPath</key>
    <string>/tmp/qdrant-sync.log</string>
</dict>
</plist>
```

-----

## Skill: `/memoria-guide`

If you use Claude Code or OpenCode, type `/memoria-guide` at any time for a quick reference to all Memoria tools without leaving your conversation. This skill provides:

- Complete list of all memory, knowledge graph, and time tracking tools
- Memory types reference (episodic, semantic, procedural)
- Importance level guidelines (0-1 scale)
- Common usage patterns and examples
- Tag naming conventions
- Session workflow recommendations

#### Installing the Skill

The skill is included in the repository at `.claude/skills/memoria-guide/SKILL.md`. Both Claude Code and OpenCode discover skills from the same `.claude/skills/` directory.

**Option 1: Project-level (automatic)**

If you're working inside the `mcp-memoria` directory, the skill is automatically available — no installation needed.

**Option 2: User-level (available in all projects)**

To make the skill available globally in any project:

```bash
# Create the user skills directory if it doesn't exist
mkdir -p ~/.claude/skills

# Copy the skill directory (skills must be directories, not single files)
cp -r .claude/skills/memoria-guide ~/.claude/skills/
```

> **Note**: After installing or updating skills, restart Claude Code or OpenCode for changes to take effect.

-----

## Troubleshooting

### "Failed to connect" on startup

Make sure backend services are running **before** launching your client:

```bash
# Qdrant
curl http://localhost:6333/readyz

# Ollama
curl http://localhost:11434/api/tags

# Embedding model
ollama list | grep nomic-embed-text

# PostgreSQL
docker exec memoria-postgres pg_isready -U memoria
```

### "Connection refused" errors

- Ensure services are running: `docker compose -f docker-compose.server.yml ps`
- For Docker setups, verify the network: `docker network ls | grep memoria`
- Check firewall settings if running on remote servers

### Memories not being found

- Run `memoria_stats` to verify memories are being stored
- Check that the embedding model is working
- Use `memoria_get` with the exact ID or pass `explain: true` to `memoria_recall` to inspect ranking

### Slow performance

- The first query may be slow as models are loaded into memory
- Ensure Ollama is using GPU acceleration if available
- Consider using a smaller embedding model for faster results

### Debug Mode

Enable debug logging for more information:

```bash
export MEMORIA_LOG_LEVEL=DEBUG
```

Or in Claude config:
```json
{
  "env": {
    "MEMORIA_LOG_LEVEL": "DEBUG",
    "MEMORIA_LOG_FILE": "/tmp/memoria.log"
  }
}
```

### Full reset

```bash
# Warning: irreversible — deletes all data
docker compose -f docker-compose.server.yml down -v
docker compose -f docker-compose.server.yml up -d
```

-----

## Development

```bash
git clone https://github.com/trapias/memoria.git
cd memoria
pip install -e ".[dev]"

pytest                          # Run tests
mypy src/mcp_memoria           # Type checking
ruff check src/mcp_memoria     # Linting

# Build Docker images locally
docker build -t mcp-memoria -f docker/Dockerfile .
docker build -t memoria-ui -f docker/Dockerfile.ui .
```

-----

## Contributing

Contributions are welcome! Please read CONTRIBUTING.md before opening a PR.

- **Found a bug?** Open an [Issue](https://github.com/trapias/memoria/issues)
- **Have an idea?** Start a [Discussion](https://github.com/trapias/memoria/discussions)
- **Like the project?** A star on GitHub goes a long way!

-----

## License

Distributed under the **Apache 2.0** license — free for personal and commercial use.
