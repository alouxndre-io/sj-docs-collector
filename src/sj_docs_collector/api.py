"""Client for the SJ web API endpoints used by the purchase history page."""

from __future__ import annotations

import json
import ssl
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from . import __version__

API_BASE = "https://prod-api.adp.sj.se/public/sales"
BOOKINGS_URL = f"{API_BASE}/secure/booking/v3/receipts/bookings"
RECEIPT_SEARCH_URL = f"{API_BASE}/booking/v3/receipts/search/{{booking_id}}"
RECEIPT_URL = f"{API_BASE}/booking/v3/receipts/{{receipt_id}}"

# The API gateway rejects Python's default User-Agent (403) and a browser
# User-Agent sent without the matching browser headers (406).
USER_AGENT = f"sj-docs-collector/{__version__} (+https://github.com/alouxndre-io/sj-docs-collector)"

Transport = Callable[[Request], bytes]


class SessionExpiredError(RuntimeError):
    """The access token expired and could not be refreshed."""


def ssl_context(strict_x509: bool = True) -> ssl.SSLContext:
    context = ssl.create_default_context()
    if not strict_x509:
        # Python 3.13+ rejects some TLS-inspecting proxy certificates under
        # strict X.509 checks. The certificate chain is still verified.
        context.verify_flags &= ~ssl.VERIFY_X509_STRICT
    return context


def urllib_transport(context: ssl.SSLContext) -> Transport:
    def send(request: Request) -> bytes:
        with urlopen(request, timeout=60, context=context) as response:
            return response.read()

    return send


@dataclass
class Session:
    subscription_key: str
    access_token: str
    token_url: str | None = None
    client_id: str | None = None
    scope: str | None = None
    refresh_token: str | None = None
    transport: Transport = field(default_factory=lambda: urllib_transport(ssl_context()))

    def _send(self, url: str, headers: dict[str, str], data: bytes | None = None) -> bytes:
        return self.transport(Request(url, headers={"User-Agent": USER_AGENT, **headers}, data=data))

    def refresh(self) -> None:
        if not (self.token_url and self.client_id and self.scope and self.refresh_token):
            raise SessionExpiredError("The SJ session expired and cannot be refreshed. Run the tool again.")
        form = urlencode(
            {
                "client_id": self.client_id,
                "scope": self.scope,
                "grant_type": "refresh_token",
                "refresh_token": self.refresh_token,
            }
        ).encode()
        try:
            payload = json.loads(
                self._send(
                    self.token_url,
                    {"Content-Type": "application/x-www-form-urlencoded", "Origin": "https://www.sj.se"},
                    form,
                )
            )
        except HTTPError as exc:
            raise SessionExpiredError(
                f"Refreshing the SJ session failed (HTTP {exc.code}). Run the tool again."
            ) from exc
        self.access_token = payload["access_token"]
        self.refresh_token = payload.get("refresh_token", self.refresh_token)

    def get(self, url: str, accept: str, authenticated: bool = False) -> bytes:
        headers = {"Ocp-Apim-Subscription-Key": self.subscription_key, "Accept": accept}
        if not authenticated:
            return self._send(url, headers)
        try:
            return self._send(url, {**headers, "Authorization": f"Bearer {self.access_token}"})
        except HTTPError as exc:
            if exc.code != 401:
                raise
        self.refresh()
        return self._send(url, {**headers, "Authorization": f"Bearer {self.access_token}"})


def list_bookings(session: Session, start: date, end: date, include_cancelled: bool = True) -> list[dict]:
    """Return bookings purchased between start and end (inclusive), newest first."""
    bookings: list[dict] = []
    page: int | None = 0
    while page is not None:
        query = urlencode(
            {
                "startDate": start.isoformat(),
                "endDate": end.isoformat(),
                "sortOrder": "CREATE_DATETIME_DESC",
                "includeCancelledBookings": str(include_cancelled).lower(),
                "fromPage": page,
            }
        )
        payload = json.loads(session.get(f"{BOOKINGS_URL}?{query}", "application/json", authenticated=True))
        bookings.extend(payload.get("receiptBookings") or [])
        page = payload.get("nextPage")
    return bookings


def receipt_ids(session: Session, booking_id: str) -> list[str]:
    payload = json.loads(session.get(RECEIPT_SEARCH_URL.format(booking_id=booking_id), "application/json"))
    return [item["transactionId"] for item in payload.get("data") or [] if item.get("transactionId")]


def receipt_html(session: Session, receipt_id: str) -> str:
    return session.get(RECEIPT_URL.format(receipt_id=receipt_id), "text/html").decode("utf-8", "replace")


def receipt_pdf(session: Session, receipt_id: str) -> bytes:
    pdf = session.get(RECEIPT_URL.format(receipt_id=receipt_id), "application/pdf")
    if not pdf.startswith(b"%PDF-"):
        raise ValueError("SJ returned something other than a PDF")
    return pdf
