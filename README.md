# Salat Desktop Widget (Sala Al Jadida)

A clean, modular, standalone always-on-top desktop widget for **Sala Al Jadida** prayer times, Iqama countdowns, and Jumu'ah reminders.
Runs completely in user space — **no `sudo`, no GNOME Shell extension, and no source code required for end users**.

## 1-Line Install (End Users)

```bash
curl -fsSL https://raw.githubusercontent.com/ael-biss/salat-desktop-widget/main/install.sh | bash
```

This downloads the compiled single-file bundle to `~/.local/bin/salat-widget`, enables login autostart in `~/.config/autostart/salat-desktop-widget.desktop`, and launches the widget.

## Screenshots

### Floating Desktop Pill
![Floating Desktop Pill](assets/widget_image.png)

### Dynamic Island Prayer Schedule (Animated Day & Night Sky)
![Prayer Schedule Popup](assets/window_display.png)

### Inline Dynamic Island Settings
![Inline Dynamic Island Settings](assets/settings_display.png)

### Full Monthly Schedule
![Full Monthly Schedule](assets/monthly_schedule.png)

## Features
- **Dynamic Island Capsule Pill**: Docks cleanly in the GNOME Top Bar (X11) or floats across all workspaces (hidden from taskbar/Alt-Tab), draggable and pinnable.
- **Live Animated 24-Hour Moroccan Waterfront Sky**: Cairo-rendered sky hero with sun/moon arc, twinkling stars, drifting clouds, emerald-lit Hassan II minaret, palm silhouettes, and shimmering water reflections anchored to Sala Al Jadida prayer times.
- **Hijri & Gregorian Dates + English & Arabic (RTL)**: Displays both calendars with full instant LTR/RTL layout switching.
- **Red Iqama Alert Mode**: Switches the mosque emblem, pill, sky hero, and active prayer row to crimson during the Iqama countdown.
- **Inline Dynamic Island Settings**: Smoothly morphs the same popup window into a tabbed settings panel (**General**, **Iqama**, **Alerts**, **About**) with explicit **Save / Cancel**:
  - Customize Iqama delays per prayer (Fajr, Dhuhr, Asr, Maghrib, Isha).
  - Toggle Desktop Notifications, Jumu'ah Friday Reminder, Adhan Audio (with custom file picker + Test/Stop), and Auto-Lock (`ft_lock` or custom command).
  - Built-in **Automatic & Mandatory Updates** with main-home update badge and rate-limit-free GitHub Releases fallback.
- **Full Monthly Schedule**: View the entire Hijri/Gregorian month table from the popup.

## Developer Commands

```bash
make test       # Run automated unit tests
make build      # Build bytecode-only dist/salat-widget.pyz (0 .py source files)
make install    # Build & install locally to ~/.local/bin/salat-widget + autostart
make uninstall  # Remove installed app, assets, and autostart
make run        # Run directly from source
make stop       # Stop running widget
make sim-sky    # Simulate 24h animated day/night waterfront sky cycle
make sim-adhan  # Simulate Adhan -> Red Iqama transition
make sim-iqama  # Simulate Red Iqama countdown
make sim-jumaa  # Simulate Friday Jumu'ah reminder
```

## Publishing Updates to All Users

1. Bump `__version__` in `salat_widget/__init__.py`.
2. Commit and push a version tag:
   ```bash
   git tag v1.0.1
   git push origin main --tags
   ```
3. GitHub Actions automatically builds `salat-widget.pyz` and publishes the release. All installed users are notified and can update in one click from **Settings → Check for Updates → Install**.

