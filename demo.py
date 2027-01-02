"""Run python demo.py from a checkout with Docker Desktop running."""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time
from urllib.request import urlopen
import webbrowser

ROOT = Path(__file__).resolve().parent
SITE = "http://localhost:5173"


def configure(root):
    env = root / ".env"
    if not env.exists():
        template = (root / ".env.example").read_text(encoding="utf-8")
        if template.count("replace_me_local_only") != 2:
            raise ValueError("Check .env.example and configure .env manually.")
        with env.open("x", encoding="utf-8") as stream:
            stream.write(template.replace("replace_me_local_only", secrets.token_hex(24)))
    if "replace_me_local_only" in env.read_text(encoding="utf-8"):
        raise ValueError("Replace both sample passwords in .env before starting.")


def read(url):
    with urlopen(url, timeout=4) as response:
        return response.read()


def check():
    ready = json.loads(read("http://127.0.0.1:8000/ready"))
    if ready.get("service") != "bizpilot-api" or ready.get("status") != "ok":
        raise ValueError("API or database unavailable")
    if b"<html" not in read(SITE + "/workspace").lower():
        raise ValueError("Workspace HTML unavailable")
    if json.loads(read(SITE + "/api/v1/auth/mode")).get("required") is not True:
        raise ValueError("Check the web proxy and account mode")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-browser", action="store_true", help="Verify the stack without opening a browser")
    parser.add_argument("--market-snapshot", type=Path, help="Absolute path to the reviewed F04 market.sqlite3 (optional)")
    args = parser.parse_args()
    os.chdir(ROOT)
    configure(ROOT)
    compose = ["docker", "compose"]
    env = os.environ.copy()
    if args.market_snapshot:
        from backend.app.market_data import lookup, parse_question
        path = args.market_snapshot.resolve(strict=True)
        if not path.is_file():
            raise ValueError("Market snapshot must be a reviewed SQLite file.")
        question = parse_question("population of India in 2022")
        facts, detail = lookup(path, question)
        if not facts:
            raise ValueError(f"Market snapshot verification failed: {detail}")
        env["BIZPILOT_MARKET_SNAPSHOT_HOST"] = str(path)
        compose += ["-f", "compose.yaml", "-f", "compose.market.override.yaml"]
    subprocess.run([*compose, "up", "--build", "-d"], check=True, env=env)
    for attempt in range(60):
        try:
            check()
        except (OSError, ValueError, AttributeError) as error:
            if attempt == 59:
                raise RuntimeError(f"{error}. Check docker compose logs --tail 50 api db web") from error
            time.sleep(2)
        else:
            print("API, database readiness, workspace HTML and auth proxy passed.", SITE)
            if args.market_snapshot:
                subprocess.run([*compose, "exec", "-T", "api", "python", "-c",
                    "from app.config import get_settings; from app.market_data import market_answer; "
                    "facts, detail = market_answer(get_settings().market_snapshot_path, 'population of India in 2022'); "
                    "assert facts, detail; print('Reviewed historical market evidence is accessible in the API container.')"],
                    check=True, env=env)
            print("Sign in, analyze Meal subscription, save, reopen and export PDF.")
            if not args.no_browser:
                webbrowser.open(SITE)
            return


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(f"Launch failed. Check Docker Desktop and .env. {error}")


