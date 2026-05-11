# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this project is

A Python web scraper that mines Czech company directory listings (currently zivefirmy.cz) and stores normalized records in a local SQLite database file (`firmy.sqlite`). It routes all HTTP traffic through a pool of locally running Tor instances (one per worker) for IP rotation. Code, comments, and log messages are in Czech.

## Running the scraper

The scraper requires locally running Tor instances — there is no direct-internet fallback.

1. Make sure Tor is installed (Tor Browser ships with `tor.exe`). The included `run_tor.bat` expects it under `c:\Users\Jan.Pospisil\Desktop\Tor Browser\Browser\TorBrowser\Tor\tor.exe` — adjust the paths if yours differ. Then launch all 10 Tor instances by running `run_tor.bat` from the project root. Each instance reads one of the `torrc_1`..`torrc_10` configs (SocksPort 9050+2N, ControlPort 9051+2N, separate `DataDirectory c:/Users/Jan.Pospisil/.torN`, cookie auth).
2. Install deps: `pip install -r requirements.txt` (Python 3.13 — see `companyminer.pyproj`). `stem` talks to the control port; `PySocks` lets `requests` use `socks5h://` proxies.
3. Run the entry point: `python ziveFirmy.py`. On startup it calls `db.init_db()`, which creates `firmy.sqlite` (next to the source files) from `schema.sql` if it does not yet exist. Override the path by setting the `COMPANYMINER_DB` environment variable.

There is no test suite. `test_html.py` is a manual smoke test that fetches `https://api64.ipify.org` through three workers (each pinned to a different Tor instance) in parallel to verify IP rotation works.

## Architecture

**Single-pass scrape pipeline (`ziveFirmy.py`).** `main()` initializes the DB and defines a list of `url_params` — each entry pins one site category to a `(socks_port, control_port)` pair (which Tor instance the worker uses) plus a `start_from` page (used to resume after interruption). A `ThreadPoolExecutor` runs `downSite` per category in parallel; each thread paginates the listing, fetches each company detail page, parses it into a `Company`, and persists. `socks_port` / `control_port` flow through `getPageCount` → `getHtmlData` → `getResponseData` and also through `saveCompanyData` so detail-page requests use the same Tor instance as the listing pages. The commented-out block in `main()` is the catalogue of all known categories — uncomment / edit `url_params` to change scope. Re-running on the same data is safe: `Company.save_to_db` does an existence check on `(ic, dic, name, data_source)` before inserting and reuses the row id when present.

**HTTP transport (`tor.py`).** All HTTP goes through `getResponseData(url, socks_port=9050, control_port=9051)`, which routes the request through `socks5h://127.0.0.1:{socks_port}` with a random desktop User-Agent (`fake_useragent`) and a 30s timeout. A module-global `counter` tracks successful requests and signals `Signal.NEWNYM` over the matching `control_port` (via `stem.control.Controller`, cookie auth) every 30 hits, then sleeps 5s for the new circuit to settle. On non-200 or `RequestException` it retries up to 5 times with exponential backoff (1s → 2s → 4s → 8s → 16s); on any other exception it logs and returns `None`. The shared `logger` (file `app.log` at DEBUG, console at INFO) is also defined here and imported elsewhere; do not reconfigure logging in other modules.

**Domain model (`contact.py`, `company.py`).** `Company` aggregates a `Contact` list (phone=type 1, email=type 2), `Employee` list, `keywords` (strings), and `Activity` list (each with optional `parent` activity name; `save_to_db` resolves the parent name → id at write time). `Company.save_to_db(source)` opens its own SQLite connection per call (via `db.connect()`), wraps everything in a single transaction with rollback on error, and closes the connection on exit. `source` is the FK into the `data_sources` table — currently always `1` (zivefirmy.cz, seeded by `schema.sql`).

**Persistence layer (`db.py`, `schema.sql`).** `db.connect()` returns a `sqlite3.Connection` configured for concurrent writes: WAL journal mode, `synchronous=NORMAL`, `foreign_keys=ON`, and a 30s `busy_timeout` so the 10 worker threads serialize cleanly without immediately failing on lock contention. `db.init_db()` is idempotent (guarded by a module lock + flag) and runs `schema.sql` via `executescript`. The DB path is `firmy.sqlite` next to the source by default, overridable through the `COMPANYMINER_DB` environment variable. Each `db.connect()` call returns a fresh connection — never share one across threads.

**Maintenance utilities (`databaseUtil.py`).** `clean_address` re-parses any legacy `companies.address` strings into the normalized `addresses` table (note: the current `companies` schema in `schema.sql` does not include an `address` column — this helper is only useful against pre-migration data). `clean_companies` deduplicates rows with the same `(ic, dic, name)` by repointing all bridge-table FKs to the lowest id and deleting the others. Run as a script: `python databaseUtil.py` — it calls `db.init_db()` then `clean_companies()`.

**Database schema (`schema.sql`).** Core tables: `companies`, `addresses`, `contacts`, `employees`, `keywords`, `activities`, `data_sources`. Bridge tables: `company2activity`, `company2keyword`, `company2address`. `activities` is self-referencing (`id_parent` → `activities.id`). `contacts.type` is `1=tel, 2=email`. All ids are `INTEGER PRIMARY KEY AUTOINCREMENT`. Indexes cover the lookup paths exercised at write time (`companies(ic,dic,name,data_source)`, `addresses(full_text)`, `keywords(name)`, `activities(name)`, plus FK columns on bridge tables).

## Conventions and gotchas

- Czech identifiers and log strings are intentional. Don't translate them.
- The address regex in both `company.py` and `databaseUtil.py` (`r"^(.*?\d*(?:\d+)?\w*|.*?),\s*(\d{3} \d{2})\s+(.+)$"`) is duplicated — keep them in sync if changed.
- `data_v1.sql` / `data_v2.sql` / `data_v3.sql` are historical MySQL dumps from the pre-SQLite version. They are not loadable into the new SQLite DB without conversion. The schema source of truth is now `schema.sql`.
- Every URL fetch goes through Tor — there is no direct-internet fallback. If `run_tor.bat` was not started (or one of the instances crashed), `getResponseData` exhausts its retries and returns `None`, and the parser silently skips records. Watch `app.log` for repeated `Network error` lines (typically connection-refused on `127.0.0.1:905x`) and verify the SocksPorts are listening with `netstat -ano | findstr "905"`.
- The `counter` in `tor.py` is a module-global int shared across worker threads without a lock. Increments race, but it's only used to gate IP rotation (every ~30 requests), so an occasional missed/double rotation is harmless — don't add locking unless you have a concrete reason.
- SQLite writes are serialized at the file level; with 10 worker threads each calling `save_to_db`, contention is real. The `busy_timeout=30000` in `db.connect()` is what keeps the workers from crashing under that contention — don't lower it without thinking.
