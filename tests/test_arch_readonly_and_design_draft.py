# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import sys
import tempfile
import unittest
_REPO = Path(__file__).resolve().parents[1]
_SCRIPTS = _REPO / 'scripts'
if str(_SCRIPTS) not in sys.path:
	sys.path.insert(0, str(_SCRIPTS))
class ArchReadOnlyAndDesignDraftTests(unittest.TestCase):
	# @used-by :meth:`ArchReadOnlyAndDesignDraftTests.test_01_readonly_spec_provenance_production_and_tracked_writes()`
	# @used-by :meth:`ArchReadOnlyAndDesignDraftTests.test_02_evaluator_skips_llm_receipt_on_readonly_and_fails_closed_on_synthetic()`
	@staticmethod
	def __make_workspace(td: str) -> Path:
		root = Path(td)
		(root / '\ua616/data/turns').mkdir(parents=True, exist_ok=True)
		(root / '\ua616/data/arch-reviews').mkdir(parents=True, exist_ok=True)
		(root / '\ua616/data/arch-reviews/index.json').write_text(json.dumps({'approved_modules': {}, 'approved_subjects': {}, 'open_findings': [], 'reviews': []}), encoding='utf-8')
		return root
	# @used-by :mod:`unittest`
	def test_01_readonly_spec_provenance_production_and_tracked_writes(self) -> None:
		from Df.Harness.Arch.ReadOnlyTurnSpecification import ReadOnlyTurnSpecification
		with tempfile.TemporaryDirectory() as td:
			root = self.__make_workspace(td)
			self.assertFalse(ReadOnlyTurnSpecification.is_readonly_turn(root, None, None))
			self.assertFalse(ReadOnlyTurnSpecification.is_readonly_turn(root, {}, None))
			self.assertFalse(ReadOnlyTurnSpecification.is_readonly_turn(root, {'turn_id': 'standalone', 'touched_files': []}, {'key': None}))
			real_ro_turn = {'turn_id': 'ag-1', 'touched_files': ['tests/test_sample.py', 'docs/notes.md'], 'issue_first_events': [], 'tdd_events': []}
			self.assertTrue(ReadOnlyTurnSpecification.is_readonly_turn(root, real_ro_turn, {'key': 'tk-1'}))
			prod_tdd_turn = {'turn_id': 'ag-2', 'touched_files': [], 'issue_first_events': [], 'tdd_events': [{'kind': 'code_write', 'classification': 'production', 'path': 'scripts/foo.py'}]}
			self.assertFalse(ReadOnlyTurnSpecification.is_readonly_turn(root, prod_tdd_turn, {'key': 'tk-2'}))
			state_prod = {'key': 'tk-3', 'issue_first_check': {'repos': {'o/r': {'code_write_count': 1, 'production_write_count': 1}}}}
			self.assertFalse(ReadOnlyTurnSpecification.is_readonly_turn(root, {'turn_id': 'ag-3', 'touched_files': []}, state_prod))
			self.assertFalse(ReadOnlyTurnSpecification.is_zero_code_writes_turn(root, {'turn_id': 'ag-4', 'touched_files': []}, {'key': 'tk-4', 'issue_first_check': {'repos': {'o/r': {'code_write_count': 1, 'production_write_count': 0}}}}))
			self.assertTrue(ReadOnlyTurnSpecification.is_zero_code_writes_turn(root, {'turn_id': 'ag-5', 'touched_files': []}, {'key': 'tk-5', 'issue_first_check': {'repos': {'o/r': {'code_write_count': 0, 'production_write_count': 0}}}}))
	# @used-by :mod:`unittest`
	def test_02_evaluator_skips_llm_receipt_on_readonly_and_fails_closed_on_synthetic(self) -> None:
		from Df.Harness.Arch.Evaluator import Evaluator
		with tempfile.TemporaryDirectory() as td:
			root = self.__make_workspace(td)
			resp = '# 1. Target Architecture\n\n## 1.1 Recommendation\n\nRefactor `scripts/Df/Harness/Arch/Foo.py` (`class Foo`) and `scripts/Df/Harness/Arch/Bar.py` (`subsystem` pipeline) to isolate policy.\n\n- **Pattern:** `Strategy`\n- **Category:** `Behavioral`\n- **Intent:** Swap policy.\n- **Participants:** `scripts/Df/Harness/Arch/Foo.py`, `scripts/Df/Harness/Arch/Bar.py`.\n- **Collaboration:** `Foo` delegates to `Bar`.\n- **Consequences:** Decoupled.\n'
			res_syn = Evaluator().evaluate_response(root, {}, resp, conversation_id='cid-1')
			self.assertFalse(res_syn['verified'])
			self.assertTrue(any(('MISSING_ARCH_AUDIT_RECEIPT' in v for v in res_syn['violations'])))
			res_standalone = Evaluator().evaluate_response(root, {'turn_id': 'standalone', 'touched_files': []}, resp, conversation_id='cid-1', turn_state={'key': None})
			self.assertFalse(res_standalone['verified'])
			ro_turn = {'turn_id': 'ag-ro-1', 'touched_files': ['tests/test_only.py'], 'issue_first_events': [], 'tdd_events': []}
			res_ro = Evaluator().evaluate_response(root, ro_turn, resp, conversation_id='cid-1', turn_state={'key': 'tk-ro-1'})
			self.assertTrue(res_ro['verified'], res_ro['violations'])
			bad_matrix = resp + '\n## Paradigm Matrix\n\n- **Option A (`event_receipt_ledger`, Selected):** Only one option.\n'
			res_bad = Evaluator().evaluate_response(root, ro_turn, bad_matrix, conversation_id='cid-1', turn_state={'key': 'tk-ro-1'})
			self.assertFalse(res_bad['verified'])
			self.assertTrue(any(('MISSING_PARADIGM_MATRIX' in v for v in res_bad['violations'])))
	# @used-by :mod:`unittest`
	def test_03_turn_budget_counter_atomic_sidecar_preserves_telemetry(self) -> None:
		from Df.Harness.Gate.TurnBudgetCounter import TurnBudgetCounter
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			tdir = root / '\ua616/data/turns'
			tdir.mkdir(parents=True, exist_ok=True)
			ctr = TurnBudgetCounter(root, tdir, 'tk-atomic', 'cid-1')
			ctr.increment()
			ctr.record_write_telemetry('scripts/Df/Harness/Arch/Foo.py', is_production=True, is_tracked=True)
			ctr.increment()
			ctr.record_write_telemetry('rules/00-scope.md', is_production=False, is_tracked=True)
			data = json.loads(ctr.budget_path.read_text(encoding='utf-8'))
			self.assertEqual(2, data['tool_step_count'])
			self.assertEqual(1, data['production_write_count'])
			self.assertEqual(['scripts/Df/Harness/Arch/Foo.py'], data['production_touched_files'])
			self.assertEqual(2, data['tracked_code_write_count'])
	# @used-by :mod:`unittest`
	def test_04_design_draft_linter_proxy_evidence_and_issue_locks(self) -> None:
		from Df.Harness.Arch.DesignProxyEvaluator import DesignProxyEvaluator
		from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
		from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
		from Df.Harness.Issue.Linter import Linter
		body = '## Problem\n\nStatus: design_draft\n\n### M-1. Option one\n\nDetails for option one.\n\n### M-2. Option two\n\nDetails for option two.\n'
		self.assertTrue(TriageIssuePolicy.is_design_draft_text(body))
		self.assertEqual('design_draft', TriageIssuePolicy.deferred_design_mode({'body': body}))
		errs_denied = Linter().lint(body, is_title=False, allow_design_draft=False)
		self.assertTrue(any(('BUNDLED_SUBTASKS_IN_SINGLE_ISSUE' == e['code'] for e in errs_denied)))
		errs_allowed = Linter().lint(body, is_title=False, allow_design_draft=True)
		self.assertFalse(any(('BUNDLED_SUBTASKS_IN_SINGLE_ISSUE' == e['code'] for e in errs_allowed)), errs_allowed)
		self.assertFalse(any(('MISSING_ARCH_PATTERN_SPEC' == e['code'] for e in errs_allowed)), errs_allowed)
		with self.assertRaises(ValueError):
			TriageIssuePolicy.assert_design_ready({'body': body}, repo='o/r', number=10, require_design_ready=True)
		with tempfile.TemporaryDirectory() as td:
			tdata: dict = {}
			EvidenceWorkspace._EvidenceWorkspace__update_turn_entry(tdata, 'o/r', 10, {'kind': 'issue', 'state': 'open', 'body': body}, 'create', 'cid-1', 'antigravity')
			self.assertEqual('design_draft', tdata['github_issues']['https://github.com/o/r/issues/10'].get('mode'))
			EvidenceWorkspace._EvidenceWorkspace__update_turn_entry(tdata, 'o/r', 10, {'kind': 'comment', 'id': 99, 'body': 'follow-up comment'}, 'comment', 'cid-1', 'antigravity')
			self.assertEqual('design_draft', tdata['github_issues']['https://github.com/o/r/issues/10'].get('mode'))
			tf = Path(td) / 'tk.json'
			tdata.update({'status': 'open', 'conversation_id': 'cid-1'})
			tf.write_text(json.dumps(tdata), encoding='utf-8')
			out: list[str] = []
			# 2026-12-08 "Decompose DesignProxyEvaluator and ConvergenceLedger for CODE-4 headroom": https://github.com/dmitry-ai/harness/issues/615
			# @uses :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.__scan_turn_file()`
			DesignProxyEvaluator._DesignProxyEvaluator__scan_turn_file(tf, ['cid-1'], out)
			self.assertEqual([], out)
	# @used-by :mod:`unittest`
	def test_05_issue_first_evaluator_serializes_production_write_count_and_locks_design_draft(self) -> None:
		from Df.Harness.Issue.IssueFirstEvaluator import IssueFirstEvaluator
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			ev_dir = root / '\ua616/KB/Evidence/GitHub/o__r'
			ev_dir.mkdir(parents=True, exist_ok=True)
			(ev_dir / 'issue-7.json').write_text(json.dumps({'number': 7, 'state': 'open', 'body': 'Status: design_draft\n\nDraft parent.'}), encoding='utf-8')
			events = [{'kind': 'code_write', 'step': 1, 'repo_slug': 'o/r', 'repo_root': str(root), 'rel_path': 'scripts/a.py', 'classification': 'production'}, {'kind': 'code_write', 'step': 2, 'repo_slug': 'o/r', 'repo_root': str(root), 'rel_path': 'tests/test_a.py', 'classification': 'test'}]
			res = IssueFirstEvaluator(events, requests=[{'text': 'Fix https://github.com/o/r/issues/7'}], project_root=root).evaluate()
			self.assertFalse(res['verified'])
			self.assertEqual(1, res['repos']['o/r']['production_write_count'])
			self.assertEqual(2, res['repos']['o/r']['code_write_count'])
	# 2026-12-09 "Retire TurnBudgetPreToolGate and record post-allow telemetry via TurnTelemetryRecorder": https://github.com/dmitry-ai/harness/issues/642
	# @used-by :mod:`unittest`
	def test_06_rules_server_gate_does_not_record_telemetry_on_denied_call(self) -> None:
		from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
		from Df.Harness.Hook.RulesServerGate import RulesServerGate
		calls: list[str] = []
		payload = {'toolCall': {'name': 'write_file', 'args': {'Path': 'docs/bad.md', 'Content': '# x'}}, 'cwd': str(_REPO)}
		with patch.object(TurnTelemetryRecorder, 'record_allowed_write_telemetry', side_effect=lambda *a, **kw: calls.append('recorded')):
			# 2026-12-23 "Register markdown_slop builtin gate and remove embedded RulesServerGate hook": https://github.com/dmitry-ai/harness/issues/859
			with patch('agent_tools.gates.run_pre_tool_gates', return_value={'decision': 'deny', 'reason': 'MARKDOWN_SLOP'}):
				dec = RulesServerGate(payload).run()
		self.assertEqual('deny', dec['decision'])
		self.assertEqual([], calls)
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# @used-by :mod:`unittest`
	def test_07_write_telemetry_skips_scratch_meta_and_classifies_worktree_code(self) -> None:
		from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			scratch_f = root / '\ua616/data/scratch/answer-deadbeef.md'
			wt_py = root / '\ua616/data/worktrees/demo/scripts/a.py'
			self.assertEqual([], TurnTelemetryRecorder._TurnTelemetryRecorder__collect_write_targets('write_file', {'Path': str(scratch_f), 'Content': 'hi'}, root))
			self.assertEqual([(wt_py, 'x = 1')], TurnTelemetryRecorder._TurnTelemetryRecorder__collect_write_targets('write_file', {'Path': str(wt_py), 'Content': 'x = 1'}, root))
			is_prod, is_tracked, _ = TurnTelemetryRecorder._TurnTelemetryRecorder__classify_write_target(wt_py, 'x = 1', root)
			self.assertTrue(is_prod)
			self.assertFalse(is_tracked)
if '__main__' == __name__:
	unittest.main()
