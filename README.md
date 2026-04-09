# CopyPilot Pacifica

CopyPilot is a local-first copy-trading demo built on:

- `backend/`: FastAPI + SQLAlchemy API for trader scoring, risk controls, follow relationships, copied positions, and activity events
- `frontend/`: Next.js dashboard for seeding demo data, managing workspaces, following traders, simulating copy risk, and triggering demo trades

## Local Run

### Backend

```bash
cd backend
python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Backend health check:

```bash
curl http://127.0.0.1:8000/health
```

### Frontend

```bash
cd frontend
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000 npm run dev -- --hostname 127.0.0.1 --port 3000
```

Open:

- `http://127.0.0.1:3000`

## Frontend Verification

Use these commands inside `frontend/`:

```bash
npm run lint
npm run build:webpack
```

`build:webpack` is included because webpack succeeds reliably in constrained environments where Turbopack may be blocked.

## Demo Flow

Once the dashboard is open:

1. Use `Demo Lab` -> `Launch instant demo`
2. Confirm the seeded wallet is loaded inside `Workspace`
3. Inspect the seeded follow relationship, copied position, and activity feed
4. Use `Demo Lab` -> `Apply market move` to test live PnL updates and TP/SL closures

If you want the manual flow instead:

1. Use `Demo Lab` -> `Seed demo environment`
2. Use `Follow` to follow one of the seeded traders
3. Use `Demo Lab` -> `Trigger demo trade`
4. Inspect `Positions` and `Activity`
5. Use `Demo Lab` -> `Apply market move`

## Terminal Smoke Test

Run inside the repo root after the backend is up:

```bash
./scripts/demo_smoke.sh
```

You can also target a different demo wallet:

```bash
./scripts/demo_smoke.sh 0xanother-demo-user
```

## Useful API Endpoints

- `GET /api/v1/traders`
- `POST /api/v1/traders/{trader_id}/score`
- `POST /api/v1/users`
- `PUT /api/v1/users/{address}/settings`
- `POST /api/v1/follow`
- `GET /api/v1/positions/{user_address}`
- `GET /api/v1/events/{user_address}`
- `GET /api/v1/simulate`
- `POST /api/v1/demo/seed`
- `POST /api/v1/demo/bootstrap`
- `POST /api/v1/demo/trade`
- `POST /api/v1/demo/price`

## Backend Test Suite

Run inside `backend/`:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_backend_readiness
```
