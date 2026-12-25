"""Centralized dark slate & emerald GTK3 stylesheet and icon helpers."""

import os
import re
from typing import Optional

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import Gdk, GdkPixbuf, Gtk

from salat_widget.constants import DEFAULT_ICON_PATH, RED_ICON_PATH

_SVG_PIXBUF_CACHE = {}

_CALENDAR_SVG = (
    '<svg width="16" height="16" viewBox="0 0 18 18" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<rect x="2.25" y="3.5" width="13.5" height="12.25" rx="2.2" stroke="{color}" stroke-width="1.45"/>'
    '<path d="M5.75 2.0V4.75M12.25 2.0V4.75M2.25 7.25H15.75" stroke="{color}" stroke-width="1.45" stroke-linecap="round"/>'
    '<circle cx="6.25" cy="10.5" r="0.85" fill="{color}"/>'
    '<circle cx="9.0" cy="10.5" r="0.85" fill="{color}"/>'
    '<circle cx="11.75" cy="10.5" r="0.85" fill="{color}"/>'
    '<circle cx="6.25" cy="13.0" r="0.85" fill="{color}"/>'
    '<circle cx="9.0" cy="13.0" r="0.85" fill="{color}"/>'
    '</svg>'
)

_LOCATION_PIN_SVG = (
    '<svg width="12" height="12" viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<path d="M8 1.6C5.24 1.6 3 3.84 3 6.6C3 10.2 8 14.6 8 14.6C8 14.6 13 10.2 13 6.6C13 3.84 10.76 1.6 8 1.6Z" '
    'fill="{color}" fill-opacity="0.22" stroke="{color}" stroke-width="1.45" stroke-linejoin="round"/>'
    '<circle cx="8" cy="6.6" r="1.7" fill="{color}"/>'
    '</svg>'
)

_CLOCK_SVG = (
    '<svg width="12" height="12" viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<circle cx="8" cy="8" r="6.1" stroke="{color}" stroke-width="1.5"/>'
    '<path d="M8 4.6V8.2L10.4 9.6" stroke="{color}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>'
    '</svg>'
)

_MOSQUE_GLYPH_SVG = (
    '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<path d="M12 3.2C11.4 4.5 9.2 6.0 7.6 8.4C7.0 9.3 6.8 10.4 6.8 11.4H17.2C17.2 10.4 17.0 9.3 16.4 8.4C14.8 6.0 12.6 4.5 12 3.2Z" fill="{color}"/>'
    '<rect x="6.5" y="12.2" width="11" height="8.2" rx="1" fill="{color}"/>'
    '<path d="M10.2 20.4V16.2C10.2 15.1 11.0 14.3 12 14.3C13.0 14.3 13.8 15.1 13.8 16.2V20.4H10.2Z" fill="#091d16"/>'
    '<rect x="3.2" y="10.2" width="2.1" height="10.2" rx="0.7" fill="{color}"/>'
    '<path d="M4.25 7.4L5.3 9.7H3.2L4.25 7.4Z" fill="{color}"/>'
    '<rect x="18.7" y="10.2" width="2.1" height="10.2" rx="0.7" fill="{color}"/>'
    '<path d="M19.75 7.4L20.8 9.7H18.7L19.75 7.4Z" fill="{color}"/>'
    '</svg>'
)

_PRAYER_SVGS = {
    'Fajr': (
        '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">'
        '<path d="M3.5 17.5H20.5" stroke="{c1}" stroke-width="1.8" stroke-linecap="round"/>'
        '<path d="M7.2 17.5A4.8 4.8 0 0 1 16.8 17.5Z" fill="{c1}"/>'
        '<path d="M12 6.5V9.3M6.2 9.4L8.1 11.3M17.8 9.4L15.9 11.3M4.2 14.2H6.4M17.6 14.2H19.8" '
        'stroke="{c1}" stroke-width="1.7" stroke-linecap="round"/>'
        '</svg>'
    ),
    'Chourouq': (
        '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">'
        '<circle cx="12" cy="12" r="4.3" fill="{c1}"/>'
        '<path d="M12 3.5V5.8M12 18.2V20.5M3.5 12H5.8M18.2 12H20.5'
        'M6.0 6.0L7.6 7.6M16.4 16.4L18.0 18.0M18.0 6.0L16.4 7.6M7.6 16.4L6.0 18.0" '
        'stroke="{c1}" stroke-width="1.8" stroke-linecap="round"/>'
        '</svg>'
    ),
    'Dhuhr': (
        '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">'
        '<circle cx="12" cy="12" r="4.8" fill="{c1}"/>'
        '<path d="M12 3.0V5.4M12 18.6V21.0M3.0 12H5.4M18.6 12H21.0'
        'M5.6 5.6L7.3 7.3M16.7 16.7L18.4 18.4M18.4 5.6L16.7 7.3M7.3 16.7L5.6 18.4" '
        'stroke="{c1}" stroke-width="1.9" stroke-linecap="round"/>'
        '</svg>'
    ),
    'Asr': (
        '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">'
        '<circle cx="9.6" cy="10.6" r="3.6" fill="{c1}"/>'
        '<path d="M9.6 4.4V6.0M4.0 10.6H5.6M5.5 6.5L6.7 7.7M13.7 6.5L12.5 7.7" '
        'stroke="{c1}" stroke-width="1.6" stroke-linecap="round"/>'
        '<path d="M9.8 18.4H17.6C19.3 18.4 20.5 17.2 20.5 15.6C20.5 14.1 19.4 12.9 17.9 12.8'
        'C17.4 10.9 15.7 9.6 13.7 9.6C11.4 9.6 9.6 11.4 9.5 13.7C8.2 14.0 7.3 15.0 7.3 16.3'
        'C7.3 17.5 8.4 18.4 9.8 18.4Z" fill="{c2}"/>'
        '</svg>'
    ),
    'Maghrib': _MOSQUE_GLYPH_SVG.replace('{color}', '{c1}'),
    'Ishae': (
        '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">'
        '<path d="M18.2 14.8A6.9 6.9 0 0 1 9.2 5.8A7.2 7.2 0 1 0 18.2 14.8Z" fill="{c1}"/>'
        '</svg>'
    ),
}

_SUNRISE_BADGE_SVG = (
    '<svg width="16" height="16" viewBox="0 0 20 20" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<path d="M2.5 15.2H17.5" stroke="{color}" stroke-width="1.6" stroke-linecap="round"/>'
    '<path d="M5.8 15.2A4.2 4.2 0 0 1 14.2 15.2Z" fill="{color}"/>'
    '<path d="M10 4.6V7.4M4.8 7.6L6.6 9.4M15.2 7.6L13.4 9.4" stroke="{color}" stroke-width="1.5" stroke-linecap="round"/>'
    '</svg>'
)

_SUNSET_BADGE_SVG = (
    '<svg width="16" height="16" viewBox="0 0 20 20" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<path d="M2.5 15.8H17.5" stroke="{color}" stroke-width="1.5" stroke-linecap="round"/>'
    '<path d="M10 6.0C8.4 7.3 6.8 9.0 6.8 11.0H13.2C13.2 9.0 11.6 7.3 10 6.0Z" fill="{color}"/>'
    '<rect x="6.8" y="11.3" width="6.4" height="4.4" fill="{color}"/>'
    '<path d="M8.9 15.7V13.4C8.9 12.8 9.4 12.3 10 12.3C10.6 12.3 11.1 12.8 11.1 13.4V15.7Z" fill="#0c1016"/>'
    '<path d="M4.5 9.2L5.5 10.6H3.5L4.5 9.2ZM15.5 9.2L16.5 10.6H14.5L15.5 9.2Z" fill="{color}"/>'
    '<rect x="3.9" y="10.8" width="1.2" height="4.9" fill="{color}"/>'
    '<rect x="14.9" y="10.8" width="1.2" height="4.9" fill="{color}"/>'
    '</svg>'
)

_UPDATE_AVAILABLE_SVG = (
    '<svg width="18" height="18" viewBox="0 0 20 20" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<path d="M10 3.2V11.8M10 11.8L6.6 8.4M10 11.8L13.4 8.4" stroke="{color}" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"/>'
    '<path d="M4.2 13.6V14.6C4.2 15.4 4.9 16.0 5.7 16.0H14.3C15.1 16.0 15.8 15.4 15.8 14.6V13.6" stroke="{color}" stroke-width="1.65" stroke-linecap="round"/>'
    '<circle cx="15.8" cy="4.2" r="2.3" fill="#22c55e" stroke="#090b0f" stroke-width="1.0"/>'
    '</svg>'
)

_EXTERNAL_LINK_SVG = (
    '<svg width="13" height="13" viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<path d="M6.5 3.2H3.6C2.8 3.2 2.2 3.8 2.2 4.6V12.4C2.2 13.2 2.8 13.8 3.6 13.8H11.4C12.2 13.8 12.8 13.2 12.8 12.4V9.5" stroke="{color}" stroke-width="1.4" stroke-linecap="round"/>'
    '<path d="M9.5 2.2H13.8V6.5M13.6 2.4L7.8 8.2" stroke="{color}" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>'
    '</svg>'
)

_BOOK_SVG = (
    '<svg width="15" height="15" viewBox="0 0 20 20" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<path d="M4.2 3.8C4.2 3.1 4.8 2.5 5.5 2.5H14.5C15.2 2.5 15.8 3.1 15.8 3.8V16.8L10 13.6L4.2 16.8V3.8Z" '
    'fill="{color}" fill-opacity="0.22" stroke="{color}" stroke-width="1.5" stroke-linejoin="round"/>'
    '</svg>'
)

_SUN_SVG = (
    '<svg width="14" height="14" viewBox="0 0 20 20" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<circle cx="10" cy="10" r="3.4" stroke="{color}" stroke-width="1.5"/>'
    '<path d="M10 2.6V4.4M10 15.6V17.4M2.6 10H4.4M15.6 10H17.4'
    'M4.8 4.8L6.1 6.1M13.9 13.9L15.2 15.2M15.2 4.8L13.9 6.1M6.1 13.9L4.8 15.2" '
    'stroke="{color}" stroke-width="1.5" stroke-linecap="round"/>'
    '</svg>'
)

_MOON_SVG = (
    '<svg width="14" height="14" viewBox="0 0 20 20" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<path d="M14.8 12.6A5.6 5.6 0 0 1 7.4 5.2A5.8 5.8 0 1 0 14.8 12.6Z" '
    'fill="{color}" fill-opacity="0.25" stroke="{color}" stroke-width="1.45" stroke-linejoin="round"/>'
    '</svg>'
)

_FLAME_SVG = (
    '<svg width="14" height="14" viewBox="0 0 20 20" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<path d="M10.4 2.4C10.8 5.4 8.2 6.8 8.2 9.4C8.2 10.7 9.1 11.6 10.2 11.6C11.5 11.6 12.4 10.5 12.4 9.0'
    'C12.4 8.1 12.1 7.3 11.7 6.7C13.8 7.8 15.2 9.8 15.2 12.1C15.2 15.1 12.9 17.5 10.0 17.5'
    'C7.1 17.5 4.8 15.1 4.8 12.1C4.8 8.8 7.4 5.6 10.4 2.4Z" '
    'fill="{color}" fill-opacity="0.88"/>'
    '</svg>'
)

_INFO_SVG = (
    '<svg width="13" height="13" viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<circle cx="8" cy="8" r="6.2" stroke="{color}" stroke-width="1.35"/>'
    '<circle cx="8" cy="5.2" r="0.85" fill="{color}"/>'
    '<path d="M8 7.4V11.2" stroke="{color}" stroke-width="1.45" stroke-linecap="round"/>'
    '</svg>'
)

APP_CSS = b"""
* {
    font-family: "Ubuntu", "Noto Sans Arabic", "Inter", "Cantarell", "DejaVu Sans", sans-serif;
}

window.salat-transparent {
    background-color: transparent;
}

window.salat-settings-window {
    background-color: #0f141b;
    color: #f1f5f9;
}

/* Floating Pill - 3D Dynamic Island Capsule */
.salat-pill {
    background-image: linear-gradient(180deg, #121722 0%, #07090e 100%);
    border: 1px solid rgba(255, 255, 255, 0.15);
    border-radius: 999px;
    padding: 5px 14px;
    color: #f8fafc;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.12), 0 4px 12px rgba(0, 0, 0, 0.45);
    transition: all 160ms ease;
}

.salat-pill:hover,
.salat-pill.salat-pill-hover {
    background-image: linear-gradient(180deg, #171e2c 0%, #0c1018 100%);
    border-color: rgba(16, 185, 129, 0.72);
    box-shadow: inset 0 1px 0 rgba(52, 211, 153, 0.22), 0 4px 14px rgba(16, 185, 129, 0.20);
}

.salat-pill.top-bar-mode {
    background-image: linear-gradient(180deg, #121722 0%, #07090e 100%);
    border: 1px solid rgba(255, 255, 255, 0.15);
    border-radius: 999px;
    padding: 1px 11px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.10), 0 2px 6px rgba(0, 0, 0, 0.40);
}

.salat-pill.top-bar-mode:hover,
.salat-pill.top-bar-mode.salat-pill-hover {
    background-image: linear-gradient(180deg, #171e2c 0%, #0c1018 100%);
    border-color: rgba(16, 185, 129, 0.78);
}

.salat-pill.iqama-mode {
    background-image: linear-gradient(180deg, #35131a 0%, #1c0a0e 100%);
    border: 1px solid #ef4444;
    box-shadow: inset 0 1px 0 rgba(248, 113, 113, 0.25), 0 4px 14px rgba(239, 68, 68, 0.25);
}

.salat-pill.iqama-mode:hover,
.salat-pill.iqama-mode.salat-pill-hover {
    background-image: linear-gradient(180deg, #421821 0%, #260d12 100%);
    border-color: #f87171;
}

.salat-pill-name {
    font-weight: 700;
    font-size: 12.5px;
    color: #34d399;
}

.salat-pill.top-bar-mode .salat-pill-name {
    font-size: 11.5px;
}

.salat-pill.iqama-mode .salat-pill-name {
    color: #f87171;
}

.salat-pill-sep {
    color: #475569;
    font-size: 11px;
}

.salat-pill-time {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-weight: 700;
    font-size: 12.5px;
    color: #f8fafc;
}

.salat-pill.top-bar-mode .salat-pill-time {
    font-size: 11.5px;
}

/* Popup & Dynamic Island Surfaces */
.salat-card {
    background-color: #090b0f;
    border: 1px solid rgba(255, 255, 255, 0.11);
    border-radius: 26px;
    padding: 16px 16px 13px 16px;
    color: #f1f5f9;
}

.salat-island-shell {
    background-image: linear-gradient(180deg, #0d1118 0%, #07090d 100%);
    border: 1px solid rgba(255, 255, 255, 0.12);
    border-radius: 26px;
    color: #f1f5f9;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.10), 0 14px 36px rgba(0, 0, 0, 0.55);
}

.salat-schedule-page {
    padding: 8px 13px 13px 13px;
}

/* Unified Mockup Top Header */
.salat-unified-header {
    padding: 12px 14px 6px 14px;
}

.salat-header-emblem {
    background-image: linear-gradient(180deg, #123b2c 0%, #092119 100%);
    border: 1px solid rgba(52, 211, 153, 0.34);
    border-radius: 12px;
    min-width: 38px;
    min-height: 38px;
    padding: 4px;
    box-shadow: inset 0 1px 0 rgba(52, 211, 153, 0.28), 0 4px 12px rgba(16, 185, 129, 0.16);
    transition: all 160ms ease;
}

.salat-header-emblem.iqama-mode {
    background-image: linear-gradient(180deg, #3c161e 0%, #220b10 100%);
    border-color: rgba(248, 113, 113, 0.50);
    box-shadow: inset 0 1px 0 rgba(248, 113, 113, 0.25), 0 4px 12px rgba(239, 68, 68, 0.22);
}

.salat-circle-icon-btn {
    background-image: linear-gradient(180deg, #171d28 0%, #0d1118 100%);
    border: 1px solid rgba(255, 255, 255, 0.11);
    border-radius: 999px;
    min-width: 34px;
    min-height: 34px;
    padding: 0;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.09), 0 3px 8px rgba(0, 0, 0, 0.35);
    transition: all 150ms ease;
}

.salat-circle-icon-btn:hover {
    background-image: linear-gradient(180deg, #1f2736 0%, #131924 100%);
    border-color: rgba(255, 255, 255, 0.22);
}

.salat-circle-icon-btn:active {
    background-image: linear-gradient(180deg, #0b0e14 0%, #121722 100%);
    box-shadow: inset 0 2px 5px rgba(0, 0, 0, 0.55);
}

.salat-circle-icon-btn-pinned {
    background-image: linear-gradient(180deg, #103b2c 0%, #08231a 100%);
    border-color: rgba(52, 211, 153, 0.48);
    box-shadow: inset 0 1px 0 rgba(52, 211, 153, 0.30), 0 3px 12px rgba(16, 185, 129, 0.22);
}

.salat-circle-icon-btn-pinned:hover {
    background-image: linear-gradient(180deg, #144a37 0%, #0b2c21 100%);
    border-color: rgba(52, 211, 153, 0.70);
}

.salat-header-divider {
    background-color: rgba(255, 255, 255, 0.09);
    min-width: 1px;
    margin-top: 4px;
    margin-bottom: 4px;
}

.salat-header-date {
    font-size: 11px;
    font-weight: 600;
    color: #d6dfe9;
}

.salat-header-hijri {
    font-size: 10px;
    font-weight: 500;
    color: #6b7a8c;
}

.salat-region-lbl {
    font-size: 10.5px;
    font-weight: 500;
    color: #7c8b9c;
}

.salat-settings-header {
    padding: 16px 18px 12px 18px;
}

.salat-settings-badge {
    background-color: #141922;
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 11px;
    padding: 6px;
    min-width: 24px;
    min-height: 24px;
}

.salat-back-btn {
    background-image: none;
    background-color: #141820;
    color: #cbd5e1;
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 999px;
    min-width: 32px;
    min-height: 32px;
    padding: 0;
    font-size: 14px;
    font-weight: 700;
    box-shadow: none;
}

.salat-back-btn:hover {
    background-color: #1c222e;
    border-color: rgba(52, 211, 153, 0.65);
    color: #ffffff;
}

/* Segmented Underline Tab Bar (Dynamic Island Settings) */
.salat-tab-bar {
    border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    padding: 0 14px;
}

.salat-tab-btn {
    background-image: none;
    background-color: transparent;
    color: #707988;
    border: none;
    border-bottom: 2px solid transparent;
    border-radius: 0;
    padding: 9px 4px 10px 4px;
    font-size: 12.5px;
    font-weight: 600;
    box-shadow: none;
}

.salat-tab-btn:hover {
    color: #cbd5e1;
}

.salat-tab-btn-active {
    color: #34d399;
    border-bottom: 2px solid #10b981;
}

.salat-tab-btn-active:hover {
    color: #34d399;
}

.salat-settings-body {
    padding: 12px 16px 12px 16px;
}

.salat-island-card {
    background-color: #10131a;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 18px;
    padding: 12px 14px;
}

.salat-island-sec-title {
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.9px;
    color: #6b7483;
}

.salat-island-status {
    font-size: 11px;
    font-weight: 500;
    color: #6b7483;
}

.salat-island-status-ok {
    color: #34d399;
}

/* High-Contrast Light Pill CTA (Sync / Refresh) */
.salat-pill-cta {
    background-image: none;
    background-color: #e6eaef;
    color: #090b0f;
    border: none;
    border-radius: 999px;
    padding: 9px 16px;
    font-size: 12.5px;
    font-weight: 700;
    box-shadow: none;
}

.salat-pill-cta:hover {
    background-color: #ffffff;
    color: #05070a;
}

/* Inset Row Button inside Island Card */
.salat-inset-row-btn {
    background-image: none;
    background-color: #0a0c10;
    color: #d7dee8;
    border: 1px solid rgba(255, 255, 255, 0.07);
    border-radius: 13px;
    padding: 9px 13px;
    font-size: 12.5px;
    font-weight: 500;
    box-shadow: none;
}

.salat-inset-row-btn:hover {
    background-color: #141922;
    border-color: rgba(255, 255, 255, 0.14);
    color: #ffffff;
}

.salat-inset-chevron {
    color: #646e7d;
    font-size: 12px;
    font-weight: 600;
}

/* iOS Segmented Pill Control */
.salat-seg-track {
    background-color: #090b0e;
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 999px;
    padding: 3px;
}

.salat-seg-btn {
    background-image: none;
    background-color: transparent;
    color: #7c8696;
    border: none;
    border-radius: 999px;
    padding: 5px 12px;
    font-size: 11.5px;
    font-weight: 600;
    box-shadow: none;
}

.salat-seg-btn:hover {
    color: #d7dee8;
}

.salat-seg-btn-active {
    background-color: #edf1f5;
    color: #090b0f;
    font-weight: 700;
}

.salat-seg-btn-active:hover {
    background-color: #ffffff;
    color: #090b0f;
}

/* Settings Sticky Footer */
.salat-settings-footer {
    border-top: 1px solid rgba(255, 255, 255, 0.08);
    padding: 11px 16px 13px 16px;
}

.salat-pill-cancel {
    background-image: none;
    background-color: #141820;
    color: #cbd5e1;
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 999px;
    padding: 7px 18px;
    font-size: 12.5px;
    font-weight: 600;
    box-shadow: none;
}

.salat-pill-cancel:hover {
    background-color: #1d2330;
    border-color: rgba(255, 255, 255, 0.24);
    color: #ffffff;
}

.salat-pill-save {
    background-image: none;
    background-color: #10b981;
    color: #041c13;
    border: 1px solid #10b981;
    border-radius: 999px;
    padding: 7px 20px;
    font-size: 12.5px;
    font-weight: 700;
    box-shadow: none;
}

.salat-pill-save:hover {
    background-color: #34d399;
    border-color: #34d399;
}

.salat-pill-btn {
    background-image: none;
    background-color: #161b24;
    color: #e2e8f0;
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 999px;
    padding: 6px 13px;
    font-size: 12px;
    font-weight: 600;
    box-shadow: none;
}

.salat-pill-btn:hover {
    background-color: #1e2633;
    border-color: rgba(52, 211, 153, 0.55);
    color: #ffffff;
}

.salat-pill-btn-danger {
    background-image: none;
    background-color: #211216;
    color: #fca5a5;
    border: 1px solid rgba(239, 68, 68, 0.35);
    border-radius: 999px;
    padding: 6px 13px;
    font-size: 12px;
    font-weight: 600;
    box-shadow: none;
}

.salat-pill-btn-danger:hover {
    background-color: #35161d;
    border-color: #ef4444;
    color: #ffffff;
}

.salat-section {
    background-color: #141b24;
    border: 1px solid #1e2938;
    border-radius: 12px;
    padding: 12px;
}

.salat-title {
    font-weight: 700;
    font-size: 14.5px;
    color: #f8fafc;
}

.salat-subtitle {
    font-size: 11px;
    color: #7c8b9c;
}

.salat-section-title {
    font-size: 10.5px;
    font-weight: 700;
    letter-spacing: 0.8px;
    color: #34d399;
}

.salat-field-label {
    font-size: 13px;
    font-weight: 600;
    color: #e2e8f0;
}

.salat-hint {
    font-size: 11px;
    color: #94a3b8;
}

/* Header Compact Icon Buttons */
.salat-icon-btn {
    background-image: none;
    background-color: #13171f;
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 999px;
    padding: 5px;
    min-width: 28px;
    min-height: 28px;
    box-shadow: none;
}

.salat-icon-btn:hover {
    background-color: #1b222e;
    border-color: rgba(255, 255, 255, 0.22);
}

.salat-icon-btn-pinned {
    background-color: #0f291e;
    border-color: rgba(34, 197, 94, 0.55);
}

.salat-icon-btn-pinned:hover {
    background-color: #143628;
    border-color: rgba(52, 211, 153, 0.80);
}

/* Main Home Update Available Icon Button */
.salat-update-icon-btn {
    background-image: none;
    background-color: #241d0c;
    border: 1px solid rgba(251, 191, 36, 0.62);
    border-radius: 999px;
    padding: 5px;
    min-width: 28px;
    min-height: 28px;
    box-shadow: none;
}

.salat-update-icon-btn:hover {
    background-color: #332810;
    border-color: #fbbf24;
}

/* Creator Card inside About Tab */
.salat-creator-avatar {
    background-color: #102a20;
    border: 1px solid rgba(52, 211, 153, 0.42);
    border-radius: 999px;
    min-width: 36px;
    min-height: 36px;
}

.salat-creator-initials {
    font-size: 13.5px;
    font-weight: 700;
    color: #34d399;
}

.salat-creator-badge {
    background-color: rgba(16, 185, 129, 0.16);
    border: 1px solid rgba(52, 211, 153, 0.35);
    border-radius: 999px;
    padding: 1px 8px;
    font-size: 10px;
    font-weight: 700;
    color: #34d399;
}

/* Close Button */
.salat-close-btn {
    background-image: none;
    background-color: #18202c;
    color: #94a3b8;
    border: 1px solid #263244;
    border-radius: 8px;
    padding: 2px 8px;
    min-height: 24px;
    min-width: 24px;
    font-size: 12px;
    font-weight: 700;
    box-shadow: none;
}

.salat-close-btn:hover {
    background-color: #243042;
    color: #ffffff;
}

/* Unified Sky Hero Card */
.salat-hero-frame {
    background-color: #0d1117;
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 18px;
}

.salat-hero-frame.iqama-mode {
    border-color: rgba(239, 68, 68, 0.55);
}

.salat-hero-overlay {
    padding: 13px 15px 12px 15px;
}

.salat-hero-pill {
    background-color: rgba(11, 56, 40, 0.84);
    border: 1px solid rgba(52, 211, 153, 0.36);
    border-radius: 999px;
    padding: 3px 9px;
}

.salat-hero-pill.iqama-mode {
    background-color: rgba(127, 29, 29, 0.86);
    border-color: rgba(248, 113, 113, 0.55);
}

.salat-hero-badge {
    font-size: 10.5px;
    font-weight: 600;
    color: #a7f3d0;
}

.salat-hero-badge.iqama-mode {
    color: #fecaca;
    font-weight: 700;
}

.salat-hero-name {
    font-size: 25px;
    font-weight: 700;
    color: #ffffff;
    text-shadow: 0px 2px 8px rgba(0, 0, 0, 0.55);
}

.salat-hero-caption {
    font-size: 11px;
    font-weight: 500;
    color: rgba(226, 232, 240, 0.80);
    text-shadow: 0px 1px 4px rgba(0, 0, 0, 0.60);
}

.salat-hero-countdown {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 29px;
    font-weight: 700;
    color: #eab85c;
    text-shadow: 0px 2px 10px rgba(0, 0, 0, 0.62);
}

.salat-hero-countdown.iqama-mode {
    color: #f87171;
}

.salat-hero-footer {
    background-color: #0d1117;
    border-top: 1px solid rgba(255, 255, 255, 0.06);
    border-radius: 0 0 17px 17px;
    padding: 9px 14px;
}

.salat-horizon-label {
    font-size: 11.5px;
    font-weight: 500;
    color: #8b99ab;
}

.salat-horizon-time {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 12px;
    font-weight: 700;
    color: #eef3f9;
}

progressbar.salat-progress trough {
    background-color: rgba(255, 255, 255, 0.06);
    border: none;
    border-radius: 0;
    min-height: 2px;
}

progressbar.salat-progress progress {
    background-color: #eab85c;
    border: none;
    border-radius: 0;
    min-height: 2px;
}

progressbar.salat-progress.iqama-mode trough {
    background-color: rgba(239, 68, 68, 0.20);
}

progressbar.salat-progress.iqama-mode progress {
    background-color: #ef4444;
}

/* Prayer Table */
.salat-table-box {
    background-image: linear-gradient(180deg, #121721 0%, #0c1017 100%);
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 18px;
    padding: 7px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06), 0 6px 18px rgba(0, 0, 0, 0.35);
}

.salat-row {
    padding: 8px 12px;
    border-radius: 999px;
    border: 1px solid transparent;
    transition: all 150ms ease;
}

.salat-row:hover {
    background-color: rgba(255, 255, 255, 0.03);
}

.salat-row-active {
    background-image: linear-gradient(180deg, #113628 0%, #0b241a 100%);
    border: 1px solid rgba(52, 211, 153, 0.55);
    box-shadow: inset 0 1px 0 rgba(52, 211, 153, 0.25), 0 3px 12px rgba(16, 185, 129, 0.18);
}

.salat-row-active.iqama-mode {
    background-image: linear-gradient(180deg, #38161d 0%, #240d12 100%);
    border: 1px solid rgba(239, 68, 68, 0.68);
    box-shadow: inset 0 1px 0 rgba(248, 113, 113, 0.25), 0 3px 12px rgba(239, 68, 68, 0.22);
}

.salat-row-name {
    font-weight: 600;
    font-size: 13.5px;
    color: #d6dfe9;
}

.salat-row-past .salat-row-name {
    color: #7c8a9b;
    font-weight: 500;
}

.salat-row-sunrise .salat-row-name {
    color: #b4c0cf;
    font-weight: 500;
}

.salat-row-active .salat-row-name {
    color: #ffffff;
    font-weight: 700;
}

.salat-row-active.iqama-mode .salat-row-name {
    color: #fecaca;
}

.salat-row-check {
    font-size: 10.5px;
    font-weight: 700;
    color: #22c55e;
}

.salat-row-past .salat-row-check {
    color: #1f8a52;
}

.salat-row-time {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 13.5px;
    font-weight: 700;
    color: #e6edf5;
}

.salat-row-past .salat-row-time {
    color: #8896a8;
    font-weight: 600;
}

.salat-row-sunrise .salat-row-time {
    color: #c7d2df;
    font-weight: 600;
}

.salat-row-active .salat-row-time {
    color: #ffffff;
    font-weight: 700;
}

.salat-iqama-pill {
    background-color: transparent;
    color: #6b7a8c;
    padding: 0 5px;
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 11.5px;
    font-weight: 500;
}

.salat-row-active .salat-iqama-pill {
    background-color: transparent;
    color: #34d399;
    font-weight: 700;
}

.salat-row-active.iqama-mode .salat-iqama-pill {
    background-color: transparent;
    color: #f87171;
    font-weight: 700;
}

/* Bottom Footer Bar (Pin + Monthly Schedule Pill + Reload) */
.salat-footer-link {
    background-image: none;
    background-color: #10141a;
    color: #9ba8b8;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 15px;
    padding: 9px 14px;
    font-size: 12.5px;
    font-weight: 600;
    box-shadow: none;
}

.salat-footer-link:hover {
    background-color: #161c25;
    border-color: rgba(255, 255, 255, 0.16);
    color: #f1f5f9;
}

.salat-footer-icon-btn {
    background-image: none;
    background-color: #10141a;
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 15px;
    padding: 8px;
    min-width: 36px;
    min-height: 36px;
    box-shadow: none;
}

.salat-footer-icon-btn:hover {
    background-color: #161c25;
    border-color: rgba(255, 255, 255, 0.18);
}

.salat-footer-icon-btn.salat-icon-btn-pinned {
    background-color: #0e2a1f;
    border-color: rgba(52, 211, 153, 0.50);
}

/* Inputs & Switches */
entry,
spinbutton,
spinbutton entry {
    background-image: none;
    background-color: #0f141b;
    color: #f8fafc;
    border: 1px solid #2b384a;
    border-radius: 8px;
    padding: 4px 8px;
    box-shadow: none;
    font-size: 12.5px;
}

spinbutton {
    padding: 0;
}

spinbutton entry {
    border: none;
    border-radius: 8px 0 0 8px;
}

spinbutton button {
    background-image: none;
    background-color: #182230;
    color: #e2e8f0;
    border: none;
    border-left: 1px solid #2b384a;
    box-shadow: none;
    padding: 4px 8px;
}

spinbutton button:hover {
    background-color: #223044;
    color: #34d399;
}

entry:focus,
spinbutton:focus {
    border-color: #10b981;
}

switch {
    background-color: #2a303a;
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 999px;
    color: transparent;
    min-width: 44px;
    min-height: 24px;
}

switch:checked {
    background-color: #22c55e;
    border-color: #22c55e;
}

switch slider {
    background-color: #ffffff;
    border-radius: 999px;
    min-width: 18px;
    min-height: 18px;
    margin: 2px;
}

/* Action Buttons */
.salat-btn {
    background-image: none;
    background-color: #17202c;
    color: #e2e8f0;
    border: 1px solid #263244;
    border-radius: 9px;
    padding: 6px 12px;
    font-size: 12px;
    font-weight: 600;
    box-shadow: none;
}

.salat-btn:hover {
    background-color: #1e2d3d;
    border-color: #10b981;
    color: #ffffff;
}

.salat-btn-primary {
    background-image: none;
    background-color: #10b981;
    color: #062118;
    border: 1px solid #10b981;
    border-radius: 9px;
    padding: 6px 12px;
    font-size: 12px;
    font-weight: 700;
    box-shadow: none;
}

.salat-btn-primary:hover {
    background-color: #34d399;
    border-color: #34d399;
}

.salat-btn-danger:hover {
    background-color: #3b1820;
    border-color: #ef4444;
    color: #fca5a5;
}

.salat-btn-pinned {
    background-color: #132b24;
    border-color: #10b981;
    color: #34d399;
}

.salat-btn-pinned:hover {
    background-color: #1a3a30;
    border-color: #34d399;
    color: #ffffff;
}

/* Monthly Schedule Table */
.salat-sched-header {
    background-color: #141b24;
    border-bottom: 1px solid #243040;
    padding: 8px 10px;
    border-radius: 10px 10px 0 0;
}

.salat-sched-th {
    font-size: 11.5px;
    font-weight: 700;
    color: #34d399;
}

.salat-sched-row {
    padding: 6px 10px;
    border-radius: 8px;
}

.salat-sched-row-alt {
    background-color: #131a22;
}

.salat-sched-row-today {
    background-color: #132b24;
    border: 1px solid #10b981;
}

.salat-sched-cell {
    font-size: 12.5px;
    color: #e2e8f0;
}

.salat-sched-cell-mono {
    font-family: "JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", monospace;
    font-size: 12.5px;
    font-weight: 600;
    color: #f8fafc;
}

.salat-sched-row-past .salat-sched-cell,
.salat-sched-row-past .salat-sched-cell-mono {
    color: #64748b;
}

.salat-sched-row-today .salat-sched-cell,
.salat-sched-row-today .salat-sched-cell-mono {
    color: #34d399;
    font-weight: 700;
}

/* Top Dynamic Island Mode Switcher (Prayers | Adkar) */
.salat-nav-bar {
    padding: 4px 13px 2px 13px;
}

.salat-nav-track {
    background-image: linear-gradient(180deg, #0b0e14 0%, #10151f 100%);
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 14px;
    padding: 3px;
    box-shadow: inset 0 2px 5px rgba(0, 0, 0, 0.48), 0 1px 0 rgba(255, 255, 255, 0.04);
}

.salat-nav-btn {
    background-image: none;
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 11px;
    padding: 6px 12px;
    font-size: 12.5px;
    font-weight: 600;
    color: #8895a7;
    box-shadow: none;
    transition: all 160ms ease;
}

.salat-nav-btn:hover {
    color: #e2e8f0;
    background-color: rgba(255, 255, 255, 0.04);
}

.salat-nav-btn:active {
    box-shadow: inset 0 2px 4px rgba(0, 0, 0, 0.45);
}

.salat-nav-btn-active {
    background-image: linear-gradient(180deg, #10392b 0%, #0a251c 100%);
    color: #34d399;
    border: 1px solid rgba(52, 211, 153, 0.36);
    box-shadow: inset 0 1px 0 rgba(52, 211, 153, 0.25), 0 3px 10px rgba(16, 185, 129, 0.16);
}

.salat-nav-btn-active:hover {
    background-image: linear-gradient(180deg, #134433 0%, #0c2c21 100%);
    color: #34d399;
}

.salat-nav-dot {
    background-color: #fbbf24;
    border-radius: 99px;
    min-width: 6px;
    min-height: 6px;
    box-shadow: 0 0 6px rgba(251, 191, 36, 0.65);
}

/* Arabic-only Adkar Book Page (Mockup 3D Neo-Glass) */
.salat-adkar-page {
    padding: 6px 13px 13px 13px;
}

.salat-adkar-seg-track {
    background-image: linear-gradient(180deg, #0b0e14 0%, #10151f 100%);
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 14px;
    padding: 3px;
    box-shadow: inset 0 2px 5px rgba(0, 0, 0, 0.48);
}

.salat-adkar-seg-btn {
    background-image: none;
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 11px;
    padding: 6px 10px;
    font-size: 12px;
    font-weight: 600;
    color: #808d9f;
    box-shadow: none;
    transition: all 160ms ease;
}

.salat-adkar-seg-btn:hover {
    color: #d6dfe9;
    background-color: rgba(255, 255, 255, 0.03);
}

.salat-adkar-seg-active {
    background-image: linear-gradient(180deg, #1b2435 0%, #121824 100%);
    color: #f8fafc;
    border: 1px solid rgba(255, 255, 255, 0.14);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.12), 0 3px 10px rgba(0, 0, 0, 0.40);
}

.salat-adkar-seg-active:hover {
    background-image: linear-gradient(180deg, #212c40 0%, #161d2b 100%);
    color: #ffffff;
}

.salat-adkar-seg-active-morning {
    background-image: linear-gradient(180deg, #3b2b14 0%, #241a0c 100%);
    color: #fcd34d;
    border: 1px solid rgba(245, 158, 11, 0.42);
    box-shadow: inset 0 1px 0 rgba(251, 191, 36, 0.25), 0 3px 10px rgba(245, 158, 11, 0.16);
}

.salat-adkar-seg-active-morning:hover {
    background-image: linear-gradient(180deg, #473418 0%, #2c200f 100%);
    color: #fde68a;
}

.salat-adkar-track-card {
    background-image: linear-gradient(180deg, #121722 0%, #0c1018 100%);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 14px;
    padding: 7px 11px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06), 0 4px 12px rgba(0, 0, 0, 0.28);
}

.salat-adkar-streak {
    font-size: 11.5px;
    font-weight: 700;
    color: #eab85c;
}

.salat-adkar-day-circle {
    min-width: 24px;
    min-height: 24px;
    border-radius: 999px;
    background-image: linear-gradient(180deg, #141923 0%, #0d1118 100%);
    border: 1px solid rgba(148, 163, 184, 0.22);
    box-shadow: inset 0 1px 2px rgba(0, 0, 0, 0.40);
    transition: all 150ms ease;
}

.salat-adkar-day-wd {
    font-size: 10.5px;
    font-weight: 600;
    color: #8895a7;
}

.salat-adkar-day-today {
    border: 1.5px solid #eab85c;
    background-image: linear-gradient(180deg, #261e10 0%, #151109 100%);
    box-shadow: 0 0 8px rgba(234, 184, 92, 0.25);
}

.salat-adkar-day-today .salat-adkar-day-wd {
    color: #f4d078;
}

.salat-adkar-day-partial {
    border: 1.5px solid rgba(234, 184, 92, 0.72);
    background-image: linear-gradient(180deg, #2b2110 0%, #1a1409 100%);
}

.salat-adkar-day-partial .salat-adkar-day-wd {
    color: #f4d078;
}

.salat-adkar-day-full {
    border: 1.5px solid rgba(52, 211, 153, 0.78);
    background-image: linear-gradient(180deg, #103c2c 0%, #09241a 100%);
    box-shadow: 0 0 8px rgba(52, 211, 153, 0.22);
}

.salat-adkar-day-full .salat-adkar-day-wd {
    color: #34d399;
}

.salat-adkar-fadl-bar {
    background-image: linear-gradient(180deg, #141c2d 0%, #0d1320 100%);
    border: 1px solid rgba(234, 184, 92, 0.24);
    border-radius: 12px;
    padding: 8px 12px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06);
}

.salat-adkar-fadl-lbl {
    font-size: 11.5px;
    color: #cbd5e1;
}
"""


def install_css() -> None:
    provider = Gtk.CssProvider()
    provider.load_from_data(APP_CSS)
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(),
        provider,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
    )


def enable_rgba(window: Gtk.Window) -> None:
    window.set_app_paintable(True)
    screen = window.get_screen()
    visual = screen.get_rgba_visual()
    if visual is not None and screen.is_composited():
        window.set_visual(visual)


def load_mosque_icon(size: int, red: bool = False) -> Optional[GdkPixbuf.Pixbuf]:
    path = RED_ICON_PATH if red else DEFAULT_ICON_PATH
    if os.path.exists(path):
        try:
            return GdkPixbuf.Pixbuf.new_from_file_at_scale(path, size, size, True)
        except Exception:
            pass
    return None


def load_svg_from_string(svg_text: str, size: int) -> Optional[GdkPixbuf.Pixbuf]:
    """Rasterize an inline SVG string cleanly to a cached GdkPixbuf at `size x size`."""
    cache_key = (size, svg_text)
    cached = _SVG_PIXBUF_CACHE.get(cache_key)
    if cached is not None:
        return cached
    try:
        loader = GdkPixbuf.PixbufLoader.new_with_type('svg')
        loader.set_size(size, size)
        loader.write(svg_text.encode('utf-8'))
        loader.close()
        pb = loader.get_pixbuf()
        if pb is not None:
            _SVG_PIXBUF_CACHE[cache_key] = pb
        return pb
    except Exception:
        return None


def load_tinted_svg_icon(
    path: str,
    size: int,
    stroke_color: Optional[str] = None,
    stroke_width: Optional[float] = None,
) -> Optional[GdkPixbuf.Pixbuf]:
    """Load an SVG icon from disk, optionally recoloring its strokes for crisp dark UI."""
    if not os.path.exists(path):
        return None
    try:
        with open(path, 'r', encoding='utf-8') as f:
            svg = f.read()
        if stroke_color:
            svg = re.sub(r'stroke="[^"]+"', f'stroke="{stroke_color}"', svg)
            svg = re.sub(r'stroke\s*:\s*[^;"}]+', f'stroke:{stroke_color}', svg)
        if stroke_width is not None:
            if 'stroke-width' in svg:
                svg = re.sub(r'stroke-width="[^"]+"', f'stroke-width="{stroke_width}"', svg)
                svg = re.sub(r'stroke-width\s*:\s*[^;"}]+', f'stroke-width:{stroke_width}', svg)
            else:
                svg = svg.replace('stroke-linecap:round;', f'stroke-width:{stroke_width};stroke-linecap:round;')
        return load_svg_from_string(svg, size)
    except Exception:
        return None


def load_calendar_icon(size: int = 14, color: str = '#7c8b9c') -> Optional[GdkPixbuf.Pixbuf]:
    return load_svg_from_string(_CALENDAR_SVG.format(color=color), size)


def load_location_pin_icon(size: int = 11, color: str = '#34d399') -> Optional[GdkPixbuf.Pixbuf]:
    return load_svg_from_string(_LOCATION_PIN_SVG.format(color=color), size)


def load_clock_icon(size: int = 12, color: str = '#34d399') -> Optional[GdkPixbuf.Pixbuf]:
    return load_svg_from_string(_CLOCK_SVG.format(color=color), size)


def load_mosque_glyph_icon(size: int = 19, color: str = '#34d399') -> Optional[GdkPixbuf.Pixbuf]:
    return load_svg_from_string(_MOSQUE_GLYPH_SVG.format(color=color), size)


def load_sunrise_badge_icon(size: int = 16, color: str = '#eab85c') -> Optional[GdkPixbuf.Pixbuf]:
    return load_svg_from_string(_SUNRISE_BADGE_SVG.format(color=color), size)


def load_sunset_badge_icon(size: int = 16, color: str = '#eab85c') -> Optional[GdkPixbuf.Pixbuf]:
    return load_svg_from_string(_SUNSET_BADGE_SVG.format(color=color), size)


def load_update_icon(size: int = 16, color: str = '#fbbf24') -> Optional[GdkPixbuf.Pixbuf]:
    return load_svg_from_string(_UPDATE_AVAILABLE_SVG.format(color=color), size)


def load_external_link_icon(size: int = 12, color: str = '#c9d6ea') -> Optional[GdkPixbuf.Pixbuf]:
    return load_svg_from_string(_EXTERNAL_LINK_SVG.format(color=color), size)


def load_book_icon(size: int = 15, color: str = '#34d399') -> Optional[GdkPixbuf.Pixbuf]:
    return load_svg_from_string(_BOOK_SVG.format(color=color), size)


def load_sun_icon(size: int = 14, color: str = '#eab85c') -> Optional[GdkPixbuf.Pixbuf]:
    return load_svg_from_string(_SUN_SVG.format(color=color), size)


def load_moon_icon(size: int = 14, color: str = '#cbd5e1') -> Optional[GdkPixbuf.Pixbuf]:
    return load_svg_from_string(_MOON_SVG.format(color=color), size)


def load_flame_icon(size: int = 14, color: str = '#eab85c') -> Optional[GdkPixbuf.Pixbuf]:
    return load_svg_from_string(_FLAME_SVG.format(color=color), size)


def load_info_icon(size: int = 13, color: str = '#94a3b8') -> Optional[GdkPixbuf.Pixbuf]:
    return load_svg_from_string(_INFO_SVG.format(color=color), size)


def load_prayer_icon(
    key: str,
    size: int = 19,
    active: bool = False,
    passed: bool = False,
    iqama: bool = False,
) -> Optional[GdkPixbuf.Pixbuf]:
    """Load a crisp bespoke SVG icon for a prayer row."""
    template = _PRAYER_SVGS.get(key)
    if not template:
        return None
    if active and iqama:
        c1, c2 = '#f87171', '#fca5a5'
    elif key == 'Fajr':
        c1, c2 = ('#34d399' if not passed else '#2a8f6a'), '#94a3b8'
    elif key in ('Chourouq', 'Dhuhr'):
        c1, c2 = ('#eab85c' if not passed else '#a8874a'), '#94a3b8'
    elif key == 'Asr':
        c1, c2 = ('#eab85c' if not passed else '#a8874a'), ('#b8c4d4' if not passed else '#748294')
    elif key == 'Maghrib':
        c1, c2 = ('#34d399' if active else ('#2a8f6a' if passed else '#34d399')), '#94a3b8'
    else:  # Ishae
        c1, c2 = ('#5eead4' if not passed else '#3a8c7e'), '#94a3b8'
    return load_svg_from_string(template.format(c1=c1, c2=c2), size)


def apply_rtl_layout(root: Gtk.Widget, rtl: bool, ltr_widgets=()) -> None:
    """Recursively apply RTL or LTR direction across a GTK3 widget tree.

    Note: GTK3 automatically mirrors Gtk.Label xalign (0.0 -> right in RTL,
    1.0 -> left in RTL), so we only need to set widget text direction and
    justification for multi-line wrapped labels.
    """
    direction = Gtk.TextDirection.RTL if rtl else Gtk.TextDirection.LTR
    Gtk.Widget.set_default_direction(direction)
    ltr_set = set(ltr_widgets)

    def _walk(widget: Gtk.Widget) -> None:
        if widget in ltr_set:
            widget.set_direction(Gtk.TextDirection.LTR)
            return
        widget.set_direction(direction)
        if isinstance(widget, Gtk.Label) and widget.get_line_wrap():
            widget.set_justify(Gtk.Justification.RIGHT if rtl else Gtk.Justification.LEFT)
        if isinstance(widget, Gtk.Container):
            for child in widget.get_children():
                _walk(child)

    _walk(root)
    root.queue_resize()
