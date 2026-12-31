"""Failure cases for the same Office probe used by CI and release builds."""

import asyncio
import hashlib
import runpy
from pathlib import Path

import httpx
import pytest

PROBE = Path(__file__).resolve().parents[1] / "tools/runtime_image_smoke.py"
PAGE = b'<a href="/office/licenses">Licenses</a><script type="module" src="/office/editor.js?v=3"></script>'


@pytest.mark.parametrize(
    "change",
    ["none", "comment", "external", "stale", "redirect", "empty", "wrong_type", "lock", "inputs", "anonymous"],
)
def test_office_browser_boundary(tmp_path: Path, change: str) -> None:
    check = runpy.run_path(str(PROBE))["check_office"]
    page = PAGE
    if change == "comment":
        page = b"<!--" + PAGE + b"-->"
    if change == "external":
        page = PAGE.replace(b"/office/editor", b"//other.invalid/office/editor")
    notices = b" " if change == "empty" else b"license"
    (tmp_path / "index.html").write_bytes(page)
    (tmp_path / "office.bundle.js").write_bytes(b"editor")
    (tmp_path / "THIRD_PARTY_NOTICES.txt").write_bytes(notices)

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "localhost"
        path = request.url.path
        if path == "/office":
            return httpx.Response(200, content=page, headers={"content-type": "text/html"})
        if path == "/office/editor.js":
            assert request.url.query == b"v=3"
            data = b"stale" if change == "stale" else b"editor"
            return httpx.Response(200, content=data, headers={"content-type": "text/javascript"})
        if path == "/office/licenses":
            mime = "text/html" if change == "wrong_type" else "text/plain; charset=utf-8"
            return httpx.Response(302 if change == "redirect" else 200, content=notices, headers={"content-type": mime})
        if path == "/v1/office/documents":
            return httpx.Response(200 if change == "anonymous" else 401)
        exposed = {"/office/package-lock.json": "lock", "/office/build-inputs.json": "inputs"}
        return httpx.Response(200 if exposed[path] == change else 404)

    async def probe() -> dict[str, str]:
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond), base_url="http://localhost") as client:
            result: dict[str, str] = await check(client, tmp_path / "index.html", tmp_path)
            return result

    if change == "none":
        assert asyncio.run(probe()) == {
            "/office": hashlib.sha256(page).hexdigest(),
            "/office/editor.js": hashlib.sha256(b"editor").hexdigest(),
            "/office/licenses": hashlib.sha256(notices).hexdigest(),
        }
    else:
        with pytest.raises(ValueError, match="Office"):
            asyncio.run(probe())
