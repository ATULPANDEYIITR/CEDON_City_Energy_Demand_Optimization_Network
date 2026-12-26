# Security policy

## Scope

CEDON provides a local CSV-in / CSV-out CLI and an optional stateless browser/API service. It has no database or external runtime data-service requirement. The optional web service accepts uploaded CSV scenarios and returns computed results; request files are held in a temporary directory and removed after processing.

## Reporting a vulnerability

Do not publish sensitive data or exploit details in a public issue. Use GitHub's private vulnerability reporting feature for this repository when it is available, or contact the repository maintainer through a private channel.

## Safe operation

- Do not commit API keys, credentials, access tokens, private utility datasets, customer information or operational network details.
- Keep local environment files out of version control. The tracked .env.example is documentation only and contains no usable secret.
- Use sanitized and authorized datasets. Treat CSV input as untrusted and validate it before analysis.
- Run the application without privileged access. The Docker image runs as a non-root user and the Compose profile drops Linux capabilities.
- Production web mode requires a bearer token of at least 32 characters and rejects wildcard host allowlists. Use a randomly generated secret, keep it out of Git, and rotate it after suspected exposure.
- The API enforces a bounded request body, a maximum CSV row count, and a concurrency limit acquired before the request body is read. Do not increase these limits without measuring resource use.
- The Compose profile binds to loopback. Place a TLS-terminating reverse proxy or private ingress in front of it before enabling remote access.
- Do not rely on the built-in bearer token as a substitute for organizational identity, network segmentation, audit requirements, or a reviewed public-facing access model.
- The API has no CORS allowlist because the dashboard and API are served from the same origin.
- Review generated schedules before any planning decision. Never connect this prototype directly to grid control or safety-critical systems.
- Keep build artifacts, dispatch reports and private input data out of commits unless they are intentionally sanitized and approved for publication.

## Supported software

The CLI/core supports Python 3.10+ and C++17 with CMake 3.20+. The optional web extra is tested in the Python 3.10–3.13 CI matrix and deployed in the Docker image on Python 3.12. GitHub Actions checks engine/API tests, Ruff, C++ build/tests, cross-language parity, and a container smoke test.
