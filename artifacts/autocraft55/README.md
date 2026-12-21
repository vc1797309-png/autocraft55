# AutoCraft 55

CRM and customer portal for a detailing studio and auto service in Omsk.

## Included

- Role-based internal workspace: owner, service advisor and detailer.
- Work-order kanban, vehicle intake, damage map data, estimates, checklist, photo reports and work history.
- Customer booking form and private work-order progress link with extra-work approval.
- Client garage, service reminders, team and bay management, service catalog and dashboard.
- In-memory PDF acceptance and repair-order documents.
- JPEG, PNG and WebP uploads up to 10 MB.

All sample names, contact details and plate labels are synthetic. Replace the public business details before using the site with customers.

## Local development in Replit

The artifact has separate web and FastAPI services. Its development API uses the workspace PostgreSQL database and creates its prefixed `ac_*` tables when `AUTOCRAFT_INIT_DB=true`. The idempotent demo seed runs when `AUTOCRAFT_SEED_DEMO=true`.

The demo login screen receives its role list and development password hint from the API. Set `AUTOCRAFT_DEMO_PASSWORD` (or `DEMO_PASSWORD`) through the workspace secrets flow before sharing a preview. The default value exists only to make a fresh local demo usable; do not use it for a public deployment.

## Docker

Build from the repository root:

```sh
docker build -f artifacts/autocraft55/Dockerfile -t autocraft55:local .
```

Run the container on port 8080:

```sh
docker run --env-file artifacts/autocraft55/.env -p 8080:8080 autocraft55:local
```

Set `DATABASE_URL`, `SESSION_SECRET`, `AUTOCRAFT_DEMO_PASSWORD`, and `PUBLIC_APP_URL` before running. For a new development database, set `AUTOCRAFT_INIT_DB=true` and `AUTOCRAFT_SEED_DEMO=true`. The schema creation and seed are idempotent; disable `AUTOCRAFT_INIT_DB` after initial setup if production schema changes are managed separately.

The container serves the compiled React app and FastAPI API from one process on port 8080. `GET /health` checks API/database readiness. API documentation is at `/api/autocraft55/docs`.

## Photo storage

Configure all three variables to use an S3-compatible bucket:

- `YC_S3_BUCKET`
- `YC_S3_ACCESS_KEY`
- `YC_S3_SECRET_KEY`

`YC_S3_ENDPOINT` and `YC_S3_REGION` select the provider endpoint and region. The defaults point to Yandex Object Storage; set the endpoint and region for another compatible provider such as VK Cloud. Partial credentials cause an explicit startup/upload error instead of silently switching to local storage.

When all S3 variables are unset, uploads use the local `backend/uploads` directory. This fallback is for local development only. Container filesystems may be ephemeral, so configure S3 before running a multi-instance or production service.

## Optional integrations and details

- `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` enable booking notifications. Booking records are saved even if Telegram is not configured.
- `AUTOCRAFT_PHONE`, `AUTOCRAFT_ADDRESS` and `AUTOCRAFT_HOURS` control the public contact details; no business address or phone is invented by the demo.
- `AUTOCRAFT_SHOW_DEMO_PASSWORD=true` shows the configured demo password in the development login UI. Keep this disabled in public environments.
- `AUTOCRAFT_UPLOAD_DIR` changes the local development upload directory.

## Container image workflow

`.github/workflows/autocraft55-container.yml` builds the image on pushes to `main`. It only pushes to an OCI registry after the repository owner adds `OCI_REGISTRY`, `OCI_REPOSITORY`, `OCI_USERNAME` and `OCI_PASSWORD` as GitHub Actions secrets. It builds and publishes the container image only; it does not deploy or publish a running service.
