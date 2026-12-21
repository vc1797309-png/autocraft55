# AutoCraft 55

Standalone CRM and customer portal for a detailing studio in Omsk.

This repository contains only the AutoCraft 55 application and the shared generated API client it needs. Other workspace products are not included.

## Build and run with Docker

Set `DATABASE_URL`, `SESSION_SECRET`, `AUTOCRAFT_DEMO_PASSWORD`, and `PUBLIC_APP_URL` in an environment file, then run:

```sh
docker build -f artifacts/autocraft55/Dockerfile -t autocraft55:local .
docker run --env-file artifacts/autocraft55/.env -p 8080:8080 autocraft55:local
```

For initial setup, enable `AUTOCRAFT_INIT_DB=true` and `AUTOCRAFT_SEED_DEMO=true`; use a persistent PostgreSQL database and S3-compatible storage for real operations.

See [the application guide](artifacts/autocraft55/README.md) for development, storage, and configuration details. The GitHub workflow builds an image and only pushes it when registry secrets are configured; it does not deploy a running service.
