"""Gmail API adapter for job-opportunity emails.

Gmail is a per-user mailbox rather than a public job search endpoint, so this
adapter mirrors the provider conventions (injected ``httpx.Client``, a stable
``name``, ``JobProviderError`` failures, malformed records skipped) without
implementing the provider-neutral ``search_jobs`` interface. It only reads
messages: ``messages.list`` and ``messages.get``. No send/modify/delete scope
is requested or used.

AI classification and job extraction live in
:mod:`app.modules.gmail.extraction`; the sync orchestration in
:mod:`app.modules.gmail.sync_service`.
"""

from __future__ import annotations

import base64
import contextlib
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from html.parser import HTMLParser

import httpx

from app.modules.jobs.providers.base import JobProviderError
from app.modules.jobs.providers.common import extract_html_text

PROVIDER_NAME = "gmail"

GMAIL_API_BASE = "https://gmail.googleapis.com/gmail/v1/users/me"

# Gmail search: job-related keywords, last N days, spam and trash excluded.
# Gmail's own query language handles the first filtering pass before any AI call.
KEYWORDS = (
    "jobs",
    "hiring",
    "recruitment",
    "vacancy",
    "careers",
    '"job alert"',
)

_URL_RE = re.compile(r"https?://[^\s<>\"')\]]+")
_MAX_LINKS = 25
_MAX_BODY_CHARS = 20_000


class GmailApiError(JobProviderError):
    """Gmail API request failed or returned unprocessable data."""


class GmailAuthorizationError(GmailApiError):
    """The access token was rejected (expired, revoked, or wrong scope)."""


@dataclass(frozen=True)
class GmailMessage:
    """A single read-only email needed for classification."""

    id: str
    thread_id: str | None
    subject: str
    sender: str
    received_at: datetime | None
    body: str
    links: tuple[str, ...]


class _LinkCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "a":
            return
        for name, value in attrs:
            if name == "href" and value and value.startswith(("http://", "https://")):
                self.links.append(value)


def build_search_query(days: int, after: datetime | None = None) -> str:
    """Build the Gmail search query for job-related mail."""
    query = f"({' OR '.join(KEYWORDS)}) newer_than:{days}d -in:spam -in:trash"
    if after is not None:
        query += f" after:{int(after.timestamp())}"
    return query


def _decode_part(data: str) -> str:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding).decode("utf-8", errors="replace")


def _collect_body(payload: dict, plain: list[str], html: list[str]) -> None:
    mime = payload.get("mimeType")
    body = payload.get("body")
    data = body.get("data") if isinstance(body, dict) else None
    if isinstance(data, str) and data:
        if mime == "text/plain":
            plain.append(_decode_part(data))
        elif mime == "text/html":
            html.append(_decode_part(data))
    parts = payload.get("parts")
    if isinstance(parts, list):
        for part in parts:
            if isinstance(part, dict):
                _collect_body(part, plain, html)


def _headers(payload: dict) -> dict[str, str]:
    headers = payload.get("headers")
    result: dict[str, str] = {}
    if isinstance(headers, list):
        for header in headers:
            if isinstance(header, dict) and isinstance(header.get("name"), str):
                result[header["name"].lower()] = str(header.get("value") or "")
    return result


def _parse_message(message_id: str, payload: dict) -> GmailMessage | None:
    message_payload = payload.get("payload")
    if not isinstance(message_payload, dict):
        return None

    plain: list[str] = []
    html: list[str] = []
    _collect_body(message_payload, plain, html)

    body = "\n".join(plain).strip()
    if not body and html:
        body = extract_html_text("\n".join(html)) or ""

    links: list[str] = []
    for chunk in html:
        collector = _LinkCollector()
        with contextlib.suppress(Exception):  # malformed HTML must not discard the email
            collector.feed(chunk)
        links.extend(collector.links)
    links.extend(_URL_RE.findall(body))

    seen: set[str] = set()
    unique_links: list[str] = []
    for link in links:
        cleaned = link.rstrip(".,);")
        if not cleaned or cleaned.casefold() in seen:
            continue
        seen.add(cleaned.casefold())
        unique_links.append(cleaned)

    headers = _headers(message_payload)
    internal_date = payload.get("internalDate")
    received_at = None
    if isinstance(internal_date, str) and internal_date.isdigit():
        received_at = datetime.fromtimestamp(int(internal_date) / 1000, tz=UTC)

    return GmailMessage(
        id=str(payload.get("id") or message_id),
        thread_id=payload.get("threadId") if isinstance(payload.get("threadId"), str) else None,
        subject=headers.get("subject", "")[:500],
        sender=headers.get("from", "")[:500],
        received_at=received_at,
        body=body[:_MAX_BODY_CHARS],
        links=tuple(unique_links[:_MAX_LINKS]),
    )


class GmailProvider:
    """Read-only adapter over the Gmail REST API for one connected user."""

    name = PROVIDER_NAME

    def __init__(self, client: httpx.Client | None = None, timeout: float = 30.0) -> None:
        self._client = client or httpx.Client(timeout=timeout)

    def list_message_ids(
        self,
        access_token: str,
        query: str,
        *,
        page_token: str | None = None,
        max_results: int = 100,
    ) -> tuple[list[str], str | None]:
        """Return one page of matching message ids and the next page token."""

        params: dict[str, object] = {"q": query, "maxResults": max_results}
        if page_token:
            params["pageToken"] = page_token

        try:
            response = self._client.get(
                f"{GMAIL_API_BASE}/messages",
                params=params,
                headers={"Authorization": f"Bearer {access_token}"},
            )
        except httpx.HTTPError as exc:
            raise GmailApiError("Gmail request failed") from exc

        if response.status_code in (401, 403):
            raise GmailAuthorizationError("Gmail authorization was rejected")
        if response.status_code != 200:
            raise GmailApiError(f"Gmail returned HTTP {response.status_code}")

        try:
            payload = response.json()
            raw_messages = payload.get("messages") or []
            if not isinstance(raw_messages, list):
                raise ValueError("'messages' is not a list")
        except (ValueError, AttributeError) as exc:
            raise GmailApiError("Gmail returned an unprocessable response") from exc

        ids = [
            str(message["id"])
            for message in raw_messages
            if isinstance(message, dict) and message.get("id")
        ]
        next_token = payload.get("nextPageToken")
        return ids, next_token if isinstance(next_token, str) else None

    def get_message(self, access_token: str, message_id: str) -> GmailMessage | None:
        """Fetch one message. Returns ``None`` for deleted or malformed mail."""

        try:
            response = self._client.get(
                f"{GMAIL_API_BASE}/messages/{message_id}",
                params={"format": "full"},
                headers={"Authorization": f"Bearer {access_token}"},
            )
        except httpx.HTTPError as exc:
            raise GmailApiError("Gmail request failed") from exc

        if response.status_code in (401, 403):
            raise GmailAuthorizationError("Gmail authorization was rejected")
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise GmailApiError(f"Gmail returned HTTP {response.status_code}")

        try:
            payload = response.json()
        except ValueError as exc:
            raise GmailApiError("Gmail returned an unprocessable response") from exc
        if not isinstance(payload, dict):
            raise GmailApiError("Gmail returned an unprocessable response")

        return _parse_message(message_id, payload)

    def close(self) -> None:
        self._client.close()
