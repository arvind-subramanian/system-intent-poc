# Contributing

Issues and pull requests are welcome.

## Useful contributions

- A failing demo path or fixture (steps + expected vs actual)
- Clarifications to the README or walkthrough
- Small bug fixes with a short description of impact

Security-relevant findings: see [SECURITY.md](SECURITY.md) first.

## Local checks

```bash
docker compose up --build
# and / or
cd backend && pip install -r requirements.txt && pytest
```

This is a PoC. Prefer small, reviewable changes over large refactors.
