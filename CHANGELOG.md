# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed

- Installation and development now use [uv](https://docs.astral.sh/uv/); dependencies are locked in `uv.lock`.

## [0.1.0] - 2026-12-29

### Added

- `sj-docs-collector` command: sign in to SJ in a browser window, then download
  purchase receipts for a date range as `SJ-YYYY-MM-DD-HH-mm.pdf`, named after
  the departure time.
- Automatic renewal of the access token during long runs.
- Skips receipts already downloaded to the output folder.
- Options `--dry-run`, `--exclude-zero-sek`, `--exclude-cancelled`,
  `--login-timeout`, `--profile-dir` and `--no-strict-x509`.

[0.1.0]: https://github.com/alouxndre-io/sj-docs-collector/releases/tag/v0.1.0
