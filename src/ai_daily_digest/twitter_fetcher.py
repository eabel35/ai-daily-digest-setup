import re
import time
from datetime import datetime, timezone, timedelta

import feedparser
import httpx

from .config_manager import load_sources
from .seen_tracker import is_seen


def fetch_twitter() -> dict:
    config = load_sources()
    accounts = config.get("twitter_accounts", [])
    instances = config.get("nitter_instances", [])

    if not accounts:
        return {"items": [], "new_count": 0, "failures": [], "error": "No twitter_accounts configured", "fetched_at": _now()}
    if not instances:
        return {"items": [], "new_count": 0, "failures": [], "error": "No nitter_instances configured", "fetched_at": _now()}

    items = []
    failures = []
    dead_instances: set[str] = set()

    for account in accounts:
        result = _fetch_account(account, instances, dead_instances)
        if result is None:
            failures.append({"account": account, "error": "all_nitter_instances_failed"})
        else:
            items.extend(result)

    return {
        "items": items,
        "new_count": len(items),
        "failures": failures,
        "error": None,
        "fetched_at": _now(),
    }


def _fetch_account(username: str, instances: list[str], dead_instances: set[str]) -> list[dict] | None:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)

    for instance in instances:
        if instance in dead_instances:
            continue

        url = f"{instance}/{username}/rss"
        feed = _try_fetch_rss(url)

        if feed is None:
            dead_instances.add(instance)
            continue

        # Good instance — parse entries
        account_items = []
        for entry in feed.entries:
            tweet_id = _extract_tweet_id(entry.id)
            if not tweet_id:
                continue

            pub_dt = _parse_published(entry)
            if pub_dt and pub_dt < cutoff:
                continue

            if is_seen("twitter", tweet_id):
                continue

            account_items.append({
                "tweet_id": tweet_id,
                "account": username,
                "text": entry.get("title", ""),
                "published_utc": pub_dt.isoformat() if pub_dt else None,
                "url": f"https://twitter.com/{username}/status/{tweet_id}",
                "nitter_url": entry.get("link", url),
            })

        return account_items

    return None  # all instances failed or dead


def _try_fetch_rss(url: str) -> feedparser.FeedParserDict | None:
    try:
        resp = httpx.get(
            url,
            timeout=10.0,
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (compatible; ai-daily-digest/1.0)"},
        )
        if resp.status_code != 200:
            return None
        feed = feedparser.parse(resp.text)
        # bozo=True means malformed XML; empty entries means the instance is broken/blocking
        if feed.bozo or not feed.entries:
            return None
        return feed
    except (httpx.TimeoutException, httpx.ConnectError, httpx.HTTPError):
        return None


def _extract_tweet_id(entry_id: str) -> str | None:
    match = re.search(r"/status/(\d+)", entry_id)
    if match:
        return match.group(1)
    # Fallback: last path segment stripped of fragment
    part = entry_id.rstrip("/").split("/")[-1].split("#")[0]
    return part if part.isdigit() else None


def _parse_published(entry) -> datetime | None:
    if entry.get("published_parsed"):
        try:
            t = entry.published_parsed
            return datetime(*t[:6], tzinfo=timezone.utc)
        except Exception:
            pass
    return None


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
