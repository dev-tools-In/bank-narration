"""Narration parser.

Banks write the same payment in different layouts, but the opening words and the
separator identify the layout. Each layout has one small function that reads its
segments. When two readings are possible, the field stays None.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Any, Literal

Channel = Literal[
    "UPI", "NEFT", "RTGS", "IMPS", "NACH", "NETBANKING", "CARD", "ATM", "CHEQUE", "CHARGES", "INTEREST"
]
Direction = Literal["debit", "credit"]


@dataclass(frozen=True)
class Narration:
    """Fields read from one narration. None means absent or ambiguous."""

    raw: str
    channel: Channel | None = None
    direction: Direction | None = None
    """Only set when the narration itself says so."""
    counterparty: str | None = None
    """The other party as the bank printed it, which may be cut short."""
    vpa: str | None = None
    ifsc: str | None = None
    bank: str | None = None
    """The other party's bank: a 4-letter code such as "YESB", or the name printed by the bank."""
    reference: str | None = None
    """UPI/IMPS RRN, NEFT/RTGS UTR, NACH reference or net-banking transaction id."""
    note: str | None = None
    is_reversal: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


_Fields = dict[str, Any]

_IFSC = re.compile(r"[A-Z]{4}0[A-Z0-9]{6}", re.I)
_VPA = re.compile(r"[A-Z0-9._\-]+@[A-Z][A-Z0-9]*", re.I)
_RRN = re.compile(r"[0-9]{12}")
_BANK_NAME = re.compile(r"\bBANK\b", re.I)
_MASKED = re.compile(r"[X*]{2,}[0-9]*|X[0-9]+|[0-9]+[X*]+[0-9]*", re.I)
_EMPTY = {"", "NA", "N/A", "NULL", "NONE", "UPI", "IMPS", "NEFT", "RTGS", "P2A", "P2M", "P2V"}

# Needed where a 4-letter segment could also be a note such as RENT or FOOD.
_BANK_CODES = frozenset(
    "AIRP AUBL BARB BDBL BKID CBIN CITI CIUB CNRB CSBK DBSS DCBL DEUT DLXB ESFB FDRL FINO HDFC HSBC IBKL "
    "ICIC IDFB IDIB INDB IOBA IPOS JAKA JIOP KARB KKBK KVBL MAHB NSPB PSIB PUNB PYTM RATN SBIN SCBL SIBL "
    "TMBL UBIN UCBA UJVN USFB UTIB YESB".split()
)


def _digits(s: str) -> int:
    return sum(c.isdigit() for c in s)


def _is_utr(s: str) -> bool:
    """NEFT UTRs have 16 characters and RTGS UTRs 22."""
    return len(s) in (16, 22) and s.isascii() and s.isalnum() and s[0].isalpha() and _digits(s) >= 8


def _is_code(s: str) -> bool:
    """A reference, account or terminal number instead of words."""
    return " " not in s and (_digits(s) >= 4 and _digits(s) * 2 >= len(s) or bool(_MASKED.fullmatch(s)))


def _split(s: str, sep: str) -> list[str]:
    return [part.strip() for part in s.split(sep)]


def _text(s: str) -> str | None:
    s = s.strip(" -/*")
    return None if s.upper() in _EMPTY else s


def _name(s: str) -> str | None:
    s = s.strip(" -/*,")
    if s.upper() in _EMPTY or _is_code(s) or _IFSC.fullmatch(s) or "@" in s:
        return None
    return s if sum(c.isalpha() for c in s) >= 2 else None


def _bank(s: str) -> _Fields:
    """The bank fields held by a segment, or {} when it does not name a bank."""
    if _IFSC.fullmatch(s):
        return {"ifsc": s, "bank": s[:4]}
    if s.upper() in _BANK_CODES or _BANK_NAME.search(s):
        return {"bank": s}
    return {}


def _name_then_rest(parts: list[str]) -> _Fields:
    """NAME, then a bank and a note in either order."""
    while parts and _MASKED.fullmatch(parts[0]):
        parts = parts[1:]
    if not parts:
        return {}
    out: _Fields = {"counterparty": _name(parts[0])}
    notes = []
    for part in parts[1:]:
        found = _bank(part) if "bank" not in out else {}
        if found:
            out.update(found)
        elif _text(part) and not _is_code(part):
            notes.append(_text(part))
    if len(notes) == 1:
        out["note"] = notes[0]
    return out


# --- UPI ---------------------------------------------------------------------


def _name_and_vpa(parts: list[str]) -> _Fields:
    """Split NAME-VPA when either may contain a hyphen."""
    name, local = parts[:-1], parts[-1:]
    if not name:
        return {"vpa": local[0]}
    while len(name) > 1:
        piece = name[-1]
        handle = local[0].split("@")[0]
        if not re.fullmatch(r"[A-Za-z0-9._]+", piece):
            break  # A VPA cannot hold a space, so this belongs to the name.
        if piece.islower() and handle.islower() and not name[0].islower():
            local.insert(0, name.pop())
        elif piece.isupper() and handle.islower():
            break
        else:
            return {}
    return {"counterparty": _name("-".join(name)), "vpa": "-".join(local)}


def _upi_dash(s: str) -> _Fields:
    """HDFC: NAME-VPA-IFSC-RRN-NOTE"""
    parts = _split(s, "-")
    out: _Fields = {}
    at = next((i for i, p in enumerate(parts) if _VPA.fullmatch(p)), None)
    if at is not None:
        out.update(_name_and_vpa(parts[: at + 1]))
        parts = parts[at + 1 :]
    elif len(parts) > 1 and (_IFSC.fullmatch(parts[1]) or _RRN.fullmatch(parts[1])):
        out["counterparty"] = _name(parts[0])
        parts = parts[1:]
    if parts and _IFSC.fullmatch(parts[0]):
        out.update(_bank(parts.pop(0)))
    if parts and parts[0].isdigit():
        ref = parts.pop(0)
        if _RRN.fullmatch(ref):
            out["reference"] = ref
        out["note"] = _text("-".join(parts))
    return out


def _upi_slash(s: str) -> _Fields:
    parts = _split(s, "/")
    out: _Fields = {}
    if len(parts) > 2 and _RRN.fullmatch(parts[0]) and parts[1].upper() in ("DR", "CR"):
        parts[:2] = parts[1], parts[0]  # Canara: RRN/DR/NAME/BANK
    kind = parts[0].upper()
    if kind in ("DR", "CR", "REV", "REVERSAL", "P2A", "P2M", "P2P"):
        parts = parts[1:]
    if kind in ("REV", "REVERSAL"):
        out["is_reversal"] = True
    elif kind in ("DR", "CR"):
        out["direction"] = "debit" if kind == "DR" else "credit"

    at = next((i for i, p in enumerate(parts) if _RRN.fullmatch(p)), None)
    if at is None:
        return out
    out["reference"] = parts[at]
    before, after = parts[:at], parts[at + 1 :]

    if kind in ("DR", "CR") and not before:  # SBI: RRN/NAME/BANK/VPA/NOTE, others: RRN/NAME/VPA/BANK/NOTE
        if len(after) > 2 and _VPA.fullmatch(after[1]):
            after[1:3] = after[2], after[1]
        if after:
            out["counterparty"] = _name(after[0])
        if len(after) > 1:
            out.update(_bank(after[1]))
        if len(after) > 2 and _VPA.fullmatch(after[2]):
            out["vpa"] = after[2]
        if len(after) > 3:
            out["note"] = _text("/".join(after[3:]))
    elif kind in ("P2A", "P2M", "P2P") and not before:  # Axis: RRN/NAME/NOTE/BANK
        out.update(_name_then_rest(after))
    elif not before and len(after) > 1 and _VPA.fullmatch(after[1]):  # ICICI: RRN/NOTE/VPA/BANK/ID
        out.update(note=_text(after[0]), vpa=after[1])
        if len(after) > 2:
            out.update(_bank(after[2]))
    elif len(before) >= 2 and _VPA.fullmatch(before[1]):  # ICICI: NAME/VPA/NOTE/BANK/RRN
        out.update(counterparty=_name(before[0]), vpa=before[1])
        if len(before) == 4:
            out.update(note=_text(before[2]), **_bank(before[3]))
    elif len(before) == 1:  # Kotak: NAME/RRN/NOTE
        out["counterparty"] = _name(before[0])
        out["note"] = _text("/".join(after))
    return out


def _upi(s: str, sep: str) -> _Fields:
    return _upi_dash(s) if sep == "-" else _upi_slash(s)


# --- Bank transfers ----------------------------------------------------------


def _neft(s: str, sep: str) -> _Fields:
    """NEFT and RTGS: codes in any order, and the first words are the other party."""
    if sep == " ":  # Kotak: UTR NAME
        utr, _, name = s.partition(" ")
        return {"reference": utr, "counterparty": _name(name)} if _is_utr(utr) else {}
    parts = _split(s, sep)
    if len(parts) > 1 and sep == "/" and len(parts[0]) <= 3:  # Axis: MB/UTR/NAME
        parts = parts[1:]
    out: _Fields = {}
    ref = next((p for p in parts if _is_utr(p)), None)
    if ref:
        out["reference"] = ref
    ifsc = next((p for p in parts if _IFSC.fullmatch(p)), None)
    if ifsc:
        out.update(_bank(ifsc))
    if not ref and not ifsc:
        return out
    words = [p for p in parts if not _is_code(p) and not _is_utr(p) and not _IFSC.fullmatch(p)]
    if sep == "/":
        out = {**_name_then_rest(words), **out}
    elif words:
        out["counterparty"] = _name(words[0])
    return out


def _imps(s: str, sep: str) -> _Fields:
    parts = _split(s, sep)
    typed = parts[0].upper() in ("P2A", "P2M")
    if typed:
        parts = parts[1:]
    if not parts or not _RRN.fullmatch(parts[0]):
        return {}
    out: _Fields = {"reference": parts[0]}
    if typed or sep == "-":
        out.update(_name_then_rest(parts[1:]))
    return out


def _mmt(s: str, sep: str) -> _Fields:
    """ICICI: RRN/NOTE/NAME/BANK, where NOTE may be missing."""
    parts = _split(s, "/")
    if not _RRN.fullmatch(parts[0]):
        return {}
    out: _Fields = {"reference": parts[0]}
    rest = [p for p in parts[1:] if p]
    if len(rest) == 1:
        out["note"] = _text(rest[0])
    elif len(rest) == 2 and _bank(rest[1]):
        out.update(counterparty=_name(rest[0]), **_bank(rest[1]))
    elif len(rest) > 2:
        out.update(note=_text(rest[0]), counterparty=_name(rest[1]), **_bank(rest[2]))
    return out


def _sent_imps(s: str, sep: str) -> _Fields:
    """Kotak: RRN and NAME joined, then a masked IFSC."""
    name, _, rest = s[12:].partition("/")
    out: _Fields = {"direction": "debit", "reference": s[:12], "counterparty": _name(name)}
    bank = re.match(r"([A-Z]{4})X[0-9]{4}(?:/|$)", rest)
    if bank:
        out["bank"] = bank[1]
    return out


def _received(s: str, sep: str) -> _Fields:
    """Kotak: RRN/NAME/BANK/ACCOUNT/NOTE"""
    return {"direction": "credit", **_imps("P2A/" + s, "/")}


def _inft(s: str, sep: str) -> _Fields:
    """ICICI: ID/NOTE/NAME"""
    parts = _split(s, "/")
    out: _Fields = {}
    if _is_code(parts[0]):
        out["reference"] = parts[0]
        if len(parts) > 1:
            out["note"] = _text(parts[1])
        if len(parts) > 2 and not _digits(parts[2]):
            out["counterparty"] = _name(parts[2])
    return out


def _nach(s: str, sep: str) -> _Fields:
    out: _Fields = {}
    side = re.match(r"(DR|CR|D|C)\b[\s\-/]*", s, re.I)
    if side:
        out["direction"] = "debit" if side[1].upper().startswith("D") else "credit"
        s = s[side.end() :]
        sep = "-"
    s = re.sub(r"^TP ACH\s+", "", s, flags=re.I)
    parts = _split(s, sep)
    ref = next((p for p in parts[1:] if _is_code(p)), None)
    if ref:
        out.update(counterparty=_name(parts[0]), reference=ref)
    return out


# --- Cards and bank entries --------------------------------------------------


def _card(s: str, sep: str) -> _Fields:
    if sep == "/":
        return {"counterparty": _name(s.split("/", 1)[0])}
    number, _, merchant = s.partition(" ")
    return {"counterparty": _name(merchant)} if _MASKED.fullmatch(number) else {}


def _nothing(s: str, sep: str) -> _Fields:
    return {}


_CHARGE_WORDS = (
    "UPI|IMPS|NEFT|RTGS|NACH|ACH|ECS|P2A|P2M|ATM|POS|SMS|DC|CHQ|CHEQUE|CASH|CARD|DEBIT|CREDIT|WDL|BOOK|BANK|"
    "ACCOUNT|A/C|AMC|MIN|MINIMUM|NON|BAL|BALANCE|MAINTENANCE|SERVICE|ANNUAL|QUARTERLY|MONTHLY|YEARLY|LOCKER|"
    "ALERT|INSTA|OUTWARD|INWARD|RETURN|RTN|TXN|TRANSACTION|PROCESSING|LATE|PAYMENT|DEPOSIT|HANDLING"
)

# Tried in order: the first pattern that matches the start of the narration wins.
_LAYOUTS: list[tuple[Channel, re.Pattern[str], Callable[[str, str], _Fields]]] = [
    (
        "CHARGES",
        re.compile(rf"\W*(?:(?:{_CHARGE_WORDS})\s+){{0,6}}(?:CHARGES?|CHRGS?|CHGS?|FEES?)\b"),
        _nothing,
    ),
    ("INTEREST", re.compile(r"\W*(?:(?:CREDIT |DEBIT |SB )?INTEREST\b|INT\.? ?PD\b)"), _nothing),
    ("IMPS", re.compile(r"MMT/IMPS(?P<sep>/)"), _mmt),
    ("IMPS", re.compile(r"SENTIMPS(?=[0-9]{12}\D)"), _sent_imps),
    ("IMPS", re.compile(r"RECD:\s*IMPS(?P<sep>/)"), _received),
    ("NETBANKING", re.compile(r"(?:BIL|INF)/INFT(?P<sep>/)"), _inft),
    ("UPI", re.compile(r"UPI(?P<sep>[-/])\s*"), _upi),
    ("NEFT", re.compile(r"NEFT(?: (?P<side>CR|DR))?(?P<sep>[-/* ])\s*"), _neft),
    ("RTGS", re.compile(r"RTGS(?: (?P<side>CR|DR))?(?P<sep>[-/* ])\s*"), _neft),
    ("IMPS", re.compile(r"IMPS(?P<sep>[-/])\s*"), _imps),
    ("NACH", re.compile(r"N?ACH(?P<sep>[-/ ])\s*"), _nach),
    ("ATM", re.compile(r"(?:ATW|NWD|EAW|ATM)\b"), _nothing),
    ("CARD", re.compile(r"POS(?!\s+SETTLEMENT)(?P<sep>[/ ])\s*"), _card),
    ("CARD", re.compile(r"(?:VPS|IPS)(?P<sep>/)"), _card),
    ("CARD", re.compile(r"ECOM PUR\b"), _nothing),
    ("CHEQUE", re.compile(r"(?:CHQ|CHEQUE)\b"), _nothing),
]

_PREFIXES: list[tuple[re.Pattern[str], _Fields]] = [
    (re.compile(r"(?:TO TRANSFER|WDL TFR)\s*-?\s*"), {"direction": "debit"}),
    (re.compile(r"(?:BY TRANSFER|DEP TFR)\s*-?\s*"), {"direction": "credit"}),
    (re.compile(r"REV-(?=UPI|IMPS|NEFT|RTGS)"), {"is_reversal": True}),
    (re.compile(r"INB (?=IMPS|NEFT|RTGS|UPI)"), {}),
]

_NOT_ASCII_UPPER = str.maketrans("abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ")


def parse(narration: str) -> Narration:
    """Read the fields of one bank statement narration.

    Unknown text is not an error: the result then has ``channel=None``.
    """
    if not isinstance(narration, str):
        raise TypeError(f"narration must be a str, not {type(narration).__name__}")
    text = " ".join(narration.split())
    # Unlike str.upper(), this keeps the length, so match positions fit `text`.
    upper = text.translate(_NOT_ASCII_UPPER)
    fields: _Fields = {}
    start = 0
    for prefix, found in _PREFIXES:
        match = prefix.match(upper, start)
        if match:
            fields.update(found)
            start = match.end()
    for channel, pattern, read in _LAYOUTS:
        match = pattern.match(upper, start)
        if not match:
            continue
        groups = match.groupdict()
        fields["channel"] = channel
        if groups.get("side"):
            fields["direction"] = "debit" if groups["side"] == "DR" else "credit"
        fields.update(read(text[match.end() :].rstrip(" -"), groups.get("sep") or ""))
        break
    return Narration(raw=narration, **fields)
