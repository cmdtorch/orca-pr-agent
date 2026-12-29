"""Events of GitHub for the tests: signed with the secret of the test, as GitHub sends them."""
import hashlib
import hmac
import itertools
import json

import pytest

REPOSITORY = "acme/shop"
WEBHOOK = "/webhooks/github"


def signature(body, secret):
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def pull_request_event(action="opened", number=1, head="a", repository=REPOSITORY):
    return {"action": action, "number": number, "repository": {"id": 1, "full_name": repository},
            "pull_request": {"number": number, "head": {"sha": head}, "title": f"Change {number}"}}


class GitHub:
    """Sends events to the server. Each one has its own delivery id, except when the test gives one."""

    def __init__(self, client, secret):
        self.client, self.secret, self.ids = client, secret, itertools.count(1)

    def post(self, name, body, **headers):
        """A correct request with a raw body. A header with None is left out."""
        usual = {"Content-Type": "application/json", "X-GitHub-Event": name,
                 "X-GitHub-Delivery": f"delivery-{next(self.ids)}",
                 "X-Hub-Signature-256": signature(body, self.secret)}
        headers = usual | {key.replace("_", "-"): value for key, value in headers.items()}
        return self.client.post(WEBHOOK, content=body, headers={k: v for k, v in headers.items() if v is not None})

    def send(self, name, payload, **headers):
        answer = self.post(name, json.dumps(payload).encode(), **headers)
        assert answer.status_code == 202, answer.text
        return answer

    def pull_request(self, action="opened", number=1, head="a", repository=REPOSITORY, **headers):
        return self.send("pull_request", pull_request_event(action, number, head, repository), **headers)

    def installation(self, action, *repositories):
        return self.send("installation", {"action": action, "installation": {"id": 5}, "repositories": [
            {"full_name": name} for name in repositories]})

    def installation_repositories(self, added=(), removed=()):
        return self.send("installation_repositories", {
            "action": "added" if added else "removed", "installation": {"id": 5},
            "repositories_added": [{"full_name": name} for name in added],
            "repositories_removed": [{"full_name": name} for name in removed]})


@pytest.fixture
def github(browser, settings):
    client = browser()
    del client.headers["Origin"]  # GitHub sends none
    return GitHub(client, settings.github_webhook_secret)
