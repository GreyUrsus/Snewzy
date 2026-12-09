"""Config loader module - reads and validates config.json"""

import json
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List


class SiteConfig(BaseModel):
    """Configuration for a single news source."""
    name: str
    rss_url: str
    priority_boost: bool = False
    # True for feeds that are always on the site's focus (e.g. an AI-only
    # research feed), so their items skip the focus_topics check below.
    on_topic: bool = False

# Title phrases that mark shopping posts (coupons, sales), not news.
# Matched case-insensitively as plain substrings, so keep them specific:
# "sale" alone would also hit "wholesale" or "Salesforce".
DEFAULT_EXCLUDE_TITLES = (
    "coupon", "promo code", "discount code",
    "black friday", "cyber monday", "cyber week", "prime day",
    "percent off", "% off", "sale:",
)


class KeywordsConfig(BaseModel):
    """Keyword lists organized by priority."""
    priority_1: list[str] = Field(default_factory=list)
    priority_2: list[str] = Field(default_factory=list)
    priority_3: list[str] = Field(default_factory=list)
    # Articles whose title contains any of these words are never saved or
    # shown on the website: shopping coupon and sale posts from some feeds.
    exclude_titles: list[str] = Field(
        default_factory=lambda: list(DEFAULT_EXCLUDE_TITLES)
    )
    # Site focus (added 2026-12-08): when this list has words, an article is
    # only saved if its title or feed text has at least one of them as a whole
    # word or phrase (case ignored). Empty list = no focus filter.
    focus_topics: list[str] = Field(default_factory=list)

class APIConfig(BaseModel):
    """AI service configuration. Summaries come from the Claude API."""
    provider: str = "anthropic"
    # Claude model that writes the summaries
    model: str = "claude-haiku-5-5"
    # Left over from the Ollama days. Ignored, kept so old config files still load.
    local_model: str = ""
    endpoint: str = ""

class SettingsConfig(BaseModel):
    """Application behavior settings."""
    scan_interval_hours: int = 6
    max_articles_per_scan: int = 50
    # Only stories published within this many days go to the website, so
    # the "Breaking News" panel never shows months-old items.
    export_max_age_days: int = 7
    # Folder of the Grey Ursus website (the one `wrangler deploy` runs in).
    # The export writes data/latest_news.json inside it and the deploy step
    # deploys the same folder, so the two can't drift apart.
    # Empty = keep the old behaviour (sibling "website" folder for the export,
    # /mnt/artifacts/grey_ursus_consulting/website for the deploy).
    website_dir: str = ""

class AppConfig(BaseModel):
    """Root configuration container."""
    whitelist_sites: list[SiteConfig]
    keywords: KeywordsConfig
    api: APIConfig
    settings: SettingsConfig

    
def load_config(config_path: str = None) -> AppConfig:
    """Load and validate configuration from JSON file.
    
    Args:
        config_path: Path to config file. If None, looks in project root.
    
    Returns:
        AppConfig: Validated configuration object.
    """
    #if no path provided, navigate from this file to project root
    if config_path is None:
        #__file__ is this file's location
        #.parent = modules/
        #.parent = new_hub/
        #.parent = snewzy/(project root)
        config_path = Path(__file__).parent.parent.parent/"config.json"

    #Convert to Path object if string was passed
    config_path = Path(config_path)

    #Check if file exists (helpful error message if not)
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")
    
    #Open and read the JSON file
    with open(config_path, "r", encoding="utf-8") as f:
        raw_data = json.load(f)

    #Validate and convert to Pydantic model
    config = AppConfig.model_validate(raw_data)

    return config

#Test code (runs only when executing this file directly)
if __name__ == "__main__":
    try:
        config = load_config()
        print("Config loaded successfully!")
        print(f"Sites: {len(config.whitelist_sites)}")
        print(f"Priority 1 keywords: {config.keywords.priority_1}")
    except Exception as e:
        print(f"Error: {e}")