"""Browser test of the swipe page. Run: uv run --with playwright --with pytest pytest tests"""
import functools
import json
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent.parent
JOBS: list[dict] = [
    {"id": f"job{i}", "title": f"Legal Officer {i}", "organization": "Org", "city": "Lyon", "country": "France",
     "contract": "P-2", "salary": "5000 EUR", "salary_is_estimate": True, "deadline": "2027-01-15", "posted": None,
     "url": "https://example.org/", "summary": "Summary", "requirements": "Law degree", "fit_reason": "Good", "source": "test"}
    for i in range(3)
]


def test_swipe_buttons_keyboard_drag_and_undo() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(SimpleHTTPRequestHandler, directory=str(ROOT)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 800})
        page.route("**/jobs.json", lambda route: route.fulfill(json=JOBS))
        page.goto(f"http://127.0.0.1:{server.server_port}/index.html")
        page.wait_for_selector(".card h2")

        def history() -> list[dict]:
            page.wait_for_timeout(400)
            return json.loads(page.evaluate("localStorage.getItem('job-swipe-decisions-v1')"))

        page.click("#btn-like")
        assert history() == [{"id": "job0", "choice": "like"}]
        page.keyboard.press("ArrowLeft")
        assert history()[-1] == {"id": "job1", "choice": "pass"}
        page.click("#btn-undo")
        assert len(history()) == 1
        # Drag the top card to the right: counts as a like.
        page.mouse.move(195, 300)
        page.mouse.down()
        page.mouse.move(250, 302, steps=5)
        page.mouse.move(380, 305, steps=5)
        page.mouse.up()
        assert history()[-1] == {"id": "job1", "choice": "like"}
        assert page.inner_text("#liked-count") == "2"
        assert page.inner_text("#progress") == "2 of 3 reviewed"
        page.click("#tab-liked")
        assert page.locator("#list .row").count() == 2
        assert page.locator("#swipe-view").is_hidden()
        browser.close()
    server.shutdown()
