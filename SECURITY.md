# Security policy

## Scope

CEDON is a local CSV-in / CSV-out planning utility. It has no network listener, remote API, database, authentication service, or runtime secret requirement.

## Reporting a vulnerability

Do not publish sensitive data or exploit details in a public issue. Use GitHub's private vulnerability reporting feature for this repository when it is available, or contact the repository maintainer through a private channel.

## Safe operation

- Do not commit API keys, credentials, access tokens, private utility datasets, customer information or operational network details.
- Keep local environment files out of version control. .env.example is documentation only and contains no credentials.
- Use sanitized and authorized datasets. Treat CSV input as untrusted and validate it before analysis.
- Run the application without privileged access. It does not need administrator rights or network connectivity.
- Review generated schedules before any planning decision. Never connect this prototype directly to grid control or safety-critical systems.
- Keep build artifacts, dispatch reports and private input data outside commits unless they are intentionally sanitized and approved for publication.

## Supported software

The project targets Python 3.10+ and C++17 with CMake 3.20+. GitHub Actions checks the supported Python matrix, native build and tests, and Python lint.
