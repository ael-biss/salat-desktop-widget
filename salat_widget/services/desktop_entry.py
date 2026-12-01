"""FreeDesktop application launcher (.desktop) creation and maintenance."""

import os
import shutil
import subprocess
import sys
import zipfile
from typing import Optional

from salat_widget.constants import (
    DEFAULT_ICON_PATH,
    DESKTOP_APP_FILE,
    INSTALL_BIN_PATH,
    REPO_DIR,
)


def _quote_desktop_arg(arg: str) -> str:
    """Quote an Exec argument according to the FreeDesktop Desktop Entry spec."""
    special = set(' \t\n"\'\\><~|&;$*?#()`')
    if not arg or any(ch in special for ch in arg):
        escaped = arg.replace('\\', '\\\\').replace('"', '\\"')
        return f'"{escaped}"'
    return arg


def resolve_launch_command(
    install_bin_path: str = INSTALL_BIN_PATH,
    argv0: Optional[str] = None,
    executable: Optional[str] = None,
    repo_dir: str = REPO_DIR,
) -> str:
    """Resolve the Exec= command for launching Salat Desktop Widget."""
    if os.path.isfile(repo_dir) and zipfile.is_zipfile(repo_dir):
        return _quote_desktop_arg(os.path.abspath(argv0 or install_bin_path))

    if argv0 and argv0.endswith('.py') and os.path.exists(argv0):
        py_exec = _quote_desktop_arg(executable or sys.executable)
        script_path = _quote_desktop_arg(os.path.abspath(argv0))
        return f'{py_exec} {script_path}'

    if os.path.exists(install_bin_path):
        return _quote_desktop_arg(install_bin_path)

    py_exec = _quote_desktop_arg(executable or sys.executable)
    run_py = _quote_desktop_arg(os.path.join(repo_dir, 'run.py'))
    return f'{py_exec} {run_py}'


def build_desktop_entry(exec_cmd: str, icon_path: str = DEFAULT_ICON_PATH) -> str:
    """Build FreeDesktop .desktop file contents for Salat Desktop Widget."""
    return (
        '[Desktop Entry]\n'
        'Type=Application\n'
        'Version=1.0\n'
        'Name=Salat Desktop Widget\n'
        'Name[ar]=مواقيت الصلاة\n'
        'GenericName=Prayer Times Widget\n'
        'GenericName[ar]=تطبيق مواقيت الصلاة\n'
        'Comment=Sala Al Jadida Prayer Times & Iqama Desktop Widget\n'
        'Comment[ar]=مواقيت الصلاة والإقامة في سلا الجديدة\n'
        f'Exec={exec_cmd}\n'
        f'Icon={icon_path}\n'
        'Terminal=false\n'
        'Categories=Utility;Clock;\n'
        'Keywords=salat;prayer;adhan;iqama;mosque;islam;sala;صلاة;مواقيت;أذان;إقامة;\n'
        'StartupNotify=false\n'
    )


def ensure_desktop_entry(
    desktop_file: str = DESKTOP_APP_FILE,
    exec_cmd: Optional[str] = None,
    icon_path: str = DEFAULT_ICON_PATH,
    run_update_db: bool = True,
) -> Optional[str]:
    """Create or update the .desktop launcher atomically without raising."""
    try:
        cmd = exec_cmd or resolve_launch_command(
            argv0=sys.argv[0] if sys.argv else None,
            executable=sys.executable,
        )
        content = build_desktop_entry(cmd, icon_path=icon_path)

        if os.path.exists(desktop_file):
            try:
                with open(desktop_file, 'r', encoding='utf-8') as f:
                    if f.read() == content:
                        return desktop_file
            except OSError:
                pass

        parent_dir = os.path.dirname(desktop_file)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)

        tmp_path = f'{desktop_file}.{os.getpid()}.tmp'
        try:
            with open(tmp_path, 'w', encoding='utf-8') as f:
                f.write(content)
            os.chmod(tmp_path, 0o644)
            os.replace(tmp_path, desktop_file)
        except Exception:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
            raise

        if run_update_db and parent_dir and shutil.which('update-desktop-database'):
            try:
                subprocess.run(
                    ['update-desktop-database', parent_dir],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=5,
                    check=False,
                )
            except Exception:
                pass

        return desktop_file
    except Exception:
        return None
