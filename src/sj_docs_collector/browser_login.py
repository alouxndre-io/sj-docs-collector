"""Sign in to SJ in a real browser and capture the resulting API session."""

from __future__ import annotations

import time
from pathlib import Path
from urllib.parse import parse_qsl

from .api import BOOKINGS_URL, Session, Transport

PURCHASE_HISTORY_URL = "https://www.sj.se/min-sida/kophistorik"
TOKEN_PATH = "/oauth2/v2.0/token"


class LoginError(RuntimeError):
    pass


def sign_in_with_browser(profile_dir: Path, timeout_s: int, transport: Transport) -> Session:
    """Open SJ's purchase history page and wait until the user has signed in.

    The access token and API key are read from the page's own request for the
    booking list. The refresh token is read from the sign-in response, so the
    session can outlive the 15-minute access token.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:  # pragma: no cover
        raise LoginError("Playwright is not installed. Run: pip install playwright") from exc

    captured: dict[str, str] = {}
    token_responses = []

    def on_request(request) -> None:
        if request.method != "GET" or not request.url.startswith(BOOKINGS_URL):
            return
        headers = request.all_headers()
        auth = headers.get("authorization", "")
        key = headers.get("ocp-apim-subscription-key")
        if auth.lower().startswith("bearer ") and key:
            captured["access_token"] = auth[len("bearer ") :]
            captured["subscription_key"] = key

    def on_response(response) -> None:
        if TOKEN_PATH in response.url and response.request.method == "POST":
            token_responses.append(response)

    profile_dir.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        try:
            context = playwright.chromium.launch_persistent_context(str(profile_dir), headless=False)
        except Exception as exc:
            raise LoginError(
                f"Could not start the browser: {exc}\n"
                "If Chromium is missing, run: python -m playwright install chromium"
            ) from exc
        try:
            context.on("request", on_request)
            context.on("response", on_response)
            page = context.pages[0] if context.pages else context.new_page()
            page.goto(PURCHASE_HISTORY_URL)

            deadline = time.monotonic() + timeout_s
            while "access_token" not in captured:
                if time.monotonic() > deadline:
                    raise LoginError("Timed out waiting for sign-in.")
                if not context.pages:
                    raise LoginError("The browser was closed before sign-in completed.")
                page.wait_for_timeout(500)

            session = Session(
                subscription_key=captured["subscription_key"],
                access_token=captured["access_token"],
                transport=transport,
            )
            for response in reversed(token_responses):
                try:
                    body = response.json()
                    form = dict(parse_qsl(response.request.post_data or ""))
                except Exception:
                    continue
                if body.get("refresh_token") and form.get("client_id"):
                    session.token_url = response.url.split("?")[0]
                    session.client_id = form["client_id"]
                    session.scope = form.get("scope") or body.get("scope")
                    session.refresh_token = body["refresh_token"]
                    break
            return session
        finally:
            context.close()
