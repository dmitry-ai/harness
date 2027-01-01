# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-30
# "Extract ChromePipeRunner inline Node.js blob into chrome_pipe_install.mjs":
# https://github.com/dmitry-ai/harness/issues/1374
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Apps.Magento.Aspect.MagentoCommentDiffSpecification import MagentoCommentDiffSpecification
# 2026-12-30
# "Extract WorktreeLockFinder inline PowerShell query into find_win32_processes.ps1":
# https://github.com/dmitry-ai/harness/issues/1382
from Df.Harness.Git.WorktreeLockFinder import WorktreeLockFinder
# 2026-12-30
# "Extract Doc5ReplayAuditor inline Python blob into doc5_worktree_corpus_runner.py":
# https://github.com/dmitry-ai/harness/issues/1381
from Df.Harness.Grounding.Doc5ReplayAuditor import Doc5ReplayAuditor
from Df.Harness.Text.Browser.ChromePipeRunner import ChromePipeRunner
# 2026-12-30
# "Extract ChromeSettingsPipeRunner inline Node.js blob into chrome_settings_pipe.mjs":
# https://github.com/dmitry-ai/harness/issues/1375
from Df.Harness.Text.Browser.ChromeSettingsPipeRunner import ChromeSettingsPipeRunner
# 2026-12-30
# "Extract Win32ChromeAdapter inline PowerShell scripts into native .ps1 files":
# https://github.com/dmitry-ai/harness/issues/1383
from Df.Harness.Text.Browser.Win32ChromeAdapter import Win32ChromeAdapter
# 2026-12-30
# "Extract codex_control inline Node.js blob into codex_shared_control.mjs":
# https://github.com/dmitry-ai/harness/issues/1376
from Df.Harness.lib import doc5_worktree_corpus_runner
from Df.Harness.lib.codex_control import dfh_shared_control
# 2026-12-30
# "Extract native_links inline Node.js junction blob into create_junction.mjs":
# https://github.com/dmitry-ai/harness/issues/1378
from Df.Harness.lib.native_links import dfh_directory_link
import io
import json
import sys
import tempfile
import unittest
# 2026-12-30
# "Extract MagentoCommentDiffSpecification tokenizer PHP blob into comment_diff_tokenize.php":
# https://github.com/dmitry-ai/harness/issues/1358
class T176(unittest.TestCase):
	_PHP_DIR = Path(__file__).resolve().parents[2] / 'scripts/Df/Apps/Magento/Php'
	# 2026-12-30
	# "Extract MagentoCommentDiffSpecification tokenizer PHP blob into comment_diff_tokenize.php":
	# https://github.com/dmitry-ai/harness/issues/1358
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		seen: list[list[str]] = []
		toks = json.dumps([[['T_OPEN_TAG', 0, 6], ['T_VARIABLE', 6, 2]], [['T_OPEN_TAG', 0, 6], ['T_COMMENT', 6, 6], ['T_VARIABLE', 12, 2]]]).encode('utf-8')
		# @used-by :meth:`T176.t1()`
		def _run(cmd: list[str], **_kw: object) -> SimpleNamespace:
			seen.append(list(cmd))
			return SimpleNamespace(returncode=0, stderr=b'', stdout=toks)
		with patch('Df.Apps.Magento.Aspect.MagentoCommentDiffSpecification.subprocess.run', side_effect=_run):
			ok = MagentoCommentDiffSpecification.is_comment_only('a.php', '<?php\n$x', '<?php\n// ok\n$x')
		# 2027-01-01
		# "Refactor PHP lexer helper scripts into one-class PascalCase commands":
		# https://github.com/dmitry-ai/harness/issues/1644
		expected = (self._PHP_DIR / 'CommentDiffTokenizer.php').resolve()
		self.assertTrue(ok and expected.is_file())
		self.assertEqual(['php', '-d', 'short_open_tag=0', str(expected)], seen[0])
		self.assertNotIn('-r', seen[0])
	# 2026-12-30
	# "Extract MagentoCommentDiffSpecification tokenizer PHP blob into comment_diff_tokenize.php":
	# https://github.com/dmitry-ai/harness/issues/1358
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with patch('Df.Apps.Magento.Aspect.MagentoCommentDiffSpecification.subprocess.run', return_value=SimpleNamespace(returncode=2, stderr=b'', stdout=b'')):
			self.assertFalse(MagentoCommentDiffSpecification.is_comment_only('a.php', '<?php\n$x', '<?php\n// ok\n$x'))
	# 2026-12-30
	# "Extract ChromePipeRunner inline Node.js blob into chrome_pipe_install.mjs":
	# https://github.com/dmitry-ai/harness/issues/1374
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		seen: list[tuple[list[str], dict[str, str]]] = []
		out = json.dumps([{'extension_id': 'hid', 'path': 'e1', 'profile_directory': 'Default'}])
		# @used-by :meth:`T176.t3()`
		def _run(cmd: list[str], **kw: object) -> SimpleNamespace:
			seen.append((list(cmd), dict(kw.get('env') or {})))
			return SimpleNamespace(returncode=0, stderr='', stdout=out)
		with patch('Df.Harness.Text.Browser.ChromePipeRunner.dfh_node_binary', return_value='node'), patch('Df.Harness.Text.Browser.ChromePipeRunner.WorkerSemaphore.browser_slot', return_value=nullcontext()), patch('Df.Harness.Text.Browser.ChromePipeRunner.subprocess.run', side_effect=_run):
			res = ChromePipeRunner({}).run(chrome_exe=Path('chrome.exe'), launch_args=['--x'], profile_name='Default', profile_dir=Path('p'), ext_paths=['e1'], harness_extension_id='hid')
		expected = (Path(__file__).resolve().parents[2] / 'scripts/Df/Harness/Text/Browser/Js/chrome_pipe_install.mjs').resolve()
		self.assertTrue(expected.is_file() and 1 == len(res) and 'hid' == res[0]['extension_id'])
		self.assertEqual(['node', str(expected)], seen[0][0])
		self.assertTrue('-e' not in seen[0][0] and '--input-type=module' not in seen[0][0])
		cfg = json.loads(seen[0][1]['HARNESS_EXT_INSTALL_CFG'])
		self.assertEqual(('Default', 'hid'), (cfg['profileName'], cfg['harnessExtensionId']))
	# 2026-12-30
	# "Extract ChromeSettingsPipeRunner inline Node.js blob into chrome_settings_pipe.mjs":
	# https://github.com/dmitry-ai/harness/issues/1375
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		seen: list[tuple[list[str], dict[str, str]]] = []
		out = json.dumps({'failed': {}, 'failed_uninstalls': {}, 'uninstalled': ['ext1']})
		# @used-by :meth:`T176.t4()`
		def _popen(cmd: list[str], **kw: object) -> SimpleNamespace:
			seen.append((list(cmd), dict(kw.get('env') or {})))
			return SimpleNamespace(communicate=lambda **_k: (out, ''), poll=lambda: 0, returncode=0)
		with patch('Df.Harness.Text.Browser.ChromeSettingsPipeRunner.dfh_node_binary', return_value='node'), patch('Df.Harness.Text.Browser.ChromeSettingsPipeRunner.WorkerSemaphore.browser_slot', return_value=nullcontext()), patch('Df.Harness.Text.Browser.ChromeSettingsPipeRunner.subprocess.Popen', side_effect=_popen):
			res = ChromeSettingsPipeRunner({}).apply_profile(chrome_exe=Path('chrome.exe'), launch_args=['--x'], profile_name='Default', updates={'a.b': True}, uninstall_exts=['ext1'])
		expected = (Path(__file__).resolve().parents[2] / 'scripts/Df/Harness/Text/Browser/Js/chrome_settings_pipe.mjs').resolve()
		self.assertTrue(expected.is_file() and ['ext1'] == res['uninstalled'])
		self.assertEqual(['node', str(expected)], seen[0][0])
		self.assertTrue('-e' not in seen[0][0] and '--input-type=module' not in seen[0][0])
		cfg = json.loads(seen[0][1]['HARNESS_SETTINGS_SYNC_CFG'])
		self.assertEqual(('apply', {'a.b': True}, ['ext1']), (cfg['mode'], cfg['updates'], cfg['uninstallExts']))
	# 2026-12-30
	# "Extract codex_control inline Node.js blob into codex_shared_control.mjs":
	# https://github.com/dmitry-ai/harness/issues/1376
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		seen: list[tuple[list[str], str]] = []
		ui_path = Path(__file__).resolve()
		# @used-by :meth:`T176.t5()`
		def _run(cmd: list[str], **kw: object) -> SimpleNamespace:
			seen.append((list(cmd), str(kw.get('input') or '')))
			return SimpleNamespace(returncode=0, stderr='', stdout='{"ok": true}')
		res = dfh_shared_control({'command': 'ping'}, platform_settings_fn=lambda _n: {'node': 'node', 'ui_manage': str(ui_path)}, run_fn=_run)
		expected = (Path(__file__).resolve().parents[2] / 'scripts/Df/Harness/Platform/Codex/codex_shared_control.mjs').resolve()
		self.assertTrue(expected.is_file() and True is res['ok'])
		self.assertEqual(['node', str(expected), ui_path.as_uri()], seen[0][0])
		self.assertTrue('-e' not in seen[0][0] and '--input-type=module' not in seen[0][0])
		self.assertEqual({'command': 'ping'}, json.loads(seen[0][1]))
	# 2026-12-30
	# "Extract native_links inline Node.js junction blob into create_junction.mjs":
	# https://github.com/dmitry-ai/harness/issues/1378
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		seen: list[list[str]] = []
		# @used-by :meth:`T176.t6()`
		def _run(cmd: list[str], **_kw: object) -> SimpleNamespace:
			seen.append(list(cmd))
			return SimpleNamespace(returncode=0, stderr='', stdout='')
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tgt, dst = (root / 'src', root / 'dst/link')
			tgt.mkdir()
			with patch('Df.Harness.lib.native_links.os.name', 'nt'), patch('Df.Harness.lib.native_links.subprocess.run', side_effect=_run):
				dfh_directory_link(tgt, dst, root, settings_fn=lambda _p=None: {'platforms': {'codex': {'node': 'node'}}})
		expected = (Path(__file__).resolve().parents[2] / 'scripts/Df/Harness/Config/Js/create_junction.mjs').resolve()
		self.assertTrue(expected.is_file())
		self.assertEqual(['node', str(expected), str(tgt), str(dst)], seen[0])
		self.assertNotIn('-e', seen[0])
	# 2026-12-30
	# "Extract Doc5ReplayAuditor inline Python blob into doc5_worktree_corpus_runner.py":
	# https://github.com/dmitry-ai/harness/issues/1381
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		seen: list[list[str]] = []
		# @used-by :meth:`T176.t7()`
		def _run(cmd: list[str], **_kw: object) -> SimpleNamespace:
			seen.append(list(cmd))
			return SimpleNamespace(returncode=0, stderr='', stdout='{"checked": 3, "false_negatives": [], "false_positives": [], "valid": true}\n')
		with tempfile.TemporaryDirectory() as td:
			wt = Path(td).resolve()
			fx = wt / 'tests/fixtures/feature_turns'
			with patch('Df.Harness.Grounding.Doc5ReplayAuditor.subprocess.run', side_effect=_run):
				res = Doc5ReplayAuditor.run_worktree_corpus_subprocess(wt, fx)
		expected = (Path(__file__).resolve().parents[2] / 'scripts/Df/Harness/lib/doc5_worktree_corpus_runner.py').resolve()
		self.assertTrue(expected.is_file() and res['valid'] and 3 == res['checked'])
		self.assertEqual([sys.executable, '-P', '-X', 'utf8', str(expected), str(wt / 'scripts'), str(fx), str(wt)], seen[0])
		self.assertTrue('-c' not in seen[0] and '-I' not in seen[0] and '-P' in seen[0])
	# 2026-12-30
	# "Extract Doc5ReplayAuditor inline Python blob into doc5_worktree_corpus_runner.py":
	# https://github.com/dmitry-ai/harness/issues/1381
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		sdir = (Path(__file__).resolve().parents[2] / 'scripts').resolve()
		lib_dir = str(Path(doc5_worktree_corpus_runner.__file__).resolve().parent)
		buf = io.StringIO()
		with patch.object(sys, 'stdout', buf), patch.object(sys, 'path', [lib_dir, *sys.path]), patch.object(Doc5ReplayAuditor, 'audit_worktree_corpora', return_value={'checked': 2, 'valid': True}) as m_aud:
			doc5_worktree_corpus_runner.main([str(sdir), str(sdir / 'fx'), str(sdir.parent)])
			stripped = lib_dir.casefold() not in [str(Path(e).resolve()).casefold() for e in sys.path if e]
			first_path = sys.path[0]
		self.assertTrue(stripped and str(sdir) == first_path)
		m_aud.assert_called_once_with(sdir.parent, sdir / 'fx')
		self.assertEqual({'checked': 2, 'valid': True}, json.loads(buf.getvalue()))
	# 2026-12-30
	# "Extract WorktreeLockFinder inline PowerShell query into find_win32_processes.ps1":
	# https://github.com/dmitry-ai/harness/issues/1382
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		seen: list[list[str]] = []
		with tempfile.TemporaryDirectory() as td:
			wt = Path(td).resolve()
			row = json.dumps({'CommandLine': f'python "{wt}/run.py"', 'Name': 'python.exe', 'ProcessId': 4242})
			# @used-by :meth:`T176.t9()`
			def _run(cmd: list[str], **_kw: object) -> SimpleNamespace:
				seen.append(list(cmd))
				return SimpleNamespace(returncode=0, stderr='', stdout=row)
			with patch('Df.Harness.Git.WorktreeLockFinder.df_is_windows', return_value=True), patch('Df.Harness.Git.WorktreeLockFinder.shutil.which', return_value='pwsh'), patch('Df.Harness.Git.WorktreeLockFinder.subprocess.run', side_effect=_run):
				found = WorktreeLockFinder(wt).find()
		expected = (Path(__file__).resolve().parents[2] / 'scripts/Df/Harness/Git/Ps/find_win32_processes.ps1').resolve()
		self.assertTrue(expected.is_file() and (not hasattr(sys.modules[WorktreeLockFinder.__module__], '_PS_PROC_QUERY')))
		self.assertEqual(['pwsh', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', str(expected)], seen[0])
		self.assertTrue('-Command' not in seen[0] and 1 == len(found) and 4242 == found[0]['pid'])
	# 2026-12-30
	# "Extract Win32ChromeAdapter inline PowerShell scripts into native .ps1 files":
	# https://github.com/dmitry-ai/harness/issues/1383
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		calls: list[tuple[list[str], dict[str, str]]] = []
		outs = ['', '{"launched":true,"pid":77}', '[{"pid":9}]', '[{"args":"--p"}]']
		# @used-by :meth:`T176.t10()`
		def _run(cmd: list[str], **kw: object) -> SimpleNamespace:
			calls.append((list(cmd), dict(kw.get('env') or {})))
			return SimpleNamespace(returncode=0, stderr='', stdout=outs[len(calls) - 1])
		adp = Win32ChromeAdapter(pwsh_exe='pwsh')
		with tempfile.TemporaryDirectory() as td, patch('Df.Harness.Text.Browser.Win32ChromeAdapter.os.name', 'nt'), patch('Df.Harness.Text.Browser.Win32ChromeAdapter.subprocess.run', side_effect=_run):
			res = (adp.close_via_uia(123), adp.launch_detached(Path('chrome.exe'), ['--a']), adp.list_chrome_processes(), adp.read_shortcut_rows(Path(td)))
		ps_dir = (Path(__file__).resolve().parents[2] / 'scripts/Df/Harness/Text/Browser/Ps').resolve()
		names = ('uia_exit_chrome.ps1', 'wmi_launch_chrome.ps1', 'list_chrome_pids.ps1', 'read_chrome_shortcuts.ps1')
		self.assertTrue(all(((ps_dir / n).is_file() for n in names)))
		self.assertEqual([['pwsh', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', str(ps_dir / n)] for n in names], [c[0] for c in calls])
		self.assertTrue(all(('-Command' not in c[0] for c in calls)) and '123' == calls[0][1]['HARNESS_CHROME_HWND'] and 'chrome.exe' in calls[1][1]['HARNESS_CHROME_CMD'] and bool(calls[3][1]['HARNESS_SHORTCUT_DIR']))
		self.assertEqual((True, 77, 9, '--p'), (res[0], res[1]['pid'], res[2][0]['pid'], res[3][0]['args']))