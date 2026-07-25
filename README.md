# Bandcamp MCP

MCP server for Bandcamp music discovery and research. Search albums, artists, tracks, and labels; browse by genre/tag; and pull detailed album, artist, and track info into Claude.

Based on [leosakharoff/bandcamp-mcp](https://github.com/leosakharoff/bandcamp-mcp), with two major changes:

- **JSON APIs instead of HTML scraping.** Bandcamp's HTML pages for search, tag browsing, and discovery now sit behind a JavaScript challenge, which broke the original scraper. Those tools now call the same public JSON endpoints Bandcamp's own frontend uses (`bcsearch_public_api`, `discover_web`), which respond normally.
- **Local stdio transport.** A `server_stdio.py` entry point lets Claude Code launch the server directly over stdin/stdout — no HTTP server or cloud deployment needed. The original HTTP/SSE mode is still available for remote deployment.

## Tools

| Tool | Description |
|------|-------------|
| `bandcamp_search` | Search for albums, artists, tracks, labels (up to 50 results) |
| `bandcamp_get_album` | Get album details with tracklist, tags, credits, pricing |
| `bandcamp_get_artist` | Get artist info, bio, discography, links |
| `bandcamp_get_track` | Get track details with lyrics |
| `bandcamp_browse_tag` | Browse music by genre/tag, sorted by popular or newest |
| `bandcamp_discover` | Discover new music by genre, physical format, popularity |

## Setup (Claude Code, local)

Requires Python 3.10+.

```bash
git clone https://github.com/thyoondev/bandcamp-mcp.git
cd bandcamp-mcp
python -m venv venv
venv/Scripts/pip install -r requirements.txt   # Windows
# venv/bin/pip install -r requirements.txt     # macOS/Linux
```

Register with Claude Code (adjust paths to where you cloned):

```bash
claude mcp add --scope user bandcamp -- /path/to/bandcamp-mcp/venv/Scripts/python.exe /path/to/bandcamp-mcp/server_stdio.py
```

Start a new Claude Code session and the `bandcamp_*` tools will be available.

## Setup (remote, HTTP/SSE)

The original deployment mode still works:

```bash
python -m src.server_remote
```

The server listens on port 8000 (override with the `PORT` environment variable) and exposes `/sse`, `/messages/`, and `/health`. Deploy to Render with the included `render.yaml`, then point your MCP config at `https://your-app.onrender.com/sse`.

## Example Usage

```
"Search for Aphex Twin on Bandcamp"
"Find new ambient albums"
"Get info about this album: https://artist.bandcamp.com/album/..."
"Discover top electronic vinyl releases"
```

## How it works

- **Search** — `POST /api/bcsearch_public_api/1/autocomplete_elastic`, Bandcamp's public search API. Single page, up to 50 results, filterable by album/artist/track/label.
- **Tag browsing & discovery** — `POST /api/discover/1/discover_web` with cursor-based pagination. The physical-format filter maps to Bandcamp's undocumented `category_id`: 0 = all, 1 = digital, 2 = vinyl, 3 = CD, 4 = cassette.
- **Album / artist / track details** — fetched from artist subdomains (`*.bandcamp.com`), which are not challenge-protected, and parsed from JSON-LD with HTML fallbacks.

### Known limitations

- Search returns a single page (the API has no pagination).
- The `rec` (recommended) sort requires a logged-in Bandcamp fan account and returns no results anonymously. Use `pop`/`top` or `new`.

## Popular Tags

`ambient`, `electronic`, `synthwave`, `vaporwave`, `lofi`, `techno`, `house`, `shoegaze`, `post-punk`, `indie-rock`, `dark-ambient`, `drone`, `noise`, `chiptune`, `lo-fi-hip-hop`

## Credits

Original project by [leosakharoff](https://github.com/leosakharoff/bandcamp-mcp).

## License

MIT
