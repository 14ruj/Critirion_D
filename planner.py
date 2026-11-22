from decimal import Decimal, InvalidOperation
from datetime import date


def parse_amount(raw):
    try:
        value = Decimal(str(raw).strip())
    except (InvalidOperation, TypeError):
        raise ValueError("Enter a valid amount")
    if not value.is_finite() or value <= 0 or value > 1000000:
        raise ValueError("Amount must be between $0.01 and $1,000,000")
    if value.as_tuple().exponent < -2:
        raise ValueError("Use at most two decimal places")
    return int(value * 100)


def parse_date(raw):
    try:
        return date.fromisoformat(raw)
    except (ValueError, TypeError):
        raise ValueError("Enter a valid date")
