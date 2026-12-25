"""Private Fontconfig registration for bundled Arabic calligraphy fonts."""

import ctypes
import os

from salat_widget.constants import ARABIC_FONT_PATH

_REGISTERED = False


def register_bundled_fonts() -> bool:
    """Register bundled TTF fonts privately for this process via Fontconfig."""
    global _REGISTERED
    if _REGISTERED:
        return True
    if not os.path.isfile(ARABIC_FONT_PATH):
        return False
    try:
        fc = ctypes.CDLL('libfontconfig.so.1')
        fc.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        fc.FcConfigAppFontAddFile.restype = ctypes.c_int
        ok = bool(fc.FcConfigAppFontAddFile(None, ARABIC_FONT_PATH.encode('utf-8')))
        if ok:
            _REGISTERED = True
        return ok
    except Exception:
        return False
