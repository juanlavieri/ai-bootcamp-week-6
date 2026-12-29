import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import requests

NOTEBOOK = (
    Path(__file__).resolve().parents[1]
    / "M6_Class_2_Activities"
    / "08-Stu_Weather_Info"
    / "Unsolved"
    / "weather_info.ipynb"
)

PLACEHOLDER_KEY = "placeholder-weather-api-key"

WEATHER_BODY = {
    "coord": {"lat": 0.0, "lon": 0.0},
    "main": {"temp": 0.0, "humidity": 0},
    "wind": {"speed": 0.0},
}


def _code_cells():
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    for cell in notebook["cells"]:
        source = "".join(cell.get("source", []))
        if cell["cell_type"] == "code" and source.strip():
            yield source


def _run_notebook(monkeypatch, tmp_path):
    sent = []

    def send(session, request, **kwargs):
        sent.append(request)
        response = requests.Response()
        response.status_code = 200
        response._content = json.dumps(WEATHER_BODY).encode("utf-8")
        response.url = request.url
        response.request = request
        return response

    monkeypatch.setenv("WEATHER_API_KEY", PLACEHOLDER_KEY)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(requests.Session, "send", send)

    namespace = {"__name__": "__main__"}
    for source in _code_cells():
        exec(compile(source, str(NOTEBOOK), "exec"), namespace)
    return sent


def test_weather_requests_use_https(monkeypatch, tmp_path):
    sent = _run_notebook(monkeypatch, tmp_path)

    assert len(sent) == 10
    for request in sent:
        url = urlsplit(request.url)
        assert url.scheme == "https"
        assert url.netloc == "api.openweathermap.org"
        assert parse_qs(url.query)["appid"] == [PLACEHOLDER_KEY]


def test_weather_api_key_not_printed(monkeypatch, tmp_path, capsys):
    _run_notebook(monkeypatch, tmp_path)

    output = capsys.readouterr().out
    assert "Processing Record for Paris" in output
    assert PLACEHOLDER_KEY not in output


def test_saved_outputs_do_not_contain_request_urls():
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    outputs = json.dumps([cell.get("outputs", []) for cell in notebook["cells"]])

    assert "appid=" not in outputs
