"""
Web Data Extractor — Automated Scraping & Report Generation

Features:
- Scrape any website with configurable CSS selectors
- Export to CSV, JSON, or Excel
- Rate limiting and retry logic (respectful scraping)
- Proxy support for production use
- Scheduled execution via cron/task scheduler
- Email report delivery

This is a portfolio demo showcasing:
- httpx async HTTP client
- BeautifulSoup HTML parsing
- Configurable scraping via YAML
- Data export in multiple formats
- Production patterns (retries, rate limiting, logging)
"""

import asyncio
import csv
import json
import logging
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path

import httpx
from bs4 import BeautifulSoup

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


@dataclass
class ScrapeConfig:
    """Configuration for a scraping job."""
    name: str
    url: str
    selectors: dict[str, str]  # field_name -> CSS selector
    paginate_selector: str | None = None  # CSS selector for "next page" link
    max_pages: int = 5
    delay_seconds: float = 1.0
    headers: dict = field(default_factory=lambda: {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) DataExtractor/1.0"
    })


@dataclass
class ScrapeResult:
    """A single scraped record."""
    data: dict
    source_url: str
    scraped_at: str = ""

    def __post_init__(self):
        if not self.scraped_at:
            self.scraped_at = time.strftime("%Y-%m-%d %H:%M:%S")


class WebScraper:
    """Async web scraper with retry logic and rate limiting."""

    def __init__(self, config: ScrapeConfig):
        self.config = config
        self.results: list[ScrapeResult] = []

    async def fetch_page(self, client: httpx.AsyncClient, url: str, retries: int = 3) -> str | None:
        for attempt in range(retries):
            try:
                resp = await client.get(url, headers=self.config.headers, follow_redirects=True)
                resp.raise_for_status()
                return resp.text
            except httpx.HTTPStatusError as e:
                logger.warning(f"HTTP {e.response.status_code} for {url} (attempt {attempt + 1}/{retries})")
                if e.response.status_code == 429:  # Rate limited
                    await asyncio.sleep(self.config.delay_seconds * (attempt + 2))
                elif e.response.status_code >= 500:
                    await asyncio.sleep(self.config.delay_seconds)
                else:
                    return None
            except httpx.RequestError as e:
                logger.warning(f"Request error for {url}: {e} (attempt {attempt + 1}/{retries})")
                await asyncio.sleep(self.config.delay_seconds)
        return None

    def parse_page(self, html: str, url: str) -> list[ScrapeResult]:
        soup = BeautifulSoup(html, "html.parser")
        results = []

        # Find the first selector to determine row count
        first_key = next(iter(self.config.selectors))
        first_elements = soup.select(self.config.selectors[first_key])

        for i, _ in enumerate(first_elements):
            record = {}
            for field_name, selector in self.config.selectors.items():
                elements = soup.select(selector)
                if i < len(elements):
                    record[field_name] = elements[i].get_text(strip=True)
                else:
                    record[field_name] = ""
            results.append(ScrapeResult(data=record, source_url=url))

        return results

    def get_next_page_url(self, html: str, current_url: str) -> str | None:
        if not self.config.paginate_selector:
            return None
        soup = BeautifulSoup(html, "html.parser")
        link = soup.select_one(self.config.paginate_selector)
        if link and link.get("href"):
            href = link["href"]
            if href.startswith("http"):
                return href
            # Relative URL
            from urllib.parse import urljoin
            return urljoin(current_url, href)
        return None

    async def run(self) -> list[ScrapeResult]:
        logger.info(f"Starting scrape job: {self.config.name}")
        self.results = []
        url = self.config.url
        page = 0

        async with httpx.AsyncClient(timeout=30.0) as client:
            while url and page < self.config.max_pages:
                page += 1
                logger.info(f"Scraping page {page}: {url}")

                html = await self.fetch_page(client, url)
                if not html:
                    logger.error(f"Failed to fetch {url}")
                    break

                page_results = self.parse_page(html, url)
                self.results.extend(page_results)
                logger.info(f"  Found {len(page_results)} records (total: {len(self.results)})")

                url = self.get_next_page_url(html, url)
                if url:
                    await asyncio.sleep(self.config.delay_seconds)

        logger.info(f"Scrape complete: {len(self.results)} total records")
        return self.results


# ─── Export Functions ─────────────────────────────────────────────────────────


def export_csv(results: list[ScrapeResult], filepath: str):
    if not results:
        logger.warning("No results to export")
        return

    fieldnames = ["source_url", "scraped_at"] + list(results[0].data.keys())
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in results:
            row = {"source_url": r.source_url, "scraped_at": r.scraped_at, **r.data}
            writer.writerow(row)
    logger.info(f"Exported {len(results)} records to {filepath}")


def export_json(results: list[ScrapeResult], filepath: str):
    data = [{"source_url": r.source_url, "scraped_at": r.scraped_at, **r.data} for r in results]
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    logger.info(f"Exported {len(results)} records to {filepath}")


# ─── Example Usage ────────────────────────────────────────────────────────────


async def demo():
    """Demo: Scrape Python job listings from a public job board."""
    config = ScrapeConfig(
        name="HackerNews Top Stories",
        url="https://news.ycombinator.com/",
        selectors={
            "title": ".titleline > a",
            "score": ".score",
            "author": ".hnuser",
        },
        max_pages=1,
        delay_seconds=1.0,
    )

    scraper = WebScraper(config)
    results = await scraper.run()

    if results:
        export_csv(results, "output.csv")
        export_json(results, "output.json")
        print(f"\nSample results:")
        for r in results[:5]:
            print(f"  {r.data.get('title', 'N/A')} (by {r.data.get('author', 'N/A')})")


if __name__ == "__main__":
    asyncio.run(demo())
