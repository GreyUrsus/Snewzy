"""Fetcher module - downloads and processes RSS feeds."""

import re
import feedparser
from typing import List, Tuple, Dict
from datetime import datetime
from .database import insert_article, article_exists
from .dates import entry_published_iso
from .config_loader import AppConfig, SiteConfig, KeywordsConfig



def fetch_feed(url: str) -> List[dict]:
    """Download and parse an RSS feed.

    Args:
        url: The RSS feed URL to fetch

    Returns:
        List of article dictionaries from the feed
    """
    try:
        parsed = feedparser.parse(
            url,
            request_headers={"User-Agent": "Mozilla/5.0 (compatible; Snewzy/1.0; +https://github.com/)"},
        )
        return parsed.entries
    except Exception as e:
        print(f"Error fetching feed {url}: {e}")
    return []

def calculate_priority(title: str, content: str, keywords) -> int:
    """Determine article priority based on keyword matches."""
    text = (title + " " + content).lower()

    for keyword in keywords.priority_1:
        if keyword.lower() in text:
            return 1
    
    # Check if site has priority_boost set (overriding all else)
    return 2  # General news

def is_excluded(title: str, keywords) -> bool:
    """True when the title has a word from keywords.exclude_titles (e.g. "coupon")."""
    lowered = title.lower()
    return any(word.lower() in lowered for word in getattr(keywords, "exclude_titles", []))

def is_on_topic(title: str, content: str, keywords) -> bool:
    """True when the article matches the site focus (keywords.focus_topics).

    Words must match whole ("ai" matches "AI startup" but not "said"), case
    ignored. An empty focus list means every article is on topic.
    """
    topics = getattr(keywords, "focus_topics", []) or []
    if not topics:
        return True
    text = f"{title} {content}".lower()
    for term in topics:
        # \b on both sides = whole word or phrase; re.escape keeps "s&p" literal
        if re.search(r"\b" + re.escape(term.lower()) + r"\b", text):
            return True
    return False

def process_site(site: SiteConfig, keywords, max_articles: int) -> Tuple[int, int]:
    """Process a single news site.

    Args:
        site: SiteConfig with RSS URL and metadata
        keywords: KeywordsConfig for priority calculation
        max_articles: Maximum articles to process from this site

    Returns:
        Tuple of (articles_added, articles_skipped)
    """
    print(f"  Fetching from {site.name}...")
    entries = fetch_feed(site.rss_url)

    added = 0
    skipped = 0

    for entry in entries[:max_articles]:
        title = entry.get("title", "No Title")
        url = entry.get("link", "")
        # Store the date as ISO 8601 UTC text (see dates.py) so that sorting
        # by published_date really means newest first.
        published = entry_published_iso(entry)
        content = entry.get("summary", "") or entry.get("description", "")
        
        if not url:
            continue
        if is_excluded(title, keywords):
            # Shopping/coupon posts: don't save, summarize or show them
            skipped += 1
            continue
        if not site.on_topic and not is_on_topic(title, content, keywords):
            # Off the site's focus (AI, finance, tech culture): don't save,
            # summarize or show it, which also saves summary costs.
            skipped += 1
            continue
        if article_exists(url):
            skipped += 1
            continue
        if site.priority_boost:
            priority = 1
        else:
            priority = calculate_priority(title, content, keywords)

        inserted = insert_article(
            title=title,
            source=site.name,
            url=url,
            published_date=published,
            content=content,
            priority=priority
        )

        if inserted:
            added += 1
    return added, skipped

def run_fetcher(config: AppConfig)-> dict:
    """Main entry point - fetchs from all configured sites.

    Args:
        config: AppConfig with sites, keywords, and settings

    Returns:
        dict with statistics: total sites, articles added, articles skipped
    """
    stats = {"sites": 0, "added": 0, "skipped": 0}

    for site in config.whitelist_sites:
        stats["sites"] += 1
        added, skipped, = process_site(
            site,
            config.keywords,
            config.settings.max_articles_per_scan
        )
        stats["added"] += added
        stats["skipped"] += skipped
    return stats


#Test code
if __name__ == "__main__":
    from .config_loader import load_config

    config = load_config()
    results = run_fetcher(config)
    print(f"\nFetch complete!")
    print(f"Sites processed: {results['sites']}")
    print(f"Articles added: {results['added']}")
    print(f"Articles skipped: {results['skipped']}")