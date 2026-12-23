#!/usr/bin/env python3
"""Store one parsed edition in the app's SQLite archive and copy its charts.

Usage: python3 -I ingest.py <app_folder> <edition.json> [<charts_folder>]

charts_folder holds the email's 7 PNGs, named as in the email:
scoreboard.png promises.png trend_tesla.png trend_spacex.png trend_starlink.png
trend_neuralink.png ecosystem.png. They go to <app>/img/<id>/.
Re-running for the same id replaces it (safe to retry)."""
import json, sqlite3, sys, shutil, pathlib, re, datetime

CHARTS = ["scoreboard.png", "promises.png", "trend_tesla.png", "trend_spacex.png",
          "trend_starlink.png", "trend_neuralink.png", "ecosystem.png"]
SCHEMA = """CREATE TABLE IF NOT EXISTS editions(
  id TEXT PRIMARY KEY,      -- YYYY-MM-DD (date of the email)
  date TEXT NOT NULL,
  number INTEGER,           -- edition number (#4)
  headline TEXT,
  counts_json TEXT,         -- {"achieved":9,"live":8,...}
  data_json TEXT NOT NULL,  -- full parsed edition
  charts INTEGER DEFAULT 0, -- how many of the 7 charts are saved
  added_at TEXT)"""
URL_KEYS = ("urls", "url")


def check_links(d):
    def walk(x, key=None):
        if isinstance(x, dict):
            for k, v in x.items():
                walk(v, k)
        elif isinstance(x, list):
            for v in x:
                walk(v, key)
        elif isinstance(x, str) and re.search(r"https?://", x) and key not in URL_KEYS:
            sys.exit(f"a web link was found outside a url field ({key}); refusing")
        elif isinstance(x, str) and key in URL_KEYS and not re.fullmatch(r"https://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(/\S*)?", x):
            sys.exit(f"bad url: {x[:80]}")
    walk(d)


def main():
    app = pathlib.Path(sys.argv[1]); src = pathlib.Path(sys.argv[2])
    charts = pathlib.Path(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3] != "-" else None
    d = json.loads(src.read_text(encoding="utf-8"))
    for k in ("id", "date", "number", "headline", "counts", "companies", "news"):
        if k not in d:
            sys.exit(f"edition is missing {k}")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d["id"]):
        sys.exit("id must look like 2026-12-23")
    check_links(d)
    dest = app / "img" / d["id"]
    if charts:
        dest.mkdir(parents=True, exist_ok=True)
        for n in CHARTS:
            p = charts / n
            if p.exists() and p.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and p.resolve() != (dest / n).resolve():
                shutil.copyfile(p, dest / n)
    have = sum((dest / n).exists() for n in CHARTS)
    con = sqlite3.connect(str(app / "musk.db"))
    con.execute(SCHEMA)
    con.execute("INSERT OR REPLACE INTO editions VALUES(?,?,?,?,?,?,?,?)",
                (d["id"], d["date"], d["number"], d["headline"], json.dumps(d["counts"]),
                 json.dumps(d, ensure_ascii=False), have,
                 datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")))
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM editions").fetchone()[0]
    print(f"stored {d['id']} (#{d['number']}, charts {have}/7); archive now has {n} editions")


if __name__ == "__main__":
    main()
