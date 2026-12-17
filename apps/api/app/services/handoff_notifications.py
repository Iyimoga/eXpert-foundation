"""Provider-neutral, privacy-conscious handoff notification helpers."""

from html import escape

import httpx

from app.core.config import Settings
from app.services.contracts import HandoffNotification, HandoffNotifier


class DisabledHandoffNotifier:
    """Safe default until an HTTPS email provider is configured."""

    async def notify(self, notification: HandoffNotification) -> None:
        return None


class MockHandoffNotifier:
    """Accept a local test handoff without sending email or contacting a provider."""

    async def notify(self, notification: HandoffNotification) -> None:
        return None


class ResendHandoffNotifier:
    """Send a minimal handoff email through Resend's HTTPS API."""

    endpoint = "https://api.resend.com/emails"

    def __init__(self, api_key: str, from_address: str, timeout_seconds: float = 10) -> None:
        self.api_key = api_key
        self.from_address = from_address
        self.timeout_seconds = timeout_seconds

    async def notify(self, notification: HandoffNotification) -> None:
        safe_org = escape(notification.organization_name)
        safe_reason = escape(notification.reason)
        safe_question = escape(notification.question[:1000])
        link = ""
        if notification.dashboard_url:
            safe_url = escape(notification.dashboard_url, quote=True)
            link = f'<p><a href="{safe_url}">Open eXpert handoff</a></p>'
        payload = {
            "from": self.from_address,
            "to": [notification.recipient_email],
            "subject": f"eXpert needs a human response for {safe_org}",
            "text": (
                f"A support question needs human follow-up for {notification.organization_name}.\n\n"
                f"Reason: {notification.reason}\n"
                f"Question: {notification.question[:1000]}\n"
                f"{notification.dashboard_url or ''}"
            ),
            "html": (
                f"<p>A support question needs human follow-up for <strong>{safe_org}</strong>.</p>"
                f"<p><strong>Reason:</strong> {safe_reason}</p>"
                f"<p><strong>Question:</strong> {safe_question}</p>{link}"
            ),
        }
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            response = await client.post(
                self.endpoint,
                json=payload,
                headers={"Authorization": f"Bearer {self.api_key}"},
            )
            response.raise_for_status()


def create_handoff_notifier(settings: Settings) -> HandoffNotifier:
    if settings.support_email_provider == "mock":
        return MockHandoffNotifier()
    if settings.support_email_provider == "resend":
        return ResendHandoffNotifier(
            api_key=settings.support_email_api_key,
            from_address=settings.support_email_from,
            timeout_seconds=settings.support_email_timeout_seconds,
        )
    return DisabledHandoffNotifier()
