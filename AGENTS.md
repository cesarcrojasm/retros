<!-- bmad:context -->
<!-- Verified 2026-12-07 against the working tree; this folder is not a Git repository, so no commit SHA is available. Managed by bmad-project-context; edits inside this block are replaced on refresh. -->

## Retros

Retros records machine hour-meter readings from dashboard photos, with a React/Vite frontend and FastAPI backend backed by Supabase and deployed together on Vercel. The product source of truth is `specifications/001_initial_app.md`; setup and deployment instructions live in `README.md`. Follow the spec's explicit scope and do not add deferred features without user approval.

## Policy

- Never commit secrets; keep database credentials, `APP_PASSWORD`, `SESSION_SECRET`, the Supabase service-role key, and the Gemini API key server-side and out of `VITE_*` variables.
- Keep the Supabase Storage bucket private; browser uploads must use short-lived signed URLs, and photo bytes must go directly to Supabase rather than through a Vercel function.
- Never enable `DISABLE_AUTH=true` in Vercel; it is for local development only.
- Preserve the supplied `images/` samples; do not move or delete them.

## Where things are

- Vercel's FastAPI entry point: `vercel_entry.py`; backend routes: `backend/app/routes/`; SQL/provider logic: `backend/app/core/`; schema migration: `backend/migrations/`.
- Frontend pages and API client: `frontend/src/`; backend route tests: `backend/tests/`; frontend tests: `frontend/src/test/`.
- Before changing behavior, read `specifications/001_initial_app.md`; for environment setup/deployment, read `README.md` and `backend/README.md`.

## Running and verifying

- Run backend tests from the project root with `.venv\Scripts\python.exe -m pytest` on Windows; run frontend scripts from `frontend/` (`npm test`, `npm run build`).
- Backend route tests use a fake cursor and do not validate SQL against PostgreSQL; verify changed queries against a real test database before relying on them for deployment.

## Conventions that differ from defaults

- Keep FastAPI routes thin; put reusable SQL and provider/business logic in `backend/app/core/`.
- Route modules bind their own `get_db` import; patch `app.routes.<route>.get_db` in route tests, not only `app.db.database.get_db`.
- Keep photo bytes and provider secrets out of the browser/API payload path: upload through signed Supabase Storage URLs, then send only the storage path to FastAPI. Extraction only suggests a value; the user must confirm/edit it before saving.
- Keep confirmed `real_hours` and `billed_hours` as whole numbers, and save `billed_hours` equal to `real_hours` until the product spec defines different billing logic; one machine/date pair is an upsert, not a second reading.

## Known pitfalls

- Vercel must use the project root as its root directory: `vercel_entry.py` imports the FastAPI package from `backend/`, and the built frontend is bundled from `frontend/dist/`.
<!-- /bmad:context -->
