# AI Daily Digest

MCP server for Claude Desktop that collects AI industry news from Gmail, Reddit, and Twitter/X, then sends a daily digest email.

**Two scheduled agents:**
- **1:00 AM** — data collection (Gmail, Reddit, Twitter → local cache)
- **6:00 AM** — digest compilation + email send (Claude reads cache, writes HTML email, sends)

---

## Prerequisites

- macOS Sequoia
- Python 3.13
- [uv](https://docs.astral.sh/uv/) — install: `curl -LsSf https://astral.sh/uv/install.sh | sh`
- Claude Desktop (latest)
- Gmail account with 2-Step Verification enabled
- Reddit developer account (free)

---

## 1. Install

```bash
git clone <repo-url> ~/path/to/ai-daily-digest
cd ~/path/to/ai-daily-digest
uv sync
```

---

## 2. Gmail App Password

1. Go to [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)
2. Click **Create app password**, name it `ai-daily-digest`
3. Copy the 16-character password (shown once)
4. Add it to your `.env`:
   ```
   GMAIL_APP_PASSWORD=xxxx xxxx xxxx xxxx
   ```

> 2-Step Verification must be on for app passwords to work.

---

## 3. Reddit API Credentials

1. Go to [reddit.com/prefs/apps](https://www.reddit.com/prefs/apps)
2. Scroll to **Developed Applications** → click **create another app**
3. Fill in:
   - **Name**: `ai-daily-digest`
   - **Type**: select **script**
   - **Redirect URI**: `http://localhost:8080`
4. Click **Create app**
5. Copy credentials:
   - **client_id**: the string under the app name (looks like `AbCdEf1234567`)
   - **client_secret**: the `secret` field
6. Add to your `.env`:
   ```
   REDDIT_CLIENT_ID=AbCdEf1234567
   REDDIT_CLIENT_SECRET=your_secret_here
   REDDIT_USER_AGENT=ai-daily-digest:v1.0 (by /u/your_reddit_username)
   ```

---

## 4. Configure `.env`

```bash
cp .env.example .env
```

Edit `.env` with your credentials and timezone:

```env
GMAIL_ADDRESS=eric.abel35@gmail.com
GMAIL_APP_PASSWORD=xxxx xxxx xxxx xxxx
REDDIT_CLIENT_ID=your_client_id
REDDIT_CLIENT_SECRET=your_client_secret
REDDIT_USER_AGENT=ai-daily-digest:v1.0 (by /u/your_username)
DIGEST_TIMEZONE=America/New_York
```

---

## 5. Configure Claude Desktop

Edit `~/Library/Application Support/Claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "ai-daily-digest": {
      "command": "/Users/YOUR_USERNAME/.local/bin/uv",
      "args": [
        "run",
        "--project", "/Users/YOUR_USERNAME/path/to/ai-daily-digest",
        "--no-dev",
        "python", "-m", "ai_daily_digest.server"
      ]
    }
  }
}
```

Replace `YOUR_USERNAME` and the project path with your actual values.

> **Tip**: Find your uv path with `which uv`. Claude Desktop may not inherit your full PATH, so the absolute path is required.

Restart Claude Desktop. You should see `ai-daily-digest` in the MCP server list with 10 tools available.

---

## 6. Test Manually

In Claude Desktop, try:

> "Use the ai-daily-digest tools to fetch my email digests and tell me what came in."

Then:

> "Use the ai-daily-digest tools to fetch Reddit posts from the configured subreddits."

---

## 7. Set Up Scheduled Agents

Use the `/schedule` skill in Claude Code to create two recurring agents.

**Agent 1 — Data Collection (1:00 AM):**
```
Use the ai-daily-digest MCP tools to collect all data:
1. Call fetch_email_digests and note any errors
2. Call fetch_reddit_posts and note any errors
3. Call fetch_twitter_posts and note any failures
4. Call save_raw_data with all three results combined into one dict with 'email', 'reddit', and 'twitter' keys plus a '_meta' key containing a 'collection_errors' list
5. Call mark_items_seen for emails (source_type='email', item_ids from email items' message_id field)
6. Call mark_items_seen for reddit (source_type='reddit', item_ids from reddit items' id field)
7. Call mark_items_seen for twitter (source_type='twitter', item_ids from twitter items' tweet_id field)
Report the count of new items per source and any errors.
```

**Agent 2 — Digest Compilation + Send (6:00 AM):**
```
Compile and send the AI daily digest email:
1. Call load_raw_data — if error 'no_cache', stop and report that the collection agent likely failed
2. Review all collected items as an AI solutions architect writing for yourself
3. Content priority order: Claude/Anthropic first (most detail), then OpenAI/Google, then general AI industry, then business, then engineering principles
4. Compile a complete HTML email digest with ALL of these sections (use inline CSS only, table-based layout for Outlook compatibility, no flexbox, no <style> blocks):
   - Top Story of the Day (single most important development with enterprise SA framing)
   - Claude & Anthropic (dedicated detailed section: new features, Claude Code workflows, proven use cases)
   - OpenAI & Google AI (model releases, tooling, API changes)
   - AI Industry & Business Applications (enterprise adoption, new integrations like M365/Slack connectors)
   - Newsletter Highlights (one card per email newsletter received, 3-5 bullets each, labeled by source name)
   - Community & Builder Chatter (Reddit top posts clustered by topic + notable tweets grouped by theme)
   - Tools & Releases (new models, tools, papers, open-source repos from all sources)
   - Business Briefing (general market/business news from digests relevant to enterprise tech decisions)
   - Architecture & Engineering Principles (patterns and best practices surfaced from digests)
   - Recommended Actions (2-3 practical suggestions for a solutions architect)
   - Footer with source counts and any collection errors noted
5. Call send_digest_email with subject "AI Daily Digest — [Day], [Date]" and the HTML body
6. If email sent successfully, call clear_raw_cache
7. Report: sent/failed, recipients, key topics covered today
```

---

## Managing Sources

Add or remove sources at any time using the MCP tools in Claude Desktop:

```
"Add newsletter@example.com to my email digest sources"
→ update_sources_config(section='email_senders', action='add', value='newsletter@example.com')

"Remove LocalLLaMA from the subreddits"
→ update_sources_config(section='subreddits', action='remove', value='LocalLLaMA')

"Add @sama to Twitter accounts"
→ update_sources_config(section='twitter_accounts', action='add', value='sama')
```

Or edit `config/sources.json` directly.

---

## Troubleshooting

**MCP server doesn't appear in Claude Desktop**
- Check the absolute path to `uv` in the config — run `which uv` in Terminal
- Check the project path is correct
- Restart Claude Desktop after any config change

**Gmail fetch fails with auth error**
- Verify 2-Step Verification is on for your Google account
- Regenerate the app password at myaccount.google.com/apppasswords
- Make sure `GMAIL_APP_PASSWORD` in `.env` includes the spaces (e.g. `abcd efgh ijkl mnop`)

**Reddit fetch fails**
- Verify your Reddit app type is "script" (not "web app" or "installed app")
- Check the client_id is the short string under the app name, not the secret

**Twitter section empty / all nitter instances failed**
- Nitter instances go down frequently; add working instances to `config/sources.json` under `nitter_instances`
- Check [status of public nitter instances](https://status.d420.de/)

**Cache file missing at 6 AM**
- The 1 AM agent may have failed — check Claude Code scheduler logs
- Run the collection agent manually to populate the cache

**No new items despite new newsletters**
- Check `config/seen_items.json` — if an item was previously marked seen it won't re-appear
- Items are tracked for 30 days (configurable via `seen_items_max_age_days` in sources.json)
