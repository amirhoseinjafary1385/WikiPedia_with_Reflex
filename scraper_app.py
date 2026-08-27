"""
Wikipedia file-page scraper.

Scrapes a Wikipedia "File:" page and extracts:
  - page title
  - direct image URL
  - license/permission text
  - infobox metadata
  - upload date
  - basic usage info

Usage:
    python wikipedia_scraper.py "https://fa.wikipedia.org/wiki/..."
"""

import json
import logging
import re
import sys
import time
from typing import Optional
import requests
from bs4 import BeautifulSoup
import reflex as rx
import dataclasses
from wikipedia_scraper import WikipediaScraper





logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


class WikipediaScraper:
    """Scrapes metadata from a Wikipedia file page using a single reusable session."""

    DEFAULT_HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        )
    }

    def __init__(self, request_delay: float = 1.0, timeout: int = 10):
        self.session = requests.Session()
        self.session.headers.update(self.DEFAULT_HEADERS)
        self.request_delay = request_delay  # politeness delay between requests
        self.timeout = timeout
        self._last_request_time: Optional[float] = None

    # ------------------------------------------------------------------
    # Networking
    # ------------------------------------------------------------------
    def _throttle(self):
        """Sleep just enough to respect request_delay between calls."""
        if self._last_request_time is not None:
            elapsed = time.time() - self._last_request_time
            wait = self.request_delay - elapsed
            if wait > 0:
                time.sleep(wait)
        self._last_request_time = time.time()

    def fetch(self, url: str) -> Optional[requests.Response]:
        """Fetch a URL using the shared session. Returns None on failure."""
        self._throttle()
        try:
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()
            return response
        except requests.exceptions.RequestException as e:
            logger.error("Failed to fetch %s: %s", url, e)
            return None

    # ------------------------------------------------------------------
    # Parsing helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _extract_title(soup: BeautifulSoup) -> str:
        # Modern Wikipedia skins use id="firstHeading", not class=
        el = soup.find(id="firstHeading") or soup.find("h1", class_="firstHeading")
        return el.get_text(strip=True) if el else "Not found"

    @staticmethod
    def _extract_image_url(soup: BeautifulSoup) -> str:
        container = soup.find("div", class_="fullImageLink")
        if container:
            a_tag = container.find("a")
            if a_tag and a_tag.get("href"):
                href = a_tag["href"]
                return "https:" + href if href.startswith("//") else href
        return "Not found"

    @staticmethod
    def _extract_license_text(soup: BeautifulSoup) -> str:
        # Prefer the dedicated license template block if present
        license_block = soup.find(class_=re.compile(r"licensetpl"))
        if license_block:
            text = license_block.get_text(" ", strip=True)
            if text:
                
                return text

        # Fall back to the longest paragraph in the content area
        content_div = soup.find("div", id="mw-content-text")
        if not content_div:
            return "License information not found"

        candidates = [
            p.get_text(strip=True)
            for p in content_div.find_all("p")
            if len(p.get_text(strip=True)) > 100
        ]
        if candidates:
            return max(candidates, key=len)

        return "License information not found"

    @staticmethod
    def _extract_file_info(soup: BeautifulSoup) -> dict:
        info = {}
        table = soup.find("table", class_="infobox")
        if not table:
            return info
        for row in table.find_all("tr"):
            th, td = row.find("th"), row.find("td")
            if th and td:
                info[th.get_text(strip=True)] = td.get_text(strip=True)
        return info

    @staticmethod
    def _extract_upload_date(soup: BeautifulSoup) -> str:
        # Look specifically in the file history table rather than the whole page,
        # to avoid matching unrelated dates elsewhere on the page.
        history_table = soup.find("table", class_=re.compile(r"filehistory"))
        search_scope = history_table if history_table else soup
        text = search_scope.get_text(" ", strip=True)
        match = re.search(r"\d{4}-\d{2}-\d{2}", text)
        return match.group(0) if match else "Not found"

    @staticmethod
    def _extract_metadata(soup: BeautifulSoup) -> dict:
        metadata = {}

        media_div = soup.find("div", class_="fullMedia")
        if media_div:
            metadata["file_info"] = media_div.get_text(strip=True)

        usage_section = soup.find("div", id="globalusage")
        if usage_section:
            metadata["global_usage"] = usage_section.get_text(strip=True)[:200]

        return metadata

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def scrape_file_page(self, file_url: str) -> dict:
        """Scrape a single Wikipedia file page and return structured data."""
        response = self.fetch(file_url)
        if response is None:
            return {"error": "Network error while fetching page", "page_url": file_url}

        try:
            soup = BeautifulSoup(response.text, "html.parser")
            return {
                "page_title": self._extract_title(soup),
                "image_url": self._extract_image_url(soup),
                "license_text": self._extract_license_text(soup),
                "upload_date": self._extract_upload_date(soup),
                "file_information": self._extract_file_info(soup),
                "metadata": self._extract_metadata(soup),
                "page_url": response.url,  # final URL after any redirects
            }
        except Exception as e:
            logger.exception("Parsing error for %s", file_url)
            return {"error": f"Parsing error: {e}", "page_url": file_url}


# ----------------------------------------------------------------------
# I/O helpers
# ----------------------------------------------------------------------
def save_to_file(data: dict, filename: str = "scraped_data.json") -> None:
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    logger.info("Data saved to %s", filename)


def print_summary(data: dict) -> None:
    if "error" in data:
        print(f"Error: {data['error']}")
        return

    print(json.dumps(data, ensure_ascii=False, indent=2))
    print("\n" + "=" * 50)
    print("SUMMARY:")
    print(f"Page Title: {data['page_title']}")

    image_url = data["image_url"]
    shown = image_url[:80] + "..." if len(image_url) > 80 else image_url
    print(f"Image URL: {shown}")

    print(f"Upload Date: {data['upload_date']}")
    print(f"License Text Length: {len(data['license_text'])} characters")
    print(f"Additional Info Fields: {len(data['file_information'])}")


# ----------------------------------------------------------------------
# Entry point
# ----------------------------------------------------------------------
def main():
    url = (
        sys.argv[1]
        if len(sys.argv) > 1
        else "https://fa.wikipedia.org/wiki/%D9%BE%D8%B1%D9%88%D9%86%D8%AF%D9%87:Divar-office.jpg"
        
    )

    




    scraper = WikipediaScraper()
    print(f"Scraping: {url}")
    print("-" * 50)

    data = scraper.scrape_file_page(url)
    print_summary(data)

    if "error" not in data:
        save_to_file(data)


    app = rx.App()
    app.add_page()

if __name__ == "__main__":
    main()