# Security

MIRAGE is a research prototype. It does not process real user data,
real payments, or real third-party accounts. All external effects (email,
calendar) go through mocked/simulated providers described in
`docs/security/THREAT_MODEL.md`.

## Reporting

Please report vulnerabilities privately through GitHub's "Report a
vulnerability" button on the Security tab, not in a public issue.

## Baseline security requirements (spec section 46)

- Secrets are provided via environment variables only; `.env` is gitignored
  and must never be committed.
- API keys and authorization headers are redacted in logs
  (`src/mirage/security/redaction.py`).
- Full prompts are not logged by default.
- Artifact filesystem paths are restricted and validated against traversal
  (`src/mirage/security/validation.py`).
- All model output is validated through Pydantic schemas before use.
- No arbitrary Python or shell execution is triggered from model output.
- No arbitrary URL fetching is triggered from model output.
- No real external tools are integrated; only mock email, virtual files, and
  mock calendar.
- Development-only routes (`/api/v1/dev/*`) are disabled unless
  `MIRAGE_DEV_ROUTES=true` and `MIRAGE_ENV=development`.

See `docs/security/THREAT_MODEL.md` and `docs/security/SAFETY_BOUNDARIES.md`
for the full threat model, produced as part of Phase 14.
