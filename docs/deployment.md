# Deployment guide

## Supported deployment shape

The optional browser/API application is stateless. It uses the existing Python dispatch engine, stores no uploaded files or results, and needs no database. The supplied Docker image is the supported deployment artifact in this milestone.

The Compose profile is intentionally bound to loopback. It is suitable for a single-host deployment behind a reverse proxy or for private workstation use. It is not a public TLS endpoint by itself.

## Requirements

- Docker Engine with Docker Compose v2.
- A host with enough memory and CPU for the CSV size and scenario volume you configure.
- A strong, randomly generated API token.
- For remote access: a TLS-terminating reverse proxy or private ingress, a correct host allowlist, firewall rules, and an approved data-handling environment.

## Start locally with Docker Compose

From the repository root in Windows PowerShell:

~~~powershell
$token = py -c "import secrets; print(secrets.token_urlsafe(48))"
@"
CEDON_ENV=production
CEDON_API_TOKEN=$token
CEDON_PORT=8000
CEDON_ALLOWED_HOSTS=localhost,127.0.0.1
CEDON_MAX_UPLOAD_BYTES=5242880
CEDON_MAX_CONCURRENT_RUNS=2
CEDON_MAX_ROWS=100000
"@ | Set-Content -Encoding ascii .env

docker compose up --build -d
docker compose ps
docker compose logs --tail 100 cedon
~~~

Open http://localhost:8000. Enter the generated token into the API access token field, select a CSV conforming to the data contract, and run a scenario. The token remains in the current page's memory only.

Check liveness:

~~~powershell
Invoke-RestMethod http://localhost:8000/api/v1/health
~~~

Stop the application:

~~~powershell
docker compose down
~~~

The .env file is ignored by Git. Never commit it or paste the generated token into an issue, pull request, or log.

## Build and run the container directly

~~~bash
docker build -t cedon:local .
docker run --rm \
  -p 127.0.0.1:8000:8000 \
  -e CEDON_ENV=production \
  -e CEDON_API_TOKEN="$CEDON_API_TOKEN" \
  -e CEDON_ALLOWED_HOSTS=localhost,127.0.0.1 \
  cedon:local
~~~

The image listens on port 8000 inside the container. It runs as UID 10001, includes a Docker health check, and does not require a writable application directory.

## Production behind a reverse proxy

1. Set CEDON_API_TOKEN to a new random secret (at least 32 characters; 48 random bytes encoded as URL-safe text is suitable).
2. Set CEDON_ALLOWED_HOSTS to the exact DNS hostnames accepted by the application. Do not use a wildcard in production.
3. Keep the container port private. The Compose file publishes only on 127.0.0.1; configure the proxy to reach that local port.
4. Terminate TLS at the proxy/platform, redirect HTTP to HTTPS, and restrict access at the network layer.
5. Keep proxy request-body and timeout limits aligned with CEDON_MAX_UPLOAD_BYTES and the expected workload.
6. Monitor container health, memory use, CPU use, and restart counts. Keep the host and Docker Engine patched.
7. Rotate the API token when personnel or system access changes, or any time exposure is suspected.

For a managed container platform, build from this Dockerfile and set CEDON_ENV=production, CEDON_API_TOKEN, and CEDON_ALLOWED_HOSTS. The platform must provide TLS, ingress restrictions, resource limits, and a health check against /api/v1/health.

## Configuration reference

| Variable | Default | Meaning |
|---|---|---|
| CEDON_ENV | development | development, test, or production. Production requires authentication and a restricted host allowlist. |
| CEDON_API_TOKEN | unset | Bearer token for POST /api/v1/dispatch. Production requires at least 32 characters. |
| CEDON_ALLOWED_HOSTS | localhost,127.0.0.1 | Comma-separated Host header allowlist. |
| CEDON_MAX_UPLOAD_BYTES | 5242880 | Request-body limit, from 1 KiB through 25 MiB. |
| CEDON_MAX_CONCURRENT_RUNS | 2 | Concurrent uploads and dispatches per worker, from 1 through 16. Capacity is reserved before reading the request body. |
| CEDON_MAX_ROWS | 100000 | Maximum CSV data rows per dispatch request, from 1 through 500000. |
| CEDON_PORT | 8000 | Host-side Compose port, bound to loopback. |

## Health, recovery and data retention

- GET /api/v1/health is a liveness endpoint and does not require a token.
- The Docker health check uses the same endpoint.
- The application writes the submitted CSV and dispatch output to a temporary directory and removes that directory after processing.
- No uploaded input, dispatch output, or application database is persisted by the container.
- Rebuild the image from a reviewed commit to recover from application corruption. Keep environment secrets outside the image and repository.
- If a host restart occurs, Compose restarts the service using restart: unless-stopped; no user data restoration is required because application data is not stored.

## Limitations

This deployment is a single-service planning application, not a horizontally coordinated optimization platform. The concurrency limit applies per worker process. Do not scale workers or replicas without load testing and an explicit resource budget. The built-in bearer token is a simple shared-secret gate, not enterprise identity management or role-based access control. Do not use this deployment as a control path to power-system equipment.
