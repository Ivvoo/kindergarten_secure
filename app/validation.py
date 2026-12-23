from datetime import date, timedelta
from calendar import monthrange
from decimal import Decimal
import re

MAX_AMOUNT = 100000
MAX_AGE = 7
HORIZON_YEARS = 1


def shift_year(day, years):
    year = day.year + years
    return day.replace(year=year, day=min(day.day, monthrange(year, day.month)[1]))


def limits(today=None):
    today = today or date.today()
    return dict(today=today, birth_min=shift_year(today, -MAX_AGE) + timedelta(days=1),
                future=shift_year(today, HORIZON_YEARS), past=shift_year(today, -1),
                max_amount=MAX_AMOUNT)


def valid_name(value):
    return 0 < len(value) <= 100 and all(
        part.isalpha() for part in re.split("[- '’]", value)
    )


def valid_birth(value):
    bounds = limits()
    try:
        return bounds["birth_min"] <= date.fromisoformat(value) <= bounds["today"]
    except ValueError:
        return False


def valid_bill(amount, month, due):
    bounds = limits()
    return (re.fullmatch(r"[0-9]{1,6}([.,][0-9]{1,2})?", amount)
            and 0 < Decimal(amount.replace(",", ".")) <= MAX_AMOUNT
            and bounds["today"].replace(day=1) <= month <= bounds["future"].replace(day=1)
            and max(month, bounds["today"]) <= due <= bounds["future"])
