import io
import json
from datetime import date
from urllib.error import HTTPError

import pytest

from sj_docs_collector import api


class FakeTransport:
    """Serves queued responses and records requests. A response may be an int HTTP error code."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.requests = []

    def __call__(self, request):
        self.requests.append(request)
        response = self.responses.pop(0)
        if isinstance(response, int):
            raise HTTPError(request.full_url, response, "error", {}, io.BytesIO())
        return response if isinstance(response, bytes) else json.dumps(response).encode()


def make_session(transport, **kwargs):
    return api.Session(subscription_key="key", access_token="old", transport=transport, **kwargs)


def test_list_bookings_follows_pages():
    transport = FakeTransport(
        {"receiptBookings": [{"bookingId": "a"}], "nextPage": 1},
        {"receiptBookings": [{"bookingId": "b"}], "nextPage": None},
    )
    bookings = api.list_bookings(make_session(transport), date(2026, 11, 4), date(2026, 12, 18))

    assert [b["bookingId"] for b in bookings] == ["a", "b"]
    assert "fromPage=1" in transport.requests[1].full_url
    assert "startDate=2026-11-04" in transport.requests[0].full_url


def test_expired_token_is_refreshed_and_request_retried():
    transport = FakeTransport(
        401,
        {"access_token": "new", "refresh_token": "rotated"},
        {"receiptBookings": [], "nextPage": None},
    )
    session = make_session(
        transport, token_url="https://id.example/token", client_id="client", scope="scope", refresh_token="refresh"
    )

    api.list_bookings(session, date(2026, 1, 1), date(2026, 1, 2))

    assert transport.requests[0].get_header("Authorization") == "Bearer old"
    assert b"grant_type=refresh_token" in transport.requests[1].data
    assert transport.requests[2].get_header("Authorization") == "Bearer new"
    assert session.refresh_token == "rotated"


def test_expired_token_without_refresh_token_raises():
    with pytest.raises(api.SessionExpiredError):
        api.list_bookings(make_session(FakeTransport(401)), date(2026, 1, 1), date(2026, 1, 2))


def test_requests_use_custom_user_agent():
    transport = FakeTransport({"data": [{"transactionId": "r1"}, {"other": 1}]})
    assert api.receipt_ids(make_session(transport), "booking") == ["r1"]
    assert transport.requests[0].get_header("User-agent") == api.USER_AGENT


def test_receipt_pdf_rejects_non_pdf():
    with pytest.raises(ValueError):
        api.receipt_pdf(make_session(FakeTransport(b"<html>error</html>")), "r1")
