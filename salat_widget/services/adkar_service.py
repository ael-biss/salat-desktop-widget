"""Atomic daily Adkar state persistence, counters, strict streaks, and 7-day tracking."""

import datetime
import json
import os
import threading
from typing import Callable, Dict, List, Optional, Tuple

from salat_widget.constants import ADKAR_STATE_FILE, CONFIG_DIR
from salat_widget.core.adkar_data import get_adkar_items
from salat_widget.core.adkar_logic import build_seven_day_summary, compute_strict_streak

_RETENTION_DAYS = 90


class AdkarService:
    """Manages daily Morning/Evening Adkar counts, current page index, and history."""

    def __init__(self, state_file: str = ADKAR_STATE_FILE) -> None:
        self._state_file = state_file
        self._lock = threading.Lock()
        self._listeners: List[Callable[[], None]] = []
        self._state: dict = self._load_from_disk()

    def subscribe(self, callback: Callable[[], None]) -> None:
        if callback not in self._listeners:
            self._listeners.append(callback)

    def unsubscribe(self, callback: Callable[[], None]) -> None:
        if callback in self._listeners:
            self._listeners.remove(callback)

    def _notify(self) -> None:
        for cb in list(self._listeners):
            try:
                cb()
            except Exception:
                pass

    @staticmethod
    def _empty_session() -> dict:
        return {
            'counts': {},
            'index': 0,
            'completed': False,
            'completed_at': None,
        }

    def _ensure_session(self, session: str, day: datetime.date) -> dict:
        days = self._state.setdefault('days', {})
        iso = day.isoformat()
        day_entry = days.get(iso)
        if not isinstance(day_entry, dict):
            day_entry = {
                'morning': self._empty_session(),
                'evening': self._empty_session(),
            }
            days[iso] = day_entry
        sess_key = 'evening' if session == 'evening' else 'morning'
        sess = day_entry.get(sess_key)
        if not isinstance(sess, dict):
            sess = self._empty_session()
            day_entry[sess_key] = sess
        if not isinstance(sess.get('counts'), dict):
            sess['counts'] = {}
        return sess

    @staticmethod
    def _all_items_done(session: str, counts: Dict[str, int]) -> bool:
        items = get_adkar_items(session)
        return all(int(counts.get(item.id, 0) or 0) >= item.count for item in items)

    def get_count(
        self,
        session: str,
        dhikr_id: str,
        day: Optional[datetime.date] = None,
    ) -> int:
        target_day = day or datetime.date.today()
        with self._lock:
            days = self._state.get('days', {})
            day_entry = days.get(target_day.isoformat())
            if not isinstance(day_entry, dict):
                return 0
            sess = day_entry.get('evening' if session == 'evening' else 'morning')
            if not isinstance(sess, dict):
                return 0
            counts = sess.get('counts', {})
            if not isinstance(counts, dict):
                return 0
            try:
                return max(0, int(counts.get(dhikr_id, 0) or 0))
            except (TypeError, ValueError):
                return 0

    def get_index(self, session: str, day: Optional[datetime.date] = None) -> int:
        target_day = day or datetime.date.today()
        items = get_adkar_items(session)
        max_idx = max(0, len(items) - 1)
        with self._lock:
            days = self._state.get('days', {})
            day_entry = days.get(target_day.isoformat())
            if not isinstance(day_entry, dict):
                return 0
            sess = day_entry.get('evening' if session == 'evening' else 'morning')
            if not isinstance(sess, dict):
                return 0
            try:
                idx = int(sess.get('index', 0) or 0)
            except (TypeError, ValueError):
                idx = 0
            return max(0, min(idx, max_idx))

    def set_index(
        self,
        session: str,
        index: int,
        day: Optional[datetime.date] = None,
    ) -> None:
        target_day = day or datetime.date.today()
        items = get_adkar_items(session)
        clamped = max(0, min(int(index), max(0, len(items) - 1)))
        with self._lock:
            sess = self._ensure_session(session, target_day)
            if sess.get('index') == clamped:
                return
            sess['index'] = clamped
            self._save_to_disk(target_day)
        self._notify()

    def increment(
        self,
        session: str,
        dhikr_id: str,
        day: Optional[datetime.date] = None,
    ) -> Tuple[int, bool, bool]:
        """Increment dhikr count up to its target.

        Returns (new_count, just_completed_item, session_completed).
        """
        target_day = day or datetime.date.today()
        items = get_adkar_items(session)
        item = next((i for i in items if i.id == dhikr_id), None)
        if item is None:
            return (0, False, False)

        with self._lock:
            sess = self._ensure_session(session, target_day)
            counts = sess['counts']
            prev = max(0, int(counts.get(dhikr_id, 0) or 0))
            if prev >= item.count:
                new_val = item.count
                just_done = False
            else:
                new_val = prev + 1
                counts[dhikr_id] = new_val
                just_done = new_val == item.count

            all_done = self._all_items_done(session, counts)
            if all_done and not sess.get('completed'):
                sess['completed'] = True
                sess['completed_at'] = datetime.datetime.now().isoformat(timespec='seconds')
            self._save_to_disk(target_day)

        self._notify()
        return (new_val, just_done, all_done)

    def decrement(
        self,
        session: str,
        dhikr_id: str,
        day: Optional[datetime.date] = None,
    ) -> Tuple[int, bool]:
        """Decrement dhikr count down to 0. Returns (new_count, session_completed)."""
        target_day = day or datetime.date.today()
        with self._lock:
            sess = self._ensure_session(session, target_day)
            counts = sess['counts']
            prev = max(0, int(counts.get(dhikr_id, 0) or 0))
            new_val = max(0, prev - 1)
            counts[dhikr_id] = new_val
            all_done = self._all_items_done(session, counts)
            sess['completed'] = all_done
            if not all_done:
                sess['completed_at'] = None
            self._save_to_disk(target_day)

        self._notify()
        return (new_val, all_done)

    def reset_dhikr(
        self,
        session: str,
        dhikr_id: str,
        day: Optional[datetime.date] = None,
    ) -> None:
        target_day = day or datetime.date.today()
        with self._lock:
            sess = self._ensure_session(session, target_day)
            sess['counts'][dhikr_id] = 0
            sess['completed'] = False
            sess['completed_at'] = None
            self._save_to_disk(target_day)
        self._notify()

    def reset_session(
        self,
        session: str,
        day: Optional[datetime.date] = None,
    ) -> None:
        target_day = day or datetime.date.today()
        with self._lock:
            sess = self._ensure_session(session, target_day)
            sess['counts'] = {}
            sess['index'] = 0
            sess['completed'] = False
            sess['completed_at'] = None
            self._save_to_disk(target_day)
        self._notify()

    def get_session_progress(
        self,
        session: str,
        day: Optional[datetime.date] = None,
    ) -> Tuple[int, int]:
        """Return (completed_items_count, total_items_count) for the session."""
        target_day = day or datetime.date.today()
        items = get_adkar_items(session)
        with self._lock:
            days = self._state.get('days', {})
            day_entry = days.get(target_day.isoformat())
            counts: Dict[str, int] = {}
            if isinstance(day_entry, dict):
                sess = day_entry.get('evening' if session == 'evening' else 'morning')
                if isinstance(sess, dict) and isinstance(sess.get('counts'), dict):
                    counts = sess['counts']
            done = sum(1 for item in items if int(counts.get(item.id, 0) or 0) >= item.count)
            return (done, len(items))

    def is_session_completed(
        self,
        session: str,
        day: Optional[datetime.date] = None,
    ) -> bool:
        target_day = day or datetime.date.today()
        with self._lock:
            days = self._state.get('days', {})
            day_entry = days.get(target_day.isoformat())
            if not isinstance(day_entry, dict):
                return False
            sess = day_entry.get('evening' if session == 'evening' else 'morning')
            return bool(isinstance(sess, dict) and sess.get('completed'))

    def get_streak(self, today: Optional[datetime.date] = None) -> int:
        target_day = today or datetime.date.today()
        with self._lock:
            return compute_strict_streak(self._state.get('days', {}), target_day)

    def get_seven_day_summary(self, today: Optional[datetime.date] = None) -> List[dict]:
        target_day = today or datetime.date.today()
        with self._lock:
            return build_seven_day_summary(self._state.get('days', {}), target_day)

    def _prune_old_days(self, reference_day: datetime.date) -> None:
        cutoff = reference_day - datetime.timedelta(days=_RETENTION_DAYS)
        days = self._state.get('days')
        if not isinstance(days, dict):
            return
        stale_keys = []
        for key in days:
            try:
                if datetime.date.fromisoformat(key) < cutoff:
                    stale_keys.append(key)
            except ValueError:
                stale_keys.append(key)
        for key in stale_keys:
            days.pop(key, None)

    def _load_from_disk(self) -> dict:
        if os.path.exists(self._state_file):
            try:
                with open(self._state_file, 'r', encoding='utf-8') as f:
                    parsed = json.load(f)
                if isinstance(parsed, dict) and isinstance(parsed.get('days'), dict):
                    return parsed
            except Exception:
                pass
        return {'version': 1, 'days': {}}

    def _save_to_disk(self, reference_day: Optional[datetime.date] = None) -> None:
        self._prune_old_days(reference_day or datetime.date.today())
        tmp_path = f'{self._state_file}.{os.getpid()}.{threading.get_ident()}.tmp'
        try:
            parent_dir = os.path.dirname(self._state_file) or CONFIG_DIR
            os.makedirs(parent_dir, mode=0o700, exist_ok=True)
            with open(tmp_path, 'w', encoding='utf-8') as f:
                json.dump(self._state, f, indent=2, ensure_ascii=False)
            os.chmod(tmp_path, 0o600)
            os.replace(tmp_path, self._state_file)
        except Exception:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
