# Spec: Retros — horometer-photo tracking app (initial build)

**Status: proposed.** Nothing is implemented yet. This is a greenfield app,
not a change to an existing codebase — the coding agent is building
`retros/backend/` and `retros/frontend/` from scratch. `retros/images/`
already contains 13 real sample photos of the target hardware (a Komatsu
machine's digital dash) and must be used for manual testing during
development; do not delete or move it.

Architecturally this app is a cousin of `../finance_tracker/` (same user,
same general stack: FastAPI backend, React/Vite frontend, Postgres on
Supabase) but is a **separate repo/project** with its own auth secret and
no code sharing — don't import from `finance_tracker/`. To avoid a second
paid Supabase project, Retros intentionally shares Finance Tracker's
Supabase project and database, but stores its tables in a dedicated
`retros` Postgres schema. Hosting differs deliberately:
`finance_tracker` runs its backend as a standalone service (Railway);
Retros runs backend and frontend **both inside one Vercel project**, the
backend as Python serverless functions rather than a separately-hosted
process — see section 9 for why (free-tier behavior: Render/Railway's free
web services spin down after inactivity and take ~30-60s to wake up on the
next request; Vercel's serverless functions don't have that cold-sleep
penalty, and this is a low-traffic personal app where that matters more
than architectural purity). Read `finance_tracker/AGENTS.md` for the
*kind* of conventions this project should follow (thin routes, fake-DB-
backed backend tests, no global state lib on the frontend) but do not
assume anything from that repo's schema, business rules, or deployment
specifics applies here — this is a different domain and a different
hosting setup.

## 1. Goal, in one paragraph

A single user owns a fleet of machines (currently identified only by a
`name`, e.g. "Máquina 1", "Máquina 2"). Every day, for each machine, the
user takes a phone photo of that machine's digital instrument panel, which
displays a running hour-meter ("horómetro") reading like `18089h`. The app
must let the user log in, pick a machine, upload that photo, have the app
read the number off the photo, let the user confirm or correct that number,
and store it as a dated reading for that machine. Over time this produces a
per-machine history of hour-meter readings by date — the data this app
exists to collect. There is no other business logic yet (no billing
calculations, no reports) beyond storing `real_hours` and a currently-equal
`billed_hours` column the user explicitly asked to carry separately in
preparation for logic to be defined later (see 4.2).

## 2. Decisions already made (do not re-litigate these)

These were resolved in conversation before this spec was written:

1. **Single user, shared-password auth** — same shape as `finance_tracker`
   (one `APP_PASSWORD` env var, password-only login issuing a JWT bearer
   token). No per-user accounts, no `user_id` anywhere in the schema. See
   section 6.
2. **Hour extraction uses a vision model API call, not local OCR** — see
   section 3 for why; this was tested empirically, not assumed.
3. **`billed_hours` is a separate column, auto-copied from `real_hours` at
   write time** — not computed on read, not omitted. See 4.2.
4. **The user always sees and can edit the detected number before it is
   saved** — the extraction endpoint never writes to the database by
   itself; it only returns a suggested value for the frontend to show in
   an editable field. See 7.2/7.3.
5. **Backend is required** (not a frontend-only/Supabase-only app) — the
   vision API key must never reach the browser, exactly like
   `finance_tracker`'s `DATABASE_URL`/`APP_PASSWORD` never reaching its
   frontend. That backend does **not** need to be a separately-hosted
   service, though — see decision 6.
6. **Backend runs as Vercel serverless functions, in the same Vercel
   project as the frontend — no Render/Railway service.** Both are free at
   this app's scale, but a separately-hosted free web service spins down
   after inactivity and costs ~30-60s to wake up on the next request;
   Vercel's serverless functions don't carry that penalty, and collapsing
   to one deployment target is simpler to operate for a single-user app.
   See section 9.

## 3. Why Tesseract was rejected (read before touching OCR)

The user's working assumption going in was that reading a single number
off a photo should be *easier* than `finance_tracker`'s receipt-screenshot
OCR (which parses full sentences of printed text with `pytesseract`), and
asked explicitly for another, harder attempt at Tesseract before accepting
a vision-model dependency. That attempt was made and documented here so it
isn't repeated:

- The target is **not** printed text on a flat receipt. It's a segmented/
  pixelated LCD-style digital readout on a small blue dashboard screen,
  photographed at an angle, through a scratched glass/plastic bezel, with
  glare and inconsistent zoom/crop per shot (see any file in
  `retros/images/`).
- **First pass** (full-image OCR, `--psm 6`, plus a fixed-percentage
  top-left crop with a digit whitelist): 0 of 13 sample images produced a
  correct reading.
- **Second pass** (per-image grid search over 2 scales × 5 binarization
  thresholds × 5 page-segmentation modes × normal/inverted on one image to
  find a best config, then applying that fixed config to all 13): 3 of 13
  produced a plausible-looking number, and even that required manually
  tuning the crop box for that one image — not a generalizable pipeline.
- **Third pass** (adaptive: isolate the readout's cream/white pixels by
  color against the blue background to auto-locate and crop the digit
  region per image, then the same threshold/PSM grid per image): 8 of 13
  returned *something* matching a digit pattern, but spot-checking against
  the actual photos showed **several of those 8 were simply wrong, not
  just imprecise** — e.g. one image whose true reading (visually confirmed)
  is `18089` was read by this pipeline as `18068`; another whose true
  reading is `18049` was read as `1109`. The hourglass/service-reminder
  icon printed immediately to the left of the digits is a recurring source
  of phantom leading digits.
- **Conclusion:** Tesseract here doesn't fail safely (empty result) often
  enough to rely on — it frequently produces a confident, plausible, wrong
  number instead, which is worse than no extraction for data this app
  exists to make trustworthy. Given the user's own stated rule ("if
  Tesseract gets 100% of the sample images right, keep it, with optional
  manual correction; otherwise use a vision model"), the measured ~0–23%
  *true* accuracy means the vision-model path is the one to build. Do not
  spend further implementation time trying to rescue Tesseract for the
  primary path — mandatory user confirmation (2.4/7.3) is the actual safety
  net here, not OCR tuning.
- This does not preclude trying Tesseract again later as a cheap first
  guess with the vision call as a fallback once the real
  vision-model accuracy is measured against live usage — but that is an
  optimization, not part of this initial build. Ship with the vision model
  as the only extraction path.

## 4. Data model

Single Supabase Postgres database shared with `finance_tracker`; all
Retros tables live in the dedicated `retros` schema and SQL must qualify
tables with that schema. Migrations live in
`backend/migrations/*.sql`, run in order through the Supabase SQL editor,
same convention as `finance_tracker`.

### 4.1 `machines`

```sql
-- backend/migrations/001_initial_schema.sql
CREATE SCHEMA IF NOT EXISTS retros;

CREATE TABLE retros.machines (
    id          BIGSERIAL PRIMARY KEY,
    name        TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX machines_name_key ON retros.machines (lower(name));
```

Just the one attribute the user asked for (`name`), plus bookkeeping. The
unique index on `lower(name)` prevents accidental case-only duplicates
("Máquina 1" vs "máquina 1") — this is a soft guard, not a business rule
the user stated, so if it ever gets in the way of a real need, relax it
rather than defending it.

### 4.2 `readings`

```sql
CREATE TABLE retros.readings (
    id                BIGSERIAL PRIMARY KEY,
    machine_id        BIGINT NOT NULL REFERENCES retros.machines(id) ON DELETE CASCADE,
    reading_date      DATE NOT NULL,
    real_hours        NUMERIC(10, 1) NOT NULL,
    billed_hours      NUMERIC(10, 1) NOT NULL,
    image_path        TEXT NOT NULL,
    detected_hours    NUMERIC(10, 1),
    extraction_source TEXT NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (machine_id, reading_date)
);

CREATE INDEX readings_machine_id_reading_date_idx
    ON retros.readings (machine_id, reading_date DESC);
```

Column notes:

- `real_hours` — the value the user confirmed (possibly hand-corrected)
  after seeing the vision model's suggestion. This is what's actually
  true, not necessarily what the model said.
- `billed_hours` — set equal to `real_hours` at insert time by the backend
  (not the frontend, not a DB default/trigger — keep this logic in Python
  so it's one obvious place to change once the user defines the real
  billing rule). **Do not build any billing-difference logic now** — the
  user was explicit that the two are equal today and the difference will
  be specified later. When that happens, it changes this table's write
  path in `app/routes/readings.py`/`app/core/readings.py`, not the schema.
- `image_path` — object path inside the Supabase Storage bucket (see 4.3),
  never a public URL, never embedded elsewhere. Same pattern as
  `finance_tracker`'s `movement_attachment_storage.md` spec: the DB stores
  a path, the backend mints short-lived signed URLs on demand for viewing.
- `detected_hours` — what the vision model actually returned, kept
  verbatim even when the user edits `real_hours` to something different.
  This is audit/quality data (lets you later measure how often the model
  was wrong) and must never be presented as if it were confirmed.
- `extraction_source` — `'vision_model'` or `'manual'` (the latter covers a
  future "I don't have/trust a photo, let me just type the number" path if
  one gets added; not required for this build, but don't make the column
  assume every row has a photo-derived guess in case that need comes up —
  nullable `detected_hours` already allows a null-guess manual row).
- One row per `(machine_id, reading_date)`. Re-uploading for a date that
  already has a reading is an **edit**, not a new row — see 7.4.

### 4.3 Supabase Storage

Create a **private** bucket by hand in the Supabase dashboard (this is a
one-time manual step, not part of a migration — same reasoning as
`finance_tracker`'s attachment spec: Storage buckets aren't SQL objects).
Suggested name: `horometer-photos`. Document the required bucket name as
`SUPABASE_STORAGE_BUCKET` in `backend/.env.example` and flag in the
backend README that this bucket must exist before uploads will work.

## 5. Backend structure

The FastAPI app itself is organized exactly like `finance_tracker/backend`
(routes thin, logic in `app/core/`) — only the *deployment* is different
(one Vercel project instead of a standalone Render/Railway service, see
decision 6 and section 9). Keep the app code physically under a top-level
`backend/` directory so it stays easy to read, test, and migrate off
Vercel later if that's ever needed — don't scatter FastAPI code through a
Vercel-specific `api/` folder structure:

```
backend/
├── app/
│   ├── core/
│   │   ├── config.py           # pydantic-settings, env vars (6.3)
│   │   ├── security.py         # JWT create/verify, password check
│   │   ├── storage.py          # Supabase Storage signed-upload/signed-read helpers
│   │   └── vision_extractor.py # calls the vision model, parses its reply
│   ├── db/
│   │   └── database.py         # psycopg2 connection/get_db, same pattern as finance_tracker
│   ├── routes/
│   │   ├── auth.py             # POST /api/auth/login
│   │   ├── machines.py         # /api/machines CRUD
│   │   └── readings.py         # /api/readings/* (7.2-7.4)
│   ├── schemas/
│   │   └── models.py           # Pydantic request/response models
│   └── main.py                 # exports the FastAPI `app` instance
├── migrations/
│   └── 001_initial_schema.sql
├── requirements.txt
├── .env.example
└── tests/                      # fake-DB-backed route tests, like finance_tracker
```

Use the same `get_db()`-as-a-context-manager + fake-cursor test harness
style described in `finance_tracker/AGENTS.md` ("Backend test harness") so
routes can be tested without a real Postgres connection. Remember that
module-local `get_db` must be monkeypatched on the importing module (the
`ingest`/`classifier` double-patch gotcha in that file is specific to
`finance_tracker`'s classifier, not relevant here, but the *reason* for it
— each module binds its own `get_db` reference at import time — applies
equally to this backend).

### 5.1 Wiring this into Vercel's Python serverless runtime

Vercel deploys a Python ASGI app (FastAPI/Flask-style) as a serverless
function by looking for handler files under an `api/` directory at the
**Vercel project root**. Since the frontend is also in this same Vercel
project, the project root will be `frontend/`. The pragmatic wiring:

- Add a thin entrypoint, e.g. `frontend/api/index.py`, that does nothing
  but `from app.main import app` (importing the real FastAPI app from
  `backend/app/`) so Vercel's Python runtime has an ASGI `app` object to
  serve, and a `vercel.json` rewrite sending `/api/:path*` to that
  function so FastAPI's own routing (which already expects `/api/...`
  paths) keeps working unchanged.
- `requirements.txt` needs to be discoverable by Vercel's Python builder
  for that function — check Vercel's **current** documentation for where
  it expects `requirements.txt` relative to the function file/project
  root at implementation time; this has moved around across Vercel
  platform versions and asserting an exact path here risks being stale.
- **Known risk:** Vercel's Python functions may not reliably include
  sibling directories living outside the function's own folder tree
  (i.e., `backend/app/` living outside `frontend/`) in the deployed
  bundle. If importing across that boundary doesn't work cleanly, the
  fallback is to physically relocate the FastAPI package so it lives
  inside `frontend/api/` (e.g. `frontend/api/app/...`, `frontend/api/
  requirements.txt`) so everything the function needs is inside its own
  directory tree — prefer that fallback over fighting the platform or
  adding build-time file-copy hacks. Whichever layout is used, the
  `app/`-internal structure above (core/db/routes/schemas) stays the
  same; only its parent folder moves.
- Local development can still run the FastAPI app directly with
  `uvicorn app.main:app --reload` from wherever it physically lives — the
  Vercel-specific entrypoint is only a thin shim for deployment, not how
  the app is built or tested.

## 6. Auth

Identical shape to `finance_tracker/backend/app/routes/auth.py`, built
fresh for this project:

- `APP_PASSWORD` env var holds the one shared password.
- `POST /api/auth/login` with `{"password": "..."}` → `401` on mismatch,
  else a signed JWT (`{"sub": "owner"}` payload, same as finance_tracker)
  returned as `{"access_token": "..."}`.
- `SESSION_SECRET` env var signs/verifies the JWT.
- Every other `/api/*` route requires `Authorization: Bearer <token>` via
  a `require_auth` dependency.
- A `DISABLE_AUTH` env var (default false, only ever `true` in a local
  gitignored `.env`) may bypass auth for local dev convenience, same
  guardrail as `finance_tracker`: **never set it `true` in the Vercel
  project's env vars.**
- There is no registration flow and no password reset — if the password
  needs to change, it's edited directly as an env var and redeployed, same
  as today's `finance_tracker`.

## 7. API endpoints

All routes under `/api`, all requiring the bearer token except login.

### 7.1 Machines

- `GET /api/machines` → `[{id, name, created_at}]`, ordered by `name`.
- `POST /api/machines` `{"name": "Máquina 3"}` → `201` with the created
  row, or `409` if the (case-insensitive) name already exists.
- `PATCH /api/machines/{id}` `{"name": "..."}` → rename.
- `DELETE /api/machines/{id}` → deletes the machine **and cascades to its
  readings** (see 4.1's `ON DELETE CASCADE`). Require a confirmation
  step in the frontend (not the backend) before calling this — deleting a
  machine silently destroys its whole reading history, so the UI must make
  that obvious (e.g. "This will delete N historical readings" in the
  confirm dialog, using the count from 7.2's list endpoint).

### 7.2 Readings — list

- `GET /api/readings?machine_id=&from=&to=&page=&page_size=` → paginated
  list, newest `reading_date` first. Mirrors `finance_tracker`'s Movements
  pagination shape (`{items: [...], total: N, page, page_size}`).
  `machine_id` optional (omit for "all machines"); `from`/`to` optional
  date-range filters.
- `GET /api/readings/{id}/image-url` → `{"url": "...", "expires_at":
  "..."}`, a freshly minted signed URL (1 hour, same TTL convention as
  `finance_tracker`'s attachment spec) for viewing that reading's photo.
  Never store this URL anywhere; mint it fresh on every call.

### 7.3 Readings — extract (does not save)

**Important consequence of running on Vercel serverless (decision 6):**
functions there have request-body size limits well under what a phone
photo can weigh (a few MB is common for a JPEG straight off a phone
camera). Don't route the raw image file through a serverless function's
request body at all — upload it **directly from the browser to Supabase
Storage** using a short-lived signed upload URL, and only ever send small
JSON payloads (a storage path, a number) through the backend functions.
Two calls instead of one multipart upload:

**7.3a — `POST /api/readings/upload-url`** `{"machine_id": ..., "content_type": "image/jpeg"}`
1. Backend generates the object path (convention: `{machine_id}/{uuid4}.{ext}`,
   extension derived from `content_type`) and asks Supabase Storage for a
   signed **upload** URL for that path (Supabase's "create signed upload
   URL" capability — requires the service-role key, so this call must stay
   server-side).
2. Return `{"image_path": "...", "upload_url": "...", "token": "..."}` (or
   whatever fields that Supabase Storage API call actually returns —
   confirm the current shape against Supabase's docs at implementation
   time) to the frontend.
3. Frontend uploads the raw file bytes directly to `upload_url` — this
   traffic goes straight to Supabase, never touching a Vercel function, so
   function payload limits don't apply. This also means the original
   photo is preserved even if the user abandons the flow before the next
   step, or the vision call fails below — an orphaned Storage object with
   no `readings` row is an acceptable, cheap cost; periodic cleanup of
   orphans is out of scope for this build.

**7.3b — `POST /api/readings/extract`** `{"machine_id": ..., "image_path": "..."}` (plain JSON, no file)
1. Backend fetches the uploaded image's bytes from Storage server-side
   (using the service-role key — the one place this needs direct Storage
   read access rather than a signed URL, since the vision API call needs
   actual image bytes, not a URL for the model to fetch itself).
2. Call the vision model (`app/core/vision_extractor.py`, see 7.5) with
   those bytes, asking specifically for the hour-meter digits.
3. Return `{"image_path": "...", "detected_hours": 18089.0 | null,
   "confidence_note": "..."}` — `detected_hours` is `null` if the model
   couldn't find a readable number (say so plainly in the frontend; don't
   silently default to 0).
4. **This endpoint never writes to the `readings` table.** It only
   prepares the data for 7.4 to commit once the user confirms.

### 7.4 Readings — save (create or edit)

`POST /api/readings` `{"machine_id", "reading_date", "real_hours",
"image_path", "detected_hours"}`:

- `image_path` and `detected_hours` come straight from 7.3b's response
  (pass them through unchanged — the frontend must not let the user edit
  `image_path`).
- `real_hours` is whatever the user confirmed/typed in the frontend; it
  does not have to equal `detected_hours`.
- Backend sets `billed_hours = real_hours` and `extraction_source =
  'vision_model'` (or `'manual'` if `detected_hours` is null and the user
  typed a number from scratch — same endpoint handles both).
- If `(machine_id, reading_date)` already has a row: **update it in
  place** (new `image_path`, new `real_hours`/`billed_hours`/
  `detected_hours`, bump `updated_at`) rather than erroring — re-uploading
  for a day you already logged is a normal correction flow, not a
  conflict. Return `200` with the updated row. If no existing row, `201`
  with the created row.
- **Soft validation, not a hard block:** if `real_hours` is less than the
  most recent prior reading for that machine (by `reading_date`), return
  the save as normal but include a `"warning"` field in the response body,
  e.g. `"This machine's last reading was 18128h on 2026-12-05; 18049h would
  be a decrease."` The frontend must surface this prominently (the
  hour-meter only counts up, so a decrease almost always means a misread
  digit, wrong machine selected, or a wrong date) but the user has final
  say — don't refuse to save.

### 7.5 Vision extraction call

`app/core/vision_extractor.py` calls the Claude API (Anthropic Messages
API) with a single user message containing the image and a tightly scoped
prompt — this is a digit-reading task, not a conversation, so constrain
the model's output format explicitly rather than parsing free text:

- Model: a current Claude model with vision support (e.g.
  `claude-sonnet-5-5` — check `backend/.env.example` for the configured
  model ID rather than hardcoding one across multiple files).
- Prompt instructs the model to look specifically at the digital readout
  showing a number followed by `h` (hours) near the top of the dashboard
  photo, ignore any other numbers visible on the panel (fuel/temperature
  gauges, button labels, etc.), and respond with **only** a JSON object:
  `{"hours": 18089.0}` or `{"hours": null}` if unreadable — no prose, no
  markdown fences. Parse that JSON directly; if parsing fails, treat it as
  `null` and surface that as "couldn't read it" rather than raising a
  500.
- Low/zero temperature — this is extraction, not creative generation.
- The API key (`ANTHROPIC_API_KEY`) lives only in backend env vars, never
  sent to or readable by the frontend.
- Handle the provider call failing (timeout, rate limit, 5xx) by returning
  `detected_hours: null` with a note, not by crashing the endpoint — the
  user can always type the number by hand in the confirm step (7.3b/2.4).

## 8. Frontend

React + Vite + Tailwind, same stack as `finance_tracker/frontend`, built
fresh (no shared code). No global state library — page components own
their fetch + state, same convention.

Pages:

1. **Login** — single password field, same UX as `finance_tracker`'s
   `Login.jsx` (including the fixed `htmlFor`/`id` pairing it called out
   as having to add for accessibility/testability — do it from the start
   here, don't repeat that gap).
2. **Machines** — simple list + add/rename/delete, per 7.1. Delete shows
   the confirmation dialog described in 7.1 with the reading count.
3. **Upload reading** — pick a machine (dropdown) and a date (defaults to
   today, editable for backfilling a missed day), pick/take a photo. On
   submit: call 7.3a to get an upload URL, `PUT`/`POST` the file directly
   to Supabase Storage with it, then call 7.3b with the resulting
   `image_path` to run extraction (three steps, but one user-facing
   "uploading..." action — don't expose this as multiple buttons). While
   waiting, show a loading state (this is two network round trips plus a
   vision call, not instant). On response:
   - Show the photo (thumbnail) and an **editable number input**
     pre-filled with `detected_hours` (empty if `null`, with a visible
     "couldn't read the number automatically — enter it manually" message).
   - If a `warning` ever came back from a previous save on this
     machine/date combo, that's handled at save time (next bullet), not
     here.
   - A "Save" button posts to 7.4. If the response includes a `warning`,
     show it clearly (e.g. a yellow banner) after saving — the save already
     succeeded, this is informational, not a blocking confirm dialog.
   - If `(machine_id, date)` already has a reading, say so before/while
     uploading (e.g. "Máquina 2 already has a reading for 2026-12-05 —
     saving will replace it") so the update-in-place behavior (7.4) isn't
     a silent surprise.
4. **History** — per-machine (or all-machines) table of
   `reading_date, real_hours, billed_hours`, paginated per 7.2, with a way
   to view the original photo (opens the signed URL from
   `GET /api/readings/{id}/image-url` — don't store or hardcode that URL,
   fetch it fresh each time the user asks to view it, since it expires).

No dashboard/charts/summary page in this initial build — the user hasn't
asked for one yet; don't build it speculatively.

## 9. Deployment

Two providers, not three — this is the one deliberate deviation from
`finance_tracker`'s pattern (decision 6). Retros shares the existing
Supabase project and database with `finance_tracker`, using the dedicated
`retros` schema and a separate private Storage bucket. The Vercel project
remains separate.

**Why not Render/Railway for the backend, given this is a vision-model
call (no local OCR, no heavy local dependency like Tesseract to install):**
both Vercel's and Render's free tiers are genuinely free at this app's
volume (a handful of photo uploads a day). The deciding factor is
operational, not cost: a free Render/Railway web service spins down after
a period of inactivity and takes roughly 30-60 seconds to wake back up on
the next request, which this single-user app would hit constantly (one
upload session a day, often with gaps of many hours between machines).
Vercel's serverless functions don't carry that cold-sleep penalty and
folding backend + frontend into one project is simpler to operate for a
project this size. Revisit this if usage patterns change enough that
Vercel's function-invocation or active-CPU quotas become a real
constraint (unlikely at this scale) — see decision 6 for the numbers.

- **Database + Storage:** reuse the existing Supabase project. Run
  `001_initial_schema.sql` once via the SQL editor; it creates the `retros`
  schema and Retros tables without changing Finance Tracker tables. Create
  the private `horometer-photos` bucket in the same project by hand. The
  schema separates table organization, not credential privileges: server
  credentials for the shared project can access both applications' data.
- **Backend + Frontend:** one new Vercel project (root directory per 5.1's
  resolution — likely `/frontend`, with the FastAPI app reachable through
  `frontend/api/`), built from `npm run build` (frontend) plus Vercel's
  Python runtime picking up the `api/` function automatically. Env vars
  (set in the Vercel project, not committed): `DATABASE_URL`,
  `APP_PASSWORD`, `SESSION_SECRET`, `ANTHROPIC_API_KEY`, `SUPABASE_URL`,
  `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_STORAGE_BUCKET`, `VITE_API_URL`
  (can simply be `/api` here, since frontend and backend now share an
  origin — no cross-origin backend URL to configure, unlike
  `finance_tracker`).
- Confirm Vercel's **current** Hobby-plan limits (function invocations,
  active CPU time, request body size) against
  [vercel.com/pricing](https://vercel.com/pricing) and
  [vercel.com/docs/limits](https://vercel.com/docs/limits) before
  deploying — these are usage-based and Vercel has changed them before;
  don't assume the numbers checked during planning still hold by the time
  this is implemented.

## 10. Explicitly out of scope for this build

Don't implement any of these now; they were either deferred by the user or
never requested:

- The actual difference between `real_hours` and `billed_hours` — the user
  said they'll explain it later. The column exists and is populated
  (equal to `real_hours`); no computation, no second input field for it,
  no UI distinguishing the two values yet beyond showing both columns in
  History (8.4).
- Multi-user accounts, roles, or permissions.
- Any dashboard, chart, export, or report.
- Editing/retrying extraction with a different photo without re-uploading
  from scratch (i.e., no "try again" button that keeps the first photo) —
  if a photo comes back unreadable, the user re-takes/re-picks a photo and
  resubmits.
- Falling back to Tesseract as a cost-saving first pass before the vision
  call — noted as a possible future optimization in section 3, not part of
  this build.
- Automatic Storage cleanup of orphaned images from abandoned uploads
  (7.3 step 2).

## 11. Open questions for the user (confirm before/while implementing)

These were not settled in the planning conversation and need an answer —
flag them rather than guessing silently:

1. Which Anthropic API key/account should `ANTHROPIC_API_KEY` use — an
   existing one already used elsewhere, or a new one created for this
   project? (Cost is per-image, low, but the user hasn't picked a key.)
2. Confirm Vercel's exact current Python-monorepo wiring (where
   `requirements.txt` must live relative to the function, whether a
   function can import a sibling directory outside its own folder tree)
   against Vercel's own docs at implementation time — section 5.1 gives
   the intended layout and a documented fallback if cross-directory
   imports don't work, but the exact mechanics weren't verified
   line-by-line against current Vercel documentation while writing this
   spec.
3. Confirm Supabase Storage's current API shape for creating a signed
   **upload** URL (method name, required fields, response fields) before
   implementing 7.3a — referenced by intent in this spec, not pinned to
   exact request/response field names, since that's a Supabase SDK detail
   worth checking fresh rather than copying from memory.
