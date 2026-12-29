"""Command-line interface."""

from __future__ import annotations

import argparse
import json
import os
import ssl
import sys
from datetime import date
from pathlib import Path
from urllib.error import HTTPError, URLError

from . import __version__, api
from .browser_login import LoginError, sign_in_with_browser
from .receipt import parse_departure, receipt_filename, unique_path

MANIFEST_NAME = ".sj-docs-collector.json"


def default_profile_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / "sj-docs-collector" / "browser-profile"


def iso_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid date '{value}', expected YYYY-MM-DD") from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sj-docs-collector",
        description=(
            "Download your SJ purchase receipts as PDF files named SJ-YYYY-MM-DD-HH-mm.pdf "
            "after the departure time. A browser opens so you can sign in to SJ yourself."
        ),
    )
    parser.add_argument("--start-date", required=True, type=iso_date, help="first purchase date (YYYY-MM-DD)")
    parser.add_argument("--end-date", required=True, type=iso_date, help="last purchase date (YYYY-MM-DD)")
    parser.add_argument("-o", "--output-dir", required=True, type=Path, help="folder for the PDF files")
    parser.add_argument("--exclude-zero-sek", action="store_true", help="skip bookings that cost 0 SEK")
    parser.add_argument("--exclude-cancelled", action="store_true", help="skip cancelled bookings")
    parser.add_argument("--dry-run", action="store_true", help="list receipts without saving them")
    parser.add_argument(
        "--profile-dir",
        type=Path,
        default=default_profile_dir(),
        help="browser profile that keeps you signed in between runs; delete it to sign out (default: %(default)s)",
    )
    parser.add_argument(
        "--login-timeout", type=int, default=300, metavar="SECONDS", help="time allowed for signing in (default: 300)"
    )
    parser.add_argument(
        "--no-strict-x509",
        action="store_true",
        help="relax Python's strict certificate checks, needed behind some TLS-inspecting proxies",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def booking_label(booking: dict) -> str:
    created = (booking.get("createdDate") or "?")[:16].replace("T", " ")
    return f"bought {created}, {booking.get('title', '?')}, {booking.get('pricePaid') or 0} SEK"


def collect(session: api.Session, args: argparse.Namespace) -> int:
    bookings = api.list_bookings(session, args.start_date, args.end_date, not args.exclude_cancelled)
    if args.exclude_zero_sek:
        bookings = [b for b in bookings if float(b.get("pricePaid") or 0) != 0]
    print(f"Bookings found: {len(bookings)}", flush=True)

    output_dir: Path = args.output_dir
    manifest_path = output_dir / MANIFEST_NAME
    manifest: dict[str, str] = json.loads(manifest_path.read_text("utf-8")) if manifest_path.exists() else {}
    taken: set[str] = set()
    saved = skipped = failed = 0
    if not args.dry_run:
        output_dir.mkdir(parents=True, exist_ok=True)

    # Oldest first, so -2/-3 suffixes stay stable between runs.
    for booking in reversed(bookings):
        label = booking_label(booking)
        for receipt_id in api.receipt_ids(session, booking["bookingId"]):
            known = manifest.get(receipt_id)
            if known and (output_dir / known).exists():
                print(f"  exists  {known}  ({label})", flush=True)
                skipped += 1
                continue
            try:
                departure = parse_departure(api.receipt_html(session, receipt_id))
                if departure is None:
                    raise ValueError("no departure time found in the receipt")
                target = unique_path(output_dir, receipt_filename(departure), taken)
                taken.add(target.name)
                if args.dry_run:
                    print(f"  would save  {target.name}  ({label})", flush=True)
                    continue
                target.write_bytes(api.receipt_pdf(session, receipt_id))
            except (ValueError, HTTPError) as exc:
                print(f"  FAILED  {exc}  ({label})", file=sys.stderr, flush=True)
                failed += 1
                continue
            manifest[receipt_id] = target.name
            manifest_path.write_text(json.dumps(manifest, indent=2), "utf-8")
            print(f"  saved   {target.name}  ({label})", flush=True)
            saved += 1

    print(f"Done: {saved} saved, {skipped} already present, {failed} failed.", flush=True)
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.end_date < args.start_date:
        print("error: --end-date must be on or after --start-date", file=sys.stderr)
        return 2

    transport = api.urllib_transport(api.ssl_context(strict_x509=not args.no_strict_x509))
    try:
        print("A browser window is opening. Sign in to SJ there; this tool continues by itself.", flush=True)
        session = sign_in_with_browser(args.profile_dir, args.login_timeout, transport)
        print("Signed in.", flush=True)
        return collect(session, args)
    except (LoginError, api.SessionExpiredError) as exc:
        print(f"error: {exc}", file=sys.stderr)
    except HTTPError as exc:
        print(f"error: SJ returned HTTP {exc.code} for {exc.url}", file=sys.stderr)
    except URLError as exc:
        print(f"error: could not reach SJ: {exc.reason}", file=sys.stderr)
        if isinstance(exc.reason, ssl.SSLCertVerificationError) and not args.no_strict_x509:
            print("hint: behind a TLS-inspecting proxy, try again with --no-strict-x509", file=sys.stderr)
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130
    return 2
