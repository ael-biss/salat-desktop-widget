"""Self-update service supporting GitHub Releases API and custom version.json manifests."""

import json
import os
import re
import sys
import threading
import urllib.request
import zipfile
from typing import Callable, Optional, Tuple

from salat_widget import __version__
from salat_widget.constants import (
    INSTALL_BIN_PATH,
    UPDATE_CHECK_INTERVAL_SECONDS,
    UPDATE_MANIFEST_URL,
    UPDATE_RETRY_INTERVAL_SECONDS,
)


def forced_updates_enabled() -> bool:
    """Return True unless explicitly disabled via SALAT_DISABLE_FORCED_UPDATE."""
    return os.environ.get('SALAT_DISABLE_FORCED_UPDATE', '').strip().lower() not in ('1', 'true', 'yes')


def parse_github_repo(manifest_url: str) -> Optional[Tuple[str, str]]:
    """Extract (owner, repo) from a GitHub API or web releases URL."""
    url = (manifest_url or '').strip()
    m = re.match(r'^https?://api\.github\.com/repos/([^/]+)/([^/]+)/releases/latest/?$', url)
    if m:
        return (m.group(1), m.group(2))
    m = re.match(r'^https?://github\.com/([^/]+)/([^/]+)/releases/latest/?$', url)
    if m:
        return (m.group(1), m.group(2))
    return None


def parse_github_tag_from_url(final_url: str) -> Optional[str]:
    """Extract tag name from redirected GitHub release URL (/releases/tag/<tag>)."""
    m = re.search(r'/releases/tag/([^/?#]+)', final_url or '')
    return m.group(1) if m else None


def parse_manifest(data: object) -> Tuple[Optional[str], Optional[str], str]:
    """Parse custom version.json or GitHub Releases API manifest into (version, download_url, notes)."""
    if not isinstance(data, dict):
        return (None, None, '')

    # Format 1: Custom version.json -> {"version": "1.1.0", "download_url": "https://..."}
    if 'version' in data and 'download_url' in data:
        notes = str(data.get('notes') or data.get('body') or '').strip()
        return (str(data['version']), str(data['download_url']), notes)

    # Format 2: GitHub Releases API -> {"tag_name": "v1.1.0", "assets": [...]}
    tag = data.get('tag_name')
    assets = data.get('assets')
    if tag and isinstance(assets, list):
        notes = str(data.get('body') or '').strip()
        for asset in assets:
            name = str(asset.get('name', ''))
            if name.endswith('.pyz') or name == 'salat-widget':
                return (str(tag), str(asset.get('browser_download_url', '')), notes)
    return (None, None, '')


class UpdateCheckTracker:
    """Schedules periodic update checks and latches forced-update state once found."""

    def __init__(
        self,
        check_interval: float = UPDATE_CHECK_INTERVAL_SECONDS,
        retry_interval: float = UPDATE_RETRY_INTERVAL_SECONDS,
    ) -> None:
        self.check_interval = check_interval
        self.retry_interval = retry_interval
        self.in_progress: bool = False
        self.next_check_at: float = 0.0
        self.required_version: Optional[str] = None
        self.required_url: Optional[str] = None
        self.required_notes: str = ''

    @property
    def update_required(self) -> bool:
        return bool(self.required_version and self.required_url)

    def defer_initial_check(self, now_mono: float) -> None:
        self.next_check_at = now_mono + self.check_interval

    def should_check(self, now_mono: float) -> bool:
        return not self.update_required and not self.in_progress and now_mono >= self.next_check_at

    def begin_check(self) -> bool:
        if self.in_progress or self.update_required:
            return False
        self.in_progress = True
        return True

    def finish_check(
        self,
        remote_version: Optional[str],
        download_url: Optional[str],
        error: Optional[str],
        now_mono: float,
        notes: str = '',
    ) -> bool:
        self.in_progress = False
        if remote_version and download_url:
            self.required_version = remote_version
            self.required_url = download_url
            self.required_notes = notes
            return True
        delay = self.retry_interval if error else self.check_interval
        self.next_check_at = now_mono + delay
        return False


def parse_semver(version_str: str) -> Tuple[int, ...]:
    cleaned = (version_str or '').strip().lstrip('vV')
    parts = []
    for token in cleaned.split('.'):
        digits = ''.join(ch for ch in token if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts) or (0,)


def is_newer_version(remote: str, local: str = __version__) -> bool:
    return parse_semver(remote) > parse_semver(local)


class UpdateService:
    def __init__(self, manifest_url: str = UPDATE_MANIFEST_URL) -> None:
        self.manifest_url = (manifest_url or '').strip()
        self.last_release_notes: str = ''

    @property
    def is_configured(self) -> bool:
        return bool(self.manifest_url)

    def check_async(
        self,
        on_result: Callable[[Optional[str], Optional[str], Optional[str]], None],
    ) -> None:
        """
        Check for a newer release in a background thread.
        Calls on_result(remote_version, download_url, error_message).
        """
        if not self.is_configured:
            on_result(None, None, 'Update URL not configured')
            return

        def worker() -> None:
            try:
                version, download_url = self._fetch_manifest()
                if version and download_url and is_newer_version(version, __version__):
                    on_result(version, download_url, None)
                else:
                    on_result(None, None, None)
            except Exception as exc:
                on_result(None, None, str(exc))

        threading.Thread(target=worker, daemon=True).start()

    def download_and_apply_async(
        self,
        download_url: str,
        on_complete: Callable[[bool, str], None],
    ) -> None:
        """Download new .pyz bundle, verify it, replace ~/.local/bin/salat-widget atomically."""
        def worker() -> None:
            tmp_path = INSTALL_BIN_PATH + '.tmp'
            try:
                os.makedirs(os.path.dirname(INSTALL_BIN_PATH), exist_ok=True)
                req = urllib.request.Request(
                    download_url,
                    headers={'User-Agent': f'SalatDesktopWidget/{__version__}'},
                )
                with urllib.request.urlopen(req, timeout=20) as resp:
                    payload = resp.read()

                with open(tmp_path, 'wb') as f:
                    f.write(payload)

                if not zipfile.is_zipfile(tmp_path):
                    raise ValueError('Downloaded file is not a valid widget bundle.')

                with zipfile.ZipFile(tmp_path, 'r') as zf:
                    names = zf.namelist()
                    if '__main__.py' not in names and '__main__.pyc' not in names:
                        raise ValueError('Bundle is missing entrypoint.')

                os.chmod(tmp_path, 0o755)
                os.replace(tmp_path, INSTALL_BIN_PATH)
                on_complete(True, INSTALL_BIN_PATH)
            except Exception as exc:
                if os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass
                on_complete(False, str(exc))

        threading.Thread(target=worker, daemon=True).start()

    @staticmethod
    def restart_installed() -> None:
        if os.path.exists(INSTALL_BIN_PATH):
            os.execv(INSTALL_BIN_PATH, [INSTALL_BIN_PATH])
        else:
            os.execv(sys.executable, [sys.executable] + sys.argv)

    def _fetch_via_github_web(self, owner: str, repo: str) -> Tuple[Optional[str], Optional[str]]:
        """Resolve latest release tag via github.com/releases/latest redirect (no API rate limit)."""
        latest_url = f'https://github.com/{owner}/{repo}/releases/latest'
        req = urllib.request.Request(
            latest_url,
            headers={'User-Agent': f'SalatDesktopWidget/{__version__}'},
            method='HEAD',
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            final_url = resp.geturl()
        tag = parse_github_tag_from_url(final_url)
        if not tag:
            return (None, None)
        download_url = f'https://github.com/{owner}/{repo}/releases/download/{tag}/salat-widget.pyz'
        self.last_release_notes = ''
        return (tag, download_url)

    def _fetch_manifest(self) -> Tuple[Optional[str], Optional[str]]:
        gh_repo = parse_github_repo(self.manifest_url)
        api_err: Optional[Exception] = None
        try:
            req = urllib.request.Request(
                self.manifest_url,
                headers={
                    'User-Agent': f'SalatDesktopWidget/{__version__}',
                    'Accept': 'application/vnd.github+json, application/json',
                },
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode('utf-8'))

            version, download_url, notes = parse_manifest(data)
            if version and download_url:
                self.last_release_notes = notes
                return (version, download_url)
        except Exception as exc:
            api_err = exc

        if gh_repo is not None:
            owner, repo = gh_repo
            return self._fetch_via_github_web(owner, repo)

        if api_err is not None:
            raise api_err
        return (None, None)
