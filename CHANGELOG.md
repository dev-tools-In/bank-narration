# Changelog

## 0.2.0 - 2026-12-30

- Stricter: `--csv` now stops with exit code 1 when a row has more cells than the header, and names the line. Before, the new values went into the wrong columns. The usual cause is a comma in a value without quotes, such as `1,200.00`. Empty cells after the last column are dropped, so files with trailing commas still work.
- Corrected the README: text with an unknown layout can still have a `direction`, and so can ATM, cheque, charge and interest entries.

## 0.1.0 - 2026-12-21

- First release: `parse()` and the `bank-narration` command.
