# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Add BlockedReportInputSpecification and thread response_path across completion": https://github.com/dmitry-ai/harness/issues/635
from __future__ import annotations
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch
import os
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
TESTS = WT_ROOT / 'tests'
for _p in (SCRIPTS, TESTS):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
from Df.Harness.Completion.AnswerPreparer import AnswerPreparer
from Df.Harness.Completion.BlockedReportAuditor import BlockedReportAuditor
from Df.Harness.Completion.BlockedReportInputSpecification import BlockedReportInputSpecification
from Df.Harness.lib.completion_commands import dfh_execute_completion
from agent_tools import blocked_report, completion
from agent_tools.path_registry import project_paths
from test_blocked_report_code_workspace import _doc5_with_issue, _seed_code_ws
from test_stop_emergency_capture_and_foreign_sync import _seed_ag_conversation
_FAKE_IF = {'repos': {}, 'verified': False, 'violations': ['EXEC-5 ISSUE-FIRST-GATE: fake.py']}
_FAKE_LC = {'verified': False, 'violations': ['EXEC-5 code lifecycle incomplete']}
_FAKE_TDD = {'scopes': {}, 'verified': False, 'violations': ['EXEC-2 TDD-RED-GATE: fake.py']}
_ISSUE_URL = 'https://github.com/acme/demo/issues/10'
# @used-by :meth:`BlockedReportInputSpecTests.test_04_cli_execute_threads_response_file_without_type_error()`
def _cli_args(cmd: str, proj: Path, response_file: str, cid: str, *, blocked_report_flag: bool=True) -> Namespace:
	return Namespace(command=cmd, project=str(proj), response_file=response_file, conversation=cid, journal=None, no_watch=True, wait_timeout=0.0, blocked_report=blocked_report_flag, consume_input=False, expected_sha256=None, platform='antigravity', turn_key=None)
# @used-by :mod:`unittest`
class BlockedReportInputSpecTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_specification_rejects_continuation_variants_and_allows_scratch_and_stdin(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = _seed_code_ws(base)
			other = _seed_code_ws(base / 'other')
			pp = project_paths(proj, exact_root=True)
			spec = BlockedReportInputSpecification(pp)
			for ok_path in (None, '', '   ', '-', pp.scratch_dir / 'answer-0123456789abcdef0123456789abcdef01234567.md', pp.scratch_dir / 'blocked-0123456789abcdef0123456789abcdef01234567.md', '\ua616/data/scratch/answer-abc.md', other / '\ua616/data/continuation.md'):
				self.assertFalse(spec.is_continuation_path(ok_path), ok_path)
				self.assertIsNone(spec.issue(ok_path), ok_path)
			bad_variants: list[str | Path] = [pp.continuation_md, str(pp.continuation_md), '\ua616/data/continuation.md', './\ua616/data/continuation.md', '\ua616/data/scratch/../continuation.md', str(pp.continuation_md).upper().replace('/', '\\')]
			pp.scratch_dir.mkdir(parents=True, exist_ok=True)
			link_p = pp.scratch_dir / 'cont-alias.md'
			try:
				os.symlink(pp.continuation_md, link_p)
				bad_variants.append(link_p)
			except OSError:
				pass
			for bad_path in bad_variants:
				self.assertTrue(spec.is_continuation_path(bad_path), bad_path)
				msg = spec.issue(bad_path)
				self.assertIsNotNone(msg, bad_path)
				self.assertIn('continuation.md', msg or '')
				self.assertIn('answer-<turn_key>.md', msg or '')
			self.assertTrue(BlockedReportInputSpecification(proj).is_continuation_path('\ua616/data/continuation.md'))
	# @used-by :mod:`unittest`
	def test_02_auditor_facade_and_ops_thread_response_path_and_preserve_629(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_code_ws(Path(td).resolve())
			pp = project_paths(proj, exact_root=True)
			report = _doc5_with_issue(_ISSUE_URL)
			scratch_ans = pp.scratch_dir / 'answer-1234.md'
			scratch_blk = pp.scratch_dir / 'blocked-1234.md'
			self.assertEqual([], blocked_report.blocked_report_issues(pp, report, workflow_exists=False, is_finalized=False))
			self.assertEqual([], blocked_report.blocked_report_issues(pp, report, workflow_exists=False, is_finalized=False, response_path=scratch_ans))
			self.assertEqual([], blocked_report.blocked_report_issues(pp, report, workflow_exists=False, is_finalized=False, response_path=scratch_blk))
			facade_errs = blocked_report.blocked_report_issues(pp, report, workflow_exists=False, is_finalized=False, response_path=pp.continuation_md)
			self.assertTrue(any(('continuation.md' in e and 'answer-<turn_key>.md' in e for e in facade_errs)), facade_errs)
			aud_errs = BlockedReportAuditor(pp, report, workflow_exists=False, is_finalized=False, response_path='\ua616/data/continuation.md').run()
			self.assertTrue(any(('continuation.md' in e for e in aud_errs)), aud_errs)
			rot_errs = blocked_report.blocked_report_issues(pp, report + '\nCONTEXT_ROTATION_REQUIRED on issue.  \n', workflow_exists=False, is_finalized=False, response_path=scratch_ans)
			self.assertTrue(any(('prohibited' in e.lower() for e in rot_errs)), rot_errs)
	# @used-by :mod:`unittest`
	def test_03_check_answer_and_prepare_reject_continuation_and_accept_scratch_e2e(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = _seed_code_ws(base)
			pp = project_paths(proj, exact_root=True)
			cont_bytes = pp.continuation_md.read_bytes()
			backend = base / 'ag_backend'
			cid = '66666666-6666-4666-8666-666666666666'
			report = _doc5_with_issue(_ISSUE_URL)
			_seed_ag_conversation(backend, proj, cid, 'Fix blocker with separate scratch file', None, status='CASCADE_RUN_STATUS_RUNNING', not_fully_idle=1)
			scratch_ans = pp.scratch_dir / 'answer-aaaa.md'
			scratch_blk = pp.scratch_dir / 'blocked-aaaa.md'
			with patch.object(completion, '_issue_first_status', return_value=_FAKE_IF), patch.object(completion, '_tdd_status', return_value=_FAKE_TDD), patch.object(completion, '_code_and_issue_lifecycle_status', return_value=_FAKE_LC):
				chk_bad = completion.check_answer(proj, report, cid, response_path=pp.continuation_md, platform='antigravity', backend=backend, blocked_report=True)
				self.assertFalse(chk_bad['valid'], chk_bad)
				self.assertTrue(any(('continuation.md' in str(it.get('message') or '') for it in chk_bad['issues'])), chk_bad['issues'])
				chk_standalone = completion.check_answer(proj, report, response_path=pp.continuation_md, blocked_report=True)
				self.assertFalse(chk_standalone['valid'], chk_standalone)
				with self.assertRaisesRegex(ValueError, 'continuation\\.md'):
					completion.prepare(proj, report, cid, response_path=pp.continuation_md, platform='antigravity', backend=backend, blocked_report=True)
				chk_blk = completion.check_answer(proj, report, cid, response_path=scratch_blk, platform='antigravity', backend=backend, blocked_report=True)
				self.assertTrue(chk_blk['valid'], chk_blk)
				res = completion.prepare(proj, report, cid, response_path=scratch_ans, platform='antigravity', backend=backend, blocked_report=True)
			self.assertTrue(res['ready'], res)
			self.assertEqual('blocked_report', res.get('completion_kind'))
			self.assertEqual(cont_bytes, pp.continuation_md.read_bytes())
	# @used-by :mod:`unittest`
	def test_04_cli_execute_threads_response_file_without_type_error(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = _seed_code_ws(base)
			pp = project_paths(proj, exact_root=True)
			cont_bytes = pp.continuation_md.read_bytes()
			pp.scratch_dir.mkdir(parents=True, exist_ok=True)
			report = _doc5_with_issue(_ISSUE_URL)
			ans_file = pp.scratch_dir / 'answer-bbbb.md'
			ans_file.write_text(report, encoding='utf-8')
			backend = base / 'ag_backend'
			cid = '77777777-7777-4777-8777-777777777777'
			_seed_ag_conversation(backend, proj, cid, 'Run CLI blocked-report prepare', None, status='CASCADE_RUN_STATUS_RUNNING', not_fully_idle=1)
			orig_native = completion._native
			# @used-by :meth:`BlockedReportInputSpecTests.test_04_cli_execute_threads_response_file_without_type_error()`
			def _patched_native(root, conversation=None, *, platform=None, backend_arg=None, **_kw):
				return orig_native(root, conversation, platform=platform, backend=backend)
			with patch.object(completion, '_native', side_effect=_patched_native), patch.object(completion, '_issue_first_status', return_value=_FAKE_IF), patch.object(completion, '_tdd_status', return_value=_FAKE_TDD), patch.object(completion, '_code_and_issue_lifecycle_status', return_value=_FAKE_LC):
				chk_cont = completion.execute(_cli_args('answer-check', proj, str(pp.continuation_md), cid))
				self.assertFalse(chk_cont['valid'], chk_cont)
				self.assertTrue(any(('continuation.md' in str(it.get('message') or '') for it in chk_cont['issues'])), chk_cont['issues'])
				with self.assertRaisesRegex(ValueError, 'continuation\\.md'):
					completion.execute(_cli_args('answer-prepare', proj, str(pp.continuation_md), cid))
				prep_ok = completion.execute(_cli_args('answer-prepare', proj, str(ans_file), cid))
				self.assertTrue(prep_ok['ready'], prep_ok)
				self.assertEqual('blocked_report', prep_ok.get('completion_kind'))
				self.assertEqual(cont_bytes, pp.continuation_md.read_bytes())
			ap = AnswerPreparer(proj, 'body\n', {}, {'conversation_id': cid, 'platform': 'antigravity'}, {'start_step': 0, 'requests': []}, blocked_report=True, response_path=ans_file, _ops={'state': lambda *_a: (pp.turns_dir / 'k.json', {'key': 'k'})})
			self.assertEqual(ans_file, ap.response_path)
			with patch('Df.Harness.lib.completion_commands.dfh_native_scan', side_effect=_patched_native), patch('Df.Harness.lib.completion_checks.dfh_issue_first_status', return_value=_FAKE_IF), patch('Df.Harness.lib.completion_checks.dfh_tdd_status', return_value=_FAKE_TDD), patch('agent_tools.issue_lifecycle.code_and_issue_lifecycle_status', return_value=_FAKE_LC):
				with self.assertRaisesRegex(ValueError, 'continuation\\.md'):
					dfh_execute_completion(_cli_args('answer-prepare', proj, str(pp.continuation_md), cid))
if '__main__' == __name__:
	unittest.main()
