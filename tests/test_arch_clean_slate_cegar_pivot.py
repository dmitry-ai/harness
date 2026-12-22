# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Implement controlled pivot escalation policy and CEGAR Replay verification": https://github.com/dmitry-ai/harness/issues/828
from __future__ import annotations
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
import hashlib
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
SCRIPTS_DIR = Path(__file__).resolve().parents[1] / 'scripts'
if str(SCRIPTS_DIR) not in sys.path:
	sys.path.insert(0, str(SCRIPTS_DIR))
from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
from Df.Harness.Arch.PivotDivergenceSpecification import PivotDivergenceSpecification
from Df.Harness.Arch.PivotPromptEnvelopeSpecification import PivotPromptEnvelopeSpecification
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Arch.ReviewStore import ReviewStore
from Df.Harness.Arch.ScopedBoundaryRulingSpecification import ScopedBoundaryRulingSpecification
from Df.Harness.Arch.StrategicPivotStore import StrategicPivotStore
from Df.Harness.Arch.StrategistTracePolicy import StrategistTracePolicy
from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
from Df.Harness.Completion.BlockedReportScopeSpecification import BlockedReportScopeSpecification
from Df.Harness.Gate.EpistemicConvergenceGate import EpistemicConvergenceGate
from Df.Harness.Gate.ReviewPromptPreToolGate import ReviewPromptPreToolGate
from Df.Harness.lib.blocked_report_ops import dfh_blocked_report_issues
_BUILDER_ID = '33333333-3333-3333-3333-333333333333'
_INV_NAMES = ('source_of_truth_boundary', 'external_spec_conformance', 'producer_consumer_roundtrip', 'liveness_no_self_lock', 'runtime_budget')
_ISSUE_URL = 'https://github.com/dmitry-ai/harness/issues/828'
_PARENT_ID = '11111111-1111-1111-1111-111111111111'
_REV_PFX = '55555555-5555-4555-8555-5555555555'
_STRAT_ID = '22222222-2222-2222-2222-222222222222'
class ArchCleanSlateCegarPivotReplayTests(unittest.TestCase):
	# @used-by :meth:`ArchCleanSlateCegarPivotReplayTests.__seed_linked_worktree()`
	# @used-by :meth:`ArchCleanSlateCegarPivotReplayTests.test_01_replay_778_r1_to_r15_divergence_rollback_supersession_and_boundary_ruling()`
	@staticmethod
	def __git(repo: Path, *args: str) -> str:
		cp = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=True)
		return cp.stdout.strip()
	# @used-by :meth:`ArchCleanSlateCegarPivotReplayTests.test_01_replay_778_r1_to_r15_divergence_rollback_supersession_and_boundary_ruling()`
	# @used-by :meth:`ArchCleanSlateCegarPivotReplayTests.test_02_replay_778_r16_to_r21_post_pivot_clean_builder_converges_without_false_reset()`
	# @used-by :meth:`ArchCleanSlateCegarPivotReplayTests.test_04_replay_556_716_layered_1_to_1_to_1_refinement_zero_false_resets()`
	@staticmethod
	def __record(proj: Path, prep: dict, rnd: int, *, result: str='needs_changes', findings: list[dict]=(), inv_bad: bool=False) -> dict:
		invs = [{'invariant': k, 'status': 'violated' if inv_bad and 'source_of_truth_boundary' == k else 'satisfied', 'evidence': f'Checked {k}.'} for k in _INV_NAMES]
		verdict = {'schema_version': 1, 'review_mode': 'falsifier', 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'result': result, 'summary': f'R{rnd}.', 'pattern_checks': [{'pattern': 'State', 'category': 'Behavioral', 'participants_verified': True, 'overengineering_risk': 'low', 'outcome': 'grounded', 'evidence': 'Checked.'}], 'invariant_checks': invs, 'findings': list(findings)}
		raw = json.dumps(verdict).encode('utf-8')
		return ReviewStore(proj, auth_fn=lambda *_a, **_k: {'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'ok'}).record_review(raw, parent_id=_PARENT_ID, reviewer_id=f'{_REV_PFX}{rnd:02d}')
	# @used-by :meth:`ArchCleanSlateCegarPivotReplayTests.test_01_replay_778_r1_to_r15_divergence_rollback_supersession_and_boundary_ruling()`
	# @used-by :meth:`ArchCleanSlateCegarPivotReplayTests.test_02_replay_778_r16_to_r21_post_pivot_clean_builder_converges_without_false_reset()`
	# @used-by :meth:`ArchCleanSlateCegarPivotReplayTests.test_03_replay_502_shell_regex_thrashing_caught_early_with_true_norm_conflict_escalation()`
	# @used-by :meth:`ArchCleanSlateCegarPivotReplayTests.test_04_replay_556_716_layered_1_to_1_to_1_refinement_zero_false_resets()`
	# @used-by :meth:`ArchCleanSlateCegarPivotReplayTests.test_05_negative_security_matrix_envelope_spoof_builder_and_invariant_waiver_blocks()`
	@classmethod
	def __seed_linked_worktree(cls, td: Path) -> tuple[Path, Path, str]:
		proj = td / 'proj'
		main_repo = proj / 'code'
		wt_repo = proj / '\ua616/data/worktrees/wt-replay'
		(main_repo / 'scripts').mkdir(parents=True)
		(main_repo / 'scripts/engine.py').write_text('class Engine:\n\tdef run(self) -> int:\n\t\treturn 1\n', encoding='utf-8')
		(main_repo / 'rules').mkdir(parents=True)
		(main_repo / 'rules/12-architecture.md').write_text('# Arch\n', encoding='utf-8')
		for cmd in (('init', '-b', 'main'), ('config', 'user.email', 't@example.com'), ('config', 'user.name', 'Test'), ('add', '.'), ('commit', '--no-verify', '-m', 'base')):
			cls.__git(main_repo, *cmd)
		base_sha = cls.__git(main_repo, 'rev-parse', 'HEAD')
		wt_repo.parent.mkdir(parents=True, exist_ok=True)
		cls.__git(main_repo, 'worktree', 'add', '-b', 'task/wt-replay', str(wt_repo), 'main')
		return (proj, wt_repo, base_sha)
	# @used-by :meth:`ArchCleanSlateCegarPivotReplayTests.__strategist_report()`
	# @used-by :meth:`ArchCleanSlateCegarPivotReplayTests.test_01_replay_778_r1_to_r15_divergence_rollback_supersession_and_boundary_ruling()`
	# @used-by :meth:`ArchCleanSlateCegarPivotReplayTests.test_02_replay_778_r16_to_r21_post_pivot_clean_builder_converges_without_false_reset()`
	# @used-by :meth:`ArchCleanSlateCegarPivotReplayTests.test_04_replay_556_716_layered_1_to_1_to_1_refinement_zero_false_resets()`
	@staticmethod
	def __spec(note: str, *, bcls: str='state_lifecycle_protocol') -> str:
		return f'## Architecture (Software Design Patterns)\n- **Pattern:** State  \n- **Category:** Behavioral  \n- **Intent:** {note}  \n- **Participants:** `scripts/engine.py` (`Engine`)  \n- **Collaboration:** `Engine.run` executes transitions ({note}).  \n- **Consequences:** Bounded complexity ({note}).  \n\n## Paradigm Matrix\n1. **Selected (`Boundary Class: {bcls}`):** Protocol for {note}.\n1. **Alternative (`Boundary Class: declarative_policy_spec`):** Policy table alternative for {note}.\n1. **Alternative (`Boundary Class: static_compile_time_verifier`):** Static AST alternative for {note}.\n\n## System Invariants\n- `source_of_truth_boundary`: verified canonical source boundary with sufficient detail.\n- `external_spec_conformance`: verified external contract conformance with sufficient detail.\n- `producer_consumer_roundtrip`: verified producer consumer roundtrip with sufficient detail.\n- `liveness_no_self_lock`: verified zero self locking paths with sufficient detail.\n- `runtime_budget`: verified fast execution within startup budgets.\n'
	# @used-by :meth:`ArchCleanSlateCegarPivotReplayTests.test_01_replay_778_r1_to_r15_divergence_rollback_supersession_and_boundary_ruling()`
	# @used-by :meth:`ArchCleanSlateCegarPivotReplayTests.test_03_replay_502_shell_regex_thrashing_caught_early_with_true_norm_conflict_escalation()`
	@classmethod
	def __strategist_report(cls, prep: dict, akey: str, *, kind: str='PARADIGM_SHIFT', with_ruling: bool=False) -> bytes:
		opts = [{'name': 'A', 'boundary_class': 'state_lifecycle_protocol', 'rationale': 'Deterministic state lifecycle protocol eliminates regex patch thrashing.', 'selected': 'TRUE_NORM_CONFLICT' != kind}, {'name': 'B', 'boundary_class': 'runtime_syntax_parser', 'rationale': 'Shell regex parser accumulates CEGIS bloat across rounds.', 'selected': False}, {'name': 'C', 'boundary_class': 'static_compile_time_verifier', 'rationale': 'Static verifier alone cannot arbitrate dynamic worktree transitions.', 'selected': False}]
		rep = {'schema_version': 1, 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'pivot_kind': kind, 'paradigm_options': opts, 'reuse_primitives': [{'file': 'scripts/engine.py', 'symbol': 'Engine'}], 'updated_spec_markdown': cls.__spec('pivoted'), 'target_sloc_cap': 260, 'rollback_required': 'TRUE_NORM_CONFLICT' != kind, 'banned_tactics': ['regex_shell_patching'], 'banned_boundary_classes': ['runtime_syntax_parser']}
		if with_ruling:
			rep['scoped_boundary_ruling'] = {'ruling_id': 'R-778-1', 'artifact_key': akey, 'target_scope': ['scripts/engine.py'], 'in_scope_guarantees': ['Engine.run returns int'], 'excluded_vector_tags': ['red_team_obfuscation'], 'allowed_violation_classes': ['other']}
		return json.dumps(rep).encode('utf-8')
	# @used-by :mod:`unittest`
	def test_01_replay_778_r1_to_r15_divergence_rollback_supersession_and_boundary_ruling(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj, wt, base_sha = self.__seed_linked_worktree(Path(td).resolve())
			akey = ConvergenceLedger.artifact_key(_ISSUE_URL, 'code_diff', target_repo=wt.as_posix())
			(wt / 'scripts/CmdLineParser.py').write_text('class CmdLineParser:\n\tpass\n', encoding='utf-8')
			WorktreeAuditPolicy.record_allowed_worktree_edit(wt, 'scripts/CmdLineParser.py')
			f27 = {'id': 'F-27', 'violation_class': 'suboptimal_paradigm', 'rule_id': 'arch-1:suboptimal_paradigm', 'severity': 'significant', 'status': 'open', 'target': 'scripts/CmdLineParser.py', 'symbol': 'CmdLineParser', 'description': 'Patch thrashing.'}
			for rnd in (1, 2, 3):
				(wt / 'scripts/engine.py').write_text(f'class Engine:\n\tdef run(self) -> int:\n\t\treturn {rnd + 10}\n', encoding='utf-8')
				prep = ReviewStore.prepare_package(proj, _PARENT_ID, kind='code_diff', spec_text=self.__spec(f'r{rnd}', bcls='runtime_syntax_parser'), repo=wt, files=['scripts/engine.py', 'scripts/CmdLineParser.py'], issue_url=_ISSUE_URL)
				rec = self.__record(proj, prep, rnd, findings=[f27])
			self.assertEqual(ConvergenceLedger.STRATEGIC_PIVOT_REQUIRED, rec['convergence']['state'])
			piv_prep = StrategicPivotStore.prepare_pivot(proj, _PARENT_ID, issue_url=_ISSUE_URL, repo=wt, turn_request='Fix parser')
			raw = self.__strategist_report(piv_prep, akey, with_ruling=True)
			piv = StrategicPivotStore.record_pivot(proj, raw, parent_id=_PARENT_ID, reviewer_id=_STRAT_ID, repo=wt, auth_fn=lambda *_a, **_k: {'verified': True, 'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'p.json'})
			self.assertEqual(StrategicPivotStore.PIVOT_BUILDER_REQUIRED, piv['state'])
			self.assertEqual(['F-27'], piv['superseded_findings'])
			self.assertFalse((wt / 'scripts/CmdLineParser.py').exists())
			self.assertEqual(base_sha, self.__git(wt, 'rev-parse', 'HEAD'))
			self.assertEqual(set(), WorktreeAuditPolicy.load_tracked_files(wt))
			idx = ReviewIndexRepository.load(proj)
			f_red = {'id': 'F-99', 'status': 'open', 'severity': 'significant', 'target': 'scripts/engine.py', 'symbol': 'Engine.run', 'rule_id': 'other', 'violation_class': 'other', 'description': 'red_team_obfuscation bypass', 'issue_url': _ISSUE_URL, 'subject_kind': 'code_diff', 'target_repo': wt.as_posix()}
			f_df = {'id': 'F-33', 'status': 'open', 'severity': 'critical', 'target': 'scripts/engine.py', 'symbol': 'Engine.run', 'rule_id': 'arch-2:data_flow_defect', 'violation_class': 'other', 'description': 'red_team_obfuscation data flow defect', 'issue_url': _ISSUE_URL, 'subject_kind': 'code_diff', 'target_repo': wt.as_posix()}
			self.assertTrue(ScopedBoundaryRulingSpecification.is_covered_by_ruling(idx, f_red))
			self.assertFalse(ScopedBoundaryRulingSpecification.is_covered_by_ruling(idx, f_df))
	# @used-by :mod:`unittest`
	def test_02_replay_778_r16_to_r21_post_pivot_clean_builder_converges_without_false_reset(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, wt, _base = self.__seed_linked_worktree(base)
			akey = ConvergenceLedger.artifact_key(_ISSUE_URL, 'code_diff', target_repo=wt.as_posix())
			ag_be = base / 'ag_be'
			ag_be.mkdir(parents=True)
			with closing(sqlite3.connect(ag_be / 'conversation_summaries.db')) as conn:
				conn.execute('CREATE TABLE conversation_summaries(conversation_id TEXT, parent_conversation_id TEXT, agent_name TEXT, updated_at TEXT)')
				conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?)', (_BUILDER_ID, _PARENT_ID, 'self', '2026-12-22T09:05:00+00:00'))
				conn.commit()
			# @used-by :meth:`ArchCleanSlateCegarPivotReplayTests.test_02_replay_778_r16_to_r21_post_pivot_clean_builder_converges_without_false_reset()`
			def _seed_post(idx: dict) -> tuple[None, bool]:
				idx.setdefault('convergence_ledgers', {})[akey] = {'artifact_key': akey, 'issue_url': _ISSUE_URL, 'subject_kind': 'code_diff', 'target_repo': wt.as_posix(), 'state': ConvergenceLedger.PIVOT_BUILDER_REQUIRED, 'pivot_count': 1, 'rounds_since_pivot': 0, 'pivot_recorded_at': '2026-12-22T09:00:00+00:00', 'pivot_target_sloc_cap': 260, 'banned_boundary_classes': ['runtime_syntax_parser']}
				return (None, True)
			ReviewIndexRepository.locked_update(proj, _seed_post)
			for rnd, cnt in ((1, 5), (2, 2), (3, 1)):
				(wt / 'scripts/engine.py').write_text(f'class Engine:\n\tdef run(self) -> int:\n\t\treturn {rnd + 20}\n', encoding='utf-8')
				prep = ReviewStore.prepare_package(proj, _PARENT_ID, kind='code_diff', spec_text=self.__spec(f'post r{rnd}'), repo=wt, files=['scripts/engine.py'], issue_url=_ISSUE_URL, pivot_builder_id=_BUILDER_ID if 1 == rnd else None, backend=ag_be)
				fnds = [{'id': f'F-{rnd}-{i}', 'violation_class': 'other', 'rule_id': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/engine.py', 'symbol': f's{rnd}_{i}', 'description': f'Fix {rnd}_{i}'} for i in range(cnt)]
				rec = self.__record(proj, prep, rnd, findings=fnds)
				self.assertIn(rec['convergence']['state'], (ConvergenceLedger.CONVERGING, ConvergenceLedger.DELTA_VERIFY))
			(wt / 'scripts/engine.py').write_text('class Engine:\n\tdef run(self) -> int:\n\t\treturn 99\n', encoding='utf-8')
			p4 = ReviewStore.prepare_package(proj, _PARENT_ID, kind='code_diff', spec_text=self.__spec('post r4'), repo=wt, files=['scripts/engine.py'], issue_url=_ISSUE_URL)
			self.assertEqual('approved', self.__record(proj, p4, 4, result='approved')['result'])
	# @used-by :mod:`unittest`
	def test_03_replay_502_shell_regex_thrashing_caught_early_with_true_norm_conflict_escalation(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj, wt, _base = self.__seed_linked_worktree(Path(td).resolve())
			akey = ConvergenceLedger.artifact_key(_ISSUE_URL, 'code_diff', target_repo=wt.as_posix())
			r2_div = PivotDivergenceSpecification.evaluate(rounds_since_pivot=2, pivot_count=0, repeat_streak=1, active_sigs={'sig_shell'}, prev_sigs={'sig_shell'}, regression_set=set(), thrash_reasons=(), blocking_counts=[1, 1], total_sloc=220, pivot_base_sloc=140)
			self.assertTrue(r2_div['diverged'])
			piv_prep = StrategicPivotStore.prepare_pivot(proj, _PARENT_ID, issue_url=_ISSUE_URL, repo=wt, turn_request='Parse 4 shells')
			raw = self.__strategist_report(piv_prep, akey, kind='TRUE_NORM_CONFLICT')
			piv = StrategicPivotStore.record_pivot(proj, raw, parent_id=_PARENT_ID, reviewer_id=_STRAT_ID, repo=wt, auth_fn=lambda *_a, **_k: {'verified': True, 'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'p.json'})
			self.assertEqual(StrategicPivotStore.PIVOT_ESCALATION_READY, piv['state'])
			esc_cont = f'Active blocker ({_ISSUE_URL}): PIVOT_ESCALATION_READY after STRATEGIC_PIVOT_REQUIRED and TRUE_NORM_CONFLICT.'
			self.assertIsNone(BlockedReportScopeSpecification.pivot_escalation_issue(proj, 'Escalating PIVOT_ESCALATION_READY after prior STRATEGIC_PIVOT_REQUIRED.', esc_cont))
			other_url = 'https://github.com/dmitry-ai/harness/issues/999'
			self.assertIsNotNone(BlockedReportScopeSpecification.pivot_escalation_issue(proj, 'Blocked on STRATEGIC_PIVOT_REQUIRED.', f'Blocker {other_url}'))
	# @used-by :mod:`unittest`
	def test_04_replay_556_716_layered_1_to_1_to_1_refinement_zero_false_resets(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj, wt, _base = self.__seed_linked_worktree(Path(td).resolve())
			for rnd in (1, 2, 3):
				(wt / 'scripts/engine.py').write_text(f'class Engine:\n\tdef run(self) -> int:\n\t\treturn {rnd + 30}\n', encoding='utf-8')
				prep = ReviewStore.prepare_package(proj, _PARENT_ID, kind='code_diff', spec_text=self.__spec(f'layer {rnd}'), repo=wt, files=['scripts/engine.py'], issue_url=_ISSUE_URL)
				fnd = [{'id': f'F-{rnd}', 'violation_class': 'other', 'rule_id': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/engine.py', 'symbol': f'Edge{rnd}', 'description': f'Distinct edge {rnd}.'}]
				rec = self.__record(proj, prep, rnd, findings=fnd)
				self.assertIn(rec['convergence']['state'], (ConvergenceLedger.CONVERGING, ConvergenceLedger.DELTA_VERIFY))
			(wt / 'scripts/engine.py').write_text('class Engine:\n\tdef run(self) -> int:\n\t\treturn 40\n', encoding='utf-8')
			p4 = ReviewStore.prepare_package(proj, _PARENT_ID, kind='code_diff', spec_text=self.__spec('layer 4'), repo=wt, files=['scripts/engine.py'], issue_url=_ISSUE_URL)
			self.assertEqual('approved', self.__record(proj, p4, 4, result='approved')['result'])
	# @used-by :mod:`unittest`
	def test_05_negative_security_matrix_envelope_spoof_builder_and_invariant_waiver_blocks(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, wt, _base = self.__seed_linked_worktree(base)
			akey = ConvergenceLedger.artifact_key(_ISSUE_URL, 'code_diff', target_repo=wt.as_posix())
			bad_prompt = PivotPromptEnvelopeSpecification.build_prompt(proj.as_posix(), '\ua616/data/arch-reviews/packages/pivot-123456789abc.json') + ' Parent thinks regex is fine.'
			self.assertIsNotNone(ReviewPromptPreToolGate().check('invoke_subagent', {'TypeName': 'arch-strategist', 'Prompt': bad_prompt}))
			self.assertFalse(StrategistTracePolicy.is_strategist(StrategistTracePolicy.infer_role({'agent_name': 'arch-auditor'})))
			oc_db = base / 'oc/opencode.db'
			oc_db.parent.mkdir(parents=True)
			with closing(sqlite3.connect(oc_db)) as conn:
				conn.execute('CREATE TABLE session_v2(id TEXT, parent_id TEXT, agent TEXT, time_created INTEGER, time_updated INTEGER)')
				conn.execute('INSERT INTO session_v2 VALUES(?,?,?,?,?)', ('ses_aa', _PARENT_ID, 'upwork-aa', 1797927000000, 1797927000000))
				conn.commit()
			entry = {'pivot_recorded_at': '2026-12-22T08:00:00+00:00'}
			self.assertIn('parent', PivotDivergenceSpecification.verify_pivot_builder(proj, entry, builder_id=_PARENT_ID, parent_id=_PARENT_ID) or '')
			self.assertIn('BUILDER', PivotDivergenceSpecification.verify_pivot_builder(proj, entry, builder_id='ses_aa', parent_id=_PARENT_ID, native_ctx={'db_path': str(oc_db)}) or '')
			self.assertTrue(ScopedBoundaryRulingSpecification.validate_ruling({'ruling_id': 'R-BAD', 'artifact_key': akey, 'pivot_id': 'p1', 'target_scope': ['scripts/engine.py'], 'in_scope_guarantees': ['ok'], 'excluded_vector_tags': ['x'], 'allowed_violation_classes': ['arch-2:source_of_truth_boundary']}))
			idx: dict = {}
			r_ok = {'ruling_id': 'R-1', 'artifact_key': akey, 'pivot_id': 'p1', 'target_scope': ['scripts/engine.py'], 'in_scope_guarantees': ['ok'], 'excluded_vector_tags': ['x'], 'allowed_violation_classes': ['other']}
			ScopedBoundaryRulingSpecification.record_ruling(idx, r_ok)
			with self.assertRaisesRegex(ValueError, 'already exists'):
				ScopedBoundaryRulingSpecification.record_ruling(idx, {**r_ok, 'ruling_id': 'R-2'})
			# @used-by :meth:`ArchCleanSlateCegarPivotReplayTests.test_05_negative_security_matrix_envelope_spoof_builder_and_invariant_waiver_blocks()`
			def _seed_b_req(d: dict) -> tuple[None, bool]:
				d.setdefault('convergence_ledgers', {})[akey] = {'state': ConvergenceLedger.PIVOT_BUILDER_REQUIRED, 'pivot_count': 1}
				return (None, True)
			ReviewIndexRepository.locked_update(proj, _seed_b_req)
			self.assertIn('PIVOT_BUILDER_REQUIRED', EpistemicConvergenceGate.check('run_command', {'CommandLine': f'python harness.py arch-prepare "{proj.as_posix()}" --parent {_PARENT_ID} --kind code_diff --repo "{wt.as_posix()}" --issue {_ISSUE_URL}'}, {'cwd': proj.as_posix(), 'conversationId': _PARENT_ID}) or '')
	# @used-by :mod:`unittest`
	def test_06_controlled_pivot_escalation_policy_and_sibling_closure_integration(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve() / 'proj'
			cont = proj / '\ua616/data/continuation.md'
			cont.parent.mkdir(parents=True)
			cont.write_text(f'# Blocker\nActive blocker ({_ISSUE_URL}): PIVOT_ESCALATION_READY after prior STRATEGIC_PIVOT_REQUIRED and TRUE_NORM_CONFLICT.\n', encoding='utf-8')
			pp = SimpleNamespace(root=proj, continuation_md=cont, workflow_json=proj / '\ua616/data/workflow.json')
			self.assertIsNotNone(BlockedReportScopeSpecification.pivot_escalation_issue(proj, 'PIVOT_ESCALATION_READY escalation card.', cont.read_text(encoding='utf-8')))
			# @used-by :meth:`ArchCleanSlateCegarPivotReplayTests.test_06_controlled_pivot_escalation_policy_and_sibling_closure_integration()`
			def _seed_esc(idx: dict) -> tuple[None, bool]:
				idx.setdefault('convergence_ledgers', {})['k1'] = {'issue_url': _ISSUE_URL, 'state': 'PIVOT_ESCALATION_READY', 'pivot_count': 1, 'active_pivot_id': 'piv-1'}
				idx.setdefault('pivots', {})['piv-1'] = {'pivot_id': 'piv-1', 'pivot_kind': 'TRUE_NORM_CONFLICT'}
				return (None, True)
			ReviewIndexRepository.locked_update(proj, _seed_esc)
			esc_resp = f'```json\n{{"Issue": "{_ISSUE_URL}"}}\n```\nEscalating PIVOT_ESCALATION_READY after prior PIVOT_BUILDER_REQUIRED.'
			self.assertIsNone(BlockedReportScopeSpecification.pivot_escalation_issue(proj, esc_resp, cont.read_text(encoding='utf-8'), response=esc_resp))
			self.assertIsNotNone(BlockedReportScopeSpecification.forbidden_convergence_reason_issue('Hit HARD_BLOCKED round cap on arch-auditor even with PIVOT_ESCALATION_READY.', ''))
			sib_url = 'https://github.com/dmitry-ai/harness/issues/829'
			open_turn = {'conversation_id': _PARENT_ID, 'issue_actions': [{'url': sib_url, 'repo': 'dmitry-ai/harness', 'number': 829, 'state': 'open'}]}
			open_errs = dfh_blocked_report_issues(pp, esc_resp, workflow_exists=False, is_finalized=False, turn=open_turn, turn_state={'conversation_id': _PARENT_ID})
			self.assertTrue(any((sib_url in e and 'independent open turn issue' in e for e in open_errs)))
			closed_turn = {'conversation_id': _PARENT_ID, 'issue_actions': [{'url': sib_url, 'repo': 'dmitry-ai/harness', 'number': 829, 'state': 'closed'}]}
			closed_errs = dfh_blocked_report_issues(pp, esc_resp, workflow_exists=False, is_finalized=False, turn=closed_turn, turn_state={'conversation_id': _PARENT_ID})
			self.assertFalse(any(('independent open turn issue' in e or 'PIVOT_ESCALATION_READY' in e or 'STRATEGIC_PIVOT_REQUIRED' in e for e in closed_errs)))
	# @used-by :mod:`unittest`
	def test_07_pivot_escalation_scoping_malformed_index_and_storage_router_roundtrip(self) -> None:
		from unittest.mock import patch
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, owner = (base / 'proj', base / 'owner')
			other_url = 'https://github.com/dmitry-ai/harness/issues/999'
			# @used-by :meth:`ArchCleanSlateCegarPivotReplayTests.test_07_pivot_escalation_scoping_malformed_index_and_storage_router_roundtrip()`
			def _seed_owner(idx: dict) -> tuple[None, bool]:
				idx.setdefault('convergence_ledgers', {})['k_other'] = {'issue_url': other_url, 'state': 'PIVOT_ESCALATION_READY', 'pivot_count': 1}
				idx['convergence_ledgers']['k_prem'] = {'issue_url': _ISSUE_URL, 'state': 'STRATEGIC_PIVOT_REQUIRED', 'pivot_count': 0}
				return (None, True)
			ReviewIndexRepository.locked_update(owner, _seed_owner)
			resp_828 = f'```json\n{{"Issue": "{_ISSUE_URL}"}}\n```\nEscalating blocker without pivot keyword.'
			with patch('Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.resolve_storage_root', return_value=owner):
				prem_err = BlockedReportScopeSpecification.pivot_escalation_issue(proj, 'Escalating blocker.', '', response=resp_828)
				self.assertIn('STRATEGIC_PIVOT_REQUIRED', prem_err or '')
				# @used-by :meth:`ArchCleanSlateCegarPivotReplayTests.test_07_pivot_escalation_scoping_malformed_index_and_storage_router_roundtrip()`
				def _mark_ready(idx: dict) -> tuple[None, bool]:
					idx['convergence_ledgers']['k_prem'] = {'issue_url': _ISSUE_URL, 'state': 'PIVOT_ESCALATION_READY', 'pivot_count': 1}
					return (None, True)
				ReviewIndexRepository.locked_update(owner, _mark_ready)
				self.assertIsNone(BlockedReportScopeSpecification.pivot_escalation_issue(proj, 'PIVOT_ESCALATION_READY escalation.', '', response=resp_828))
			idx_p = ReviewIndexRepository.index_path(proj)
			idx_p.parent.mkdir(parents=True, exist_ok=True)
			idx_p.write_text('["not-a-dict"]', encoding='utf-8')
			self.assertIsNotNone(BlockedReportScopeSpecification.pivot_escalation_issue(proj, 'PIVOT_ESCALATION_READY', f'Blocker {_ISSUE_URL}'))
			idx_p.write_text(json.dumps({'convergence_ledgers': {'k': {'issue_url': _ISSUE_URL, 'state': 'PIVOT_ESCALATION_READY', 'pivot_count': True}}}), encoding='utf-8')
			self.assertIsNotNone(BlockedReportScopeSpecification.pivot_escalation_issue(proj, 'PIVOT_ESCALATION_READY', f'Blocker {_ISSUE_URL}'))
			idx_p.write_text(json.dumps({'convergence_ledgers': {'k_old': {'issue_url': other_url, 'state': 'PIVOT_ESCALATION_READY', 'pivot_count': 1}}}), encoding='utf-8')
			self.assertIsNotNone(BlockedReportScopeSpecification.pivot_escalation_issue(proj, 'PIVOT_ESCALATION_READY', f'Blocker {_ISSUE_URL}'))
if '__main__' == __name__:
	unittest.main()