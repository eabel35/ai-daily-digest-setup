import json
import os
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

# Load .env from project root before anything else
load_dotenv(Path(__file__).parent.parent.parent / ".env")

from .config_manager import (  # noqa: E402
    get_cache_dir,
    load_sources,
    load_seen,
    update_sources,
)
from .email_sender import send_digest_email as _send_email  # noqa: E402
from .gmail_fetcher import fetch_emails  # noqa: E402
from .reddit_fetcher import fetch_reddit  # noqa: E402
from .seen_tracker import mark_seen  # noqa: E402
from .twitter_fetcher import fetch_twitter  # noqa: E402

mcp = FastMCP("ai-daily-digest")

# ---------------------------------------------------------------------------
# Data collection tools (1 AM agent)
# ---------------------------------------------------------------------------

@mcp.tool()
def fetch_email_digests() -> dict:
    """Fetch new email digests from configured Gmail senders via IMAP.
    Only returns items not previously seen. Call mark_items_seen after processing."""
    try:
        return fetch_emails()
    except Exception as e:
        return {"items": [], "new_count": 0, "error": str(e), "fetched_at": _now()}


@mcp.tool()
def fetch_reddit_posts() -> dict:
    """Fetch top Reddit posts from configured subreddits (last 24 hours, score-filtered).
    Only returns items not previously seen. Call mark_items_seen after processing."""
    try:
        return fetch_reddit()
    except Exception as e:
        return {"items": [], "new_count": 0, "error": str(e), "fetched_at": _now()}


@mcp.tool()
def fetch_twitter_posts() -> dict:
    """Fetch recent tweets from configured accounts via Nitter RSS feeds.
    Only returns items not previously seen. Falls back through multiple nitter instances.
    Call mark_items_seen after processing."""
    try:
        return fetch_twitter()
    except Exception as e:
        return {"items": [], "new_count": 0, "failures": [], "error": str(e), "fetched_at": _now()}


@mcp.tool()
def save_raw_data(data: dict) -> dict:
    """Save collected raw data to the daily cache file (cache/daily_raw_data.json).
    The data dict should contain 'email', 'reddit', and 'twitter' sections plus '_meta'.
    Overwrites any existing cache."""
    try:
        cache_dir = get_cache_dir()
        path = cache_dir / "daily_raw_data.json"
        tmp = path.with_suffix(".json.tmp")

        if "_meta" not in data:
            data["_meta"] = {}
        data["_meta"].setdefault("collected_at", _now())
        data["_meta"]["schema_version"] = 1

        with open(tmp, "w") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, path)

        return {"saved": True, "path": str(path), "size_bytes": path.stat().st_size}
    except Exception as e:
        return {"saved": False, "error": str(e)}


@mcp.tool()
def mark_items_seen(source_type: str, item_ids: list[str]) -> dict:
    """Mark items as seen to prevent re-processing in future runs.
    source_type must be 'email', 'reddit', or 'twitter'.
    item_ids: list of message IDs / post IDs / tweet IDs."""
    try:
        return mark_seen(source_type, item_ids)
    except Exception as e:
        return {"marked": 0, "error": str(e)}


# ---------------------------------------------------------------------------
# Digest compilation tools (6 AM agent)
# ---------------------------------------------------------------------------

@mcp.tool()
def load_raw_data() -> dict:
    """Load the daily cache file written by the 1 AM collection agent.
    Returns the full raw data dict, or {'error': 'no_cache'} if not found."""
    try:
        path = get_cache_dir() / "daily_raw_data.json"
        if not path.exists():
            return {"error": "no_cache", "message": "No cache file found. The 1 AM collection agent may not have run yet."}
        with open(path) as f:
            return json.load(f)
    except Exception as e:
        return {"error": str(e)}


@mcp.tool()
def send_digest_email(subject: str, html_body: str) -> dict:
    """Send the compiled digest email via Gmail SMTP.
    subject: Email subject line (e.g. 'AI Daily Digest — Friday, April 11 2026')
    html_body: Complete HTML email body with inline CSS only (no <style> blocks, table layout for Outlook compat)
    Recipients are taken from DIGEST_RECIPIENTS env var or default to eric.abel35@gmail.com and eric.abel@clearwayenergy.com"""
    try:
        return _send_email(subject, html_body)
    except Exception as e:
        return {"sent": False, "error": str(e)}


@mcp.tool()
def clear_raw_cache() -> dict:
    """Delete the daily cache file after the digest has been sent successfully.
    Call this at the end of the 6 AM agent run."""
    try:
        path = get_cache_dir() / "daily_raw_data.json"
        if path.exists():
            path.unlink()
            return {"cleared": True}
        return {"cleared": False, "message": "Cache file did not exist"}
    except Exception as e:
        return {"cleared": False, "error": str(e)}


# ---------------------------------------------------------------------------
# Configuration management tools
# ---------------------------------------------------------------------------

@mcp.tool()
def get_sources_config() -> dict:
    """Return the current sources configuration (email senders, subreddits, Twitter accounts, nitter instances)."""
    try:
        return load_sources()
    except Exception as e:
        return {"error": str(e)}


@mcp.tool()
def update_sources_config(section: str, action: str, value: str) -> dict:
    """Add or remove a value from a sources config section.
    section: 'email_senders', 'subreddits', 'twitter_accounts', or 'nitter_instances'
    action: 'add' or 'remove'
    value: the string to add or remove (e.g. 'newsletter@example.com' or 'MachineLearning')
    Returns the full updated config."""
    try:
        return update_sources(section, action, value)
    except ValueError as e:
        return {"error": str(e)}
    except Exception as e:
        return {"error": str(e)}


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    mcp.run()


if __name__ == "__main__":
    main()
