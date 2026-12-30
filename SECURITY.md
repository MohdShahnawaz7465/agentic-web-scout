# Security Policy

## Reporting a Vulnerability

Please do **not** open a public issue for security vulnerabilities (especially SSRF bypasses, DNS rebinding, XSS, or DoS issues). Report them privately via GitHub Security Advisories or contact the maintainer directly with reproduction steps and impact.

## Built-in Security Safeguards

- **SSRF guard** (`app/services/scraper.py`): Rejects non-HTTP(S) schemes, embedded URL credentials, `localhost`/`.local`, private, loopback, link-local (including `169.254.169.254`), multicast, reserved, unspecified, and IPv4-mapped IPv6 addresses across redirect hops (up to `MAX_REDIRECTS`).
- **Response guards:** Streams responses with `Content-Type` allowlist (`text/html`, `application/xhtml+xml`, `text/plain`) and strict byte limit (`MAX_RESPONSE_BYTES`, default 2 MiB).
- **CORS & Headers:** Explicit `ALLOWED_ORIGINS` (`allow_credentials` disabled for wildcard `*`), plus `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, and `Permissions-Policy`.
- **Rate limiting:** Per-IP sliding-window limiter (`RATE_LIMIT_PER_MINUTE`) returning HTTP `429` + `Retry-After`.
- **Sanitized errors:** Logs full exceptions server-side without leaking raw internal stack traces to clients.
- **Non-root container:** Multi-stage `Dockerfile` runs under dedicated `appuser`.

## Known Limitations

- DNS resolution and connection still occur in separate steps in `httpx`; for high-security multi-tenant production deployments, place egress traffic behind a dedicated outbound proxy enforcing IP policies at the network layer.
