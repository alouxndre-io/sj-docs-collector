import json

import pytest

from sj_docs_collector import api, cli

BOOKINGS = [
    {"bookingId": "b2", "createdDate": "2026-11-05T10:00:00+01:00", "title": "B", "pricePaid": None},
    {"bookingId": "b1", "createdDate": "2026-11-04T10:00:00+01:00", "title": "A", "pricePaid": "175"},
]
RECEIPTS = {"b1": ["r1"], "b2": ["r2"]}
DEPARTURES = {"r1": "4 nov 2026 kl 12:23", "r2": "4 nov 2026 kl 12:23"}


@pytest.fixture
def fake_sj(monkeypatch):
    monkeypatch.setattr(api, "list_bookings", lambda *args: list(BOOKINGS))
    monkeypatch.setattr(api, "receipt_ids", lambda session, booking_id: RECEIPTS[booking_id])
    monkeypatch.setattr(api, "receipt_html", lambda session, rid: f"<p>Din resa</p><p>{DEPARTURES[rid]}</p>")
    monkeypatch.setattr(api, "receipt_pdf", lambda session, rid: b"%PDF-" + rid.encode())


def run(tmp_path, *extra):
    args = cli.build_parser().parse_args(
        ["--start-date", "2026-11-01", "--end-date", "2026-11-30", "-o", str(tmp_path), *extra]
    )
    return cli.collect(session=None, args=args)


def test_saves_receipts_and_skips_them_on_rerun(tmp_path, fake_sj, capsys):
    assert run(tmp_path) == 0
    assert (tmp_path / "SJ-2026-11-04-12-23.pdf").read_bytes() == b"%PDF-r1"
    assert (tmp_path / "SJ-2026-11-04-12-23-2.pdf").read_bytes() == b"%PDF-r2"

    assert run(tmp_path) == 0
    assert "Done: 0 saved, 2 already present, 0 failed." in capsys.readouterr().out
    assert sorted(json.loads((tmp_path / cli.MANIFEST_NAME).read_text())) == ["r1", "r2"]


def test_dry_run_writes_nothing(tmp_path, fake_sj):
    out = tmp_path / "out"
    assert run(out, "--dry-run") == 0
    assert not out.exists()


def test_exclude_zero_sek(tmp_path, fake_sj):
    run(tmp_path, "--exclude-zero-sek")
    assert [p.name for p in tmp_path.glob("*.pdf")] == ["SJ-2026-11-04-12-23.pdf"]


def test_receipt_without_departure_is_reported_as_failure(tmp_path, fake_sj, monkeypatch):
    monkeypatch.setattr(api, "receipt_html", lambda session, rid: "<p>Kvitto</p>")
    assert run(tmp_path) == 1
    assert not list(tmp_path.glob("*.pdf"))


def test_end_date_before_start_date_is_rejected():
    assert cli.main(["--start-date", "2026-12-01", "--end-date", "2026-11-01", "-o", "x"]) == 2
