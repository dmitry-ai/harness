# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Adapt chrome-headless-shell to Stable 159 with User-Agent and Client Hints override": https://github.com/dmitry-ai/harness/issues/729
from __future__ import annotations
from pathlib import Path
import re
_FULL_VERSION_RE = re.compile(r'(\d+\.\d+\.\d+\.\d+)')
_MAJOR_VERSION_RE = re.compile(r'/(\d+)(?:\.|\b)')
class UserAgentProfile:
	DEFAULT_VERSION = '159.0.8154.59'
	# @used-by :meth:`UserAgentProfile.from_browser_version()`
	# @used-by :meth:`UserAgentProfile.from_executable()`
	def __init__(self, full_version: str, suffix: str='') -> None:
		clean_ver = (full_version or '').strip()
		self.full_version = clean_ver if _FULL_VERSION_RE.fullmatch(clean_ver) else self.DEFAULT_VERSION
		self.major = self.full_version.split('.', 1)[0]
		self.suffix = (suffix or '').strip()
		base = f'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{self.major}.0.0.0 Safari/537.36'
		self.user_agent = f'{base} {self.suffix}' if self.suffix else base
	# @used-by :meth:`Df.Harness.Text.Browser.HeadlessDomCollector.HeadlessDomCollector.__capture_in_shell()`
	# @used-by :meth:`test_headless_user_agent.HeadlessUserAgentTests.test_02_user_agent_profile_builds_coherent_ua_and_cdp_metadata()`
	def cdp_override_params(self) -> dict:
		brands = [{'brand': 'Chromium', 'version': self.major}, {'brand': 'Google Chrome', 'version': self.major}, {'brand': 'Not;A=Brand', 'version': '99'}]
		full_list = [{'brand': 'Chromium', 'version': self.full_version}, {'brand': 'Google Chrome', 'version': self.full_version}, {'brand': 'Not;A=Brand', 'version': '99.0.0.0'}]
		return {'userAgent': self.user_agent, 'platform': 'Win32', 'userAgentMetadata': {'brands': brands, 'fullVersionList': full_list, 'platform': 'Windows', 'platformVersion': '10.0.0', 'architecture': 'x86', 'model': '', 'mobile': False, 'bitness': '64', 'wow64': False}}
	# @used-by :meth:`Df.Harness.Text.Browser.HeadlessShell.HeadlessShell.__enter__()`
	def cli_flag(self) -> str:
		return f'--user-agent={self.user_agent}'
	# @used-by :func:`Df.Harness.lib.browser.dfh_headless_mcp_args()`
	# @used-by :meth:`Df.Harness.Text.Browser.HeadlessShell.HeadlessShell.__enter__()`
	# @used-by :meth:`UserAgentProfile.for_shell()`
	@classmethod
	def config_suffix(cls, cfg: dict | None) -> str:
		hs = (cfg or {}).get('text', {}).get('browser', {}).get('headless_shell')
		raw = hs.get('user_agent_suffix') if isinstance(hs, dict) else ''
		return raw.strip() if isinstance(raw, str) else ''
	# @used-by :meth:`Df.Harness.Text.Browser.HeadlessDomCollector.HeadlessDomCollector.__capture_in_shell()`
	@classmethod
	def for_shell(cls, shell, cfg: dict | None) -> UserAgentProfile:
		suffix = cls.config_suffix(cfg)
		browser = (getattr(shell, 'version', None) or {}).get('Browser')
		if isinstance(browser, str) and _FULL_VERSION_RE.search(browser):
			r = cls.from_browser_version(browser, suffix=suffix)
		else:
			r = cls.from_executable(getattr(shell, 'executable', None), suffix=suffix)
		return r
	# @used-by :meth:`UserAgentProfile.for_shell()`
	# @used-by :meth:`test_headless_user_agent.HeadlessUserAgentTests.test_02_user_agent_profile_builds_coherent_ua_and_cdp_metadata()`
	@classmethod
	def from_browser_version(cls, browser: str | None, *, suffix: str='') -> UserAgentProfile:
		raw = browser or ''
		m_full = _FULL_VERSION_RE.search(raw)
		if None is not m_full:
			ver = m_full.group(1)
		else:
			m_maj = _MAJOR_VERSION_RE.search(raw)
			ver = f'{m_maj.group(1)}.0.0.0' if None is not m_maj else cls.DEFAULT_VERSION
		return cls(ver, suffix=suffix)
	# @used-by :func:`Df.Harness.lib.browser.dfh_headless_mcp_args()`
	# @used-by :meth:`Df.Harness.Text.Browser.HeadlessShell.HeadlessShell.__enter__()`
	# @used-by :meth:`UserAgentProfile.for_shell()`
	# @used-by :meth:`test_headless_user_agent.HeadlessUserAgentTests.test_02_user_agent_profile_builds_coherent_ua_and_cdp_metadata()`
	@classmethod
	def from_executable(cls, executable: Path | str | None, *, suffix: str='') -> UserAgentProfile:
		raw = str(executable or '')
		m_full = _FULL_VERSION_RE.search(raw)
		return cls(m_full.group(1) if None is not m_full else cls.DEFAULT_VERSION, suffix=suffix)
	# @used-by :func:`Df.Harness.lib.browser.dfh_headless_mcp_args()`
	def mcp_flag(self) -> str:
		return f'--chromeArg=--user-agent={self.user_agent}'
