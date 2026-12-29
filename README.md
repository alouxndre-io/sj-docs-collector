# sj-docs-collector

[![CI](https://github.com/alouxndre-io/sj-docs-collector/actions/workflows/ci.yml/badge.svg)](https://github.com/alouxndre-io/sj-docs-collector/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Download your [SJ](https://www.sj.se) train purchase receipts (kvitton) as PDF files, for example to file travel expenses.

Each receipt is saved as `SJ-YYYY-MM-DD-HH-mm.pdf`, named after the **departure** time of the trip (not the purchase time).

> [!IMPORTANT]
> This is an unofficial tool. It is not affiliated with or endorsed by SJ AB. It uses the same web API as the
> purchase history page on sj.se, which is undocumented and may change without notice. Use it only for your own
> account, keep the request volume low, and check SJ's terms of use.

## Features

- You sign in to SJ yourself in a normal browser window. The tool never sees your password.
- Downloads every receipt for the purchase dates you choose, including receipts from cancelled bookings and 0 SEK trips (both can be excluded).
- Reads the departure time from each receipt to name the files.
- Safe to run again: receipts already downloaded to the folder are skipped.
- Checks that each saved file is a PDF.

## Requirements

- Python 3.10 or later
- A desktop session (the sign-in browser window needs a display)

## Installation

With [pipx](https://pipx.pypa.io/):

```bash
pipx install git+https://github.com/alouxndre-io/sj-docs-collector.git
pipx run --spec playwright playwright install chromium
```

Or with pip in a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install git+https://github.com/alouxndre-io/sj-docs-collector.git
python -m playwright install chromium
```

## Usage

```bash
sj-docs-collector --start-date 2026-11-01 --end-date 2026-11-30 --output-dir receipts/november
```

1. A Chromium window opens on SJ's purchase history page.
2. Sign in as usual. The tool continues by itself once the page has loaded your purchases, then closes the browser.
3. Receipts are downloaded to the output folder:

```text
Bookings found: 2
  saved   SJ-2026-11-04-07-53.pdf  (bought 2026-11-04 07:46, Uppsala C - Stockholm C, 99 SEK)
  saved   SJ-2026-11-04-17-14.pdf  (bought 2026-11-04 16:58, Stockholm C - Uppsala C, 99 SEK)
Done: 2 saved, 0 already present, 0 failed.
```

Use `--dry-run` first to see which files would be created.

| Option | Description |
|---|---|
| `--start-date`, `--end-date` | Purchase date range, inclusive (`YYYY-MM-DD`). SJ filters on the date you **bought** the ticket, so a trip bought before the start date is not included even if you travel inside the range. |
| `-o`, `--output-dir` | Folder for the PDF files. Created if missing. |
| `--dry-run` | List the receipts without saving them. |
| `--exclude-zero-sek` | Skip bookings that cost 0 SEK. |
| `--exclude-cancelled` | Skip cancelled bookings. |
| `--login-timeout SECONDS` | Time allowed for signing in (default 300). |
| `--profile-dir DIR` | Browser profile location (see below). |
| `--no-strict-x509` | Relax Python's strict certificate checks (see Troubleshooting). |

If two receipts have the same departure minute (for example a rebooking), the second one gets a `-2` suffix.

## How it works

1. The browser opens `https://www.sj.se/min-sida/kophistorik`. When the page asks SJ's API for your bookings, the tool reads the temporary access token from that request. It also keeps the refresh token from the sign-in response, so a long run can renew the 15-minute access token.
2. With the browser closed, the tool lists your bookings for the date range, looks up the receipts for each booking, reads the departure time from the receipt, and downloads the receipt as a PDF.

### Privacy

- Your password is typed only into SJ's own sign-in page.
- Tokens are kept in memory and are not written to disk by this tool.
- The browser profile keeps your SJ sign-in between runs. It is stored in your user data folder:
  `~/.local/share/sj-docs-collector/browser-profile` on Linux, `~/Library/Application Support/sj-docs-collector/browser-profile` on macOS and `%LOCALAPPDATA%\sj-docs-collector\browser-profile` on Windows. Delete that folder to sign out.
- Each output folder contains `.sj-docs-collector.json`, which lists the downloaded receipt IDs. A receipt ID is enough to download that receipt from SJ, so treat the file (and the PDFs) as private.

## Troubleshooting

**The browser shows a certificate error, or downloads fail with `CERTIFICATE_VERIFY_FAILED`.**
Your network probably inspects HTTPS traffic with a company certificate (for example Zscaler).

- On Linux, Chromium reads trusted certificates from `~/.pki/nssdb`. Add your company's root certificate there:
  ```bash
  sudo apt install libnss3-tools
  certutil -d sql:$HOME/.pki/nssdb -A -t "C,," -n "Company Root CA" -i /path/to/company-root.crt
  ```
- Python 3.13 and later reject some of these certificates under its strict checks. Run with `--no-strict-x509`. The certificate chain is still verified.

**"Timed out waiting for sign-in."** The tool waits until the purchase history page has loaded your purchases. Make sure you end up on that page after signing in, or raise `--login-timeout`.

**HTTP 401 or "session expired".** Run the tool again. If it keeps happening, delete the browser profile folder and sign in again.

## Development

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python -m playwright install chromium

pytest
ruff check .
ruff format --check .
```

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
