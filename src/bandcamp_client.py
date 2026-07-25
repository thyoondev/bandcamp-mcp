"""
Bandcamp Client for MCP Server
Uses web scraping since Bandcamp doesn't have a public API
"""
import json
import logging
from urllib.parse import urljoin
import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

BANDCAMP_BASE = "https://bandcamp.com"


class BandcampClient:
    """Client for Bandcamp data extraction."""

    def __init__(self, user_agent: str = "BandcampMCP/1.0"):
        self.user_agent = user_agent
        self.headers = {
            "User-Agent": user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        }

    async def _fetch(self, url: str) -> str:
        """Fetch a URL and return the HTML content."""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                url,
                headers=self.headers,
                timeout=30.0,
                follow_redirects=True,
            )
            response.raise_for_status()
            return response.text

    async def _post_api(self, path: str, payload: dict) -> dict:
        """POST to a Bandcamp JSON API endpoint.

        The HTML pages on bandcamp.com (search, tag, discover) sit behind a
        JS challenge, but these JSON endpoints — the same ones the site's own
        frontend calls — respond normally.
        """
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{BANDCAMP_BASE}{path}",
                json=payload,
                headers={**self.headers, "Content-Type": "application/json"},
                timeout=30.0,
            )
            response.raise_for_status()
            return response.json()

    @staticmethod
    def _clean_url(url: str) -> str:
        return url.split("?from=")[0] if url else url

    async def search(
        self,
        query: str,
        item_type: str = "all",  # all, album, artist, track, label
        page: int = 1,
    ) -> dict:
        """Search Bandcamp via the public autocomplete API (single page, up to 50 results)."""
        type_map = {
            "all": "",
            "album": "a",
            "artist": "b",
            "track": "t",
            "label": "b",
        }
        search_filter = type_map.get(item_type, "")

        # The API returns one result set; there are no further pages.
        if page > 1:
            return {"results": [], "pagination": {"page": page, "items": 0, "note": "search has a single page of results"}}

        data = await self._post_api(
            "/api/bcsearch_public_api/1/autocomplete_elastic",
            {
                "search_text": query,
                "search_filter": search_filter,
                "full_page": True,
                "fan_id": None,
            },
        )

        results = []
        for item in data.get("auto", {}).get("results", []):
            rtype = item.get("type", "")
            is_label = item.get("is_label", False)
            if item_type == "label" and not is_label:
                continue
            if rtype == "b":
                type_name = "label" if is_label else "artist"
            else:
                type_name = {"a": "album", "t": "track"}.get(rtype, rtype or "unknown")

            result = {
                "type": type_name,
                "title": item.get("name", ""),
                "url": item.get("item_url_path") or item.get("item_url_root", ""),
                "image": item.get("img", ""),
                "tags": item.get("tag_names") or [],
            }
            if item.get("band_name"):
                result["subhead"] = item["band_name"]
            elif item.get("location"):
                result["subhead"] = item["location"]
            if item.get("genre_name"):
                result["genre"] = item["genre_name"]
            if item.get("album_name") and rtype == "t":
                result["album"] = item["album_name"]

            if result["title"]:
                results.append(result)

        return {"results": results, "pagination": {"page": 1, "items": len(results)}}

    async def _discover_api(
        self,
        tags: list[str],
        slice_: str,
        category_id: int = 0,
        size: int = 20,
        pages: int = 1,
    ) -> list[dict]:
        """Query the discover_web API, following cursors for `pages` batches, return the last batch."""
        cursor = "*"
        albums = []
        for _ in range(max(1, pages)):
            data = await self._post_api(
                "/api/discover/1/discover_web",
                {
                    "category_id": category_id,
                    "tag_norm_names": [t.lower() for t in tags if t],
                    "geoname_id": 0,
                    "slice": slice_,
                    "time_facet_id": None,
                    "cursor": cursor,
                    "size": size,
                    "include_result_types": ["a"],
                },
            )
            albums = []
            for item in data.get("results", []):
                album = {
                    "title": item.get("title", ""),
                    "artist": item.get("album_artist") or item.get("band_name", ""),
                    "url": self._clean_url(item.get("item_url", "")),
                }
                if item.get("band_location"):
                    album["location"] = item["band_location"]
                if item.get("release_date"):
                    album["released"] = item["release_date"]
                if album["title"]:
                    albums.append(album)
            cursor = data.get("cursor") or data.get("next_cursor")
            if not cursor:
                break
        return albums

    async def get_album(self, url: str) -> dict:
        """Get album details from a Bandcamp album URL."""
        html = await self._fetch(url)
        soup = BeautifulSoup(html, "html.parser")

        album = {"url": url}

        # Try to get JSON-LD data first (most reliable)
        json_ld = soup.select_one('script[type="application/ld+json"]')
        if json_ld:
            try:
                data = json.loads(json_ld.string)
                if isinstance(data, dict):
                    album["title"] = data.get("name", "")
                    album["artist"] = data.get("byArtist", {}).get("name", "")
                    album["description"] = data.get("description", "")
                    album["release_date"] = data.get("datePublished", "")
                    album["image"] = data.get("image", "")
                    album["num_tracks"] = data.get("numTracks", 0)

                    # Get tracks
                    tracks = data.get("track", {}).get("itemListElement", [])
                    album["tracks"] = []
                    for t in tracks:
                        track_item = t.get("item", {})
                        album["tracks"].append({
                            "position": t.get("position", 0),
                            "title": track_item.get("name", ""),
                            "duration": track_item.get("duration", ""),
                            "url": track_item.get("@id", ""),
                        })

                    # Get price from offers
                    offers = data.get("offers", {})
                    if offers:
                        album["price"] = offers.get("price", "")
                        album["currency"] = offers.get("priceCurrency", "")

                    # Get publisher (label)
                    publisher = data.get("publisher", {})
                    if publisher:
                        album["label"] = publisher.get("name", "")
                        album["label_url"] = publisher.get("@id", "")

            except (json.JSONDecodeError, KeyError) as e:
                logger.warning(f"Failed to parse JSON-LD: {e}")

        # Fallback to HTML parsing if JSON-LD didn't work
        if not album.get("title"):
            title_elem = soup.select_one("#name-section .trackTitle")
            if title_elem:
                album["title"] = title_elem.get_text(strip=True)

        if not album.get("artist"):
            artist_elem = soup.select_one("#name-section a")
            if artist_elem:
                album["artist"] = artist_elem.get_text(strip=True)

        # Get tags
        tags = soup.select(".tralbum-tags a.tag")
        album["tags"] = [t.get_text(strip=True) for t in tags]

        # Get about/credits if available
        about = soup.select_one(".tralbum-about")
        if about:
            album["about"] = about.get_text(strip=True)

        credits = soup.select_one(".tralbum-credits")
        if credits:
            album["credits"] = credits.get_text(strip=True)

        return album

    async def get_artist(self, url: str) -> dict:
        """Get artist/label info from a Bandcamp artist page."""
        html = await self._fetch(url)
        soup = BeautifulSoup(html, "html.parser")

        artist = {"url": url}

        # Get name
        name_elem = soup.select_one("#band-name-location .title")
        if name_elem:
            artist["name"] = name_elem.get_text(strip=True)

        # Get location
        location_elem = soup.select_one("#band-name-location .location")
        if location_elem:
            artist["location"] = location_elem.get_text(strip=True)

        # Get bio
        bio_elem = soup.select_one(".bio-text")
        if bio_elem:
            artist["bio"] = bio_elem.get_text(strip=True)

        # Get discography
        albums = []
        music_grid = soup.select(".music-grid-item")
        for item in music_grid:
            album = {}
            link = item.select_one("a")
            if link:
                album["url"] = urljoin(url, link.get("href", ""))

            title = item.select_one(".title")
            if title:
                album["title"] = title.get_text(strip=True)

            img = item.select_one("img")
            if img:
                album["image"] = img.get("src", "") or img.get("data-original", "")

            if album.get("title"):
                albums.append(album)

        artist["discography"] = albums

        # Get links
        links = []
        links_section = soup.select("#band-links li a")
        for link in links_section:
            links.append({
                "name": link.get_text(strip=True),
                "url": link.get("href", ""),
            })
        artist["links"] = links

        return artist

    async def get_track(self, url: str) -> dict:
        """Get track details from a Bandcamp track URL."""
        html = await self._fetch(url)
        soup = BeautifulSoup(html, "html.parser")

        track = {"url": url}

        # Try JSON-LD first
        json_ld = soup.select_one('script[type="application/ld+json"]')
        if json_ld:
            try:
                data = json.loads(json_ld.string)
                if isinstance(data, dict):
                    track["title"] = data.get("name", "")
                    track["artist"] = data.get("byArtist", {}).get("name", "")
                    track["duration"] = data.get("duration", "")
                    track["description"] = data.get("description", "")
                    track["release_date"] = data.get("datePublished", "")
                    track["image"] = data.get("image", "")

                    # Get album info if part of one
                    in_album = data.get("inAlbum", {})
                    if in_album:
                        track["album"] = in_album.get("name", "")
                        track["album_url"] = in_album.get("@id", "")

                    # Get price
                    offers = data.get("offers", {})
                    if offers:
                        track["price"] = offers.get("price", "")
                        track["currency"] = offers.get("priceCurrency", "")

            except (json.JSONDecodeError, KeyError) as e:
                logger.warning(f"Failed to parse JSON-LD: {e}")

        # Get tags
        tags = soup.select(".tralbum-tags a.tag")
        track["tags"] = [t.get_text(strip=True) for t in tags]

        # Get lyrics if available
        lyrics = soup.select_one(".lyricsText")
        if lyrics:
            track["lyrics"] = lyrics.get_text(strip=True)

        return track

    async def get_tag_page(
        self,
        tag: str,
        sort: str = "pop",  # pop, new, rec
        page: int = 1,
    ) -> dict:
        """Get albums for a tag/genre via the discover API."""
        slice_map = {"pop": "top", "new": "new", "rec": "rec"}
        albums = await self._discover_api(
            tags=[tag],
            slice_=slice_map.get(sort, "top"),
            pages=page,
        )
        return {
            "tag": tag,
            "sort": sort,
            "page": page,
            "albums": albums,
        }

    async def discover(
        self,
        genre: str = "",
        subgenre: str = "",
        sort: str = "top",  # top, new, rec
        format: str = "all",  # all, digital, vinyl, cd, cassette
        location: int = 0,  # unused (kept for API compatibility)
    ) -> dict:
        """Discover music via Bandcamp's discover API."""
        category_map = {"all": 0, "digital": 1, "vinyl": 2, "cd": 3, "cassette": 4}
        albums = await self._discover_api(
            tags=[genre, subgenre],
            slice_=sort if sort in ("top", "new", "rec") else "top",
            category_id=category_map.get(format, 0),
        )
        return {
            "genre": genre,
            "subgenre": subgenre,
            "sort": sort,
            "albums": albums,
        }
