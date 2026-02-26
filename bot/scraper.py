# bot/scraper.py
import asyncio
from playwright.async_api import async_playwright
from playwright_stealth import Stealth
from bs4 import BeautifulSoup

_SEMAPHORE = asyncio.Semaphore(2)  # cap concurrent browser launches

BLOCK_INDICATORS = [
    "sign in",
    "log in",
    "create an account",
    "captcha",
    "verify you are human",
    "access denied",
    "enable javascript",
    "please enable cookies",
]


async def scrape_job_url(url: str) -> str | None:
    """
    Attempt to scrape a job posting URL using headless Playwright with stealth.
    Returns extracted plain text on success, or None if blocked/empty/failed.
    Caps concurrent browser instances at 2 to limit RAM usage.
    """
    async with _SEMAPHORE:
        try:
            async with Stealth().use_async(async_playwright()) as p:
                browser = await p.chromium.launch(headless=True)
                context = await browser.new_context(
                    user_agent=(
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/121.0.0.0 Safari/537.36"
                    )
                )
                page = await context.new_page()
                try:
                    # Use domcontentloaded (not networkidle) to avoid SPA timeout
                    await page.goto(url, wait_until="domcontentloaded", timeout=15_000)
                    await page.wait_for_timeout(2000)
                    html = await page.content()
                finally:
                    await browser.close()
        except Exception:
            return None

    return _extract_job_text(html)


def _extract_job_text(html: str) -> str | None:
    """Parse HTML and return clean job description text, or None if blocked/empty."""
    soup = BeautifulSoup(html, "lxml")
    body_text = soup.get_text(separator=" ", strip=True).lower()

    # Detect login walls, CAPTCHAs, and anti-bot blocks by content inspection
    if any(indicator in body_text for indicator in BLOCK_INDICATORS):
        return None

    # Detect essentially empty pages
    if len(body_text.strip()) < 200:
        return None

    # Prefer <main> > <article> > <body> to strip nav/footer boilerplate
    main = soup.find("main") or soup.find("article") or soup.find("body")
    if not main:
        return None

    text = main.get_text(separator="\n", strip=True)
    return text if len(text) >= 200 else None
