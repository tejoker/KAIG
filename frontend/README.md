# KAIG Atlas Frontend

React + Vite UI for the KAIG Atlas backend. Browses models, components, and
quote-backed claims from `seed/seed.json`.

## Commands

```bash
cd frontend
npm install        # one-time
npm run dev        # http://127.0.0.1:5173
npm run build      # type-check + production bundle in dist/
```

The dev server expects the Atlas backend at `http://127.0.0.1:8765`:

```bash
python scripts/atlas.py serve --host 127.0.0.1 --port 8765
```

Or run both together from the repo root with `make dev`.

## Offline snapshot

If the backend is unreachable the frontend falls back to the bundled snapshot
at `src/snapshot.json`. Regenerate it whenever `seed/seed.json` changes:

```bash
python frontend/scripts/build-snapshot.py
```

That script invokes the same report builders used by `atlas.py serve`, so the
offline data stays consistent with the live API responses.

## Environment

Set `VITE_ATLAS_API_BASE_URL` to point at a non-default backend. Example
`frontend/.env.local`:

```bash
VITE_ATLAS_API_BASE_URL=http://127.0.0.1:8765
```

For a deployed frontend (Vercel etc.) the backend must be reachable from the
public internet; the bundled `127.0.0.1` candidate is only useful in local dev.
