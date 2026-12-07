# Backend

FastAPI API for Retros. Routes are in `app/routes/`, reusable SQL and provider logic in `app/core/`, and database access in `app/db/database.py`.

## Configuration

Copy `.env.example` to `backend/.env` and configure the database, shared password, session secret and Supabase values. Replace the example placeholders. `SUPABASE_URL` must be the project base URL only (for example, `https://<project-ref>.supabase.co`), without `/rest/v1` or `/storage/v1`. Keep secrets out of frontend `VITE_*` variables; `backend/.env` is gitignored.

Retros shares Finance Tracker's Supabase project and database, but all Retros SQL targets the dedicated `retros` schema. Run `migrations/*.sql` in numeric order in the project's SQL Editor. If `001_initial_schema.sql` was already run, apply `002_integer_hour_readings.sql` to enforce integer real/billed-hour columns. Create the private Storage bucket named `horometer-photos` in that same project before uploads, extraction, or photo viewing will work. Schema separation organizes tables but does not restrict the shared project's elevated credentials.

`GEMINI_API_KEY` is optional for manual readings. Without it, `/api/readings/extract` returns a null suggestion and instructions to enter the meter value manually. The default `GEMINI_MODEL` is `gemini-flash-lite-latest`, which read the hour-meter correctly on all 13 sample photos in `images/` during evaluation.

Real and billed hours are whole numbers only; fractional values are rejected by the API. Apply `migrations/002_integer_hour_readings.sql` to an existing database before deploying this version. The migration rounds existing values; the current data was checked and contains no fractional real/billed readings. `billed_hours` is always set equal to `real_hours`.

The History page supports inline updates of reading date, machine, and real hours (`PATCH /api/readings/{id}`), permanent reading/photo deletion (`DELETE /api/readings/{id}`), and a full-history Excel workbook (`GET /api/readings/export`). Updates reject machine/date collisions, preserve extraction audit fields, and recompute billed hours from real hours. Storage-delete failures are logged while the database row is still deleted.

## Run and test

Install `backend/dev-requirements.txt` from the repository root. Start the API from this directory with:

```powershell
make dev
```

The `dev` target runs Uvicorn using the root virtual environment and working directory; settings load `backend/.env` regardless of the current directory. Run backend tests from the repository root with `.\.venv\Scripts\python.exe -m pytest`. The API is served under `/api`. See the project [README](../README.md) for provider setup and Vercel deployment.
