"""Public final-article contract; no network, production data or provider calls."""

from html.parser import HTMLParser
from pathlib import Path
import hashlib
import struct

import pytest


class Article(HTMLParser):
    """Collect semantic evidence without adding a parsing dependency."""

    def __init__(self):
        super().__init__()
        self.links = []
        self.images = []
        self.ids = []
        self.text = []
        self.headers = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "a":
            self.links.append(attributes.get("href", ""))
        if tag == "img":
            self.images.append(attributes)
        if attributes.get("id"):
            self.ids.append(attributes["id"])
        if tag == "th":
            self.headers.append(attributes.get("scope"))

    def handle_data(self, data):
        self.text.append(data)


def test_group_article_anonymous_content_and_provenance(client):
    response = client.get("/portfolio/projects/group-content-system")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert "script-src 'self'" in response.headers["content-security-policy"]
    page = Article()
    page.feed(response.text)
    assert all(
        name in page.ids
        for name in [
            "overview",
            "output",
            "provenance",
            "architecture",
            "my-work",
            "team",
            "improvement",
            "checks",
            "verify",
            "limits",
            "demo",
        ]
    )
    assert len(page.ids) == len(set(page.ids))
    content = " ".join(" ".join(page.text).split())
    for claim in [
        "19.6 m/s",
        "19.6 m",
        "NASA-FREEFALL-01-E01",
        "revision 1",
        "kushalpatel71",
        "ssp344",
        "version 4",
        "3/7 to 2/7",
        "no vector embeddings and no runtime LLM generation",
        "not a controlled usability benchmark",
        "root cause unknown",
        "Codex implemented code and executed automated checks under my direction",
        "archived group-project checks, not new tests",
    ]:
        assert claim in content
    assert "row" in page.headers and "col" in page.headers
    # No private account handoff, DB paths or raw reviewer device record.
    for private in [
        "PRIVATE-amman",
        "private-backups/",
        "physics_editor=",
        "MacBook",
        "APP_SECRET=",
    ]:
        assert private not in response.text


def test_group_article_has_required_original_and_project_links(client):
    page = Article()
    page.feed(client.get("/portfolio/projects/group-content-system").text)
    project = "https://github.com/kushalpatel71/is373-group-content-system"
    live = "https://physics.192.81.212.73.sslip.io"
    for url in [
        live,
        live + "/guides/8",
        live + "/sources",
        live + "/sources/NASA-FREEFALL-01",
        "https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/motion-of-free-falling-object/",
        "https://openstax.org/books/university-physics-volume-1/pages/3-5-free-fall",
        project,
        project + "/blob/main/docs/group-plan.md#improve",
        project + "/blob/main/docs/group-plan.md#build",
        project + "/blob/main/docs/group-plan.md#checked-release",
        project + "/blob/main/docs/improve-demo.md",
        *[project + f"/issues/{number}" for number in [14, 15, 17]],
        *[project + f"/pull/{number}" for number in [16, 18, 19]],
    ]:
        assert url in page.links
    for url in page.links:
        if url.startswith("/"):
            assert client.get(url.split("#")[0]).status_code == 200


@pytest.mark.parametrize("slug", ["portfolio", "rag", "group-content-system"])
def test_three_final_product_articles_remain_public_and_discoverable(client, slug):
    path = "/portfolio/projects/" + slug
    assert client.get(path).status_code == 200
    assert f'href="{path}"' in client.get("/portfolio").text
    if slug == "group-content-system":
        assert "Read group case study" in client.get("/portfolio").text
        assert path in client.get("/portfolio/projects/portfolio").text


def test_group_article_serves_the_real_archived_public_capture(client):
    image = client.get("/static/group-content-system-guide.png")
    assert image.status_code == 200
    assert image.headers["content-type"] == "image/png"
    assert struct.unpack(">II", image.content[16:24]) == (1280, 1924)
    asset = (
        Path(__file__).resolve().parents[1]
        / "app/static/group-content-system-guide.png"
    )
    assert (
        hashlib.sha256(image.content).digest()
        == hashlib.sha256(asset.read_bytes()).digest()
    )
