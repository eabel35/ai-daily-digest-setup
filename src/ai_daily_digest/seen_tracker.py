from datetime import datetime, timezone, timedelta
from .config_manager import load_seen, save_seen, load_sources

_SOURCE_MAP = {
    "email": "email_message_ids",
    "reddit": "reddit_post_ids",
    "twitter": "twitter_tweet_ids",
}


def is_seen(source: str, item_id: str) -> bool:
    key = _SOURCE_MAP.get(source)
    if not key:
        return False
    data = load_seen()
    return item_id in data.get(key, {})


def mark_seen(source: str, item_ids: list[str]) -> dict:
    key = _SOURCE_MAP.get(source)
    if not key:
        raise ValueError(f"Unknown source '{source}'. Use: {list(_SOURCE_MAP)}")

    data = load_seen()
    now_str = datetime.now(timezone.utc).isoformat()
    bucket = data.setdefault(key, {})
    for item_id in item_ids:
        bucket[item_id] = now_str

    max_days = load_sources().get("seen_items_max_age_days", 30)
    data = _trim(data, max_days)
    save_seen(data)

    total = sum(len(data.get(k, {})) for k in _SOURCE_MAP.values())
    return {"marked": len(item_ids), "total_tracked": total}


def _trim(data: dict, max_days: int) -> dict:
    cutoff = datetime.now(timezone.utc) - timedelta(days=max_days)
    for key in _SOURCE_MAP.values():
        bucket = data.get(key, {})
        data[key] = {
            k: v for k, v in bucket.items()
            if _parse_ts(v) >= cutoff
        }
    data.setdefault("_meta", {})["last_trimmed"] = datetime.now(timezone.utc).isoformat()
    return data


def _parse_ts(ts_str: str) -> datetime:
    try:
        return datetime.fromisoformat(ts_str)
    except (ValueError, TypeError):
        return datetime.min.replace(tzinfo=timezone.utc)
