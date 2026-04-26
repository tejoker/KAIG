# KAIG Atlas Frontend

React/Vite frontend for the KAIG Atlas backend.

## Local Development

Start the backend from the repo root:

```bash
python scripts/atlas.py serve --host 127.0.0.1 --port 8765
```

Start the frontend:

```bash
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`.

Or run both services together from the repo root:

```bash
make dev
```

If the page says "Atlas backend is not reachable":

- Keep the backend command running in its own terminal.
- Open `http://127.0.0.1:8765/health` in your browser.
- If that browser URL fails, restart the backend and refresh the frontend.
- Do not type `/questions` into the backend terminal; it is an HTTP server,
  so endpoints must be opened in the browser or requested with `curl`.

## Environment

Create `frontend/.env.local` if the backend is not on the default local URL:

```bash
VITE_ATLAS_API_BASE_URL=http://127.0.0.1:8765
```

For Vercel, set `VITE_ATLAS_API_BASE_URL` to the public Atlas backend URL.

Important: a Vercel frontend cannot call `127.0.0.1` in production. The backend
must be deployed publicly or proxied through a serverless/API layer.
