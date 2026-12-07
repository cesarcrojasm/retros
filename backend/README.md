# Backend

FastAPI API for Retros. Routes are in `app/routes/`, reusable SQL and provider logic in `app/core/`, and database access in `app/db/database.py`.

## Configuration

Copy `.env.example` to `backend/.env` and configure the database, shared password, session secret and Supabase values. Replace the example placeholders. `SUPABASE_URL` must be the project base URL only (for example, `https://<project-ref>.supabase.co`), without `/rest/v1` or `/storage/v1`. Keep secrets out of frontend `VITE_*` variables; `backend/.env` is gitignored.

Retros shares Finance Tracker's Supabase project and database, but all Retros SQL targets the dedicated `retros` schema. Run `migrations/001_initial_schema.sql` once in the project's SQL Editor. Create the private Storage bucket named `horometer-photos` in that same project before uploads, extraction, or photo viewing will work. Schema separation organizes tables but does not restrict the shared project's elevated credentials.

`GEMINI_API_KEY` is optional for manual readings. Without it, `/api/readings/extract` returns a null suggestion and instructions to enter the meter value manually. The default `GEMINI_MODEL` is `gemini-flash-lite-latest`, which read the hour-meter correctly on all 13 sample photos in `images/` during evaluation.

## Run and test

Install `backend/dev-requirements.txt` from the repository root. Start the API from this directory with:

```powershell
make dev
```

The `dev` target runs Uvicorn using the root virtual environment and working directory; settings load `backend/.env` regardless of the current directory. Run backend tests from the repository root with `.\.venv\Scripts\python.exe -m pytest`. The API is served under `/api`. See the project [README](../README.md) for provider setup and Vercel deployment.
