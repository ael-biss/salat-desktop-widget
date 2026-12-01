"""Mandatory, undismissable update window for Salat Desktop Widget."""

from typing import Callable, Optional

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GLib, Gtk

from salat_widget import __version__
from salat_widget.i18n import is_rtl, normalize_lang, tr
from salat_widget.services.config_service import ConfigService
from salat_widget.services.update_service import UpdateService
from salat_widget.ui.styles import apply_rtl_layout, load_mosque_icon


class UpdateWindow(Gtk.Window):
    def __init__(
        self,
        config_service: ConfigService,
        update_service: UpdateService,
        on_restart_after_update: Callable[[], None],
        on_quit_app: Callable[[], None],
        simulate: bool = False,
    ) -> None:
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.config_service = config_service
        self.update_service = update_service
        self.on_restart_after_update = on_restart_after_update
        self.on_quit_app = on_quit_app
        self.simulate = simulate

        self._remote_version: str = ''
        self._download_url: str = ''
        self._notes: str = ''
        self._downloading: bool = False
        self._failed: bool = False
        self._pulse_source_id: Optional[int] = None

        self.set_default_size(430, -1)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_keep_above(True)
        self.set_deletable(False)
        self.stick()
        self.get_style_context().add_class('salat-settings-window')

        self.connect('delete-event', lambda *_: True)
        self.connect('key-press-event', self._on_key_press)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        root.set_border_width(20)
        self.add(root)

        # Header
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        pixbuf = load_mosque_icon(28, red=True)
        if pixbuf:
            header.pack_start(Gtk.Image.new_from_pixbuf(pixbuf), False, False, 0)

        title_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.title_lbl = Gtk.Label(xalign=0)
        self.title_lbl.get_style_context().add_class('salat-title')
        self.ver_lbl = Gtk.Label(xalign=0)
        self.ver_lbl.set_direction(Gtk.TextDirection.LTR)
        self.ver_lbl.get_style_context().add_class('salat-subtitle')
        title_col.pack_start(self.title_lbl, False, False, 0)
        title_col.pack_start(self.ver_lbl, False, False, 0)
        header.pack_start(title_col, True, True, 0)
        root.pack_start(header, False, False, 0)

        # Message section
        msg_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        msg_box.get_style_context().add_class('salat-section')
        self.body_lbl = Gtk.Label(xalign=0)
        self.body_lbl.set_line_wrap(True)
        self.body_lbl.set_max_width_chars(44)
        self.body_lbl.get_style_context().add_class('salat-field-label')
        self.hint_lbl = Gtk.Label(xalign=0)
        self.hint_lbl.set_line_wrap(True)
        self.hint_lbl.set_max_width_chars(46)
        self.hint_lbl.get_style_context().add_class('salat-hint')
        msg_box.pack_start(self.body_lbl, False, False, 0)
        msg_box.pack_start(self.hint_lbl, False, False, 0)
        root.pack_start(msg_box, False, False, 0)

        # Release notes section
        self.notes_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.notes_box.get_style_context().add_class('salat-section')
        self.notes_title_lbl = Gtk.Label(xalign=0)
        self.notes_title_lbl.get_style_context().add_class('salat-section-title')
        self.notes_box.pack_start(self.notes_title_lbl, False, False, 0)

        notes_scroll = Gtk.ScrolledWindow()
        notes_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        notes_scroll.set_min_content_height(70)
        notes_scroll.set_max_content_height(140)
        self.notes_lbl = Gtk.Label(xalign=0, yalign=0)
        self.notes_lbl.set_line_wrap(True)
        self.notes_lbl.set_max_width_chars(46)
        self.notes_lbl.get_style_context().add_class('salat-hint')
        notes_scroll.add(self.notes_lbl)
        self.notes_box.pack_start(notes_scroll, True, True, 0)
        root.pack_start(self.notes_box, False, False, 0)

        # Status & progress
        self.status_lbl = Gtk.Label(xalign=0)
        self.status_lbl.set_line_wrap(True)
        self.status_lbl.set_max_width_chars(46)
        self.status_lbl.get_style_context().add_class('salat-hint')
        root.pack_start(self.status_lbl, False, False, 0)

        self.progress_bar = Gtk.ProgressBar()
        self.progress_bar.get_style_context().add_class('salat-progress')
        root.pack_start(self.progress_bar, False, False, 0)

        # Footer actions
        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        footer.set_homogeneous(True)

        self.quit_btn = Gtk.Button()
        self.quit_btn.get_style_context().add_class('salat-btn')
        self.quit_btn.get_style_context().add_class('salat-btn-danger')
        self.quit_btn.connect('clicked', lambda *_: self.on_quit_app())

        self.update_btn = Gtk.Button()
        self.update_btn.get_style_context().add_class('salat-btn-primary')
        self.update_btn.connect('clicked', self._on_update_clicked)

        footer.pack_start(self.quit_btn, True, True, 0)
        footer.pack_start(self.update_btn, True, True, 0)
        root.pack_start(footer, False, False, 0)

        self.apply_language(self._lang())

    def _lang(self) -> str:
        return normalize_lang(self.config_service.config.language)

    def _on_key_press(self, _widget, event) -> bool:
        return event.keyval == Gdk.KEY_Escape

    def _stop_pulse(self) -> None:
        if self._pulse_source_id is not None:
            GLib.source_remove(self._pulse_source_id)
            self._pulse_source_id = None

    def _pulse_progress(self) -> bool:
        if not self._downloading:
            self._pulse_source_id = None
            return False
        self.progress_bar.pulse()
        return True

    def apply_language(self, lang: str) -> None:
        norm = normalize_lang(lang)
        apply_rtl_layout(self, is_rtl(norm), ltr_widgets=(self.ver_lbl,))
        title = tr(norm, 'update_required_title')
        self.set_title(title)
        self.title_lbl.set_text(title)
        if self._remote_version:
            self.ver_lbl.set_text(
                tr(norm, 'update_required_subtitle', current=__version__, version=self._remote_version)
            )
        self.body_lbl.set_text(tr(norm, 'update_required_body'))
        self.hint_lbl.set_text(tr(norm, 'update_ready_hint'))
        self.notes_title_lbl.set_text(tr(norm, 'update_whats_new'))
        self.quit_btn.set_label(tr(norm, 'quit_app'))
        if self._downloading:
            self.update_btn.set_label(tr(norm, 'downloading_update'))
        elif self._failed:
            self.update_btn.set_label(tr(norm, 'retry_update'))
        else:
            self.update_btn.set_label(tr(norm, 'update_now'))

    def show_forced_update(self, remote_version: str, download_url: str, notes: str = '') -> None:
        self._remote_version = remote_version
        self._download_url = download_url
        self._notes = (notes or '').strip()
        self._failed = False
        self.notes_lbl.set_text(self._notes)
        if not self._downloading:
            self.status_lbl.set_text('')
            self.update_btn.set_sensitive(True)
            self.quit_btn.set_sensitive(True)
        self.apply_language(self._lang())
        self.show_all()
        if not self._notes:
            self.notes_box.hide()
        if not self._downloading:
            self.progress_bar.hide()
            self.status_lbl.hide()
        self.present()

    def present_forced(self) -> None:
        if not (self._remote_version and self._download_url):
            return
        self.show()
        self.set_keep_above(True)
        self.present()

    def cleanup(self) -> None:
        self._stop_pulse()
        self.destroy()

    def _on_update_clicked(self, _btn: Gtk.Button) -> None:
        if self._downloading:
            return
        lang = self._lang()
        self._downloading = True
        self._failed = False
        self.update_btn.set_sensitive(False)
        self.update_btn.set_label(tr(lang, 'downloading_update'))
        self.status_lbl.set_text(tr(lang, 'downloading_update'))
        self.status_lbl.show()
        self.progress_bar.set_fraction(0.0)
        self.progress_bar.show()
        self._stop_pulse()
        self._pulse_source_id = GLib.timeout_add(100, self._pulse_progress)

        if self.simulate:
            GLib.timeout_add(1200, self._on_sim_complete)
            return

        self.update_service.download_and_apply_async(
            self._download_url,
            lambda ok, msg: GLib.idle_add(self._on_update_applied, ok, msg),
        )

    def _on_sim_complete(self) -> bool:
        self._downloading = False
        self._stop_pulse()
        lang = self._lang()
        self.progress_bar.set_fraction(1.0)
        self.status_lbl.set_text(tr(lang, 'update_sim_complete'))
        self.update_btn.set_label(tr(lang, 'update_now'))
        self.update_btn.set_sensitive(True)
        return False

    def _on_update_applied(self, ok: bool, msg: str) -> bool:
        self._downloading = False
        self._stop_pulse()
        lang = self._lang()
        if ok:
            self.progress_bar.set_fraction(1.0)
            self.status_lbl.set_text(tr(lang, 'updated_restarting'))
            self.quit_btn.set_sensitive(False)
            GLib.timeout_add(400, self._trigger_restart)
        else:
            self._failed = True
            self.progress_bar.hide()
            self.status_lbl.set_text(tr(lang, 'update_failed', msg=msg))
            self.update_btn.set_label(tr(lang, 'retry_update'))
            self.update_btn.set_sensitive(True)
        return False

    def _trigger_restart(self) -> bool:
        self.on_restart_after_update()
        return False
