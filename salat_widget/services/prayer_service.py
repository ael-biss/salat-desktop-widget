"""Prayer schedule fetching and caching for Sala Al Jadida."""

import datetime
import json
import os
import threading
import time
import urllib.request
from typing import Callable, Dict, Optional, Tuple

from salat_widget.constants import API_MONTH_URL, CACHE_FILE, CACHE_TTL_SECONDS, CONFIG_DIR

RETRY_BACKOFF_SECONDS: Tuple[int, ...] = (30, 60, 120, 300)


def parse_day_data_date(day_data: Optional[Dict[str, str]]) -> Optional[datetime.date]:
    """Parse ISO date from a day_data dict, returning None if missing or invalid."""
    if not isinstance(day_data, dict):
        return None
    raw = day_data.get('date')
    if not raw:
        return None
    try:
        return datetime.date.fromisoformat(str(raw))
    except (ValueError, TypeError):
        return None


class SyncTracker:
    """Tracks daily rollover and guarded retry backoff for schedule fetches."""

    def __init__(
        self,
        initial_date: datetime.date,
        backoff_seconds: Tuple[int, ...] = RETRY_BACKOFF_SECONDS,
    ) -> None:
        self._last_tick_date: datetime.date = initial_date
        self.backoff_seconds: Tuple[int, ...] = backoff_seconds or RETRY_BACKOFF_SECONDS
        self.in_progress: bool = False
        self.generation: int = 0
        self.retry_attempt: int = 0
        self.next_retry_at: float = 0.0

    def on_tick_date(self, today: datetime.date) -> bool:
        """Return True once when the calendar day changes, resetting retry backoff."""
        if today != self._last_tick_date:
            self._last_tick_date = today
            self.retry_attempt = 0
            self.next_retry_at = 0.0
            return True
        return False

    def should_refresh(
        self,
        has_day_data: bool,
        last_fetch_date: Optional[datetime.date],
        today: datetime.date,
        now_mono: float,
    ) -> bool:
        """Return True if today's data is missing/stale and backoff allows a fetch."""
        if has_day_data and last_fetch_date == today:
            return False
        if self.in_progress:
            return False
        return now_mono >= self.next_retry_at

    def begin_fetch(self, force: bool = False) -> Optional[int]:
        """Start a fetch generation, or return None if a non-forced fetch is active."""
        if self.in_progress and not force:
            return None
        self.generation += 1
        self.in_progress = True
        if force:
            self.retry_attempt = 0
            self.next_retry_at = 0.0
        return self.generation

    def finish_success(self, gen: int) -> bool:
        """Mark fetch generation complete on success; return False if superseded."""
        if gen < self.generation:
            return False
        self.in_progress = False
        self.retry_attempt = 0
        self.next_retry_at = 0.0
        return True

    def finish_error(self, gen: int, now_mono: float) -> bool:
        """Mark fetch generation failed with backoff; return False if superseded."""
        if gen < self.generation:
            return False
        self.in_progress = False
        idx = min(self.retry_attempt, len(self.backoff_seconds) - 1)
        delay = self.backoff_seconds[idx]
        self.retry_attempt += 1
        self.next_retry_at = now_mono + delay
        return True


class PrayerService:
    def __init__(self, cache_file: str = CACHE_FILE) -> None:
        self._cache_file = cache_file
        self._lock = threading.Lock()
        self._cache: dict = self._load_cache()

    def get_today_cached(self, today: datetime.date) -> Optional[Dict[str, str]]:
        with self._lock:
            days_map = self._cache.get('days', {})
            entry = days_map.get(today.isoformat())
            if isinstance(entry, dict) and entry.get('Fajr'):
                return dict(entry)
            return None

    def is_cache_stale(self) -> bool:
        with self._lock:
            last_sync = float(self._cache.get('last_sync', 0))
        return (time.time() - last_sync) >= CACHE_TTL_SECONDS

    def monthly_schedule_has_date(self, target_date: datetime.date) -> bool:
        target_iso = target_date.isoformat()
        with self._lock:
            schedule = self._cache.get('monthly_schedule')
            if not isinstance(schedule, dict) or not isinstance(schedule.get('days'), list):
                return False
            return any(
                isinstance(day, dict) and day.get('date') == target_iso
                for day in schedule['days']
            )

    def fetch_async(
        self,
        today: datetime.date,
        force: bool,
        on_success: Callable[[Dict[str, str]], None],
        on_error: Callable[[str], None],
    ) -> None:
        if not force:
            cached = self.get_today_cached(today)
            if cached and not self.is_cache_stale():
                on_success(cached)
                return

        def worker() -> None:
            try:
                data = self._fetch_month_sync(today)
                if data:
                    on_success(data)
                else:
                    fallback = self.get_today_cached(today)
                    if fallback:
                        on_success(fallback)
                    else:
                        on_error('No prayer data found for today.')
            except Exception as exc:
                fallback = self.get_today_cached(today)
                if fallback:
                    on_success(fallback)
                else:
                    on_error(str(exc))

        threading.Thread(target=worker, daemon=True).start()

    def get_monthly_schedule(self) -> Optional[dict]:
        with self._lock:
            schedule = self._cache.get('monthly_schedule')
            if isinstance(schedule, dict) and isinstance(schedule.get('days'), list):
                return schedule
            return None

    def fetch_monthly_async(
        self,
        force: bool,
        on_success: Callable[[dict], None],
        on_error: Callable[[str], None],
        today: Optional[datetime.date] = None,
    ) -> None:
        target_date = today or datetime.date.today()
        if not force:
            cached = self.get_monthly_schedule()
            if cached and not self.is_cache_stale() and self.monthly_schedule_has_date(target_date):
                on_success(cached)
                return

        def worker() -> None:
            try:
                self._fetch_month_sync(target_date)
                schedule = self.get_monthly_schedule()
                if schedule:
                    on_success(schedule)
                else:
                    on_error('Failed to load monthly schedule.')
            except Exception as exc:
                fallback = self.get_monthly_schedule()
                if fallback:
                    on_success(fallback)
                else:
                    on_error(str(exc))

        threading.Thread(target=worker, daemon=True).start()

    def _fetch_month_sync(self, today: datetime.date) -> Optional[Dict[str, str]]:
        req = urllib.request.Request(
            API_MONTH_URL,
            headers={'User-Agent': 'SalatDesktopWidget/1.0'},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            parsed = json.loads(resp.read().decode('utf-8'))

        raw_days = parsed.get('days') if isinstance(parsed, dict) else None
        if not isinstance(raw_days, list) or not raw_days:
            return None

        with self._lock:
            days_map: Dict[str, Dict[str, str]] = dict(self._cache.get('days', {}))
            hijri_month = str(parsed.get('hijri_month', '') or '')
            for day in raw_days:
                iso = day.get('date')
                if not iso:
                    continue
                entry: Dict[str, str] = {
                    'Fajr': day.get('fajr', ''),
                    'Chourouq': day.get('sunrise', ''),
                    'Dhuhr': day.get('dhuhr', ''),
                    'Asr': day.get('asr', ''),
                    'Maghrib': day.get('maghrib', ''),
                    'Ishae': day.get('isha', ''),
                    'date': iso,
                }
                if day.get('hijri_day') is not None:
                    entry['hijri_day'] = str(day.get('hijri_day'))
                if hijri_month:
                    entry['hijri_month'] = hijri_month
                days_map[iso] = entry

            self._cache['monthly_schedule'] = parsed
            self._cache['days'] = days_map
            today_entry = days_map.get(today.isoformat())
            self._cache['last_sync'] = time.time() if today_entry else 0
            self._save_cache()
            return dict(today_entry) if today_entry else None

    def _load_cache(self) -> dict:
        if os.path.exists(self._cache_file):
            try:
                with open(self._cache_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    return data
            except Exception:
                pass
        return {'days': {}, 'last_sync': 0}

    def _save_cache(self) -> None:
        tmp_path = f'{self._cache_file}.{os.getpid()}.{threading.get_ident()}.tmp'
        try:
            parent_dir = os.path.dirname(self._cache_file) or CONFIG_DIR
            os.makedirs(parent_dir, mode=0o700, exist_ok=True)
            with open(tmp_path, 'w', encoding='utf-8') as f:
                json.dump(self._cache, f, indent=2, ensure_ascii=False)
            os.chmod(tmp_path, 0o600)
            os.replace(tmp_path, self._cache_file)
        except Exception:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
