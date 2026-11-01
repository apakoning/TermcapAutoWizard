# Changelog

## 0.3.0 — 2026-11-01

- Use ordered prompt keys and shared palette steps to simplify maintenance.
- Centralize export formatting and select preset data directly.
- Query terminal colour count once and handle malformed capability output.
- Check picker failures and reject out-of-range or multiline RGB selections.
- Emit literal shell escapes reliably and reject extra command-line arguments.
- Expand regression checks to palette correctness, terminal interaction and failure paths.


## 0.2.0 — 2026-10-30

- Corrected RGB separators and removed padded RGB numbers from generated escape sequences.
- Use a compatible preset on terminals without true-colour support.
- Abort cleanly when colour selection is cancelled.
- Removed stale references to miscellaneous scripts and the unused badge draft.
- Added automated regression checks and clarified installation and pager behaviour.
