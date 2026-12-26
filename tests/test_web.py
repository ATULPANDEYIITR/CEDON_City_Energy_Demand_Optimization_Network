from __future__ import annotations

import unittest
from pathlib import Path

import httpx

from cedon.web import WebSettings, create_app

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "city_load.csv"
TOKEN = "test-token-cedon-0123456789abcdef"


class WebAppTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        settings = WebSettings(
            environment="test",
            api_token=TOKEN,
            allowed_hosts=("testserver", "localhost"),
            max_upload_bytes=5 * 1024 * 1024,
            max_concurrent_runs=1,
        )
        self.app = create_app(settings)
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.app),
            base_url="http://testserver",
        )

    async def asyncTearDown(self) -> None:
        await self.client.aclose()

    async def test_health_and_browser_app_are_public(self) -> None:
        health = await self.client.get("/api/v1/health")
        page = await self.client.get("/")
        styles = await self.client.get("/assets/styles.css")
        script = await self.client.get("/assets/app.js")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["status"], "ok")
        self.assertEqual(page.status_code, 200)
        self.assertIn("CEDON", page.text)
        self.assertEqual(styles.status_code, 200)
        self.assertIn(".workspace-grid", styles.text)
        self.assertEqual(script.status_code, 200)
        self.assertIn("checkHealth", script.text)

    async def test_production_api_requires_a_strong_token(self) -> None:
        with self.assertRaisesRegex(ValueError, "at least 32 characters"):
            create_app(
                WebSettings(
                    environment="production",
                    api_token="short",
                    allowed_hosts=("example.test",),
                )
            )

    async def test_production_rejects_wildcard_host_allowlist(self) -> None:
        with self.assertRaisesRegex(ValueError, "cannot contain"):
            create_app(
                WebSettings(
                    environment="production",
                    api_token=TOKEN,
                    allowed_hosts=("*",),
                )
            )

    async def test_dispatch_rejects_missing_or_invalid_bearer_token(self) -> None:
        payload = SAMPLE.read_bytes()
        missing = await self.client.post(
            "/api/v1/dispatch",
            content=payload,
            headers={"content-type": "text/csv"},
        )
        invalid = await self.client.post(
            "/api/v1/dispatch",
            content=payload,
            headers={
                "content-type": "text/csv",
                "authorization": "Bearer wrong-token",
            },
        )
        self.assertEqual(missing.status_code, 401)
        self.assertEqual(invalid.status_code, 401)

    async def test_dispatch_returns_summary_timeline_preview_and_csv(self) -> None:
        response = await self.client.post(
            "/api/v1/dispatch",
            content=SAMPLE.read_bytes(),
            headers={
                "content-type": "text/csv",
                "authorization": f"Bearer {TOKEN}",
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertEqual(result["summary"]["zones"], 2)
        self.assertEqual(result["summary"]["intervals"], 24)
        self.assertEqual(result["result_rows"], 24)
        self.assertGreater(len(result["timeline"]), 0)
        self.assertGreater(len(result["preview"]), 0)
        self.assertTrue(result["dispatch_csv"].startswith("timestamp,zone,"))
        self.assertEqual(response.headers["cache-control"], "no-store")

    async def test_dispatch_rejects_bad_csv(self) -> None:
        response = await self.client.post(
            "/api/v1/dispatch",
            content=b"timestamp,zone\nnot-a-valid-dataset,A\n",
            headers={
                "content-type": "text/csv",
                "authorization": f"Bearer {TOKEN}",
            },
        )
        self.assertEqual(response.status_code, 422)
        self.assertIn("missing required columns", response.json()["detail"])

    async def test_dispatch_rejects_unsupported_content_type(self) -> None:
        response = await self.client.post(
            "/api/v1/dispatch",
            content=b"{}",
            headers={
                "content-type": "application/json",
                "authorization": f"Bearer {TOKEN}",
            },
        )
        self.assertEqual(response.status_code, 415)

    async def test_dispatch_enforces_upload_size_limit(self) -> None:
        small_limit_app = create_app(
            WebSettings(
                environment="test",
                api_token=TOKEN,
                allowed_hosts=("testserver",),
                max_upload_bytes=1_024,
                max_concurrent_runs=1,
            )
        )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=small_limit_app),
            base_url="http://testserver",
        ) as client:
            response = await client.post(
                "/api/v1/dispatch",
                content=b"x" * 1_025,
                headers={
                    "content-type": "text/csv",
                    "authorization": f"Bearer {TOKEN}",
                },
            )
        self.assertEqual(response.status_code, 413)

    async def test_dispatch_rejects_csv_over_row_limit(self) -> None:
        limited_app = create_app(
            WebSettings(
                environment="test",
                api_token=TOKEN,
                allowed_hosts=("testserver",),
                max_rows=1,
            )
        )
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=limited_app),
            base_url="http://testserver",
        ) as client:
            response = await client.post(
                "/api/v1/dispatch",
                content=SAMPLE.read_bytes(),
                headers={
                    "content-type": "text/csv",
                    "authorization": f"Bearer {TOKEN}",
                },
            )
        self.assertEqual(response.status_code, 422)
        self.assertIn("maximum of 1 data rows", response.json()["detail"])

    async def test_dispatch_rejects_when_capacity_is_busy(self) -> None:
        await self.app.state.dispatch_semaphore.acquire()
        try:
            response = await self.client.post(
                "/api/v1/dispatch",
                content=SAMPLE.read_bytes(),
                headers={
                    "content-type": "text/csv",
                    "authorization": f"Bearer {TOKEN}",
                },
            )
        finally:
            self.app.state.dispatch_semaphore.release()
        self.assertEqual(response.status_code, 503)

    async def test_security_headers_are_present(self) -> None:
        response = await self.client.get("/")
        self.assertEqual(response.headers["x-content-type-options"], "nosniff")
        self.assertEqual(response.headers["x-frame-options"], "DENY")
        self.assertIn("default-src 'self'", response.headers["content-security-policy"])


if __name__ == "__main__":
    unittest.main()
