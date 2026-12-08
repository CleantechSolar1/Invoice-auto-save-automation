"""Invoice email subject parsing and metadata extraction."""

import re
from typing import Any, Dict, Optional, Tuple

# Mapping of month names to their 2-digit numerical string
MONTH_NAME_TO_NUMBER = {
    "january": "01",
    "jan": "01",
    "february": "02",
    "feb": "02",
    "march": "03",
    "mar": "03",
    "april": "04",
    "apr": "04",
    "may": "05",
    "june": "06",
    "jun": "06",
    "july": "07",
    "jul": "07",
    "august": "08",
    "aug": "08",
    "september": "09",
    "sept": "09",
    "sep": "09",
    "october": "10",
    "oct": "10",
    "november": "11",
    "nov": "11",
    "december": "12",
    "dec": "12",
}
MONTH_NUMBER_TO_NAME = {
    "01": "January", "02": "February", "03": "March", "04": "April",
    "05": "May", "06": "June", "07": "July", "08": "August",
    "09": "September", "10": "October", "11": "November", "12": "December",
}

# Regex for matching the required subject phrase and period
# Requires exact 4-digit year: \b\d{4}\b
PERIOD_REGEX = re.compile(
    r"Invoice\s+for\s+the\s+month\s+of\s+([A-Za-z]+)\s+(\d+)\b",
    re.IGNORECASE,
)

# Regex for O&M code with a two-letter country prefix and numeric identifier.
OM_CODE_REGEX = re.compile(r"\b[A-Z]{2}-\d+\b", re.IGNORECASE)

# Regex for reference / invoice numbers that might follow client name
# Examples: IN1821191, INV12345, 1821191
INVOICE_REF_REGEX = re.compile(
    r"\b(?:[A-Z]{1,4})?\d{5,}[A-Z]{0,2}\b",
    re.IGNORECASE,
)


class SubjectParserError(Exception):
    """Base exception for subject parsing errors."""
    pass


class SubjectValidationError(SubjectParserError):
    """Raised when subject does not contain 'Invoice for the month of'."""
    pass


class OMCodeNotFoundError(SubjectParserError):
    """Raised when no two-letter country O&M code is present in the subject."""
    pass


class InvoicePeriodError(SubjectParserError):
    """Raised when the invoice month or year is invalid or missing."""
    pass


class ClientNameNotFoundError(SubjectParserError):
    """Raised when client name cannot be extracted from the subject."""
    pass


def is_valid_invoice_subject(subject: Optional[str]) -> bool:
    """Check whether subject contains the required phrase 'Invoice for the month of'."""
    if not subject:
        return False
    return "invoice for the month of" in subject.lower()


def extract_period(subject: str) -> Tuple[str, int, str]:
    """Extract month, year, and calculate SharePoint month folder (YYMM).

    Returns:
        Tuple of (month_title_case, year_int, yymm_folder)

    Raises:
        SubjectValidationError: If 'Invoice for the month of' is missing.
        InvoicePeriodError: If month name is unknown or year is not 4 digits.
    """
    if not is_valid_invoice_subject(subject):
        raise SubjectValidationError(
            f"Subject does not contain 'Invoice for the month of': '{subject}'"
        )

    match = PERIOD_REGEX.search(subject)
    if not match:
        raise InvoicePeriodError(
            f"Could not parse month and year after 'Invoice for the month of' in: '{subject}'"
        )

    raw_month = match.group(1).strip()
    raw_year = match.group(2).strip()

    month_key = raw_month.lower()
    if month_key not in MONTH_NAME_TO_NUMBER:
        raise InvoicePeriodError(
            f"Invalid month name '{raw_month}'. Expected a full or abbreviated month name."
        )

    if len(raw_year) != 4 or not raw_year.isdigit():
        raise InvoicePeriodError(
            f"Invalid year '{raw_year}'. Expected exactly 4 digits (e.g. 2026)."
        )

    year_int = int(raw_year)
    month_num = MONTH_NAME_TO_NUMBER[month_key]
    month_title = MONTH_NUMBER_TO_NAME[month_num]
    yy = str(year_int)[-2:]
    month_folder = f"{yy}{month_num}"

    return month_title, year_int, month_folder


def extract_om_code(subject: str) -> str:
    """Extract O&M code such as IN-117, ID-006, or KH-009.

    Raises:
        OMCodeNotFoundError: If no valid country O&M code is found.
    """
    match = OM_CODE_REGEX.search(subject)
    if not match:
        raise OMCodeNotFoundError(
            f"O&M code matching a two-letter country prefix and number (e.g. IN-117) was not found in subject: '{subject}'"
        )
    return match.group(0).upper()


def extract_client_name(subject: str, om_code: str) -> str:
    """Extract the client name portion before invoice/reference number and O&M code.

    Examples:
        'GRUPO ANTOLIN INDIA - CHENNAI IN1821191 - IN-091 - | Invoice for the month of AUGUST 2026'
        -> 'GRUPO ANTOLIN INDIA - CHENNAI'

        'ABC INDIA - IN-125 - Invoice for the month of September 2026'
        -> 'ABC INDIA'

        'XYZ - IN-045 - Invoice for the month of JULY 2026'
        -> 'XYZ'
    """
    # Split at 'Invoice for the month of'
    period_match = re.search(r"Invoice\s+for\s+the\s+month\s+of", subject, re.IGNORECASE)
    if not period_match:
        raise SubjectValidationError("Cannot extract client: subject missing required phrase.")

    prefix = subject[: period_match.start()].strip()

    # Remove trailing/leading pipes and dashes from prefix
    prefix = re.sub(r"\|.*$", "", prefix).strip()
    prefix = re.sub(r"^(?:(?:RE|FW|FWD)\s*:\s*|\[EXTERNAL\]\s*)+", "", prefix, flags=re.IGNORECASE)
    prefix = prefix.rstrip("- \t|")

    # Remove O&M code and surrounding separators
    if om_code:
        om_pattern = rf"[\s\-_|]*\b{re.escape(om_code)}\b[\s\-_|]*"
        prefix = re.sub(om_pattern, " ", prefix, flags=re.IGNORECASE).strip()

    # Remove invoice/reference numbers such as IN1821191, ID2023336, or SG1922145P.
    prefix = INVOICE_REF_REGEX.sub(" ", prefix).strip()

    # Clean up trailing/leading dashes, spaces, pipes
    client_name = re.sub(r"\s+", " ", prefix).strip("- \t|")

    if not client_name:
        raise ClientNameNotFoundError(f"Could not extract a valid client name from: '{subject}'")

    return client_name


def parse_invoice_subject(subject: str) -> Dict[str, Any]:
    """Parse complete invoice email subject into structured data.

    Returns:
        dict:
            client_name: str
            om_code: str
            invoice_month: str (Title Case, e.g. 'August')
            invoice_year: int (e.g. 2026)
            month_folder: str (YYMM, e.g. '2608')

    Raises:
        SubjectValidationError: If required subject phrase is missing.
        OMCodeNotFoundError: If O&M code is missing.
        InvoicePeriodError: If month/year is missing or invalid.
        ClientNameNotFoundError: If client name cannot be extracted.
    """
    month_title, year_int, month_folder = extract_period(subject)
    om_code = extract_om_code(subject)
    client_name = extract_client_name(subject, om_code)

    return {
        "client_name": client_name,
        "om_code": om_code,
        "invoice_month": month_title,
        "invoice_year": year_int,
        "month_folder": month_folder,
    }
