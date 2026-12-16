# Security

This project is a **local research prototype**.

## Live AI keys

API keys entered in **AI settings** (or `INTERPRETATION_API_KEY`) are held in the backend process memory for that run. Anyone who can open the UI can supply a key and spend quota.

- Use Fixture mode for demos without keys.
- Do not publish `http://localhost:8080` (or equivalent) to the internet with a real key.
- Do not commit `.env` or real keys. See `.env.example`.

## Reporting

Report security-relevant findings privately via GitHub: Security → Report a vulnerability on https://github.com/arvind-subramanian/system-intent-poc (enable private vulnerability reporting in repository settings if needed). Do not open a public issue for key leakage or auth bypasses.
