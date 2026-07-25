# Bandcamp MCP

MCP server for Bandcamp music research and discovery. Search, tag browsing, and discovery use Bandcamp's public JSON APIs; album/artist/track details are parsed from artist subdomain pages (JSON-LD with HTML fallbacks).

## Architecture

- `server_stdio.py` — stdio entry point for local use (Claude Code launches this)
- `src/server_remote.py` — tool definitions + HTTP/SSE transport for remote deployment
- `src/bandcamp_client.py` — all Bandcamp API/scraping logic

## Tools

### bandcamp_search
Search Bandcamp. Single page, up to 50 results.
- `query` (required): search terms (artist, album, etc.)
- `item_type`: "all", "album", "artist", "track", "label"
- `page`: only page 1 returns results (API limitation)

### bandcamp_get_album
Album details from URL.
- `url` (required): e.g. https://artist.bandcamp.com/album/name

Returns: title, artist, tracklist, tags, price, credits, about.

### bandcamp_get_artist
Artist/label info from URL.
- `url` (required): e.g. https://artist.bandcamp.com

Returns: name, location, bio, discography, external links.

### bandcamp_get_track
Track details from URL.
- `url` (required): Bandcamp track URL

Returns: title, artist, album, duration, lyrics, tags.

### bandcamp_browse_tag
Browse music by genre/tag.
- `tag` (required): e.g. "ambient", "synthwave", "post-punk"
- `sort`: "pop" (popular), "new" (newest), "rec" (recommended — requires login, empty anonymously)
- `page`: cursor-based pagination

Popular tags: electronic, ambient, synthwave, vaporwave, lofi, techno, house, shoegaze, post-punk, indie-rock, death-metal, black-metal, dark-ambient, drone, noise, chiptune.

### bandcamp_discover
Discover new music via Bandcamp's discovery API.
- `genre`: main genre (electronic, rock, ambient, jazz, etc.)
- `subgenre`: more specific genre (combined with genre as tags)
- `sort`: "top" (best-selling), "new" (newest), "rec" (requires login)
- `format`: "all", "digital", "vinyl", "cd", "cassette" (maps to category_id 0/1/2/3/4)

## Examples

```
# Search for an artist
bandcamp_search(query="Aphex Twin", item_type="artist")

# Get album info
bandcamp_get_album(url="https://aphextwin.bandcamp.com/album/selected-ambient-works-volume-ii")

# Find new ambient releases
bandcamp_browse_tag(tag="ambient", sort="new")

# Discover electronic vinyl
bandcamp_discover(genre="electronic", format="vinyl", sort="top")
```

## Testing

Smoke test the stdio server by piping JSON-RPC to it:

```bash
(printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"test","version":"1.0"}}}' \
  '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"bandcamp_search","arguments":{"query":"Aphex Twin"}}}'; sleep 10) \
  | venv/Scripts/python.exe server_stdio.py
```
