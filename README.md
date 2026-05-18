# GitHub Repo Insights API

This is a small FastAPI service I built that fetches information about a public GitHub repository, caches it locally in SQLite, computes aggregate activity metrics over commits and pull requests, and exposes two LLM-powered endpoints — a structured narrative summary and a tool-calling Q&A — so I can ask natural-language questions about a repo and get answers grounded in real numbers.

Full setup steps, metric definitions, architecture notes, and curl examples live in **[NOTES.md](docs/NOTES.md)**.

## Quick start

```bash
cp .env.example .env       # then add your OPENAI_API_KEY
docker compose up --build
curl http://127.0.0.1:8000/health
```

Once the service is up, the interactive Swagger UI at <http://127.0.0.1:8000/docs> documents every endpoint and lets me fire requests directly from the browser.

## Screenshots

![Swagger UI listing every endpoint](docs/swagger.png)


![Sample response from the LLM ask endpoint](docs/ask_endpoint.png)


![Second Sample response from the LLM ask endpoint](docs/ask_endpoint2.png)
---

## Endpoints

| Method | Path                                  | Purpose                                              |
| ------ | ------------------------------------- | ---------------------------------------------------- |
| GET    | `/health`                             | Liveness check                                       |
| GET    | `/repos/{owner}/{name}`               | Cached basic repository metadata                     |
| GET    | `/repos/{owner}/{name}/stats`         | Aggregate commit and pull request statistics         |
| GET    | `/repos/{owner}/{name}/summary`       | LLM-generated narrative report with evidence chain   |
| POST   | `/repos/{owner}/{name}/ask`           | Natural-language Q&A over the repo via tool calling  |

## Project structure

```
.
├── app/
│   ├── api.py              # FastAPI app + lifespan + exception handlers
│   ├── config.py           # pydantic-settings, YAML + .env
│   ├── deps.py             # shared FastAPI dependencies
│   ├── db/                 # SQLAlchemy ORM models and session
│   ├── models/             # Pydantic request/response models
│   ├── routers/            # HTTP layer
│   ├── services/           # GitHub client, cache layer, OpenAI services
│   └── tools/              # Tool registry exposed to the /ask endpoint
├── config/
│   └── config.yaml         # Non-secret runtime settings
├── data/                   # SQLite database (host-mounted in Docker)
├── docs/                   # NOTES.md and screenshots
├── prompts/                # LLM system prompts
├── Dockerfile
├── docker-compose.yml
├── .env.example
└── main.py                 # Entry point (also re-exports `app`)
```