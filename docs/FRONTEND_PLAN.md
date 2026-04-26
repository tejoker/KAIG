# Frontend Plan

## Goal

Build a judge-facing frontend that makes KAIG Atlas feel like a research command
center, not a generic chatbot.

## Current Implementation

`frontend/` contains a Vite + React app that:

- checks Atlas backend health
- loads the `/demo` report bundle
- exposes fast report buttons
- supports targeted model/component/source-packet lookups
- keeps caveats visible next to answers
- shows raw evidence JSON for transparency

## Local Run

```bash
python scripts/atlas.py serve --host 127.0.0.1 --port 8765
cd frontend
npm install
npm run dev
```

Or from repo root:

```bash
make dev
```

The backend must stay running in its own terminal. If the frontend cannot reach
it, verify `http://127.0.0.1:8765/health` in the browser.

## Vercel

Set this environment variable:

```bash
VITE_ATLAS_API_BASE_URL=https://your-public-atlas-backend.example.com
```

A Vercel frontend cannot call your local `127.0.0.1` backend after deployment.
Detailed deployment settings: `docs/VERCEL_DEPLOYMENT.md`.

## Lovable

If using Lovable, point it at the Atlas API contract:

- `docs/ATLAS_API.md`
- `schema/atlas_report.schema.json`
- `frontend/src/App.tsx`
- `frontend/src/styles.css`

Keep these product rules:

- Show caveats near answers.
- Never hide provenance.
- Prefer report cards over chatbot-only UX.
- Make the demo flow one click: core, timeline, diff, novelty, benchmark risk,
  source queue.
