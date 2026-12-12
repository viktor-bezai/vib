# Local dev

## Frontend packages

The dev container keeps `node_modules` in its own Docker volume, so it keeps the old packages after
a pull that changes `frontend/package-lock.json` (a Dependabot merge, for example). Rebuild it with
a fresh volume (2026-12-12: dev still ran Next 15 after the Next 16 upgrade):

```bash
cd docker && docker compose up -d --build -V vib-frontend
```

`next dev` rewrites a block in `frontend/AGENTS.md` when Next changes; commit it, or it stays a local change.
