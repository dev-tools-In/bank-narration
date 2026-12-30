"""Layouts seen in public statements and parsers. All names, VPAs and numbers are made up."""

from __future__ import annotations

import random
import time
from typing import Any

import pytest

from bank_narration import Narration, parse

RRN = "412345678901"
UTR = "HDFCN26010300001"


def upi(**fields: Any) -> dict[str, Any]:
    return {"channel": "UPI", "reference": RRN, **fields}


def imps(**fields: Any) -> dict[str, Any]:
    return {"channel": "IMPS", "reference": RRN, **fields}


HDFC: list[tuple[str, dict[str, Any]]] = [
    (
        f"UPI-RAMESH STORES-ramesh@okaxis-HDFC0001234-{RRN}-PAYMENT",
        upi(
            counterparty="RAMESH STORES", vpa="ramesh@okaxis", ifsc="HDFC0001234", bank="HDFC", note="PAYMENT"
        ),
    ),
    (
        f"UPI-RAMESH STORES-PAYTMQR28100@PTYS-YESB0PTMUPI-{RRN}-UPI",
        upi(counterparty="RAMESH STORES", vpa="PAYTMQR28100@PTYS", ifsc="YESB0PTMUPI", bank="YESB"),
    ),
    (
        f"UPI-XXXXXXXXXX0051-HDFC0000001-{RRN}-PAYMENT FROM PHONE",
        upi(ifsc="HDFC0000001", bank="HDFC", note="PAYMENT FROM PHONE"),
    ),
    (f"UPI-SWIGGY-swiggy@icici-{RRN}", upi(counterparty="SWIGGY", vpa="swiggy@icici")),
    # A hyphen in the name or the VPA: a space or the letter case settles it.
    (
        f"UPI-COCA-COLA INDIA-coke@ybl-YESB0000001-{RRN}-UPI",
        upi(counterparty="COCA-COLA INDIA", vpa="coke@ybl", ifsc="YESB0000001", bank="YESB"),
    ),
    (
        f"UPI-ZOMATO-zomato-order@paytm-YESB0000001-{RRN}-UPI",
        upi(counterparty="ZOMATO", vpa="zomato-order@paytm", ifsc="YESB0000001", bank="YESB"),
    ),
    # Same case everywhere: two readings fit, so neither is returned.
    (f"UPI-COCA-COLA-COKE@YBL-YESB0000001-{RRN}-UPI", upi(ifsc="YESB0000001", bank="YESB")),
    (
        f"REV-UPI-ACME TRADERS-acme01@okicici-ICIC0DC0099-{RRN}-NA",
        upi(
            counterparty="ACME TRADERS",
            vpa="acme01@okicici",
            ifsc="ICIC0DC0099",
            bank="ICIC",
            is_reversal=True,
        ),
    ),
    # Not a 12-digit RRN, so no reference.
    (
        "UPI-SWIGGY-swiggy.stores@axb-UTIB0000100-72-Order",
        {
            "channel": "UPI",
            "counterparty": "SWIGGY",
            "vpa": "swiggy.stores@axb",
            "ifsc": "UTIB0000100",
            "bank": "UTIB",
            "note": "Order",
        },
    ),
    (
        f"NEFT CR-CITI0000001-ACME SOFTWARE PVT LTD-ASHA RAO-{UTR}",
        {
            "channel": "NEFT",
            "direction": "credit",
            "counterparty": "ACME SOFTWARE PVT LTD",
            "ifsc": "CITI0000001",
            "bank": "CITI",
            "reference": UTR,
        },
    ),
    (
        "NEFT DR-HDFC0000123-MEYER ORGANICS PVT LTD-NETBANK",
        {
            "channel": "NEFT",
            "direction": "debit",
            "counterparty": "MEYER ORGANICS PVT LTD",
            "ifsc": "HDFC0000123",
            "bank": "HDFC",
        },
    ),
    (
        "RTGS CR-ICIC0000001-ACME LTD-ASHA RAO-ICICR52026110300011234",
        {
            "channel": "RTGS",
            "direction": "credit",
            "counterparty": "ACME LTD",
            "ifsc": "ICIC0000001",
            "bank": "ICIC",
            "reference": "ICICR52026110300011234",
        },
    ),
    (
        f"IMPS-{RRN}-DEEPAK VERMA-SBIN-XXXXXXX1234-RENT",
        imps(counterparty="DEEPAK VERMA", bank="SBIN", note="RENT"),
    ),
    # RENT has four letters but is not a bank code.
    (f"IMPS-{RRN}-DEEPAK VERMA-RENT", imps(counterparty="DEEPAK VERMA", note="RENT")),
    (
        "ACH D- BAJAJ FINANCE LTD-4012345678",
        {
            "channel": "NACH",
            "direction": "debit",
            "counterparty": "BAJAJ FINANCE LTD",
            "reference": "4012345678",
        },
    ),
    (
        "ACH D- TP ACH ACME LOANS-1584396947",
        {"channel": "NACH", "direction": "debit", "counterparty": "ACME LOANS", "reference": "1584396947"},
    ),
    (
        "ACH C- ACME DIVIDEND-0001234567",
        {
            "channel": "NACH",
            "direction": "credit",
            "counterparty": "ACME DIVIDEND",
            "reference": "0001234567",
        },
    ),
    (
        "POS 401234XXXXXX1234 STARBUCKS BANGALORE",
        {"channel": "CARD", "counterparty": "STARBUCKS BANGALORE"},
    ),
    ("ATW-512967XXXXXX4021-S1ANCH12-CHENNAI", {"channel": "ATM"}),
    ("NWD-512967XXXXXX4021-AB123456-PUNE", {"channel": "ATM"}),
    (f".IMPS P2A CHARGES {RRN} INCL GST", {"channel": "CHARGES"}),
    ("CHQ PAID-MICR CTS-NEW DELHI-ASHA RAO", {"channel": "CHEQUE"}),
]

SBI: list[tuple[str, dict[str, Any]]] = [
    (
        f"TO TRANSFER-UPI/DR/{RRN}/ASHA STO/YESB/asha@ybl/Payment--",
        upi(direction="debit", counterparty="ASHA STO", bank="YESB", vpa="asha@ybl", note="Payment"),
    ),
    # The VPA is cut before its "@", so it is not a VPA.
    (
        f"DEP TFR UPI/CR/{RRN}/RAVI K/SBIN/ravi.k198/UPI",
        upi(direction="credit", counterparty="RAVI K", bank="SBIN"),
    ),
    (
        f"BY TRANSFER-NEFT*HDFC0000240*{UTR}*ACME CORP*--",
        {
            "channel": "NEFT",
            "direction": "credit",
            "counterparty": "ACME CORP",
            "ifsc": "HDFC0000240",
            "bank": "HDFC",
            "reference": UTR,
        },
    ),
    (
        f"TO TRANSFER-INB IMPS/P2A/{RRN}/XXXXXXX1234/ASHA RAO--",
        imps(direction="debit", counterparty="ASHA RAO"),
    ),
    ("CREDIT INTEREST CAPITALISED", {"channel": "INTEREST"}),
    ("ATM WDL ANNUAL FEE", {"channel": "CHARGES"}),
]

ICICI: list[tuple[str, dict[str, Any]]] = [
    (
        f"UPI/{RRN}/payment on CRED/credcc@yesbank/Yes Bank Ltd/ICId31d257a8f444dacbb09187",
        upi(vpa="credcc@yesbank", bank="Yes Bank Ltd", note="payment on CRED"),
    ),
    (
        f"UPI/BLINKIT/blinkit@ybl/Groceries/YES BANK/{RRN}",
        upi(counterparty="BLINKIT", vpa="blinkit@ybl", bank="YES BANK", note="Groceries"),
    ),
    (
        f"MMT/IMPS/{RRN}/Oct26Rent/ASHA RAO/INDB0001454/chgRs5.00GSTRs0.90",
        imps(counterparty="ASHA RAO", ifsc="INDB0001454", bank="INDB", note="Oct26Rent"),
    ),
    (
        f"MMT/IMPS/{RRN}/Lemrr/ARUN RAMA /HDFC BANK LTD",
        imps(counterparty="ARUN RAMA", bank="HDFC BANK LTD", note="Lemrr"),
    ),
    (
        f"MMT/IMPS/{RRN}/PRIYA NAIR/SBIN0001234",
        imps(counterparty="PRIYA NAIR", ifsc="SBIN0001234", bank="SBIN"),
    ),
    (f"MMT/IMPS/{RRN}/Rent ", imps(note="Rent")),
    (
        "BIL/INFT/001758812148/RENT/ANITA DESAI",
        {
            "channel": "NETBANKING",
            "counterparty": "ANITA DESAI",
            "reference": "001758812148",
            "note": "RENT",
        },
    ),
    (
        "BIL/INFT/001234567890/CREDIT CARD/CC XX1234",
        {"channel": "NETBANKING", "reference": "001234567890", "note": "CREDIT CARD"},
    ),
    (
        "VPS/ZOMATO MEDIA PVT/202610121234/ZOMATO GOLD",
        {"channel": "CARD", "counterparty": "ZOMATO MEDIA PVT"},
    ),
    (
        "ACH/ACME BROKING LTD/ZER123456",
        {"channel": "NACH", "counterparty": "ACME BROKING LTD", "reference": "ZER123456"},
    ),
    ("Int.Pd:01-07-2026 to 30-09-2026", {"channel": "INTEREST"}),
    ("SMS CHARGES QTR SEP26", {"channel": "CHARGES"}),
]

AXIS: list[tuple[str, dict[str, Any]]] = [
    (
        f"UPI/P2M/{RRN}/SWIGGY LIMITED/Paid via/YES BANK",
        upi(counterparty="SWIGGY LIMITED", bank="YES BANK", note="Paid via"),
    ),
    (
        f"UPI/P2A/{RRN}/Mr Asha Rao/Sent u/State Bank Of India",
        upi(counterparty="Mr Asha Rao", bank="State Bank Of India", note="Sent u"),
    ),
    (
        f"IMPS/P2A/{RRN}/RAMA KRISHNA/HDFC0000123",
        imps(counterparty="RAMA KRISHNA", ifsc="HDFC0000123", bank="HDFC"),
    ),
    (
        "NEFT/MB/AXOMB40002200544/ASHA RAO",
        {"channel": "NEFT", "counterparty": "ASHA RAO", "reference": "AXOMB40002200544"},
    ),
    (
        "NEFT/AXISN26274123456/ACME SOFTWARE PVT LTD/HDFC BANK/SALARY",
        {
            "channel": "NEFT",
            "counterparty": "ACME SOFTWARE PVT LTD",
            "bank": "HDFC BANK",
            "reference": "AXISN26274123456",
            "note": "SALARY",
        },
    ),
    (
        "POS/DECATHLON SPORTS INDIA/BANGALORE/412345",
        {"channel": "CARD", "counterparty": "DECATHLON SPORTS INDIA"},
    ),
]

KOTAK: list[tuple[str, dict[str, Any]]] = [
    (f"UPI/ASHA STORES/{RRN}/chai", upi(counterparty="ASHA STORES", note="chai")),
    (
        f"SentIMPS{RRN}LOKESH G/CNRBX0758/KKBKTrans",
        imps(direction="debit", counterparty="LOKESH G", bank="CNRB"),
    ),
    (
        f"Recd:IMPS/{RRN}/ASHA RAO/KKBK/X1234/Rent",
        imps(direction="credit", counterparty="ASHA RAO", bank="KKBK", note="Rent"),
    ),
    (
        "NEFT HDFCH00995043028 ACME MUTUAL FUND",
        {"channel": "NEFT", "counterparty": "ACME MUTUAL FUND", "reference": "HDFCH00995043028"},
    ),
]

OTHERS: list[tuple[str, dict[str, Any]]] = [
    (
        f"UPI/DR/{RRN}/ASHA RAO/asha@okaxis/UTIB/Payment",
        upi(direction="debit", counterparty="ASHA RAO", vpa="asha@okaxis", bank="UTIB", note="Payment"),
    ),
    (f"UPI/{RRN}/CR/ASHA/PUNB", upi(direction="credit", counterparty="ASHA", bank="PUNB")),
    # P2V is a payment type, not a note.
    (f"UPI/{RRN}/P2V/asha@okaxis/ASHA RAO", upi(vpa="asha@okaxis")),
]

UNCLEAR: list[tuple[str, dict[str, Any]]] = [
    # Could be a name or a note.
    (f"IMPS/{RRN}/HOUSE RENT NOV", imps()),
    (f"UPI/{RRN}/ASHA", upi()),
    ("POS SETTLEMENT CR-PINELABS", {}),
    ("TRANSFER TO 4897691162093", {}),
    # The opening words give the direction, even when the rest is unknown.
    ("TO TRANSFER-SOMETHING ELSE", {"direction": "debit"}),
    ("SOMETHING ELSE", {}),
    ("", {}),
]

CASES = HDFC + SBI + ICICI + AXIS + KOTAK + OTHERS + UNCLEAR


@pytest.mark.parametrize(("text", "expected"), CASES, ids=[text[:50] for text, _ in CASES])
def test_layout(text: str, expected: dict[str, Any]) -> None:
    assert parse(text) == Narration(raw=text, **expected)


@pytest.mark.parametrize(
    "text",
    [
        f"UPI/DR/{RRN}/SCHOOL FEE/YESB/school@ybl/FEE",
        f"UPI-CHARGES STORE-shop@ybl-YESB0000001-{RRN}-INTEREST",
    ],
)
def test_charge_words_inside_a_payment_do_not_change_the_channel(text: str) -> None:
    assert parse(text).channel == "UPI"


def test_whitespace_and_case_do_not_matter() -> None:
    n = parse(f"  upi/dr/{RRN}/Asha\n Stores/YESB/asha@ybl/x ")
    assert (n.channel, n.direction, n.counterparty, n.reference) == ("UPI", "debit", "Asha Stores", RRN)


@pytest.mark.parametrize(
    "text", ["POSITIVE PAY", "UPILEX TRADERS", "NEFTY FIFTY", "ATMOSPHERE CAFE", "INTERESTING"]
)
def test_similar_words_are_not_channels(text: str) -> None:
    assert parse(text).channel is None


def test_rejects_non_strings() -> None:
    with pytest.raises(TypeError):
        parse(None)  # type: ignore[arg-type]


def test_to_dict_keeps_every_field() -> None:
    assert " ".join(parse("x").to_dict()) == (
        "raw channel direction counterparty vpa ifsc bank reference note is_reversal"
    )


def test_damaged_text_never_raises_and_returns_only_text_that_was_there() -> None:
    rng = random.Random(1)
    for _ in range(20_000):
        text = rng.choice(CASES)[0]
        cut = rng.randrange(len(text) + 1)
        junk = rng.choice(["", "-", "/", "@", "*", " ", "é", "ß", "//--"])
        text = text[:cut] + junk + text[cut + rng.randrange(4) :]
        n = parse(text)
        flat = "".join(text.split())
        for value in (n.counterparty, n.vpa, n.ifsc, n.reference, n.note, n.bank):
            assert value is None or (value and "".join(value.split()) in flat), (text, n)


def test_long_hostile_input_is_fast() -> None:
    start = time.perf_counter()
    for chunk in ("-", "/", "A-", "a-", "a@", "UPI-", "X", " ", "1", "a.-", "FEE "):
        for head in ("UPI-", "UPI-A-", "UPI/", "NEFT ", "ACH D- ", "POS ", "SentIMPS", ""):
            parse(head + chunk * 20_000 + "a@b")
    assert time.perf_counter() - start < 10
