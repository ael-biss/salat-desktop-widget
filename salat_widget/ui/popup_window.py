"""Dynamic Island popup window housing both the animated schedule and inline Settings."""

import datetime
import time
from typing import Callable, Dict, List, Optional

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GLib, Gtk

from salat_widget.constants import (
    DEFAULT_IQAMA_DELAYS,
    DISPLAY_ORDER,
    PIN_ICON_PATH,
    RELOAD_ICON_PATH,
    SETTINGS_ICON_PATH,
)
from salat_widget.core.calculator import calculate_progress, format_countdown
from salat_widget.i18n import (
    format_hijri_date,
    format_short_date,
    is_rtl,
    prayer_name,
    tr,
)
from salat_widget.models import ActivePrayer, PrayerEntry
from salat_widget.services.adkar_service import AdkarService
from salat_widget.services.audio_service import AudioService
from salat_widget.services.config_service import ConfigService
from salat_widget.services.update_service import UpdateService
from salat_widget.ui.adkar_panel import AdkarPanel
from salat_widget.ui.settings_panel import SettingsPanel
from salat_widget.ui.sky_hero import SkyHeroCanvas
from salat_widget.ui.styles import (
    apply_rtl_layout,
    enable_rgba,
    load_book_icon,
    load_calendar_icon,
    load_clock_icon,
    load_mosque_glyph_icon,
    load_prayer_icon,
    load_sunrise_badge_icon,
    load_sunset_badge_icon,
    load_tinted_svg_icon,
    load_update_icon,
)


class PopupWindow(Gtk.Window):
    SCHEDULE_WIDTH = 424
    ADKAR_WIDTH = 436
    SETTINGS_WIDTH = 446

    def __init__(
        self,
        config_service: ConfigService,
        on_open_schedule: Callable[[], None],
        on_refresh: Callable[[], None],
        adkar_service: Optional[AdkarService] = None,
        audio_service: Optional[AudioService] = None,
        update_service: Optional[UpdateService] = None,
        on_reset_position: Optional[Callable[[], None]] = None,
        on_top_bar_mode_changed: Optional[Callable[[bool], None]] = None,
        on_top_bar_preset: Optional[Callable[[str], None]] = None,
        on_reload: Optional[Callable[[], None]] = None,
        on_quit: Optional[Callable[[], None]] = None,
        on_update_required: Optional[Callable[[str, str, str], None]] = None,
        on_open_update: Optional[Callable[[str, str, str], None]] = None,
        on_open_settings: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.config_service = config_service
        self.adkar_service = adkar_service or AdkarService()
        self.audio_service = audio_service or AudioService()
        self.update_service = update_service or UpdateService()
        self.on_open_settings = on_open_settings
        self.on_open_schedule = on_open_schedule
        self.on_refresh = on_refresh
        self.on_reload = on_reload
        self.on_quit = on_quit
        self.on_open_update = on_open_update or on_update_required

        self._opened_at: float = 0.0
        self._last_day_data: Optional[Dict[str, str]] = None
        self._last_entries: List[PrayerEntry] = []
        self._last_table_state: Optional[tuple] = None
        self._anchor_window: Optional[Gtk.Window] = None
        self._current_page: str = 'schedule'
        self._current_width: int = self.SCHEDULE_WIDTH
        self._popup_pinned_open: bool = False
        self._morph_source_id: Optional[int] = None
        self._open_anim_source_id: Optional[int] = None
        self._available_update_ver: Optional[str] = None
        self._available_update_url: Optional[str] = None
        self._available_update_notes: str = ''

        self.get_style_context().add_class('salat-transparent')
        self.set_decorated(False)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_resizable(False)
        self.stick()
        enable_rgba(self)

        self.connect('key-press-event', self._on_key_press)
        self.connect('focus-out-event', self._on_focus_out)
        self.connect('destroy', self._on_destroy)

        # Outer Dynamic Island OLED shell
        self.island_shell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.island_shell.get_style_context().add_class('salat-island-shell')
        self.island_shell.set_size_request(self.SCHEDULE_WIDTH, -1)
        self.add(self.island_shell)

        # Unified Top Header (City/Date + Keep-Open Pin + Settings)
        self.unified_header = self._build_unified_header()
        self.island_shell.pack_start(self.unified_header, False, False, 0)

        # Top Mode Switcher (Prayers | الأذكار)
        self.nav_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.nav_bar.get_style_context().add_class('salat-nav-bar')
        nav_track = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=3)
        nav_track.get_style_context().add_class('salat-nav-track')
        nav_track.set_homogeneous(True)

        self.nav_prayers_btn = Gtk.Button()
        self.nav_prayers_btn.get_style_context().add_class('salat-nav-btn')
        prayers_btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        prayers_btn_box.set_halign(Gtk.Align.CENTER)
        self._nav_mosque_active = load_mosque_glyph_icon(14, color='#34d399')
        self._nav_mosque_muted = load_mosque_glyph_icon(14, color='#64748b')
        self.nav_prayers_img = Gtk.Image()
        if self._nav_mosque_active:
            self.nav_prayers_img.set_from_pixbuf(self._nav_mosque_active)
        self.nav_prayers_lbl = Gtk.Label()
        prayers_btn_box.pack_start(self.nav_prayers_img, False, False, 0)
        prayers_btn_box.pack_start(self.nav_prayers_lbl, False, False, 0)
        self.nav_prayers_btn.add(prayers_btn_box)
        self.nav_prayers_btn.connect('clicked', lambda *_: self.show_schedule(animate=True))

        self.nav_adkar_btn = Gtk.Button()
        self.nav_adkar_btn.get_style_context().add_class('salat-nav-btn')
        adkar_btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        adkar_btn_box.set_halign(Gtk.Align.CENTER)
        self._nav_book_active = load_book_icon(14, color='#34d399')
        self._nav_book_muted = load_book_icon(14, color='#64748b')
        self.nav_adkar_img = Gtk.Image()
        if self._nav_book_muted:
            self.nav_adkar_img.set_from_pixbuf(self._nav_book_muted)
        self.nav_adkar_lbl = Gtk.Label()
        self.nav_adkar_dot = Gtk.Box()
        self.nav_adkar_dot.get_style_context().add_class('salat-nav-dot')
        self.nav_adkar_dot.set_valign(Gtk.Align.CENTER)
        self.nav_adkar_dot.set_no_show_all(True)
        adkar_btn_box.pack_start(self.nav_adkar_img, False, False, 0)
        adkar_btn_box.pack_start(self.nav_adkar_lbl, False, False, 0)
        adkar_btn_box.pack_start(self.nav_adkar_dot, False, False, 0)
        self.nav_adkar_btn.add(adkar_btn_box)
        self.nav_adkar_btn.connect('clicked', lambda *_: self.show_adkar(animate=True))

        nav_track.pack_start(self.nav_prayers_btn, True, True, 0)
        nav_track.pack_start(self.nav_adkar_btn, True, True, 0)
        self.nav_bar.pack_start(nav_track, True, True, 0)
        self.island_shell.pack_start(self.nav_bar, False, False, 0)

        self.page_stack = Gtk.Stack()
        self.page_stack.set_homogeneous(False)
        self.page_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.page_stack.set_transition_duration(180)
        self.island_shell.pack_start(self.page_stack, True, True, 0)

        # Page 1: Schedule & Animated Moroccan Waterfront Sky Hero
        self.schedule_page = self._build_schedule_page()
        self.page_stack.add_named(self.schedule_page, 'schedule')

        # Page 2: Arabic-only Illuminated Adkar Book
        self.adkar_panel = AdkarPanel(adkar_service=self.adkar_service)
        self.page_stack.add_named(self.adkar_panel, 'adkar')

        # Page 3: Inline Dynamic Island Settings Panel
        self.settings_panel = SettingsPanel(
            parent_window=self,
            config_service=self.config_service,
            audio_service=self.audio_service,
            update_service=self.update_service,
            on_close=self.show_schedule,
            on_reset_position=on_reset_position or (lambda: None),
            on_refresh_schedule=self.on_refresh,
            on_top_bar_mode_changed=on_top_bar_mode_changed,
            on_top_bar_preset=on_top_bar_preset,
            on_reload_app=self.on_reload,
            on_quit_app=self.on_quit,
            on_update_required=on_update_required,
        )
        self.page_stack.add_named(self.settings_panel, 'settings')
        self.page_stack.show_all()
        self.page_stack.set_visible_child_name('schedule')

        self.set_animations_enabled(self.config_service.config.animations_enabled)
        self.apply_language(self.config_service.config.language)

    def _build_unified_header(self) -> Gtk.Box:
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        header.get_style_context().add_class('salat-unified-header')

        self._emblem_green = load_mosque_glyph_icon(20, color='#34d399')
        self._emblem_red = load_mosque_glyph_icon(20, color='#f87171')
        self._is_red_icon = False

        self.emblem_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self.emblem_box.get_style_context().add_class('salat-header-emblem')
        self.emblem_box.set_valign(Gtk.Align.CENTER)
        self.header_icon = Gtk.Image()
        if self._emblem_green:
            self.header_icon.set_from_pixbuf(self._emblem_green)
        self.emblem_box.pack_start(self.header_icon, True, True, 0)
        header.pack_start(self.emblem_box, False, False, 0)

        title_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        title_col.set_valign(Gtk.Align.CENTER)
        self.title_lbl = Gtk.Label(xalign=0)
        self.title_lbl.get_style_context().add_class('salat-title')
        date_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        self.sub_lbl = Gtk.Label(xalign=0)
        self.sub_lbl.get_style_context().add_class('salat-header-date')
        self.hijri_lbl = Gtk.Label(xalign=0)
        self.hijri_lbl.get_style_context().add_class('salat-header-hijri')
        date_row.pack_start(self.sub_lbl, False, False, 0)
        date_row.pack_start(self.hijri_lbl, False, False, 0)
        title_col.pack_start(self.title_lbl, False, False, 0)
        title_col.pack_start(date_row, False, False, 0)
        header.pack_start(title_col, True, True, 0)

        header_btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        header_btns.set_valign(Gtk.Align.CENTER)

        self._update_pb = load_update_icon(16, color='#fbbf24')
        self.update_icon_btn = Gtk.Button()
        self.update_icon_btn.get_style_context().add_class('salat-update-icon-btn')
        self.update_icon_btn.set_valign(Gtk.Align.CENTER)
        self.update_icon_btn.set_no_show_all(True)
        if self._update_pb:
            self.update_icon_btn.set_image(Gtk.Image.new_from_pixbuf(self._update_pb))
            self.update_icon_btn.set_always_show_image(True)
        self.update_icon_btn.connect('clicked', self._on_update_icon_clicked)
        header_btns.pack_start(self.update_icon_btn, False, False, 0)

        self._pin_pb_default = load_tinted_svg_icon(PIN_ICON_PATH, 15, stroke_color='#94a3b8')
        self._pin_pb_active = load_tinted_svg_icon(PIN_ICON_PATH, 15, stroke_color='#34d399')
        self.pin_icon_img = Gtk.Image()
        self.pin_btn = Gtk.Button()
        self.pin_btn.get_style_context().add_class('salat-circle-icon-btn')
        self.pin_btn.set_valign(Gtk.Align.CENTER)
        self.pin_btn.set_image(self.pin_icon_img)
        self.pin_btn.set_always_show_image(True)
        self.pin_btn.connect('clicked', self._on_pin_clicked)
        header_btns.pack_start(self.pin_btn, False, False, 0)

        self._settings_pb = load_tinted_svg_icon(
            SETTINGS_ICON_PATH, 16, stroke_color='#c9d6ea', stroke_width=3.2
        )
        self.settings_btn = Gtk.Button()
        self.settings_btn.get_style_context().add_class('salat-circle-icon-btn')
        self.settings_btn.set_valign(Gtk.Align.CENTER)
        if self._settings_pb:
            self.settings_btn.set_image(Gtk.Image.new_from_pixbuf(self._settings_pb))
            self.settings_btn.set_always_show_image(True)
        self.settings_btn.connect('clicked', self._on_settings_clicked)
        header_btns.pack_start(self.settings_btn, False, False, 0)
        header.pack_end(header_btns, False, False, 0)

        return header

    def _build_schedule_page(self) -> Gtk.Box:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.get_style_context().add_class('salat-schedule-page')

        # 2. Unified Sky Hero Card: Animated Waterfront Sky + Left Typography + Attached Horizon Footer
        self.hero_frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.hero_frame.get_style_context().add_class('salat-hero-frame')

        self.hero_overlay = Gtk.Overlay()
        self.sky_canvas = SkyHeroCanvas(height=166)
        self.hero_overlay.add(self.sky_canvas)

        overlay_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        overlay_col.get_style_context().add_class('salat-hero-overlay')
        overlay_col.set_valign(Gtk.Align.CENTER)
        overlay_col.set_halign(Gtk.Align.START)

        # Pill badge: [clock] Next Prayer
        self.hero_pill = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        self.hero_pill.get_style_context().add_class('salat-hero-pill')
        self.hero_pill.set_halign(Gtk.Align.START)
        self._clock_green = load_clock_icon(11, color='#34d399')
        self._clock_red = load_clock_icon(11, color='#fca5a5')
        self.hero_clock_img = Gtk.Image()
        if self._clock_green:
            self.hero_clock_img.set_from_pixbuf(self._clock_green)
        self.hero_badge = Gtk.Label(xalign=0)
        self.hero_badge.get_style_context().add_class('salat-hero-badge')
        self.hero_pill.pack_start(self.hero_clock_img, False, False, 0)
        self.hero_pill.pack_start(self.hero_badge, False, False, 0)
        overlay_col.pack_start(self.hero_pill, False, False, 2)

        self.hero_name = Gtk.Label(label='--', xalign=0)
        self.hero_name.get_style_context().add_class('salat-hero-name')
        overlay_col.pack_start(self.hero_name, False, False, 0)

        self.hero_caption = Gtk.Label(xalign=0)
        self.hero_caption.get_style_context().add_class('salat-hero-caption')
        overlay_col.pack_start(self.hero_caption, False, False, 0)

        self.hero_countdown = Gtk.Label(label='--:--', xalign=0)
        self.hero_countdown.set_direction(Gtk.TextDirection.LTR)
        self.hero_countdown.set_halign(Gtk.Align.START)
        self.hero_countdown.get_style_context().add_class('salat-hero-countdown')
        overlay_col.pack_start(self.hero_countdown, False, False, 2)

        self._hero_overlay_col = overlay_col
        self.hero_overlay.add_overlay(overlay_col)
        self.hero_overlay.set_overlay_pass_through(overlay_col, True)
        self.hero_frame.pack_start(self.hero_overlay, False, False, 0)

        self.hero_progress = Gtk.ProgressBar()
        self.hero_progress.get_style_context().add_class('salat-progress')
        self.hero_progress.set_fraction(0.25)
        self.hero_frame.pack_start(self.hero_progress, False, False, 0)

        # Attached Sunrise & Maghrib Footer Bar
        horizon_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        horizon_row.get_style_context().add_class('salat-hero-footer')

        sunrise_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        sr_pb = load_sunrise_badge_icon(16, color='#eab85c')
        if sr_pb:
            sunrise_box.pack_start(Gtk.Image.new_from_pixbuf(sr_pb), False, False, 0)
        self.sunrise_lbl = Gtk.Label(xalign=0)
        self.sunrise_lbl.get_style_context().add_class('salat-horizon-label')
        self.sunrise_time_lbl = Gtk.Label(label='--:--', xalign=0)
        self.sunrise_time_lbl.set_direction(Gtk.TextDirection.LTR)
        self.sunrise_time_lbl.get_style_context().add_class('salat-horizon-time')
        sunrise_box.pack_start(self.sunrise_lbl, False, False, 0)
        sunrise_box.pack_start(self.sunrise_time_lbl, False, False, 0)

        sunset_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        ss_pb = load_sunset_badge_icon(16, color='#eab85c')
        if ss_pb:
            sunset_box.pack_start(Gtk.Image.new_from_pixbuf(ss_pb), False, False, 0)
        self.sunset_lbl = Gtk.Label(xalign=1)
        self.sunset_lbl.get_style_context().add_class('salat-horizon-label')
        self.sunset_time_lbl = Gtk.Label(label='--:--', xalign=1)
        self.sunset_time_lbl.set_direction(Gtk.TextDirection.LTR)
        self.sunset_time_lbl.get_style_context().add_class('salat-horizon-time')
        sunset_box.pack_start(self.sunset_lbl, False, False, 0)
        sunset_box.pack_start(self.sunset_time_lbl, False, False, 0)

        horizon_row.pack_start(sunrise_box, False, False, 0)
        horizon_row.pack_end(sunset_box, False, False, 0)
        self.hero_frame.pack_start(horizon_row, False, False, 0)

        card.pack_start(self.hero_frame, False, False, 0)

        # 3. Prayer Times List Card with Bespoke Prayer SVG Icons
        self.table_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.table_box.get_style_context().add_class('salat-table-box')
        card.pack_start(self.table_box, False, False, 0)

        # 4. Bottom Action Row: [Calendar + Monthly Schedule ›]  [Reload SVG]
        footer_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

        self._reload_pb = load_tinted_svg_icon(RELOAD_ICON_PATH, 15, stroke_color='#c9d6ea')

        self.schedule_btn = Gtk.Button()
        self.schedule_btn.get_style_context().add_class('salat-footer-link')
        sched_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        sched_box.set_halign(Gtk.Align.CENTER)
        cal_pb = load_calendar_icon(14, color='#94a3b8')
        if cal_pb:
            sched_box.pack_start(Gtk.Image.new_from_pixbuf(cal_pb), False, False, 0)
        self.schedule_lbl = Gtk.Label()
        self.schedule_chev = Gtk.Label(label='›')
        self.schedule_chev.get_style_context().add_class('salat-inset-chevron')
        sched_box.pack_start(self.schedule_lbl, False, False, 0)
        sched_box.pack_start(self.schedule_chev, False, False, 0)
        self.schedule_btn.add(sched_box)
        self.schedule_btn.connect('clicked', self._on_schedule_clicked)

        self.refresh_btn = Gtk.Button()
        self.refresh_btn.get_style_context().add_class('salat-footer-icon-btn')
        if self._reload_pb:
            self.refresh_btn.set_image(Gtk.Image.new_from_pixbuf(self._reload_pb))
            self.refresh_btn.set_always_show_image(True)
        self.refresh_btn.connect('clicked', lambda *_: self.on_refresh())

        footer_row.pack_start(self.schedule_btn, True, True, 0)
        footer_row.pack_end(self.refresh_btn, False, False, 0)
        card.pack_start(footer_row, False, False, 0)

        return card

    @property
    def is_modal_open(self) -> bool:
        return self.settings_panel.is_modal_open

    @property
    def is_settings_open(self) -> bool:
        return self._current_page == 'settings'

    def _lang(self) -> str:
        return self.config_service.config.language

    def _stop_animations(self) -> None:
        if self._morph_source_id is not None:
            GLib.source_remove(self._morph_source_id)
            self._morph_source_id = None
        if self._open_anim_source_id is not None:
            GLib.source_remove(self._open_anim_source_id)
            self._open_anim_source_id = None

    def _on_destroy(self, *_args) -> None:
        self._stop_animations()

    def _compute_target_position(self, anchor_window: Optional[Gtk.Window], width: int, height: int) -> tuple:
        display = Gdk.Display.get_default()
        monitor = display.get_primary_monitor() or display.get_monitor(0)
        geo = monitor.get_geometry()
        wa = monitor.get_workarea()
        panel_bottom = wa.y if wa.y > geo.y else geo.y + 28

        if anchor_window is None:
            return (geo.x + (geo.width - width) // 2, panel_bottom + 8)

        if hasattr(anchor_window, 'get_screen_rect'):
            px, py, pw, ph = anchor_window.get_screen_rect()
        else:
            px, py = anchor_window.get_position()
            pw, ph = anchor_window.get_size()

        centered_x = px + (pw - width) // 2
        target_x = max(geo.x + 8, min(centered_x, geo.x + geo.width - width - 8))
        target_y = max(panel_bottom + 6, py + ph + 8)
        if target_y + height > geo.y + geo.height - 8:
            target_y = max(panel_bottom + 6, py - height - 8)
        return (target_x, target_y)

    def _morph_island_width(self, target_width: int, animate: bool = True) -> None:
        if self._morph_source_id is not None:
            GLib.source_remove(self._morph_source_id)
            self._morph_source_id = None

        start_width = self._current_width
        if not animate or abs(target_width - start_width) <= 1 or not self.get_visible():
            self._current_width = target_width
            self.island_shell.set_size_request(target_width, -1)
            self.resize(target_width, 1)
            if self._anchor_window is not None:
                _, cur_h = self.get_size()
                tx, ty = self._compute_target_position(self._anchor_window, target_width, cur_h)
                self.move(tx, ty)
            return

        duration = 0.20
        start_time = time.monotonic()

        def _step() -> bool:
            if not self.get_visible():
                self._morph_source_id = None
                return False
            elapsed = time.monotonic() - start_time
            progress = min(1.0, elapsed / duration)
            eased = 1.0 - (1.0 - progress) ** 3
            cur_w = int(round(start_width + (target_width - start_width) * eased))
            self._current_width = cur_w
            self.island_shell.set_size_request(cur_w, -1)
            self.resize(cur_w, 1)
            if self._anchor_window is not None:
                _, cur_h = self.get_size()
                tx, ty = self._compute_target_position(self._anchor_window, cur_w, cur_h)
                self.move(tx, ty)
            if progress >= 1.0:
                self._morph_source_id = None
                return False
            return True

        self._morph_source_id = GLib.timeout_add(16, _step)

    def _animate_island_open(self, target_x: int, target_y: int) -> None:
        if self._open_anim_source_id is not None:
            GLib.source_remove(self._open_anim_source_id)
            self._open_anim_source_id = None

        duration = 0.15
        start_time = time.monotonic()
        start_y = max(0, target_y - 10)
        self.set_opacity(0.0)
        self.move(target_x, start_y)

        def _step() -> bool:
            if not self.get_visible():
                self._open_anim_source_id = None
                return False
            elapsed = time.monotonic() - start_time
            progress = min(1.0, elapsed / duration)
            eased = 1.0 - (1.0 - progress) ** 3
            self.set_opacity(eased)
            cur_y = int(round(start_y + (target_y - start_y) * eased))
            self.move(target_x, cur_y)
            if progress >= 1.0:
                self.set_opacity(1.0)
                self.move(target_x, target_y)
                self._open_anim_source_id = None
                return False
            return True

        self._open_anim_source_id = GLib.timeout_add(16, _step)

    def set_animations_enabled(self, enabled: bool) -> None:
        anim = bool(enabled)
        self.page_stack.set_transition_duration(180 if anim else 0)
        self.sky_canvas.set_animations_enabled(anim)
        self.adkar_panel.set_animations_enabled(anim)

    def _update_nav_switcher(self, active_page: str) -> None:
        if active_page == 'settings':
            self.unified_header.hide()
            self.nav_bar.hide()
            return
        self.unified_header.show()
        self.nav_bar.show()
        p_ctx = self.nav_prayers_btn.get_style_context()
        a_ctx = self.nav_adkar_btn.get_style_context()
        if active_page == 'adkar':
            p_ctx.remove_class('salat-nav-btn-active')
            a_ctx.add_class('salat-nav-btn-active')
            if self._nav_mosque_muted:
                self.nav_prayers_img.set_from_pixbuf(self._nav_mosque_muted)
            if self._nav_book_active:
                self.nav_adkar_img.set_from_pixbuf(self._nav_book_active)
        else:
            p_ctx.add_class('salat-nav-btn-active')
            a_ctx.remove_class('salat-nav-btn-active')
            if self._nav_mosque_active:
                self.nav_prayers_img.set_from_pixbuf(self._nav_mosque_active)
            if self._nav_book_muted:
                self.nav_adkar_img.set_from_pixbuf(self._nav_book_muted)

    def set_adkar_due(self, due_session: Optional[str]) -> None:
        """Show or hide the subtle due indicator dot on the الأذكار switcher."""
        if due_session:
            self.nav_adkar_dot.show()
        else:
            self.nav_adkar_dot.hide()

    def show_settings(self, animate: bool = True) -> None:
        """Morph the same Dynamic Island popup into the inline Settings view."""
        anim = animate and self.config_service.config.animations_enabled
        self.settings_panel.sync_from_config()
        self._current_page = 'settings'
        self._update_nav_switcher('settings')
        if not anim:
            prev = self.page_stack.get_transition_type()
            self.page_stack.set_transition_type(Gtk.StackTransitionType.NONE)
            self.page_stack.set_visible_child_name('settings')
            self.page_stack.set_transition_type(prev)
        else:
            self.page_stack.set_visible_child_name('settings')
        self._morph_island_width(self.SETTINGS_WIDTH, animate=anim)

    def show_adkar(self, animate: bool = True, auto_select_session: bool = True) -> None:
        """Morph smoothly into the Arabic-only Adkar book view."""
        anim = animate and self.config_service.config.animations_enabled
        self.settings_panel.stop_audio_and_reset()
        self._current_page = 'adkar'
        self._update_nav_switcher('adkar')
        if auto_select_session:
            self.adkar_panel.open_session_for_now(self._last_entries)
        else:
            self.adkar_panel.refresh_view(animate=False)
        if not anim:
            prev = self.page_stack.get_transition_type()
            self.page_stack.set_transition_type(Gtk.StackTransitionType.NONE)
            self.page_stack.set_visible_child_name('adkar')
            self.page_stack.set_transition_type(prev)
        else:
            self.page_stack.set_visible_child_name('adkar')
        self._morph_island_width(self.ADKAR_WIDTH, animate=anim)

    def show_schedule(self, animate: bool = True) -> None:
        """Morph smoothly back to the animated prayer schedule view."""
        anim = animate and self.config_service.config.animations_enabled
        self.settings_panel.stop_audio_and_reset()
        self._current_page = 'schedule'
        self._update_nav_switcher('schedule')
        self.apply_language(self.config_service.config.language)
        if not anim:
            prev = self.page_stack.get_transition_type()
            self.page_stack.set_transition_type(Gtk.StackTransitionType.NONE)
            self.page_stack.set_visible_child_name('schedule')
            self.page_stack.set_transition_type(prev)
        else:
            self.page_stack.set_visible_child_name('schedule')
        self._morph_island_width(self.SCHEDULE_WIDTH, animate=anim)

    def hide_popup(self) -> None:
        self._stop_animations()
        self.settings_panel.stop_audio_and_reset()
        self.set_opacity(1.0)
        self.hide()

    def apply_language(self, lang: str) -> None:
        rtl = is_rtl(lang)
        apply_rtl_layout(self.unified_header, rtl)
        apply_rtl_layout(self.nav_bar, rtl)
        self.nav_prayers_lbl.set_text(tr(lang, 'nav_prayers'))
        self.nav_adkar_lbl.set_text(tr(lang, 'nav_adkar'))
        apply_rtl_layout(
            self.schedule_page,
            rtl,
            ltr_widgets=(self.hero_countdown, self.sunrise_time_lbl, self.sunset_time_lbl),
        )
        # GTK3 mirrors Gtk.Align.START for RTL containers, while LTR countdown needs explicit alignment
        self._hero_overlay_col.set_halign(Gtk.Align.START)
        self.hero_pill.set_halign(Gtk.Align.START)
        self.hero_countdown.set_halign(Gtk.Align.END if rtl else Gtk.Align.START)

        self.title_lbl.set_text(tr(lang, 'city_name'))
        self.schedule_lbl.set_text(tr(lang, 'monthly_schedule'))
        self.schedule_chev.set_text('‹' if rtl else '›')
        self.sunrise_lbl.set_text(prayer_name('Chourouq', lang=lang))
        self.sunset_lbl.set_text(prayer_name('Maghrib', lang=lang))
        self.refresh_btn.set_tooltip_text(tr(lang, 'refresh_schedule'))
        self.settings_btn.set_tooltip_text(tr(lang, 'settings'))
        if self._available_update_ver:
            self.update_icon_btn.set_tooltip_text(
                tr(lang, 'update_icon_tooltip', version=self._available_update_ver)
            )
        self._update_pin_button()
        if not self.hero_badge.get_text():
            self.hero_badge.set_text(tr(lang, 'next_prayer_label'))
        if self._current_page != 'settings':
            self.settings_panel.apply_language(lang)

    def _update_pin_button(self) -> None:
        pinned = self._popup_pinned_open
        lang = self._lang()
        self.pin_btn.set_tooltip_text(tr(lang, 'unpin_popup_tooltip' if pinned else 'keep_open_tooltip'))
        pb = self._pin_pb_active if pinned else self._pin_pb_default
        if pb:
            self.pin_icon_img.set_from_pixbuf(pb)
        ctx = self.pin_btn.get_style_context()
        if pinned:
            ctx.add_class('salat-circle-icon-btn-pinned')
        else:
            ctx.remove_class('salat-circle-icon-btn-pinned')

    def _on_pin_clicked(self, _btn: Gtk.Button) -> None:
        self._popup_pinned_open = not self._popup_pinned_open
        self._update_pin_button()

    def _on_focus_out(self, _widget, _event) -> bool:
        if self.is_modal_open or not self.get_visible() or (time.monotonic() - self._opened_at) < 0.18:
            return False
        if self._popup_pinned_open:
            return False
        self.hide_popup()
        return False

    def _on_key_press(self, _widget, event) -> bool:
        if event.keyval == Gdk.KEY_Escape:
            if self._current_page == 'settings':
                self.settings_panel.cancel_and_close()
            else:
                self.hide_popup()
            return True
        if self._current_page == 'adkar':
            return self.adkar_panel.handle_key_press(event.keyval)
        return False

    def set_available_update(
        self,
        version: Optional[str],
        download_url: Optional[str],
        notes: str = '',
    ) -> None:
        """Show or hide the glowing Update icon button in the main home header."""
        self._available_update_ver = version
        self._available_update_url = download_url
        self._available_update_notes = notes or ''
        if version and download_url:
            self.update_icon_btn.set_tooltip_text(
                tr(self._lang(), 'update_icon_tooltip', version=version)
            )
            self.update_icon_btn.show()
        else:
            self.update_icon_btn.hide()

    def _on_update_icon_clicked(self, _btn: Gtk.Button) -> None:
        if self._available_update_ver and self._available_update_url and self.on_open_update:
            self.hide_popup()
            self.on_open_update(
                self._available_update_ver,
                self._available_update_url,
                self._available_update_notes,
            )

    def _on_settings_clicked(self, _btn: Gtk.Button) -> None:
        self._opened_at = time.monotonic()
        self.show_settings(animate=True)

    def _on_schedule_clicked(self, _btn: Gtk.Button) -> None:
        self.hide_popup()
        self.on_open_schedule()

    def update_hero(
        self,
        active: Optional[ActivePrayer],
        entries: List[PrayerEntry],
        now: datetime.datetime,
        day_data: Optional[Dict[str, str]] = None,
    ) -> None:
        if entries:
            self._last_entries = list(entries)
        if day_data is not None:
            self._last_day_data = day_data
        effective_day = day_data if day_data is not None else self._last_day_data
        if not active:
            return
        lang = self._lang()
        is_iqama = active.phase == 'IQAMA'

        frame_ctx = self.hero_frame.get_style_context()
        pill_ctx = self.hero_pill.get_style_context()
        badge_ctx = self.hero_badge.get_style_context()
        cd_ctx = self.hero_countdown.get_style_context()
        prog_ctx = self.hero_progress.get_style_context()
        emblem_ctx = self.emblem_box.get_style_context()

        if is_iqama:
            for ctx in (frame_ctx, pill_ctx, badge_ctx, cd_ctx, prog_ctx, emblem_ctx):
                ctx.add_class('iqama-mode')
            self.hero_badge.set_text(tr(lang, 'iqama_countdown_label'))
            self.hero_caption.set_text(tr(lang, 'iqama_remaining_for', prayer=active.prayer.name))
            diff = (active.prayer.iqama_dt - now).total_seconds()
        else:
            for ctx in (frame_ctx, pill_ctx, badge_ctx, cd_ctx, prog_ctx, emblem_ctx):
                ctx.remove_class('iqama-mode')
            self.hero_badge.set_text(tr(lang, 'next_prayer_label'))
            self.hero_caption.set_text(tr(lang, 'time_remaining_until', prayer=active.prayer.name))
            diff = (active.prayer.adhan_dt - now).total_seconds()

        if is_iqama != self._is_red_icon:
            self._is_red_icon = is_iqama
            pixbuf = self._emblem_red if is_iqama else self._emblem_green
            if pixbuf:
                self.header_icon.set_from_pixbuf(pixbuf)
            clock_pb = self._clock_red if is_iqama else self._clock_green
            if clock_pb:
                self.hero_clock_img.set_from_pixbuf(clock_pb)

        self.hero_name.set_text(active.prayer.name)
        self.hero_countdown.set_text(format_countdown(diff))
        self.hero_progress.set_fraction(calculate_progress(active, entries, now))

        if effective_day:
            self.sunrise_time_lbl.set_text(effective_day.get('Chourouq', '--:--'))
            self.sunset_time_lbl.set_text(effective_day.get('Maghrib', '--:--'))

        self.sky_canvas.update_scene(
            now=now,
            day_data=effective_day,
            is_iqama=is_iqama,
            rtl=is_rtl(lang),
        )

        # Refresh prayer table automatically if active prayer or passed checkmarks changed
        if effective_day:
            table_sig = self._compute_table_signature(effective_day, active, entries, now, lang)
            if table_sig != self._last_table_state:
                self._rebuild_table(effective_day, active, entries, now, lang)

    def _compute_table_signature(
        self,
        day_data: Dict[str, str],
        active: Optional[ActivePrayer],
        entries: List[PrayerEntry],
        now: datetime.datetime,
        lang: str,
    ) -> tuple:
        active_key = active.prayer.key if active else None
        phase = active.phase if active else None
        passed = tuple(
            e.key for e in entries if e.iqama_dt <= now
        )
        delays = tuple(sorted(self.config_service.config.iqama_delays.items()))
        return (
            lang,
            now.weekday() == 4,
            active_key,
            phase,
            passed,
            delays,
            tuple(day_data.get(k) for k in DISPLAY_ORDER),
        )

    def _rebuild_table(
        self,
        day_data: Optional[Dict[str, str]],
        active: Optional[ActivePrayer],
        entries: List[PrayerEntry],
        now: datetime.datetime,
        lang: str,
    ) -> None:
        for child in self.table_box.get_children():
            self.table_box.remove(child)

        if not day_data:
            self._last_table_state = None
            lbl = Gtk.Label(label=tr(lang, 'loading_schedule'))
            lbl.get_style_context().add_class('salat-hint')
            self.table_box.pack_start(lbl, False, False, 12)
            self.table_box.show_all()
            return

        self._last_table_state = self._compute_table_signature(day_data, active, entries, now, lang)
        active_key = active.prayer.key if active else None
        is_iqama = bool(active and active.phase == 'IQAMA')
        is_friday = now.weekday() == 4
        delays = self.config_service.config.iqama_delays
        entry_by_key = {e.key: e for e in entries}

        ltr_times = []
        for key in DISPLAY_ORDER:
            time_str = day_data.get(key, '--:--')
            entry = entry_by_key.get(key)
            is_active = key == active_key
            is_sunrise = key == 'Chourouq'
            is_passed = bool(entry and entry.iqama_dt <= now)

            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            row_ctx = row.get_style_context()
            row_ctx.add_class('salat-row')
            if is_active:
                row_ctx.add_class('salat-row-active')
                if is_iqama:
                    row_ctx.add_class('iqama-mode')
            elif is_sunrise:
                row_ctx.add_class('salat-row-sunrise')
            elif is_passed:
                row_ctx.add_class('salat-row-past')

            icon_pb = load_prayer_icon(
                key,
                size=19,
                active=is_active,
                passed=(is_passed and not is_active),
                iqama=is_iqama,
            )
            if icon_pb:
                icon_img = Gtk.Image.new_from_pixbuf(icon_pb)
                icon_img.set_valign(Gtk.Align.CENTER)
                row.pack_start(icon_img, False, False, 0)

            name_group = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
            display_name = prayer_name(key, lang=lang, is_friday=is_friday)
            name_lbl = Gtk.Label(label=display_name, xalign=0)
            name_lbl.get_style_context().add_class('salat-row-name')
            name_group.pack_start(name_lbl, False, False, 0)

            if is_passed and not is_sunrise:
                chk_lbl = Gtk.Label(label='✓', xalign=0)
                chk_lbl.get_style_context().add_class('salat-row-check')
                name_group.pack_start(chk_lbl, False, False, 0)

            row.pack_start(name_group, True, True, 0)

            time_lbl = Gtk.Label(label=time_str, xalign=1)
            time_lbl.get_style_context().add_class('salat-row-time')
            ltr_times.append(time_lbl)
            row.pack_end(time_lbl, False, False, 0)

            if key in DEFAULT_IQAMA_DELAYS:
                delay_min = delays.get(key, DEFAULT_IQAMA_DELAYS[key])
                iq_lbl = Gtk.Label(label=tr(lang, 'iqama_pill', minutes=delay_min), xalign=1)
                iq_lbl.get_style_context().add_class('salat-iqama-pill')
                row.pack_end(iq_lbl, False, False, 4)

            self.table_box.pack_start(row, False, False, 0)

        apply_rtl_layout(self.table_box, is_rtl(lang), ltr_widgets=ltr_times)
        self.table_box.show_all()

    def update_content(
        self,
        day_data: Optional[Dict[str, str]],
        active: Optional[ActivePrayer],
        entries: List[PrayerEntry],
        now: datetime.datetime,
    ) -> None:
        self._last_day_data = day_data
        self._last_entries = list(entries)
        lang = self._lang()
        self.apply_language(lang)
        self._update_pin_button()
        self.sub_lbl.set_text(format_short_date(now, lang))
        self.hijri_lbl.set_text(format_hijri_date(now, lang, day_data))
        self._rebuild_table(day_data, active, entries, now, lang)
        self.update_hero(active, entries, now, day_data=day_data)

    def position_near(self, anchor_window: Gtk.Window) -> None:
        self._anchor_window = anchor_window
        mw, mh = self.get_size()
        tx, ty = self._compute_target_position(anchor_window, max(mw, self._current_width), mh)
        self.move(tx, ty)

    def toggle_near(
        self,
        anchor_window: Gtk.Window,
        day_data: Optional[Dict[str, str]],
        active: Optional[ActivePrayer],
        entries: List[PrayerEntry],
    ) -> None:
        self._anchor_window = anchor_window
        if self.get_visible():
            self.hide_popup()
            return
        self.show_schedule(animate=False)
        self.update_content(day_data, active, entries, datetime.datetime.now())
        self._opened_at = time.monotonic()
        self.show_all()
        _, mh = self.get_size()
        tx, ty = self._compute_target_position(anchor_window, self.SCHEDULE_WIDTH, mh)
        self._animate_island_open(tx, ty)
        self.present()

    def open_settings_near(
        self,
        anchor_window: Gtk.Window,
        day_data: Optional[Dict[str, str]],
        active: Optional[ActivePrayer],
        entries: List[PrayerEntry],
    ) -> None:
        """Open the Dynamic Island directly into the inline Settings view."""
        self._anchor_window = anchor_window
        self.update_content(day_data, active, entries, datetime.datetime.now())
        self._opened_at = time.monotonic()
        if self.get_visible():
            self.show_settings(animate=True)
            self.present()
            return
        self.show_settings(animate=False)
        self.show_all()
        _, mh = self.get_size()
        tx, ty = self._compute_target_position(anchor_window, self.SETTINGS_WIDTH, mh)
        self._animate_island_open(tx, ty)
        self.present()
