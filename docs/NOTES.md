# Notes

## Metrics

The `/repos/{owner}/{name}/stats` endpoint returns aggregate numbers computed over the locally cached subset of commits and pull requests for a repository. Each metric is a simple, derived figure — no text analysis — so the values are easy to reason about and cheap to refresh. The cached subset is capped by pagination (`per_page * max_pages` in `config/config.yaml`), so the numbers describe the recent activity window rather than the project's full history.

### Commit metrics

- **`total`** — count of commits in the local cache. The denominator behind the rate-based metrics, useful as a sanity check on the sample size.
- **`last_commit_at`** — author date of the most recent cached commit. A quick liveness signal: a recent timestamp suggests an active project, a stale one suggests abandonment or a freeze.
- **`in_last_7_days`** and **`in_last_30_days`** — commit counts in the past week and past month. Two windows together surface short-term spikes (release sprints, hotfixes) against the broader monthly cadence.
- **`unique_authors`** — number of distinct committers in the cached window. A crude diversity check; a low number flags bus-factor risk.
- **`top_author_last_30_days`** — the GitHub login with the most commits in the past month, paired with their count. Pinpoints the dominant contributor in current activity so the summary endpoint can call out contributor concentration explicitly.

### Pull request metrics

- **`total`**, **`open`**, **`closed`**, **`merged`** — basic state breakdown over cached PRs. `closed` excludes merges so the three terminal states don't overlap; together they show overall throughput and how much work ends up shipped versus abandoned.
- **`last_merged_at`** — timestamp of the most recent merge. Complements `last_commit_at`: merge activity reflects reviewed, integrated work rather than raw author activity.
- **`merged_in_last_30_days`** and **`opened_in_last_7_days`** — recent merge and intake rates. Together they hint at whether the project is shipping faster than it is taking on new work, or the other way around.
- **`avg_hours_to_merge`** — mean turnaround for merged PRs, in hours. A rough proxy for review velocity: tens of hours suggests a healthy review cycle, hundreds suggests bottlenecks.

## Running locally

Prerequisites: Docker and Docker Compose, plus an OpenAI API key. A GitHub personal access token is optional — without one, the public unauthenticated GitHub API is used (lower rate limit but works for public repositories).

1. **Clone the repository and `cd` into it.**
```bash
   git clone <repo-url>
   cd <repo-folder>
```
   *If the clone fails, check the URL and your network or SSH key setup.*

2. **Confirm Docker is ready.**
```bash
   docker --version
   docker compose version
```
   *Both should print versions. If they don't, install Docker Engine and the Compose plugin for your platform.*

3. **Create your local environment file from the template.**
```bash
   cp .env.example .env
```
   *If `cp` errors out, you are in the wrong directory — make sure you are at the repo root.*

4. **Open `.env` in your editor and fill in `OPENAI_API_KEY`.** Leave `GITHUB_API_KEY` commented out unless you have a personal access token handy.
   *If LLM endpoints later return 502 with "OpenAI authentication failed", the key is wrong or the line was left blank — re-check `.env`.*

5. **Build and start the API.**
```bash
   docker compose up --build
```
   *On success, you'll see uvicorn logs ending in `Application startup complete.` If the build fails with permission errors, check that your user is in the `docker` group, or prefix the command with `sudo`.*

6. **Verify the API is up from another terminal.**
```bash
   curl -s http://127.0.0.1:8000/health
```
   *Expect `{"status":"ok"}`. If you get connection refused, the container has not finished starting yet — wait a few seconds and retry.*

7. **Open the interactive docs in a browser.** The Swagger UI at http://127.0.0.1:8000/docs documents every endpoint and can also be used directly to fire requests, which is the easiest way to explore the API without leaving the browser.

When done, stop the stack with `docker compose down`. The SQLite cache survives on the host under `./data/`, so a restart picks up where the previous run left off.

### Curl examples

```bash
# Health
curl -s http://127.0.0.1:8000/health

# Basic repo info (cached after the first call)
curl -s http://127.0.0.1:8000/repos/fastapi/fastapi

# Aggregate commit and PR stats
curl -s http://127.0.0.1:8000/repos/fastapi/fastapi/stats

# LLM-generated narrative summary
curl -s http://127.0.0.1:8000/repos/fastapi/fastapi/summary

# Natural-language question answered via tool calls
curl -s -X POST http://127.0.0.1:8000/repos/fastapi/fastapi/ask \
     -H 'Content-Type: application/json' \
     -d '{"question": "How active has this repo been lately?"}'
```

## Architecture and main decisions

I structured the service as a FastAPI application in three layers: thin **routers** under `app/routers/` that handle HTTP, **services** under `app/services/` that own the business logic (caching, GitHub fetching via `httpx`, and OpenAI Responses API calls), and a small **persistence layer** under `app/db/` built on SQLAlchemy ORM over SQLite. Shared resources (the GitHub client, the cache-aware `RepoService`, the OpenAI client, and the two LLM services) are constructed once in the FastAPI lifespan and reused across requests. Configuration is split between `config/config.yaml` for non-secret tuning knobs and `.env` for secrets, unified through `pydantic-settings`. Tool definitions for the Q&A endpoint live in `app/tools/registry.py` and are scoped to the request's repository so the model does not have to repeat the owner and name on every call.

A few deliberate choices I made: **uv over pip** for environment management because it is substantially faster, locks dependencies reproducibly in `uv.lock`, and plays nicely with Docker layer caching; **FastAPI** for the HTTP layer because Pydantic-driven request and response models combined with the auto-generated OpenAPI and Swagger UI gave me documentation essentially for free, which mattered more here than maximum throughput; **GitHub** as the data source because public repository activity is rich enough to produce interesting derived metrics without authentication friction, and the REST API is stable and well-documented; and **SQLite** for the local cache because the workload is single-process and modest, the file is trivial to mount as a Docker volume for persistence, and avoiding a separate database service keeps the whole project to one container.

### Optional features

- **Caching of upstream GitHub responses with TTL.** Repository metadata, commits, and pull requests land in SQLite after the first fetch, with a configurable freshness window (`freshness_ttl_seconds` in `config/config.yaml`). Subsequent requests within the window are served entirely from the local cache; once stale, the service refetches from GitHub and replaces the cached rows. This keeps the service fast, polite to GitHub's rate limits, and resilient to brief upstream blips.
- **LLM-powered `/ask` endpoint with tool calling.** A second LLM endpoint accepts a free-form natural-language question alongside the repository coordinates and answers it by invoking a small set of pre-defined tools (`get_repository_overview`, `list_commits`, `list_pull_requests`) against the local cache. The model decides which tools to call, and the service synthesises a final answer from the results, bounded by a maximum-iteration safety cap.
- **Containerization with Docker.** A `Dockerfile` and `docker-compose.yml` package the API, its dependencies, and a host-mounted `./data/` volume for SQLite persistence into a single command to launch. After cloning the repo and creating `.env`, `docker compose up --build` is the entire path from zero to a running service.

## What I'd do next

Two areas I would prioritise with another day. First, **guardrails around the LLM surface**: input validation on the `/ask` question (length caps and a prompt-injection screen for instructions that try to override the system prompt), plus output checks on both LLM endpoints — schema validation already runs on the summary, but a quick toxicity and PII pass on the free-form `/ask` response would harden it for less-trusted callers. Second, **API hardening**: per-client rate limiting to protect the OpenAI budget from misuse or runaway loops, and an API key or bearer-token gate on the endpoints so the deployment can be exposed beyond `localhost` safely.


## What I used AI for

I used ChatGPT for initial brainstorming around the metrics and compelling insights that could potentially be extracted from GitHub. I also used it to evaluate technology choices, such as uv vs. pip, for this project. Once I had a rough plan for the metrics, technologies, and overall approach, I switched to Claude for implementation assistance. I built the project in several iterative steps, focusing on one logical component at a time. At each stage, I thoroughly described an isolated subsystem with as much detail as possible and asked Claude to generate the corresponding implementation code. I then tested each module in isolation, refined parts of the code to better match my preferences, retested, and proceeded to the next component. I continued this iterative process until the project was fully implemented—primarily with Claude’s assistance, but with significant modifications and improvements made by me.