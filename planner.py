from datetime import date
from decimal import Decimal, InvalidOperation


def parse_amount(raw):
    try:
        text = str(raw).strip()
        value = Decimal(text)
    except (InvalidOperation, TypeError):
        raise ValueError("Enter a valid dollar amount")
    if not value.is_finite() or value < Decimal("0.01") or value > Decimal("1000000"):
        raise ValueError("Amount must be between $0.01 and $1,000,000")
    if value.as_tuple().exponent < -2:
        raise ValueError("Use no more than two decimal places")
    return int(value * 100)


def parse_date(raw):
    try:
        return date.fromisoformat(raw)
    except (ValueError, TypeError):
        raise ValueError("Enter a valid date")


def contribution_months(today, deadline):
    if deadline < today:
        return 0
    return (deadline.year - today.year) * 12 + deadline.month - today.month + 1


def make_plan(goal, monthly_records, today):
    deadline = parse_date(goal["deadline"])
    left = max(0, goal["target_cents"] - goal["saved_cents"])
    months = contribution_months(today, deadline)
    required = (left + months - 1) // months if months else left
    history = list(monthly_records)[-3:]

    # Newer months get larger weights. The 15% reduction leaves a small safety cushion.
    weight_sum = sum(range(1, len(history) + 1))
    monthly_net = sum(
        number * (month["income"] - month["expense"])
        for number, month in enumerate(history, start=1)
    ) // weight_sum if weight_sum else 0
    safe_amount = max(0, monthly_net * 85 // 100)
    if left == 0:
        status = "Completed"
    elif months == 0:
        status = "Deadline passed"
    elif not history:
        status = "Need more history"
    elif safe_amount >= required:
        status = "Estimated possible"
    else:
        status = "Estimated shortfall"

    return {
        "months": months,
        "remaining_cents": left,
        "required_cents": required,
        "safe_cents": safe_amount,
        "status": status,
        "history_months": len(history),
        "progress": min(100, round(goal["saved_cents"] / goal["target_cents"] * 100)),
    }
