# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-28
# "Use os.scandir in TestLayoutSpecification bucket discovery":
# https://github.com/dmitry-ai/harness/issues/1150
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Completion.EnvIsolationAuditor import EnvIsolationAuditor
# 2026-12-27 "Eliminate PreToolUse lazy-import and env-audit duration regressions": https://github.com/dmitry-ai/harness/issues/1042
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.PythonIntegrity import PythonIntegrity
# 2026-12-27 "Eliminate PreToolUse lazy-import and env-audit duration regressions": https://github.com/dmitry-ai/harness/issues/1042
from Df.Harness.Gate.RepoTouchLedger import RepoTouchLedger
from Df.Harness.Gate.UnresolvedActionLedger import UnresolvedActionLedger
from Df.Harness.Gate.XrefWorktreeGate import XrefWorktreeGate
from Df.Harness.Git.PolyglotTestRunner import PolyglotTestRunner
from Df.Harness.Git.RepoHealthChecker import RepoHealthChecker
from Df.Harness.Grounding.Doc5ReplayAuditor import Doc5ReplayAuditor
# 2026-12-27 "Prune bulk log and code-mirror directories in Tier0Index.__scan_base_dir": https://github.com/dmitry-ai/harness/issues/1027
from Df.Harness.Grounding.Tier0Index import Tier0Index
# 2026-12-27 "Eliminate PreToolUse lazy-import and env-audit duration regressions": https://github.com/dmitry-ai/harness/issues/1042
from Df.Harness.Issue.IssueFirstPreToolReceipt import IssueFirstPreToolReceipt
from Df.Harness.Platform.OpenCode.PreToolSnapshotCache import PreToolSnapshotCache
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
# 2026-12-28
# "Use os.scandir in TestLayoutSpecification bucket discovery":
# https://github.com/dmitry-ai/harness/issues/1150
from Df.Harness.Tdd.TestLayoutSpecification import TestLayoutSpecification
from Df.Harness.Tdd.WriteClassificationReceipt import WriteClassificationReceipt
from Df.Harness.lib.env_isolation_ops import WORKTREE_LAND_GATE_CONTRACTS, _has_env_audit_signal, dfh_audit_metadata_test_env_isolation, dfh_audit_worktree_land_gate_contracts
# 2026-12-28
# "Pre-seed module fixtures for remaining borderline duration tests":
# https://github.com/dmitry-ai/harness/issues/1138
import atexit
import importlib
# 2026-12-28
# "Use os.scandir in TestLayoutSpecification bucket discovery":
# https://github.com/dmitry-ai/harness/issues/1150
import os
import sys
import tempfile
import unittest
# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
class T19(unittest.TestCase):
	# 2026-12-27 "Eliminate PreToolUse lazy-import and env-audit duration regressions": https://github.com/dmitry-ai/harness/issues/1042
	# 2026-12-28
	# "Pre-seed module fixtures for remaining borderline duration tests":
	# https://github.com/dmitry-ai/harness/issues/1138
	_T10_BASE: Path | None = None
	# 2026-12-29
	# "Reduce WriteClassificationReceipt signatures to four total parameters":
	# https://github.com/dmitry-ai/harness/issues/1204
	_WARM = (ActiveTurnPointer, PreToolSnapshotCache, RepoTouchLedger, *(importlib.import_module(m) for m in ('Df.Harness.Aspect.Observers.PreToolReceiptObserver', 'Df.Harness.Aspect.StageAdapter', 'Df.Harness.Gate.HookWorkspaceLocator', 'Df.Harness.Gate.StallCircuitGate', 'Df.Harness.Gate.TurnTelemetryRecorder', 'Df.Harness.Tdd.CodeClassifier', 'Df.Harness.Tdd.DiffExecutability', 'Df.Harness.Tdd.WorktreeScope', 'agent_tools.shell_audit')), EnvIsolationAuditor(Path(__file__).resolve().parents[2] / 'tests', scripts_dir=Path(__file__).resolve().parents[2] / 'scripts').run())
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		to_cls = sys.modules[PolyglotTestRunner.__module__].subprocess.TimeoutExpired
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			watched = root / 'state.json'
			watched.write_text('{"state": "ok"}', encoding='utf-8')
			spec = {'test_command': ['fake'], 'timeout_seconds': 5, 'watch_host_files': [str(watched)]}
			ok, res = PolyglotTestRunner(root, root, spec=spec, run_fn=lambda *a, **kw: SimpleNamespace(returncode=0, stdout='ok', stderr='')).run()
			self.assertTrue(ok)
			self.assertEqual(0, res['exit_code'])
			ok_m, res_m = PolyglotTestRunner(root, root, spec=spec, run_fn=lambda *a, **kw: T19._mut_watched(watched)).run()
			self.assertFalse(ok_m)
			self.assertEqual('host_mutation', res_m['failure_stage'])
			ok_t, res_t = PolyglotTestRunner(root, root, spec=spec, run_fn=lambda *a, **kw: T19._raise_err(to_cls(['fake'], 5))).run()
			self.assertFalse(ok_t)
			self.assertTrue(res_t['timed_out'])
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			spec = {'health_command': ['fake-health'], 'health_ok_exit_codes': [0], 'health_skip_exit_codes': [2], 'health_skip_states': ['unavailable']}
			ok_r = RepoHealthChecker(root, spec=spec, force=True, run_fn=lambda *a, **kw: SimpleNamespace(returncode=0, stdout='{"state": "ready"}', stderr='')).check()
			self.assertTrue(ok_r['ok'])
			self.assertEqual('ready', ok_r['state'])
			sk_r = RepoHealthChecker(root, spec=spec, force=True, run_fn=lambda *a, **kw: SimpleNamespace(returncode=2, stdout='{"state": "unavailable"}', stderr='')).check()
			self.assertTrue(sk_r['ok'] and sk_r['skipped'])
			err_r = RepoHealthChecker(root, spec=spec, force=True, run_fn=lambda *a, **kw: T19._raise_err(OSError('health timeout'))).check()
			self.assertFalse(err_r['ok'])
			self.assertEqual(-1, err_r['exit_code'])
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			wt = Path(td).resolve()
			(wt / 'tests/fixtures/feature_turns').mkdir(parents=True, exist_ok=True)
			with patch('Df.Harness.Grounding.Doc5ReplayAuditor.Doc5ReplayAuditor._Doc5ReplayAuditor__changed_files_in_worktree', return_value=['README.md']):
				sk = Doc5ReplayAuditor(wt, 'main', subprocess_runner=lambda *_a: {'valid': False}).verify_worktree()
			self.assertTrue(sk['valid'] and sk['skipped'])
			gate_rel = next(iter(sorted(Doc5ReplayAuditor.ANSWER_GATE_PATHS)))
			with patch('Df.Harness.Grounding.Doc5ReplayAuditor.Doc5ReplayAuditor._Doc5ReplayAuditor__changed_files_in_worktree', return_value=[gate_rel]):
				bad = Doc5ReplayAuditor(wt, 'main', subprocess_runner=lambda *_a: {'valid': False, 'error': 'timeout', 'false_positives': ['a.json'], 'false_negatives': []}).verify_worktree()
			self.assertFalse(bad['valid'])
			self.assertEqual([gate_rel], bad['touched_gates'])
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			wt = Path(td).resolve()
			(wt / 'scripts').mkdir(parents=True, exist_ok=True)
			(wt / 'scripts/bad.py').write_text('def f():\n\treturn missing_name\n', encoding='utf-8')
			with patch('Df.Harness.Gate.PythonIntegrity.df_git_read_text', return_value='scripts/bad.py\x00'):
				with patch('Df.Harness.Gate.PythonIntegrity.GitBatchBlobReader.read_batch_text', return_value={}):
					errs = PythonIntegrity.verify_worktree(wt, 'main')
			self.assertTrue(any(('Undefined global' in e and 'missing_name' in e for e in errs)), errs)
			(wt / 'scripts/bad.py').write_text('def f():\n\treturn 1\n', encoding='utf-8')
			with patch('Df.Harness.Gate.PythonIntegrity.df_git_read_text', return_value='scripts/bad.py\x00'):
				with patch('Df.Harness.Gate.PythonIntegrity.GitBatchBlobReader.read_batch_text', return_value={}):
					self.assertEqual([], PythonIntegrity.verify_worktree(wt, 'main'))
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			wt = Path(td).resolve()
			(wt / 'scripts').mkdir(parents=True, exist_ok=True)
			(wt / 'scripts/mod.py').write_text('def f():\n\treturn 1\n', encoding='utf-8')
			with patch('Df.Harness.Gate.XrefWorktreeGate.df_git_read_text', return_value='scripts/mod.py\n'):
				with patch('Df.Harness.Gate.XrefWorktreeGate.GitBatchBlobReader.read_batch_text', return_value={}):
					with patch('Df.Harness.Gate.XrefWorktreeGate.XrefChecker.is_governed_repo', return_value=True):
						with patch('Df.Harness.Gate.XrefWorktreeGate.XrefChecker.is_repo_lang_synced', return_value=False):
							errs = XrefWorktreeGate(wt, 'main').verify()
			self.assertTrue(any(('XREF-GATE' in e or '@used-by' in e for e in errs)), errs)
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		repo = Path(__file__).resolve().parents[2]
		scripts_dir, tests_dir = (repo / 'scripts', repo / 'tests')
		expected = {'run_parallel_tests', 'run_polyglot_land_tests', 'run_repo_health_check', 'verify_worktree_answer_gate_corpus', 'verify_worktree_python_changes', 'verify_worktree_xref_changes'}
		self.assertEqual(expected, set(WORKTREE_LAND_GATE_CONTRACTS))
		self.assertEqual([], EnvIsolationAuditor(tests_dir, scripts_dir=scripts_dir).run())
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			sdir, tdir = (root / 'scripts/agent_tools', root / 'tests/1–20')
			sdir.mkdir(parents=True, exist_ok=True)
			tdir.mkdir(parents=True, exist_ok=True)
			(tdir / '1.py').write_text('import unittest\nclass T1(unittest.TestCase):\n\tdef t1(self):\n\t\tself.assertEqual(1, len([1]))\n', encoding='utf-8')
			(sdir / 'worktree_flow.py').write_text('def _rebase_and_test():\n\treturn 1\n', encoding='utf-8')
			empty_e = dfh_audit_worktree_land_gate_contracts(root / 'scripts', root / 'tests', registry={'run_parallel_tests': {'timeout_tests': (('1–20/1.py', 'T1.t1'),)}})
			self.assertTrue(any(('No worktree-land gates' in e for e in empty_e)), empty_e)
			(sdir / 'worktree_flow.py').write_text("def worktree_land_batch():\n\tcfg = {'health_fn': p.run_repo_health_check}\n\treturn cfg\n", encoding='utf-8')
			stale_e = dfh_audit_worktree_land_gate_contracts(root / 'scripts', root / 'tests', registry={'run_parallel_tests': {'timeout_tests': (('1–20/1.py', 'T1.t1'),)}, 'run_repo_health_check': {'timeout_tests': (('1–20/1.py', 'T1.t1'),)}})
			self.assertTrue(any(('Stale worktree-land gate' in e and 'run_parallel_tests' in e for e in stale_e)), stale_e)
			self.assertEqual([], dfh_audit_worktree_land_gate_contracts(root / 'scripts', root / 'tests', registry={'run_repo_health_check': {'timeout_tests': (('1–20/1.py', 'T1.t1'),)}}))
			(tdir / '2.py').write_text("import os, unittest\nfrom unittest.mock import patch\nclass T2(unittest.TestCase):\n\t@patch.dict(os.environ, {'ANTIGRAVITY_ACCOUNT': ''})\n\tdef t1(self):\n\t\tself.assertEqual(1, len([1]))\n", encoding='utf-8')
			dec_e = dfh_audit_metadata_test_env_isolation(root / 'tests')
			self.assertTrue(any(('partial os.environ patch' in e and 'T2' not in e and 't1' in e for e in dec_e)), dec_e)
			# 2027-01-01
			# "Skip UTF-8 decode on non-matching test files in dfh_audit_metadata_test_env_isolation":
			# https://github.com/dmitry-ai/harness/issues/1622
			(tdir / '3.py').write_text('"' * 3 + 'doc' + '"' * 3 + '\nimport os, unittest\nfrom unittest.mock import patch\nclass T3(unittest.TestCase):\n\t@patch.dict(os.environ, {\'ANTIGRAVITY_ACCOUNT\': \'\'})\n\tdef t1(self):\n\t\tself.assertEqual(1, len([1]))\n', encoding='utf-8')
			fb_e = dfh_audit_metadata_test_env_isolation(root / 'tests')
			self.assertEqual(2, sum(('partial os.environ patch' in e and 't1' in e for e in fb_e)), fb_e)
	# 2026-12-27 "Prune bulk log and code-mirror directories in Tier0Index.__scan_base_dir": https://github.com/dmitry-ai/harness/issues/1027
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			for rel in ('Ⰿ/≺/🖂/mail.txt', 'Ⰿ/≺/Logs/magento.log', 'Ⰿ/≺/⛯/mod/composer.json', 'Ⰿ/≺/vendor/pkg/a.json', 'Ⰿ/≺/node_modules/pkg/a.json', 'Ⰿ/≺/.git/config'):
				fp = root / rel
				fp.parent.mkdir(parents=True, exist_ok=True)
				fp.write_text('sample 123\n', encoding='utf-8')
			Tier0Index._INDICES.pop(str(root), None)
			found = {p.relative_to(root).as_posix() for p in Tier0Index.for_root(root).candidate_files()}
			Tier0Index._INDICES.pop(str(root), None)
			self.assertEqual({'Ⰿ/≺/🖂/mail.txt'}, found)
	# 2026-12-27 "Eliminate PreToolUse lazy-import and env-audit duration regressions": https://github.com/dmitry-ai/harness/issues/1042
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		self.assertFalse(_has_env_audit_signal("with mock.patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': 'x'}): pass"))
		self.assertTrue(_has_env_audit_signal("with mock.patch.dict(os.environ, {'CODEX_HOME': ''}): pass"))
		self.assertTrue(_has_env_audit_signal('build_answer_metadata(root)'))
		with tempfile.TemporaryDirectory() as td:
			tdir = Path(td).resolve() / '1–20'
			tdir.mkdir(parents=True, exist_ok=True)
			(tdir / '1.py').write_text("import os, unittest\nfrom unittest.mock import patch\nclass T1(unittest.TestCase):\n\tdef setUp(self):\n\t\tpatch.dict(os.environ, {}, clear=True).start()\n\tdef t1(self):\n\t\tbuild_answer_metadata(None)\n", encoding='utf-8')
			# 2027-01-01
			# "Skip UTF-8 decode on non-matching test files in dfh_audit_metadata_test_env_isolation":
			# https://github.com/dmitry-ai/harness/issues/1622
			(tdir / '3.py').write_bytes(b'# \xff\nimport unittest\n')
			self.assertEqual([], dfh_audit_metadata_test_env_isolation(Path(td).resolve()))
			(tdir / '2.py').write_text("import os, unittest\nfrom unittest.mock import patch\nclass T2(unittest.TestCase):\n\tdef t1(self):\n\t\twith patch.dict(os.environ, {'CODEX_HOME': ''}):\n\t\t\tpass\n", encoding='utf-8')
			self.assertTrue(any(('partial os.environ patch' in e for e in dfh_audit_metadata_test_env_isolation(Path(td).resolve()))))
	# 2026-12-27 "Eliminate PreToolUse lazy-import and env-audit duration regressions": https://github.com/dmitry-ai/harness/issues/1042
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		# 2026-12-28
		# "Pre-seed module fixtures for remaining borderline duration tests":
		# https://github.com/dmitry-ai/harness/issues/1138
		base = self._T10_BASE if None is not self._T10_BASE else self._tmp_root('t10')
		pay = {'conversationId': '11111111-1111-4111-8111-111111111111', 'cwd': str(base)}
		args = {'Path': str(base / 'x.conf')}
		with patch.object(PreToolRegistry, 'discover', return_value=[]), patch.object(ExecutionReceiptRepository, 'is_suppressed', return_value=True), patch.object(WriteClassificationReceipt, 'record_allowed_write') as m_wc, patch.object(IssueFirstPreToolReceipt, 'record_allowed_call') as m_if, patch.object(UnresolvedActionLedger, '_UnresolvedActionLedger__resolve_targets') as m_rt:
			res = PreToolRegistry().run('edit_file', args, pay, record_stall=False)
		self.assertEqual('allow', res['decision'])
		m_wc.assert_not_called()
		m_if.assert_not_called()
		m_rt.assert_not_called()
	# 2026-12-27 "Eliminate PreToolUse lazy-import and env-audit duration regressions": https://github.com/dmitry-ai/harness/issues/1042
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			tdir = Path(td).resolve() / 'ꘖ/data/turns'
			tdir.mkdir(parents=True, exist_ok=True)
			cid, sub = ('11111111-1111-4111-8111-111111111111', '22222222-2222-4222-8222-222222222222')
			self.assertFalse(UnresolvedActionLedger._UnresolvedActionLedger__can_have_parent_binding(tdir, sub))
			(tdir / 'tk-ho.json').write_text('{"status":"handed_off"}', encoding='utf-8')
			self.assertTrue(UnresolvedActionLedger._UnresolvedActionLedger__can_have_parent_binding(tdir, sub))
			(tdir / f'{cid}-active-context.json').write_text('{"role":"primary"}', encoding='utf-8')
			self.assertFalse(UnresolvedActionLedger._UnresolvedActionLedger__can_have_parent_binding(tdir, cid))
			with patch.object(PreToolRegistry, 'discover', return_value=[]), patch.object(ExecutionReceiptRepository, 'is_suppressed') as m_sup:
				self.assertEqual('allow', PreToolRegistry().run('read_file', {'Path': str(tdir / 'a.md')}, {'cwd': str(tdir.parent)}, record_stall=False)['decision'])
			m_sup.assert_not_called()
	# 2026-12-27
	# "Scope Tier0Index directory pruning to candidate root context":
	# https://github.com/dmitry-ai/harness/issues/1097
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			keep = ('ꘖ/KB/Evidence/HTTP/abc/notes.txt', 'ꘖ/KB/Evidence/Logs/audit.txt', 'tickets/http/source.md', 'source/logs/raw.txt', 'source/vendor/notes.txt', 'source/github/report.md', 'source/reviews/feedback.txt', '🕮/Project.md')
			drop = ('ꘖ/KB/Evidence/HTTP/abc/observation.json', 'ꘖ/KB/Evidence/HTTP/abc/extracted-html.json', 'ꘖ/KB/Evidence/HTTP/abc/response.bin', 'ꘖ/KB/Evidence/GitHub/issue-1.json', 'ꘖ/KB/Evidence/Reviews/r.txt', 'source/.git/config', 'source/node_modules/a.json', 'Ⰿ/≺/ꙮ/1.md')
			for rel in (*keep, *drop):
				fp = root / rel
				fp.parent.mkdir(parents=True, exist_ok=True)
				fp.write_text('sample 123\n', encoding='utf-8')
			Tier0Index._INDICES.pop(str(root), None)
			found = {p.relative_to(root).as_posix() for p in Tier0Index.for_root(root).candidate_files()}
			Tier0Index._INDICES.pop(str(root), None)
			self.assertEqual(set(keep), found)
	# 2026-12-28
	# "Use os.scandir in TestLayoutSpecification bucket discovery":
	# https://github.com/dmitry-ai/harness/issues/1150
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir = root / 'tests'
			p1, p2, bad = (tdir / '1–20/1.py', tdir / '21–40/21.py', tdir / '1–20/25.py')
			for fp in (p1, p2, bad):
				fp.parent.mkdir(parents=True, exist_ok=True)
				fp.write_text('pass\n', encoding='utf-8')
			orig, calls = (Path.resolve, [])
			with patch.object(Path, 'resolve', autospec=True, side_effect=lambda p, *a, **k: (calls.append(p), orig(p, *a, **k))[1]):
				got = TestLayoutSpecification.discover_test_files(tdir)
				direct = TestLayoutSpecification.discover_test_files(tdir / '1–20')
				sel = TestLayoutSpecification.module_selector(p1, tdir)
			self.assertEqual([p1, p2], got)
			self.assertEqual([p1], direct)
			self.assertEqual('1–20/1.py', sel)
			self.assertEqual(2, len(calls), calls)
	# 2026-12-28
	# "Use os.scandir in TestLayoutSpecification bucket discovery":
	# https://github.com/dmitry-ai/harness/issues/1150
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir, shared = (root / 'tests', root / 'tests/_shared')
			f1, f21 = (shared / '1.py', tdir / '21–40/21.py')
			for fp in (f1, f21):
				fp.parent.mkdir(parents=True, exist_ok=True)
				fp.write_text('pass\n', encoding='utf-8')
			self.assertEqual('foo.py', TestLayoutSpecification.module_selector(tdir / '../scripts/foo.py', tdir))
			self.assertEqual('21–40/21.py', TestLayoutSpecification.module_selector(tdir / '1–20/../21–40/21.py', tdir))
			junc = SimpleNamespace(is_dir=lambda: True, is_file=lambda: False, is_junction=lambda: True, is_symlink=lambda: False, name='1–20', path=str(shared))
			b2 = SimpleNamespace(is_dir=lambda: True, is_file=lambda: False, is_junction=lambda: False, is_symlink=lambda: False, name='21–40', path=str(tdir / '21–40'))
			orig_scan = os.scandir
			with patch('Df.Harness.Tdd.TestLayoutSpecification.os.scandir', side_effect=lambda p: nullcontext(iter([b2, junc])) if Path(p) == tdir else orig_scan(p)):
				self.assertEqual([f21, f1], TestLayoutSpecification.discover_test_files(tdir))
	# 2026-12-29
	# "Reduce WriteClassificationReceipt signatures to four total parameters":
	# https://github.com/dmitry-ai/harness/issues/1204
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		base = self._tmp_root('t15')
		turns, py_f, new_f, cid = (base / 'turns', base / 'mod.py', base / 'new_mod.py', '11111111-1111-4111-8111-111111111204')
		for d in (turns, base / '.git'):
			d.mkdir(parents=True, exist_ok=True)
		py_f.write_text('x = 1\nx = 1\n', encoding='utf-8')
		self.assertEqual([(0, 5, 'X')], WriteClassificationReceipt._WriteClassificationReceipt__find_all_spans('alpha beta alpha', 'alpha', 'X', window=(0, 10)))
		self.assertEqual(('x = 1\nx = 1\n', 'x = 1\ny = 2\n'), WriteClassificationReceipt.resolve_write_texts('replace_file_content', {'AllowMultiple': False, 'EndLine': 2, 'ReplacementContent': 'y = 2', 'StartLine': 2, 'TargetContent': 'x = 1'}, py_f))
		info = WriteClassificationReceipt.classify_write('write_file', {'Content': 'x = 2\n', 'Path': str(new_f)}, new_f, cwd=base)
		self.assertTrue(None is not info and 'write_file' == info['tool'] and 'production' == info['classification'])
		bind = {'session_id': cid, 'turn_key': 'tk-1204', 'turns_dir': str(turns)}
		with patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}), patch.object(ExecutionReceiptRepository, 'is_suppressed', return_value=False), patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind), patch('Df.Harness.Gate.HookWorkspaceLocator.HookWorkspaceLocator.resolve_payload_workspace', return_value=('', None, None, None)):
			rec = WriteClassificationReceipt.record_allowed_write('write_file', {'Content': 'x = 2\n', 'Path': str(new_f)}, {'conversationId': cid, 'cwd': str(base), 'turn_key': 'tk-1204'}, {'decision': 'allow'})
		self.assertTrue(None is not rec and 'write_classification' == rec['kind'] and 'write_file' == rec['tool'])
		self.assertEqual((cid, None, None), WriteClassificationReceipt._WriteClassificationReceipt__resolve_parent_for_platform({'conversationId': cid}, 'other', cid, None))
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`T19.t1()`
	@staticmethod
	def _mut_watched(path: Path) -> SimpleNamespace:
		path.write_text('{"state": "dirty"}', encoding='utf-8')
		return SimpleNamespace(returncode=0, stdout='ok', stderr='')
	# 2026-12-26 "Enforce polyglot issue comments and worktree-land gate contracts": https://github.com/dmitry-ai/harness/issues/968
	# @used-by :meth:`T19.t1()`
	# @used-by :meth:`T19.t2()`
	@staticmethod
	def _raise_err(exc: BaseException) -> SimpleNamespace:
		raise exc
	# 2026-12-28
	# "Pre-seed module fixtures for remaining borderline duration tests":
	# https://github.com/dmitry-ai/harness/issues/1138
	# @used-by :meth:`T19.t10()`
	# @used-by :meth:`T19.t15()`
	# @used-by tests/1–20/19.py
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		root.mkdir(parents=True, exist_ok=True)
		return root
# 2026-12-28
# "Pre-seed module fixtures for remaining borderline duration tests":
# https://github.com/dmitry-ai/harness/issues/1138
T19._T10_BASE = T19._tmp_root('t10')
(T19._T10_BASE / 'ꘖ/data/turns').mkdir(parents=True, exist_ok=True)