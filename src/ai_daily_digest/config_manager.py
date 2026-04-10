import json
import os
from pathlib import Path


def _project_root() -> Path:
    # src/ai_daily_digest/config_manager.py → project root is 3 levels up
    return Path(__file__).parent.parent.parent


def get_config_dir() -> Path:
    override = os.environ.get("CONFIG_DIR")
    return Path(override) if override else _project_root() / "config"


def get_cache_dir() -> Path:
    override = os.environ.get("CACHE_DIR")
    p = Path(override) if override else _project_root() / "cache"
    p.mkdir(parents=True, exist_ok=True)
    return p


_DEFAULT_SOURCES = {
    "email_senders": [],
    "subreddits": [],
    "twitter_accounts": [],
    "nitter_instances": [
        "https://nitter.net",
        "https://nitter.privacydev.net",
        "https://nitter.poast.org",
        "https://nitter.1d4.us",
        "https://nitter.kavin.rocks",
    ],
    "reddit_score_threshold": 10,
    "reddit_post_limit": 25,
    "seen_items_max_age_days": 30,
}

_MUTABLE_SECTIONS = {"email_senders", "subreddits", "twitter_accounts", "nitter_instances"}


def load_sources() -> dict:
    path = get_config_dir() / "sources.json"
    if not path.exists():
        return dict(_DEFAULT_SOURCES)
    with open(path) as f:
        return json.load(f)


def save_sources(data: dict) -> None:
    path = get_config_dir() / "sources.json"
    tmp = path.with_suffix(".json.tmp")
    with open(tmp, "w") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)


def update_sources(section: str, action: str, value: str) -> dict:
    if section not in _MUTABLE_SECTIONS:
        raise ValueError(f"Unknown section '{section}'. Valid sections: {sorted(_MUTABLE_SECTIONS)}")
    if action not in ("add", "remove"):
        raise ValueError(f"Unknown action '{action}'. Use 'add' or 'remove'.")

    config = load_sources()
    lst = config.setdefault(section, [])

    if action == "add":
        if value not in lst:
            lst.append(value)
    else:
        config[section] = [v for v in lst if v != value]

    save_sources(config)
    return config


def _empty_seen() -> dict:
    return {
        "email_message_ids": {},
        "reddit_post_ids": {},
        "twitter_tweet_ids": {},
        "_meta": {"schema_version": 1, "last_trimmed": None},
    }


def load_seen() -> dict:
    path = get_config_dir() / "seen_items.json"
    if not path.exists():
        return _empty_seen()
    try:
        with open(path) as f:
            return json.load(f)
    except json.JSONDecodeError:
        bak = path.with_suffix(".json.bak")
        path.rename(bak)
        return _empty_seen()


def save_seen(data: dict) -> None:
    path = get_config_dir() / "seen_items.json"
    tmp = path.with_suffix(".json.tmp")
    with open(tmp, "w") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)
