"""Pure logic for Adkar session selection, prayer-linked reminders, strict streaks, and 7-day history."""

import datetime
from typing import Dict, List, Optional

from salat_widget.models import PrayerEntry

_AR_SHORT_WEEKDAYS = ('ن', 'ث', 'ر', 'خ', 'ج', 'س', 'ح')
_AR_FULL_WEEKDAYS = (
    'الإثنين',
    'الثلاثاء',
    'الأربعاء',
    'الخميس',
    'الجمعة',
    'السبت',
    'الأحد',
)


def default_adkar_session(entries: List[PrayerEntry], now: datetime.datetime) -> str:
    """Choose 'morning' strictly between Fajr and Asr, and 'evening' from Asr until Fajr."""
    fajr = next((e for e in entries if e.key == 'Fajr'), None)
    asr = next((e for e in entries if e.key == 'Asr'), None)
    if fajr is not None and asr is not None:
        return 'morning' if fajr.adhan_dt <= now < asr.adhan_dt else 'evening'
    if asr is not None:
        return 'evening' if now >= asr.adhan_dt else 'morning'
    return 'morning' if 4 <= now.hour < 15 else 'evening'


def _active_due_session(
    entries: List[PrayerEntry],
    now: datetime.datetime,
    morning_offset: int,
    evening_offset: int,
    morning_done: bool,
    evening_done: bool,
) -> Optional[str]:
    if not entries:
        return None

    fajr = next((e for e in entries if e.key == 'Fajr'), None)
    dhuhr = next((e for e in entries if e.key == 'Dhuhr'), None)
    asr = next((e for e in entries if e.key == 'Asr'), None)
    isha = next((e for e in entries if e.key == 'Ishae'), None)

    if not morning_done and fajr is not None:
        start = fajr.adhan_dt + datetime.timedelta(minutes=max(0, morning_offset))
        end = dhuhr.adhan_dt if dhuhr is not None else fajr.adhan_dt + datetime.timedelta(hours=6)
        if start <= now < end:
            return 'morning'

    if not evening_done and asr is not None:
        start = asr.adhan_dt + datetime.timedelta(minutes=max(0, evening_offset))
        end = (
            isha.adhan_dt + datetime.timedelta(hours=2)
            if isha is not None
            else now.replace(hour=23, minute=59, second=59, microsecond=999999)
        )
        if start <= now <= end:
            return 'evening'

    return None


def check_adkar_reminder(
    entries: List[PrayerEntry],
    now: datetime.datetime,
    morning_offset: int,
    evening_offset: int,
    morning_done: bool,
    evening_done: bool,
) -> Optional[str]:
    """Return 'morning' or 'evening' if a prayer-linked Adkar reminder should fire now."""
    return _active_due_session(
        entries=entries,
        now=now,
        morning_offset=morning_offset,
        evening_offset=evening_offset,
        morning_done=morning_done,
        evening_done=evening_done,
    )


def is_adkar_due(
    entries: List[PrayerEntry],
    now: datetime.datetime,
    morning_offset: int,
    evening_offset: int,
    morning_done: bool,
    evening_done: bool,
) -> Optional[str]:
    """Return 'morning' or 'evening' when that session is currently due and incomplete."""
    return _active_due_session(
        entries=entries,
        now=now,
        morning_offset=morning_offset,
        evening_offset=evening_offset,
        morning_done=morning_done,
        evening_done=evening_done,
    )


def _is_both_done(day_record: Optional[dict]) -> bool:
    if not isinstance(day_record, dict):
        return False
    m_done = bool(isinstance(day_record.get('morning'), dict) and day_record['morning'].get('completed'))
    e_done = bool(isinstance(day_record.get('evening'), dict) and day_record['evening'].get('completed'))
    return m_done and e_done


def compute_strict_streak(days_history: Dict[str, dict], today: datetime.date) -> int:
    """Count consecutive days where BOTH morning and evening Adkar are 100% completed.

    If today is already both-completed, counting starts at today; otherwise it starts
    from yesterday so an active streak is preserved until the day ends.
    """
    if not isinstance(days_history, dict):
        return 0

    cursor = today if _is_both_done(days_history.get(today.isoformat())) else (today - datetime.timedelta(days=1))
    streak = 0
    while True:
        if not _is_both_done(days_history.get(cursor.isoformat())):
            break
        streak += 1
        cursor -= datetime.timedelta(days=1)
    return streak


def build_seven_day_summary(days_history: Dict[str, dict], today: datetime.date) -> List[dict]:
    """Return 7-day history starting with today first (index 0) and going back 6 days."""
    history = days_history if isinstance(days_history, dict) else {}
    summary: List[dict] = []
    for offset in range(0, 7):
        day = today - datetime.timedelta(days=offset)
        rec = history.get(day.isoformat())
        m_done = bool(isinstance(rec, dict) and isinstance(rec.get('morning'), dict) and rec['morning'].get('completed'))
        e_done = bool(isinstance(rec, dict) and isinstance(rec.get('evening'), dict) and rec['evening'].get('completed'))
        if m_done and e_done:
            status = 'full'
        elif m_done or e_done:
            status = 'partial'
        else:
            status = 'none'
        wd = day.weekday()
        summary.append(
            {
                'date': day,
                'weekday_ar': _AR_SHORT_WEEKDAYS[wd],
                'weekday_full_ar': _AR_FULL_WEEKDAYS[wd],
                'morning_done': m_done,
                'evening_done': e_done,
                'status': status,
                'is_today': day == today,
            }
        )
    return summary
