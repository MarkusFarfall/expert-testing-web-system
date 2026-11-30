"""Даты, сроки и русские слова (склонения)."""

import re
from datetime import date, datetime

from .config import TZ


def now_local():
    return datetime.now(TZ)


def today():
    return now_local().date()


def add_months(day, months):
    """Дата через N месяцев с коррекцией конца месяца (31.01 + 1 мес → 28.02)."""
    total = day.month - 1 + months
    year = day.year + total // 12
    month = total % 12 + 1
    for dim in (31, 30, 29, 28):
        try:
            return date(year, month, min(day.day, dim))
        except ValueError:
            continue
    return date(year, month, 28)


def plural(n, one, few, many):
    n = abs(n)
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def days_word(n):
    return plural(n, "день", "дня", "дней")


def months_word(n):
    return plural(n, "месяц", "месяца", "месяцев")


def fmt(day):
    return day.strftime("%d.%m.%Y")


def parse_iso(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def parse_user_date(text):
    text = text.strip()
    for pattern in ("%d.%m.%Y", "%d.%m.%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, pattern).date()
        except ValueError:
            continue
    short = re.fullmatch(r"(\d{1,2})\.(\d{1,2})", text)   # «01.10» — числа достаточно
    if short:
        day, month = int(short.group(1)), int(short.group(2))
        for year in (today().year, today().year - 1):
            try:
                candidate = date(year, month, day)
            except ValueError:
                return None
            if candidate <= today():
                return candidate
    return None


def human_ago(day):
    diff = (today() - day).days
    if diff <= 0:
        return "сегодня"
    return f"{diff} {days_word(diff)} назад"


def human_left(left):
    if left > 0:
        return f"через {left} {days_word(left)}"
    if left == 0:
        return "сегодня"
    return f"просрочено на {-left} {days_word(-left)}"
