# Web Data Extractor — Automated Scraping Tool

A configurable web scraper with async HTTP, pagination, retry logic, and multi-format export. Point it at any website, define CSS selectors, and get structured data out.

## Features

- **Configurable via dataclass** — URL, CSS selectors, pagination, rate limits
- **Async HTTP** — Fast scraping with httpx (non-blocking I/O)
- **Retry logic** — Handles 429 rate limits, 5xx errors, and timeouts gracefully
- **Pagination** — Follows "next page" links automatically
- **Multi-format export** — CSV, JSON (Excel via pandas extension)
- **Rate limiting** — Configurable delay between requests (respectful scraping)
- **Production-ready** — Structured logging, error handling, clean architecture

## Tech Stack

- Python 3.11+ / asyncio
- httpx (async HTTP client)
- BeautifulSoup4 (HTML parsing)
- Dataclass-based configuration

## Setup

```bash
pip install httpx beautifulsoup4
python scraper.py
```

## Usage

```python
config = ScrapeConfig(
    name="Product Prices",
    url="https://example.com/products",
    selectors={
        "name": ".product-title",
        "price": ".product-price",
        "rating": ".star-rating",
    },
    paginate_selector="a.next-page",
    max_pages=10,
    delay_seconds=2.0,
)

scraper = WebScraper(config)
results = await scraper.run()
export_csv(results, "products.csv")
```

## Architecture

```
scraper.py
├── ScrapeConfig (job definition)
├── ScrapeResult (structured output)
├── WebScraper (async engine)
│   ├── fetch_page() — HTTP with retries
│   ├── parse_page() — CSS selector extraction
│   └── get_next_page_url() — pagination
└── Exporters (CSV, JSON)
```

Designed to be embedded in larger pipelines or run standalone.
