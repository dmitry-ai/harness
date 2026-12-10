# 2026-12-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-10 "Open authenticated tabs from a verified Default tab without M-2A": https://github.com/dmitry-ai/harness/issues/669
from __future__ import annotations
from copy import deepcopy
from pathlib import Path
from typing import override
import json
import os
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from Df.Harness.Text.Browser.AnchorExtensionJunction import AnchorExtensionJunction
from Df.Harness.Text.Browser.GuardedCdp import GuardedCdp
from test_opener_tab_creation import _OpenerFakeCdp
class AnchorExtensionJunctionTests(unittest.TestCase):
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self) -> None:
		self.temp = tempfile.TemporaryDirectory()
		self.addCleanup(self.temp.cleanup)
		self.base = Path(self.temp.name).resolve()
		self.ext = self.base / 'v2' / 'browser_extension'
		self.ext.mkdir(parents=True)
		(self.ext / 'manifest.json').write_text('{"name": "Harness Profile Anchor"}', encoding='utf-8')
		self.stable = self.base / 'v1' / 'browser_extension'
	# @used-by :mod:`unittest`
	def test_01_missing_stable_path_becomes_a_junction_to_the_current_extension_folder(self) -> None:
		res = AnchorExtensionJunction(self.stable, self.ext).ensure()
		self.assertEqual('created', res['status'])
		self.assertEqual('Harness Profile Anchor', json.loads((self.stable / 'manifest.json').read_text(encoding='utf-8'))['name'])
		self.assertEqual('ok', AnchorExtensionJunction(self.stable, self.ext).ensure()['status'])
	# @used-by :mod:`unittest`
	def test_02_stale_junction_is_repointed_without_touching_the_old_target(self) -> None:
		old = self.base / 'old'
		old.mkdir()
		(old / 'keep.txt').write_text('keep', encoding='utf-8')
		self.stable.parent.mkdir(parents=True)
		AnchorExtensionJunction(self.stable, old).ensure()
		res = AnchorExtensionJunction(self.stable, self.ext).ensure()
		self.assertEqual('repointed', res['status'])
		self.assertTrue((self.stable / 'manifest.json').is_file())
		self.assertEqual('keep', (old / 'keep.txt').read_text(encoding='utf-8'))
	# @used-by :mod:`unittest`
	def test_03_real_directory_and_missing_target_are_reported_without_changes(self) -> None:
		self.stable.mkdir(parents=True)
		(self.stable / 'mine.txt').write_text('mine', encoding='utf-8')
		self.assertEqual('blocked', AnchorExtensionJunction(self.stable, self.ext).ensure()['status'])
		self.assertEqual('mine', (self.stable / 'mine.txt').read_text(encoding='utf-8'))
		self.assertEqual('target_missing', AnchorExtensionJunction(self.base / 'x' / 'y', self.base / 'nope').ensure()['status'])
	# @used-by :mod:`unittest`
	def test_04_check_mode_reports_without_creating_and_config_without_keys_is_skipped(self) -> None:
		self.assertEqual('missing', AnchorExtensionJunction(self.stable, self.ext).ensure(check=True)['status'])
		self.assertFalse(os.path.lexists(self.stable))
		self.assertIsNone(AnchorExtensionJunction.from_profile({'extension_path': str(self.ext)}))
		self.assertIsNone(AnchorExtensionJunction.from_profile(None))
		built = AnchorExtensionJunction.from_profile({'extension_path': str(self.ext), 'extension_stable_path': str(self.stable)})
		self.assertEqual('created', built.ensure()['status'])
	# @used-by :mod:`unittest`
	def test_05_guarded_capture_restores_the_stable_path_when_m2a_is_absent(self) -> None:
		browser = _OpenerFakeCdp()
		root = self.base / 'project'
		root.mkdir()
		browser.user_data_dir = str(root)
		browser.create_fail_once = True
		cfg = {'workspace_root': str(root), 'platforms': {'antigravity': {'browser': {'cdp_port': 9222}}}, 'text': {'browser': {'primary_session_id': 'chrome-default', 'sessions': {'chrome-default': {'surface': 'browser', 'endpoint': 'http://127.0.0.1:9222', 'profile': {'path': str(root), 'argument': '--user-data-dir', 'extension_id': 'extanchorid', 'extension_path': str(self.ext), 'extension_stable_path': str(self.stable), 'sentinel_origin': 'https://harness-profile.invalid', 'sentinel_cookie_name': '__harness_primary_profile'}, 'target_url_patterns': ['https://*', 'http://*'], 'allowed_operations': ['read', 'screenshot', 'create', 'navigate', 'write', 'close']}}}}}
		cap = GuardedCdp(root, {'session_id': 'chrome-default'}, config=deepcopy(cfg), http_get=browser.get, cdp_call=browser.call).capture_authenticated_dom('https://example.invalid/case/5')
		self.assertEqual('default_opener_tab', cap['target_mode'])
		self.assertTrue((self.stable / 'manifest.json').is_file())
	# @used-by :mod:`unittest`
	def test_06_from_config_reads_the_primary_session_profile(self) -> None:
		profile = {'extension_path': str(self.ext), 'extension_stable_path': str(self.stable)}
		cfg = {'text': {'browser': {'primary_session_id': 'p', 'sessions': {'p': {'profile': profile}}}}}
		self.assertEqual('missing', AnchorExtensionJunction.from_config(cfg).ensure(check=True)['status'])
		self.assertIsNone(AnchorExtensionJunction.from_config({}))
if '__main__' == __name__:
	unittest.main()
