"""Embedded Dynamic Island Settings panel displayed inside the popup window."""

import os
from typing import Callable, Dict, List, Optional

import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gio, GLib, Gtk

from salat_widget import __version__
from salat_widget.constants import DEFAULT_IQAMA_DELAYS, PRAYER_ORDER, RELOAD_ICON_PATH
from salat_widget.i18n import is_rtl, normalize_lang, prayer_name, tr
from salat_widget.services.audio_service import AudioService
from salat_widget.services.config_service import ConfigService
from salat_widget.services.update_service import UpdateService, forced_updates_enabled
from salat_widget.ui.styles import (
    apply_rtl_layout,
    load_external_link_icon,
    load_mosque_icon,
    load_tinted_svg_icon,
)

REPO_GITHUB_URL = 'https://github.com/ael-biss/salat-desktop-widget'


class SettingsPanel(Gtk.Box):
    """Tabbed iOS/Dynamic-Island style settings view embedded inside PopupWindow."""

    TAB_KEYS = ('general', 'iqama', 'alerts', 'about')

    def __init__(
        self,
        parent_window: Gtk.Window,
        config_service: ConfigService,
        audio_service: AudioService,
        update_service: UpdateService,
        on_close: Callable[[], None],
        on_reset_position: Callable[[], None],
        on_refresh_schedule: Callable[[], None],
        on_top_bar_mode_changed: Optional[Callable[[bool], None]] = None,
        on_top_bar_preset: Optional[Callable[[str], None]] = None,
        on_reload_app: Optional[Callable[[], None]] = None,
        on_quit_app: Optional[Callable[[], None]] = None,
        on_update_required: Optional[Callable[[str, str, str], None]] = None,
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.parent_window = parent_window
        self.config_service = config_service
        self.audio_service = audio_service
        self.update_service = update_service
        self.on_close = on_close
        self.on_reset_position = on_reset_position
        self.on_refresh_schedule = on_refresh_schedule
        self.on_top_bar_mode_changed = on_top_bar_mode_changed
        self.on_top_bar_preset = on_top_bar_preset
        self.on_reload_app = on_reload_app
        self.on_quit_app = on_quit_app
        self.on_update_required = on_update_required

        self._draft_audio_path: str = ''
        self._draft_language: str = self.config_service.config.language
        self._active_preset: str = 'right'
        self._modal_child_open: bool = False
        self._pending_update_url: Optional[str] = None
        self._pending_update_ver: Optional[str] = None
        self._active_tab: str = 'general'
        self._spin_buttons: Dict[str, Gtk.SpinButton] = {}
        self._iqama_name_labels: Dict[str, Gtk.Label] = {}
        self._min_unit_labels: List[Gtk.Label] = []
        self._preset_buttons: Dict[str, Gtk.Button] = {}
        self._lang_buttons: Dict[str, Gtk.Button] = {}
        self._tab_buttons: Dict[str, Gtk.Button] = {}

        # Header
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=11)
        header.get_style_context().add_class('salat-settings-header')

        badge = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        badge.get_style_context().add_class('salat-settings-badge')
        badge.set_valign(Gtk.Align.CENTER)
        icon_pb = load_mosque_icon(20, red=False)
        if icon_pb:
            badge.pack_start(Gtk.Image.new_from_pixbuf(icon_pb), True, True, 0)
        header.pack_start(badge, False, False, 0)

        hcol = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        hcol.set_valign(Gtk.Align.CENTER)
        self.header_title_lbl = Gtk.Label(xalign=0)
        self.header_title_lbl.get_style_context().add_class('salat-title')
        self.header_sub_lbl = Gtk.Label(xalign=0)
        self.header_sub_lbl.get_style_context().add_class('salat-subtitle')
        hcol.pack_start(self.header_title_lbl, False, False, 0)
        hcol.pack_start(self.header_sub_lbl, False, False, 0)
        header.pack_start(hcol, True, True, 0)

        self.back_btn = Gtk.Button(label='←')
        self.back_btn.get_style_context().add_class('salat-back-btn')
        self.back_btn.set_valign(Gtk.Align.CENTER)
        self.back_btn.connect('clicked', lambda *_: self.cancel_and_close())
        header.pack_end(self.back_btn, False, False, 0)
        self.pack_start(header, False, False, 0)

        # Underline Tab Bar (General | Iqama | Alerts | About)
        tab_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        tab_bar.set_homogeneous(True)
        tab_bar.get_style_context().add_class('salat-tab-bar')
        for key in self.TAB_KEYS:
            btn = Gtk.Button()
            btn.get_style_context().add_class('salat-tab-btn')
            btn.connect('clicked', self._on_tab_clicked, key)
            self._tab_buttons[key] = btn
            tab_bar.pack_start(btn, True, True, 0)
        self.pack_start(tab_bar, False, False, 0)

        # Scrollable Tab Body Stack
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_propagate_natural_height(False)
        scroll.set_min_content_height(404)
        scroll.set_max_content_height(404)

        self.tab_stack = Gtk.Stack()
        self.tab_stack.set_homogeneous(False)
        self.tab_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        self.tab_stack.set_transition_duration(170)

        self.tab_stack.add_named(self._build_general_tab(), 'general')
        self.tab_stack.add_named(self._build_iqama_tab(), 'iqama')
        self.tab_stack.add_named(self._build_alerts_tab(), 'alerts')
        self.tab_stack.add_named(self._build_about_tab(), 'about')
        self.tab_stack.show_all()

        scroll.add(self.tab_stack)
        self.pack_start(scroll, True, True, 0)

        # Sticky Footer (Cancel / Save pills)
        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        footer.get_style_context().add_class('salat-settings-footer')

        self.cancel_btn = Gtk.Button()
        self.cancel_btn.get_style_context().add_class('salat-pill-cancel')
        self.cancel_btn.connect('clicked', lambda *_: self.cancel_and_close())

        self.save_btn = Gtk.Button()
        self.save_btn.get_style_context().add_class('salat-pill-save')
        self.save_btn.connect('clicked', self._on_save_clicked)

        footer.pack_end(self.save_btn, False, False, 0)
        footer.pack_end(self.cancel_btn, False, False, 0)
        self.pack_start(footer, False, False, 0)

        self._select_tab('general', animate=False)
        self.apply_language(self.config_service.config.language)

    @property
    def is_modal_open(self) -> bool:
        return self._modal_child_open

    def _lang(self) -> str:
        return normalize_lang(self._draft_language)

    def _wrap_tab_page(self, *cards: Gtk.Widget) -> Gtk.Widget:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        page.get_style_context().add_class('salat-settings-body')
        for card in cards:
            page.pack_start(card, False, False, 0)
        return page

    def _build_general_tab(self) -> Gtk.Widget:
        # 1. Prayer Schedule Card (high-contrast Sync pill + inset reset row)
        sched_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=11)
        sched_card.get_style_context().add_class('salat-island-card')

        sched_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.sched_sec_title = Gtk.Label(xalign=0)
        self.sched_sec_title.get_style_context().add_class('salat-island-sec-title')
        self.sched_status_lbl = Gtk.Label(xalign=1)
        self.sched_status_lbl.get_style_context().add_class('salat-island-status')
        self.sched_status_lbl.get_style_context().add_class('salat-island-status-ok')
        sched_top.pack_start(self.sched_sec_title, True, True, 0)
        sched_top.pack_end(self.sched_status_lbl, False, False, 0)
        sched_card.pack_start(sched_top, False, False, 0)

        self.refresh_sched_btn = Gtk.Button()
        self.refresh_sched_btn.get_style_context().add_class('salat-pill-cta')
        refresh_inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        refresh_inner.set_halign(Gtk.Align.CENTER)
        reload_dark = load_tinted_svg_icon(RELOAD_ICON_PATH, 14, stroke_color='#090b0f')
        if reload_dark:
            refresh_inner.pack_start(Gtk.Image.new_from_pixbuf(reload_dark), False, False, 0)
        self.refresh_sched_lbl = Gtk.Label()
        refresh_inner.pack_start(self.refresh_sched_lbl, False, False, 0)
        self.refresh_sched_btn.add(refresh_inner)
        self.refresh_sched_btn.connect('clicked', lambda *_: self.on_refresh_schedule())
        sched_card.pack_start(self.refresh_sched_btn, False, False, 0)

        self.reset_pos_btn = Gtk.Button()
        self.reset_pos_btn.get_style_context().add_class('salat-inset-row-btn')
        reset_inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.reset_pos_lbl = Gtk.Label(xalign=0)
        self.reset_pos_chev = Gtk.Label(label='›', xalign=1)
        self.reset_pos_chev.get_style_context().add_class('salat-inset-chevron')
        reset_inner.pack_start(self.reset_pos_lbl, True, True, 0)
        reset_inner.pack_end(self.reset_pos_chev, False, False, 0)
        self.reset_pos_btn.add(reset_inner)
        self.reset_pos_btn.connect('clicked', lambda *_: self.on_reset_position())
        sched_card.pack_start(self.reset_pos_btn, False, False, 0)

        # 2. Language Card (iOS Segmented Pill Control)
        lang_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        lang_card.get_style_context().add_class('salat-island-card')

        self.lang_sec_title = Gtk.Label(xalign=0)
        self.lang_sec_title.get_style_context().add_class('salat-island-sec-title')
        lang_card.pack_start(self.lang_sec_title, False, False, 0)

        lang_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.lang_field_lbl = Gtk.Label(xalign=0)
        self.lang_field_lbl.get_style_context().add_class('salat-field-label')

        self.lang_seg_track = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        self.lang_seg_track.get_style_context().add_class('salat-seg-track')
        self.lang_seg_track.set_direction(Gtk.TextDirection.LTR)
        for code, text in (('en', 'English'), ('ar', 'العربية')):
            btn = Gtk.Button(label=text)
            btn.get_style_context().add_class('salat-seg-btn')
            btn.connect('clicked', self._on_language_selected, code)
            self._lang_buttons[code] = btn
            self.lang_seg_track.pack_start(btn, False, False, 0)

        lang_row.pack_start(self.lang_field_lbl, True, True, 0)
        lang_row.pack_end(self.lang_seg_track, False, False, 0)
        lang_card.pack_start(lang_row, False, False, 0)

        # 3. Top Bar & Display Card
        topbar_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=11)
        topbar_card.get_style_context().add_class('salat-island-card')

        self.topbar_sec_title = Gtk.Label(xalign=0)
        self.topbar_sec_title.get_style_context().add_class('salat-island-sec-title')
        topbar_card.pack_start(self.topbar_sec_title, False, False, 0)

        tb_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.topbar_mode_lbl = Gtk.Label(xalign=0)
        self.topbar_mode_lbl.get_style_context().add_class('salat-field-label')
        self.top_bar_switch = Gtk.Switch()
        self.top_bar_switch.connect('notify::active', lambda sw, *_: self.preset_track.set_sensitive(sw.get_active()))
        tb_row.pack_start(self.topbar_mode_lbl, True, True, 0)
        tb_row.pack_end(self.top_bar_switch, False, False, 0)
        topbar_card.pack_start(tb_row, False, False, 0)

        pin_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.pin_pos_lbl = Gtk.Label(xalign=0)
        self.pin_pos_lbl.get_style_context().add_class('salat-field-label')
        self.pin_switch = Gtk.Switch()
        pin_row.pack_start(self.pin_pos_lbl, True, True, 0)
        pin_row.pack_end(self.pin_switch, False, False, 0)
        topbar_card.pack_start(pin_row, False, False, 0)

        anim_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.anim_lbl = Gtk.Label(xalign=0)
        self.anim_lbl.get_style_context().add_class('salat-field-label')
        self.anim_switch = Gtk.Switch()
        anim_row.pack_start(self.anim_lbl, True, True, 0)
        anim_row.pack_end(self.anim_switch, False, False, 0)
        topbar_card.pack_start(anim_row, False, False, 0)

        self.preset_track = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        self.preset_track.get_style_context().add_class('salat-seg-track')
        self.preset_track.set_homogeneous(True)
        self.preset_track.set_direction(Gtk.TextDirection.LTR)
        for preset_key in ('left', 'right', 'far_right'):
            btn = Gtk.Button()
            btn.get_style_context().add_class('salat-seg-btn')
            btn.connect('clicked', self._on_preset_clicked, preset_key)
            self._preset_buttons[preset_key] = btn
            self.preset_track.pack_start(btn, True, True, 0)
        topbar_card.pack_start(self.preset_track, False, False, 2)

        return self._wrap_tab_page(sched_card, lang_card, topbar_card)

    def _build_iqama_tab(self) -> Gtk.Widget:
        iqama_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
        iqama_card.get_style_context().add_class('salat-island-card')

        title_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.iqama_sec_title = Gtk.Label(xalign=0)
        self.iqama_sec_title.get_style_context().add_class('salat-island-sec-title')
        self.reset_iqama_btn = Gtk.Button()
        self.reset_iqama_btn.get_style_context().add_class('salat-pill-btn')
        self.reset_iqama_btn.connect('clicked', self._on_reset_iqama)
        title_row.pack_start(self.iqama_sec_title, True, True, 0)
        title_row.pack_end(self.reset_iqama_btn, False, False, 0)
        iqama_card.pack_start(title_row, False, False, 0)

        for key in PRAYER_ORDER:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            name_lbl = Gtk.Label(xalign=0)
            name_lbl.get_style_context().add_class('salat-field-label')
            self._iqama_name_labels[key] = name_lbl

            adj = Gtk.Adjustment(value=DEFAULT_IQAMA_DELAYS[key], lower=1, upper=120, step_increment=1, page_increment=5)
            spin = Gtk.SpinButton(adjustment=adj, numeric=True)
            spin.set_width_chars(3)
            self._spin_buttons[key] = spin

            unit_lbl = Gtk.Label(xalign=0)
            unit_lbl.get_style_context().add_class('salat-hint')
            self._min_unit_labels.append(unit_lbl)

            row.pack_start(name_lbl, True, True, 0)
            row.pack_end(unit_lbl, False, False, 2)
            row.pack_end(spin, False, False, 4)
            iqama_card.pack_start(row, False, False, 0)

        # Jumu'ah card
        jumaa_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        jumaa_card.get_style_context().add_class('salat-island-card')

        self.jumaa_sec_title = Gtk.Label(xalign=0)
        self.jumaa_sec_title.get_style_context().add_class('salat-island-sec-title')
        jumaa_card.pack_start(self.jumaa_sec_title, False, False, 0)

        toggle_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.jumaa_toggle_lbl = Gtk.Label(xalign=0)
        self.jumaa_toggle_lbl.get_style_context().add_class('salat-field-label')
        self.jumaa_switch = Gtk.Switch()
        self.jumaa_switch.connect('notify::active', lambda sw, *_: self.jumaa_spin.set_sensitive(sw.get_active()))
        toggle_row.pack_start(self.jumaa_toggle_lbl, True, True, 0)
        toggle_row.pack_end(self.jumaa_switch, False, False, 0)
        jumaa_card.pack_start(toggle_row, False, False, 0)

        min_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.jumaa_min_lbl = Gtk.Label(xalign=0)
        self.jumaa_min_lbl.get_style_context().add_class('salat-hint')
        adj = Gtk.Adjustment(value=60, lower=5, upper=240, step_increment=5, page_increment=15)
        self.jumaa_spin = Gtk.SpinButton(adjustment=adj, numeric=True)
        self.jumaa_spin.set_width_chars(3)
        unit_lbl = Gtk.Label(xalign=0)
        unit_lbl.get_style_context().add_class('salat-hint')
        self._min_unit_labels.append(unit_lbl)
        min_row.pack_start(self.jumaa_min_lbl, True, True, 0)
        min_row.pack_end(unit_lbl, False, False, 2)
        min_row.pack_end(self.jumaa_spin, False, False, 4)
        jumaa_card.pack_start(min_row, False, False, 0)

        return self._wrap_tab_page(iqama_card, jumaa_card)

    def _build_alerts_tab(self) -> Gtk.Widget:
        audio_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        audio_card.get_style_context().add_class('salat-island-card')

        self.audio_sec_title = Gtk.Label(xalign=0)
        self.audio_sec_title.get_style_context().add_class('salat-island-sec-title')
        audio_card.pack_start(self.audio_sec_title, False, False, 0)

        notif_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.notif_lbl = Gtk.Label(xalign=0)
        self.notif_lbl.get_style_context().add_class('salat-field-label')
        self.notif_switch = Gtk.Switch()
        notif_row.pack_start(self.notif_lbl, True, True, 0)
        notif_row.pack_end(self.notif_switch, False, False, 0)
        audio_card.pack_start(notif_row, False, False, 0)

        audio_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.audio_lbl = Gtk.Label(xalign=0)
        self.audio_lbl.get_style_context().add_class('salat-field-label')
        self.audio_switch = Gtk.Switch()
        audio_row.pack_start(self.audio_lbl, True, True, 0)
        audio_row.pack_end(self.audio_switch, False, False, 0)
        audio_card.pack_start(audio_row, False, False, 0)

        self.audio_file_lbl = Gtk.Label(xalign=0)
        self.audio_file_lbl.get_style_context().add_class('salat-hint')
        audio_card.pack_start(self.audio_file_lbl, False, False, 0)

        self.audio_path_lbl = Gtk.Label(xalign=0)
        self.audio_path_lbl.set_ellipsize(3)
        self.audio_path_lbl.get_style_context().add_class('salat-field-label')
        audio_card.pack_start(self.audio_path_lbl, False, False, 0)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.choose_audio_btn = Gtk.Button()
        self.choose_audio_btn.get_style_context().add_class('salat-pill-btn')
        self.choose_audio_btn.connect('clicked', self._on_choose_audio)

        self.clear_audio_btn = Gtk.Button()
        self.clear_audio_btn.get_style_context().add_class('salat-pill-btn')
        self.clear_audio_btn.connect('clicked', self._on_clear_audio)

        self.test_audio_btn = Gtk.Button()
        self.test_audio_btn.get_style_context().add_class('salat-pill-save')
        self.test_audio_btn.connect('clicked', self._on_test_audio)

        btn_row.pack_start(self.choose_audio_btn, True, True, 0)
        btn_row.pack_start(self.clear_audio_btn, True, True, 0)
        btn_row.pack_start(self.test_audio_btn, True, True, 0)
        audio_card.pack_start(btn_row, False, False, 2)

        # Auto-lock card
        lock_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        lock_card.get_style_context().add_class('salat-island-card')

        self.lock_sec_title = Gtk.Label(xalign=0)
        self.lock_sec_title.get_style_context().add_class('salat-island-sec-title')
        lock_card.pack_start(self.lock_sec_title, False, False, 0)

        lock_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.lock_toggle_lbl = Gtk.Label(xalign=0)
        self.lock_toggle_lbl.get_style_context().add_class('salat-field-label')
        self.lock_switch = Gtk.Switch()
        lock_row.pack_start(self.lock_toggle_lbl, True, True, 0)
        lock_row.pack_end(self.lock_switch, False, False, 0)
        lock_card.pack_start(lock_row, False, False, 0)

        self.lock_cmd_lbl = Gtk.Label(xalign=0)
        self.lock_cmd_lbl.get_style_context().add_class('salat-hint')
        lock_card.pack_start(self.lock_cmd_lbl, False, False, 0)

        self.lock_entry = Gtk.Entry()
        self.lock_entry.set_direction(Gtk.TextDirection.LTR)
        self.lock_entry.set_placeholder_text('ft_lock')
        lock_card.pack_start(self.lock_entry, False, False, 0)

        # Adkar reminders card
        adkar_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        adkar_card.get_style_context().add_class('salat-island-card')

        self.adkar_sec_title = Gtk.Label(xalign=0)
        self.adkar_sec_title.get_style_context().add_class('salat-island-sec-title')
        adkar_card.pack_start(self.adkar_sec_title, False, False, 0)

        adkar_toggle_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.adkar_toggle_lbl = Gtk.Label(xalign=0)
        self.adkar_toggle_lbl.get_style_context().add_class('salat-field-label')
        self.adkar_reminder_switch = Gtk.Switch()
        self.adkar_reminder_switch.connect(
            'notify::active',
            lambda sw, *_: (
                self.morning_adkar_spin.set_sensitive(sw.get_active()),
                self.evening_adkar_spin.set_sensitive(sw.get_active()),
            ),
        )
        adkar_toggle_row.pack_start(self.adkar_toggle_lbl, True, True, 0)
        adkar_toggle_row.pack_end(self.adkar_reminder_switch, False, False, 0)
        adkar_card.pack_start(adkar_toggle_row, False, False, 0)

        m_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.morning_adkar_lbl = Gtk.Label(xalign=0)
        self.morning_adkar_lbl.get_style_context().add_class('salat-hint')
        self.morning_adkar_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=30, lower=0, upper=180, step_increment=5, page_increment=15),
            numeric=True,
        )
        self.morning_adkar_spin.set_width_chars(3)
        m_unit = Gtk.Label(xalign=0)
        m_unit.get_style_context().add_class('salat-hint')
        self._min_unit_labels.append(m_unit)
        m_row.pack_start(self.morning_adkar_lbl, True, True, 0)
        m_row.pack_end(m_unit, False, False, 2)
        m_row.pack_end(self.morning_adkar_spin, False, False, 4)
        adkar_card.pack_start(m_row, False, False, 0)

        e_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.evening_adkar_lbl = Gtk.Label(xalign=0)
        self.evening_adkar_lbl.get_style_context().add_class('salat-hint')
        self.evening_adkar_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=30, lower=0, upper=180, step_increment=5, page_increment=15),
            numeric=True,
        )
        self.evening_adkar_spin.set_width_chars(3)
        e_unit = Gtk.Label(xalign=0)
        e_unit.get_style_context().add_class('salat-hint')
        self._min_unit_labels.append(e_unit)
        e_row.pack_start(self.evening_adkar_lbl, True, True, 0)
        e_row.pack_end(e_unit, False, False, 2)
        e_row.pack_end(self.evening_adkar_spin, False, False, 4)
        adkar_card.pack_start(e_row, False, False, 0)

        return self._wrap_tab_page(audio_card, adkar_card, lock_card)

    def _build_about_tab(self) -> Gtk.Widget:
        upd_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        upd_card.get_style_context().add_class('salat-island-card')

        self.upd_sec_title = Gtk.Label(xalign=0)
        self.upd_sec_title.get_style_context().add_class('salat-island-sec-title')
        upd_card.pack_start(self.upd_sec_title, False, False, 0)

        upd_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.update_status_lbl = Gtk.Label(xalign=0)
        self.update_status_lbl.set_ellipsize(3)
        self.update_status_lbl.get_style_context().add_class('salat-field-label')
        self.update_btn = Gtk.Button()
        self.update_btn.get_style_context().add_class('salat-pill-btn')
        self.update_btn.connect('clicked', self._on_update_clicked)
        upd_row.pack_start(self.update_status_lbl, True, True, 0)
        upd_row.pack_end(self.update_btn, False, False, 0)
        upd_card.pack_start(upd_row, False, False, 0)

        # Creator card
        creator_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        creator_card.get_style_context().add_class('salat-island-card')

        self.creator_sec_title = Gtk.Label(xalign=0)
        self.creator_sec_title.get_style_context().add_class('salat-island-sec-title')
        creator_card.pack_start(self.creator_sec_title, False, False, 0)

        creator_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        avatar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        avatar.get_style_context().add_class('salat-creator-avatar')
        avatar.set_valign(Gtk.Align.CENTER)
        init_lbl = Gtk.Label(label='AB')
        init_lbl.get_style_context().add_class('salat-creator-initials')
        avatar.pack_start(init_lbl, True, True, 0)
        creator_row.pack_start(avatar, False, False, 0)

        creator_info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        creator_info.set_valign(Gtk.Align.CENTER)
        name_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        name_lbl = Gtk.Label(label='Abderrahman', xalign=0)
        name_lbl.get_style_context().add_class('salat-field-label')
        self.creator_badge_lbl = Gtk.Label(xalign=0)
        self.creator_badge_lbl.get_style_context().add_class('salat-creator-badge')
        name_row.pack_start(name_lbl, False, False, 0)
        name_row.pack_start(self.creator_badge_lbl, False, False, 0)
        handle_lbl = Gtk.Label(label='@ael-biss · salat-desktop-widget', xalign=0)
        handle_lbl.set_direction(Gtk.TextDirection.LTR)
        handle_lbl.get_style_context().add_class('salat-hint')
        creator_info.pack_start(name_row, False, False, 0)
        creator_info.pack_start(handle_lbl, False, False, 0)
        creator_row.pack_start(creator_info, True, True, 0)

        self.github_btn = Gtk.Button()
        self.github_btn.get_style_context().add_class('salat-pill-btn')
        self.github_btn.set_valign(Gtk.Align.CENTER)
        gh_inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        ext_pb = load_external_link_icon(12, color='#c9d6ea')
        if ext_pb:
            gh_inner.pack_start(Gtk.Image.new_from_pixbuf(ext_pb), False, False, 0)
        self.github_lbl = Gtk.Label(label='GitHub')
        gh_inner.pack_start(self.github_lbl, False, False, 0)
        self.github_btn.add(gh_inner)
        self.github_btn.connect('clicked', self._on_open_github)
        creator_row.pack_end(self.github_btn, False, False, 0)
        creator_card.pack_start(creator_row, False, False, 0)

        # App controls card
        ctrl_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        ctrl_card.get_style_context().add_class('salat-island-card')

        self.ctrl_sec_title = Gtk.Label(xalign=0)
        self.ctrl_sec_title.get_style_context().add_class('salat-island-sec-title')
        ctrl_card.pack_start(self.ctrl_sec_title, False, False, 0)

        ctrl_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        ctrl_row.set_homogeneous(True)
        self.reload_app_btn = Gtk.Button()
        self.reload_app_btn.get_style_context().add_class('salat-pill-btn')
        self.reload_app_btn.connect('clicked', self._on_reload_clicked)

        self.quit_app_btn = Gtk.Button()
        self.quit_app_btn.get_style_context().add_class('salat-pill-btn-danger')
        self.quit_app_btn.connect('clicked', self._on_quit_clicked)

        ctrl_row.pack_start(self.reload_app_btn, True, True, 0)
        ctrl_row.pack_start(self.quit_app_btn, True, True, 0)
        ctrl_card.pack_start(ctrl_row, False, False, 0)

        return self._wrap_tab_page(upd_card, creator_card, ctrl_card)

    def _on_tab_clicked(self, _btn: Gtk.Button, key: str) -> None:
        self._select_tab(key, animate=True)

    def _select_tab(self, key: str, animate: bool = True) -> None:
        self._active_tab = key
        for tab_key, btn in self._tab_buttons.items():
            ctx = btn.get_style_context()
            if tab_key == key:
                ctx.add_class('salat-tab-btn-active')
            else:
                ctx.remove_class('salat-tab-btn-active')
        if animate:
            self.tab_stack.set_visible_child_name(key)
        else:
            prev = self.tab_stack.get_transition_type()
            self.tab_stack.set_transition_type(Gtk.StackTransitionType.NONE)
            self.tab_stack.set_visible_child_name(key)
            self.tab_stack.set_transition_type(prev)

    def _on_language_selected(self, _btn: Gtk.Button, code: str) -> None:
        self._draft_language = normalize_lang(code)
        self._update_language_buttons(self._draft_language)
        self.apply_language(self._draft_language)

    def _update_language_buttons(self, active_lang: str) -> None:
        norm = normalize_lang(active_lang)
        for code, btn in self._lang_buttons.items():
            ctx = btn.get_style_context()
            if code == norm:
                ctx.add_class('salat-seg-btn-active')
            else:
                ctx.remove_class('salat-seg-btn-active')

    def _on_preset_clicked(self, _btn: Gtk.Button, preset: str) -> None:
        self._active_preset = preset
        self._update_preset_buttons(preset)
        if self.on_top_bar_preset:
            self.on_top_bar_preset(preset)

    def _update_preset_buttons(self, active_preset: str) -> None:
        for key, btn in self._preset_buttons.items():
            ctx = btn.get_style_context()
            if key == active_preset:
                ctx.add_class('salat-seg-btn-active')
            else:
                ctx.remove_class('salat-seg-btn-active')

    def sync_from_config(self) -> None:
        cfg = self.config_service.config
        self._draft_language = normalize_lang(cfg.language)
        self.top_bar_switch.set_active(cfg.top_bar_mode)
        self.pin_switch.set_active(cfg.position_locked)
        self.anim_switch.set_active(cfg.animations_enabled)
        self.preset_track.set_sensitive(cfg.top_bar_mode)
        self._update_preset_buttons(self._active_preset)
        for key, spin in self._spin_buttons.items():
            spin.set_value(cfg.iqama_delays.get(key, DEFAULT_IQAMA_DELAYS[key]))
        self.notif_switch.set_active(cfg.notifications_enabled)
        self.jumaa_switch.set_active(cfg.friday_reminder_enabled)
        self.jumaa_spin.set_value(cfg.friday_reminder_minutes)
        self.jumaa_spin.set_sensitive(cfg.friday_reminder_enabled)
        self.audio_switch.set_active(cfg.audio_enabled)
        self.adkar_reminder_switch.set_active(cfg.adkar_reminder_enabled)
        self.morning_adkar_spin.set_value(cfg.morning_adkar_offset_minutes)
        self.evening_adkar_spin.set_value(cfg.evening_adkar_offset_minutes)
        self.morning_adkar_spin.set_sensitive(cfg.adkar_reminder_enabled)
        self.evening_adkar_spin.set_sensitive(cfg.adkar_reminder_enabled)
        self.lock_switch.set_active(cfg.lock_enabled)
        self.lock_entry.set_text(cfg.custom_lock_command or 'ft_lock')
        self._draft_audio_path = cfg.adhan_audio_path or ''
        self.apply_language(self._draft_language)

    def apply_language(self, lang: str) -> None:
        norm = normalize_lang(lang)
        rtl = is_rtl(norm)
        ltr_keep = [
            self.lang_seg_track,
            self.preset_track,
            self.lock_entry,
            self.jumaa_spin,
            self.morning_adkar_spin,
            self.evening_adkar_spin,
            *self._spin_buttons.values(),
        ]
        apply_rtl_layout(self, rtl, ltr_widgets=ltr_keep)
        city = tr(norm, 'city_name')

        self.header_title_lbl.set_text(tr(norm, 'widget_settings'))
        self.header_sub_lbl.set_text(tr(norm, 'settings_island_subtitle', city=city))
        self.back_btn.set_label('→' if rtl else '←')
        self.back_btn.set_tooltip_text(tr(norm, 'back'))

        self._tab_buttons['general'].set_label(tr(norm, 'tab_general'))
        self._tab_buttons['iqama'].set_label(tr(norm, 'tab_iqama'))
        self._tab_buttons['alerts'].set_label(tr(norm, 'tab_alerts'))
        self._tab_buttons['about'].set_label(tr(norm, 'tab_about'))

        self.sched_sec_title.set_text(tr(norm, 'sec_schedule'))
        self.sched_status_lbl.set_text(f"● {tr(norm, 'status_synced')}")
        self.refresh_sched_lbl.set_text(tr(norm, 'refresh_schedule'))
        self.reset_pos_lbl.set_text(tr(norm, 'reset_position'))
        self.reset_pos_chev.set_text('‹' if rtl else '›')

        self.lang_sec_title.set_text(tr(norm, 'sec_language'))
        self.lang_field_lbl.set_text(tr(norm, 'language_label'))
        self._update_language_buttons(norm)

        self.topbar_sec_title.set_text(tr(norm, 'sec_top_bar'))
        self.topbar_mode_lbl.set_text(tr(norm, 'dock_top_bar'))
        self.pin_pos_lbl.set_text(tr(norm, 'pin_position_toggle'))
        self.anim_lbl.set_text(tr(norm, 'animations_toggle'))
        self._preset_buttons['left'].set_label(tr(norm, 'preset_left_short'))
        self._preset_buttons['right'].set_label(tr(norm, 'preset_right_short'))
        self._preset_buttons['far_right'].set_label(tr(norm, 'preset_far_right_short'))

        self.iqama_sec_title.set_text(tr(norm, 'sec_iqama'))
        self.reset_iqama_btn.set_label(tr(norm, 'reset_defaults'))
        for key, lbl in self._iqama_name_labels.items():
            lbl.set_text(prayer_name(key, lang=norm, is_friday=False))
        min_text = tr(norm, 'min_short')
        for lbl in self._min_unit_labels:
            lbl.set_text(min_text)

        self.jumaa_sec_title.set_text(tr(norm, 'sec_jumaa'))
        self.jumaa_toggle_lbl.set_text(tr(norm, 'jumaa_toggle'))
        self.jumaa_min_lbl.set_text(tr(norm, 'minutes_before_adhan'))

        self.audio_sec_title.set_text(tr(norm, 'sec_audio'))
        self.notif_lbl.set_text(tr(norm, 'desktop_notifications'))
        self.audio_lbl.set_text(tr(norm, 'play_adhan_audio'))
        self.audio_file_lbl.set_text(tr(norm, 'custom_adhan_file'))
        self.choose_audio_btn.set_label(tr(norm, 'choose_file'))
        self.clear_audio_btn.set_label(tr(norm, 'use_default'))
        self.test_audio_btn.set_label(
            tr(norm, 'stop_audio') if self.audio_service.is_playing else tr(norm, 'test_audio')
        )
        self._update_audio_label()

        self.lock_sec_title.set_text(tr(norm, 'sec_lock'))
        self.lock_toggle_lbl.set_text(tr(norm, 'lock_toggle'))
        self.lock_cmd_lbl.set_text(tr(norm, 'lock_command'))

        self.adkar_sec_title.set_text(tr(norm, 'sec_adkar_reminders'))
        self.adkar_toggle_lbl.set_text(tr(norm, 'adkar_reminder_toggle'))
        self.morning_adkar_lbl.set_text(tr(norm, 'morning_adkar_offset_lbl'))
        self.evening_adkar_lbl.set_text(tr(norm, 'evening_adkar_offset_lbl'))

        self.upd_sec_title.set_text(tr(norm, 'sec_updates'))
        self.creator_sec_title.set_text(tr(norm, 'sec_creator'))
        self.creator_badge_lbl.set_text(tr(norm, 'creator_badge'))
        self.github_lbl.set_text(tr(norm, 'github'))
        self.ctrl_sec_title.set_text(tr(norm, 'sec_app_controls'))
        self.reload_app_btn.set_label(tr(norm, 'reload_app'))
        self.quit_app_btn.set_label(tr(norm, 'quit_app'))

        if self._pending_update_ver:
            self.update_status_lbl.set_text(tr(norm, 'update_available_lbl', version=self._pending_update_ver))
            self.update_btn.set_label(tr(norm, 'install_version', version=self._pending_update_ver))
        else:
            self.update_status_lbl.set_text(tr(norm, 'version_label', version=__version__))
            self.update_btn.set_label(tr(norm, 'check_updates'))

        self.cancel_btn.set_label(tr(norm, 'cancel'))
        self.save_btn.set_label(tr(norm, 'save'))

    def _update_audio_label(self) -> None:
        custom = self._draft_audio_path.strip()
        if custom:
            self.audio_path_lbl.set_text(os.path.basename(custom))
            self.audio_path_lbl.set_tooltip_text(custom)
        else:
            self.audio_path_lbl.set_text(tr(self._lang(), 'default_audio_label'))
            self.audio_path_lbl.set_tooltip_text('')

    def _on_reset_iqama(self, _btn: Gtk.Button) -> None:
        for key, spin in self._spin_buttons.items():
            spin.set_value(DEFAULT_IQAMA_DELAYS[key])

    def _on_choose_audio(self, _btn: Gtk.Button) -> None:
        lang = self._lang()
        dialog = Gtk.FileChooserDialog(
            title=tr(lang, 'select_audio_title'),
            parent=self.parent_window,
            action=Gtk.FileChooserAction.OPEN,
        )
        dialog.add_buttons(
            Gtk.STOCK_CANCEL,
            Gtk.ResponseType.CANCEL,
            Gtk.STOCK_OPEN,
            Gtk.ResponseType.OK,
        )
        audio_filter = Gtk.FileFilter()
        audio_filter.set_name(tr(lang, 'audio_filter_name'))
        for pattern in ('*.mp3', '*.wav', '*.ogg', '*.flac', '*.m4a', '*.aac'):
            audio_filter.add_pattern(pattern)
        dialog.add_filter(audio_filter)

        self._modal_child_open = True
        try:
            if dialog.run() == Gtk.ResponseType.OK:
                self._draft_audio_path = dialog.get_filename() or ''
                self._update_audio_label()
        finally:
            dialog.destroy()
            self._modal_child_open = False

    def _on_clear_audio(self, _btn: Gtk.Button) -> None:
        self._draft_audio_path = ''
        self._update_audio_label()

    def _on_test_audio(self, _btn: Gtk.Button) -> None:
        lang = self._lang()
        if self.audio_service.is_playing:
            self.audio_service.stop()
            self.test_audio_btn.set_label(tr(lang, 'test_audio'))
        else:
            ok = self.audio_service.play(self._draft_audio_path)
            if ok:
                self.test_audio_btn.set_label(tr(lang, 'stop_audio'))

    def _on_update_clicked(self, _btn: Gtk.Button) -> None:
        lang = self._lang()
        if self._pending_update_url:
            self.update_btn.set_sensitive(False)
            self.update_status_lbl.set_text(tr(lang, 'downloading_update'))
            self.update_service.download_and_apply_async(
                self._pending_update_url,
                lambda ok, msg: GLib.idle_add(self._on_update_applied, ok, msg),
            )
            return

        self.update_btn.set_sensitive(False)
        self.update_status_lbl.set_text(tr(lang, 'checking_updates'))
        self.update_service.check_async(
            lambda ver, url, err: GLib.idle_add(self._on_update_checked, ver, url, err)
        )

    def _on_update_checked(self, version, url, error) -> bool:
        lang = self._lang()
        self.update_btn.set_sensitive(True)
        if error:
            self.update_status_lbl.set_text(f'v{__version__} • {error}')
        elif version and url:
            if hasattr(self.parent_window, 'set_available_update'):
                self.parent_window.set_available_update(version, url, self.update_service.last_release_notes)
            if self.on_update_required and forced_updates_enabled():
                self.parent_window.hide()
                self.on_update_required(version, url, self.update_service.last_release_notes)
                return False
            self._pending_update_url = url
            self._pending_update_ver = version
            self.update_status_lbl.set_text(tr(lang, 'update_available_lbl', version=version))
            self.update_btn.set_label(tr(lang, 'install_version', version=version))
            self.update_btn.get_style_context().add_class('salat-pill-save')
        else:
            self.update_status_lbl.set_text(tr(lang, 'up_to_date', version=__version__))
        return False

    def _on_update_applied(self, ok: bool, msg: str) -> bool:
        lang = self._lang()
        if ok:
            self.update_status_lbl.set_text(tr(lang, 'updated_restarting'))
            GLib.timeout_add(400, self.update_service.restart_installed)
        else:
            self.update_btn.set_sensitive(True)
            self.update_status_lbl.set_text(tr(lang, 'update_failed', msg=msg))
        return False

    def _on_open_github(self, _btn: Gtk.Button) -> None:
        try:
            Gio.AppInfo.launch_default_for_uri(REPO_GITHUB_URL, None)
        except Exception:
            pass

    def _on_reload_clicked(self, _btn: Gtk.Button) -> None:
        self.audio_service.stop()
        self.parent_window.hide()
        if self.on_reload_app:
            self.on_reload_app()

    def _on_quit_clicked(self, _btn: Gtk.Button) -> None:
        self.audio_service.stop()
        self.parent_window.hide()
        if self.on_quit_app:
            self.on_quit_app()
        else:
            Gtk.main_quit()

    def _on_save_clicked(self, _btn: Gtk.Button) -> None:
        cfg = self.config_service.config
        prev_top_bar_mode = cfg.top_bar_mode

        for key, spin in self._spin_buttons.items():
            cfg.iqama_delays[key] = int(spin.get_value())

        cfg.language = self._draft_language
        cfg.top_bar_mode = self.top_bar_switch.get_active()
        cfg.position_locked = self.pin_switch.get_active()
        cfg.animations_enabled = self.anim_switch.get_active()
        cfg.notifications_enabled = self.notif_switch.get_active()
        cfg.friday_reminder_enabled = self.jumaa_switch.get_active()
        cfg.friday_reminder_minutes = int(self.jumaa_spin.get_value())
        cfg.audio_enabled = self.audio_switch.get_active()
        cfg.adhan_audio_path = self._draft_audio_path
        cfg.adkar_reminder_enabled = self.adkar_reminder_switch.get_active()
        cfg.morning_adkar_offset_minutes = int(self.morning_adkar_spin.get_value())
        cfg.evening_adkar_offset_minutes = int(self.evening_adkar_spin.get_value())
        cfg.lock_enabled = self.lock_switch.get_active()
        cfg.custom_lock_command = self.lock_entry.get_text().strip() or 'ft_lock'

        self.audio_service.stop()
        self.test_audio_btn.set_label(tr(cfg.language, 'test_audio'))

        if cfg.top_bar_mode != prev_top_bar_mode and self.on_top_bar_mode_changed:
            self.config_service.save(notify=False)
            self.parent_window.hide()
            GLib.idle_add(self.on_top_bar_mode_changed, cfg.top_bar_mode)
        else:
            self.config_service.save(notify=True)
            self.on_close()

    def stop_audio_and_reset(self) -> None:
        self.audio_service.stop()
        self._draft_language = normalize_lang(self.config_service.config.language)
        self.test_audio_btn.set_label(tr(self._draft_language, 'test_audio'))

    def cancel_and_close(self) -> None:
        self.stop_audio_and_reset()
        self.on_close()
