"""The files of the web interface, which the API server gives to everybody."""
import re

import pytest
from platform_api.db.models import Repository
from platform_api.settings import load_settings

INDEX = '<!doctype html><div id="root"></div><script type="module" src="/assets/index-abc.js"></script>'
SCRIPT = "document.title = 'Review platform'"
NO_SESSION = {"error": {"text": "Sign in first", "field": None}}
NOT_FOUND = {"error": {"text": "Not Found", "field": None}}
POLICY = "default-src 'self'; frame-ancestors 'none'"
PAGES = ["/", "/queue", "/reviews", "/reviews/7", "/pull-requests", "/repositories/owner/name", "/subscription", "/log",
         "/settings", "/accounts", "/sign-in", "/guide", "/guide/findings", "/missing", "/apiary",
         "/reviews/7?from=2026-01-01"]


@pytest.fixture
def files(environment, tmp_path):
    """The folder with the built files. The server of the test gives them out."""
    folder = tmp_path / "web"
    (folder / "assets").mkdir(parents=True)
    (folder / "index.html").write_text(INDEX)
    (folder / "assets" / "index-abc.js").write_text(SCRIPT)
    (tmp_path / "private.txt").write_text("private")
    environment["WEB_FILES"] = str(folder)
    return folder


@pytest.fixture
def visitor(files, browser):
    """Somebody without a session."""
    return browser()


# @scenario user-access :: Interface without a session
@pytest.mark.parametrize("path", PAGES)
def test_everybody_gets_the_interface(visitor, add_account, session, clock, path):
    add_account("anna")
    session.add(Repository(name="owner/name", installed_at=clock()))
    session.commit()
    answer = visitor.get(path)
    assert (answer.status_code, answer.text) == (200, INDEX)  # the file alone: no repository, no review and no login
    assert answer.headers["content-type"] == "text/html; charset=utf-8"
    assert answer.headers["cache-control"] == "no-cache"
    assert answer.headers["content-security-policy"] == POLICY
    assert "set-cookie" not in answer.headers


# @scenario user-access :: Unknown address of the API
@pytest.mark.parametrize("path", [
    "/api/missing", "/api/v1/missing", "/api/", "/api", "/api%2Fv1/queue", "/api%2fmissing", "/%61pi/v1/queue",
    "/api/v1%2Fqueue", "/webhooks/missing", "/webhooks%2Fmissing"])
@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_an_address_of_the_api_is_never_the_interface(visitor, method, path):
    answer = visitor.request(method, path)
    assert answer.status_code == 401
    assert "content-security-policy" not in answer.headers
    if method == "GET":
        assert answer.json() == NO_SESSION


def test_a_team_lead_gets_no_interface_for_an_unknown_address_of_the_api(files, client):
    for path in ("/api/v1/missing", "/api", "/webhooks/missing", "/health/missing"):
        answer = client.get(path)
        assert (answer.status_code, answer.json()) == (404, NOT_FOUND), path


def test_the_health_check_is_not_the_interface(visitor):
    assert visitor.get("/health").json().keys() == {"database", "queue", "worker"}


def test_the_built_files_stay_in_the_browser(visitor):
    answer = visitor.get("/assets/index-abc.js")
    assert (answer.status_code, answer.text) == (200, SCRIPT)
    assert re.match("(text|application)/javascript", answer.headers["content-type"])
    assert answer.headers["cache-control"] == "public, max-age=31536000, immutable"
    assert answer.headers["content-security-policy"] == POLICY


# @scenario developer-guide :: Chapter of a film
def test_a_browser_gets_a_part_of_a_film(visitor, files):
    """Without this a browser cannot go to a chapter of a film."""
    (files / "assets" / "film-abc.mp4").write_bytes(bytes(range(200)))
    answer = visitor.get("/assets/film-abc.mp4", headers={"Range": "bytes=100-149"})
    assert (answer.status_code, answer.content) == (206, bytes(range(100, 150)))
    assert answer.headers["content-range"] == "bytes 100-149/200"
    assert answer.headers["content-type"] == "video/mp4"


@pytest.mark.parametrize("path", ["/", "/assets/index-abc.js"])
def test_head_gives_only_the_headers(visitor, path):
    whole, head = visitor.get(path), visitor.head(path)
    assert (head.status_code, head.content) == (200, b"")
    assert head.headers["content-length"] == whole.headers["content-length"]


@pytest.mark.parametrize("path", [
    "/assets/old-build.js", "/assets/", "/assets/%2e%2e/index.html", "/assets/%2e%2e/%2e%2e/private.txt",
    "/assets/..%2f..%2fprivate.txt", "/assets/%2Fetc/passwd", "/assets/%00", "/assets/" + "a" * 5000])
def test_there_is_nothing_else_under_assets(visitor, path):
    """An old page asks for files of an older build: the page in their place would stay in the cache for a year."""
    answer = visitor.get(path)
    assert (answer.status_code, answer.json()) == (404, NOT_FOUND)
    assert "cache-control" not in answer.headers


def test_a_link_out_of_the_folder_is_not_followed(visitor, files):
    (files / "assets" / "link.txt").symlink_to(files.parent / "private.txt")
    assert visitor.get("/assets/link.txt").status_code == 404


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
def test_only_reading_is_open(visitor, method):
    for path in ("/", "/queue", "/assets/index-abc.js"):
        answer = visitor.request(method, path)
        assert (answer.status_code, answer.json()) == (401, NO_SESSION), path


def test_without_the_files_the_server_works_and_has_no_pages(browser, client):
    for path in ("/", "/queue", "/assets/index-abc.js"):
        answer = browser().get(path)
        assert (answer.status_code, answer.json()) == (404, NOT_FOUND), path
    assert client.get("/api/v1/accounts").status_code == 200


def test_the_folder_of_the_build_is_used_without_a_setting(required_environment):
    folder = load_settings(required_environment).web_files
    assert folder.parts[-3:] == ("apps", "web", "dist")
    assert (folder.parent / "package.json").is_file()
