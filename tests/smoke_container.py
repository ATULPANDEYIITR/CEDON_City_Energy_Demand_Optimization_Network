"""Smoke-test a running CEDON container using only the Python standard library."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "cedon-ci-token-for-github-actions-0123456789abcdef"


def request(url: str, *, method: str = "GET", data: bytes | None = None,
            token: str | None = None, content_type: str | None = None):
    headers = {}
    if token:
        headers["Authorization"] = "Bearer " + token
    if content_type:
        headers["Content-Type"] = content_type
    req = Request(url, data=data, headers=headers, method=method)
    try:
        with urlopen(req, timeout=5) as response:
            return response.status, response.read()
    except HTTPError as exc:
        return exc.code, exc.read()


def main() -> int:
    base_url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8090"
    deadline = time.monotonic() + 60
    while True:
        try:
            status, _ = request(base_url + "/api/v1/health")
            if status == 200:
                break
        except OSError:
            pass
        if time.monotonic() >= deadline:
            raise SystemExit("container health endpoint did not become ready")
        time.sleep(1)

    status, page = request(base_url + "/")
    assert status == 200 and b"CEDON" in page, "browser dashboard did not load"
    status, styles = request(base_url + "/assets/styles.css")
    assert status == 200 and b".workspace-grid" in styles, "dashboard stylesheet did not load"
    status, script = request(base_url + "/assets/app.js")
    assert status == 200 and b"checkHealth" in script, "dashboard script did not load"
    status, _ = request(
        base_url + "/api/v1/dispatch",
        method="POST",
        data=(ROOT / "examples" / "city_load.csv").read_bytes(),
        content_type="text/csv",
    )
    assert status == 401, "dispatch endpoint must require authentication"

    status, body = request(
        base_url + "/api/v1/dispatch",
        method="POST",
        data=(ROOT / "examples" / "city_load.csv").read_bytes(),
        token=TOKEN,
        content_type="text/csv",
    )
    assert status == 200, body.decode("utf-8", errors="replace")
    result = json.loads(body)
    assert result["summary"]["zones"] == 2
    assert result["summary"]["intervals"] == 24
    assert result["result_rows"] == 24
    assert result["dispatch_csv"].startswith("timestamp,zone,")

    status, _ = request(
        base_url + "/api/v1/dispatch",
        method="POST",
        data=b"timestamp,zone\ninvalid,A\n",
        token=TOKEN,
        content_type="text/csv",
    )
    assert status == 422, "invalid CSV must be rejected"


    comparison_payload = {
        "csv_text": (ROOT / "examples" / "city_load.csv").read_text(encoding="utf-8"),
        "interval_hours": 1.0,
        "scenarios": [
            {
                "name": "Default",
                "charge_quantile": 0.35,
                "discharge_quantile": 0.65,
                "peak_quantile": 0.75,
                "efficiency": 0.95,
            },
            {
                "name": "Conservative",
                "charge_quantile": 0.25,
                "discharge_quantile": 0.75,
                "peak_quantile": 0.85,
                "efficiency": 0.95,
            },
        ],
    }
    status, body = request(
        base_url + "/api/v1/compare",
        method="POST",
        data=json.dumps(comparison_payload).encode("utf-8"),
        token=TOKEN,
        content_type="application/json",
    )
    assert status == 200, body.decode("utf-8", errors="replace")
    comparison = json.loads(body)
    assert comparison["scenario_count"] == 2
    assert comparison["scenarios"][0]["rank"] == 1

    print("Container smoke test passed: health, browser, auth, dispatch, comparison and validation.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
