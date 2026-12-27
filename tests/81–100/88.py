# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Text.Browser.GuardedCdp import GuardedCdp
import tempfile
import unittest
# 2026-12-27
# "Preserve persistent CDP mux in GuardedCdp preflight":
# https://github.com/dmitry-ai/harness/issues/1078
class T88(unittest.TestCase):
	# 2026-12-27
	# "Preserve persistent CDP mux in GuardedCdp preflight":
	# https://github.com/dmitry-ai/harness/issues/1078
	# @used-by :meth:`T88.t1()`
	# @used-by :meth:`T88.t2()`
	# @used-by :meth:`T88.t3()`
	def _build_guard(self, root: Path, cdp_call=None) -> GuardedCdp:
		cfg = {'text': {'browser': {'node': 'node', 'sessions': {'chrome-default': {'surface': 'browser', 'endpoint': 'http://127.0.0.1:9222', 'profile': {'path': 'C:/ChromeU', 'argument': '--user-data-dir'}, 'target_url_patterns': ['https://*'], 'allowed_operations': ['read']}}}}}
		return GuardedCdp(root, {'session_id': 'chrome-default'}, config=cfg, cdp_call=cdp_call)
	# 2026-12-27
	# "Preserve persistent CDP mux in GuardedCdp preflight":
	# https://github.com/dmitry-ai/harness/issues/1078
	# @used-by :meth:`T88.t1()`
	# @used-by :meth:`T88.t2()`
	# @used-by :meth:`T88.t3()`
	def _capture_preflight_cdp_call(self, guard: GuardedCdp):
		captured: list = []
		# @used-by :meth:`T88._capture_preflight_cdp_call()`
		def fake_preflight(*_args, **kwargs):
			captured.append(kwargs.get('cdp_call'))
			return SimpleNamespace(check=lambda: {'valid': True, 'profile': {'status': 'verified'}, 'target': {'status': 'omitted'}, 'issues': []})
		with patch('Df.Harness.Text.Browser.GuardedCdp.PreflightChecker', side_effect=fake_preflight):
			guard._GuardedCdp__check(require_target=False)
		return captured[0]
	# 2026-12-27
	# "Preserve persistent CDP mux in GuardedCdp preflight":
	# https://github.com/dmitry-ai/harness/issues/1078
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			guard = self._build_guard(Path(td))
			self.assertIsNone(self._capture_preflight_cdp_call(guard))
	# 2026-12-27
	# "Preserve persistent CDP mux in GuardedCdp preflight":
	# https://github.com/dmitry-ai/harness/issues/1078
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		# @used-by :meth:`T88.t2()`
		def custom_call(_url, _method, _params):
			return {}
		with tempfile.TemporaryDirectory() as td:
			guard = self._build_guard(Path(td), cdp_call=custom_call)
			self.assertIs(custom_call, self._capture_preflight_cdp_call(guard))
	# 2026-12-27
	# "Preserve persistent CDP mux in GuardedCdp preflight":
	# https://github.com/dmitry-ai/harness/issues/1078
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# @used-by :meth:`T88.t3()`
		def patched_call(_url, _method, _params):
			return {}
		with tempfile.TemporaryDirectory() as td:
			guard = self._build_guard(Path(td))
			guard.call_native = patched_call
			self.assertIs(patched_call, self._capture_preflight_cdp_call(guard))