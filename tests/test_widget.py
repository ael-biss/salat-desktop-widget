"""Automated tests for Salat Desktop Widget (Adhan, Iqama red state, Jumu'ah, Config)."""

import ctypes
import datetime
import json
import os
import tempfile
import threading
import unittest
from unittest import mock

from salat_widget.constants import (
    DEFAULT_ADHAN_PATH,
    DEFAULT_ICON_PATH,
    PIN_ICON_PATH,
    RED_ICON_PATH,
    RELOAD_ICON_PATH,
    SETTINGS_ICON_PATH,
)
from salat_widget.core.calculator import (
    calculate_progress,
    check_jumaa_reminder,
    find_active_prayer,
    format_countdown,
    parse_prayer_entries,
)
from salat_widget.i18n import STRINGS, format_date, is_rtl, normalize_lang, prayer_name, tr
from salat_widget.models import UserConfig
from salat_widget.services.desktop_entry import (
    build_desktop_entry,
    ensure_desktop_entry,
    resolve_launch_command,
)
from salat_widget.services.prayer_service import PrayerService, SyncTracker, parse_day_data_date
from salat_widget.services.update_service import (
    UpdateCheckTracker,
    UpdateService,
    forced_updates_enabled,
    is_newer_version,
    parse_github_repo,
    parse_github_tag_from_url,
    parse_manifest,
    parse_semver,
)
from salat_widget.services.x11_topbar import (
    XI_RAW_BUTTON_PRESS,
    XI_RAW_BUTTON_RELEASE,
    XI_RAW_MOTION,
    XEvent,
    XGenericEventCookie,
    XIRawEvent,
    set_xi_mask,
)

SAMPLE_DAY = {
    'Fajr': '05:08',
    'Chourouq': '06:34',
    'Dhuhr': '12:17',
    'Asr': '15:22',
    'Maghrib': '17:51',
    'Ishae': '19:06',
}


class TestSalatWidget(unittest.TestCase):
    def test_assets_exist(self):
        self.assertTrue(os.path.exists(DEFAULT_ICON_PATH), 'mosque.svg missing')
        self.assertTrue(os.path.exists(RED_ICON_PATH), 'mosque_red.svg missing')
        self.assertTrue(os.path.exists(PIN_ICON_PATH), 'pin_icon.svg missing')
        self.assertTrue(os.path.exists(RELOAD_ICON_PATH), 'reload_icon.svg missing')
        self.assertTrue(os.path.exists(SETTINGS_ICON_PATH), 'settings-general.svg missing')
        self.assertTrue(os.path.exists(DEFAULT_ADHAN_PATH), 'adan.mp3 missing')

    def test_sky_hero_state_transitions_and_cairo_render(self):
        from salat_widget.ui.sky_hero import compute_sky_state, render_sky_scene

        day = {
            'Fajr': '05:53',
            'Chourouq': '07:25',
            'Dhuhr': '12:30',
            'Asr': '15:04',
            'Maghrib': '17:26',
            'Ishae': '18:46',
        }

        midnight = compute_sky_state(datetime.datetime(2026, 12, 20, 0, 0), day)
        self.assertFalse(midnight.is_day)
        self.assertGreater(midnight.moon_alpha, 0.9)
        self.assertEqual(midnight.sun_alpha, 0.0)
        self.assertGreater(midnight.star_alpha, 0.9)
        self.assertEqual(midnight.cloud_alpha, 0.0)

        morning = compute_sky_state(datetime.datetime(2026, 12, 20, 9, 0), day)
        self.assertTrue(morning.is_day)
        self.assertGreater(morning.sun_alpha, 0.9)
        self.assertEqual(morning.moon_alpha, 0.0)
        self.assertLess(morning.star_alpha, 0.05)
        self.assertGreater(morning.cloud_alpha, 0.5)

        noon = compute_sky_state(datetime.datetime(2026, 12, 20, 12, 25), day)
        self.assertTrue(noon.is_day)
        # Sun is higher (smaller y_frac) at midday than early morning
        self.assertLess(noon.sun_y_frac, morning.sun_y_frac)
        self.assertGreater(noon.sun_x_frac, morning.sun_x_frac)

        afternoon = compute_sky_state(datetime.datetime(2026, 12, 20, 15, 30), day)
        self.assertTrue(afternoon.is_day)
        self.assertGreater(afternoon.sun_x_frac, noon.sun_x_frac)
        self.assertGreater(afternoon.sun_y_frac, noon.sun_y_frac)

        # Ensure Cairo rendering completes cleanly when pycairo is installed
        try:
            import cairo
        except ImportError:
            return
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 300, 154)
        cr = cairo.Context(surface)
        for state, iqama, rtl in (
            (midnight, False, False),
            (noon, False, False),
            (afternoon, True, True),
        ):
            render_sky_scene(cr, 300.0, 154.0, state, anim_time=1.5, is_iqama=iqama, rtl=rtl)
        self.assertEqual(surface.get_width(), 300)

    def test_tinted_svg_icons_load(self):
        from salat_widget.i18n import format_hijri_date, format_short_date

        dt = datetime.datetime(2026, 12, 20, 17, 25)
        self.assertIn('2026', format_short_date(dt, 'en'))
        self.assertIn('1448', format_hijri_date(dt, 'en'))
        self.assertIn('1448', format_hijri_date(dt, 'ar'))

        # Verify SVG asset files contain valid SVG roots
        for path in (PIN_ICON_PATH, RELOAD_ICON_PATH, SETTINGS_ICON_PATH):
            with open(path, 'r', encoding='utf-8') as f:
                self.assertIn('<svg', f.read())

        try:
            from salat_widget.ui.styles import (
                load_calendar_icon,
                load_clock_icon,
                load_location_pin_icon,
                load_mosque_glyph_icon,
                load_prayer_icon,
                load_sunrise_badge_icon,
                load_sunset_badge_icon,
                load_tinted_svg_icon,
            )
        except (ImportError, ValueError):
            return

        pin_pb = load_tinted_svg_icon(PIN_ICON_PATH, 16, stroke_color='#34d399')
        reload_pb = load_tinted_svg_icon(RELOAD_ICON_PATH, 16, stroke_color='#c9d6ea')
        settings_pb = load_tinted_svg_icon(SETTINGS_ICON_PATH, 16, stroke_color='#c9d6ea', stroke_width=3.2)
        cal_pb = load_calendar_icon(14)
        for pb in (
            pin_pb,
            reload_pb,
            settings_pb,
            cal_pb,
            load_location_pin_icon(),
            load_clock_icon(),
            load_mosque_glyph_icon(),
            load_sunrise_badge_icon(),
            load_sunset_badge_icon(),
        ):
            self.assertIsNotNone(pb)
            self.assertGreater(pb.get_width(), 0)

        for key in ('Fajr', 'Chourouq', 'Dhuhr', 'Asr', 'Maghrib', 'Ishae'):
            pb = load_prayer_icon(key)
            self.assertIsNotNone(pb, f'missing prayer icon for {key}')

    def test_dynamic_island_inline_settings_navigation(self):
        if not os.environ.get('DISPLAY') and not os.environ.get('WAYLAND_DISPLAY'):
            self.skipTest('No display server available for GTK widget test')
        try:
            from salat_widget.services.config_service import ConfigService
            from salat_widget.ui.popup_window import PopupWindow
        except (ImportError, ValueError):
            self.skipTest('PyGObject / GTK3 not installed')

        cfg = ConfigService()
        popup = PopupWindow(
            config_service=cfg,
            on_open_schedule=lambda: None,
            on_refresh=lambda: None,
        )
        try:
            self.assertFalse(popup.is_settings_open)
            self.assertEqual(popup.page_stack.get_visible_child_name(), 'schedule')

            # Morph to inline settings inside the same window
            popup.show_settings(animate=False)
            self.assertTrue(popup.is_settings_open)
            self.assertEqual(popup.page_stack.get_visible_child_name(), 'settings')
            self.assertEqual(popup._current_width, PopupWindow.SETTINGS_WIDTH)

            # Switch across all 4 settings tabs
            for tab in ('general', 'iqama', 'alerts', 'about'):
                popup.settings_panel._select_tab(tab, animate=False)
                self.assertEqual(popup.settings_panel.tab_stack.get_visible_child_name(), tab)

            # Main home update icon is hidden by default and revealed when an update exists
            self.assertFalse(popup.update_icon_btn.get_visible())
            popup.set_available_update('v9.9.9', 'https://example.invalid/salat-widget.pyz', 'Notes')
            self.assertTrue(popup.update_icon_btn.get_visible())
            popup.set_available_update(None, None)
            self.assertFalse(popup.update_icon_btn.get_visible())

            # Morph back to schedule
            popup.settings_panel.cancel_and_close()
            self.assertFalse(popup.is_settings_open)
            self.assertEqual(popup.page_stack.get_visible_child_name(), 'schedule')
            self.assertEqual(popup._current_width, PopupWindow.SCHEDULE_WIDTH)
        finally:
            popup.destroy()

    def test_red_icon_contains_red_palette(self):
        with open(RED_ICON_PATH, 'r', encoding='utf-8') as f:
            svg = f.read()
        self.assertIn('#dc2626', svg)
        self.assertNotIn('#047857', svg)

    def test_adhan_and_iqama_phase_transitions(self):
        cfg = UserConfig()
        # 2 minutes before Dhuhr Adhan (Thursday 2026-11-19)
        before_adhan = datetime.datetime(2026, 11, 19, 12, 15, 0)
        entries = parse_prayer_entries(SAMPLE_DAY, cfg.iqama_delays, before_adhan)
        active = find_active_prayer(entries, cfg.iqama_delays, before_adhan)
        self.assertIsNotNone(active)
        self.assertEqual(active.phase, 'NEXT_ADHAN')
        self.assertEqual(active.prayer.key, 'Dhuhr')
        self.assertEqual(active.prayer.name, 'Dhuhr')
        self.assertEqual(format_countdown((active.prayer.adhan_dt - before_adhan).total_seconds()), '02:00')

        # Exactly at Dhuhr Adhan -> enters IQAMA phase (red icon mode)
        at_adhan = datetime.datetime(2026, 11, 19, 12, 17, 0)
        entries = parse_prayer_entries(SAMPLE_DAY, cfg.iqama_delays, at_adhan)
        active = find_active_prayer(entries, cfg.iqama_delays, at_adhan)
        self.assertEqual(active.phase, 'IQAMA')
        self.assertEqual(active.prayer.key, 'Dhuhr')
        self.assertEqual(format_countdown((active.prayer.iqama_dt - at_adhan).total_seconds()), '12:00')

        # 5 minutes into Iqama -> still IQAMA, 7 minutes left
        mid_iqama = datetime.datetime(2026, 11, 19, 12, 22, 0)
        entries = parse_prayer_entries(SAMPLE_DAY, cfg.iqama_delays, mid_iqama)
        active = find_active_prayer(entries, cfg.iqama_delays, mid_iqama)
        self.assertEqual(active.phase, 'IQAMA')
        self.assertEqual(format_countdown((active.prayer.iqama_dt - mid_iqama).total_seconds()), '07:00')
        progress = calculate_progress(active, entries, mid_iqama)
        self.assertAlmostEqual(progress, 5.0 / 12.0, places=2)

        # At Iqama end (12:29:00) -> back to NEXT_ADHAN (Asr)
        after_iqama = datetime.datetime(2026, 11, 19, 12, 29, 0)
        entries = parse_prayer_entries(SAMPLE_DAY, cfg.iqama_delays, after_iqama)
        active = find_active_prayer(entries, cfg.iqama_delays, after_iqama)
        self.assertEqual(active.phase, 'NEXT_ADHAN')
        self.assertEqual(active.prayer.key, 'Asr')

    def test_custom_iqama_delay_modifies_countdown(self):
        cfg = UserConfig.from_dict({'iqamaDelays': {'Maghrib': 15}})
        self.assertEqual(cfg.iqama_delays['Maghrib'], 15)
        now = datetime.datetime(2026, 11, 19, 17, 56, 0)
        entries = parse_prayer_entries(SAMPLE_DAY, cfg.iqama_delays, now)
        active = find_active_prayer(entries, cfg.iqama_delays, now)
        self.assertEqual(active.phase, 'IQAMA')
        self.assertEqual(active.prayer.key, 'Maghrib')
        self.assertEqual(format_countdown((active.prayer.iqama_dt - now).total_seconds()), '10:00')

    def test_jumaa_reminder_friday_only(self):
        cfg = UserConfig(friday_reminder_enabled=True, friday_reminder_minutes=60)
        # Friday 2026-11-20, 45 minutes before Dhuhr (12:17) -> 11:32
        friday_in_window = datetime.datetime(2026, 11, 20, 11, 32, 0)
        entries = parse_prayer_entries(SAMPLE_DAY, cfg.iqama_delays, friday_in_window)
        dhuhr = next(e for e in entries if e.key == 'Dhuhr')
        self.assertEqual(dhuhr.name, "Jumu'ah")
        rem = check_jumaa_reminder(entries, friday_in_window, cfg.friday_reminder_minutes)
        self.assertEqual(rem, 45)

        # Friday 2 hours before Dhuhr -> outside 60m window
        friday_early = datetime.datetime(2026, 11, 20, 10, 0, 0)
        self.assertIsNone(check_jumaa_reminder(entries, friday_early, cfg.friday_reminder_minutes))

        # Thursday 45 minutes before Dhuhr -> NOT Friday
        thursday = datetime.datetime(2026, 11, 19, 11, 32, 0)
        thurs_entries = parse_prayer_entries(SAMPLE_DAY, cfg.iqama_delays, thursday)
        self.assertIsNone(check_jumaa_reminder(thurs_entries, thursday, cfg.friday_reminder_minutes))

    def test_config_roundtrip_with_friday_settings(self):
        cfg = UserConfig(
            friday_reminder_enabled=False,
            friday_reminder_minutes=45,
            lock_enabled=True,
            custom_lock_command='ft_lock',
        )
        restored = UserConfig.from_dict(cfg.to_dict())
        self.assertFalse(restored.friday_reminder_enabled)
        self.assertEqual(restored.friday_reminder_minutes, 45)
        self.assertTrue(restored.lock_enabled)
        self.assertEqual(restored.custom_lock_command, 'ft_lock')

    def test_update_semver_comparison(self):
        self.assertEqual(parse_semver('v1.2.3'), (1, 2, 3))
        self.assertTrue(is_newer_version('v1.0.1', '1.0.0'))
        self.assertTrue(is_newer_version('2.0.0', '1.9.9'))
        self.assertFalse(is_newer_version('1.0.0', '1.0.0'))
        self.assertFalse(is_newer_version('0.9.9', '1.0.0'))

    def test_config_roundtrip_top_bar_settings(self):
        # Old config without topBarMode defaults cleanly to Top Bar Mode
        legacy = UserConfig.from_dict({'widgetX': 12, 'widgetY': 32})
        self.assertTrue(legacy.top_bar_mode)
        self.assertIsNone(legacy.top_bar_x)
        self.assertFalse(legacy.position_locked)

        cfg = UserConfig(top_bar_mode=False, top_bar_x=1180, position_locked=True)
        restored = UserConfig.from_dict(cfg.to_dict())
        self.assertFalse(restored.top_bar_mode)
        self.assertEqual(restored.top_bar_x, 1180)
        self.assertTrue(restored.position_locked)

    def test_x11_topbar_xi_mask_and_structs(self):
        buf = (ctypes.c_ubyte * 4)()
        set_xi_mask(buf, XI_RAW_BUTTON_PRESS)
        set_xi_mask(buf, XI_RAW_BUTTON_RELEASE)
        set_xi_mask(buf, XI_RAW_MOTION)
        self.assertEqual(buf[0], 0x00)
        self.assertEqual(buf[1], 0x80)  # bit 15
        self.assertEqual(buf[2], 0x03)  # bits 16 & 17
        self.assertEqual(buf[3], 0x00)
        self.assertGreaterEqual(ctypes.sizeof(XEvent), 192)
        self.assertGreater(ctypes.sizeof(XGenericEventCookie), 0)
        self.assertGreater(ctypes.sizeof(XIRawEvent), 0)

    def test_arabic_and_english_i18n(self):
        # All English keys have Arabic translations
        self.assertEqual(set(STRINGS['en'].keys()), set(STRINGS['ar'].keys()))
        self.assertEqual(normalize_lang('ar'), 'ar')
        self.assertEqual(normalize_lang('AR'), 'ar')
        self.assertEqual(normalize_lang('unknown'), 'en')
        self.assertTrue(is_rtl('ar'))
        self.assertFalse(is_rtl('en'))

        self.assertEqual(prayer_name('Dhuhr', lang='ar', is_friday=False), 'الظهر')
        self.assertEqual(prayer_name('Dhuhr', lang='ar', is_friday=True), 'الجمعة')
        self.assertEqual(prayer_name('Ishae', lang='ar'), 'العشاء')
        self.assertEqual(tr('ar', 'iqama_prefix', prayer='المغرب'), 'إقامة المغرب')

        sat = datetime.datetime(2026, 11, 21, 11, 0, 0)
        self.assertEqual(format_date(sat, 'ar'), 'السبت، 21 نوفمبر 2026')

        entries_ar = parse_prayer_entries(SAMPLE_DAY, UserConfig().iqama_delays, sat, lang='ar')
        self.assertEqual(entries_ar[0].name, 'الفجر')

        cfg = UserConfig(language='ar')
        restored = UserConfig.from_dict(cfg.to_dict())
        self.assertEqual(restored.language, 'ar')

    def test_parse_day_data_date(self):
        self.assertEqual(parse_day_data_date({'date': '2026-12-01'}), datetime.date(2026, 12, 1))
        self.assertIsNone(parse_day_data_date({'Fajr': '05:41'}))
        self.assertIsNone(parse_day_data_date({'date': 'not-a-date'}))
        self.assertIsNone(parse_day_data_date(None))

    def test_sync_tracker_offline_retry_backoff_and_recovery(self):
        today = datetime.date(2026, 12, 1)
        tracker = SyncTracker(today)

        # Initial missing day_data triggers fetch
        self.assertTrue(tracker.should_refresh(False, None, today, 100.0))
        gen1 = tracker.begin_fetch(force=False)
        self.assertEqual(gen1, 1)
        # No duplicate non-forced fetch while in flight
        self.assertFalse(tracker.should_refresh(False, None, today, 101.0))
        self.assertIsNone(tracker.begin_fetch(force=False))

        # Backoff progression: 30s -> 60s -> 120s -> 300s cap
        expected_delays = (30, 60, 120, 300, 300)
        now = 100.0
        cur_gen = gen1
        for delay in expected_delays:
            self.assertTrue(tracker.finish_error(cur_gen, now))
            self.assertFalse(tracker.should_refresh(False, None, today, now + delay - 0.1))
            self.assertTrue(tracker.should_refresh(False, None, today, now + delay))
            now += delay
            cur_gen = tracker.begin_fetch(force=False)
            self.assertIsNotNone(cur_gen)

        # Force refresh supersedes in-flight gen and resets backoff
        forced_gen = tracker.begin_fetch(force=True)
        self.assertGreater(forced_gen, cur_gen)
        self.assertFalse(tracker.finish_error(cur_gen, now + 1))
        self.assertFalse(tracker.finish_success(cur_gen))
        self.assertTrue(tracker.finish_success(forced_gen))
        self.assertEqual(tracker.retry_attempt, 0)
        self.assertFalse(tracker.should_refresh(True, today, today, now + 2))

    def test_sync_tracker_midnight_rollover_clears_once_and_backs_off(self):
        nov30 = datetime.date(2026, 11, 30)
        dec01 = datetime.date(2026, 12, 1)
        tracker = SyncTracker(nov30)

        # Same day: no rollover
        self.assertFalse(tracker.on_tick_date(nov30))
        self.assertFalse(tracker.should_refresh(True, nov30, nov30, 10.0))

        # Midnight rollover -> clears once, triggers immediate refresh
        self.assertTrue(tracker.on_tick_date(dec01))
        self.assertFalse(tracker.on_tick_date(dec01))
        self.assertTrue(tracker.should_refresh(True, nov30, dec01, 11.0))

        gen = tracker.begin_fetch(force=False)
        self.assertTrue(tracker.finish_error(gen, 11.0))
        # Does not spam every second after error
        self.assertFalse(tracker.should_refresh(True, nov30, dec01, 12.0))
        self.assertTrue(tracker.should_refresh(True, nov30, dec01, 41.0))

    def test_prayer_service_stale_month_does_not_mark_cache_fresh(self):
        nov_payload = {
            'days': [
                {
                    'date': '2026-11-30',
                    'fajr': '05:40',
                    'sunrise': '07:10',
                    'dhuhr': '12:20',
                    'asr': '15:00',
                    'maghrib': '17:22',
                    'isha': '18:42',
                }
            ]
        }
        dec_payload = {
            'days': [
                {
                    'date': '2026-12-01',
                    'fajr': '05:41',
                    'sunrise': '07:11',
                    'dhuhr': '12:21',
                    'asr': '15:00',
                    'maghrib': '17:22',
                    'isha': '18:42',
                }
            ]
        }
        dec01 = datetime.date(2026, 12, 1)

        class _FakeResp:
            def __init__(self, payload: dict) -> None:
                self._raw = json.dumps(payload).encode('utf-8')

            def read(self) -> bytes:
                return self._raw

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        with tempfile.TemporaryDirectory() as tmpdir:
            cache_path = os.path.join(tmpdir, 'cache.json')
            svc = PrayerService(cache_file=cache_path)

            # 1) API still returns November on Dec 1 -> returns None, cache remains stale
            with mock.patch('urllib.request.urlopen', return_value=_FakeResp(nov_payload)):
                res = svc._fetch_month_sync(dec01)
            self.assertIsNone(res)
            self.assertTrue(svc.is_cache_stale())
            self.assertFalse(svc.monthly_schedule_has_date(dec01))

            # Atomic write should leave no .tmp files
            self.assertEqual(os.listdir(tmpdir), ['cache.json'])

            # fetch_monthly_async(force=False, today=dec01) must not short-circuit on November cache
            done = threading.Event()
            results = []
            with mock.patch('urllib.request.urlopen', return_value=_FakeResp(dec_payload)) as mock_open:
                svc.fetch_monthly_async(
                    force=False,
                    on_success=lambda data: (results.append(data), done.set()),
                    on_error=lambda _err: done.set(),
                    today=dec01,
                )
                self.assertTrue(done.wait(timeout=3.0))
                self.assertEqual(mock_open.call_count, 1)

            self.assertEqual(len(results), 1)
            self.assertFalse(svc.is_cache_stale())
            self.assertTrue(svc.monthly_schedule_has_date(dec01))
            self.assertEqual(svc.get_today_cached(dec01)['Fajr'], '05:41')

            # Now fetch_monthly_async(force=False, today=dec01) serves from cache without HTTP
            done2 = threading.Event()
            results2 = []
            with mock.patch('urllib.request.urlopen', side_effect=AssertionError('should use cache')):
                svc.fetch_monthly_async(
                    force=False,
                    on_success=lambda data: (results2.append(data), done2.set()),
                    on_error=lambda _err: done2.set(),
                    today=dec01,
                )
                self.assertTrue(done2.wait(timeout=1.0))
            self.assertEqual(len(results2), 1)

    def test_parse_manifest_github_and_custom(self):
        gh = {
            'tag_name': 'v1.1.0',
            'body': 'Bug fixes and improvements.',
            'assets': [
                {'name': 'notes.txt', 'browser_download_url': 'https://example.invalid/notes.txt'},
                {'name': 'salat-widget.pyz', 'browser_download_url': 'https://example.invalid/salat-widget.pyz'},
            ],
        }
        self.assertEqual(
            parse_manifest(gh),
            ('v1.1.0', 'https://example.invalid/salat-widget.pyz', 'Bug fixes and improvements.'),
        )

        custom = {
            'version': '1.2.0',
            'download_url': 'https://example.invalid/custom.pyz',
            'notes': 'Custom manifest notes',
        }
        self.assertEqual(
            parse_manifest(custom),
            ('1.2.0', 'https://example.invalid/custom.pyz', 'Custom manifest notes'),
        )

        self.assertEqual(parse_manifest({'tag_name': 'v1.0.0', 'assets': []}), (None, None, ''))
        self.assertEqual(parse_manifest('invalid'), (None, None, ''))

    def test_update_service_falls_back_to_github_web_on_rate_limit(self):
        self.assertEqual(
            parse_github_repo('https://api.github.com/repos/ael-biss/salat-desktop-widget/releases/latest'),
            ('ael-biss', 'salat-desktop-widget'),
        )
        self.assertEqual(
            parse_github_tag_from_url('https://github.com/ael-biss/salat-desktop-widget/releases/tag/v1.1.0'),
            'v1.1.0',
        )

        class _FakeRedirectResp:
            def geturl(self):
                return 'https://github.com/ael-biss/salat-desktop-widget/releases/tag/v1.1.0'

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

        calls = []

        def fake_urlopen(req, timeout=10):
            calls.append(req.full_url)
            if 'api.github.com' in req.full_url:
                raise RuntimeError('HTTP Error 403: rate limit exceeded')
            return _FakeRedirectResp()

        svc = UpdateService('https://api.github.com/repos/ael-biss/salat-desktop-widget/releases/latest')
        with mock.patch('urllib.request.urlopen', side_effect=fake_urlopen):
            ver, url = svc._fetch_manifest()
        self.assertEqual(ver, 'v1.1.0')
        self.assertEqual(
            url,
            'https://github.com/ael-biss/salat-desktop-widget/releases/download/v1.1.0/salat-widget.pyz',
        )
        self.assertEqual(len(calls), 2)

    def test_update_check_tracker_forced_and_intervals(self):
        tracker = UpdateCheckTracker(check_interval=14400.0, retry_interval=900.0)

        # Up-to-date check schedules next check after check_interval
        self.assertTrue(tracker.should_check(100.0))
        self.assertTrue(tracker.begin_check())
        self.assertFalse(tracker.begin_check())
        self.assertFalse(tracker.finish_check(None, None, None, 100.0))
        self.assertFalse(tracker.update_required)
        self.assertFalse(tracker.should_check(100.0 + 14399.0))
        self.assertTrue(tracker.should_check(100.0 + 14400.0))

        # Error check schedules retry after retry_interval
        self.assertTrue(tracker.begin_check())
        self.assertFalse(tracker.finish_check(None, None, 'network error', 20000.0))
        self.assertFalse(tracker.should_check(20899.0))
        self.assertTrue(tracker.should_check(20900.0))

        # Newer version latches forced-update state and stops periodic checks
        self.assertTrue(tracker.begin_check())
        self.assertTrue(
            tracker.finish_check('v1.1.0', 'https://example.invalid/salat-widget.pyz', None, 21000.0, notes='Fixes')
        )
        self.assertTrue(tracker.update_required)
        self.assertEqual(tracker.required_version, 'v1.1.0')
        self.assertEqual(tracker.required_url, 'https://example.invalid/salat-widget.pyz')
        self.assertEqual(tracker.required_notes, 'Fixes')
        self.assertFalse(tracker.should_check(999999.0))
        self.assertFalse(tracker.begin_check())

        # defer_initial_check pushes first check out by check_interval
        deferred = UpdateCheckTracker(check_interval=14400.0, retry_interval=900.0)
        deferred.defer_initial_check(500.0)
        self.assertFalse(deferred.should_check(1000.0))
        self.assertTrue(deferred.should_check(14900.0))

    def test_forced_updates_enabled_env_override(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop('SALAT_DISABLE_FORCED_UPDATE', None)
            self.assertTrue(forced_updates_enabled())
        with mock.patch.dict(os.environ, {'SALAT_DISABLE_FORCED_UPDATE': '1'}):
            self.assertFalse(forced_updates_enabled())
        with mock.patch.dict(os.environ, {'SALAT_DISABLE_FORCED_UPDATE': 'true'}):
            self.assertFalse(forced_updates_enabled())
        with mock.patch.dict(os.environ, {'SALAT_DISABLE_FORCED_UPDATE': '0'}):
            self.assertTrue(forced_updates_enabled())

    def test_desktop_entry_generation_and_idempotency(self):
        entry = build_desktop_entry('/usr/bin/python3 /tmp/run.py', icon_path='/tmp/mosque.svg')
        self.assertIn('[Desktop Entry]', entry)
        self.assertIn('Type=Application', entry)
        self.assertIn('Name=Salat Desktop Widget', entry)
        self.assertIn('Name[ar]=مواقيت الصلاة', entry)
        self.assertIn('Exec=/usr/bin/python3 /tmp/run.py', entry)
        self.assertIn('Icon=/tmp/mosque.svg', entry)
        self.assertIn('Terminal=false', entry)
        self.assertIn('Categories=Utility;Clock;', entry)
        self.assertIn('Keywords=', entry)

        with tempfile.TemporaryDirectory() as tmpdir:
            desktop_path = os.path.join(tmpdir, 'apps', 'salat-desktop-widget.desktop')
            written = ensure_desktop_entry(
                desktop_file=desktop_path,
                exec_cmd='/tmp/salat-widget',
                icon_path='/tmp/mosque.svg',
                run_update_db=False,
            )
            self.assertEqual(written, desktop_path)
            self.assertEqual(os.listdir(os.path.dirname(desktop_path)), ['salat-desktop-widget.desktop'])
            mtime_first = os.stat(desktop_path).st_mtime_ns

            # Calling again with identical content should not rewrite
            ensure_desktop_entry(
                desktop_file=desktop_path,
                exec_cmd='/tmp/salat-widget',
                icon_path='/tmp/mosque.svg',
                run_update_db=False,
            )
            self.assertEqual(os.stat(desktop_path).st_mtime_ns, mtime_first)

            # Updating exec_cmd rewrites atomically
            ensure_desktop_entry(
                desktop_file=desktop_path,
                exec_cmd='/tmp/salat-widget-new',
                icon_path='/tmp/mosque.svg',
                run_update_db=False,
            )
            with open(desktop_path, 'r', encoding='utf-8') as f:
                self.assertIn('Exec=/tmp/salat-widget-new', f.read())

            # Paths with spaces are double-quoted per FreeDesktop spec
            spaced_dir = os.path.join(tmpdir, 'my apps')
            os.makedirs(spaced_dir)
            spaced_run = os.path.join(spaced_dir, 'run.py')
            with open(spaced_run, 'w', encoding='utf-8') as f:
                f.write('')
            cmd = resolve_launch_command(
                install_bin_path=os.path.join(tmpdir, 'missing-bin'),
                argv0=spaced_run,
                executable='/usr/bin/python3',
                repo_dir=spaced_dir,
            )
            self.assertEqual(cmd, f'/usr/bin/python3 "{os.path.abspath(spaced_run)}"')

    def test_adkar_data_arabic_only_and_valid(self):
        import re
        from salat_widget.core.adkar_data import EVENING_ADKAR, MORNING_ADKAR

        self.assertGreaterEqual(len(MORNING_ADKAR), 20)
        self.assertGreaterEqual(len(EVENING_ADKAR), 20)

        pango_ctx = None
        try:
            import cairo
            import gi
            gi.require_version('Pango', '1.0')
            gi.require_version('PangoCairo', '1.0')
            from gi.repository import Pango, PangoCairo

            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 320, 120)
            cr = cairo.Context(surf)
            font = Pango.FontDescription.from_string('Amiri, Noto Naskh Arabic, Scheherazade New, DejaVu Sans 14')
            pango_ctx = (cr, font, PangoCairo)
        except (ImportError, ValueError):
            pango_ctx = None

        seen_ids = set()
        latin_re = re.compile(r'[A-Za-z]')
        for item in MORNING_ADKAR + EVENING_ADKAR:
            self.assertNotIn(item.id, seen_ids)
            seen_ids.add(item.id)
            self.assertGreaterEqual(item.count, 1)
            self.assertTrue(item.title.strip())
            self.assertTrue(item.text.strip())
            self.assertTrue(item.fadl.strip())
            self.assertNotIn('۝', item.text)
            self.assertNotIn('ﷺ', item.title + item.text + item.fadl)
            for bad_mark in ('\u0670', 'ۚ', 'ۗ', 'ۖ'):
                self.assertNotIn(bad_mark, item.text)
            self.assertIsNone(latin_re.search(item.title), f'Latin chars in title: {item.title}')
            self.assertIsNone(latin_re.search(item.text), f'Latin chars in text: {item.text}')
            self.assertIsNone(latin_re.search(item.fadl), f'Latin chars in fadl: {item.fadl}')
            if pango_ctx is not None:
                cr, font, PangoCairo = pango_ctx
                for field_val in (item.title, item.text, item.fadl):
                    lay = PangoCairo.create_layout(cr)
                    lay.set_font_description(font)
                    lay.set_text(field_val, -1)
                    self.assertEqual(lay.get_unknown_glyphs_count(), 0, f'Unknown glyph in {item.id}: {field_val}')

        ikhlas = next(i for i in MORNING_ADKAR if i.id == 'm_ikhlas')
        for marker in ('﴿1﴾', '﴿2﴾', '﴿3﴾', '﴿4﴾'):
            self.assertIn(marker, ikhlas.text)

    def test_adkar_service_counters_and_persistence(self):
        from salat_widget.core.adkar_data import MORNING_ADKAR
        from salat_widget.services.adkar_service import AdkarService

        with tempfile.TemporaryDirectory() as tmpdir:
            state_path = os.path.join(tmpdir, 'adkar_state.json')
            svc = AdkarService(state_file=state_path)
            day = datetime.date(2026, 12, 25)

            # Increment/decrement clamping on first item (count=1)
            first = MORNING_ADKAR[0]
            val, just_done, sess_done = svc.increment('morning', first.id, day=day)
            self.assertEqual(val, 1)
            self.assertTrue(just_done)
            self.assertFalse(sess_done)

            # Incrementing past target clamps
            val2, just_done2, _ = svc.increment('morning', first.id, day=day)
            self.assertEqual(val2, 1)
            self.assertFalse(just_done2)

            # Decrementing reduces to 0 and clamps at 0
            dval, _ = svc.decrement('morning', first.id, day=day)
            self.assertEqual(dval, 0)
            dval2, _ = svc.decrement('morning', first.id, day=day)
            self.assertEqual(dval2, 0)

            # Complete all morning items -> session_completed True
            for item in MORNING_ADKAR:
                for _ in range(item.count):
                    svc.increment('morning', item.id, day=day)
            self.assertTrue(svc.is_session_completed('morning', day=day))

            # Decrementing one item un-completes the session
            svc.decrement('morning', first.id, day=day)
            self.assertFalse(svc.is_session_completed('morning', day=day))

            # Index persistence across reload
            svc.set_index('morning', 5, day=day)
            reloaded = AdkarService(state_file=state_path)
            self.assertEqual(reloaded.get_index('morning', day=day), 5)

    def test_adkar_logic_reminders_and_strict_streak(self):
        from salat_widget.core.adkar_logic import (
            build_seven_day_summary,
            check_adkar_reminder,
            compute_strict_streak,
            default_adkar_session,
        )

        now = datetime.datetime(2026, 12, 25, 6, 0, 0)
        entries = parse_prayer_entries(SAMPLE_DAY, {'Fajr': 25, 'Dhuhr': 12, 'Asr': 12, 'Maghrib': 7, 'Ishae': 12}, now)

        # Default session: morning strictly between Fajr and Asr; evening from Asr until Fajr (including pre-Fajr night)
        self.assertEqual(default_adkar_session(entries, datetime.datetime(2026, 12, 25, 2, 0)), 'evening')
        self.assertEqual(default_adkar_session(entries, datetime.datetime(2026, 12, 25, 8, 0)), 'morning')
        self.assertEqual(default_adkar_session(entries, datetime.datetime(2026, 12, 25, 16, 0)), 'evening')

        # Fajr is 05:08 -> +30m = 05:38
        self.assertIsNone(check_adkar_reminder(entries, datetime.datetime(2026, 12, 25, 5, 30), 30, 30, False, False))
        self.assertEqual(check_adkar_reminder(entries, datetime.datetime(2026, 12, 25, 5, 45), 30, 30, False, False), 'morning')
        # Skipped if already completed
        self.assertIsNone(check_adkar_reminder(entries, datetime.datetime(2026, 12, 25, 5, 45), 30, 30, True, False))

        # Asr is 15:22 -> +30m = 15:52
        self.assertEqual(check_adkar_reminder(entries, datetime.datetime(2026, 12, 25, 16, 5), 30, 30, True, False), 'evening')
        self.assertIsNone(check_adkar_reminder(entries, datetime.datetime(2026, 12, 25, 16, 5), 30, 30, True, True))

        # Strict streak requires BOTH morning and evening
        today = datetime.date(2026, 12, 25)
        history = {
            '2026-12-22': {'morning': {'completed': True}, 'evening': {'completed': False}},  # partial breaks streak
            '2026-12-23': {'morning': {'completed': True}, 'evening': {'completed': True}},
            '2026-12-24': {'morning': {'completed': True}, 'evening': {'completed': True}},
            '2026-12-25': {'morning': {'completed': True}, 'evening': {'completed': False}},  # today in progress
        }
        self.assertEqual(compute_strict_streak(history, today), 2)

        history['2026-12-25']['evening']['completed'] = True
        self.assertEqual(compute_strict_streak(history, today), 3)

        summary = build_seven_day_summary(history, today)
        self.assertEqual(len(summary), 7)
        self.assertTrue(summary[0]['is_today'])
        self.assertEqual(summary[0]['status'], 'full')
        self.assertEqual(summary[3]['status'], 'partial')
        self.assertEqual(summary[-1]['status'], 'none')

    def test_bundled_arabic_font_exists_and_loads(self):
        from salat_widget.constants import ARABIC_FONT_PATH
        from salat_widget.ui.font_loader import register_bundled_fonts

        self.assertTrue(os.path.isfile(ARABIC_FONT_PATH), 'Amiri-Regular.ttf missing')
        self.assertIsInstance(register_bundled_fonts(), bool)

    def test_user_config_adkar_roundtrip_and_clamping(self):
        cfg = UserConfig(
            adkar_reminder_enabled=False,
            morning_adkar_offset_minutes=45,
            evening_adkar_offset_minutes=15,
            animations_enabled=False,
        )
        parsed = UserConfig.from_dict(cfg.to_dict())
        self.assertFalse(parsed.adkar_reminder_enabled)
        self.assertEqual(parsed.morning_adkar_offset_minutes, 45)
        self.assertEqual(parsed.evening_adkar_offset_minutes, 15)
        self.assertFalse(parsed.animations_enabled)

        clamped = UserConfig.from_dict({
            'morningAdkarOffsetMinutes': 999,
            'eveningAdkarOffsetMinutes': -5,
        })
        self.assertEqual(clamped.morning_adkar_offset_minutes, 30)
        self.assertEqual(clamped.evening_adkar_offset_minutes, 30)
        self.assertTrue(clamped.animations_enabled)

    def test_adkar_book_cairo_render_headless(self):
        try:
            import cairo
        except ImportError:
            return
        from salat_widget.ui.adkar_book import BookPageData, render_book_frame

        p1 = BookPageData(
            title='آيَةُ الْكُرْسِيِّ',
            text='اللَّهُ لَا إِلَهَ إِلَّا هُوَ الْحَيُّ الْقَيُّومُ',
            fadl='مَنْ قَالَهَا حِينَ يُصْبِحُ أُجِيرَ مِنَ الْجِنِّ.',
            count=0,
            target=1,
            page_num=1,
            total_pages=23,
            session='morning',
            segment_states=('current', 'pending', 'pending', 'pending', 'pending'),
        )
        p2 = BookPageData(
            title='سُورَةُ الْإِخْلَاصِ',
            text='قُلْ هُوَ اللَّهُ أَحَدٌ',
            fadl='تَكْفِيهِ مِنْ كُلِّ شَيْءٍ.',
            count=3,
            target=3,
            page_num=2,
            total_pages=23,
            session='evening',
            segment_states=('done', 'current', 'pending', 'pending', 'pending'),
        )
        comp = BookPageData(
            title='أذكار الصباح',
            text='',
            fadl='',
            count=1,
            target=1,
            page_num=23,
            total_pages=23,
            is_completion=True,
            session_label='أذكار الصباح',
            segment_states=('done', 'done', 'done', 'done', 'done'),
        )

        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 410, 396)
        cr = cairo.Context(surface)
        render_book_frame(cr, 410, 396, p1, orb_scale=0.94, hover_x=0.5, hover_y=0.4, hover_alpha=0.8, hover_target='orb', fadl_open=True)
        render_book_frame(cr, 410, 396, p2, from_page=p1, flip_progress=0.5, flip_direction=1)
        render_book_frame(cr, 410, 396, p1, from_page=p2, flip_progress=0.5, flip_direction=-1, ripple_progress=0.4, ripple_x=200, ripple_y=150)
        render_book_frame(cr, 410, 396, comp, glow_alpha=0.8)


if __name__ == '__main__':
    unittest.main()
