"""Paper Predictor in the browser: pick an exam and a year. Runs only on this computer.

app.py            open the page
app.py 8100       use another port
"""
import json
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import likely
from evaluate import compare
from gate import questions
from gate.data import LAST_PRACTICE_YEAR
from gate.rules import ROOT
from predict import build_forecast, verify_seal

NAMES = {"CS": "Computer Science", "ME": "Mechanical Engineering"}
PAGE = Path(__file__).with_name("app.html")


def exams(root: Path) -> list[dict]:
    """Every exam with the years that can be forecast now, newest first."""
    out = []
    for path in sorted((root / "data").glob("*/papers.json")):
        exam = path.parent.name
        have = sorted({int(pid.split("-")[0]) for pid in json.loads(path.read_text())})
        last = have[-1] if (root / "log" / exam / "final_check.json").exists() else LAST_PRACTICE_YEAR
        out.append({"id": exam, "name": NAMES.get(exam, exam), "newest": have[-1],
                    "years": [have[-1] + 1, *(y for y in reversed(have[1:]) if y <= last)]})
    return out


def ask(query: dict, root: Path) -> tuple[str, int, dict]:
    known = {e["id"]: e for e in exams(root)}
    exam, year = query.get("exam", ""), query.get("year", "")
    if exam not in known or not year.isdecimal() or int(year) not in known[exam]["years"]:
        raise ValueError("Pick an exam and a year from the lists.")
    return exam, int(year), known[exam]


def extra(kind: str, needs: str, build, exam: str, year: int, root: Path) -> dict | None:
    """The sealed or fresh list, None if the exam has no such data. A list that isn't ready must not hide the marks."""
    if not (root / "data" / exam / needs).exists():
        return None
    sealed = root / f"forecasts/{exam}-{year}-{kind}.json"
    try:
        return verify_seal(sealed) if sealed.with_suffix(".json.sha256").exists() or sealed.exists() else build(exam, year, root)
    except (ValueError, SystemExit, OSError) as e:
        return {"error": str(e)}


def forecast(query: dict, root: Path) -> dict:
    exam, year, about = ask(query, root)
    sealed = root / f"forecasts/{exam}-{year}.json"
    made = verify_seal(sealed) if sealed.exists() else build_forecast(exam, year, root)
    return {**made, "exam_name": about["name"], "can_compare": year <= about["newest"],
            "likely": extra("likely", "types.json", likely.build, exam, year, root),
            "asked": extra("questions", "patterns.json", questions.build, exam, year, root)}


def comparison(query: dict, root: Path) -> dict:
    exam, year, about = ask(query, root)
    if year > about["newest"]:
        raise ValueError(f"The real {year} paper isn't out yet.")
    made = forecast(query, root)  # the forecast is finished before the real paper is opened
    kinds, asked = made["likely"], made["asked"]
    if asked and "questions" in asked:
        try:
            asked = questions.compare(asked, root)
        except (ValueError, OSError):  # that year's questions haven't been matched yet
            asked = None
    return {**compare(made, exam, year, root), "likely": likely.compare(kinds, root) if kinds and "types" in kinds else kinds, "asked": asked}


class Handler(BaseHTTPRequestHandler):
    root = ROOT

    def do_GET(self):
        url, port = urlsplit(self.path), self.server.server_port
        routes = {"/api/exams": lambda q, root: exams(root), "/api/forecast": forecast, "/api/compare": comparison}
        if self.headers.get("Host") not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return self.reply(403, {"error": "This page only works on this computer."})
        if url.path == "/":
            return self.reply(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        if url.path not in routes:
            return self.reply(404, {"error": "Not found."})
        try:
            self.reply(200, routes[url.path]({k: v[0] for k, v in parse_qs(url.query).items()}, self.root))
        except (ValueError, SystemExit) as e:  # SystemExit: a sealed file was changed
            self.reply(400, {"error": str(e)})
        except Exception as e:
            self.reply(500, {"error": f"Something went wrong while making this ({e!r})."})

    def reply(self, status: int, body, kind: str = "application/json"):
        body = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        for name, value in (("Content-Type", kind), ("Content-Length", len(body)), ("Cache-Control", "no-store")):
            self.send_header(name, str(value))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def make_server(port: int, root: Path = ROOT) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(("127.0.0.1", port), type("Handler", (Handler,), {"root": root}))


def main(port: int = 8027) -> None:
    url = f"http://127.0.0.1:{port}"
    try:
        server = make_server(port)
    except OSError:
        print(f"{url} is already in use, most likely by Paper Predictor itself; opening it.")
        webbrowser.open(url)
        return
    print(f"Paper Predictor is open at {url}  (press Ctrl+C to stop)")
    threading.Timer(0.5, webbrowser.open, [url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main(*map(int, sys.argv[1:2]))
