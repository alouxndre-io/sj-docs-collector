from datetime import datetime

from sj_docs_collector.receipt import parse_departure, receipt_filename, unique_path

RECEIPT = """
<html><head><style>.x { content: "1 jan 2000 kl 00:00"; }</style></head><body>
<h1>Kvitto</h1>
<div>Datum</div><div>18 dec 2026 kl 17:07</div>
<div>Bokningsnummer</div><div>ABC12345</div>
<h2>Din resa</h2>
<div>V&auml;ster&aring;s Central&ndash;Sundbyberg station</div>
<div>18 dec 2026 kl 17:14</div>
<div>4 jan 2027 kl 08:02</div>
</body></html>
"""


def test_parse_departure_uses_trip_time_not_purchase_time():
    assert parse_departure(RECEIPT) == datetime(2026, 12, 18, 17, 14)


def test_parse_departure_handles_swedish_months():
    html = "<p>Din resa</p><p>3 maj 2026 kl 6:05</p>"
    assert parse_departure(html) == datetime(2026, 5, 3, 6, 5)


def test_parse_departure_returns_none_without_trip_section():
    assert parse_departure("<p>Datum</p><p>18 dec 2026 kl 17:07</p>") is None


def test_receipt_filename():
    assert receipt_filename(datetime(2026, 11, 4, 9, 5)) == "SJ-2026-11-04-09-05.pdf"


def test_unique_path_adds_suffix_for_files_on_disk_and_in_this_run(tmp_path):
    (tmp_path / "SJ-2026-11-04-09-05.pdf").write_bytes(b"")
    taken = {"SJ-2026-11-04-09-05-2.pdf"}
    assert unique_path(tmp_path, "SJ-2026-11-04-09-05.pdf", taken).name == "SJ-2026-11-04-09-05-3.pdf"
