"""Serve a Vite build and synthetic API responses entirely through Playwright."""
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ORIGIN = "http://127.0.0.1:5173"


@contextmanager
def offline_page(dist, handler, *, engine="chromium", zone="Asia/Shanghai", admin=True):
    dist = Path(dist).resolve()
    assert (dist / "index.html").is_file()
    errors = []
    with sync_playwright() as pw:
        browser = getattr(pw, engine).launch()
        page = browser.new_page(
            locale="zh-CN", timezone_id=zone, service_workers="block",
            viewport={"width": 1440, "height": 1020},
        )
        page.set_default_timeout(5000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        role = "true" if admin else "false"
        page.add_init_script(
            """localStorage.setItem('user', JSON.stringify({id:'demo',nick_name:'本地测试',is_staff:"""
            + role + """}));localStorage.setItem('access_token','test-only');"""
        )

        def respond(route):
            request = route.request
            path = urlsplit(request.url).path
            if not request.url.startswith(ORIGIN + "/"):
                errors.append("Unexpected origin. Build with VITE_API_BASE_URL=/api/")
                return route.abort()
            if path.startswith("/api/"):
                return handler(route, path)
            if request.resource_type == "document":
                return route.fulfill(path=dist / "index.html")
            resource = (dist / path.lstrip("/")).resolve()
            if resource.is_relative_to(dist) and resource.is_file():
                return route.fulfill(path=resource)
            return route.abort()

        page.route("**/*", respond)
        print(engine, browser.version)
        try:
            yield page
        finally:
            browser.close()
        assert not errors, errors
