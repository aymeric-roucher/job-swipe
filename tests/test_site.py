"""Browser test of the swipe page. Run: uv run --with playwright --with pytest pytest tests"""
import functools
import json
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent.parent
JOBS: list[dict] = [
    {"id": f"job{i}", "title": f"Legal Officer {i}", "organization": f"Org{i}", "city": ["Lyon", "Paris", "Antwerp"][i], "country": ["France", "France", "Belgium"][i],
     "place": ["Lyon", "Paris", "Other"][i],
     "category": ["Institutions", "Legal Tech", "Companies"][i],
     "fit_reason": ["Slovak required: you are native", None, None][i],
     "contacts": [[], [{"name": "Ada Novak", "role": "Legal Officer", "organization": "Org1", "profile_url": "https://example.org/ada",
                        "why": "Works in the hiring section", "source_url": "https://example.org/source"}], []][i],
     "contract_type": ["Permanent", "Fixed-term", "Permanent"][i],
     "contract": "P-2", "salary": f"€{i + 3}k/month", "salary_is_estimate": True, "deadline": "2027-01-15", "posted": None,
     "url": "https://example.org/", "summary": "Summary", "requirements": "Law degree", "source": "test"}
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
        # The swipe pile follows the filters: Antwerp is not a preferred location, so only 2 jobs were in the pile.
        assert page.inner_text("#progress-text") == "2 of 2 reviewed"
        assert page.locator("#filters").is_hidden()
        page.click("#gear")
        assert page.locator("#filters").is_visible()
        page.click("#places .multi-button")
        page.click("#places .multi-clear")
        assert page.inner_text("#progress-text") == "2 of 3 reviewed"
        assert page.inner_text(".card h2") == "Legal Officer 2"
        page.click("#places .multi-button")
        page.click("#gear")
        assert page.locator("#filters").is_hidden()
        # All jobs tab: every job listed, with filters by status and by text, and a choice editable from the list.
        page.click("#tab-all")
        assert page.locator("#swipe-view").is_hidden()
        # The filters are shared with the swipe view: locations were cleared there, so all jobs are listed.
        assert page.locator("#filters").is_visible()
        assert page.locator("#list .row").count() == 3
        # The resume-match label shows on the rows that have one, and can be filtered on.
        assert page.locator("#list .row .why").count() == 1
        page.check("#filter-label")
        assert page.locator("#list .row").count() == 1
        assert page.inner_text("#list .row .why") == "Slovak required: you are native"
        page.uncheck("#filter-label")
        # Contact cards show on the rows of the jobs that have contacts, link to the profile, and can be filtered on.
        page.check("#filter-contacts")
        assert page.locator("#list .row").count() == 1
        assert page.inner_text("#list .row .contact a") == "Ada Novak"
        assert page.get_attribute("#list .row .contact a", "href") == "https://example.org/ada"
        assert "Works in the hiring section" in page.inner_text("#list .row .contact")
        page.uncheck("#filter-contacts")
        page.click("#contracts .multi-button")
        page.click("#contracts label.item:has-text('Fixed-term')")
        assert page.locator("#list .row").count() == 1
        page.click("#contracts .multi-clear")
        assert page.locator("#list .row").count() == 3
        page.click("#contracts .multi-button")
        # Sorting, and picking organizations by category or one by one.
        page.select_option("#sort", "salary")
        assert page.locator("#list .row .title").first.inner_text() == "Legal Officer 2"
        page.select_option("#sort", "fit")
        page.click("#sectors .multi-button")
        page.click("#sectors label.item:has-text('Legal Tech')")
        assert page.locator("#list .row").count() == 1
        page.click("#sectors .multi-clear")
        assert page.locator("#list .row").count() == 3
        page.click("#sectors .multi-button")
        page.click("#orgs .multi-button")
        page.fill("#orgs .multi-search", "org2")
        assert page.locator("#orgs label.item").count() == 1
        page.click("#orgs label.item")
        assert page.locator("#list .row").count() == 1
        page.click("#orgs label.item")
        assert page.locator("#list .row").count() == 3
        page.click("#orgs .multi-button")
        assert page.locator("#orgs .multi-panel").is_hidden()
        # Locations are nested: ticking a country ticks all its cities, which can then be unticked one by one.
        page.click("#places .multi-button")
        page.click("#places label.group:has-text('France')")
        assert page.locator("#list .row").count() == 2
        page.click("#places label.item:has-text('Paris')")
        assert page.locator("#list .row").count() == 1
        page.click("#places label.item:has-text('Lyon')")
        assert page.locator("#list .row").count() == 3
        page.click("#places .multi-button")
        page.click("#filter-status button[data-value=like]")
        assert page.locator("#list .row").count() == 2
        assert page.locator("#share").is_visible()
        page.click("#filter-status button[data-value=all]")
        page.fill("#search", "officer 2")
        assert page.locator("#list .row").count() == 1
        page.click("#list .row button.pass")
        assert history()[-1] == {"id": "job2", "choice": "pass"}
        page.click("#filter-status button[data-value=todo]")
        assert page.locator("#list .row").count() == 0
        # Clicking a row zooms on the full card, which can be swiped, and moves on to the next job of the list.
        page.click("#filter-status button[data-value=all]")
        page.fill("#search", "")
        page.locator("#list .row .title").nth(1).click()
        assert page.locator("#zoom").is_visible()
        assert page.inner_text("#zoom .card h2") == "Legal Officer 1"
        page.keyboard.press("ArrowLeft")
        assert history()[-1] == {"id": "job1", "choice": "pass"}
        assert page.inner_text("#zoom .card h2") == "Legal Officer 2"
        page.mouse.move(195, 300)
        page.mouse.down()
        page.mouse.move(250, 302, steps=5)
        page.mouse.move(380, 305, steps=5)
        page.mouse.up()
        assert history()[-1] == {"id": "job2", "choice": "like"}
        assert page.locator("#zoom").is_hidden()  # it was the last job of the list
        page.locator("#list .row .title").first.click()
        page.keyboard.press("Escape")
        assert page.locator("#zoom").is_hidden()
        # The votes download as a file listing each decision with the job it is about.
        with page.expect_download() as download:
            page.click("#share")
        assert download.value.suggested_filename == "job-votes.json"
        votes = json.loads(Path(download.value.path()).read_text())
        assert votes[-1] == {"id": "job2", "choice": "like", "title": "Legal Officer 2", "organization": "Org2", "url": JOBS[2]["url"]}
        # Votes survive a change of the job list: a vote on a job that left the list is kept and breaks nothing.
        errors: list[str] = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.evaluate("localStorage.setItem('job-swipe-decisions-v1', JSON.stringify([{id: 'gone', choice: 'like'}, {id: 'job0', choice: 'like'}]))")
        page.reload()
        page.wait_for_selector(".card h2")
        assert page.inner_text("#progress-text") == "1 of 2 reviewed"  # the Antwerp job is outside the default locations
        page.click("#tab-all")
        page.click("#filter-status button[data-value=like]")
        assert page.locator("#list .row").count() == 1
        with page.expect_download() as download:
            page.click("#share")
        assert [vote["id"] for vote in json.loads(Path(download.value.path()).read_text())] == ["gone", "job0"]
        assert errors == []
        browser.close()
    server.shutdown()
