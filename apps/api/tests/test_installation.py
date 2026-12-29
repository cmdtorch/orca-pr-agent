"""The installed product: its commands as processes, compose.yaml as data, and the containers where Docker is installed."""
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import uuid
from contextlib import suppress
from pathlib import Path

import httpx2 as httpx
import pytest
import sqlalchemy as sa
import yaml
from github_events import GitHub, pull_request_event
from platform_api.db.models import GithubEvent
from platform_api.settings import REQUIRED, load_settings
from test_commands import PASSWORD, empty_environment, port, run, signs_in  # noqa: F401
from worker_support import alive, reviewer, until  # noqa: F401

ROOT = Path(__file__).resolve().parents[3]
COMPOSE_TEXT = (ROOT / "deploy" / "compose.yaml").read_text()
COMPOSE = yaml.safe_load(COMPOSE_TEXT)
SERVICES = COMPOSE["services"]
SETTINGS = set(re.findall(r"\$\{(\w+)", COMPOSE_TEXT))  # what compose.yaml takes from .env
OURS = ("api", "worker", "scheduler")
ALL_WORK = {"database": "ok", "queue": "ok", "worker": "ok"}
PUBLIC_URL = "https://reviews.example.com"


def healthy(client, seconds=120, still_runs=lambda: True):
    """Waits for the first answer 200 of the health check and gives its body."""
    end, last = time.monotonic() + seconds, None
    while time.monotonic() < end:
        assert still_runs(), "a part of the product has ended"
        with suppress(httpx.TransportError):
            last = client.get("/health")
            if last.status_code == 200:
                return last.json()
        time.sleep(0.2)
    pytest.fail(f"The product was not healthy in {seconds} seconds: {last and last.text}")


def local(port):
    """A client that connects to the local port, as the proxy does."""
    return httpx.Client(base_url=f"http://127.0.0.1:{port}", headers={"Origin": PUBLIC_URL}, timeout=30)


class Part:
    """One command of the product as a process."""

    def __init__(self, folder, environment, *arguments):
        self.log = folder / f"{arguments[0]}.log"
        with self.log.open("w") as log:
            self.process = subprocess.Popen([sys.executable, "-m", "platform_api", *arguments], env=environment,
                                            stdout=log, stderr=log, start_new_session=True)

    def says(self, text):
        until(lambda: text in self.log.read_text())

    @property
    def runs(self):
        return self.process.poll() is None

    def stop(self):
        """TERM must be enough. Whatever is left of its process group fails the test."""
        self.process.terminate()
        try:
            self.process.wait(20)
        finally:
            with suppress(ProcessLookupError):
                os.killpg(self.process.pid, signal.SIGKILL)
                pytest.fail(f"Processes of {self.log.stem} were left")


@pytest.fixture
def start_part(tmp_path):
    """`start_part(environment, "api", "--port", "1234")`"""
    parts = []

    def start(environment, *arguments):
        parts.append(Part(tmp_path, environment, *arguments))
        return parts[-1]

    yield start
    for part in parts:
        part.stop()


# One command starts the product


# @scenario installation :: First start
def test_the_first_start(empty_environment, reviewer, start_part, port):
    """The worker and the scheduler start first: the order must not matter."""
    environment = empty_environment | {"REVIEWER_PATH": str(reviewer.path)}
    reviewer.repositories()
    worker, scheduler = start_part(environment, "worker"), start_part(environment, "scheduler")
    for part in (worker, scheduler):
        part.says("Waiting until the API has changed the database")
    api = start_part(environment, "api", "--port", str(port))
    with local(port) as client:
        assert healthy(client, still_runs=lambda: worker.runs and scheduler.runs and api.runs) == ALL_WORK
        scheduler.says("The scheduler is running")
        assert not signs_in(client, "anna", PASSWORD)
        done = run(environment, "create-user", "anna", text=f"{PASSWORD}\n")
        assert (done.returncode, done.stdout) == (0, "The account anna was created\n")
        assert signs_in(client, "anna", PASSWORD)
    assert worker.runs and scheduler.runs and api.runs
    worker.stop()
    assert not [call for call in reviewer.calls("repos") if alive(call["pid"])]


# @scenario installation :: Start of the server machine
def test_every_container_starts_with_the_machine():
    assert {name: service["restart"] for name, service in SERVICES.items()} == dict.fromkeys(
        ["api", "worker", "scheduler", "postgres", "redis"], "unless-stopped")


def test_the_commands_of_the_containers():
    command = ["python", "-m", "platform_api"]
    assert {name: SERVICES[name]["command"] for name in OURS} == {
        "api": [*command, "api", "--host", "0.0.0.0"], "worker": [*command, "worker"],
        "scheduler": [*command, "scheduler"]}
    assert SERVICES["api"]["build"] == SERVICES["worker"]["build"] == SERVICES["scheduler"]["build"]


def test_the_image_builds_the_web_interface_and_holds_only_its_files(required_environment):
    """The last stage has no Node.js: it takes the built folder, to the place where the server looks for it."""
    stages = re.split(r"^FROM ", (ROOT / "deploy" / "Dockerfile").read_text(), flags=re.MULTILINE)[1:]
    web = next(stage for stage in stages if stage.splitlines()[0].endswith(" AS web"))
    assert re.match(r"node:22[\w.-]* AS web\n", web)
    commands = re.findall(r"^(?:WORKDIR|COPY|RUN) .*", web, re.MULTILINE)
    assert commands == [
        "WORKDIR /web", "COPY apps/web/package.json apps/web/package-lock.json ./", "RUN npm ci --ignore-scripts",
        "COPY apps/web ./", "RUN npm run build"]
    last = stages[-1]
    assert [line for line in last.splitlines() if "web" in line and not line.startswith("#")] == [
        "COPY --from=web /web/dist apps/web/dist"]
    assert "WORKDIR /app\n" in last
    assert load_settings(required_environment).web_files == ROOT / "apps" / "web" / "dist"


def test_the_sources_of_the_web_interface_come_into_the_build():
    allowed = {line[1:] for line in (ROOT / ".dockerignore").read_text().splitlines() if line.startswith("!apps/web")}
    assert allowed == {f"apps/web/{name}" for name in (
        "package.json", "package-lock.json", "vite.config.ts", "index.html", "src")}
    assert [name for name in allowed if not (ROOT / name).exists()] == []


# Wrong settings stop the start


# @scenario installation :: Missing required setting
@pytest.mark.parametrize("name", REQUIRED)
def test_docker_compose_names_a_missing_setting(name):
    """`${NAME:?text}` ends `docker compose` with the name and the text when NAME is missing or empty."""
    for service in OURS:
        assert re.fullmatch(rf"\$\{{{name}:\?[^}}]+\}}", SERVICES[service]["environment"][name])


def test_the_example_has_every_setting_and_no_value():
    lines = (ROOT / "deploy" / ".env.example").read_text().splitlines()
    named = {match[1]: match[2] for line in lines if (match := re.fullmatch(r"#? ?([A-Z_]+)=(.*)", line))}
    assert named.keys() == SETTINGS
    assert {name: named[name] for name in REQUIRED} == dict.fromkeys(REQUIRED, "''")


def test_a_password_can_hold_any_character(required_environment):
    password = "p@ss:w/o#rd%41 $HOME \"é\\"
    url = load_settings(required_environment | {"POSTGRES_PASSWORD": password}).database_url
    assert url.get_dialect()().create_connect_args(url)[1]["password"] == password


# The product listens only locally


# @scenario installation :: Request from another machine
def test_only_the_api_has_a_port_and_only_on_the_local_address():
    assert {name: service["ports"] for name, service in SERVICES.items() if "ports" in service} == {
        "api": ["127.0.0.1:${LOCAL_PORT:-8000}:8000"]}
    assert not [name for name, service in SERVICES.items() if "network_mode" in service]


# @scenario installation :: Request through the proxy
def test_an_event_comes_through_the_proxy(environment, settings, session, start_part, port):
    api = start_part(environment, "api", "--port", str(port))
    api.says("Uvicorn running")
    with local(port) as client:
        client.headers = {"Host": "reviews.example.com", "X-Forwarded-For": "140.82.112.1", "X-Forwarded-Proto": "https"}
        answer = GitHub(client, settings.github_webhook_secret).post(
            "pull_request", json.dumps(pull_request_event()).encode(), X_GitHub_Delivery="through-the-proxy")
    assert answer.status_code == 202
    assert session.scalars(sa.select(GithubEvent.delivery_id)).all() == ["through-the-proxy"]


# The containers


class Installation:
    """A copy of the repository in a folder of the test, installed as README.md says. It has its own project name, so
    its containers, images, network and volumes are not the ones of a product on the same machine."""

    def __init__(self, folder, port):
        self.folder, self.name = folder / "copy", f"pr-review-test-{uuid.uuid4().hex[:12]}"
        skipped = shutil.ignore_patterns("__pycache__", ".venv", "data", "config.local.json", "node_modules", "dist")
        for name in ("apps", "auto-review", "deploy"):
            shutil.copytree(ROOT / name, self.folder / name, ignore=skipped)
        for name in ("pyproject.toml", "uv.lock", ".dockerignore"):
            shutil.copy(ROOT / name, self.folder)
        for name in (".env", "auto-review/data/state.json", "auto-review/.env", "apps/api/app.pem"):
            (self.folder / name).parent.mkdir(exist_ok=True)
            (self.folder / name).write_text("private")  # must not come into the image
        (self.folder / "auto-review" / "config.local.json").write_text("{}")
        self.key = folder / "app.pem"
        self.key.write_text("not a key: so the reviewer sends nothing to GitHub")
        self.key.chmod(0o644)
        self.secret = "webhook $ecret #1"
        self.write_settings()
        self.environment = {key: value for key, value in os.environ.items()
                            if key not in SETTINGS and not key.startswith("COMPOSE_")}
        self.port = port

    def write_settings(self, **changes):
        values = {"GITHUB_APP_ID": "12345", "GITHUB_APP_KEY_FILE": self.key, "GITHUB_WEBHOOK_SECRET": self.secret,
                  "POSTGRES_PASSWORD": "p@ss:w/o#rd%41 $HOME", "CLAUDE_CODE_OAUTH_TOKEN": "token-of-the-test",
                  "PUBLIC_URL": PUBLIC_URL} | changes
        (self.folder / "deploy" / ".env").write_text("".join(f"{key}='{value}'\n" for key, value in values.items()))

    def compose(self, *arguments, text="", works=True):
        done = subprocess.run(
            ["docker", "compose", "-p", self.name, "-f", "deploy/compose.yaml", *arguments], cwd=self.folder,
            env=self.environment | {"LOCAL_PORT": str(self.port)}, input=text, capture_output=True, text=True,
            timeout=1200)
        assert (done.returncode == 0) is works, done.stdout + done.stderr
        return done.stdout if works else done.stderr

    def inside(self, command, service="worker", text=""):
        return self.compose("exec", "-T", service, "sh", "-c", command, text=text).strip()


@pytest.fixture
def installation(tmp_path, port):
    if not shutil.which("docker"):
        pytest.skip("Docker is not installed on this machine. This test builds and starts the real containers: run it "
                    "on a machine with Docker before the first installation")
    installation = Installation(tmp_path, port)
    yield installation
    installation.write_settings()
    installation.compose("down", "--volumes", "--rmi", "local", "--remove-orphans", "--timeout", "30")


# @scenario installation :: First start
def test_the_containers(installation):
    installation.write_settings(PUBLIC_URL="")
    assert "PUBLIC_URL" in installation.compose("up", "-d", works=False)
    installation.write_settings()
    installation.compose("build")
    installation.compose("up", "-d")
    with local(installation.port) as client:
        assert healthy(client) == ALL_WORK
        assert not signs_in(client, "anna", PASSWORD)
        create = "python -m platform_api create-user anna"
        assert installation.inside(create, "api", f"{PASSWORD}\n") == "The account anna was created"
        assert signs_in(client, "anna", PASSWORD)
        GitHub(client, installation.secret).pull_request()  # it asserts the answer 202
        page = client.get("/queue")
        assert (page.status_code, '<div id="root">' in page.text) == (200, True)
        assert client.get(re.search(r'src="(/assets/[^"]+\.js)"', page.text)[1]).status_code == 200

        assert installation.compose("port", "api", "8000").strip() == f"127.0.0.1:{installation.port}"
        for service in OURS:
            assert installation.inside("id -u", service) == "1000"
        for service in ("api", "worker"):
            installation.inside("touch auto-review/data/x && rm auto-review/data/x && touch ~/x && rm ~/x", service)
        for program, answer in {"git --version": "git version", "gh --version": "gh version",
                                "claude --version": "Claude Code", "openssl version": "OpenSSL"}.items():
            assert answer in installation.inside(program)
        private = "find /app -name '*.pem' -o -name '.env*' -o -name state.json -o -name bot.db"
        assert installation.inside(private) == ""

        installation.compose("stop", "worker")  # TERM is enough: KILL would give the code 137
        assert installation.compose("ps", "--all", "--format", "{{.ExitCode}}", "worker").strip() == "0"
        installation.compose("up", "-d", "--force-recreate")  # as an update does
        assert healthy(client) == ALL_WORK
        assert signs_in(client, "anna", PASSWORD)


# README.md


def test_the_paths_of_the_readme_exist():
    readme = (ROOT / "README.md").read_text()
    product, prototype, back = readme.partition("## The prototype")
    assert back
    made_by_the_owner = {"deploy/.env", "apps/api/.env", "auto-review/config.local.json", "auto-review/data",
                         "auto-review/data/"}
    paths = set(re.findall(r"(?<![\w./~-])(?:apps|auto-review|deploy|tests|openspec)/[\w./-]*\w/?", product))
    assert "deploy/compose.yaml" in paths
    assert sorted(path for path in paths - made_by_the_owner if not (ROOT / path).exists()) == []
    for removed in ("dashboard", "systemctl --user", "pr-review-bot", "prbot.py cycle", "bot.db"):
        assert removed not in product
