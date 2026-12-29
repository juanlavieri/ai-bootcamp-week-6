"""Checks that the weather lookup notebook never exposes WEATHER_API_KEY.

The key travels in the OpenWeather request URL, so neither the saved cell
outputs nor a fresh run of the notebook may contain a usable ``appid`` value.
"""

import io
import json
import os
import re
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

NOTEBOOK = (
    Path(__file__).resolve().parents[1]
    / "M6_Class_2_Activities"
    / "08-Stu_Weather_Info"
    / "Unsolved"
    / "weather_info.ipynb"
)

PLACEHOLDER_API_KEY = "PLACEHOLDER_WEATHER_KEY"

APPID_RE = re.compile(r"appid=([^&\s\"'\\]+)", re.IGNORECASE)
NON_SECRET_APPIDS = {"", "none", "null", "{api_key}", PLACEHOLDER_API_KEY.lower()}


def load_notebook():
    return json.loads(NOTEBOOK.read_text(encoding="utf-8"))


def output_text(notebook):
    chunks = []
    for cell in notebook["cells"]:
        for output in cell.get("outputs", []):
            chunks.append("".join(output.get("text", [])))
            for value in (output.get("data") or {}).values():
                chunks.append("".join(value) if isinstance(value, list) else str(value))
    return "\n".join(chunks)


def credential_like_appids(text):
    return [
        value
        for value in APPID_RE.findall(text)
        if value.lower() not in NON_SECRET_APPIDS
        and re.fullmatch(r"[A-Za-z0-9_\-]{16,}", value)
    ]


def run_notebook(api_key):
    """Run the notebook's code cells against a canned OpenWeather response."""
    requested_urls = []

    class FakeResponse:
        def json(self):
            return {
                "coord": {"lat": 0.0, "lon": 0.0},
                "main": {"temp": 0.0, "humidity": 0},
                "wind": {"speed": 0.0},
            }

    def fake_get(url, *args, **kwargs):
        requested_urls.append(url)
        return FakeResponse()

    stdout = io.StringIO()
    namespace = {"__name__": "__main__"}
    with patch.dict(os.environ, {"WEATHER_API_KEY": api_key}), patch(
        "dotenv.load_dotenv", return_value=True
    ), patch("requests.get", fake_get), redirect_stdout(stdout):
        for cell in load_notebook()["cells"]:
            source = "".join(cell["source"])
            if cell["cell_type"] == "code" and source.strip():
                exec(compile(source, str(NOTEBOOK), "exec"), namespace)
    return stdout.getvalue(), requested_urls


def test_saved_outputs_do_not_contain_appid():
    assert credential_like_appids(output_text(load_notebook())) == []


def test_weather_lookup_does_not_print_api_key():
    stdout, requested_urls = run_notebook(PLACEHOLDER_API_KEY)

    assert len(requested_urls) == 10
    assert "Processing Record for Paris" in stdout
    assert PLACEHOLDER_API_KEY not in stdout
