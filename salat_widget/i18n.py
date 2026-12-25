"""English & Arabic localization strings and date/prayer formatting helpers."""

import datetime
from typing import Dict

SUPPORTED_LANGUAGES = ('en', 'ar')

PRAYER_NAMES: Dict[str, Dict[str, str]] = {
    'en': {
        'Fajr': 'Fajr',
        'Chourouq': 'Chourouq',
        'Dhuhr': 'Dhuhr',
        'Jumaa': "Jumu'ah",
        'Asr': 'Asr',
        'Maghrib': 'Maghrib',
        'Ishae': 'Isha',
    },
    'ar': {
        'Fajr': 'الفجر',
        'Chourouq': 'الشروق',
        'Dhuhr': 'الظهر',
        'Jumaa': 'الجمعة',
        'Asr': 'العصر',
        'Maghrib': 'المغرب',
        'Ishae': 'العشاء',
    },
}

AR_WEEKDAYS = (
    'الإثنين',
    'الثلاثاء',
    'الأربعاء',
    'الخميس',
    'الجمعة',
    'السبت',
    'الأحد',
)

AR_MONTHS = (
    'يناير',
    'فبراير',
    'مارس',
    'أبريل',
    'مايو',
    'يونيو',
    'يوليو',
    'أغسطس',
    'سبتمبر',
    'أكتوبر',
    'نوفمبر',
    'ديسمبر',
)

HIJRI_MONTHS_EN = (
    'Muharram',
    'Safar',
    'Rabi Al-Awwal',
    'Rabi Al-Thani',
    'Jumada Al-Awwal',
    'Jumada Al-Thani',
    'Rajab',
    'Shaban',
    'Ramadan',
    'Shawwal',
    'Dhul Qadah',
    'Dhul Hijjah',
)

HIJRI_MONTHS_AR = (
    'محرم',
    'صفر',
    'ربيع الأول',
    'ربيع الآخر',
    'جمادى الأولى',
    'جمادى الآخرة',
    'رجب',
    'شعبان',
    'رمضان',
    'شوال',
    'ذو القعدة',
    'ذو الحجة',
)

STRINGS: Dict[str, Dict[str, str]] = {
    'en': {
        'app_name': 'Salat Desktop Widget',
        'city_name': 'Sala Al Jadida',
        'city_region': 'Salé, Morocco',
        'salat': 'Salat',
        'syncing': 'Sync...',
        'offline': 'Offline',
        'iqama_prefix': 'Iqama {prayer}',
        'next_prayer': 'NEXT PRAYER',
        'next_prayer_label': 'Next Prayer',
        'time_remaining_until': 'Time remaining until {prayer}',
        'iqama_remaining_for': 'Iqama starting for {prayer}',
        'iqama_countdown': 'IQAMA COUNTDOWN',
        'iqama_countdown_label': 'Iqama Countdown',
        'loading_schedule': 'Loading Sala Al Jadida schedule...',
        'view_monthly_schedule': 'View Full Monthly Schedule',
        'monthly_schedule': 'Monthly Schedule',
        'nav_prayers': 'Prayers',
        'nav_adkar': 'الأذكار',
        'settings': 'Settings',
        'refresh': 'Refresh',
        'reload_app': 'Reload App',
        'quit': 'Quit',
        'quit_app': 'Quit App',
        'close': 'Close',
        'cancel': 'Cancel',
        'save': 'Save',
        'min_short': 'min',
        'iqama_pill': '+{minutes}m',
        # Settings window
        'settings_win_title': 'Salat Widget Settings',
        'widget_settings': 'Widget Settings',
        'settings_subtitle': 'City: {city} • Click Save to apply changes',
        'settings_island_subtitle': '{city} · Essentials first',
        'tab_general': 'General',
        'tab_iqama': 'Iqama',
        'tab_alerts': 'Alerts',
        'tab_about': 'About',
        'sec_schedule': 'PRAYER SCHEDULE',
        'status_synced': 'Synced',
        'sec_app_controls': 'APP CONTROLS',
        'sec_updates': 'UPDATES & VERSION',
        'sec_creator': 'CREATOR',
        'creator_badge': 'Creator',
        'github': 'GitHub',
        'update_icon_tooltip': 'Update {version} available — Click to install',
        'preset_left_short': 'Left',
        'preset_right_short': 'Right',
        'preset_far_right_short': 'Far Right',
        'back': 'Back',
        'sec_language': 'LANGUAGE',
        'language_label': 'Interface Language',
        'sec_top_bar': 'TOP BAR & POSITION',
        'dock_top_bar': 'Dock in GNOME Top Bar (X11)',
        'pin_position_toggle': 'Pin position (lock dragging)',
        'animations_toggle': 'Smooth 3D animations',
        'keep_open_tooltip': 'Keep popup open',
        'unpin_popup_tooltip': 'Auto-close on click outside',
        'pin_btn': 'Pin Position',
        'unpin_btn': 'Unpin to Move',
        'top_bar_hint': 'Auto-hides on fullscreen & lock screen. Middle-drag or use presets below to move cleanly.',
        'preset_left': 'Left of Clock',
        'preset_right': 'Right of Clock',
        'preset_far_right': 'Far Right',
        'sec_iqama': 'IQAMA DELAYS (MINUTES)',
        'reset_defaults': 'Reset Defaults',
        'sec_jumaa': "JUMU'AH (FRIDAY) REMINDER",
        'jumaa_toggle': "Remind before Jumu'ah prayer",
        'minutes_before_adhan': 'Minutes before Adhan',
        'sec_adkar_reminders': 'ADKAR REMINDERS',
        'adkar_reminder_toggle': 'Remind for Morning & Evening Adkar',
        'morning_adkar_offset_lbl': 'Morning: minutes after Fajr',
        'evening_adkar_offset_lbl': 'Evening: minutes after Asr',
        'sec_audio': 'AUDIO & NOTIFICATIONS',
        'desktop_notifications': 'Desktop Notifications',
        'play_adhan_audio': 'Play Adhan Audio',
        'custom_adhan_file': 'Custom Adhan File (optional)',
        'default_audio_label': 'Default (assets/adan.mp3)',
        'choose_file': 'Choose File...',
        'use_default': 'Use Default',
        'test_audio': 'Test Audio',
        'stop_audio': 'Stop Audio',
        'select_audio_title': 'Select Adhan Audio File',
        'audio_filter_name': 'Audio files (MP3, WAV, OGG, FLAC, M4A)',
        'sec_lock': 'AUTO-LOCK ON IQAMA',
        'lock_toggle': 'Lock screen when Iqama starts',
        'lock_command': 'Lock Command',
        'refresh_schedule': 'Refresh Schedule',
        'reset_position': 'Reset Pill Position',
        'version_label': 'Version v{version}',
        'check_updates': 'Check for Updates',
        'checking_updates': 'Checking for updates...',
        'downloading_update': 'Downloading update...',
        'update_available_lbl': 'Update available: {version}',
        'install_version': 'Install {version}',
        'up_to_date': 'v{version} • Up to date',
        'updated_restarting': 'Updated! Restarting...',
        'update_failed': 'Update failed: {msg}',
        'update_required_title': 'Update Required',
        'update_required_pill': 'Update',
        'update_required_subtitle': 'v{current} → {version}',
        'update_required_body': 'A new version of Salat Desktop Widget is required to continue. Click Update Now to install it automatically.',
        'update_whats_new': "WHAT'S NEW",
        'update_now': 'Update Now',
        'retry_update': 'Retry Update',
        'update_ready_hint': 'Your settings and prayer preferences will be preserved.',
        'update_sim_complete': 'Simulation complete (no files modified).',
        # Monthly schedule window
        'monthly_win_title': 'Monthly Prayer Schedule — {city}',
        'monthly_header_default': '{city} — Monthly Schedule',
        'loading_monthly': 'Loading schedule...',
        'could_not_load': 'Could not load schedule: {msg}',
        'no_schedule_data': 'No schedule data available. Click Refresh to fetch.',
        'days_count': '{count} days',
        'col_day': 'Day',
        'col_hijri': 'Hijri',
        'col_date': 'Date',
        'col_fajr': 'Fajr',
        'col_sunrise': 'Sunrise',
        'col_dhuhr': 'Dhuhr',
        'col_asr': 'Asr',
        'col_maghrib': 'Maghrib',
        'col_isha': 'Isha',
        # Notifications
        'notif_update_title': 'Salat Widget Update Available',
        'notif_update_body': 'Version {version} is available. Open Settings to update.',
        'notif_forced_update_title': 'Mandatory Salat Widget Update',
        'notif_forced_update_body': 'Version {version} is required. Please update now to continue.',
        'notif_jumaa_title': "Jumu'ah Reminder",
        'notif_jumaa_body': "Jumu'ah prayer is in {minutes} minutes. Prepare for Friday prayer.",
        'notif_adhan_title': '{prayer} Adhan',
        'notif_adhan_body': 'It is time for {prayer} prayer in Sala Al Jadida.',
        'notif_iqama_title': '{prayer} Iqama',
        'notif_iqama_body': 'Congregation prayer is starting now.',
        'notif_adkar_morning_title': 'أذكار الصباح',
        'notif_adkar_morning_body': 'حان وقت أذكار الصباح — حافظ على وردك اليومي.',
        'notif_adkar_evening_title': 'أذكار المساء',
        'notif_adkar_evening_body': 'حان وقت أذكار المساء — حافظ على وردك اليومي.',
    },
    'ar': {
        'app_name': 'مواقيت الصلاة',
        'city_name': 'سلا الجديدة',
        'city_region': 'سلا، المغرب',
        'salat': 'الصلاة',
        'syncing': 'مزامنة...',
        'offline': 'غير متصل',
        'iqama_prefix': 'إقامة {prayer}',
        'next_prayer': 'الصلاة القادمة',
        'next_prayer_label': 'الصلاة القادمة',
        'time_remaining_until': 'الوقت المتبقي لصلاة {prayer}',
        'iqama_remaining_for': 'تقام صلاة {prayer} خلال',
        'iqama_countdown': 'العد التنازلي للإقامة',
        'iqama_countdown_label': 'العد التنازلي للإقامة',
        'loading_schedule': 'جاري تحميل مواقيت سلا الجديدة...',
        'view_monthly_schedule': 'عرض جدول الشهر الكامل',
        'monthly_schedule': 'الجدول الشهري',
        'nav_prayers': 'الصلاة',
        'nav_adkar': 'الأذكار',
        'settings': 'الإعدادات',
        'refresh': 'تحديث',
        'reload_app': 'إعادة التشغيل',
        'quit': 'خروج',
        'quit_app': 'إغلاق التطبيق',
        'close': 'إغلاق',
        'cancel': 'إلغاء',
        'save': 'حفظ',
        'min_short': 'د',
        'iqama_pill': '+{minutes}د',
        # Settings window
        'settings_win_title': 'إعدادات مواقيت الصلاة',
        'widget_settings': 'إعدادات التطبيق',
        'settings_subtitle': 'المدينة: {city} • اضغط حفظ لتطبيق التغييرات',
        'settings_island_subtitle': '{city} · الإعدادات الأساسية',
        'tab_general': 'عام',
        'tab_iqama': 'الإقامة',
        'tab_alerts': 'التنبيهات',
        'tab_about': 'حول',
        'sec_schedule': 'جدول المواقيت',
        'status_synced': 'متزامن',
        'sec_app_controls': 'التحكم بالتطبيق',
        'sec_updates': 'التحديثات والإصدار',
        'sec_creator': 'المطور',
        'creator_badge': 'المطور',
        'github': 'GitHub',
        'update_icon_tooltip': 'يتوفر تحديث {version} — اضغط للتثبيت',
        'preset_left_short': 'يسار',
        'preset_right_short': 'يمين',
        'preset_far_right_short': 'أقصى اليمين',
        'back': 'رجوع',
        'sec_language': 'اللغة',
        'language_label': 'لغة الواجهة',
        'sec_top_bar': 'الشريط العلوي والموقع',
        'dock_top_bar': 'تثبيت في الشريط العلوي (X11)',
        'pin_position_toggle': 'تثبيت الموقع (منع السحب)',
        'animations_toggle': 'حركات ثلاثية الأبعاد سلسة',
        'keep_open_tooltip': 'تثبيت النافذة مفتوحة',
        'unpin_popup_tooltip': 'إغلاق تلقائي عند النقر بالخارج',
        'pin_btn': 'تثبيت الموقع',
        'unpin_btn': 'فك التثبيت للتحريك',
        'top_bar_hint': 'يختفي تلقائياً عند ملء الشاشة أو القفل. اسحب أو استخدم المواقع السريعة بالأسفل.',
        'preset_left': 'يسار الساعة',
        'preset_right': 'يمين الساعة',
        'preset_far_right': 'أقصى اليمين',
        'sec_iqama': 'مدة الإقامة (بالدقائق)',
        'reset_defaults': 'استعادة الافتراضي',
        'sec_jumaa': 'تذكير صلاة الجمعة',
        'jumaa_toggle': 'التذكير قبل صلاة الجمعة',
        'minutes_before_adhan': 'عدد الدقائق قبل الأذان',
        'sec_adkar_reminders': 'تذكير الأذكار',
        'adkar_reminder_toggle': 'التذكير بأذكار الصباح والمساء',
        'morning_adkar_offset_lbl': 'الصباح: دقائق بعد الفجر',
        'evening_adkar_offset_lbl': 'المساء: دقائق بعد العصر',
        'sec_audio': 'الصوت والإشعارات',
        'desktop_notifications': 'إشعارات سطح المكتب',
        'play_adhan_audio': 'تشغيل صوت الأذان',
        'custom_adhan_file': 'ملف أذان مخصص (اختياري)',
        'default_audio_label': 'الافتراضي (assets/adan.mp3)',
        'choose_file': 'اختيار ملف...',
        'use_default': 'الافتراضي',
        'test_audio': 'تجربة الصوت',
        'stop_audio': 'إيقاف الصوت',
        'select_audio_title': 'اختر ملف صوت الأذان',
        'audio_filter_name': 'ملفات صوتية (MP3, WAV, OGG, FLAC, M4A)',
        'sec_lock': 'القفل التلقائي عند الإقامة',
        'lock_toggle': 'قفل الشاشة عند بداية الإقامة',
        'lock_command': 'أمر القفل',
        'refresh_schedule': 'تحديث المواقيت',
        'reset_position': 'إعادة ضبط الموقع',
        'version_label': 'الإصدار v{version}',
        'check_updates': 'التحقق من التحديثات',
        'checking_updates': 'جاري التحقق من التحديثات...',
        'downloading_update': 'جاري تحميل التحديث...',
        'update_available_lbl': 'تحديث متوفر: {version}',
        'install_version': 'تثبيت {version}',
        'up_to_date': 'v{version} • محدث لآخر إصدار',
        'updated_restarting': 'تم التحديث! جاري إعادة التشغيل...',
        'update_failed': 'فشل التحديث: {msg}',
        'update_required_title': 'تحديث إجباري',
        'update_required_pill': 'تحديث',
        'update_required_subtitle': 'v{current} → {version}',
        'update_required_body': 'يتوفر إصدار جديد وإجباري من تطبيق مواقيت الصلاة للمتابعة. اضغط على تحديث الآن للتثبيت التلقائي.',
        'update_whats_new': 'ما الجديد',
        'update_now': 'تحديث الآن',
        'retry_update': 'إعادة المحاولة',
        'update_ready_hint': 'سيتم الحفاظ على جميع إعداداتك وتفضيلاتك.',
        'update_sim_complete': 'انتهت المحاكاة (لم يتم تعديل أي ملفات).',
        # Monthly schedule window
        'monthly_win_title': 'جدول مواقيت الشهر — {city}',
        'monthly_header_default': '{city} — جدول الشهر',
        'loading_monthly': 'جاري تحميل الجدول...',
        'could_not_load': 'تعذر تحميل الجدول: {msg}',
        'no_schedule_data': 'لا توجد بيانات متاحة. اضغط تحديث للجلب.',
        'days_count': '{count} يوم',
        'col_day': 'اليوم',
        'col_hijri': 'هجري',
        'col_date': 'التاريخ',
        'col_fajr': 'الفجر',
        'col_sunrise': 'الشروق',
        'col_dhuhr': 'الظهر',
        'col_asr': 'العصر',
        'col_maghrib': 'المغرب',
        'col_isha': 'العشاء',
        # Notifications
        'notif_update_title': 'تحديث جديد متوفر لمواقيت الصلاة',
        'notif_update_body': 'الإصدار {version} متوفر الآن. افتح الإعدادات للتحديث.',
        'notif_forced_update_title': 'تحديث إجباري لمواقيت الصلاة',
        'notif_forced_update_body': 'الإصدار {version} إجباري. يرجى التحديث الآن للمتابعة.',
        'notif_jumaa_title': 'تذكير صلاة الجمعة',
        'notif_jumaa_body': 'تبقى {minutes} دقيقة على صلاة الجمعة. استعد للصلاة.',
        'notif_adhan_title': 'أذان {prayer}',
        'notif_adhan_body': 'حان الآن وقت صلاة {prayer} في سلا الجديدة.',
        'notif_iqama_title': 'إقامة {prayer}',
        'notif_iqama_body': 'تقام الآن صلاة {prayer} جماعة.',
        'notif_adkar_morning_title': 'أذكار الصباح',
        'notif_adkar_morning_body': 'حان وقت أذكار الصباح — حافظ على وردك اليومي.',
        'notif_adkar_evening_title': 'أذكار المساء',
        'notif_adkar_evening_body': 'حان وقت أذكار المساء — حافظ على وردك اليومي.',
    },
}


def normalize_lang(lang: str) -> str:
    return 'ar' if str(lang or '').strip().lower() == 'ar' else 'en'


def is_rtl(lang: str) -> bool:
    return normalize_lang(lang) == 'ar'


def tr(lang: str, key: str, **kwargs) -> str:
    norm = normalize_lang(lang)
    table = STRINGS.get(norm, STRINGS['en'])
    template = table.get(key) or STRINGS['en'].get(key, key)
    if kwargs:
        try:
            return template.format(**kwargs)
        except Exception:
            return template
    return template


def prayer_name(key: str, lang: str = 'en', is_friday: bool = False) -> str:
    norm = normalize_lang(lang)
    lookup_key = 'Jumaa' if (key == 'Dhuhr' and is_friday) else key
    return PRAYER_NAMES[norm].get(lookup_key, PRAYER_NAMES['en'].get(lookup_key, key))


def format_date(dt: datetime.datetime, lang: str = 'en') -> str:
    if normalize_lang(lang) == 'ar':
        day_name = AR_WEEKDAYS[dt.weekday()]
        month_name = AR_MONTHS[dt.month - 1]
        return f'{day_name}، {dt.day} {month_name} {dt.year}'
    return dt.strftime('%A, %d %b %Y')


def format_short_date(dt: datetime.datetime, lang: str = 'en') -> str:
    if normalize_lang(lang) == 'ar':
        day_name = AR_WEEKDAYS[dt.weekday()]
        month_name = AR_MONTHS[dt.month - 1]
        return f'{day_name}، {dt.day} {month_name} {dt.year}'
    return f'{dt.strftime("%a, %b")} {dt.day}, {dt.year}'


def gregorian_to_hijri(date_obj: datetime.date) -> tuple:
    """Compute tabular Civil Islamic (Hijri) (year, month_1_12, day) from a Gregorian date."""
    y, m, d = date_obj.year, date_obj.month, date_obj.day
    jd = (
        (1461 * (y + 4800 + (m - 14) // 12)) // 4
        + (367 * (m - 2 - 12 * ((m - 14) // 12))) // 12
        - (3 * ((y + 4900 + (m - 14) // 12) // 100)) // 4
        + d
        - 32075
    )
    l = jd - 1948440 + 10632
    n = (l - 1) // 10631
    l = l - 10631 * n + 354
    j = ((10985 - l) // 5316) * ((50 * l) // 17719) + (l // 5670) * ((43 * l) // 15238)
    l = l - ((30 - j) // 15) * ((17719 * j) // 50) - (j // 16) * ((15238 * j) // 43) + 29
    h_month = (24 * l) // 709
    h_day = l - (709 * h_month) // 24
    h_year = 30 * n + j - 30
    return (h_year, max(1, min(12, h_month)), max(1, min(30, h_day)))


def format_hijri_date(
    dt: datetime.datetime,
    lang: str = 'en',
    day_data: dict = None,
) -> str:
    """Format Hijri date using API metadata when available, falling back to tabular calculation."""
    norm = normalize_lang(lang)
    if isinstance(day_data, dict):
        h_day = str(day_data.get('hijri_day') or '').strip()
        h_month = str(day_data.get('hijri_month') or '').strip()
        if h_day and h_month and norm == 'ar':
            return f'{h_day} {h_month}'
    h_year, h_month_idx, h_day_num = gregorian_to_hijri(dt.date())
    if isinstance(day_data, dict) and str(day_data.get('hijri_day') or '').isdigit():
        h_day_num = int(day_data['hijri_day'])
    months = HIJRI_MONTHS_AR if norm == 'ar' else HIJRI_MONTHS_EN
    return f'{h_day_num} {months[h_month_idx - 1]} {h_year}'
