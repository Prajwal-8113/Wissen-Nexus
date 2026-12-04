# Nexus

Nexus is a React/Vite dashboard backed by a Django REST Framework JSON API and Microsoft SQL Server. The API keeps the existing `dbo.NexusUsers`, `dbo.NexusDataSources`, and `dbo.NexusSite24x7Metrics` tables. Django sessions are stored separately in `dbo.django_session`.

## Project structure

```text
repository root/
  .gitignore
  render.yaml              # API and collector deployment definitions
  backend/
    config/                 # Django settings and top-level URL configuration
    apps/
      core/                 # Shared API errors, middleware, database access, health
      accounts/             # Sign-up, login, logout, session authentication
      integrations/         # Shared data-source APIs and provider dispatch
      site24x7/             # Site24x7 API client, validation, polling command
      dashboard/            # Dashboard summaries and data-source analysis
      urls.py               # Combines the app routes under /api/
    db/schema.sql           # Legacy Nexus tables; no automatic schema edits
    manage.py
    serve.py
    requirements.txt
    Dockerfile
    .dockerignore
    .env                    # Local secrets; ignored by Git
    .env.example
  frontend/
    src/                    # React application and feature folders
    package.json
    package-lock.json
    vercel.json
    vite.config.js
    scripts/dev.mjs         # Starts local API, collector, and Vite
```

The data-source tables are accessed with parameterized SQL to preserve the established SQL Server schema and encrypted values. Django REST Framework handles JSON parsing, serializer validation, permissions, session authentication, API errors, and request throttling. The existing Django session cookie and CSRF flow remain in place, and the browsable HTML API is disabled. The collector runs as a separate process so multiple web workers do not each start their own polling loop.

## Preserve existing data and secrets

- Do not replace an existing `backend/.env`. Keep its current `DATASOURCE_ENCRYPTION_KEY` exactly as it is; stored connector credentials cannot be decrypted with a different key.
- Set a new, independent `DJANGO_SECRET_KEY`. It signs Django sessions and is not interchangeable with the Fernet key.
- The API does not run schema creation or migrations at startup. `python manage.py migrate` adds Django's session and migration bookkeeping tables; it does not rewrite the three existing Nexus tables.
- Back up the SQL Server database before applying the Django migration. Do not run `schema.sql` against a populated database as part of this upgrade.

## Local setup (PowerShell)

From the repository root:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If `backend/.env` does not already exist, copy `.env.example` to `.env` and fill in the SQL Server values. If it already exists, keep it and add the Django settings below without changing the existing Fernet key:

```env
DJANGO_SECRET_KEY=<a random value with at least 50 characters>
DJANGO_DEBUG=true
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
FRONTEND_ORIGIN=http://localhost:5173
CSRF_TRUSTED_ORIGINS=http://localhost:5173
DJANGO_COOKIE_SAMESITE=Lax
MSSQL_TRUSTED_CONNECTION=true
```

The checked-in local example uses Windows authentication with SQL Server Express at `lpc:.\\SQLEXPRESS` and the `WissenNexus` database. Start the `SQLEXPRESS` service first. For a different local instance, adjust `MSSQL_SERVER` and `MSSQL_DATABASE` in `backend/.env`. `MSSQL_TRUSTED_CONNECTION=true` uses the Windows account running Django; set it to `false` when connecting with `MSSQL_USERNAME` and `MSSQL_PASSWORD`. The local `.env` currently targets the fresh database created for this project. Production should use SQL credentials and `MSSQL_TRUSTED_CONNECTION=false`.

Generate a Django key with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. On a fresh database, create the legacy Nexus tables by applying `db/schema.sql` once, then apply Django's session migration. Do not apply `schema.sql` to a populated database.

Before the first run against the database, take a backup and apply Django's session-table migration once:

```powershell
python manage.py check
python manage.py migrate
```

The migration creates Django session storage; it does not convert or delete user accounts, connector records, metrics, or encrypted secrets. The SQL account needs permission to create the Django session and migration tables.

Start the API, Site24x7 collector, and frontend from `frontend/`:

```powershell
cd ..\frontend
npm ci
npm run dev
```

Vite proxies `/api` to `http://127.0.0.1:5001`. The combined development command expects the virtual environment at `backend/.venv`. To run only Vite, use `npm run dev:vite` and start the API separately with `cd ..\backend; python manage.py runserver 127.0.0.1:5001` (and optionally start the collector in another terminal).

Run the Site24x7 collector separately when a configured Site24x7 source should refresh in the background:

```powershell
cd ..\backend
python manage.py run_site24x7_sync
```

## Test the application

Run these checks from `backend/` and `frontend/` respectively. There is not yet a dedicated automated regression suite for the connector flows, so the manual checks below are important:

```powershell
python manage.py check
npm run lint
npm run build
```

Then use the UI to create an account with a password of at least 12 characters, sign in, add a connector, refresh the page, and sign out. Existing accounts should still sign in with their current passwords. Verify that an unauthenticated browser request to `/api/datasources` receives `401`, and that one account cannot access another account's data-source IDs.

## Deploy

Set the Vercel project root directory to `frontend/` and set `VITE_API_BASE_URL` to the Django API origin. Configure the Render web and worker services from the repository-root `render.yaml`. Set the SQL Server values and the **existing** `DATASOURCE_ENCRYPTION_KEY` on both Render services. Set `FRONTEND_ORIGIN` and `CSRF_TRUSTED_ORIGINS` to the exact deployed frontend origin. Render generates a separate `DJANGO_SECRET_KEY` for both services.

For production, use HTTPS, `DJANGO_DEBUG=false`, `MSSQL_TRUST_SERVER_CERTIFICATE=no`, and a long random Django key. Prefer serving the frontend and API under the same site (for example, `app.example.com` and `api.example.com`) so browsers accept the secure session cookie reliably. If they remain on unrelated Vercel and Render domains, `DJANGO_COOKIE_SAMESITE=None` is configured in the Blueprint, but browser third-party-cookie restrictions may prevent sign-in from persisting.

Run `python manage.py migrate --noinput` once against the production database after taking a backup, then deploy the web and worker. The collector service runs `python manage.py run_site24x7_sync`; it does not create or alter legacy Nexus tables.
