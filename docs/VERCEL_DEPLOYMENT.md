# Vercel Deployment

The React frontend lives in `frontend/`.

## Vercel Settings

- Framework preset: `Vite`
- Root directory: `frontend`
- Build command: `npm run build`
- Output directory: `dist`
- Install command: `npm ci`

## Environment Variable

Set:

```bash
VITE_ATLAS_API_BASE_URL=https://your-public-atlas-backend.example.com
```

Important: Vercel cannot call `http://127.0.0.1:8765` in production. That URL is
only valid from your local machine while the Atlas backend is running locally.

## Local Preview

From repo root:

```bash
python scripts/atlas.py serve --host 127.0.0.1 --port 8765
make frontend-dev
```

Open `http://127.0.0.1:5173`.

## Backend Deployment Needed

The current Atlas backend is a stdlib Python HTTP server. For a public Vercel
frontend, deploy the backend separately with a service that can run a long-lived
Python process, such as Render, Fly.io, Railway, or a small VPS.

After deploying the backend, set `VITE_ATLAS_API_BASE_URL` in Vercel to that
public backend URL.
