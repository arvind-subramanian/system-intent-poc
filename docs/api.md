# HTTP API (via frontend proxy)

When running with Docker Compose, call these paths on http://localhost:8080 (nginx proxies `/api` and `/healthz` to the backend).

- `GET /healthz`
- `GET /api/intent/baseline`
- `GET /api/intent/graph`
- `GET /api/intent/entities/{entity_key}`
- `GET /api/interpretation/mode`
- `POST /api/interpretation/mode`
- `GET /api/interpretation/config`
- `POST /api/interpretation/config`
- `POST /api/inputs/text`
- `POST /api/inputs/image`
- `GET /api/proposals/{id}`
- `POST /api/proposals/{id}/decision`
- `POST /api/prompts/build`
- `GET /api/prompts`
- `GET /api/prompts/{prompt_key}`
