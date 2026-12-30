## Summary
<!-- Briefly describe what this PR changes and why. -->

## Type of Change
- [ ] Bug fix
- [ ] Security / SSRF hardening
- [ ] Feature
- [ ] Tests / CI / Docker
- [ ] Documentation / frontend polish

## Checklist
- [ ] `ruff check app api tests` passes
- [ ] `pytest` passes offline (no live network calls)
- [ ] `node --check app/static/app.js` passes
- [ ] No secrets or `.env` files committed
- [ ] README updated if endpoints, schemas, or env vars changed
