"""Real Chromium checks; each run names its actual implemented lesson scope."""

from dataclasses import dataclass, field
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
from pathlib import Path
import socket
import subprocess
import sys
from threading import Thread
import time
import urllib.error
import urllib.request
import uuid

import pytest
from playwright.sync_api import expect

ROOT = Path(__file__).resolve().parents[2]
LEVEL = int(os.getenv("APP_TEST_LESSON", "0"))
pytestmark = pytest.mark.e2e


@dataclass
class BrowserServer:
    """Keep inherited process configuration out of assertion reports."""

    url: str
    environment: dict = field(repr=False)


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    """Start only an isolated loopback fixture with temporary account data."""
    directory = tmp_path_factory.mktemp("app-browser")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    environment = dict(
        os.environ,
        APP_MODE="development",
        APP_ORIGIN=url,
        APP_DATABASE=str(directory / "browser.sqlite3"),
        APP_SECRET="disposable-browser-test-key-" + uuid.uuid4().hex,
        STUDIO_LIVE_RELOAD="0",
    )
    with (directory / "server.log").open("w") as output:
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:create_app",
                "--factory",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
            ],
            cwd=ROOT,
            env=environment,
            stdout=output,
            stderr=subprocess.STDOUT,
        )
        try:
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                try:
                    with urllib.request.urlopen(url + "/health", timeout=1) as response:
                        assert json.load(response)["status"] == "ok"
                    break
                except (OSError, urllib.error.URLError):
                    if process.poll() is not None:
                        raise RuntimeError(
                            "Isolated browser app failed to start"
                        ) from None
                    time.sleep(0.1)
            else:
                raise RuntimeError("Isolated browser app did not become ready")
            yield BrowserServer(url=url, environment=environment)
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


def test_homepage_keyboard_and_mobile_layout(page, server):
    """Check real rendering/navigation, including a narrow viewport and keyboard."""
    page.goto(server.url)
    expect(page.get_by_role("heading", level=1)).to_be_visible()
    page.keyboard.press("Tab")
    expect(page.get_by_role("link", name="Skip to content")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator("#main")).to_be_focused()
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert (
        page.locator(".button").evaluate(
            "element => element.getBoundingClientRect().height"
        )
        >= 44
    )
    assert page.get_by_role("navigation", name="Main navigation").is_visible()
    if LEVEL >= 1:
        expect(page.get_by_text("Your Project", exact=True)).to_have_count(0)


def test_current_lesson_browser_journey(page, server):
    """Only implemented scope is claimed; stage zero is explicitly foundation only."""
    page.goto(server.url)
    if LEVEL < 2:
        primary = page.locator(".hero .button")
        destination = primary.get_attribute("href")
        assert destination and destination.startswith("#") and len(destination) > 1
        primary.click()
        expect(page.locator(destination)).to_be_in_viewport()
        assert page.request.get(server.url + "/signup").status == 404
        assert page.request.get(server.url + "/not-a-feature").status == 404
        return
    username = "browser_" + uuid.uuid4().hex[:10]
    password = "a disposable browser passphrase"
    page.goto(server.url + "/signup")
    page.get_by_label("Username", exact=True).fill(username)
    page.get_by_label("Password", exact=True).fill(password)
    page.get_by_role("button", name="Create account", exact=True).click()
    expect(page.get_by_role("heading", name="Log in", exact=True)).to_be_visible()
    page.get_by_label("Username", exact=True).fill(username)
    page.get_by_label("Password", exact=True).fill("the wrong disposable passphrase")
    page.get_by_role("button", name="Log in", exact=True).click()
    expect(page.get_by_role("alert")).to_be_visible()
    page.get_by_label("Username", exact=True).fill(username)
    page.get_by_label("Password", exact=True).fill(password)
    page.get_by_role("button", name="Log in", exact=True).click()
    expect(
        page.get_by_role("heading", name="Your member space", exact=True)
    ).to_be_visible()
    cookies = page.context.cookies()
    session = next(cookie for cookie in cookies if cookie["name"] == "studio-session")
    assert session["httpOnly"] and session["sameSite"] == "Lax"
    if LEVEL >= 3:
        _check_role_boundary(page, server, username)
    page.goto(server.url + "/dashboard")
    page.get_by_role("button", name="Log out", exact=True).click()
    assert page.request.get(server.url + "/api/me").status == 401
    replay = page.request.get(
        server.url + "/api/me",
        headers={"Cookie": session["name"] + "=" + session["value"]},
    )
    assert replay.status == 401
    page.goto(server.url + "/dashboard")
    expect(page.get_by_role("heading", name="Log in", exact=True)).to_be_visible()


def _check_role_boundary(page, server, username):
    """The trusted CLI changes DB roles; an existing JWT never overrides the DB."""
    assert page.request.get(server.url + "/api/admin").status == 403
    page.goto(server.url + "/admin")
    expect(
        page.get_by_role("heading", name="Admin access required", exact=True)
    ).to_be_visible()
    for role, status in (("admin", 200), ("member", 403)):
        subprocess.run(
            [sys.executable, "studio.py", "user", "role", username, "--role", role],
            cwd=ROOT,
            env=server.environment,
            check=True,
            capture_output=True,
            text=True,
        )
        assert page.request.get(server.url + "/api/admin").status == status
        if role == "admin":
            page.goto(server.url + "/admin")
            expect(
                page.get_by_role("heading", name="Administration", exact=True)
            ).to_be_visible()


@pytest.mark.parametrize("width", [1440, 768, 390])
def test_car_gallery_and_next_step(page, server, width):
    """The gallery CTA reaches usable, credited build details on each layout."""
    if LEVEL < 1:
        pytest.skip("Car showcase belongs to APP-001, not the neutral foundation")
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(server.url)
    page.get_by_role("link", name="Next Step", exact=True).focus()
    page.keyboard.press("Enter")
    expect(page).to_have_url(server.url + "/#builds")
    gallery = page.locator("#builds")
    expect(gallery).to_be_focused()
    expect(
        page.get_by_role("heading", name="Different cars. One shared obsession.")
    ).to_be_in_viewport()
    assert page.evaluate("window.scrollY > 0")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    cards = gallery.locator("article")
    expect(cards).to_have_count(3)
    for card in cards.all():
        for label in ("Wheels", "Suspension", "Engine", "Performance"):
            expect(card.locator("dt", has_text=label)).to_have_count(1)
        expect(card.get_by_text("Sample build /", exact=False)).to_be_visible()
        credit = card.locator("figcaption a")
        assert credit.get_attribute("href").startswith("https://unsplash.com/photos/")
        photo = card.locator("img")
        photo.scroll_into_view_if_needed()
        expect(photo).to_be_visible()
        expect(photo).to_have_attribute("alt", re.compile(r".+"))
        page.wait_for_function(
            "image => image.complete && image.naturalWidth > 0",
            arg=photo.element_handle(),
        )
    assert page.request.get(server.url + "/signup").status == (
        200 if LEVEL >= 2 else 404
    )
    assert page.request.get(server.url + "/upload").status == 404


@pytest.mark.parametrize("width", [1440, 390])
def test_separate_showcase_page_navigation(page, server, width):
    """Real links lead to each page and car without replacing the home anchor."""
    if LEVEL < 1:
        pytest.skip("Static showcase belongs to APP-001")
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(server.url)
    nav = page.get_by_role("navigation", name="Main navigation", exact=True)
    for name, path in (("Home", "/"), ("Car Builds", "/builds"), ("About", "/about")):
        expect(nav.get_by_role("link", name=name, exact=True)).to_have_attribute(
            "href", path
        )
    page.get_by_role("link", name="View All Builds", exact=True).first.click()
    expect(page).to_have_url(server.url + "/builds")
    expect(page.get_by_role("heading", level=1)).to_have_text("Car builds.")
    for slug, model in (
        ("skyline", "Nissan Skyline R34"),
        ("miata", "Mazda MX-5 Miata"),
        ("bmw", "BMW M3 G80"),
    ):
        card = page.locator(
            "article", has=page.get_by_role("heading", name=model, exact=True)
        )
        expect(
            card.get_by_role("link", name="Explore " + model, exact=True)
        ).to_have_attribute("href", "/builds/" + slug)
        card.get_by_role("link", name="View Details for " + model, exact=True).focus()
        page.keyboard.press("Enter")
        expect(page).to_have_url(server.url + "/builds/" + slug)
        expect(page.get_by_role("heading", level=1)).to_have_text(model)
        expect(
            page.get_by_role("heading", name="Example specifications", exact=True)
        ).to_be_visible()
        for label in ("Wheels", "Suspension", "Engine", "Performance"):
            expect(page.locator(".mod-panel dt", has_text=label)).to_be_visible()
        photo = page.locator(".detail-photo")
        page.wait_for_function(
            "image => image.complete && image.naturalWidth > 0",
            arg=photo.element_handle(),
        )
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.request.get(server.url + "/builds/" + slug).status == 200
        page.get_by_role("link", name="Back to Car Builds", exact=True).click()
        expect(page).to_have_url(server.url + "/builds")
    nav.get_by_role("link", name="About", exact=True).click()
    expect(page).to_have_url(server.url + "/about")
    expect(page.get_by_role("heading", level=1)).to_have_text(
        "A place for the details."
    )
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    nav.get_by_role("link", name="Home", exact=True).click()
    expect(page).to_have_url(server.url + "/")
    page.get_by_role("link", name="Next Step", exact=True).click()
    expect(page).to_have_url(server.url + "/#builds")
    expect(page.locator("#builds")).to_be_focused()
    assert page.request.get(server.url + "/builds/unknown").status == 404


@pytest.mark.parametrize("width", [1440, 390])
def test_branded_account_layout_and_keyboard_flow(page, server, width):
    """Member pages stay responsive and usable through keyboard form submission."""
    if LEVEL < 2:
        pytest.skip("Account UI belongs to APP-002")
    page.set_viewport_size({"width": width, "height": 900})
    username = "layout_" + uuid.uuid4().hex[:10]
    page.goto(server.url + "/dashboard")
    expect(page).to_have_url(server.url + "/login")
    page.get_by_role("link", name="Sign up", exact=True).click()
    page.get_by_label("Username", exact=True).fill(username)
    page.get_by_label("Password", exact=True).fill("a disposable layout passphrase")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.get_by_role("button", name="Create account", exact=True).focus()
    page.keyboard.press("Enter")
    expect(page.get_by_role("status")).to_have_text(
        "Account created. Log in to enter your member space."
    )
    page.get_by_label("Username", exact=True).fill(username)
    page.get_by_label("Password", exact=True).fill("a disposable layout passphrase")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.get_by_role("button", name="Log in", exact=True).focus()
    page.keyboard.press("Enter")
    expect(
        page.get_by_role("heading", name="Your member space", exact=True)
    ).to_be_visible()
    expect(page.locator(".account-details")).to_contain_text(username)
    expect(page.locator(".account-details")).to_contain_text("member")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    for name in ("Home", "Car Builds", "About"):
        expect(
            page.get_by_role("navigation", name="Main navigation").get_by_role(
                "link", name=name, exact=True
            )
        ).to_be_visible()
    page.get_by_role("button", name="Log out", exact=True).focus()
    page.keyboard.press("Enter")
    expect(page.get_by_role("status")).to_have_text(
        "You are logged out. Log in again to access your dashboard."
    )
    page.goto(server.url + "/dashboard")
    expect(page).to_have_url(server.url + "/login")


@pytest.mark.parametrize("width", [1440, 390])
def test_admin_page_cli_changes_and_existing_session(page, server, width):
    """A live browser session follows trusted CLI role changes on each request."""
    if LEVEL < 3:
        pytest.skip("Admin boundary belongs to APP-003")
    page.set_viewport_size({"width": width, "height": 900})
    response = page.goto(server.url + "/admin")
    expect(page).to_have_url(server.url + "/login")
    assert page.request.get(server.url + "/api/admin").status == 401
    username = "roles_" + uuid.uuid4().hex[:10]
    page.goto(server.url + "/signup")
    page.get_by_label("Username", exact=True).fill(username)
    page.get_by_label("Password", exact=True).fill(
        "a disposable role browser passphrase"
    )
    page.get_by_role("button", name="Create account", exact=True).click()
    page.get_by_label("Username", exact=True).fill(username)
    page.get_by_label("Password", exact=True).fill(
        "a disposable role browser passphrase"
    )
    page.get_by_role("button", name="Log in", exact=True).click()
    original_cookie = next(
        cookie["value"]
        for cookie in page.context.cookies()
        if cookie["name"] == "studio-session"
    )
    response = page.goto(server.url + "/admin")
    assert response.status == 403
    expect(
        page.get_by_role("heading", name="Admin access required", exact=True)
    ).to_be_visible()
    expect(
        page.get_by_role("navigation", name="Main navigation").get_by_role(
            "link", name="Admin", exact=True
        )
    ).to_have_count(0)
    for role, expected in (("admin", 200), ("member", 403)):
        subprocess.run(
            [sys.executable, "studio.py", "user", "role", username, "--role", role],
            cwd=ROOT,
            env=server.environment,
            check=True,
            capture_output=True,
            text=True,
        )
        response = page.goto(server.url + "/admin")
        assert response.status == expected
        assert page.request.get(server.url + "/api/admin").status == expected
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        current_cookie = next(
            cookie["value"]
            for cookie in page.context.cookies()
            if cookie["name"] == "studio-session"
        )
        assert current_cookie == original_cookie
        if role == "admin":
            expect(
                page.get_by_role("heading", name="Administration", exact=True)
            ).to_be_visible()
            expect(
                page.get_by_role("navigation", name="Main navigation").get_by_role(
                    "link", name="Admin", exact=True
                )
            ).to_be_visible()
        else:
            expect(
                page.get_by_role("heading", name="Admin access required", exact=True)
            ).to_be_visible()
    page.get_by_role("link", name="Your dashboard", exact=True).click()
    expect(
        page.get_by_role("heading", name="Your member space", exact=True)
    ).to_be_visible()
    expect(page.locator(".account-details")).to_contain_text("member")


@pytest.mark.parametrize("width", [1440, 390, 320])
def test_review2_public_portfolio_keyboard_and_layout(page, server, width):
    """Additive portfolio links work without an account at narrow widths."""
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(server.url + "/portfolio")
    expect(page.get_by_role("heading", name="Kushal Patel", exact=True)).to_be_visible()
    section_nav = page.get_by_role("navigation", name="On this page")
    expect(page.get_by_role("navigation", name="Main navigation")).to_be_visible()
    expect(section_nav).to_be_visible()
    group = page.locator("article").filter(
        has=page.get_by_role("heading", name="Group Content System", exact=True)
    )
    expect(group).to_contain_text("public reader and editorial workflow")
    expect(group.get_by_role("link", name="Open group demo")).to_have_attribute(
        "href", "https://physics.192.81.212.73.sslip.io/"
    )
    expect(
        group.get_by_role("link", name="Read the published guide")
    ).to_have_attribute("href", "https://physics.192.81.212.73.sslip.io/guides/8")
    for label in ("pytest checks", "Playwright checks", "GitHub CI"):
        expect(page.get_by_role("link", name=label, exact=True)).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    section_nav.get_by_role("link", name="Projects", exact=True).focus()
    page.keyboard.press("Enter")
    assert page.url.endswith("#projects")
    page.get_by_role("link", name="Read RAG case study", exact=True).focus()
    page.keyboard.press("Enter")
    expect(page.get_by_role("heading", name="Evidence before answers.")).to_be_visible()
    page.get_by_role("link", name="Open the assistant", exact=True).click()
    expect(
        page.get_by_role("heading", name="Knowledge Assistant", exact=True)
    ).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.get_by_label("Your question").fill("Where does View Details take me?")
    page.get_by_role("button", name="Ask the assistant", exact=True).click()
    expect(page.locator("#rag-answer")).to_have_text(
        "Insufficient evidence in the approved corpus."
    )
    expect(
        page.get_by_role("button", name="Ask the assistant", exact=True)
    ).to_be_enabled()


@pytest.mark.parametrize("width", [1440, 390, 320])
def test_final_products_demo_navigation(page, server, width):
    """Reach both public articles and their key evidence with the keyboard."""
    page.set_viewport_size({"width": width, "height": 900})
    assert page.goto(server.url + "/portfolio").status == 200

    navigation = page.get_by_role("navigation", name="On this page")
    entry = navigation.get_by_role("link", name="Final Products", exact=True)
    entry.focus()
    page.keyboard.press("Enter")
    expect(page).to_have_url(server.url + "/portfolio#final-products")

    projects = page.get_by_role("region", name="Individual Final Products")
    expect(projects.get_by_role("heading", level=2)).to_be_in_viewport()
    expect(projects).to_contain_text("AI Application / Product Engineering")
    expect(projects.get_by_role("link", name="GitHub source")).to_have_attribute(
        "href", "https://github.com/kushalpatel71/my-app-studio"
    )
    expect(
        projects.get_by_role("link", name="Peer review · Issue #13")
    ).to_have_attribute(
        "href", "https://github.com/kushalpatel71/my-app-studio/issues/13"
    )
    for number in (14, 15, 16):
        expect(projects.get_by_role("link", name=f"PR #{number}")).to_have_attribute(
            "href", f"https://github.com/kushalpatel71/my-app-studio/pull/{number}"
        )

    portfolio_link = projects.get_by_role("link", name="Portfolio + Career Research")
    portfolio_link.focus()
    page.keyboard.press("Enter")
    expect(page).to_have_url(server.url + "/portfolio/projects/portfolio")
    expect(page.get_by_role("heading", level=1)).to_have_text(
        "Portfolio + Career Research"
    )
    for label, url in (
        (
            "Original GovWell posting",
            "https://jobs.ashbyhq.com/GovWell/7c4cff34-bd8d-41d7-a54b-8f9ee0d96ac3/",
        ),
        (
            "Original Palantir posting",
            "https://jobs.lever.co/palantir/2e6b0ac8-83e9-4be5-a3aa-cf319f751728",
        ),
        (
            "Read the published free-fall guide",
            "https://physics.192.81.212.73.sslip.io/guides/8",
        ),
        (
            "Portfolio peer retry",
            "https://github.com/kushalpatel71/my-app-studio/blob/536912545fc7b5c9826567c8b5dbf422235cc163/docs/review1/README.md#portfolio-peer-walkthrough-and-evidence",
        ),
    ):
        expect(page.get_by_role("link", name=label, exact=True)).to_have_attribute(
            "href", url
        )

    back = page.get_by_role("link", name="Back to portfolio", exact=True)
    back.focus()
    page.keyboard.press("Enter")
    expect(page).to_have_url(server.url + "/portfolio")

    rag_link = projects.get_by_role("link", name="RAG App + Technical Research")
    rag_link.focus()
    page.keyboard.press("Enter")
    expect(page).to_have_url(server.url + "/portfolio/projects/rag")
    expect(page.get_by_role("heading", name="Two classroom questions")).to_be_visible()
    for label, passage in (
        ("Open Site navigation · passage 2", "CBP-S01-v1-40f3df8f794e-2"),
        (
            "Open Assistant scope and provenance · passage 3",
            "CBP-S05-v1-9a017135492c-3",
        ),
    ):
        expect(page.get_by_role("link", name=label, exact=True)).to_have_attribute(
            "href", f"https://carbuilders.192.81.212.73.sslip.io/rag/sources/{passage}"
        )
    expect(page.get_by_role("link", name="Final peer evidence")).to_have_attribute(
        "href",
        "https://github.com/kushalpatel71/my-app-studio/blob/536912545fc7b5c9826567c8b5dbf422235cc163/docs/review1/README.md#final-rag-peer-follow-up",
    )

    assistant = page.get_by_role("link", name="Open the assistant", exact=True)
    assistant.focus()
    page.keyboard.press("Enter")
    expect(page).to_have_url(server.url + "/rag")
    expect(
        page.get_by_role("heading", name="Knowledge Assistant", exact=True)
    ).to_be_visible()


def test_review2_chat_error_state(page, server):
    """UI-only failed-network fixture; not a provider or RAG success claim."""
    page.goto(server.url + "/rag")
    page.route("**/api/rag/ask", lambda route: route.abort())
    page.get_by_label("Your question").fill("Where are the builds?")
    page.get_by_role("button", name="Ask the assistant", exact=True).click()
    expect(page.locator("#rag-status")).to_have_text(
        "Connection failed. Please try again later."
    )
    expect(
        page.get_by_role("button", name="Ask the assistant", exact=True)
    ).to_be_enabled()


@pytest.mark.parametrize("width", [1440, 390, 320])
def test_review4_retrieved_passages_on_provider_error(page, server, width):
    """Drive Chromium with the public error shape and inspect keyboard discovery."""
    passage_id = "CBP-S01-v1-40f3df8f794e-2"
    source_url = f"/rag/sources/{passage_id}"
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(server.url + "/rag")
    page.route(
        "**/api/rag/ask",
        lambda route: route.fulfill(
            status=503,
            json={
                "generation": "unavailable",
                "detail": "Generation failed: provider rejected the request. Please try again later.",
                "error_code": "provider-http",
                "trace": [
                    {
                        "id": passage_id,
                        "title": "Site navigation",
                        "url": source_url,
                        "metric": "cosine",
                        "score": 0.50502,
                    }
                ],
            },
        ),
    )
    question = page.get_by_label("Your question")
    expect(question).to_have_accessible_description(
        "Ask a question to search the approved guides. If the answer service is unavailable, the app will say so."
    )
    expect(page.get_by_text("sent to Google Gemini", exact=False)).to_be_visible()
    expect(
        page.get_by_text("Questions are not saved by this app.", exact=False)
    ).to_be_visible()
    expect(page.get_by_role("button", name="Import approved documents")).to_have_count(
        0
    )
    question.fill(
        "What happens when someone clicks View Details on a sample car build?"
    )
    page.keyboard.press("Tab")
    ask = page.get_by_role("button", name="Ask the assistant")
    expect(ask).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator("#rag-status")).to_have_text(
        "Generation failed: provider rejected the request. Please try again later. "
        "Reference: provider-http. Retrieved passages are still available."
    )
    expect(ask).to_be_focused()
    expect(ask).to_be_enabled()
    expect(page.locator("#rag-result")).to_be_hidden()
    panel = page.locator("#retrieved-panel")
    summary = panel.locator("summary", has_text="View retrieved passages")
    page.keyboard.press("Tab")
    expect(summary).to_be_focused()
    expect(summary).to_have_css("outline-style", "solid")
    assert summary.bounding_box()["height"] >= 44
    page.keyboard.press("Enter")
    link = panel.get_by_role("link", name="Site navigation · passage 2", exact=True)
    page.keyboard.press("Tab")
    expect(link).to_be_focused()
    expect(link).to_have_attribute("href", source_url)
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    trace = page.locator("#trace-panel")
    page.keyboard.press("Tab")
    expect(trace.locator("summary")).to_be_focused()
    page.keyboard.press("Enter")
    expect(trace.get_by_role("link")).to_have_text(f"{passage_id} · cosine 0.50502")


def test_review4_abstention_explains_scope_and_clears_previous_result(page, server):
    """A related scope passage is discoverable without becoming an answer citation."""
    scope_id = "CBP-S05-v1-9a017135492c-3"
    scope_url = f"/rag/sources/{scope_id}"
    matching_trace = [
        {
            "id": "CBP-S01-v1-40f3df8f794e-2",
            "title": "Site navigation",
            "url": "/rag/sources/CBP-S01-v1-40f3df8f794e-2",
            "source_id": "CBP-S01",
            "metric": "cosine",
            "score": 0.4802,
        },
        {
            "id": scope_id,
            "title": "Assistant scope and provenance",
            "url": scope_url,
            "source_id": "CBP-S05",
            "metric": "cosine",
            "score": 0.46964,
        },
    ]
    replies = iter(
        [
            {
                "generation": "gemini",
                "trace": matching_trace,
                "horsepower_scope_passage_id": scope_id,
            },
            {"generation": "gemini", "trace": matching_trace},
            {
                "generation": "gemini",
                "trace": [matching_trace[0], dict(matching_trace[1], score=0.25)],
                "horsepower_scope_passage_id": scope_id,
            },
            {
                "generation": "not-called",
                "trace": [dict(matching_trace[1], score=0.25)],
            },
            {"generation": "not-called", "trace": []},
        ]
    )
    page.goto(server.url + "/rag")
    page.route(
        "**/api/rag/ask",
        lambda route: route.fulfill(
            json=dict(
                next(replies),
                answer="Insufficient evidence in the approved corpus.",
                citations=[],
                insufficient=True,
            ),
        ),
    )
    question = page.get_by_label("Your question")
    ask = page.get_by_role("button", name="Ask the assistant")
    panel = page.locator("#retrieved-panel")
    gap = page.locator("#rag-evidence-gap")
    question.fill(
        "What is the verified measured horsepower of the Skyline sample build?"
    )
    ask.click()
    expect(gap).to_have_text(
        "The approved guides do not establish a verified horsepower figure. "
        "Modification categories alone cannot verify one."
    )
    expect(page.get_by_role("heading", name="Evidence gap")).to_be_visible()
    expect(page.get_by_role("heading", name="Supporting sources")).to_be_hidden()
    expect(panel.get_by_role("link").first).to_have_text(
        "Assistant scope and provenance · passage 3"
    )
    expect(panel.get_by_role("link").first).to_have_attribute("href", scope_url)
    page.locator("#trace-panel summary").click()
    expect(page.locator("#rag-trace a").first).to_contain_text("CBP-S01")

    question.fill("Is there a verified HP figure for this build?")
    ask.click()
    expect(gap).to_have_text(
        "The passages available for answering do not establish the requested fact."
    )
    expect(panel).to_be_visible()
    expect(panel).not_to_have_attribute("open", "")
    expect(
        panel.get_by_role("link", name="Assistant scope", exact=False)
    ).to_have_count(0)

    ask.click()
    expect(gap).to_have_text(
        "The passages available for answering do not establish the requested fact."
    )
    expect(panel).not_to_have_attribute("open", "")

    ask.click()
    expect(gap).to_have_text(
        "The search found no passage that met the threshold for answering."
    )
    expect(panel).to_be_hidden()
    expect(page.locator("#trace-panel")).to_be_visible()

    ask.click()
    expect(gap).to_have_text(
        "The search returned no passages from the approved guides."
    )
    expect(panel).to_be_hidden()
    expect(page.locator("#trace-panel")).to_be_hidden()


@pytest.mark.parametrize("width", [1440, 390])
def test_review4_versioned_script_bypasses_warm_cache(page, server, tmp_path, width):
    """Keep the old cache warm while loading the app's deployed HTML and new script."""
    html = page.request.get(server.url + "/rag")
    script = page.request.get(server.url + "/static/rag.js")
    assert html.ok and script.ok
    versioned_path = f"/static/rag.js?v={hashlib.sha256(script.body()).hexdigest()}"
    assert f'src="{versioned_path}"' in html.text()

    web = tmp_path / "site"
    static = web / "static"
    static.mkdir(parents=True)
    asset = static / "rag.js"
    asset.write_text("document.body.dataset.script = 'old';", encoding="utf-8")
    for filename in ("cache-prime.html", "cache-probe.html"):
        (web / filename).write_text(
            '<!doctype html><body><script src="/static/rag.js"></script></body>',
            encoding="utf-8",
        )
    (web / "rag.html").write_bytes(html.body())
    for filename in ("brand.css", "static/site.css", "static/logo.svg"):
        source = page.request.get(f"{server.url}/{filename}")
        assert source.ok
        (web / filename).write_bytes(source.body())

    navigation = {
        "id": "CBP-S01-v1-40f3df8f794e-2",
        "title": "Site navigation",
        "url": "/rag/sources/CBP-S01-v1-40f3df8f794e-2",
        "metric": "cosine",
        "score": 0.48,
    }
    scope = {
        "id": "CBP-S05-v1-9a017135492c-3",
        "title": "Assistant scope and provenance",
        "url": "/rag/sources/CBP-S05-v1-9a017135492c-3",
        "metric": "cosine",
        "score": 0.47,
    }
    answers = iter(
        [
            (
                503,
                {
                    "detail": "Generation failed: provider rejected the request.",
                    "error_code": "provider-http",
                    "generation": "unavailable",
                    "trace": [navigation],
                },
            ),
            (
                200,
                {
                    "answer": "Insufficient evidence in the approved corpus.",
                    "insufficient": True,
                    "citations": [],
                    "generation": "gemini",
                    "horsepower_scope_passage_id": scope["id"],
                    "trace": [navigation, scope],
                },
            ),
            (
                200,
                {
                    "answer": "View Details opens an individual sample build detail page.",
                    "insufficient": False,
                    "citations": [navigation],
                    "generation": "gemini",
                    "trace": [navigation],
                },
            ),
        ]
    )

    class CachedScriptHandler(SimpleHTTPRequestHandler):
        """Serve real app assets and simulate responses without disabling HTTP caching."""

        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(web), **kwargs)

        def end_headers(self):
            if self.path == "/static/rag.js":
                self.send_header("Cache-Control", "max-age=3600")
            if self.path == "/rag.html":
                self.send_header(
                    "Content-Security-Policy", html.headers["content-security-policy"]
                )
                self.send_header("Cache-Control", html.headers["cache-control"])
            super().end_headers()

        def do_POST(self):
            if self.path != "/api/rag/ask":
                self.send_error(404)
                return
            self.rfile.read(int(self.headers["Content-Length"]))
            status, response = next(answers)
            payload = json.dumps(response).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *_):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), CachedScriptHandler) as cache_server:
        thread = Thread(target=cache_server.serve_forever, daemon=True)
        thread.start()
        try:
            origin = f"http://127.0.0.1:{cache_server.server_port}"
            page.set_viewport_size({"width": width, "height": 900})
            page.goto(origin + "/cache-prime.html")
            expect(page.locator("body")).to_have_attribute("data-script", "old")
            asset.write_bytes(script.body())
            page.goto(origin + "/cache-probe.html")
            expect(page.locator("body")).to_have_attribute("data-script", "old")

            with page.expect_response(origin + versioned_path) as fresh_script:
                page.goto(origin + "/rag.html")
            assert fresh_script.value.status == 200
            assert fresh_script.value.body() == script.body()

            question = page.get_by_label("Your question")
            ask = page.get_by_role("button", name="Ask the assistant")
            question.fill(
                "What happens when someone clicks View Details on a sample car build?"
            )
            ask.click()
            panel = page.locator("#retrieved-panel")
            expect(panel).to_be_visible()
            expect(
                page.get_by_role("heading", name="Supporting sources")
            ).to_be_hidden()
            panel.locator("summary").click()
            expect(
                panel.get_by_role("link", name="Site navigation · passage 2")
            ).to_have_attribute("href", navigation["url"])

            question.fill(
                "What is the verified measured horsepower of the Skyline sample build?"
            )
            ask.click()
            expect(page.locator("#rag-evidence-gap")).to_contain_text(
                "do not establish a verified horsepower figure"
            )
            expect(
                panel.get_by_role(
                    "link", name="Assistant scope and provenance · passage 3"
                )
            ).to_have_attribute("href", scope["url"])
            expect(
                page.get_by_role("heading", name="Supporting sources")
            ).to_be_hidden()

            question.fill(
                "What happens when someone clicks View Details on a sample car build?"
            )
            ask.click()
            expect(page.locator("#rag-answer")).to_have_text(
                "View Details opens an individual sample build detail page."
            )
            expect(page.locator("#rag-support").get_by_role("link")).to_have_attribute(
                "href", navigation["url"]
            )
            expect(panel).to_be_hidden()
            assert page.evaluate(
                "document.documentElement.scrollWidth <= window.innerWidth"
            )
        finally:
            cache_server.shutdown()
            thread.join(timeout=5)


def test_review4_source_links_and_answer_render_as_plain_text(page, server):
    """Keep text literal and allow links only to their indexed source routes."""
    passage_id = "CBP-S01-v1-40f3df8f794e-2"
    source_url = f"/rag/sources/{passage_id}"
    source = {"id": passage_id, "title": "<em>Site navigation</em>", "url": source_url}
    unsafe = {"id": passage_id, "title": "External title", "url": "javascript:"}
    page.goto(server.url + "/rag")
    page.route(
        "**/api/rag/ask",
        lambda route: route.fulfill(
            json={
                "generation": "gemini",
                "answer": "<em>View Details opens a sample build.</em>",
                "insufficient": False,
                "trace": [dict(source, metric="cosine", score=0.50502), unsafe],
                "citations": [source, unsafe],
            },
        ),
    )
    page.get_by_label("Your question").fill("Where does View Details take me?")
    page.get_by_role("button", name="Ask the assistant").click()
    answer = page.locator("#rag-answer")
    expect(answer).to_have_text("<em>View Details opens a sample build.</em>")
    expect(page.get_by_role("heading", name="Supporting sources")).to_be_visible()
    links = page.locator("#rag-citations a")
    expect(links).to_have_count(1)
    expect(links).to_have_text(f"<em>Site navigation</em> · {passage_id}")
    expect(links).to_have_attribute("href", source_url)
    expect(page.locator("#rag-result em")).to_have_count(0)
    expect(page.locator("#rag-trace a")).to_have_count(1)
    expect(page.locator("#retrieved-panel")).to_be_hidden()


@pytest.mark.parametrize("width", [1440, 768, 390, 320])
def test_review3_accessibility_and_links(page, server, width):
    """Keyboard, headings, contrast samples and real links across four widths."""
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on(
        "console",
        lambda message: (
            errors.append(message.text) if message.type == "error" else None
        ),
    )
    page.set_viewport_size({"width": width, "height": 900})
    for path in [
        "/portfolio",
        "/portfolio/projects/portfolio",
        "/portfolio/projects/rag",
        "/rag",
    ]:
        assert page.goto(server.url + path).status == 200
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.locator("main h1").count() == 1
        levels = page.locator("main h1,main h2,main h3").evaluate_all(
            "els => els.map(e => Number(e.tagName[1]))"
        )
        assert all(b <= a + 1 for a, b in zip(levels, levels[1:]))
        assert page.locator("img:not([alt])").count() == 0
        assert page.locator("img").evaluate_all(
            "els => els.every(e => e.complete && e.naturalWidth > 0)"
        )
        # Sample actual rendered text against its nearest opaque ancestor.
        contrast = page.locator("main p,main h1,main h2,main h3,main a").evaluate_all(
            """els => {
          const rgb = c => (c.match(/[\\d.]+/g)||[]).map(Number);
          const lum = c => { const v=c.slice(0,3).map(x=>{x/=255;return x<=.04045?x/12.92:((x+.055)/1.055)**2.4});return .2126*v[0]+.7152*v[1]+.0722*v[2] };
          return els.filter(e=>e.getClientRects().length).map(e=>{
            let b=e,bg;while(b){bg=rgb(getComputedStyle(b).backgroundColor);if(bg.length===3||bg[3]===1)break;b=b.parentElement}
            if(!b)bg=[255,255,255];
            const s=getComputedStyle(e),fg=rgb(s.color),l1=lum(fg),l2=lum(bg),ratio=(Math.max(l1,l2)+.05)/(Math.min(l1,l2)+.05);
            const large=parseFloat(s.fontSize)>=24||(parseFloat(s.fontSize)>=18.66&&parseInt(s.fontWeight)>=700);
            return {text:e.innerText.slice(0,50),ratio,minimum:large?3:4.5};
          });
        }"""
        )
        assert contrast and all(c["ratio"] >= c["minimum"] for c in contrast), contrast
        if path == "/portfolio":
            # Tab through actual focus order, not programmatic focus alone.
            page.goto(server.url + path)
            focus_count = page.locator("a:visible,button:visible").count()
            for _ in range(focus_count):
                page.keyboard.press("Tab")
                state = page.evaluate(
                    """() => { const e=document.activeElement,s=getComputedStyle(e); return {tag:e.tagName,outline:s.outlineStyle,width:parseFloat(s.outlineWidth)} }"""
                )
                assert state["tag"] in ["A", "BUTTON"]
                assert state["outline"] != "none" and state["width"] >= 2, state
            for link in page.locator("main a[href^='#']").all():
                assert page.locator(link.get_attribute("href")).count() == 1
            paths = set(
                page.locator("a[href^='/']").evaluate_all(
                    "els=>els.map(e=>e.getAttribute('href'))"
                )
            )
            assert all(
                page.request.get(server.url + url).status == 200 for url in paths
            )
        if path == "/rag":
            expect(page.get_by_label("Your question")).to_have_attribute(
                "maxlength", "1000"
            )
            assert (
                page.get_by_role("button", name="Ask the assistant").bounding_box()[
                    "height"
                ]
                >= 44
            )
        evidence = os.getenv("RAG_BROWSER_EVIDENCE_DIR")
        if evidence:
            target = Path(evidence)
            target.mkdir(parents=True, exist_ok=True)
            page.screenshot(
                path=str(target / f"{path.strip('/').replace('/','-')}-{width}.png"),
                full_page=True,
            )
    assert errors == []


@pytest.mark.parametrize("width", [1440, 768, 390, 320])
def test_group_article_navigation_and_evidence(page, server, width):
    """All three articles stay discoverable; the new article is usable narrowly."""
    page.set_viewport_size({"width": width, "height": 900})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    assert page.goto(server.url + "/portfolio").status == 200
    final = page.get_by_role("region", name="Individual Final Products")
    for title in [
        "Portfolio + Career Research",
        "RAG App + Technical Research",
        "Group Content System — Physics Study Guide",
    ]:
        expect(final.get_by_role("link", name=title, exact=True)).to_be_visible()
    link = final.get_by_role("link", name="Read group case study", exact=True)
    link.focus()
    page.keyboard.press("Enter")
    expect(page).to_have_url(server.url + "/portfolio/projects/group-content-system")
    expect(page.get_by_role("heading", level=1)).to_have_text(
        "Physics Study-Guide Content System — Evidence-First Learning"
    )
    assert page.locator("main h2").count() == 11
    assert page.locator(".source-flow li").count() == 8
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    image = page.locator(".case-screenshot img")
    image.scroll_into_view_if_needed()
    expect(image).to_be_visible()
    expect(image).to_have_js_property("naturalWidth", 1280)
    expect(image).to_have_js_property("complete", True)
    assert (
        page.get_by_role("region", name="Recorded group checks table")
        .get_by_role("columnheader")
        .count()
        == 3
    )
    nav = page.get_by_role("navigation", name="In this case study")
    nav.get_by_role("link", name="Worked example").focus()
    page.keyboard.press("Enter")
    expect(page).to_have_url(re.compile(r"#output$"))
    expect(
        page.get_by_role("heading", name="2. A useful output: two seconds of free fall")
    ).to_be_in_viewport()
    expect(
        page.get_by_role("link", name="Read a published study guide", exact=True)
    ).to_have_attribute("href", "https://physics.192.81.212.73.sslip.io/guides/8")
    assert page.locator("main a[href*='/issues/17']").count() == 1
    assert errors == []
    if width in [1440, 390]:
        directory = ROOT / "test-results"
        directory.mkdir(exist_ok=True)
        page.screenshot(path=str(directory / f"group-case-output-{width}.png"))
        page.goto(server.url + "/portfolio/projects/group-content-system")
        page.screenshot(path=str(directory / f"group-case-header-{width}.png"))
    page.get_by_role("link", name="← Back to portfolio", exact=True).click()
    expect(page).to_have_url(server.url + "/portfolio")


def test_group_article_without_javascript(browser, server):
    """The individual article itself is ordinary public HTML, not a JS shell."""
    context = browser.new_context(
        java_script_enabled=False, viewport={"width": 390, "height": 844}
    )
    try:
        page = context.new_page()
        assert (
            page.goto(server.url + "/portfolio/projects/group-content-system").status
            == 200
        )
        expect(page.get_by_role("heading", level=1)).to_be_visible()
        nav = page.get_by_role("navigation", name="In this case study")
        nav.get_by_role("link", name="Source trail").click()
        expect(page).to_have_url(re.compile(r"#provenance$"))
        expect(
            page.get_by_role(
                "heading", name="3. Follow one source to the finished guide"
            )
        ).to_be_in_viewport()
        expect(
            page.get_by_role("link", name="Inspect the internal source", exact=True)
        ).to_have_attribute(
            "href", "https://physics.192.81.212.73.sslip.io/sources/NASA-FREEFALL-01"
        )
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    finally:
        context.close()
