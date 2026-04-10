import os
from datetime import datetime, timezone, timedelta

import praw
import prawcore

from .config_manager import load_sources
from .seen_tracker import is_seen


def fetch_reddit() -> dict:
    client_id = os.environ.get("REDDIT_CLIENT_ID", "")
    client_secret = os.environ.get("REDDIT_CLIENT_SECRET", "")
    user_agent = os.environ.get("REDDIT_USER_AGENT", "ai-daily-digest:v1.0")

    if not client_id or not client_secret:
        return {
            "items": [],
            "new_count": 0,
            "error": "REDDIT_CLIENT_ID or REDDIT_CLIENT_SECRET not set. Register at https://www.reddit.com/prefs/apps",
            "fetched_at": _now(),
        }

    config = load_sources()
    subreddits = config.get("subreddits", [])
    score_threshold = config.get("reddit_score_threshold", 10)
    post_limit = config.get("reddit_post_limit", 25)

    if not subreddits:
        return {"items": [], "new_count": 0, "error": "No subreddits configured", "fetched_at": _now()}

    try:
        reddit = praw.Reddit(
            client_id=client_id,
            client_secret=client_secret,
            user_agent=user_agent,
        )
        items = _collect(reddit, subreddits, score_threshold, post_limit)
        return {"items": items, "new_count": len(items), "error": None, "fetched_at": _now()}

    except prawcore.exceptions.OAuthException as e:
        return {"items": [], "new_count": 0, "error": f"Reddit auth failed: {e}", "fetched_at": _now()}
    except prawcore.exceptions.ResponseException as e:
        if e.response.status_code == 429:
            return {"items": [], "new_count": 0, "error": "Reddit rate limited (429)", "fetched_at": _now()}
        return {"items": [], "new_count": 0, "error": f"Reddit API error: {e}", "fetched_at": _now()}
    except Exception as e:
        return {"items": [], "new_count": 0, "error": str(e), "fetched_at": _now()}


def _collect(reddit: praw.Reddit, subreddits: list[str], score_threshold: int, post_limit: int) -> list[dict]:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    combined_name = "+".join(subreddits)
    items = []
    seen_ids: set[str] = set()

    try:
        sub = reddit.subreddit(combined_name)
        posts = list(sub.top(time_filter="day", limit=post_limit))
    except prawcore.exceptions.ResponseException as e:
        if e.response.status_code == 429:
            return items
        raise

    for submission in posts:
        if submission.id in seen_ids:
            continue
        if submission.score < score_threshold:
            continue
        created_utc = datetime.fromtimestamp(submission.created_utc, tz=timezone.utc)
        if created_utc < cutoff:
            continue
        if is_seen("reddit", submission.id):
            continue
        if submission.selftext in ("[deleted]", "[removed]"):
            continue

        seen_ids.add(submission.id)
        items.append({
            "id": submission.id,
            "subreddit": str(submission.subreddit),
            "title": submission.title,
            "url": submission.url,
            "score": submission.score,
            "num_comments": submission.num_comments,
            "created_utc": created_utc.isoformat(),
            "selftext": submission.selftext[:2000] if submission.is_self else "",
            "permalink": f"https://reddit.com{submission.permalink}",
        })

    return items


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
