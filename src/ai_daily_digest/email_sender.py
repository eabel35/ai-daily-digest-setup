import os
import smtplib
from datetime import datetime, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

_DEFAULT_RECIPIENTS = ["eric.abel35@gmail.com", "eric.abel@clearwayenergy.com"]


def send_digest_email(subject: str, html_body: str) -> dict:
    gmail_address = os.environ.get("GMAIL_ADDRESS", "eric.abel35@gmail.com")
    app_password = os.environ.get("GMAIL_APP_PASSWORD", "")
    if not app_password:
        return {"sent": False, "error": "GMAIL_APP_PASSWORD not set"}

    recipients_env = os.environ.get("DIGEST_RECIPIENTS", "")
    recipients = (
        [r.strip() for r in recipients_env.split(",") if r.strip()]
        if recipients_env
        else _DEFAULT_RECIPIENTS
    )

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = gmail_address
    msg["To"] = ", ".join(recipients)
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    try:
        with smtplib.SMTP("smtp.gmail.com", 587) as smtp:
            smtp.ehlo()
            smtp.starttls()
            smtp.login(gmail_address, app_password)
            smtp.sendmail(gmail_address, recipients, msg.as_string())
        return {"sent": True, "recipients": recipients, "subject": subject, "error": None}
    except smtplib.SMTPAuthenticationError:
        return {"sent": False, "error": "Gmail SMTP authentication failed — check GMAIL_APP_PASSWORD"}
    except smtplib.SMTPException as e:
        return {"sent": False, "error": f"SMTP error: {e}"}
    except OSError as e:
        return {"sent": False, "error": f"Connection failed: {e}"}
