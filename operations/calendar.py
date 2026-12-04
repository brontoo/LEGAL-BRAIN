"""Time-zone-aware operational scheduling and deliberately rule-free date arithmetic."""

import calendar
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def location(zone):
    try:
        return ZoneInfo(zone)
    except (ValueError, ZoneInfoNotFoundError) as exc:
        raise ValueError("unknown_time_zone") from exc


def scheduled(value: datetime, zone: str) -> datetime:
    local = location(zone)
    if value.tzinfo is not None:
        if value.utcoffset() != value.astimezone(local).utcoffset():
            raise ValueError("offset_does_not_match_zone")
        return value.astimezone(UTC)
    possibilities = {
        instant for fold in (0, 1)
        if (instant := value.replace(tzinfo=local, fold=fold).astimezone(UTC)).astimezone(local).replace(tzinfo=None) == value
    }
    if len(possibilities) != 1:
        raise ValueError("invalid_or_ambiguous_local_time")
    return possibilities.pop()


def calculate(trigger, count, method, weekend, holidays, include_trigger):
    """Apply an explicitly supplied method/calendar. Never supplies legal periods."""
    day = trigger
    if method == "calendar":
        return day + timedelta(days=count - int(count > 0 and include_trigger))
    closed = set(holidays)
    if include_trigger and day.weekday() not in weekend and day not in closed:
        count = max(0, count - 1)
    while count:
        day += timedelta(days=1)
        if day.weekday() not in weekend and day not in closed:
            count -= 1
    return day


def next_occurrence(instant, zone, recurring, original_day=None):
    local = instant.astimezone(location(zone)).replace(tzinfo=None)
    if recurring == "weekly":
        return scheduled(local + timedelta(days=7), zone)
    year,month = (local.year+1,1) if local.month==12 else (local.year,local.month+1)
    last = calendar.monthrange(year,month)[1]
    return scheduled(local.replace(year=year,month=month,day=min(original_day or local.day,last)),zone)


def window(start: date, end: date, zone: str):
    from datetime import time
    loc = location(zone)
    return datetime.combine(start,time.min,loc).astimezone(UTC),datetime.combine(end,time.min,loc).astimezone(UTC)
