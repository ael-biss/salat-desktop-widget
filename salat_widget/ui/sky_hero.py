"""Animated Moroccan waterfront day/night sky canvas rendered with Cairo."""

from __future__ import annotations

from dataclasses import dataclass
import datetime
import math
import time
from typing import Dict, List, Optional, Tuple

try:
    import cairo
except ImportError:  # pragma: no cover - headless CI without pycairo
    cairo = None

try:
    import gi
    gi.require_version('Gtk', '3.0')
    gi.require_version('Gdk', '3.0')
    from gi.repository import Gdk, GLib, Gtk
except (ImportError, ValueError):  # pragma: no cover - headless CI without PyGObject
    gi = None
    Gdk = None
    GLib = None
    Gtk = None

RGB = Tuple[float, float, float]


@dataclass(frozen=True)
class SkyState:
    """Computed astronomical and atmospheric state for a given timestamp."""

    minute_of_day: float
    is_day: bool
    sun_progress: float       # 0.0 at sunrise .. 1.0 at sunset (clamped)
    moon_progress: float      # 0.0 at sunset .. 1.0 at sunrise (clamped)
    sun_alpha: float          # 0.0 .. 1.0 visibility
    moon_alpha: float         # 0.0 .. 1.0 visibility
    sun_x_frac: float         # 0.0 .. 1.0 horizontal fraction
    sun_y_frac: float         # 0.0 .. 1.0 vertical fraction (0=top, 1=bottom)
    moon_x_frac: float
    moon_y_frac: float
    sky_top: RGB
    sky_mid: RGB
    sky_horizon: RGB
    horizon_glow_rgb: RGB
    horizon_glow_alpha: float
    star_alpha: float
    cloud_alpha: float
    cloud_tint: RGB
    moon_phase: float         # 0.0=new, 0.5=full, 1.0=new
    far_skyline_rgb: RGB
    near_skyline_rgb: RGB
    city_lights_alpha: float  # 0.0 during bright day .. 1.0 at sunset/night


# Deterministic star field: (x_frac, y_frac, radius, base_alpha, twinkle_speed, phase)
def _generate_stars() -> Tuple[Tuple[float, float, float, float, float, float], ...]:
    stars: List[Tuple[float, float, float, float, float, float]] = []
    seed = 42197
    for _ in range(60):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        x = 0.06 + (seed / 0x7FFFFFFF) * 0.90
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        y = 0.07 + ((seed / 0x7FFFFFFF) ** 1.15) * 0.64
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        radius = 0.55 + (seed / 0x7FFFFFFF) * 1.0
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        base_alpha = 0.25 + (seed / 0x7FFFFFFF) * 0.68
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        speed = 0.9 + (seed / 0x7FFFFFFF) * 2.0
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        phase = (seed / 0x7FFFFFFF) * math.tau
        stars.append((x, y, radius, base_alpha, speed, phase))
    return tuple(stars)


STARS = _generate_stars()

# Soft drifting cloud bands: (base_x_frac, y_frac, scale, speed_px_per_sec, opacity, puffs)
CLOUDS = (
    (0.24, 0.34, 1.05, 2.8, 0.24, ((-26, 3, 22, 8), (-4, -3, 26, 10), (22, 2, 20, 8), (4, 5, 32, 7))),
    (0.64, 0.26, 0.90, 2.1, 0.20, ((-22, 2, 18, 7), (0, -2, 24, 9), (20, 2, 18, 7))),
    (0.88, 0.46, 1.15, 1.7, 0.22, ((-28, 3, 22, 8), (-4, -2, 26, 10), (20, 1, 22, 8), (36, 3, 16, 6))),
    (0.45, 0.54, 0.95, 2.5, 0.18, ((-24, 2, 20, 6), (2, -1, 26, 8), (24, 2, 18, 6))),
)


def parse_time_minutes(time_str: Optional[str]) -> Optional[float]:
    """Parse 'HH:MM' into minutes since midnight."""
    if not time_str or ':' not in time_str:
        return None
    try:
        parts = time_str.strip().split(':')
        hour = int(parts[0])
        minute = int(parts[1])
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return hour * 60.0 + minute
    except (ValueError, IndexError):
        return None
    return None


def _clamp(val: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, val))


def _smoothstep(t: float) -> float:
    t = _clamp(t)
    return t * t * (3.0 - 2.0 * t)


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _lerp_rgb(c1: RGB, c2: RGB, t: float) -> RGB:
    t = _clamp(t)
    return (
        c1[0] + (c2[0] - c1[0]) * t,
        c1[1] + (c2[1] - c1[1]) * t,
        c1[2] + (c2[2] - c1[2]) * t,
    )


def _hex(hex_str: str) -> RGB:
    h = hex_str.lstrip('#')
    return (
        int(h[0:2], 16) / 255.0,
        int(h[2:4], 16) / 255.0,
        int(h[4:6], 16) / 255.0,
    )


def _compute_moon_phase(dt: datetime.datetime) -> float:
    """Approximate lunar phase in [0, 1): 0.0 = new moon, 0.5 = full moon."""
    ref = datetime.datetime(2000, 1, 6, 18, 14)
    days = (dt.replace(tzinfo=None) - ref).total_seconds() / 86400.0
    synodic = 29.53058867
    return (days % synodic) / synodic


def _arc_position(progress: float) -> Tuple[float, float]:
    """Map normalized 0..1 progress across the center-right sky arc above the waterfront."""
    p = _clamp(progress, -0.15, 1.15)
    # Keep celestial arc gracefully on the right side (0.42 -> 0.87) clear of left hero text
    x = 0.42 + p * 0.45
    elevation = math.sin(_clamp(p, 0.0, 1.0) * math.pi)
    if p < 0.0:
        elevation = p * 1.3
    elif p > 1.0:
        elevation = (1.0 - p) * 1.3
    # Horizon at ~0.77, zenith at ~0.24
    y = 0.77 - elevation * 0.52
    return (x, y)


def _interpolate_keyframes(
    minute: float,
    keyframes: List[tuple],
) -> tuple:
    if minute <= keyframes[0][0]:
        return keyframes[0][1:]
    for i in range(len(keyframes) - 1):
        k0 = keyframes[i]
        k1 = keyframes[i + 1]
        if k0[0] <= minute <= k1[0]:
            span = max(1e-6, k1[0] - k0[0])
            t = _smoothstep((minute - k0[0]) / span)
            return (
                _lerp_rgb(k0[1], k1[1], t),
                _lerp_rgb(k0[2], k1[2], t),
                _lerp_rgb(k0[3], k1[3], t),
                _lerp_rgb(k0[4], k1[4], t),
                _lerp(k0[5], k1[5], t),
                _lerp(k0[6], k1[6], t),
                _lerp(k0[7], k1[7], t),
                _lerp_rgb(k0[8], k1[8], t),
                _lerp_rgb(k0[9], k1[9], t),
                _lerp_rgb(k0[10], k1[10], t),
                _lerp(k0[11], k1[11], t),
            )
    return keyframes[-1][1:]


# Rich atmospheric palettes tuned for the Moroccan waterfront aesthetic
_NIGHT_TOP = _hex('#070d1c')
_NIGHT_MID = _hex('#101c34')
_NIGHT_HOR = _hex('#1b2d4d')
_NIGHT_FAR = _hex('#111c30')
_NIGHT_NEAR = _hex('#0a0f18')

_FAJR_TOP = _hex('#0c152b')
_FAJR_MID = _hex('#1f2d4e')
_FAJR_HOR = _hex('#4a4a6a')
_FAJR_FAR = _hex('#1a243b')
_FAJR_NEAR = _hex('#0b1019')

_DAWN_TOP = _hex('#1f2c4c')
_DAWN_MID = _hex('#6f4d5e')
_DAWN_HOR = _hex('#e49658')
_DAWN_FAR = _hex('#352a38')
_DAWN_NEAR = _hex('#151218')

_MORN_TOP = _hex('#25507d')
_MORN_MID = _hex('#598ab2')
_MORN_HOR = _hex('#d1cdb9')
_MORN_FAR = _hex('#436075')
_MORN_NEAR = _hex('#111820')

_NOON_TOP = _hex('#1b548c')
_NOON_MID = _hex('#4889c0')
_NOON_HOR = _hex('#9bc4de')
_NOON_FAR = _hex('#39607e')
_NOON_NEAR = _hex('#0f1721')

_ASR_TOP = _hex('#1e4978')
_ASR_MID = _hex('#557ca4')
_ASR_HOR = _hex('#c5a78a')
_ASR_FAR = _hex('#394c62')
_ASR_NEAR = _hex('#13161e')

_SUNSET_TOP = _hex('#17213d')
_SUNSET_MID = _hex('#733a4e')
_SUNSET_HOR = _hex('#e8833e')
_SUNSET_FAR = _hex('#31202c')
_SUNSET_NEAR = _hex('#181316')

_DUSK_TOP = _hex('#0b1328')
_DUSK_MID = _hex('#232544')
_DUSK_HOR = _hex('#5a3949')
_DUSK_FAR = _hex('#1b1c2e')
_DUSK_NEAR = _hex('#0c0f16')

_GLOW_NONE = _hex('#182844')
_GLOW_DAWN = _hex('#f7a85c')
_GLOW_DAY = _hex('#fff1c2')
_GLOW_SUNSET = _hex('#ff8938')

_CLOUD_WHITE = _hex('#ffffff')
_CLOUD_DAWN = _hex('#ffcca3')
_CLOUD_SUNSET = _hex('#ff9e66')


def compute_sky_state(
    now: datetime.datetime,
    day_data: Optional[Dict[str, str]] = None,
) -> SkyState:
    """Compute smooth sky colors, celestial coordinates, and atmosphere for `now`."""
    data = day_data or {}
    fajr = parse_time_minutes(data.get('Fajr')) or (5 * 60 + 30)
    sunrise = parse_time_minutes(data.get('Chourouq')) or (7 * 60 + 0)
    dhuhr = parse_time_minutes(data.get('Dhuhr')) or (12 * 60 + 30)
    asr = parse_time_minutes(data.get('Asr')) or (15 * 60 + 15)
    sunset = parse_time_minutes(data.get('Maghrib')) or (17 * 60 + 45)
    isha = parse_time_minutes(data.get('Ishae')) or (19 * 60 + 0)

    sunrise = max(fajr + 25.0, sunrise)
    dhuhr = max(sunrise + 60.0, dhuhr)
    asr = max(dhuhr + 60.0, asr)
    sunset = max(asr + 45.0, sunset)
    isha = max(sunset + 35.0, isha)

    minute = now.hour * 60.0 + now.minute + now.second / 60.0 + now.microsecond / 60_000_000.0
    is_day = sunrise <= minute < sunset

    day_len = max(60.0, sunset - sunrise)
    sun_raw = (minute - sunrise) / day_len
    sun_progress = _clamp(sun_raw, 0.0, 1.0)

    night_len = max(60.0, (1440.0 - sunset) + sunrise)
    if minute >= sunset:
        night_elapsed = minute - sunset
    else:
        night_elapsed = (1440.0 - sunset) + minute
    moon_raw = night_elapsed / night_len
    moon_progress = _clamp(moon_raw, 0.0, 1.0)

    fade_min = 20.0
    if sunrise - fade_min <= minute <= sunset + fade_min:
        fade_in = _smoothstep((minute - (sunrise - fade_min)) / (fade_min * 1.8))
        fade_out = _smoothstep(((sunset + fade_min) - minute) / (fade_min * 1.8))
        sun_alpha = min(fade_in, fade_out)
    else:
        sun_alpha = 0.0

    if is_day:
        moon_alpha = 0.0
    else:
        if minute >= sunset:
            moon_alpha = _smoothstep((minute - sunset) / 22.0)
        else:
            moon_alpha = _smoothstep((sunrise - minute) / 22.0)

    sun_x, sun_y = _arc_position(sun_raw if sun_alpha > 0.0 else sun_progress)
    moon_x, moon_y = _arc_position(moon_raw if moon_alpha > 0.0 else moon_progress)

    morning_pt = sunrise + (dhuhr - sunrise) * 0.35
    noon_pt = dhuhr + (asr - dhuhr) * 0.15
    pre_sunset = max(asr + 20.0, sunset - 42.0)
    dusk_pt = sunset + (isha - sunset) * 0.55

    # (minute, top, mid, hor, glow_rgb, glow_a, star_a, cloud_a, cloud_tint, far_rgb, near_rgb, city_lights_a)
    keyframes = [
        (0.0,                   _NIGHT_TOP,  _NIGHT_MID,  _NIGHT_HOR,  _GLOW_NONE,   0.00, 1.00, 0.00, _CLOUD_WHITE,  _NIGHT_FAR,  _NIGHT_NEAR, 1.00),
        (max(0.0, fajr - 20.0), _NIGHT_TOP,  _NIGHT_MID,  _NIGHT_HOR,  _GLOW_NONE,   0.00, 1.00, 0.00, _CLOUD_WHITE,  _NIGHT_FAR,  _NIGHT_NEAR, 1.00),
        (fajr + 15.0,           _FAJR_TOP,   _FAJR_MID,   _FAJR_HOR,   _GLOW_DAWN,   0.26, 0.72, 0.12, _CLOUD_DAWN,   _FAJR_FAR,   _FAJR_NEAR,  0.90),
        (sunrise - 5.0,         _DAWN_TOP,   _DAWN_MID,   _DAWN_HOR,   _GLOW_DAWN,   0.62, 0.12, 0.55, _CLOUD_DAWN,   _DAWN_FAR,   _DAWN_NEAR,  0.55),
        (morning_pt,            _MORN_TOP,   _MORN_MID,   _MORN_HOR,   _GLOW_DAY,    0.30, 0.00, 0.88, _CLOUD_WHITE,  _MORN_FAR,   _MORN_NEAR,  0.00),
        (noon_pt,               _NOON_TOP,   _NOON_MID,   _NOON_HOR,   _GLOW_DAY,    0.16, 0.00, 0.92, _CLOUD_WHITE,  _NOON_FAR,   _NOON_NEAR,  0.00),
        (asr,                   _ASR_TOP,    _ASR_MID,    _ASR_HOR,    _GLOW_DAY,    0.26, 0.00, 0.86, _CLOUD_WHITE,  _ASR_FAR,    _ASR_NEAR,   0.08),
        (pre_sunset,            _SUNSET_TOP, _SUNSET_MID, _SUNSET_HOR, _GLOW_SUNSET, 0.62, 0.00, 0.72, _CLOUD_SUNSET, _SUNSET_FAR, _SUNSET_NEAR, 0.78),
        (sunset + 4.0,          _SUNSET_TOP, _SUNSET_MID, _SUNSET_HOR, _GLOW_SUNSET, 0.72, 0.15, 0.48, _CLOUD_SUNSET, _SUNSET_FAR, _SUNSET_NEAR, 0.95),
        (dusk_pt,               _DUSK_TOP,   _DUSK_MID,   _DUSK_HOR,   _GLOW_SUNSET, 0.25, 0.68, 0.12, _CLOUD_SUNSET, _DUSK_FAR,   _DUSK_NEAR,  1.00),
        (min(1440.0, isha + 20.0), _NIGHT_TOP, _NIGHT_MID, _NIGHT_HOR, _GLOW_NONE,   0.00, 1.00, 0.00, _CLOUD_WHITE,  _NIGHT_FAR,  _NIGHT_NEAR, 1.00),
        (1440.0,                _NIGHT_TOP,  _NIGHT_MID,  _NIGHT_HOR,  _GLOW_NONE,   0.00, 1.00, 0.00, _CLOUD_WHITE,  _NIGHT_FAR,  _NIGHT_NEAR, 1.00),
    ]
    keyframes.sort(key=lambda item: item[0])

    (
        sky_top,
        sky_mid,
        sky_horizon,
        glow_rgb,
        glow_alpha,
        star_alpha,
        cloud_alpha,
        cloud_tint,
        far_rgb,
        near_rgb,
        city_lights_alpha,
    ) = _interpolate_keyframes(minute, keyframes)

    return SkyState(
        minute_of_day=minute,
        is_day=is_day,
        sun_progress=sun_progress,
        moon_progress=moon_progress,
        sun_alpha=sun_alpha,
        moon_alpha=moon_alpha,
        sun_x_frac=sun_x,
        sun_y_frac=sun_y,
        moon_x_frac=moon_x,
        moon_y_frac=moon_y,
        sky_top=sky_top,
        sky_mid=sky_mid,
        sky_horizon=sky_horizon,
        horizon_glow_rgb=glow_rgb,
        horizon_glow_alpha=glow_alpha,
        star_alpha=star_alpha,
        cloud_alpha=cloud_alpha,
        cloud_tint=cloud_tint,
        moon_phase=_compute_moon_phase(now),
        far_skyline_rgb=far_rgb,
        near_skyline_rgb=near_rgb,
        city_lights_alpha=city_lights_alpha,
    )


def _top_rounded_rect_path(
    cr: cairo.Context,
    x: float,
    y: float,
    w: float,
    h: float,
    r_top: float,
    r_bottom: float = 0.0,
) -> None:
    r_top = min(r_top, w / 2.0, h / 2.0)
    r_bottom = min(r_bottom, w / 2.0, h / 2.0)
    cr.new_sub_path()
    cr.arc(x + w - r_top, y + r_top, r_top, -math.pi / 2.0, 0.0)
    if r_bottom > 0.0:
        cr.arc(x + w - r_bottom, y + h - r_bottom, r_bottom, 0.0, math.pi / 2.0)
        cr.arc(x + r_bottom, y + h - r_bottom, r_bottom, math.pi / 2.0, math.pi)
    else:
        cr.line_to(x + w, y + h)
        cr.line_to(x, y + h)
    cr.arc(x + r_top, y + r_top, r_top, math.pi, 3.0 * math.pi / 2.0)
    cr.close_path()


def _draw_geometric_filigree(cr: cairo.Context, width: float, height: float, rtl: bool = False) -> None:
    """Subtle Moroccan 8-point geometric star lattice watermark in the corner behind the badge."""
    cr.save()
    if rtl:
        cr.translate(width, 0.0)
        cr.scale(-1.0, 1.0)
    cr.set_source_rgba(1.0, 1.0, 1.0, 0.055)
    cr.set_line_width(0.8)
    step = 26.0
    for gx in range(0, int(width * 0.48), int(step)):
        for gy in range(0, int(height * 0.56), int(step)):
            dist = math.hypot(gx / (width * 0.48), gy / (height * 0.56))
            if dist > 1.0:
                continue
            alpha = 0.065 * (1.0 - dist)
            cr.set_source_rgba(0.90, 0.96, 1.0, alpha)
            cx = gx + 12.0
            cy = gy + 10.0
            r = 9.0
            # Two rotated squares forming an 8-point Islamic star
            for rot in (0.0, math.pi / 4.0):
                for idx in range(4):
                    ang = rot + idx * (math.pi / 2.0)
                    px = cx + math.cos(ang) * r
                    py = cy + math.sin(ang) * r
                    if idx == 0:
                        cr.move_to(px, py)
                    else:
                        cr.line_to(px, py)
                cr.close_path()
                cr.stroke()
    cr.restore()


def _draw_stars(cr: cairo.Context, width: float, height: float, state: SkyState, anim_time: float) -> None:
    if state.star_alpha <= 0.01:
        return
    for sx, sy, radius, base_alpha, speed, phase in STARS:
        twinkle = 0.60 + 0.40 * math.sin(anim_time * speed + phase)
        alpha = state.star_alpha * base_alpha * twinkle
        if alpha <= 0.02:
            continue
        px = sx * width
        py = sy * height
        if radius > 1.2 and alpha > 0.45:
            cr.set_source_rgba(0.84, 0.90, 1.0, alpha * 0.22)
            cr.arc(px, py, radius * 2.2, 0.0, math.tau)
            cr.fill()
        cr.set_source_rgba(0.93, 0.96, 1.0, alpha)
        cr.arc(px, py, radius, 0.0, math.tau)
        cr.fill()


def _draw_clouds(cr: cairo.Context, width: float, height: float, state: SkyState, anim_time: float) -> None:
    if state.cloud_alpha <= 0.01:
        return
    r, g, b = state.cloud_tint
    span = width + 150.0
    for base_x, y_frac, scale, speed, opacity, puffs in CLOUDS:
        cx = ((base_x * width + anim_time * speed) % span) - 75.0
        cy = y_frac * height
        alpha = state.cloud_alpha * opacity
        for dx, dy, rx, ry in puffs:
            cr.save()
            cr.translate(cx + dx * scale, cy + dy * scale)
            cr.scale(rx * scale, ry * scale)
            pat = cairo.RadialGradient(0.0, -0.15, 0.05, 0.0, 0.0, 1.0)
            pat.add_color_stop_rgba(0.0, r, g, b, alpha)
            pat.add_color_stop_rgba(0.55, r, g, b, alpha * 0.56)
            pat.add_color_stop_rgba(1.0, r, g, b, 0.0)
            cr.set_source(pat)
            cr.arc(0.0, 0.0, 1.0, 0.0, math.tau)
            cr.fill()
            cr.restore()


def _draw_sun(cr: cairo.Context, width: float, height: float, state: SkyState, anim_time: float) -> None:
    if state.sun_alpha <= 0.01:
        return
    cx = state.sun_x_frac * width
    cy = state.sun_y_frac * height
    a = state.sun_alpha
    pulse = 1.0 + 0.04 * math.sin(anim_time * 1.4)

    outer_r = 52.0 * pulse
    pat_outer = cairo.RadialGradient(cx, cy, 4.0, cx, cy, outer_r)
    pat_outer.add_color_stop_rgba(0.0, 1.0, 0.92, 0.68, 0.48 * a)
    pat_outer.add_color_stop_rgba(0.45, 1.0, 0.80, 0.48, 0.18 * a)
    pat_outer.add_color_stop_rgba(1.0, 1.0, 0.72, 0.36, 0.0)
    cr.set_source(pat_outer)
    cr.arc(cx, cy, outer_r, 0.0, math.tau)
    cr.fill()

    inner_r = 22.0 * pulse
    pat_inner = cairo.RadialGradient(cx, cy, 3.0, cx, cy, inner_r)
    pat_inner.add_color_stop_rgba(0.0, 1.0, 0.99, 0.92, 0.90 * a)
    pat_inner.add_color_stop_rgba(0.65, 1.0, 0.91, 0.68, 0.35 * a)
    pat_inner.add_color_stop_rgba(1.0, 1.0, 0.84, 0.52, 0.0)
    cr.set_source(pat_inner)
    cr.arc(cx, cy, inner_r, 0.0, math.tau)
    cr.fill()

    disc_r = 9.5
    pat_disc = cairo.RadialGradient(cx - 1.5, cy - 1.5, 1.0, cx, cy, disc_r)
    pat_disc.add_color_stop_rgba(0.0, 1.0, 1.0, 0.97, 1.0 * a)
    pat_disc.add_color_stop_rgba(0.75, 1.0, 0.95, 0.80, 0.98 * a)
    pat_disc.add_color_stop_rgba(1.0, 0.99, 0.86, 0.56, 0.92 * a)
    cr.set_source(pat_disc)
    cr.arc(cx, cy, disc_r, 0.0, math.tau)
    cr.fill()


def _draw_moon(cr: cairo.Context, width: float, height: float, state: SkyState, anim_time: float) -> None:
    if state.moon_alpha <= 0.01:
        return
    cx = state.moon_x_frac * width
    cy = state.moon_y_frac * height
    a = state.moon_alpha
    pulse = 1.0 + 0.035 * math.sin(anim_time * 1.1)

    outer_r = 46.0 * pulse
    pat_outer = cairo.RadialGradient(cx, cy, 5.0, cx, cy, outer_r)
    pat_outer.add_color_stop_rgba(0.0, 0.86, 0.92, 1.0, 0.30 * a)
    pat_outer.add_color_stop_rgba(0.45, 0.74, 0.84, 0.98, 0.12 * a)
    pat_outer.add_color_stop_rgba(1.0, 0.65, 0.76, 0.96, 0.0)
    cr.set_source(pat_outer)
    cr.arc(cx, cy, outer_r, 0.0, math.tau)
    cr.fill()

    inner_r = 21.0 * pulse
    pat_inner = cairo.RadialGradient(cx, cy, 7.0, cx, cy, inner_r)
    pat_inner.add_color_stop_rgba(0.0, 0.95, 0.97, 1.0, 0.56 * a)
    pat_inner.add_color_stop_rgba(0.6, 0.85, 0.91, 1.0, 0.22 * a)
    pat_inner.add_color_stop_rgba(1.0, 0.78, 0.86, 1.0, 0.0)
    cr.set_source(pat_inner)
    cr.arc(cx, cy, inner_r, 0.0, math.tau)
    cr.fill()

    disc_r = 11.2
    cr.save()
    cr.arc(cx, cy, disc_r, 0.0, math.tau)
    cr.clip()

    pat_body = cairo.RadialGradient(cx - 2.8, cy - 2.8, 1.5, cx, cy, disc_r * 1.15)
    pat_body.add_color_stop_rgba(0.0, 0.99, 0.99, 0.96, 1.0 * a)
    pat_body.add_color_stop_rgba(0.68, 0.92, 0.93, 0.89, 0.98 * a)
    pat_body.add_color_stop_rgba(1.0, 0.80, 0.83, 0.84, 0.95 * a)
    cr.set_source(pat_body)
    cr.arc(cx, cy, disc_r, 0.0, math.tau)
    cr.fill()

    for dx, dy, r_c, ca in ((-3.0, -2.2, 2.8, 0.11), (2.5, -1.0, 2.2, 0.09), (-0.7, 3.2, 2.5, 0.10)):
        cr.set_source_rgba(0.58, 0.63, 0.72, ca * a)
        cr.arc(cx + dx, cy + dy, r_c, 0.0, math.tau)
        cr.fill()

    phase_offset = math.cos(state.moon_phase * math.tau)
    shadow_shift = 1.68 - abs(phase_offset) * 0.50
    shadow_dir = -1.0 if state.moon_phase < 0.5 else 1.0
    sh_cx = cx + shadow_dir * disc_r * shadow_shift
    sh_cy = cy - 0.5
    sh_r = disc_r * 1.18
    pat_sh = cairo.RadialGradient(sh_cx, sh_cy, sh_r * 0.62, sh_cx, sh_cy, sh_r)
    pat_sh.add_color_stop_rgba(0.0, 0.07, 0.11, 0.22, 0.34 * a)
    pat_sh.add_color_stop_rgba(0.75, 0.07, 0.11, 0.22, 0.22 * a)
    pat_sh.add_color_stop_rgba(1.0, 0.07, 0.11, 0.22, 0.0)
    cr.set_source(pat_sh)
    cr.arc(sh_cx, sh_cy, sh_r, 0.0, math.tau)
    cr.fill()

    cr.restore()


def _draw_palm_tree(cr: cairo.Context, base_x: float, base_y: float, height_px: float, tilt: float = 1.0) -> None:
    """Draw a minimal curved Moroccan palm silhouette."""
    top_x = base_x + tilt * height_px * 0.14
    top_y = base_y - height_px

    cr.set_line_width(max(1.4, height_px * 0.09))
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.move_to(base_x, base_y)
    cr.curve_to(
        base_x + tilt * 1.2,
        base_y - height_px * 0.45,
        top_x - tilt * 1.0,
        top_y + height_px * 0.25,
        top_x,
        top_y,
    )
    cr.stroke()

    # 6 drooping palm fronds
    frond_len = height_px * 0.52
    angles = (-2.65, -2.15, -1.65, -1.05, -0.55, -0.15)
    cr.set_line_width(max(1.0, height_px * 0.055))
    for ang in angles:
        ex = top_x + math.cos(ang) * frond_len
        ey = top_y + math.sin(ang) * frond_len + frond_len * 0.34
        cx = top_x + math.cos(ang) * frond_len * 0.55
        cy = top_y + math.sin(ang) * frond_len * 0.72 - 1.2
        cr.move_to(top_x, top_y)
        cr.curve_to(cx, cy, cx, cy + 1.0, ex, ey)
        cr.stroke()


def _draw_waterfront_skyline(
    cr: cairo.Context,
    width: float,
    height: float,
    state: SkyState,
    anim_time: float,
    rtl: bool = False,
) -> None:
    """Draw Bouregreg / Salé waterfront mosque, illuminated Hassan II minaret, palms, and water."""
    water_y = height * 0.855
    lights = state.city_lights_alpha

    cr.save()
    if rtl:
        cr.translate(width, 0.0)
        cr.scale(-1.0, 1.0)

    # 1. Reflective Waterfront Strip
    water_grad = cairo.LinearGradient(0.0, water_y, 0.0, height)
    hr, hg, hb = state.sky_horizon
    tr, tg, tb = state.sky_top
    water_grad.add_color_stop_rgb(0.0, hr * 0.48, hg * 0.46, hb * 0.50)
    water_grad.add_color_stop_rgb(0.45, tr * 0.52, tg * 0.54, tb * 0.62)
    water_grad.add_color_stop_rgb(1.0, 0.04, 0.06, 0.09)
    cr.set_source(water_grad)
    cr.rectangle(0.0, water_y, width, height - water_y)
    cr.fill()

    # Subtle animated water shimmer ripples under sun/moon and waterfront lights
    cel_x = (state.sun_x_frac if state.sun_alpha >= state.moon_alpha else state.moon_x_frac) * width
    cel_a = max(state.sun_alpha, state.moon_alpha)
    if cel_a > 0.05:
        if state.sun_alpha >= state.moon_alpha:
            rr, rg, rb = (1.0, 0.82, 0.48)
        else:
            rr, rg, rb = (0.78, 0.88, 1.0)
        for idx in range(7):
            frac = idx / 6.0
            ry = water_y + 2.5 + frac * (height - water_y - 4.0)
            rw = (28.0 - frac * 14.0) + 4.0 * math.sin(anim_time * 1.8 + idx * 1.1)
            dx = 2.5 * math.sin(anim_time * 1.3 + idx * 1.7)
            cr.set_source_rgba(rr, rg, rb, (0.34 - frac * 0.22) * cel_a)
            cr.set_line_width(1.3)
            cr.move_to(cel_x - rw / 2.0 + dx, ry)
            cr.line_to(cel_x + rw / 2.0 + dx, ry)
            cr.stroke()

    # 2. Distant hazy Salé skyline ridge
    fr, fg, fb = state.far_skyline_rgb
    cr.set_source_rgba(fr, fg, fb, 0.55)
    cr.move_to(0.0, water_y)
    far_pts = (
        (0.00, -4.0), (0.35, -4.0), (0.38, -7.0), (0.48, -7.0),
        (0.50, -10.0), (0.62, -10.0), (0.64, -8.0), (0.94, -8.0), (1.00, -6.0),
    )
    for xf, dy in far_pts:
        cr.line_to(xf * width, water_y + dy)
    cr.line_to(width, water_y)
    cr.close_path()
    cr.fill()

    # 3. Crisp Waterfront Embankment & Moroccan Mosque Complex on Right
    nr, ng, nb = state.near_skyline_rgb
    # Subtle warm sandstone tint when lit by sunset/dusk lights
    wall_r = _lerp(nr, 0.24, lights * 0.35)
    wall_g = _lerp(ng, 0.17, lights * 0.35)
    wall_b = _lerp(nb, 0.13, lights * 0.35)

    # Low seawall / promenade across whole width
    cr.set_source_rgba(nr, ng, nb, 0.96)
    cr.rectangle(0.0, water_y - 3.5, width, 4.5)
    cr.fill()

    # Left & mid coastal silhouette buildings
    cr.move_to(0.32 * width, water_y)
    coastal = (
        (0.34, -5.0), (0.40, -5.0), (0.40, -8.0), (0.46, -8.0), (0.46, -5.0),
        (0.51, -5.0), (0.51, -9.0), (0.58, -9.0), (0.58, -6.0), (0.66, -6.0),
    )
    for xf, dy in coastal:
        cr.line_to(xf * width, water_y + dy)
    cr.line_to(0.66 * width, water_y)
    cr.close_path()
    cr.fill()

    # Mosque Prayer Hall on Right (x = 0.69 .. 0.92)
    hall_x = width * 0.685
    hall_w = width * 0.235
    hall_h = 24.0
    hall_top = water_y - hall_h
    cr.set_source_rgba(wall_r, wall_g, wall_b, 0.98)
    cr.rectangle(hall_x, hall_top, hall_w, hall_h)
    cr.fill()
    # Decorative crenelated roofline along mosque hall
    cr.rectangle(hall_x - 1.0, hall_top - 2.0, hall_w + 2.0, 2.5)
    cr.fill()

    # Secondary adjacent pavilion on far right (x = 0.91 .. 1.00)
    cr.set_source_rgba(nr, ng, nb, 0.98)
    cr.rectangle(width * 0.91, water_y - 16.0, width * 0.095, 16.5)
    cr.fill()

    # Iconic Tall Hassan II / Salé Square Minaret (x = 0.785)
    min_cx = width * 0.785
    shaft_w = 13.5
    shaft_top = height * 0.24
    # Main tower shaft with subtle sandstone gradient
    tower_grad = cairo.LinearGradient(min_cx - shaft_w / 2.0, 0.0, min_cx + shaft_w / 2.0, 0.0)
    tower_grad.add_color_stop_rgba(0.0, wall_r * 1.15, wall_g * 1.08, wall_b * 1.0, 0.99)
    tower_grad.add_color_stop_rgba(1.0, nr * 0.85, ng * 0.85, nb * 0.90, 0.99)
    cr.set_source(tower_grad)
    cr.rectangle(min_cx - shaft_w / 2.0, shaft_top, shaft_w, water_y - shaft_top)
    cr.fill()

    # Cornice gallery band
    cr.set_source_rgba(nr, ng, nb, 0.99)
    cr.rectangle(min_cx - (shaft_w + 3.2) / 2.0, shaft_top - 2.4, shaft_w + 3.2, 3.0)
    cr.fill()

    # Upper lantern room
    lantern_w = 8.4
    lantern_h = 10.5
    lantern_top = shaft_top - 2.4 - lantern_h
    cr.set_source_rgba(wall_r, wall_g, wall_b, 0.99)
    cr.rectangle(min_cx - lantern_w / 2.0, lantern_top, lantern_w, lantern_h + 1.0)
    cr.fill()

    # Emerald illuminated minaret lantern crown (signature Hassan II green light!)
    emerald_glow = 0.28 + 0.72 * lights
    pat_em = cairo.RadialGradient(min_cx, lantern_top + lantern_h * 0.5, 1.0, min_cx, lantern_top + lantern_h * 0.5, 18.0)
    pat_em.add_color_stop_rgba(0.0, 0.24, 0.88, 0.62, 0.52 * emerald_glow)
    pat_em.add_color_stop_rgba(0.55, 0.16, 0.74, 0.50, 0.18 * emerald_glow)
    pat_em.add_color_stop_rgba(1.0, 0.10, 0.60, 0.42, 0.0)
    cr.set_source(pat_em)
    cr.arc(min_cx, lantern_top + lantern_h * 0.5, 18.0, 0.0, math.tau)
    cr.fill()

    # Crisp emerald lantern band & arched slit
    cr.set_source_rgba(0.28, 0.90, 0.65, 0.78 * emerald_glow)
    cr.rectangle(min_cx - lantern_w * 0.36, lantern_top + 2.2, lantern_w * 0.72, 4.8)
    cr.fill()

    # Minaret cap dome (Qubba) & Jamur spire
    cr.set_source_rgba(nr, ng, nb, 0.99)
    cr.new_sub_path()
    cr.arc(min_cx, lantern_top + 0.5, lantern_w / 2.0, math.pi, math.tau)
    cr.close_path()
    cr.fill()
    spire_base = lantern_top - lantern_w / 2.0 + 0.5
    cr.set_line_width(1.2)
    cr.move_to(min_cx, spire_base)
    cr.line_to(min_cx, spire_base - 8.0)
    cr.stroke()
    for dy, rad in ((2.0, 1.3), (4.4, 1.0), (6.5, 0.7)):
        cr.arc(min_cx, spire_base - dy, rad, 0.0, math.tau)
        cr.fill()

    # 4. Warm Illuminated Mosque Arches & Promenade Pinpoint Lights (dusk/night)
    if lights > 0.04:
        # Warm golden mosque hall windows
        for i in range(5):
            wx = hall_x + 7.0 + i * (hall_w - 14.0) / 4.0
            wy = hall_top + 9.0
            cr.set_source_rgba(1.0, 0.80, 0.44, 0.72 * lights)
            cr.arc(wx, wy, 2.0, math.pi, math.tau)
            cr.rectangle(wx - 2.0, wy, 4.0, 5.5)
            cr.fill()

        # Subtle warm vertical slit windows on minaret shaft
        for wy_frac in (0.42, 0.56, 0.70):
            cr.set_source_rgba(1.0, 0.84, 0.52, 0.52 * lights)
            cr.rectangle(min_cx - 1.1, height * wy_frac, 2.2, 4.5)
            cr.fill()

        # Tiny glowing waterfront streetlamps + vertical reflections in water
        lamp_xs = (0.43, 0.50, 0.57, 0.64, 0.72, 0.83, 0.90, 0.96)
        for idx, lxf in enumerate(lamp_xs):
            lx = lxf * width
            ly = water_y - 3.2
            tw = 0.88 + 0.12 * math.sin(anim_time * 2.1 + idx * 1.4)
            # Lamp glow
            pat_l = cairo.RadialGradient(lx, ly, 0.4, lx, ly, 5.0)
            pat_l.add_color_stop_rgba(0.0, 1.0, 0.88, 0.56, 0.88 * lights * tw)
            pat_l.add_color_stop_rgba(1.0, 1.0, 0.72, 0.34, 0.0)
            cr.set_source(pat_l)
            cr.arc(lx, ly, 5.0, 0.0, math.tau)
            cr.fill()

            # Shimmering reflection streak on water right below each light
            for s in range(3):
                sy = water_y + 3.0 + s * 5.2
                sw = (4.8 - s * 1.1) + 1.2 * math.sin(anim_time * 2.2 + idx + s)
                cr.set_source_rgba(1.0, 0.78, 0.42, (0.42 - s * 0.11) * lights * tw)
                cr.set_line_width(1.25)
                cr.move_to(lx - sw / 2.0, sy)
                cr.line_to(lx + sw / 2.0, sy)
                cr.stroke()

    # 5. Palm Tree Silhouettes along the Moroccan Waterfront
    cr.set_source_rgba(nr * 0.85, ng * 0.85, nb * 0.90, 0.98)
    _draw_palm_tree(cr, width * 0.655, water_y, 24.0, tilt=-0.7)
    _draw_palm_tree(cr, width * 0.595, water_y, 17.0, tilt=0.6)
    _draw_palm_tree(cr, width * 0.862, water_y, 21.0, tilt=0.8)

    cr.restore()


def render_sky_scene(
    cr: cairo.Context,
    width: float,
    height: float,
    state: SkyState,
    anim_time: float = 0.0,
    is_iqama: bool = False,
    rtl: bool = False,
    corner_radius: float = 17.0,
    bottom_radius: float = 0.0,
    hover_x: float = 0.5,
    hover_y: float = 0.5,
    hover_alpha: float = 0.0,
) -> None:
    """Render the complete animated Moroccan waterfront sky onto any Cairo context."""
    if width <= 2 or height <= 2:
        return

    cr.save()
    _top_rounded_rect_path(cr, 0.0, 0.0, width, height, corner_radius, bottom_radius)
    cr.clip()

    # 1. Sky vertical gradient
    grad = cairo.LinearGradient(0.0, 0.0, 0.0, height * 0.86)
    grad.add_color_stop_rgb(0.0, *state.sky_top)
    grad.add_color_stop_rgb(0.52, *state.sky_mid)
    grad.add_color_stop_rgb(1.0, *state.sky_horizon)
    cr.set_source(grad)
    cr.rectangle(0.0, 0.0, width, height)
    cr.fill()

    # 2. Warm horizon atmospheric glow
    if state.horizon_glow_alpha > 0.01:
        glow_x = (state.sun_x_frac if not rtl else (1.0 - state.sun_x_frac)) * width
        glow_y = height * 0.82
        gr, gg, gb = state.horizon_glow_rgb
        pat_h = cairo.RadialGradient(glow_x, glow_y, 8.0, glow_x, glow_y, width * 0.68)
        pat_h.add_color_stop_rgba(0.0, gr, gg, gb, state.horizon_glow_alpha)
        pat_h.add_color_stop_rgba(0.55, gr, gg, gb, state.horizon_glow_alpha * 0.36)
        pat_h.add_color_stop_rgba(1.0, gr, gg, gb, 0.0)
        cr.set_source(pat_h)
        cr.rectangle(0.0, 0.0, width, height)
        cr.fill()

    # 3. Subtle Moroccan geometric filigree in corner behind badge
    _draw_geometric_filigree(cr, width, height, rtl=rtl)

    # 4. Twinkling night stars
    _draw_stars(cr, width, height, state, anim_time)

    # 5. Sun & Moon along right-side celestial arc
    draw_state = state
    if rtl:
        draw_state = SkyState(
            **{
                **state.__dict__,
                'sun_x_frac': 1.0 - state.sun_x_frac,
                'moon_x_frac': 1.0 - state.moon_x_frac,
            }
        )
    _draw_sun(cr, width, height, draw_state, anim_time)
    _draw_moon(cr, width, height, draw_state, anim_time)

    # 6. Soft drifting clouds
    _draw_clouds(cr, width, height, state, anim_time)

    # 7. Moroccan waterfront mosque, illuminated minaret, palms, and shimmering water
    _draw_waterfront_skyline(cr, width, height, state, anim_time, rtl=rtl)

    # 8. Soft directional readability scrim behind left-stacked hero text (mirrored in RTL)
    scrim_start_x = width if rtl else 0.0
    scrim_end_x = 0.0 if rtl else width
    scrim = cairo.LinearGradient(scrim_start_x, 0.0, scrim_end_x, 0.0)
    base_scrim = 0.64 if state.is_day else 0.50
    scrim.add_color_stop_rgba(0.0, 0.03, 0.05, 0.09, base_scrim)
    scrim.add_color_stop_rgba(0.45, 0.03, 0.05, 0.09, base_scrim * 0.52)
    scrim.add_color_stop_rgba(0.76, 0.03, 0.05, 0.09, 0.0)
    cr.set_source(scrim)
    cr.rectangle(0.0, 0.0, width, height)
    cr.fill()

    # 9. Subtle Iqama crimson wash when Iqama countdown is active
    if is_iqama:
        iq_wash = cairo.LinearGradient(0.0, 0.0, 0.0, height)
        iq_wash.add_color_stop_rgba(0.0, 0.82, 0.14, 0.18, 0.28)
        iq_wash.add_color_stop_rgba(0.55, 0.60, 0.09, 0.13, 0.10)
        iq_wash.add_color_stop_rgba(1.0, 0.82, 0.14, 0.18, 0.22)
        cr.set_source(iq_wash)
        cr.rectangle(0.0, 0.0, width, height)
        cr.fill()

    # 10. Interactive 3D Neo-Glass cursor spotlight & top specular rim bevel
    if hover_alpha > 0.01:
        sx = max(0.0, min(1.0, hover_x)) * width
        sy = max(0.0, min(1.0, hover_y)) * height
        spot = cairo.RadialGradient(sx, sy, 4.0, sx, sy, width * 0.55)
        if is_iqama:
            spot.add_color_stop_rgba(0.0, 0.98, 0.55, 0.55, 0.14 * hover_alpha)
        else:
            spot.add_color_stop_rgba(0.0, 0.34, 0.88, 0.68, 0.13 * hover_alpha)
        spot.add_color_stop_rgba(0.6, 1.0, 1.0, 1.0, 0.03 * hover_alpha)
        spot.add_color_stop_rgba(1.0, 0.0, 0.0, 0.0, 0.0)
        cr.set_source(spot)
        cr.rectangle(0.0, 0.0, width, height)
        cr.fill()

    rim = cairo.LinearGradient(0.0, 0.0, 0.0, 16.0)
    rim.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.16)
    rim.add_color_stop_rgba(1.0, 1.0, 1.0, 1.0, 0.0)
    cr.set_source(rim)
    cr.rectangle(0.0, 0.0, width, 16.0)
    cr.fill()

    cr.restore()


_DrawingAreaBase = Gtk.DrawingArea if Gtk is not None else object


class SkyHeroCanvas(_DrawingAreaBase):
    """Live animated Cairo sky canvas that runs at ~30 FPS only while visible."""

    def __init__(self, height: int = 166) -> None:
        super().__init__()
        self.set_size_request(-1, height)
        self.set_hexpand(True)
        if Gdk is not None:
            self.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self._now: datetime.datetime = datetime.datetime.now()
        self._day_data: Optional[Dict[str, str]] = None
        self._is_iqama: bool = False
        self._rtl: bool = False
        self._animations_enabled: bool = True
        self._hover_x: float = 0.5
        self._hover_y: float = 0.5
        self._hover_alpha: float = 0.0
        self._state: SkyState = compute_sky_state(self._now, self._day_data)
        self._start_mono: float = time.monotonic()
        self._anim_source_id: Optional[int] = None

        self.connect('draw', self._on_draw)
        self.connect('motion-notify-event', self._on_motion)
        self.connect('leave-notify-event', self._on_leave)
        self.connect('map', self._on_map)
        self.connect('unmap', self._on_unmap)
        self.connect('destroy', self._on_unmap)

    def set_animations_enabled(self, enabled: bool) -> None:
        self._animations_enabled = bool(enabled)
        if not self._animations_enabled:
            self._hover_alpha = 0.0
            if self._anim_source_id is not None:
                GLib.source_remove(self._anim_source_id)
                self._anim_source_id = None
            self.queue_draw()
        elif self.get_mapped() and self._anim_source_id is None:
            self._anim_source_id = GLib.timeout_add(33, self._on_anim_tick)

    def _on_motion(self, _widget, event) -> bool:
        if not self._animations_enabled:
            return False
        alloc = self.get_allocation()
        if alloc.width > 0 and alloc.height > 0:
            self._hover_x = max(0.0, min(1.0, event.x / alloc.width))
            self._hover_y = max(0.0, min(1.0, event.y / alloc.height))
            self._hover_alpha = 1.0
            self.queue_draw()
        return False

    def _on_leave(self, *_args) -> bool:
        self._hover_alpha = 0.0
        self.queue_draw()
        return False

    def update_scene(
        self,
        now: datetime.datetime,
        day_data: Optional[Dict[str, str]],
        is_iqama: bool = False,
        rtl: bool = False,
    ) -> None:
        self._now = now
        self._day_data = day_data
        self._is_iqama = is_iqama
        self._rtl = rtl
        self._state = compute_sky_state(now, day_data)
        self.queue_draw()

    def _on_map(self, *_args) -> None:
        if self._animations_enabled and self._anim_source_id is None:
            self._anim_source_id = GLib.timeout_add(33, self._on_anim_tick)

    def _on_unmap(self, *_args) -> None:
        if self._anim_source_id is not None:
            GLib.source_remove(self._anim_source_id)
            self._anim_source_id = None

    def _on_anim_tick(self) -> bool:
        if not self.get_mapped():
            self._anim_source_id = None
            return False
        self.queue_draw()
        return True

    def _on_draw(self, _widget: Gtk.Widget, cr: cairo.Context) -> bool:
        alloc = self.get_allocation()
        anim_time = (time.monotonic() - self._start_mono) if self._animations_enabled else 0.0
        render_sky_scene(
            cr=cr,
            width=float(alloc.width),
            height=float(alloc.height),
            state=self._state,
            anim_time=anim_time,
            is_iqama=self._is_iqama,
            rtl=self._rtl,
            corner_radius=17.0,
            bottom_radius=0.0,
            hover_x=self._hover_x,
            hover_y=self._hover_y,
            hover_alpha=self._hover_alpha,
        )
        return False
