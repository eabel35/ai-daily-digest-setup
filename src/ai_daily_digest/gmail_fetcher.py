import email as email_lib
import os
import re
from datetime import datetime, timezone, timedelta
from email import policy

import html2text
from imapclient import IMAPClient

from .config_manager import load_sources
from .seen_tracker import is_seen


def fetch_emails() -> dict:
    gmail_address = os.environ.get("GMAIL_ADDRESS", "eric.abel35@gmail.com")
    app_password = os.environ.get("GMAIL_APP_PASSWORD", "")
    if not app_password:
        return {"items": [], "new_count": 0, "error": "GMAIL_APP_PASSWORD not set", "fetched_at": _now()}

    config = load_sources()
    senders = config.get("email_senders", [])
    if not senders:
        return {"items": [], "new_count": 0, "error": "No email_senders configured", "fetched_at": _now()}

    try:
        with IMAPClient("imap.gmail.com", ssl=True) as client:
            client.login(gmail_address, app_password)
            client.select_folder("[Gmail]/All Mail", readonly=True)
            items = _collect(client, senders)
        return {"items": items, "new_count": len(items), "error": None, "fetched_at": _now()}
    except Exception as e:
        return {"items": [], "new_count": 0, "error": str(e), "fetched_at": _now()}


def _collect(client: IMAPClient, senders: list[str]) -> list[dict]:
    since_date = (datetime.now() - timedelta(days=7)).strftime("%d-%b-%Y")
    items = []

    for sender in senders:
        try:
            uids = client.search(["FROM", sender, "SINCE", since_date])
        except Exception:
            continue
        if not uids:
            continue

        # Fetch just headers to check Message-ID before pulling body
        header_data = client.fetch(uids, ["RFC822.HEADER"])
        new_uids = []
        for uid, data in header_data.items():
            raw = data.get(b"RFC822.HEADER", b"").decode("utf-8", errors="replace")
            msg_id = _extract_header(raw, "Message-ID")
            if not msg_id or is_seen("email", msg_id):
                continue
            new_uids.append((uid, msg_id))

        if not new_uids:
            continue

        # Fetch full messages for unseen items
        uids_only = [u for u, _ in new_uids]
        msg_id_map = {u: m for u, m in new_uids}
        full_data = client.fetch(uids_only, ["RFC822"])

        for uid, data in full_data.items():
            raw_bytes = data.get(b"RFC822", b"")
            if not raw_bytes:
                continue
            item = _parse_message(raw_bytes, msg_id_map.get(uid, ""), sender)
            if item:
                items.append(item)

    return items


def _parse_message(raw_bytes: bytes, message_id: str, sender_address: str) -> dict | None:
    try:
        msg = email_lib.message_from_bytes(raw_bytes, policy=policy.default)
        subject = str(msg.get("subject", "")).strip()
        date_str = str(msg.get("date", "")).strip()
        from_header = str(msg.get("from", sender_address)).strip()
        sender_label = _extract_display_name(from_header) or sender_address

        body_html = ""
        body_plain = ""

        if msg.is_multipart():
            for part in msg.walk():
                ct = part.get_content_type()
                if ct == "text/html" and not body_html:
                    body_html = _safe_get_content(part)
                elif ct == "text/plain" and not body_plain:
                    body_plain = _safe_get_content(part)
        else:
            ct = msg.get_content_type()
            if ct == "text/html":
                body_html = _safe_get_content(msg)
            else:
                body_plain = _safe_get_content(msg)

        if body_html:
            body_markdown = _html_to_markdown(body_html)
        else:
            body_markdown = body_plain[:51200]

        return {
            "message_id": message_id,
            "from": sender_address,
            "sender_label": sender_label,
            "subject": subject,
            "date": date_str,
            "body_markdown": body_markdown[:51200],
        }
    except Exception:
        return None


def _safe_get_content(part) -> str:
    try:
        content = part.get_content()
        if isinstance(content, bytes):
            return content.decode("utf-8", errors="replace")[:51200]
        return str(content)[:51200]
    except Exception:
        return ""


def _html_to_markdown(html: str) -> str:
    converter = html2text.HTML2Text()
    converter.ignore_links = False
    converter.ignore_images = True
    converter.body_width = 0
    converter.unicode_snob = True
    return converter.handle(html)


def _extract_header(raw_headers: str, name: str) -> str:
    pattern = rf"^{re.escape(name)}:\s*(.+?)(?=\n\S|\Z)"
    match = re.search(pattern, raw_headers, re.IGNORECASE | re.MULTILINE | re.DOTALL)
    if match:
        return re.sub(r"\s+", " ", match.group(1)).strip()
    return ""


def _extract_display_name(from_header: str) -> str:
    # "Display Name <email@example.com>" → "Display Name"
    match = re.match(r'^"?([^"<]+)"?\s*<', from_header)
    if match:
        return match.group(1).strip()
    return ""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
