"""The types of the API in the web interface come from the routes of the server.

`uv run python apps/api/tests/test_api_types.py` writes the file again after a change of a route.
"""
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

from platform_api.app import create_app

WEB = Path(__file__).resolve().parents[2] / "web"
TYPES = WEB / "src" / "api" / "schema.ts"
GENERATOR = WEB / "node_modules" / ".bin" / "openapi-typescript"


def generated_types(schema: dict) -> str:
    assert GENERATOR.exists(), "The generator is missing. Run `npm --prefix apps/web ci`"
    run = subprocess.run([GENERATOR], input=json.dumps(schema), capture_output=True, text=True, timeout=60, cwd=WEB)
    assert run.returncode == 0, run.stderr
    return run.stdout


def schema_of_server() -> dict:
    """The description needs no database and no settings: it only reads the routes."""
    return create_app(SimpleNamespace(public_url="", web_files=WEB / "missing"), engine=None).openapi()


def test_types_of_the_interface_are_up_to_date():
    assert TYPES.read_text() == generated_types(schema_of_server()), (
        "A route has changed. Run `uv run python apps/api/tests/test_api_types.py`")


def test_changed_field_changes_the_types():
    schema = schema_of_server()
    fields = schema["components"]["schemas"]["StatusAnswer"]["properties"]
    fields["waiting_reviews"] = fields.pop("waiting")
    assert generated_types(schema) != TYPES.read_text()


if __name__ == "__main__":
    TYPES.write_text(generated_types(schema_of_server()))
