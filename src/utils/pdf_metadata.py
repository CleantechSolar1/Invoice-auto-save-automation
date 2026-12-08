"""Small PDF text helpers for recovering invoice metadata from generated invoices."""

import re
import zlib
from typing import Optional, Tuple

from src.parsers.invoice_subject_parser import MONTH_NAME_TO_NUMBER, MONTH_NUMBER_TO_NAME

PDF_TEXT_STRING = re.compile(rb"\(((?:\\.|[^\\)])*)\)\s*Tj")
PDF_MONTH = re.compile(r"\b([A-Za-z]{3,9})\s*[-/]\s*(20\d{2})\b", re.IGNORECASE)


def extract_invoice_period(pdf_bytes: bytes) -> Optional[Tuple[str, int]]:
    """Read an explicit ``Invoice Month`` field from common generated PDF text streams."""
    streams = [pdf_bytes]
    for match in re.finditer(rb"stream\r?\n", pdf_bytes):
        end = pdf_bytes.find(b"endstream", match.end())
        if end < 0:
            continue
        payload = pdf_bytes[match.end():end].strip(b"\r\n")
        try:
            streams.append(zlib.decompress(payload))
        except zlib.error:
            continue

    for stream in streams:
        tokens = [
            token.group(1).decode("latin1", errors="ignore")
            for token in PDF_TEXT_STRING.finditer(stream)
        ]
        for index, token in enumerate(tokens):
            if "invoice month" not in token.lower():
                continue
            value = " ".join(tokens[index + 1:index + 5])
            match = PDF_MONTH.search(value)
            if not match:
                continue
            month_number = MONTH_NAME_TO_NUMBER.get(match.group(1).lower())
            if month_number:
                return MONTH_NUMBER_TO_NAME[month_number], int(match.group(2))
    return None
