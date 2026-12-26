"""Optional stateless browser/API application for CEDON.

Install the optional web dependencies with pip install '.[web]'.
The command-line engine remains usable without FastAPI or Uvicorn.
"""
from __future__ import annotations

import asyncio
import csv
import json
import math
import os
import secrets
import tempfile
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import __version__
from .cli import write_dispatch_csv
from .engine import CEDONError, load_intervals, optimize_city

STATIC_DIR = Path(__file__).resolve().parent / "web_static"
DEFAULT_MAX_UPLOAD_BYTES = 5 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class WebSettings:
    """Runtime limits and security settings for the optional web application."""

    environment: str = "development"
    api_token: str | None = None
    allowed_hosts: tuple[str, ...] = ("localhost", "127.0.0.1")
    max_upload_bytes: int = DEFAULT_MAX_UPLOAD_BYTES
    max_concurrent_runs: int = 2
    max_rows: int = 100_000

    @classmethod
    def from_environment(cls) -> WebSettings:
        """Build validated settings from environment variables."""
        environment = os.getenv("CEDON_ENV", "development").strip().lower()
        token = os.getenv("CEDON_API_TOKEN") or None
        hosts = tuple(
            item.strip()
            for item in os.getenv(
                "CEDON_ALLOWED_HOSTS", "localhost,127.0.0.1"
            ).split(",")
            if item.strip()
        )
        try:
            max_upload_bytes = int(
                os.getenv("CEDON_MAX_UPLOAD_BYTES", str(DEFAULT_MAX_UPLOAD_BYTES))
            )
            max_concurrent_runs = int(os.getenv("CEDON_MAX_CONCURRENT_RUNS", "2"))
            max_rows = int(os.getenv("CEDON_MAX_ROWS", "100000"))
        except ValueError as exc:
            raise ValueError("CEDON upload, concurrency, and row limits must be integers") from exc
        return cls(
            environment=environment,
            api_token=token,
            allowed_hosts=hosts,
            max_upload_bytes=max_upload_bytes,
            max_concurrent_runs=max_concurrent_runs,
            max_rows=max_rows,
        )

    def validate(self) -> None:
        """Reject unsafe or unusable production configuration."""
        if self.environment not in {"development", "test", "production"}:
            raise ValueError("CEDON_ENV must be development, test, or production")
        if not self.allowed_hosts:
            raise ValueError("At least one CEDON_ALLOWED_HOSTS entry is required")
        if not 1_024 <= self.max_upload_bytes <= 25 * 1024 * 1024:
            raise ValueError("CEDON_MAX_UPLOAD_BYTES must be between 1024 and 26214400")
        if not 1 <= self.max_concurrent_runs <= 16:
            raise ValueError("CEDON_MAX_CONCURRENT_RUNS must be between 1 and 16")
        if not 1 <= self.max_rows <= 500_000:
            raise ValueError("CEDON_MAX_ROWS must be between 1 and 500000")
        if self.environment == "production":
            if not self.api_token or len(self.api_token) < 32:
                raise ValueError(
                    "Production requires CEDON_API_TOKEN with at least 32 characters"
                )
            if "*" in self.allowed_hosts:
                raise ValueError("Production CEDON_ALLOWED_HOSTS cannot contain '*'")

    def authenticate(self, authorization: str | None) -> None:
        """Require a constant-time-checked bearer token when one is configured."""
        if self.api_token is None:
            if self.environment == "production":
                raise HTTPException(
                    status_code=503, detail="API authentication is not configured"
                )
            return
        scheme, separator, supplied = (authorization or "").partition(" ")
        if (
            not separator
            or scheme.lower() != "bearer"
            or not secrets.compare_digest(supplied.strip(), self.api_token)
        ):
            raise HTTPException(status_code=401, detail="A valid bearer token is required")


def _run_dispatch(
    payload: bytes,
    *,
    interval_hours: float,
    charge_quantile: float,
    discharge_quantile: float,
    peak_quantile: float,
    efficiency: float,
    max_rows: int,
) -> dict[str, Any]:
    """Run the existing engine with temporary, automatically removed files."""
    with tempfile.TemporaryDirectory(prefix="cedon-web-") as temporary_directory:
        input_path = Path(temporary_directory) / "input.csv"
        output_path = Path(temporary_directory) / "dispatch.csv"
        input_path.write_bytes(payload)
        intervals = load_intervals(input_path, max_rows=max_rows)
        results, summary = optimize_city(
            intervals,
            interval_hours=interval_hours,
            charge_quantile=charge_quantile,
            discharge_quantile=discharge_quantile,
            peak_quantile=peak_quantile,
            efficiency=efficiency,
        )
        write_dispatch_csv(output_path, results)

        timeline: dict[str, dict[str, float]] = defaultdict(
            lambda: {
                "baseline_grid_import_kw": 0.0,
                "grid_import_kw": 0.0,
            }
        )
        preview: list[dict[str, str | float]] = []
        for result in results:
            timestamp = result.interval.timestamp
            timeline[timestamp]["baseline_grid_import_kw"] += (
                result.baseline_grid_import_kw
            )
            timeline[timestamp]["grid_import_kw"] += result.grid_import_kw
            if len(preview) < 100:
                preview.append(
                    {
                        "timestamp": timestamp,
                        "zone": result.interval.zone,
                        "baseline_grid_import_kw": result.baseline_grid_import_kw,
                        "grid_import_kw": result.grid_import_kw,
                        "grid_export_kw": result.grid_export_kw,
                        "battery_charge_kw": result.battery_charge_kw,
                        "battery_discharge_kw": result.battery_discharge_kw,
                        "state_of_charge_kwh": result.state_of_charge_kwh,
                    }
                )

        return {
            "summary": summary,
            "timeline": [
                {"timestamp": timestamp, **values}
                for timestamp, values in sorted(timeline.items())
            ],
            "preview": preview,
            "result_rows": len(results),
            "dispatch_csv": output_path.read_text(encoding="utf-8"),
        }



def _finite_number(value: Any) -> float | None:
    """Convert an untrusted JSON number without leaking conversion errors."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        converted = float(value)
    except (OverflowError, TypeError, ValueError):
        return None
    return converted if math.isfinite(converted) else None


def _validate_comparison_request(
    raw_payload: bytes, *, max_upload_bytes: int
) -> tuple[bytes, float, list[dict[str, Any]]]:
    """Validate a bounded JSON comparison request before dispatch work begins."""
    try:
        decoded = raw_payload.decode("utf-8")
        payload = json.loads(decoded)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise HTTPException(
            status_code=422, detail="Comparison request must be valid UTF-8 JSON"
        ) from exc
    if not isinstance(payload, dict) or set(payload) != {
        "csv_text", "interval_hours", "scenarios"
    }:
        raise HTTPException(
            status_code=422,
            detail="Comparison request must contain only csv_text, interval_hours, and scenarios",
        )
    csv_text = payload["csv_text"]
    if not isinstance(csv_text, str) or not csv_text.strip():
        raise HTTPException(status_code=422, detail="csv_text must be a non-empty string")
    try:
        csv_payload = csv_text.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise HTTPException(status_code=422, detail="csv_text must contain valid Unicode text") from exc
    if len(csv_payload) > max_upload_bytes:
        raise HTTPException(status_code=413, detail="CSV upload exceeds the configured size limit")
    interval_hours = _finite_number(payload["interval_hours"])
    if interval_hours is None or not 0 < interval_hours <= 24:
        raise HTTPException(status_code=422, detail="interval_hours must be greater than 0 and no greater than 24")
    scenario_payload = payload["scenarios"]
    if not isinstance(scenario_payload, list) or not 2 <= len(scenario_payload) <= 5:
        raise HTTPException(status_code=422, detail="Provide between 2 and 5 scenarios")
    allowed_fields = {
        "name", "charge_quantile", "discharge_quantile", "peak_quantile", "efficiency"
    }
    normalized: list[dict[str, Any]] = []
    seen_names: set[str] = set()
    for index, scenario in enumerate(scenario_payload, start=1):
        if not isinstance(scenario, dict) or set(scenario) != allowed_fields:
            raise HTTPException(
                status_code=422,
                detail=f"Scenario {index} must contain name, charge_quantile, discharge_quantile, peak_quantile, and efficiency only",
            )
        name = scenario["name"]
        if (
            not isinstance(name, str)
            or not name.strip()
            or len(name.strip()) > 40
            or not name.strip().isprintable()
        ):
            raise HTTPException(status_code=422, detail=f"Scenario {index} name must be 1–40 printable characters")
        clean_name = name.strip()
        if clean_name.casefold() in seen_names:
            raise HTTPException(status_code=422, detail="Scenario names must be unique")
        seen_names.add(clean_name.casefold())
        settings: dict[str, float] = {}
        for key in ("charge_quantile", "discharge_quantile", "peak_quantile", "efficiency"):
            value = _finite_number(scenario[key])
            if (
                value is None
                or value < 0
                or value > 1
                or (key == "efficiency" and value == 0.0)
            ):
                rule = "greater than 0 and no greater than 1" if key == "efficiency" else "between 0 and 1"
                raise HTTPException(status_code=422, detail=f"Scenario {index} {key} must be {rule}")
            settings[key] = value
        if settings["charge_quantile"] >= settings["discharge_quantile"]:
            raise HTTPException(
                status_code=422,
                detail=f"Scenario {index} charge_quantile must be lower than discharge_quantile",
            )
        normalized.append({"name": clean_name, **settings})
    return csv_payload, float(interval_hours), normalized


def _run_comparison(
    payload: bytes,
    *,
    interval_hours: float,
    scenarios: list[dict[str, Any]],
    max_rows: int,
) -> dict[str, Any]:
    """Evaluate several settings against one validated, in-memory dataset."""
    with tempfile.TemporaryDirectory(prefix="cedon-compare-") as temporary_directory:
        input_path = Path(temporary_directory) / "input.csv"
        input_path.write_bytes(payload)
        intervals = load_intervals(input_path, max_rows=max_rows)
        comparisons: list[dict[str, Any]] = []
        for scenario in scenarios:
            _, summary = optimize_city(
                intervals,
                interval_hours=interval_hours,
                charge_quantile=scenario["charge_quantile"],
                discharge_quantile=scenario["discharge_quantile"],
                peak_quantile=scenario["peak_quantile"],
                efficiency=scenario["efficiency"],
            )
            comparisons.append({
                "name": scenario["name"],
                "settings": {
                    "charge_quantile": scenario["charge_quantile"],
                    "discharge_quantile": scenario["discharge_quantile"],
                    "peak_quantile": scenario["peak_quantile"],
                    "efficiency": scenario["efficiency"],
                    "interval_hours": interval_hours,
                },
                "summary": summary,
            })
        comparisons.sort(
            key=lambda item: (
                float(item["summary"]["optimized_cost"]),
                item["name"].casefold(),
            )
        )
        for rank, item in enumerate(comparisons, start=1):
            item["rank"] = rank
        return {
            "scenario_count": len(comparisons),
            "zones": int(comparisons[0]["summary"]["zones"]),
            "intervals": int(comparisons[0]["summary"]["intervals"]),
            "ranking_metric": "optimized_cost",
            "recommended_scenario": comparisons[0]["name"],
            "recommendation_basis": "Lowest modeled import cost among the submitted settings; not a global-optimality guarantee.",
            "scenarios": comparisons,
        }



def create_app(settings: WebSettings | None = None) -> FastAPI:
    """Create the CEDON web application using explicit or environment settings."""
    runtime = settings or WebSettings.from_environment()
    runtime.validate()
    if not (STATIC_DIR / "index.html").is_file():
        raise RuntimeError(f"CEDON web assets are missing from {STATIC_DIR}")
    docs_enabled = runtime.environment != "production"

    application = FastAPI(
        title="CEDON City Energy Demand Optimization Network",
        version=__version__,
        description="Stateless CSV dispatch service for the CEDON planning engine.",
        docs_url="/docs" if docs_enabled else None,
        redoc_url="/redoc" if docs_enabled else None,
        openapi_url="/openapi.json" if docs_enabled else None,
    )
    application.state.settings = runtime
    application.state.dispatch_semaphore = asyncio.Semaphore(
        runtime.max_concurrent_runs
    )
    application.add_middleware(
        TrustedHostMiddleware, allowed_hosts=list(runtime.allowed_hosts)
    )

    @application.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=()"
        )
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; "
            "object-src 'none'; form-action 'self'; script-src 'self'; "
            "style-src 'self'; img-src 'self' data:; connect-src 'self'"
        )
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    application.mount(
        "/assets",
        StaticFiles(directory=str(STATIC_DIR / "assets")),
        name="assets",
    )

    @application.get("/", include_in_schema=False)
    async def homepage():
        return FileResponse(STATIC_DIR / "index.html")

    @application.get("/api/v1/health")
    async def health():
        """Unauthenticated liveness endpoint for container orchestration."""
        return {
            "status": "ok",
            "application": "cedon",
            "version": __version__,
            "environment": runtime.environment,
            "authentication_required": runtime.api_token is not None,
        }

    @application.post("/api/v1/dispatch")
    async def dispatch(
        request: Request,
        interval_hours: float = Query(default=1.0, gt=0.0, le=24.0),
        charge_quantile: float = Query(default=0.35, ge=0.0, le=1.0),
        discharge_quantile: float = Query(default=0.65, ge=0.0, le=1.0),
        peak_quantile: float = Query(default=0.75, ge=0.0, le=1.0),
        efficiency: float = Query(default=0.95, gt=0.0, le=1.0),
    ):
        """Validate and dispatch one CSV scenario without retaining its data."""
        runtime.authenticate(request.headers.get("authorization"))
        semaphore: asyncio.Semaphore = application.state.dispatch_semaphore
        try:
            # Reserve capacity before reading the request body. This bounds
            # both upload-buffer memory and simultaneous optimization work.
            await asyncio.wait_for(semaphore.acquire(), timeout=0.05)
        except asyncio.TimeoutError as exc:
            raise HTTPException(
                status_code=503, detail="CEDON is busy; retry the scenario shortly"
            ) from exc

        try:
            content_type = (
                request.headers.get("content-type", "")
                .split(";", 1)[0]
                .strip()
                .lower()
            )
            if content_type not in {"text/csv", "application/csv"}:
                raise HTTPException(
                    status_code=415,
                    detail="Send the input as text/csv or application/csv",
                )
            declared_length = request.headers.get("content-length")
            if declared_length:
                try:
                    if int(declared_length) > runtime.max_upload_bytes:
                        raise HTTPException(
                            status_code=413,
                            detail="CSV upload exceeds the configured size limit",
                        )
                except ValueError as exc:
                    raise HTTPException(
                        status_code=400, detail="Invalid Content-Length header"
                    ) from exc

            payload = bytearray()
            async for chunk in request.stream():
                payload.extend(chunk)
                if len(payload) > runtime.max_upload_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail="CSV upload exceeds the configured size limit",
                    )
            if not payload.strip():
                raise HTTPException(status_code=422, detail="CSV upload is empty")

            try:
                return await run_in_threadpool(
                    _run_dispatch,
                    bytes(payload),
                    interval_hours=interval_hours,
                    charge_quantile=charge_quantile,
                    discharge_quantile=discharge_quantile,
                    peak_quantile=peak_quantile,
                    efficiency=efficiency,
                    max_rows=runtime.max_rows,
                )
            except CEDONError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
            except UnicodeError as exc:
                raise HTTPException(
                    status_code=422, detail="CSV input must be valid UTF-8"
                ) from exc
            except csv.Error as exc:
                raise HTTPException(
                    status_code=422, detail="CSV input has invalid record formatting"
                ) from exc
            except OSError as exc:
                raise HTTPException(
                    status_code=422,
                    detail="Unable to read or process the submitted CSV",
                ) from exc
        finally:
            semaphore.release()


    @application.post("/api/v1/compare")
    async def compare(request: Request):
        """Compare 2–5 dispatch configurations against one CSV dataset."""
        runtime.authenticate(request.headers.get("authorization"))
        semaphore: asyncio.Semaphore = application.state.dispatch_semaphore
        try:
            await asyncio.wait_for(semaphore.acquire(), timeout=0.05)
        except asyncio.TimeoutError as exc:
            raise HTTPException(
                status_code=503, detail="CEDON is busy; retry the comparison shortly"
            ) from exc
        try:
            content_type = (
                request.headers.get("content-type", "")
                .split(";", 1)[0]
                .strip()
                .lower()
            )
            if content_type != "application/json":
                raise HTTPException(
                    status_code=415,
                    detail="Send comparison settings and CSV text as application/json",
                )
            request_limit = runtime.max_upload_bytes * 2 + 16_384
            declared_length = request.headers.get("content-length")
            if declared_length:
                try:
                    if int(declared_length) > request_limit:
                        raise HTTPException(
                            status_code=413,
                            detail="Comparison request exceeds the configured size limit",
                        )
                except ValueError as exc:
                    raise HTTPException(
                        status_code=400, detail="Invalid Content-Length header"
                    ) from exc
            raw_payload = bytearray()
            async for chunk in request.stream():
                raw_payload.extend(chunk)
                if len(raw_payload) > request_limit:
                    raise HTTPException(
                        status_code=413,
                        detail="Comparison request exceeds the configured size limit",
                    )
            if not raw_payload.strip():
                raise HTTPException(status_code=422, detail="Comparison request is empty")
            csv_payload, interval_hours, scenarios = _validate_comparison_request(
                bytes(raw_payload), max_upload_bytes=runtime.max_upload_bytes
            )
            try:
                return await run_in_threadpool(
                    _run_comparison,
                    csv_payload,
                    interval_hours=interval_hours,
                    scenarios=scenarios,
                    max_rows=runtime.max_rows,
                )
            except CEDONError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
            except UnicodeError as exc:
                raise HTTPException(
                    status_code=422, detail="CSV input must be valid UTF-8"
                ) from exc
            except csv.Error as exc:
                raise HTTPException(
                    status_code=422, detail="CSV input has invalid record formatting"
                ) from exc
            except OSError as exc:
                raise HTTPException(
                    status_code=422, detail="Unable to read or process the submitted CSV"
                ) from exc
        finally:
            semaphore.release()

    return application


app = create_app()
