# Wikipedia Scraper Backend

Express API that shells out to a Python scraper (`scraper/wikipedia_scraper.py`)
to extract metadata from Wikipedia file pages.

## Setup

```bash
npm install
pip install requests beautifulsoup4 --break-system-packages   # Python deps
```

Requires `python3` on PATH (or set `PYTHON_BIN` env var to a specific interpreter).

## Run

```bash
npm start
# or, with auto-reload during development:
npm run dev
```

Server listens on `PORT` (default `3000`).

## Endpoints

### `GET /api/health`
Returns `{ "status": "ok" }` — use for uptime checks.

### `POST /api/scrape`
Body:
```json
{ "url": "https://fa.wikipedia.org/wiki/%D9%BE%D8%B1%D9%88%D9%86%D8%AF%D9%87:Divar-office.jpg" }
```

Success (200):
```json
{
  "page_title": "...",
  "image_url": "...",
  "license_text": "...",
  "upload_date": "...",
  "file_information": { ... },
  "metadata": { ... },
  "page_url": "..."
}
```

Errors:
- `400` — missing/invalid `url` in request body
- `502` — scraper ran but couldn't fetch/parse the page (bad gateway to the source)
- `500` — unexpected server-side failure (spawn failure, malformed scraper output, timeout)

## How it connects to Python

`services/pythonScraper.js` spawns:

```
python3 scraper/wikipedia_scraper.py --json <url>
```

The `--json` flag makes the Python script print **only** the JSON result to
stdout (logging goes to stderr, so it never mixes in). Node parses that
stdout and returns it as the API response. A per-request timeout
(`SCRAPER_TIMEOUT_MS`, default 20000ms) kills the process if it hangs.

## Environment variables

| Variable            | Default   | Purpose                              |
|----------------------|-----------|---------------------------------------|
| `PORT`               | `3000`    | HTTP port for the Express server      |
| `PYTHON_BIN`         | `python3` | Python interpreter to invoke          |
| `SCRAPER_TIMEOUT_MS` | `20000`   | Max time to wait for the scraper      |