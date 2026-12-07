# Backend

FastAPI API for Retros. Routes are in `app/routes/`, reusable SQL and provider logic in `app/core/`, and database access in `app/db/database.py`.

## Configuration

Copy `backend/.env.example` to the project-root `.env` and configure the database, shared password, session secret and Supabase values. Keep secrets out of frontend `VITE_*` variables.

The private Supabase Storage bucket named `horometer-photos` must be created in the Supabase dashboard before uploads, extraction, or photo viewing will work. Run `migrations/001_initial_schema.sql` once in that project's SQL Editor.

`ANTHROPIC_API_KEY` is optional for manual readings. Without it, `/api/readings/extract` returns a null suggestion and instructions to enter the meter value manually.

## Run and test

Install `backend/dev-requirements.txt` from the repository root. Start the API from this directory with:

```powershell
make dev
```

The `dev` target runs Uvicorn using the root virtual environment and working directory, so it loads the project-root `.env`. Run backend tests from the repository root with `.\.venv\Scripts\python.exe -m pytest`. The API is served under `/api`. See the project [README](../README.md) for provider setup and Vercel deployment.
