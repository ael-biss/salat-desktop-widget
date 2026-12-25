"""Arabic-only Morning & Evening Adkar book panel matching the 3D Neo-Glass mockup."""

import datetime
from typing import Dict, List, Optional, Tuple

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
from gi.repository import Gdk, GLib, Gtk

from salat_widget.core.adkar_data import get_adkar_items
from salat_widget.core.adkar_logic import default_adkar_session
from salat_widget.models import PrayerEntry
from salat_widget.services.adkar_service import AdkarService
from salat_widget.ui.adkar_book import AdkarBookCanvas, BookPageData
from salat_widget.ui.styles import load_flame_icon, load_moon_icon, load_sun_icon


def _force_rtl_tree(root: Gtk.Widget, ltr_widgets=()) -> None:
    """Force RTL direction on the Adkar subtree without mutating global default direction."""
    ltr_set = set(ltr_widgets)

    def _walk(widget: Gtk.Widget) -> None:
        if widget in ltr_set:
            widget.set_direction(Gtk.TextDirection.LTR)
            return
        widget.set_direction(Gtk.TextDirection.RTL)
        if isinstance(widget, Gtk.Label) and widget.get_line_wrap():
            widget.set_justify(Gtk.Justification.RIGHT)
        if isinstance(widget, Gtk.Container):
            for child in widget.get_children():
                _walk(child)

    _walk(root)


class AdkarPanel(Gtk.Box):
    """Arabic-only 3D illuminated book view for Morning & Evening Adkar."""

    def __init__(self, adkar_service: AdkarService) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.get_style_context().add_class('salat-adkar-page')
        self.adkar_service = adkar_service

        self._session: str = default_adkar_session([], datetime.datetime.now())
        self._index: int = self.adkar_service.get_index(self._session)
        self._show_completion_page: bool = self.adkar_service.is_session_completed(self._session)
        self._fadl_open: bool = False
        self._auto_flip_source_id: Optional[int] = None
        self._day_badges: List[tuple] = []
        self._session_buttons: Dict[str, Tuple[Gtk.Button, Gtk.Label]] = {}

        seg_track = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=3)
        seg_track.get_style_context().add_class('salat-adkar-seg-track')
        seg_track.set_homogeneous(True)

        sun_pb = load_sun_icon(14, color='#eab85c')
        moon_pb = load_moon_icon(14, color='#e2e8f0')
        for key, label, pb in (
            ('morning', 'أذكار الصباح', sun_pb),
            ('evening', 'أذكار المساء', moon_pb),
        ):
            btn = Gtk.Button()
            btn.get_style_context().add_class('salat-adkar-seg-btn')
            inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            inner.set_halign(Gtk.Align.CENTER)
            if pb:
                inner.pack_start(Gtk.Image.new_from_pixbuf(pb), False, False, 0)
            lbl = Gtk.Label(label=label)
            inner.pack_start(lbl, False, False, 0)
            btn.add(inner)
            btn.connect('clicked', self._on_session_clicked, key)
            self._session_buttons[key] = (btn, lbl)
            seg_track.pack_start(btn, True, True, 0)
        self.pack_start(seg_track, False, False, 0)

        track_card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        track_card.get_style_context().add_class('salat-adkar-track-card')

        streak_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        streak_box.set_valign(Gtk.Align.CENTER)
        flame_pb = load_flame_icon(15, color='#eab85c')
        if flame_pb:
            streak_box.pack_start(Gtk.Image.new_from_pixbuf(flame_pb), False, False, 0)
        self.streak_lbl = Gtk.Label(label='ابدأ سلسلتك اليوم', xalign=0)
        self.streak_lbl.get_style_context().add_class('salat-adkar-streak')
        streak_box.set_tooltip_text('السلسلة المتواصلة: إتمام أذكار الصباح والمساء معاً كل يوم')
        streak_box.pack_start(self.streak_lbl, False, False, 0)
        track_card.pack_start(streak_box, True, True, 0)

        strip_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        strip_box.set_valign(Gtk.Align.CENTER)
        for _ in range(7):
            circle = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            circle.get_style_context().add_class('salat-adkar-day-circle')
            circle.set_valign(Gtk.Align.CENTER)
            wd_lbl = Gtk.Label(label='ن')
            wd_lbl.get_style_context().add_class('salat-adkar-day-wd')
            wd_lbl.set_valign(Gtk.Align.CENTER)
            wd_lbl.set_halign(Gtk.Align.CENTER)
            circle.pack_start(wd_lbl, True, True, 0)
            self._day_badges.append((circle, wd_lbl))
            strip_box.pack_start(circle, False, False, 0)
        track_card.pack_end(strip_box, False, False, 0)
        self.pack_start(track_card, False, False, 0)

        self.book_canvas = AdkarBookCanvas(
            on_page_tap=self._on_increment,
            on_decrement=self._on_decrement,
            on_reset=self._on_reset_current,
            on_flip_request=self._on_flip_direction,
            on_toggle_fadl=self._toggle_fadl,
            height=396,
        )
        self.pack_start(self.book_canvas, True, True, 0)

        self.fadl_revealer = Gtk.Revealer()
        self.fadl_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
        self.fadl_revealer.set_transition_duration(180)
        fadl_card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        fadl_card.get_style_context().add_class('salat-adkar-fadl-bar')
        self.fadl_lbl = Gtk.Label(xalign=0)
        self.fadl_lbl.set_line_wrap(True)
        self.fadl_lbl.get_style_context().add_class('salat-adkar-fadl-lbl')
        fadl_card.pack_start(self.fadl_lbl, True, True, 0)
        self.fadl_revealer.add(fadl_card)
        self.pack_start(self.fadl_revealer, False, False, 0)

        self.connect('destroy', self._on_destroy)
        _force_rtl_tree(self)
        self.refresh_view(animate=False)

    def set_animations_enabled(self, enabled: bool) -> None:
        self.book_canvas.set_animations_enabled(enabled)
        self.fadl_revealer.set_transition_duration(180 if enabled else 0)

    def _cancel_auto_flip(self) -> None:
        if self._auto_flip_source_id is not None:
            GLib.source_remove(self._auto_flip_source_id)
            self._auto_flip_source_id = None

    def _on_destroy(self, *_args) -> None:
        self._cancel_auto_flip()

    def _toggle_fadl(self) -> None:
        self._fadl_open = not self._fadl_open
        self.fadl_revealer.set_reveal_child(self._fadl_open)
        self.book_canvas.set_fadl_open(self._fadl_open)

    def _on_session_clicked(self, _btn: Gtk.Button, session: str) -> None:
        if session == self._session and not self._show_completion_page:
            return
        self._cancel_auto_flip()
        self._session = session
        self._index = self.adkar_service.get_index(session)
        self._show_completion_page = self.adkar_service.is_session_completed(session)
        self.refresh_view(animate=True, direction=1)

    def open_session_for_now(self, entries: List[PrayerEntry]) -> None:
        """Auto-select Morning or Evening based on current prayer schedule when opening."""
        self._cancel_auto_flip()
        now = datetime.datetime.now()
        self._session = default_adkar_session(entries, now)
        self._index = self.adkar_service.get_index(self._session, now.date())
        self._show_completion_page = self.adkar_service.is_session_completed(self._session, now.date())
        self.refresh_view(animate=False)

    def _compute_segment_states(self, items, idx: int, today: datetime.date) -> Tuple[str, ...]:
        """Build a 5-segment windowed progress state tuple for the top story bar."""
        total = len(items)
        if total <= 5:
            win_start, win_end = 0, total
        else:
            win_start = max(0, min(idx - 2, total - 5))
            win_end = win_start + 5
        states: List[str] = []
        for i in range(win_start, win_end):
            if i == idx and not self._show_completion_page:
                states.append('current')
            elif self.adkar_service.get_count(self._session, items[i].id, today) >= items[i].count:
                states.append('done')
            else:
                states.append('pending')
        return tuple(states)

    def _build_page_data(self, today: datetime.date) -> BookPageData:
        items = get_adkar_items(self._session)
        total = len(items)
        session_label = 'أذكار الصباح' if self._session == 'morning' else 'أذكار المساء'
        idx = max(0, min(self._index, total - 1))
        seg_states = self._compute_segment_states(items, idx, today)
        if self._show_completion_page:
            return BookPageData(
                title=session_label,
                text='',
                fadl='',
                count=1,
                target=1,
                page_num=total,
                total_pages=total,
                is_completion=True,
                session_label=session_label,
                session=self._session,
                segment_states=tuple('done' for _ in seg_states),
            )
        item = items[idx]
        cur_count = self.adkar_service.get_count(self._session, item.id, today)
        return BookPageData(
            title=item.title,
            text=item.text,
            fadl=item.fadl,
            count=cur_count,
            target=item.count,
            page_num=idx + 1,
            total_pages=total,
            is_completion=False,
            session_label=session_label,
            session=self._session,
            segment_states=seg_states,
        )

    def refresh_view(self, animate: bool = False, direction: int = 1) -> None:
        today = datetime.date.today()
        items = get_adkar_items(self._session)
        total = len(items)
        self._index = max(0, min(self._index, total - 1))

        for key, base_label in (('morning', 'أذكار الصباح'), ('evening', 'أذكار المساء')):
            btn, lbl = self._session_buttons[key]
            done, tot = self.adkar_service.get_session_progress(key, today)
            if done >= tot:
                lbl.set_text(f'{base_label} ✓')
            elif done > 0:
                lbl.set_text(f'{base_label} ({done}/{tot})')
            else:
                lbl.set_text(base_label)
            ctx = btn.get_style_context()
            for cls_name in ('salat-adkar-seg-active', 'salat-adkar-seg-active-morning'):
                ctx.remove_class(cls_name)
            if key == self._session:
                ctx.add_class('salat-adkar-seg-active-morning' if key == 'morning' else 'salat-adkar-seg-active')

        streak = self.adkar_service.get_streak(today)
        if streak > 0:
            unit = 'يوم' if streak == 1 or streak > 10 else 'أيام'
            self.streak_lbl.set_text(f'سلسلة {streak} {unit}')
        else:
            self.streak_lbl.set_text('ابدأ سلسلتك اليوم')

        summary = self.adkar_service.get_seven_day_summary(today)
        for (circle, wd_lbl), day_info in zip(self._day_badges, summary):
            wd_lbl.set_text(day_info['weekday_ar'])
            cctx = circle.get_style_context()
            for cls_name in ('salat-adkar-day-today', 'salat-adkar-day-full', 'salat-adkar-day-partial'):
                cctx.remove_class(cls_name)
            if day_info['status'] == 'full':
                cctx.add_class('salat-adkar-day-full')
            elif day_info['status'] == 'partial':
                cctx.add_class('salat-adkar-day-partial')
            if day_info['is_today'] and day_info['status'] != 'full':
                cctx.add_class('salat-adkar-day-today')

            m_mark = '✓' if day_info['morning_done'] else '—'
            e_mark = '✓' if day_info['evening_done'] else '—'
            circle.set_tooltip_text(
                f"{day_info['weekday_full_ar']} ({day_info['date'].isoformat()})\n"
                f"الصباح: {m_mark}  |  المساء: {e_mark}"
            )

        page_data = self._build_page_data(today)
        self.book_canvas.set_page(page_data, animate=animate, direction=direction)
        if page_data.fadl and not page_data.is_completion:
            self.fadl_lbl.set_text(page_data.fadl)
            self.fadl_revealer.set_reveal_child(self._fadl_open)
        else:
            self.fadl_revealer.set_reveal_child(False)

    def _on_increment(self) -> None:
        if self._show_completion_page:
            return
        self._cancel_auto_flip()
        items = get_adkar_items(self._session)
        item = items[self._index]
        _new_val, just_done, session_done = self.adkar_service.increment(self._session, item.id)
        self.refresh_view(animate=False)

        if just_done:
            self.book_canvas.trigger_completion_glow()
            if self._index < len(items) - 1 or session_done:
                target_index = self._index
                target_session = self._session

                def _auto_advance() -> bool:
                    self._auto_flip_source_id = None
                    if self._session != target_session or self._index != target_index:
                        return False
                    if self._index < len(items) - 1:
                        self._index += 1
                        self.adkar_service.set_index(self._session, self._index)
                        self.refresh_view(animate=True, direction=1)
                    elif self.adkar_service.is_session_completed(self._session):
                        self._show_completion_page = True
                        self.refresh_view(animate=True, direction=1)
                    return False

                self._auto_flip_source_id = GLib.timeout_add(280, _auto_advance)

    def _on_decrement(self) -> None:
        if self._show_completion_page:
            return
        self._cancel_auto_flip()
        items = get_adkar_items(self._session)
        item = items[self._index]
        self.adkar_service.decrement(self._session, item.id)
        self.refresh_view(animate=False)

    def _on_reset_current(self) -> None:
        self._cancel_auto_flip()
        if self._show_completion_page:
            self.adkar_service.reset_session(self._session)
            self._index = 0
            self._show_completion_page = False
            self.refresh_view(animate=True, direction=-1)
            return
        items = get_adkar_items(self._session)
        item = items[self._index]
        self.adkar_service.reset_dhikr(self._session, item.id)
        self.refresh_view(animate=False)

    def _go_next(self) -> None:
        self._cancel_auto_flip()
        items = get_adkar_items(self._session)
        if self._show_completion_page:
            return
        if self._index < len(items) - 1:
            self._index += 1
            self.adkar_service.set_index(self._session, self._index)
            self.refresh_view(animate=True, direction=1)
        elif self.adkar_service.is_session_completed(self._session):
            self._show_completion_page = True
            self.refresh_view(animate=True, direction=1)

    def _go_prev(self) -> None:
        self._cancel_auto_flip()
        if self._show_completion_page:
            self._show_completion_page = False
            self.refresh_view(animate=True, direction=-1)
            return
        if self._index > 0:
            self._index -= 1
            self.adkar_service.set_index(self._session, self._index)
            self.refresh_view(animate=True, direction=-1)

    def _on_flip_direction(self, direction: int) -> None:
        if direction > 0:
            self._go_next()
        elif direction < 0:
            self._go_prev()

    def handle_key_press(self, keyval: int) -> bool:
        """Handle keyboard shortcuts while reading Adkar."""
        if keyval in (Gdk.KEY_space, Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_plus, Gdk.KEY_equal, Gdk.KEY_KP_Add):
            self._on_increment()
            return True
        if keyval in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract, Gdk.KEY_BackSpace):
            self._on_decrement()
            return True
        if keyval == Gdk.KEY_Left:
            self._go_next()
            return True
        if keyval == Gdk.KEY_Right:
            self._go_prev()
            return True
        if keyval in (Gdk.KEY_r, Gdk.KEY_R):
            self._on_reset_current()
            return True
        return False
