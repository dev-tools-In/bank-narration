# bank-narration

[![PyPI](https://img.shields.io/pypi/v/bank-narration)](https://pypi.org/project/bank-narration/)
[![CI](https://github.com/dev-tools-In/bank-narration/actions/workflows/ci.yml/badge.svg)](https://github.com/dev-tools-In/bank-narration/actions/workflows/ci.yml)

Indian bank statements hide the payee, UPI ID, IFSC and reference number inside one line of text, and
every bank writes that line differently. `bank-narration` turns it into fields you can match and search.

- Works offline and has no dependencies.
- Returns `None` when a narration can be read two ways. It does not pick one for you.
- Fully typed. Python 3.10 or later.

```sh
pip install bank-narration
```

## Python

```python
from bank_narration import parse

n = parse("UPI-RAMESH STORES-ramesh@okaxis-HDFC0001234-412345678901-PAYMENT")

n.channel  # "UPI"
n.counterparty  # "RAMESH STORES"
n.vpa  # "ramesh@okaxis"
n.ifsc  # "HDFC0001234"
n.bank  # "HDFC"
n.reference  # "412345678901"
n.note  # "PAYMENT"
```

You do not need to say which bank the statement came from:

```python
parse("TO TRANSFER-UPI/DR/412345678901/ASHA STO/YESB/asha@ybl/Payment--").direction  # "debit"
parse("MMT/IMPS/412345678901/Oct26Rent/ASHA RAO/INDB0001454").counterparty  # "ASHA RAO"
parse("NEFT/MB/AXOMB40002200544/ASHA RAO").reference  # "AXOMB40002200544"
```

### Fields

| Field | Meaning |
| --- | --- |
| `raw` | The text you passed in |
| `channel` | `UPI`, `NEFT`, `RTGS`, `IMPS`, `NACH`, `NETBANKING`, `CARD`, `ATM`, `CHEQUE`, `CHARGES`, `INTEREST` or `None` |
| `direction` | `debit` or `credit`, only when the narration itself says so |
| `counterparty` | The other party as printed. Banks often cut names short, and card entries may include the city |
| `vpa` | UPI ID. `None` when the bank cut it before the `@` |
| `ifsc` | IFSC of the other party's bank |
| `bank` | 4-letter bank code, or the bank name as printed |
| `reference` | 12-digit UPI/IMPS RRN, 16 or 22 character NEFT/RTGS UTR, NACH reference or net-banking ID |
| `note` | The payer's remark |
| `is_reversal` | `True` when the narration marks a reversal |

`n.to_dict()` returns all of them as a dictionary. Text that is not recognised is not an error:
`channel` is then `None`. `direction` can still be set, because opening words such as `TO TRANSFER` give it.

With pandas:

```python
fields = df["Narration"].fillna("").map(lambda text: parse(text).to_dict()).apply(pd.Series)
df = df.join(fields.add_prefix("narration_"))
```

## Command line

```sh
bank-narration "UPI/P2M/412345678901/SWIGGY LIMITED/Paid via/YES BANK"
bank-narration --csv statement.csv --column Narration -o parsed.csv
```

The second command keeps your columns and adds `narration_channel`, `narration_counterparty` and so on. The
header must be on the first line of the file, so remove any account details above it. A row with more cells than
the header is an error, and nothing is written. The usual cause is a comma in a value without quotes, such as
`1,200.00`. Empty cells after the last column are dropped.

## Supported layouts

| Bank | Layouts |
| --- | --- |
| HDFC | UPI, NEFT, RTGS, IMPS, ACH, POS, ATM, cheque, charges |
| SBI | UPI, NEFT, IMPS, interest, charges |
| ICICI | UPI (two layouts), IMPS, net banking, ACH, card, interest, charges |
| Axis | UPI, IMPS, NEFT, POS |
| Kotak | UPI, IMPS, NEFT |

Other banks that use one of these layouts work too.

Banks do not publish these layouts. They were collected from public samples, so your bank may use one that is
missing or slightly different. ATM, cheque, charge and interest entries get a `channel`, but no counterparty or reference.

A counterparty name that contains the separator, such as `A-ONE TRADERS` in an HDFC NEFT line, can come out
shortened or empty.

Found a layout that is missing or wrong? [Open an issue](https://github.com/dev-tools-In/bank-narration/issues)
with the narration. **Replace names, UPI IDs, account numbers and reference numbers first**, keeping the same
length and separators.

## Development

```sh
pip install -e . pytest mypy ruff
pytest
ruff check . && ruff format --check . && mypy
```

To release, set the new version in `pyproject.toml` and `src/bank_narration/__init__.py`, add a section for it to
`CHANGELOG.md` and merge to `main`. Then push a matching `vX.Y.Z` tag. The release workflow runs the tests, publishes to
PyPI and creates the GitHub release.

## License

MIT
