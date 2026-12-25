"""3D Dark Illuminated Book Cairo canvas with Amiri calligraphy, 3D rotateY hinged page turn, and 3D Tasbih orb."""

from __future__ import annotations

from dataclasses import dataclass
import math
import time
from typing import Callable, Optional, Tuple

try:
    import cairo
except ImportError:  # pragma: no cover
    cairo = None

try:
    import gi
    gi.require_version('Gtk', '3.0')
    gi.require_version('Gdk', '3.0')
    gi.require_version('Pango', '1.0')
    gi.require_version('PangoCairo', '1.0')
    from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo
except (ImportError, ValueError):  # pragma: no cover
    gi = None
    Gdk = None
    GLib = None
    Gtk = None
    Pango = None
    PangoCairo = None


@dataclass(frozen=True)
class BookPageData:
    title: str
    text: str
    fadl: str
    count: int
    target: int
    page_num: int
    total_pages: int
    is_completion: bool = False
    session_label: str = ''
    session: str = 'evening'  # 'morning' (warm dawn) or 'evening' (deep night indigo)
    segment_states: Tuple[str, ...] = ()  # ('done' | 'current' | 'pending') for top bar


def _rounded_rect(cr, x: float, y: float, w: float, h: float, r: float) -> None:
    r = max(0.0, min(r, min(w, h) / 2.0))
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


def _create_arabic_layout(cr, text: str, font_size: float, width_px: int, bold: bool = False):
    layout = PangoCairo.create_layout(cr)
    weight = 'Bold ' if bold else ''
    desc_str = f'Amiri, Noto Naskh Arabic, DejaVu Sans {weight}{font_size:.1f}'
    desc = Pango.FontDescription.from_string(desc_str)
    layout.set_font_description(desc)
    layout.set_width(max(30, int(width_px)) * Pango.SCALE)
    layout.set_wrap(Pango.WrapMode.WORD_CHAR)
    layout.set_alignment(Pango.Alignment.CENTER)
    layout.set_auto_dir(True)
    layout.set_text(text, -1)
    return layout


def _repeat_label(target: int) -> str:
    if target == 1:
        return 'مرة واحدة'
    if 2 <= target <= 10:
        return f'{target} مرات'
    return f'{target} مرة'


def _draw_eight_pointed_star(cr, cx: float, cy: float, radius: float, r: float, g: float, b: float, alpha: float) -> None:
    cr.save()
    cr.translate(cx, cy)
    cr.set_source_rgba(r, g, b, alpha)
    for angle in (0.0, math.pi / 4.0):
        cr.save()
        cr.rotate(angle)
        side = radius * 1.42
        cr.rectangle(-side / 2.0, -side / 2.0, side, side)
        cr.fill()
        cr.restore()
    cr.restore()


def _draw_crescent_emblem(cr, cx: float, cy: float, radius: float) -> None:
    cr.save()
    glow = cairo.RadialGradient(cx, cy, 2, cx, cy, radius * 2.4)
    glow.add_color_stop_rgba(0.0, 0.20, 0.83, 0.60, 0.30)
    glow.add_color_stop_rgba(0.5, 0.83, 0.66, 0.33, 0.16)
    glow.add_color_stop_rgba(1.0, 0.83, 0.66, 0.33, 0.0)
    cr.set_source(glow)
    cr.arc(cx, cy, radius * 2.4, 0, math.tau)
    cr.fill()

    cr.set_source_rgba(0.92, 0.76, 0.40, 0.96)
    cr.arc(cx, cy, radius, 0, math.tau)
    cr.fill()

    cr.set_source_rgba(0.055, 0.082, 0.153, 1.0)
    cr.arc(cx - radius * 0.34, cy - radius * 0.12, radius * 0.82, 0, math.tau)
    cr.fill()

    sx, sy = cx - radius * 0.55, cy - radius * 0.35
    cr.set_source_rgba(0.20, 0.83, 0.60, 0.96)
    cr.arc(sx, sy, 2.8, 0, math.tau)
    cr.fill()
    cr.restore()


def _layout_metrics(px: float, py: float, pw: float, ph: float) -> dict:
    """Compute coordinates for the fixed outer frame, flipping inner page sheet, and fixed dock."""
    sheet_x = px + 12.0
    sheet_y = py + 22.0
    sheet_w = max(40.0, pw - 24.0)
    sheet_h = max(80.0, ph - 118.0)

    dock_cy = py + ph - 48.0
    cx = px + pw * 0.5
    orb_r = 35.0
    btn_r = 18.5
    return {
        'sheet': (sheet_x, sheet_y, sheet_w, sheet_h),
        'orb': (cx, dock_cy, orb_r),
        'next': (px + 42.0, dock_cy, btn_r),       # Far-left (<) = Next in RTL
        'dec': (cx - 66.0, dock_cy, btn_r),        # Left of orb (−)
        'reset': (cx + 66.0, dock_cy, btn_r),      # Right of orb (↺)
        'prev': (px + pw - 42.0, dock_cy, btn_r),  # Far-right (>) = Prev in RTL
        'fadl_pill': (sheet_x + sheet_w * 0.5 - 32.0, sheet_y + sheet_h - 26.0, 64.0, 20.0),
    }


def _draw_circle_dock_btn(
    cr,
    cx: float,
    cy: float,
    r: float,
    symbol: str,
    enabled: bool = True,
    hovered: bool = False,
    muted_style: bool = False,
) -> None:
    cr.save()
    alpha = 1.0 if enabled else 0.32
    if not muted_style:
        sh = cairo.RadialGradient(cx, cy + 3, 2, cx, cy + 3, r * 1.25)
        sh.add_color_stop_rgba(0.0, 0.0, 0.0, 0.0, 0.45 * alpha)
        sh.add_color_stop_rgba(1.0, 0.0, 0.0, 0.0, 0.0)
        cr.set_source(sh)
        cr.arc(cx, cy + 3, r * 1.25, 0, math.tau)
        cr.fill()

        bg = cairo.LinearGradient(cx, cy - r, cx, cy + r)
        if hovered and enabled:
            bg.add_color_stop_rgba(0.0, 0.16, 0.21, 0.31, 0.96 * alpha)
            bg.add_color_stop_rgba(1.0, 0.09, 0.12, 0.19, 0.96 * alpha)
        else:
            bg.add_color_stop_rgba(0.0, 0.12, 0.16, 0.24, 0.94 * alpha)
            bg.add_color_stop_rgba(1.0, 0.07, 0.09, 0.15, 0.94 * alpha)
        cr.set_source(bg)
        cr.arc(cx, cy, r, 0, math.tau)
        cr.fill()

        cr.set_source_rgba(1.0, 1.0, 1.0, (0.24 if hovered else 0.13) * alpha)
        cr.set_line_width(1.1)
        cr.arc(cx, cy, r, 0, math.tau)
        cr.stroke()

        cr.set_source_rgba(1.0, 1.0, 1.0, 0.14 * alpha)
        cr.set_line_width(1.0)
        cr.arc(cx, cy, r - 1.2, -math.pi * 0.85, -math.pi * 0.15)
        cr.stroke()
    elif hovered and enabled:
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.07)
        cr.arc(cx, cy, r, 0, math.tau)
        cr.fill()

    cr.set_source_rgba(0.84, 0.88, 0.94, (0.95 if not muted_style else 0.72) * alpha)
    cr.set_line_width(1.8)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)

    if symbol == 'next':
        cr.move_to(cx + 2.5, cy - 5.0)
        cr.line_to(cx - 3.0, cy)
        cr.line_to(cx + 2.5, cy + 5.0)
        cr.stroke()
    elif symbol == 'prev':
        cr.move_to(cx - 2.5, cy - 5.0)
        cr.line_to(cx + 3.0, cy)
        cr.line_to(cx - 2.5, cy + 5.0)
        cr.stroke()
    elif symbol == 'dec':
        cr.move_to(cx - 5.5, cy)
        cr.line_to(cx + 5.5, cy)
        cr.stroke()
    elif symbol == 'reset':
        cr.arc(cx, cy + 0.5, 5.5, -math.pi * 0.35, math.pi * 1.25)
        cr.stroke()
        ax, ay = cx - 4.0, cy - 3.2
        cr.move_to(ax - 2.2, ay + 2.6)
        cr.line_to(ax, ay - 0.5)
        cr.line_to(ax + 3.0, ay + 1.4)
        cr.stroke()
    cr.restore()


def _draw_tasbih_orb(
    cr,
    cx: float,
    cy: float,
    r: float,
    count: int,
    target: int,
    arc_frac: float,
    orb_scale: float = 1.0,
    hovered: bool = False,
    is_morning: bool = False,
) -> None:
    is_done = target > 0 and count >= target
    cr.save()
    cr.translate(cx, cy)
    cr.scale(orb_scale, orb_scale)

    shadow = cairo.RadialGradient(0, 5, r * 0.4, 0, 5, r * 1.35)
    shadow.add_color_stop_rgba(0.0, 0.0, 0.0, 0.0, 0.65)
    shadow.add_color_stop_rgba(1.0, 0.0, 0.0, 0.0, 0.0)
    cr.set_source(shadow)
    cr.arc(0, 5, r * 1.35, 0, math.tau)
    cr.fill()

    bezel = cairo.LinearGradient(0, -r, 0, r)
    if is_morning:
        bezel.add_color_stop_rgb(0.0, 0.30, 0.23, 0.14)
        bezel.add_color_stop_rgb(1.0, 0.13, 0.10, 0.06)
    else:
        bezel.add_color_stop_rgb(0.0, 0.16, 0.21, 0.32)
        bezel.add_color_stop_rgb(1.0, 0.06, 0.08, 0.14)
    cr.set_source(bezel)
    cr.arc(0, 0, r, 0, math.tau)
    cr.fill()

    well = cairo.LinearGradient(0, -r + 4, 0, r - 4)
    if is_morning:
        well.add_color_stop_rgb(0.0, 0.10, 0.08, 0.05)
        well.add_color_stop_rgb(1.0, 0.17, 0.13, 0.08)
    else:
        well.add_color_stop_rgb(0.0, 0.045, 0.065, 0.115)
        well.add_color_stop_rgb(1.0, 0.085, 0.118, 0.195)
    cr.set_source(well)
    cr.arc(0, 0, r - 4.0, 0, math.tau)
    cr.fill()

    cr.set_source_rgba(1.0, 1.0, 1.0, 0.09 if not hovered else 0.15)
    cr.set_line_width(3.2)
    cr.arc(0, 0, r - 2.0, 0, math.tau)
    cr.stroke()

    frac = max(0.0, min(1.0, arc_frac))
    if frac > 0.005:
        if is_done:
            cr.set_source_rgba(0.204, 0.827, 0.600, 0.96)
        elif is_morning:
            cr.set_source_rgba(0.98, 0.72, 0.22, 0.98)
        else:
            cr.set_source_rgba(0.92, 0.74, 0.36, 0.96)
        cr.set_line_width(3.4)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.arc(0, 0, r - 2.0, -math.pi / 2.0, -math.pi / 2.0 + frac * math.tau)
        cr.stroke()

    cr.set_source_rgba(1.0, 1.0, 1.0, 0.18 if hovered else 0.11)
    cr.set_line_width(1.0)
    cr.arc(0, 0, r - 4.5, -math.pi * 0.85, -math.pi * 0.15)
    cr.stroke()

    if Pango is not None and PangoCairo is not None:
        main_txt = '✓' if is_done else str(count)
        m_lay = _create_arabic_layout(cr, main_txt, 19.0 if not is_done else 21.0, int(r * 1.6), bold=True)
        m_lay.set_auto_dir(False)
        _, mh = m_lay.get_pixel_size()
        if is_done:
            cr.set_source_rgba(0.204, 0.827, 0.600, 0.98)
            cr.move_to(-r * 0.8, -mh / 2.0)
            PangoCairo.show_layout(cr, m_lay)
        else:
            cr.set_source_rgba(0.96, 0.97, 0.99, 0.98)
            cr.move_to(-r * 0.8, -mh / 2.0 - 6.0)
            PangoCairo.show_layout(cr, m_lay)

            sub_lay = _create_arabic_layout(cr, f'/ {target}', 9.5, int(r * 1.6), bold=False)
            sub_lay.set_auto_dir(False)
            cr.set_source_rgba(0.56, 0.63, 0.73, 0.90)
            cr.move_to(-r * 0.8, 10.5)
            PangoCairo.show_layout(cr, sub_lay)

    cr.restore()


_SHEET_SURFACE_CACHE: dict = {}
_SHEET_SURFACE_CACHE_MAX = 12


def _draw_inner_page_sheet(
    cr,
    page: BookPageData,
    sw: float,
    sh: float,
    fadl_open: bool = False,
) -> None:
    """Draw the inner book page sheet (title, star divider, Amiri text, repeat label, fadl pill)."""
    is_morning = page.session == 'morning'
    is_done = page.is_completion or (page.target > 0 and page.count >= page.target)

    cr.save()
    _rounded_rect(cr, 0.0, 0.0, sw, sh, 12.0)
    cr.clip()

    # Subtle inner page leaf surface
    sbg = cairo.LinearGradient(0.0, 0.0, 0.0, sh)
    if is_morning:
        sbg.add_color_stop_rgb(0.0, 0.135, 0.102, 0.058)
        sbg.add_color_stop_rgb(0.55, 0.095, 0.075, 0.052)
        sbg.add_color_stop_rgb(1.0, 0.070, 0.058, 0.046)
    else:
        sbg.add_color_stop_rgb(0.0, 0.058, 0.088, 0.160)
        sbg.add_color_stop_rgb(0.55, 0.045, 0.068, 0.125)
        sbg.add_color_stop_rgb(1.0, 0.036, 0.054, 0.102)
    cr.set_source(sbg)
    cr.paint()

    # Right spine shading along inner sheet edge
    spine = cairo.LinearGradient(sw - 18.0, 0.0, sw, 0.0)
    spine.add_color_stop_rgba(0.0, 0.0, 0.0, 0.0, 0.0)
    spine.add_color_stop_rgba(1.0, 0.0, 0.0, 0.0, 0.34)
    cr.set_source(spine)
    cr.rectangle(sw - 18.0, 0.0, 18.0, sh)
    cr.fill()

    # Crisp subtle sheet border
    if is_done:
        cr.set_source_rgba(0.204, 0.827, 0.600, 0.30)
    elif is_morning:
        cr.set_source_rgba(0.94, 0.68, 0.26, 0.24)
    else:
        cr.set_source_rgba(0.42, 0.54, 0.78, 0.22)
    _rounded_rect(cr, 0.6, 0.6, sw - 1.2, sh - 1.2, 11.5)
    cr.set_line_width(1.0)
    cr.stroke()

    if Pango is not None and PangoCairo is not None:
        if page.is_completion:
            _draw_crescent_emblem(cr, sw * 0.5, sh * 0.32, 24)
            t_layout = _create_arabic_layout(cr, 'تَقَبَّلَ اللَّهُ طَاعَتَكُمْ', 21.0, int(sw - 40), bold=True)
            _, th = t_layout.get_pixel_size()
            cr.set_source_rgba(0.204, 0.827, 0.600, 0.98)
            cr.move_to(20, sh * 0.50)
            PangoCairo.show_layout(cr, t_layout)

            sub_txt = f'أتممت {page.session_label} بحمد الله' if page.session_label else 'أتممت وردك اليومي بحمد الله'
            s_layout = _create_arabic_layout(cr, sub_txt, 14.5, int(sw - 40), bold=False)
            cr.set_source_rgba(0.92, 0.80, 0.52, 0.95)
            cr.move_to(20, sh * 0.50 + th + 12)
            PangoCairo.show_layout(cr, s_layout)
        else:
            page_num_str = f'\u200e{page.page_num} / {page.total_pages}'
            num_layout = _create_arabic_layout(cr, page_num_str, 11.0, 86, bold=True)
            num_layout.set_auto_dir(False)
            num_layout.set_alignment(Pango.Alignment.LEFT)
            cr.set_source_rgba(0.56, 0.63, 0.74, 0.92)
            cr.move_to(14, 14)
            PangoCairo.show_layout(cr, num_layout)

            title_layout = _create_arabic_layout(cr, page.title, 15.0, int(sw - 110), bold=True)
            title_layout.set_alignment(Pango.Alignment.LEFT)
            cr.set_source_rgba(0.92, 0.76, 0.40, 0.98)
            cr.move_to(94, 8)
            PangoCairo.show_layout(cr, title_layout)

            div_y = 44.0
            star_cx = sw * 0.5
            cr.set_source_rgba(0.831, 0.659, 0.325, 0.24)
            cr.set_line_width(0.9)
            cr.move_to(14, div_y)
            cr.line_to(star_cx - 12, div_y)
            cr.move_to(star_cx + 12, div_y)
            cr.line_to(sw - 14, div_y)
            cr.stroke()
            _draw_eight_pointed_star(cr, star_cx, div_y, 5.0, 0.92, 0.74, 0.36, 0.90)

            body_top = div_y + 10.0
            body_bottom = sh - 34.0
            avail_h = max(80.0, body_bottom - body_top)
            text_w = int(sw - 32)

            chosen_layout = None
            chosen_h = 0
            for font_sz in (18.0, 16.5, 15.2, 14.0, 12.8, 11.6):
                cand = _create_arabic_layout(cr, page.text, font_sz, text_w, bold=False)
                cand.set_spacing(int(8 * Pango.SCALE))
                _, lh = cand.get_pixel_size()
                chosen_layout = cand
                chosen_h = lh
                if lh <= avail_h:
                    break

            if chosen_layout is not None:
                text_y = body_top + max(0.0, (avail_h - chosen_h) * 0.46)
                cr.set_source_rgba(0.95, 0.97, 0.99, 0.98)
                cr.move_to(16, text_y)
                PangoCairo.show_layout(cr, chosen_layout)

            # Bottom row inside sheet: repeat label (left) + 'الفضل ⓘ' pill (center)
            fy = sh - 26.0
            rep_lay = _create_arabic_layout(cr, _repeat_label(page.target), 10.2, 110, bold=False)
            rep_lay.set_alignment(Pango.Alignment.RIGHT)
            cr.set_source_rgba(0.58, 0.65, 0.76, 0.88)
            cr.move_to(14, fy + 2)
            PangoCairo.show_layout(cr, rep_lay)

            if page.fadl:
                fw, fh = 64.0, 20.0
                fx = sw * 0.5 - fw * 0.5
                _rounded_rect(cr, fx, fy, fw, fh, 10.0)
                if fadl_open:
                    cr.set_source_rgba(0.92, 0.74, 0.36, 0.18)
                    cr.fill_preserve()
                    cr.set_source_rgba(0.92, 0.74, 0.36, 0.45)
                else:
                    cr.set_source_rgba(1.0, 1.0, 1.0, 0.05)
                    cr.fill_preserve()
                    cr.set_source_rgba(1.0, 1.0, 1.0, 0.14)
                cr.set_line_width(0.9)
                cr.stroke()

                fl_lay = _create_arabic_layout(cr, 'الفضل ⓘ', 9.6, int(fw), bold=True)
                fl_lay.set_auto_dir(True)
                _, flh = fl_lay.get_pixel_size()
                cr.set_source_rgba(0.92, 0.76, 0.42, 0.95) if fadl_open else cr.set_source_rgba(0.66, 0.73, 0.82, 0.92)
                cr.move_to(fx, fy + (fh - flh) / 2.0 - 1.0)
                PangoCairo.show_layout(cr, fl_lay)

    cr.restore()


def _get_cached_sheet_surface(
    page: BookPageData,
    sw: float,
    sh: float,
    fadl_open: bool,
) -> Optional[object]:
    if cairo is None:
        return None
    iw = max(1, int(round(sw)))
    ih = max(1, int(round(sh)))
    is_done = page.is_completion or (page.target > 0 and page.count >= page.target)
    key = (
        iw,
        ih,
        page.session,
        page.title,
        page.text,
        page.fadl,
        page.target,
        page.page_num,
        page.total_pages,
        page.is_completion,
        page.session_label,
        is_done,
        fadl_open,
    )
    surf = _SHEET_SURFACE_CACHE.get(key)
    if surf is not None:
        return surf

    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, iw, ih)
    sc = cairo.Context(surf)
    _draw_inner_page_sheet(sc, page, float(iw), float(ih), fadl_open=fadl_open)

    if len(_SHEET_SURFACE_CACHE) >= _SHEET_SURFACE_CACHE_MAX:
        _SHEET_SURFACE_CACHE.pop(next(iter(_SHEET_SURFACE_CACHE)))
    _SHEET_SURFACE_CACHE[key] = surf
    return surf


def _draw_3d_hinged_sheet(
    cr,
    sheet_surf,
    sx: float,
    sy: float,
    sw: float,
    sh: float,
    theta: float,
) -> None:
    """Project `sheet_surf` in true 3D perspective `rotateY(theta)` hinged on its right spine edge."""
    if theta <= 0.002:
        cr.set_source_surface(sheet_surf, sx, sy)
        cr.paint()
        return

    cos_t = max(0.01, math.cos(theta))
    sin_t = math.sin(theta)
    hinge_x = sx + sw
    cy = sy + sh * 0.5
    cam_d = sw * 3.8  # Perspective camera distance matching CSS perspective(900px)

    def _proj(u: float) -> Tuple[float, float, float]:
        # u=0 at left outer edge, u=1 at right spine hinge
        lx = -(1.0 - u) * sw
        z = -lx * sin_t
        scale = cam_d / max(40.0, cam_d - z)
        px_out = hinge_x + lx * cos_t * scale
        half_h = (sh * 0.5) * scale
        return (px_out, cy - half_h, cy + half_h)

    # 1. Soft drop shadow cast by the swinging 3D leaf onto the page underneath
    lx_edge, lt_edge, lb_edge = _proj(0.0)
    sh_spread = min(46.0, 12.0 + sin_t * 36.0)
    sh_left = max(sx, lx_edge - sh_spread)
    if lx_edge > sh_left + 1.0:
        sh_grad = cairo.LinearGradient(sh_left, 0.0, lx_edge, 0.0)
        sh_grad.add_color_stop_rgba(0.0, 0.0, 0.0, 0.0, 0.0)
        sh_grad.add_color_stop_rgba(1.0, 0.0, 0.0, 0.0, 0.56 * sin_t)
        cr.set_source(sh_grad)
        cr.rectangle(sh_left, sy, lx_edge - sh_left, sh)
        cr.fill()

    # 2. Perspective-projected vertical strips of the hinged sheet
    n_strips = 18
    src_strip_w = sw / n_strips
    for i in range(n_strips):
        u0 = i / n_strips
        u1 = (i + 1) / n_strips
        x0, top0, bot0 = _proj(u0)
        x1, top1, bot1 = _proj(u1)
        dst_w = x1 - x0
        if dst_w <= 0.15:
            continue
        mid_top = (top0 + top1) * 0.5
        mid_bot = (bot0 + bot1) * 0.5
        dst_h = max(1.0, mid_bot - mid_top)

        cr.save()
        cr.new_path()
        cr.move_to(x0, top0)
        cr.line_to(x1 + 0.6, top1)
        cr.line_to(x1 + 0.6, bot1)
        cr.line_to(x0, bot0)
        cr.close_path()
        cr.clip()

        cr.translate(x0, mid_top)
        cr.scale(dst_w / src_strip_w, dst_h / sh)
        cr.translate(-(i * src_strip_w), 0.0)
        cr.set_source_surface(sheet_surf, 0.0, 0.0)
        cr.paint()
        cr.restore()

    # 3. 3D directional shading + crisp trapezoid border on the swinging page
    cr.save()
    cr.new_path()
    cr.move_to(lx_edge, lt_edge)
    cr.line_to(hinge_x, sy)
    cr.line_to(hinge_x, sy + sh)
    cr.line_to(lx_edge, lb_edge)
    cr.close_path()

    shade = cairo.LinearGradient(lx_edge, 0.0, hinge_x, 0.0)
    shade.add_color_stop_rgba(0.0, 1.0, 0.96, 0.86, 0.10 * sin_t)
    shade.add_color_stop_rgba(0.65, 0.0, 0.0, 0.0, 0.14 * sin_t)
    shade.add_color_stop_rgba(1.0, 0.0, 0.0, 0.0, 0.36 * sin_t)
    cr.set_source(shade)
    cr.fill_preserve()

    cr.set_source_rgba(0.85, 0.90, 0.98, 0.28 * (0.4 + 0.6 * sin_t))
    cr.set_line_width(1.1)
    cr.stroke()
    cr.restore()


def render_book_frame(
    cr,
    width: int,
    height: int,
    current_page: BookPageData,
    from_page: Optional[BookPageData] = None,
    flip_progress: float = 1.0,
    flip_direction: int = 1,
    ripple_progress: float = 0.0,
    ripple_x: float = 0.0,
    ripple_y: float = 0.0,
    glow_alpha: float = 0.0,
    arc_frac: Optional[float] = None,
    orb_scale: float = 1.0,
    hover_x: float = 0.5,
    hover_y: float = 0.5,
    hover_alpha: float = 0.0,
    hover_target: Optional[str] = None,
    fadl_open: bool = False,
) -> None:
    """Render the 3D Illuminated Book with fixed top bars/dock and 3D rotateY hinged page turn."""
    if width <= 0 or height <= 0:
        return

    px, py = 3.0, 2.0
    pw, ph = max(60.0, width - 6.0), max(80.0, height - 4.0)
    is_morning = current_page.session == 'morning'
    is_done = current_page.is_completion or (current_page.target > 0 and current_page.count >= current_page.target)

    cr.save()
    _rounded_rect(cr, px, py, pw, ph, 17.0)
    cr.clip()

    # 1. Fixed Outer Book Shell Background
    bg = cairo.LinearGradient(px, py, px, py + ph)
    if is_morning:
        bg.add_color_stop_rgb(0.0, 0.140, 0.105, 0.060)
        bg.add_color_stop_rgb(0.50, 0.090, 0.070, 0.052)
        bg.add_color_stop_rgb(1.0, 0.060, 0.052, 0.044)
    else:
        bg.add_color_stop_rgb(0.0, 0.052, 0.078, 0.138)
        bg.add_color_stop_rgb(0.55, 0.040, 0.060, 0.108)
        bg.add_color_stop_rgb(1.0, 0.030, 0.045, 0.082)
    cr.set_source(bg)
    cr.paint()

    if is_morning:
        dawn_aura = cairo.RadialGradient(px + pw * 0.5, py + 12.0, 10, px + pw * 0.5, py + 12.0, pw * 0.78)
        dawn_aura.add_color_stop_rgba(0.0, 0.96, 0.68, 0.24, 0.15)
        dawn_aura.add_color_stop_rgba(0.55, 0.92, 0.56, 0.18, 0.05)
        dawn_aura.add_color_stop_rgba(1.0, 0.0, 0.0, 0.0, 0.0)
        cr.set_source(dawn_aura)
        cr.paint()

    rim = cairo.LinearGradient(px, py, px, py + 18.0)
    if is_morning:
        rim.add_color_stop_rgba(0.0, 0.98, 0.80, 0.42, 0.14)
    else:
        rim.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.08)
    rim.add_color_stop_rgba(1.0, 1.0, 1.0, 1.0, 0.0)
    cr.set_source(rim)
    cr.rectangle(px, py, pw, 18.0)
    cr.fill()

    # 2. Fixed Top Segmented Story Progress Bars (RTL: index 0 on far RIGHT)
    segs = current_page.segment_states or (('current',) if current_page.total_pages <= 1 else ())
    if segs:
        n_seg = len(segs)
        bar_margin_x = 16.0
        gap = 5.0
        seg_w = (pw - 2.0 * bar_margin_x - gap * (n_seg - 1)) / max(1, n_seg)
        bar_y = py + 11.0
        for idx, state in enumerate(segs):
            sx_bar = px + pw - bar_margin_x - (idx + 1) * seg_w - idx * gap
            _rounded_rect(cr, sx_bar, bar_y, seg_w, 2.8, 1.4)
            if state == 'done':
                cr.set_source_rgba(0.204, 0.827, 0.600, 0.92)
            elif state == 'current':
                cr.set_source_rgba(0.98, 0.72, 0.22, 0.98) if is_morning else cr.set_source_rgba(0.92, 0.74, 0.36, 0.95)
            else:
                cr.set_source_rgba(1.0, 1.0, 1.0, 0.14)
            cr.fill()

    metrics = _layout_metrics(px, py, pw, ph)
    sx, sy, sw, sh = metrics['sheet']

    # 3. Inner Book Page Sheet (Static or 3D rotateY Hinged Book Flip!)
    is_flipping = from_page is not None and 0.0 <= flip_progress < 1.0
    cur_surf = _get_cached_sheet_surface(current_page, sw, sh, fadl_open=fadl_open)
    if not is_flipping:
        if cur_surf is not None:
            cr.set_source_surface(cur_surf, sx, sy)
            cr.paint()
    else:
        from_surf = _get_cached_sheet_surface(from_page, sw, sh, fadl_open=fadl_open)
        eased = 0.5 - 0.5 * math.cos(max(0.0, min(1.0, flip_progress)) * math.pi)
        max_angle = math.pi * 0.485
        if cur_surf is not None and from_surf is not None:
            if flip_direction >= 0:
                # Next page: new sheet lies flat underneath; old sheet swings open 0 -> 88 deg on right spine
                cr.set_source_surface(cur_surf, sx, sy)
                cr.paint()
                _draw_3d_hinged_sheet(cr, from_surf, sx, sy, sw, sh, theta=eased * max_angle)
            else:
                # Previous page: old sheet underneath; previous sheet swings closed 88 -> 0 deg from right spine
                cr.set_source_surface(from_surf, sx, sy)
                cr.paint()
                _draw_3d_hinged_sheet(cr, cur_surf, sx, sy, sw, sh, theta=(1.0 - eased) * max_angle)

    # 4. Fixed Integrated 3D Bottom Control Dock (never moves during page flip!)
    ox, oy, orad = metrics['orb']
    effective_arc = (current_page.count / max(1, current_page.target)) if arc_frac is None else arc_frac
    _draw_tasbih_orb(
        cr,
        ox,
        oy,
        orad,
        count=1 if current_page.is_completion else current_page.count,
        target=1 if current_page.is_completion else current_page.target,
        arc_frac=1.0 if current_page.is_completion else effective_arc,
        orb_scale=orb_scale,
        hovered=(hover_target == 'orb'),
        is_morning=is_morning,
    )

    nx, ny, nr = metrics['next']
    _draw_circle_dock_btn(
        cr, nx, ny, nr, 'next',
        enabled=(not current_page.is_completion and current_page.page_num < current_page.total_pages),
        hovered=(hover_target == 'next'),
    )
    dx, dy, dr = metrics['dec']
    _draw_circle_dock_btn(
        cr, dx, dy, dr, 'dec',
        enabled=(not current_page.is_completion and current_page.count > 0),
        hovered=(hover_target == 'dec'),
        muted_style=True,
    )
    rx, ry, rr = metrics['reset']
    _draw_circle_dock_btn(
        cr, rx, ry, rr, 'reset',
        enabled=(current_page.is_completion or current_page.count > 0),
        hovered=(hover_target == 'reset'),
        muted_style=True,
    )
    vx, vy, vr = metrics['prev']
    _draw_circle_dock_btn(
        cr, vx, vy, vr, 'prev',
        enabled=(current_page.is_completion or current_page.page_num > 1),
        hovered=(hover_target == 'prev'),
    )

    # 5. Interactive 3D cursor spotlight & tap ripple
    if hover_alpha > 0.01:
        sp_x = max(0.0, min(1.0, hover_x)) * width
        sp_y = max(0.0, min(1.0, hover_y)) * height
        spot = cairo.RadialGradient(sp_x, sp_y, 6.0, sp_x, sp_y, pw * 0.50)
        spot.add_color_stop_rgba(0.0, 0.42, 0.64, 0.98, 0.08 * hover_alpha)
        spot.add_color_stop_rgba(0.55, 0.92, 0.74, 0.36, 0.025 * hover_alpha)
        spot.add_color_stop_rgba(1.0, 0.0, 0.0, 0.0, 0.0)
        cr.set_source(spot)
        cr.rectangle(px, py, pw, ph)
        cr.fill()

    if 0.0 < ripple_progress < 1.0:
        radius = 16.0 + ripple_progress * 74.0
        alpha = (1.0 - ripple_progress) * 0.24
        cr.set_source_rgba(0.204, 0.827, 0.600, alpha)
        cr.arc(ripple_x, ripple_y, radius, 0, math.tau)
        cr.fill()

    # 6. Outer border + completion glow
    if is_done:
        br, bg_c, bb = 0.204, 0.827, 0.600
        ba = 0.45 + glow_alpha * 0.45
    elif is_morning:
        br, bg_c, bb = 0.94, 0.68, 0.26
        ba = 0.34
    else:
        br, bg_c, bb = 0.38, 0.47, 0.64
        ba = 0.24
    _rounded_rect(cr, px + 0.75, py + 0.75, pw - 1.5, ph - 1.5, 16.5)
    cr.set_source_rgba(br, bg_c, bb, ba)
    cr.set_line_width(1.2 if glow_alpha <= 0.01 else 2.0)
    cr.stroke()

    cr.restore()


if Gtk is not None:
    class AdkarBookCanvas(Gtk.DrawingArea):
        """Interactive 3D Cairo book canvas with fixed dock and 3D rotateY hinged page turn."""

        def __init__(
            self,
            on_page_tap: Callable[[], None],
            on_decrement: Callable[[], None],
            on_reset: Callable[[], None],
            on_flip_request: Callable[[int], None],
            on_toggle_fadl: Optional[Callable[[], None]] = None,
            height: int = 396,
        ) -> None:
            super().__init__()
            self._on_page_tap = on_page_tap
            self._on_decrement = on_decrement
            self._on_reset = on_reset
            self._on_flip_request = on_flip_request
            self._on_toggle_fadl = on_toggle_fadl
            self.set_size_request(-1, height)
            self.add_events(
                Gdk.EventMask.BUTTON_PRESS_MASK
                | Gdk.EventMask.SCROLL_MASK
                | Gdk.EventMask.POINTER_MOTION_MASK
                | Gdk.EventMask.LEAVE_NOTIFY_MASK
            )

            self._animations_enabled: bool = True
            self._current_page = BookPageData('', '', '', 0, 1, 1, 1)
            self._from_page: Optional[BookPageData] = None
            self._flip_progress: float = 1.0
            self._flip_direction: int = 1
            self._flip_source_id: Optional[int] = None

            self._ripple_progress: float = 0.0
            self._ripple_x: float = 0.0
            self._ripple_y: float = 0.0
            self._ripple_source_id: Optional[int] = None

            self._glow_alpha: float = 0.0
            self._glow_source_id: Optional[int] = None

            self._arc_frac: float = 0.0
            self._arc_source_id: Optional[int] = None

            self._orb_scale: float = 1.0
            self._orb_source_id: Optional[int] = None

            self._hover_x: float = 0.5
            self._hover_y: float = 0.5
            self._hover_alpha: float = 0.0
            self._hover_target: Optional[str] = None
            self._fadl_open: bool = False
            self._last_scroll_at: float = 0.0
            self._last_motion_draw_at: float = 0.0

            self.connect('draw', self._on_draw)
            self.connect('button-press-event', self._on_button_press)
            self.connect('scroll-event', self._on_scroll)
            self.connect('motion-notify-event', self._on_motion)
            self.connect('leave-notify-event', self._on_leave)
            self.connect('destroy', self._on_destroy)

        def set_animations_enabled(self, enabled: bool) -> None:
            self._animations_enabled = bool(enabled)
            if not self._animations_enabled:
                self._stop_all_timers()
                self._from_page = None
                self._flip_progress = 1.0
                self._ripple_progress = 0.0
                self._glow_alpha = 0.0
                self._orb_scale = 1.0
                self._hover_alpha = 0.0
                self._arc_frac = self._current_page.count / max(1, self._current_page.target)
                self.queue_draw()

        def set_fadl_open(self, is_open: bool) -> None:
            self._fadl_open = bool(is_open)
            self.queue_draw()

        def _stop_all_timers(self) -> None:
            for attr in ('_flip_source_id', '_ripple_source_id', '_glow_source_id', '_arc_source_id', '_orb_source_id'):
                sid = getattr(self, attr)
                if sid is not None:
                    GLib.source_remove(sid)
                    setattr(self, attr, None)

        def _on_destroy(self, *_args) -> None:
            self._stop_all_timers()

        def _animate_arc_to(self, target_frac: float) -> None:
            if not self._animations_enabled:
                self._arc_frac = target_frac
                self.queue_draw()
                return
            if self._arc_source_id is not None:
                GLib.source_remove(self._arc_source_id)
                self._arc_source_id = None
            start_frac = self._arc_frac
            start = time.monotonic()
            duration = 0.16

            def _step() -> bool:
                t = min(1.0, (time.monotonic() - start) / duration)
                eased = 1.0 - (1.0 - t) ** 3
                self._arc_frac = start_frac + (target_frac - start_frac) * eased
                self.queue_draw()
                if t >= 1.0:
                    self._arc_source_id = None
                    return False
                return True

            self._arc_source_id = GLib.timeout_add(16, _step)

        def _trigger_orb_bounce(self) -> None:
            if not self._animations_enabled:
                return
            if self._orb_source_id is not None:
                GLib.source_remove(self._orb_source_id)
                self._orb_source_id = None
            start = time.monotonic()
            duration = 0.17

            def _step() -> bool:
                t = min(1.0, (time.monotonic() - start) / duration)
                if t < 0.35:
                    k = t / 0.35
                    self._orb_scale = 1.0 - 0.09 * math.sin(k * math.pi * 0.5)
                else:
                    k = (t - 0.35) / 0.65
                    self._orb_scale = 0.91 + 0.09 * (1.0 - (1.0 - k) ** 2) + 0.03 * math.sin(k * math.pi)
                self.queue_draw()
                if t >= 1.0:
                    self._orb_scale = 1.0
                    self._orb_source_id = None
                    return False
                return True

            self._orb_source_id = GLib.timeout_add(16, _step)

        def set_page(self, page: BookPageData, animate: bool = False, direction: int = 1) -> None:
            target_frac = page.count / max(1, page.target)
            if not animate or not self._animations_enabled:
                if self._flip_source_id is not None:
                    GLib.source_remove(self._flip_source_id)
                    self._flip_source_id = None
                self._from_page = None
                self._flip_progress = 1.0
                same_page = (
                    self._current_page.page_num == page.page_num
                    and self._current_page.is_completion == page.is_completion
                    and self._current_page.title == page.title
                    and self._current_page.session == page.session
                )
                self._current_page = page
                if same_page:
                    self._animate_arc_to(target_frac)
                else:
                    self._arc_frac = target_frac
                    self.queue_draw()
                return

            if self._flip_source_id is not None:
                GLib.source_remove(self._flip_source_id)
                self._flip_source_id = None

            self._from_page = self._current_page
            self._current_page = page
            self._arc_frac = target_frac
            self._flip_direction = direction
            self._flip_progress = 0.0
            start = time.monotonic()
            duration = 0.48

            def _step() -> bool:
                elapsed = time.monotonic() - start
                self._flip_progress = min(1.0, elapsed / duration)
                self.queue_draw()
                if self._flip_progress >= 1.0:
                    self._from_page = None
                    self._flip_source_id = None
                    return False
                return True

            self._flip_source_id = GLib.timeout_add(16, _step)

        def trigger_completion_glow(self) -> None:
            if not self._animations_enabled:
                return
            if self._glow_source_id is not None:
                GLib.source_remove(self._glow_source_id)
                self._glow_source_id = None
            start = time.monotonic()
            duration = 0.26

            def _step() -> bool:
                t = min(1.0, (time.monotonic() - start) / duration)
                self._glow_alpha = math.sin(t * math.pi)
                self.queue_draw()
                if t >= 1.0:
                    self._glow_alpha = 0.0
                    self._glow_source_id = None
                    return False
                return True

            self._glow_source_id = GLib.timeout_add(16, _step)

        def _trigger_ripple(self, x: float, y: float) -> None:
            if not self._animations_enabled:
                return
            if self._ripple_source_id is not None:
                GLib.source_remove(self._ripple_source_id)
                self._ripple_source_id = None
            self._ripple_x = x
            self._ripple_y = y
            self._ripple_progress = 0.01
            start = time.monotonic()
            duration = 0.18

            def _step() -> bool:
                t = min(1.0, (time.monotonic() - start) / duration)
                self._ripple_progress = 0.0 if t >= 1.0 else t
                self.queue_draw()
                if t >= 1.0:
                    self._ripple_source_id = None
                    return False
                return True

            self._ripple_source_id = GLib.timeout_add(16, _step)

        def _hit_test(self, x: float, y: float) -> Optional[str]:
            alloc = self.get_allocation()
            px, py = 3.0, 2.0
            pw, ph = max(60.0, alloc.width - 6.0), max(80.0, alloc.height - 4.0)
            metrics = _layout_metrics(px, py, pw, ph)
            for key in ('next', 'dec', 'reset', 'prev', 'orb'):
                cx, cy, r = metrics[key]
                if math.hypot(x - cx, y - cy) <= (r + 4.0):
                    return key
            if self._current_page.fadl and not self._current_page.is_completion:
                fx, fy, fw, fh = metrics['fadl_pill']
                if (fx - 6) <= x <= (fx + fw + 6) and (fy - 4) <= y <= (fy + fh + 4):
                    return 'fadl'
            return None

        def _on_motion(self, _widget, event) -> bool:
            alloc = self.get_allocation()
            new_target = self._hit_test(event.x, event.y)
            changed = new_target != self._hover_target
            self._hover_target = new_target
            now_mono = time.monotonic()
            if self._animations_enabled and alloc.width > 0 and alloc.height > 0:
                self._hover_x = max(0.0, min(1.0, event.x / alloc.width))
                self._hover_y = max(0.0, min(1.0, event.y / alloc.height))
                self._hover_alpha = 1.0
                if changed or (now_mono - self._last_motion_draw_at) >= 0.033:
                    self._last_motion_draw_at = now_mono
                    self.queue_draw()
            elif changed:
                self.queue_draw()
            return False

        def _on_leave(self, *_args) -> bool:
            self._hover_alpha = 0.0
            self._hover_target = None
            self.queue_draw()
            return False

        def _on_button_press(self, _widget, event) -> bool:
            if event.button != 1:
                return False
            hit = self._hit_test(event.x, event.y)
            if hit == 'next':
                self._on_flip_request(1)
                return True
            if hit == 'prev':
                self._on_flip_request(-1)
                return True
            if hit == 'dec':
                self._on_decrement()
                return True
            if hit == 'reset':
                self._on_reset()
                return True
            if hit == 'fadl':
                if self._on_toggle_fadl:
                    self._on_toggle_fadl()
                return True

            self._trigger_orb_bounce()
            self._trigger_ripple(event.x, event.y)
            self._on_page_tap()
            return True

        def _on_scroll(self, _widget, event) -> bool:
            now_mono = time.monotonic()
            if (now_mono - self._last_scroll_at) < 0.22:
                return True
            direction = 0
            if event.direction in (Gdk.ScrollDirection.DOWN, Gdk.ScrollDirection.LEFT):
                direction = 1
            elif event.direction in (Gdk.ScrollDirection.UP, Gdk.ScrollDirection.RIGHT):
                direction = -1
            elif event.direction == Gdk.ScrollDirection.SMOOTH:
                dx, dy = event.delta_x, event.delta_y
                if abs(dy) > 0.2 or abs(dx) > 0.2:
                    direction = 1 if (dy > 0.2 or dx < -0.2) else -1
            if direction != 0:
                self._last_scroll_at = now_mono
                self._on_flip_request(direction)
            return True

        def _on_draw(self, _widget, cr) -> bool:
            alloc = self.get_allocation()
            render_book_frame(
                cr=cr,
                width=alloc.width,
                height=alloc.height,
                current_page=self._current_page,
                from_page=self._from_page,
                flip_progress=self._flip_progress,
                flip_direction=self._flip_direction,
                ripple_progress=self._ripple_progress,
                ripple_x=self._ripple_x,
                ripple_y=self._ripple_y,
                glow_alpha=self._glow_alpha,
                arc_frac=self._arc_frac,
                orb_scale=self._orb_scale,
                hover_x=self._hover_x,
                hover_y=self._hover_y,
                hover_alpha=self._hover_alpha,
                hover_target=self._hover_target,
                fadl_open=self._fadl_open,
            )
            return False
