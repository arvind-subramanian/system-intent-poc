# GitHub launch checklist (editor)

Do these in the GitHub UI for https://github.com/arvind-subramanian/system-intent-poc after the polish commit is pushed.

## About

- **Description:** `Runnable PoC: controlled engineering agents with System Intent at the center. Accompanying demo for OSIS (not the standard).`
- **Website:** `https://open-system-intent-specification.fragrant-night-b3e2.workers.dev/`
- **Topics:** `system-intent`, `ai-agents`, `proof-of-concept`, `docker`, `fastapi`, `react`

## Social preview

Settings → General → Social preview → upload `docs/images/hero-proposal.png`.

## Security

Settings → Code security → enable **Private vulnerability reporting** (see `SECURITY.md`).

## Optional CLI (if `gh` is installed)

```bash
gh repo edit arvind-subramanian/system-intent-poc \
  --description "Runnable PoC: controlled engineering agents with System Intent at the center. Accompanying demo for OSIS (not the standard)." \
  --homepage "https://open-system-intent-specification.fragrant-night-b3e2.workers.dev/" \
  --add-topic system-intent \
  --add-topic ai-agents \
  --add-topic proof-of-concept \
  --add-topic docker \
  --add-topic fastapi \
  --add-topic react
```

## Still for you

1. Host the demo video (YouTube/Vimeo/Release) and replace `TODO(editor):` video line in `README.md`.
2. Publish the Substack article and replace `TODO(editor): Substack URL` in `README.md`.
3. In the Substack post, link this repo, OSIS-RFC, and the specification site.
4. Rebuild/redeploy the OSIS docs site so the Contribute page and footer “Runnable PoC” link go live.
