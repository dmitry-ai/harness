# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Implement Lyapunov pivot divergence trigger and clean-head builder gate": https://github.com/dmitry-ai/harness/issues/827
from __future__ import annotations
from contextlib import closing
from pathlib import Path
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
from Df.Harness.Arch.PrePrepareStaticGate import PrePrepareStaticGate
from Df.Harness.Arch.RemediationPolicy import RemediationPolicy
from Df.Harness.Arch.ReviewCli import ReviewCli
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Arch.ReviewStore import ReviewStore
from Df.Harness.Arch.ScopedBoundaryRulingSpecification import ScopedBoundaryRulingSpecification
from Df.Harness.Gate.ArchPrepareCommandParser import ArchPrepareCommandParser
from Df.Harness.Gate.EpistemicConvergenceGate import EpistemicConvergenceGate
_BUILDER_ID = '33333333-3333-3333-3333-333333333333'
_ISSUE_URL = 'https://github.com/dmitry-ai/harness/issues/827'
_PARENT_ID = '11111111-1111-1111-1111-111111111111'
_REV_PFX = '44444444-4444-4444-8444-4444444444'
class ArchPivotDivergenceAndBuilderGateTests(unittest.TestCase):
	# @used-by :meth:`ArchPivotDivergenceAndBuilderGateTests.__seed_linked_worktree()`
	@staticmethod
	def __git(repo: Path, *args: str) -> str:
		cp = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=True)
		return cp.stdout.strip()
	# @used-by :meth:`ArchPivotDivergenceAndBuilderGateTests.test_02_convergence_ledger_captures_merge_base_transitions_on_linked_worktree_and_honors_ruling()`
	@staticmethod
	def __record(proj: Path, prep: dict, rnd: int, findings: list[dict]) -> dict:
		inv = [{'invariant': k, 'status': 'satisfied', 'evidence': f'Verified {k}.'} for k in ('source_of_truth_boundary', 'external_spec_conformance', 'producer_consumer_roundtrip', 'liveness_no_self_lock', 'runtime_budget')]
		verdict = {'schema_version': 1, 'review_mode': 'falsifier', 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'result': 'needs_changes', 'summary': f'R{rnd}.', 'pattern_checks': [{'pattern': 'State', 'category': 'Behavioral', 'participants_verified': True, 'overengineering_risk': 'low', 'outcome': 'grounded', 'evidence': 'Checked.'}], 'invariant_checks': inv, 'findings': findings}
		raw = json.dumps(verdict).encode('utf-8')
		return ReviewStore(proj, auth_fn=lambda *_a, **_k: {'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'ok'}).record_review(raw, parent_id=_PARENT_ID, reviewer_id=f'{_REV_PFX}{rnd:02d}')
	# @used-by :meth:`ArchPivotDivergenceAndBuilderGateTests.test_02_convergence_ledger_captures_merge_base_transitions_on_linked_worktree_and_honors_ruling()`
	# @used-by :meth:`ArchPivotDivergenceAndBuilderGateTests.test_03_pre_prepare_static_gate_enforces_pivot_sloc_cap_and_banned_boundary_class()`
	# @used-by :meth:`ArchPivotDivergenceAndBuilderGateTests.test_04_epistemic_gate_blocks_pivot_required_and_verifies_writable_builder_receipt()`
	# @used-by :meth:`ArchPivotDivergenceAndBuilderGateTests.test_06_r1_native_stores_and_parent_binding()`
	# @used-by :meth:`ArchPivotDivergenceAndBuilderGateTests.test_07_r1_review_store_post_pivot_caps_and_approval_reset()`
	@classmethod
	def __seed_linked_worktree(cls, td: Path) -> tuple[Path, Path, str]:
		proj = td / 'proj'
		main_repo = proj / 'code'
		wt_repo = proj / '\ua616/data/worktrees/wt-div'
		(main_repo / 'scripts').mkdir(parents=True)
		(main_repo / 'scripts/mod_a.py').write_text('class ModA:\n\tdef run(self) -> int:\n\t\treturn 1\n', encoding='utf-8')
		(main_repo / 'rules').mkdir(parents=True)
		(main_repo / 'rules/12-architecture.md').write_text('# Arch\n', encoding='utf-8')
		for cmd in (('init', '-b', 'main'), ('config', 'user.email', 't@example.com'), ('config', 'user.name', 'Test'), ('add', '.'), ('commit', '--no-verify', '-m', 'base')):
			cls.__git(main_repo, *cmd)
		base_sha = cls.__git(main_repo, 'rev-parse', 'HEAD')
		wt_repo.parent.mkdir(parents=True, exist_ok=True)
		cls.__git(main_repo, 'worktree', 'add', '-b', 'task/wt-div', str(wt_repo), 'main')
		return (proj, wt_repo, base_sha)
	# @used-by :meth:`ArchPivotDivergenceAndBuilderGateTests.test_04_epistemic_gate_blocks_pivot_required_and_verifies_writable_builder_receipt()`
	# @used-by :meth:`ArchPivotDivergenceAndBuilderGateTests.test_07_r1_review_store_post_pivot_caps_and_approval_reset()`
	@staticmethod
	def __set_ledger_entry(proj: Path, akey: str, payload: dict) -> None:
		# @used-by :meth:`ArchPivotDivergenceAndBuilderGateTests.__set_ledger_entry()`
		def _apply(idx: dict) -> tuple[None, bool]:
			idx.setdefault('convergence_ledgers', {})[akey] = payload
			return (None, True)
		ReviewIndexRepository.locked_update(proj, _apply)
	# @used-by :meth:`ArchPivotDivergenceAndBuilderGateTests.test_02_convergence_ledger_captures_merge_base_transitions_on_linked_worktree_and_honors_ruling()`
	# @used-by :meth:`ArchPivotDivergenceAndBuilderGateTests.test_03_pre_prepare_static_gate_enforces_pivot_sloc_cap_and_banned_boundary_class()`
	# @used-by :meth:`ArchPivotDivergenceAndBuilderGateTests.test_07_r1_review_store_post_pivot_caps_and_approval_reset()`
	@staticmethod
	def __spec(note: str, *, boundary_class: str='state_lifecycle_protocol') -> str:
		return f'## Architecture (Software Design Patterns)\n- **Pattern:** State  \n- **Category:** Behavioral  \n- **Intent:** {note}  \n- **Participants:** `scripts/mod_a.py` (`ModA`)  \n- **Collaboration:** `ModA.run` executes transitions ({note}).  \n- **Consequences:** Bounded complexity ({note}).  \n\n## Paradigm Matrix\n1. **Selected (`Boundary Class: {boundary_class}`):** Deterministic protocol for {note}.\n1. **Alternative (`Boundary Class: declarative_policy_spec`):** Declarative rule table alternative for {note}.\n1. **Alternative (`Boundary Class: static_compile_time_verifier`):** Static AST verifier alternative for {note}.\n\n## System Invariants\n- `source_of_truth_boundary`: verified canonical source boundary with sufficient detail.\n- `external_spec_conformance`: verified external contract conformance with sufficient detail.\n- `producer_consumer_roundtrip`: verified producer consumer parity with sufficient detail.\n- `liveness_no_self_lock`: verified zero self locking paths with sufficient detail.\n- `runtime_budget`: verified fast execution within startup budgets.\n'
	# @used-by :mod:`unittest`
	def test_01_lyapunov_predicate_fires_on_r2_r3_and_protects_layered_1_to_1_to_1_refinement(self) -> None:
		from Df.Harness.Arch.PivotDivergenceSpecification import PivotDivergenceSpecification
		self.assertEqual(210, PivotDivergenceSpecification.total_executable_sloc({'a.py': {'file_sloc': 120}, 'b.py': {'file_sloc': 90}}))
		r2_spike = PivotDivergenceSpecification.evaluate(rounds_since_pivot=2, pivot_count=0, repeat_streak=1, active_sigs={'s1'}, prev_sigs={'s1'}, regression_set=set(), thrash_reasons=(), blocking_counts=[1, 1], total_sloc=210, pivot_base_sloc=140)
		self.assertTrue(r2_spike['diverged'])
		self.assertIn('r2_full_repeat_sloc_spike', r2_spike['reasons'])
		r2_banned = PivotDivergenceSpecification.evaluate(rounds_since_pivot=2, pivot_count=1, repeat_streak=0, active_sigs={'s2'}, prev_sigs={'s1'}, regression_set=set(), thrash_reasons=(), blocking_counts=[1, 1], total_sloc=100, pivot_base_sloc=100, selected_boundary_class='runtime_syntax_parser', banned_boundary_classes=('runtime_syntax_parser',))
		self.assertTrue(r2_banned['diverged'])
		self.assertIn('banned_boundary_class_reused', r2_banned['reasons'])
		healthy_111 = PivotDivergenceSpecification.evaluate(rounds_since_pivot=3, pivot_count=0, repeat_streak=0, active_sigs={'s3'}, prev_sigs={'s2'}, regression_set=set(), thrash_reasons=(), blocking_counts=[1, 1, 1], total_sloc=148, pivot_base_sloc=140)
		self.assertFalse(healthy_111['diverged'])
		stalled_111 = PivotDivergenceSpecification.evaluate(rounds_since_pivot=3, pivot_count=0, repeat_streak=1, active_sigs={'s2'}, prev_sigs={'s2'}, regression_set=set(), thrash_reasons=(), blocking_counts=[1, 1, 1], total_sloc=145, pivot_base_sloc=140)
		self.assertTrue(stalled_111['diverged'])
		self.assertIn('r3_non_decreasing_blockers_with_stall', stalled_111['reasons'])
		r3_cegis = PivotDivergenceSpecification.evaluate(rounds_since_pivot=3, pivot_count=0, repeat_streak=0, active_sigs={'s3'}, prev_sigs={'s2'}, regression_set=set(), thrash_reasons=(), blocking_counts=[3, 2, 1], total_sloc=250, pivot_base_sloc=150)
		self.assertTrue(r3_cegis['diverged'])
		self.assertIn('r3_cegis_sloc_inflation', r3_cegis['reasons'])
		r4_post = PivotDivergenceSpecification.evaluate(rounds_since_pivot=4, pivot_count=1, repeat_streak=0, active_sigs={'s4'}, prev_sigs={'s3'}, regression_set=set(), thrash_reasons=(), blocking_counts=[4, 3, 2, 1], total_sloc=120, pivot_base_sloc=120, pivot_target_sloc_cap=180)
		self.assertTrue(r4_post['diverged'])
		self.assertIn('slow_drift_ceiling', r4_post['reasons'])
	# @used-by :mod:`unittest`
	def test_02_convergence_ledger_captures_merge_base_transitions_on_linked_worktree_and_honors_ruling(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj, wt, base_sha = self.__seed_linked_worktree(Path(td).resolve())
			akey = ConvergenceLedger.artifact_key(_ISSUE_URL, 'code_diff', target_repo=wt.as_posix())
			f_rep = {'id': 'F-1', 'violation_class': 'suboptimal_paradigm', 'rule_id': 'arch-1:suboptimal_paradigm', 'severity': 'significant', 'status': 'open', 'target': 'scripts/mod_a.py', 'symbol': 'ModA.run', 'description': 'Patch thrashing on ModA.'}
			for rnd in (1, 2, 3):
				(wt / 'scripts/mod_a.py').write_text(f'class ModA:\n\tdef run(self) -> int:\n\t\treturn {rnd + 10}\n', encoding='utf-8')
				prep = ReviewStore.prepare_package(proj, _PARENT_ID, kind='code_diff', spec_text=self.__spec(f'round {rnd}'), repo=wt, files=['scripts/mod_a.py'], issue_url=_ISSUE_URL)
				rec = self.__record(proj, prep, rnd, [f_rep])
			conv = rec['convergence']
			self.assertEqual(base_sha, conv['initial_base_commit_sha'])
			self.assertEqual(ConvergenceLedger.STRATEGIC_PIVOT_REQUIRED, conv['state'])
			self.assertEqual('strategic_pivot_required', conv['remediation']['action'])
			with self.assertRaisesRegex(ValueError, 'STRATEGIC_PIVOT_REQUIRED'):
				(wt / 'scripts/mod_a.py').write_text('class ModA:\n\tdef run(self) -> int:\n\t\treturn 99\n', encoding='utf-8')
				ReviewStore.prepare_package(proj, _PARENT_ID, kind='code_diff', spec_text=self.__spec('blind r4'), repo=wt, files=['scripts/mod_a.py'], issue_url=_ISSUE_URL)
			idx = ReviewIndexRepository.load(proj)
			ScopedBoundaryRulingSpecification.record_ruling(idx, {'ruling_id': 'R-1', 'artifact_key': akey, 'issue_url': _ISSUE_URL, 'pivot_id': 'piv-1', 'target_scope': ['scripts/mod_a.py'], 'in_scope_guarantees': ['ModA returns int'], 'excluded_vector_tags': ['patch thrashing'], 'allowed_violation_classes': ['arch-1:suboptimal_paradigm']})
			self.assertEqual([], ConvergenceLedger.open_blocking_finding_ids(idx, issue_url=_ISSUE_URL, kind='code_diff', target_repo=wt.as_posix()))
	# @used-by :mod:`unittest`
	def test_03_pre_prepare_static_gate_enforces_pivot_sloc_cap_and_banned_boundary_class(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj, wt, _base = self.__seed_linked_worktree(Path(td).resolve())
			(wt / 'scripts/mod_a.py').write_text('class ModA:\n' + ''.join((f'\tdef m{i}(self) -> int:\n\t\treturn {i}\n' for i in range(15))), encoding='utf-8')
			chk_cap = PrePrepareStaticGate.check('code_diff', spec_text=self.__spec('cap check'), repo=wt, target_rels=['scripts/mod_a.py'], root=proj, unified_design=True, pivot_target_sloc_cap=10)
			self.assertFalse(chk_cap['valid'])
			self.assertTrue(any(('PIVOT_SLOC_CAP_EXCEEDED' in v for v in chk_cap['violations'])))
			chk_ban = PrePrepareStaticGate.check('code_diff', spec_text=self.__spec('banned check', boundary_class='runtime_syntax_parser'), repo=wt, target_rels=['scripts/mod_a.py'], root=proj, unified_design=True, banned_boundary_classes=('runtime_syntax_parser',))
			self.assertFalse(chk_ban['valid'])
			self.assertTrue(any(('BANNED_BOUNDARY_CLASS_REUSED' in v for v in chk_ban['violations'])))
	# @used-by :mod:`unittest`
	def test_04_epistemic_gate_blocks_pivot_required_and_verifies_writable_builder_receipt(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj, wt, _base = self.__seed_linked_worktree(Path(td).resolve())
			akey = ConvergenceLedger.artifact_key(_ISSUE_URL, 'code_diff', target_repo=wt.as_posix())
			self.__set_ledger_entry(proj, akey, {'artifact_key': akey, 'issue_url': _ISSUE_URL, 'subject_kind': 'code_diff', 'target_repo': wt.as_posix(), 'state': ConvergenceLedger.STRATEGIC_PIVOT_REQUIRED, 'pivot_count': 0})
			cmd_plain = f'python scripts/harness.py arch-prepare "{proj.as_posix()}" --parent {_PARENT_ID} --kind code_diff --repo "{wt.as_posix()}" --issue {_ISSUE_URL}'
			err_piv = EpistemicConvergenceGate.check('run_command', {'CommandLine': cmd_plain}, {'cwd': proj.as_posix(), 'conversationId': _PARENT_ID})
			self.assertIn('STRATEGIC_PIVOT_REQUIRED', err_piv or '')
			self.__set_ledger_entry(proj, akey, {'artifact_key': akey, 'issue_url': _ISSUE_URL, 'subject_kind': 'code_diff', 'target_repo': wt.as_posix(), 'state': ConvergenceLedger.PIVOT_BUILDER_REQUIRED, 'pivot_count': 1, 'pivot_recorded_at': '2026-12-22T08:00:00+00:00'})
			self.assertIn('PIVOT_BUILDER_REQUIRED', EpistemicConvergenceGate.check('run_command', {'CommandLine': cmd_plain}, {'cwd': proj.as_posix(), 'conversationId': _PARENT_ID}) or '')
			tdir = proj / '\ua616/data/turns'
			tdir.mkdir(parents=True, exist_ok=True)
			(tdir / f'{_BUILDER_ID}-active-context.json').write_text(json.dumps({'role': 'child', 'parent_id': _PARENT_ID, 'agent_name': 'upwork-aa', 'platform': 'opencode', 'conversation_id': _BUILDER_ID, 'recorded_at': '2026-12-22T08:05:00+00:00'}), encoding='utf-8')
			cmd_b = f'{cmd_plain} --pivot-builder {_BUILDER_ID}'
			self.assertEqual(_BUILDER_ID, ArchPrepareCommandParser.parse_prepare_commands(cmd_b, cwd=proj)[0]['pivot_builder'])
			self.assertIn('BUILDER', EpistemicConvergenceGate.check('run_command', {'CommandLine': cmd_b}, {'cwd': proj.as_posix(), 'conversationId': _PARENT_ID}) or '')
			(tdir / f'{_BUILDER_ID}-active-context.json').write_text(json.dumps({'role': 'child', 'parent_id': _PARENT_ID, 'agent_name': 'code-worker', 'platform': 'opencode', 'conversation_id': _BUILDER_ID, 'recorded_at': '2026-12-22T08:05:00+00:00'}), encoding='utf-8')
			self.assertIsNone(EpistemicConvergenceGate.check('run_command', {'CommandLine': cmd_b}, {'cwd': proj.as_posix(), 'conversationId': _PARENT_ID}))
	# @used-by :mod:`unittest`
	def test_05_remediation_escalation_and_cli_pivot_builder_flag_roundtrip(self) -> None:
		dec_piv = RemediationPolicy.decide({'artifact_key': 'k', 'pivot_count': 0}, kind='code_diff', participant_count=2, audit_clusters=(), thrash_reasons=('repeat_streak',), repeat_set=('s1',), regression_set=(), divergence={'diverged': True, 'reasons': ['r3_repeat_streak']})
		self.assertEqual(ConvergenceLedger.STRATEGIC_PIVOT_REQUIRED, dec_piv['state'])
		self.assertIn('arch-prepare-pivot', dec_piv['message'])
		dec_esc = RemediationPolicy.decide({'artifact_key': 'k', 'pivot_count': 1}, kind='code_diff', participant_count=2, audit_clusters=(), thrash_reasons=('repeat_streak',), repeat_set=('s1',), regression_set=(), divergence={'diverged': True, 'reasons': ['r3_repeat_streak']})
		self.assertEqual(ConvergenceLedger.PIVOT_ESCALATION_READY, dec_esc['state'])
		cmds: dict[str, tuple] = {}
		ReviewCli().register(lambda n, _h, _a, fn, **kw: cmds.setdefault(n, (_a, fn)))
		flags = {a[0] for a in cmds['arch-prepare'][0]}
		self.assertIn('--pivot-builder', flags)
	# @used-by :mod:`unittest`
	def test_06_r1_native_stores_and_parent_binding(self) -> None:
		from Df.Harness.Arch.PivotDivergenceSpecification import PivotDivergenceSpecification
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, _wt, _base_sha = self.__seed_linked_worktree(base)
			ag_be, oc_db, cx_home = (base / 'ag_be', base / 'oc/opencode.db', base / 'cx_home')
			ag_be.mkdir(parents=True)
			oc_db.parent.mkdir(parents=True)
			with closing(sqlite3.connect(ag_be / 'conversation_summaries.db')) as conn:
				conn.execute('CREATE TABLE conversation_summaries(conversation_id TEXT, parent_conversation_id TEXT, agent_name TEXT, updated_at TEXT)')
				conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?)', (_BUILDER_ID, _PARENT_ID, 'self', '2026-12-22T08:10:00+00:00'))
				conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?)', ('bad-par', 'foreign-parent', 'self', '2026-12-22T08:10:00+00:00'))
				conn.commit()
			with closing(sqlite3.connect(oc_db)) as conn:
				conn.execute('CREATE TABLE session_v2(id TEXT, parent_id TEXT, agent TEXT, time_created INTEGER, time_updated INTEGER)')
				conn.execute('INSERT INTO session_v2 VALUES(?,?,?,?,?)', ('ses_b1', _PARENT_ID, 'code-worker', 1797927000000, 1797927000000))
				conn.execute('INSERT INTO session_v2 VALUES(?,?,?,?,?)', ('ses_aa', _PARENT_ID, 'upwork-aa', 1797927000000, 1797927000000))
				conn.commit()
			cx_log = cx_home / 'sessions/2026/12/22/rollout-2026-12-22T08-10-00-cx_b1.jsonl'
			cx_log.parent.mkdir(parents=True)
			cx_log.write_text(json.dumps({'type': 'session_meta', 'payload': {'id': 'cx_b1', 'timestamp': '2026-12-22T08:10:00+00:00', 'source': {'subagent': {'thread_spawn': {'parent_thread_id': _PARENT_ID, 'agent_role': 'code-worker'}}}}}) + '\n', encoding='utf-8')
			entry = {'pivot_recorded_at': '2026-12-22T08:00:00+00:00'}
			self.assertIsNone(PivotDivergenceSpecification.verify_pivot_builder(proj, entry, builder_id=_BUILDER_ID, parent_id=_PARENT_ID, native_ctx={'backend': str(ag_be)}))
			self.assertIn('parent', PivotDivergenceSpecification.verify_pivot_builder(proj, entry, builder_id='bad-par', parent_id=_PARENT_ID, native_ctx={'backend': str(ag_be)}) or '')
			self.assertIsNone(PivotDivergenceSpecification.verify_pivot_builder(proj, entry, builder_id='ses_b1', parent_id=_PARENT_ID, native_ctx={'db_path': str(oc_db)}))
			self.assertIn('BUILDER', PivotDivergenceSpecification.verify_pivot_builder(proj, entry, builder_id='ses_aa', parent_id=_PARENT_ID, native_ctx={'db_path': str(oc_db)}) or '')
			self.assertIsNone(PivotDivergenceSpecification.verify_pivot_builder(proj, entry, builder_id='cx_b1', parent_id=_PARENT_ID, native_ctx={'backend': str(cx_home)}))
	# @used-by :mod:`unittest`
	def test_07_r1_review_store_post_pivot_caps_and_approval_reset(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj, wt, base_sha = self.__seed_linked_worktree(Path(td).resolve())
			akey = ConvergenceLedger.artifact_key(_ISSUE_URL, 'code_diff', target_repo=wt.as_posix())
			p0 = ReviewStore.prepare_package(proj, _PARENT_ID, kind='code_diff', spec_text=self.__spec('r1 base'), repo=wt, files=['scripts/mod_a.py'], issue_url=_ISSUE_URL)
			self.assertEqual(base_sha, ReviewIndexRepository.load(proj)['convergence_ledgers'][akey]['initial_base_commit_sha'])
			self.__set_ledger_entry(proj, akey, {'artifact_key': akey, 'issue_url': _ISSUE_URL, 'subject_kind': 'code_diff', 'target_repo': wt.as_posix(), 'state': ConvergenceLedger.CONVERGING, 'pivot_count': 1, 'pivot_target_sloc_cap': 1, 'banned_boundary_classes': ['runtime_syntax_parser']})
			with self.assertRaisesRegex(ValueError, 'PIVOT_SLOC_CAP_EXCEEDED'):
				ReviewStore.prepare_package(proj, _PARENT_ID, kind='code_diff', spec_text=self.__spec('cap fail'), repo=wt, files=['scripts/mod_a.py'], issue_url=_ISSUE_URL)
			self.__set_ledger_entry(proj, akey, {'artifact_key': akey, 'issue_url': _ISSUE_URL, 'subject_kind': 'code_diff', 'target_repo': wt.as_posix(), 'state': ConvergenceLedger.CONVERGING, 'pivot_count': 1, 'pivot_target_sloc_cap': 100, 'banned_boundary_classes': ['runtime_syntax_parser']})
			with self.assertRaisesRegex(ValueError, 'BANNED_BOUNDARY_CLASS_REUSED'):
				ReviewStore.prepare_package(proj, _PARENT_ID, kind='code_diff', spec_text=self.__spec('ban fail', boundary_class='runtime_syntax_parser'), repo=wt, files=['scripts/mod_a.py'], issue_url=_ISSUE_URL)
			inv = [{'invariant': k, 'status': 'satisfied', 'evidence': f'Verified {k}.'} for k in ('source_of_truth_boundary', 'external_spec_conformance', 'producer_consumer_roundtrip', 'liveness_no_self_lock', 'runtime_budget')]
			v_ok = {'schema_version': 1, 'review_mode': 'falsifier', 'package': p0['package'], 'package_sha256': p0['package_sha256'], 'result': 'approved', 'summary': 'OK.', 'pattern_checks': [{'pattern': 'State', 'category': 'Behavioral', 'participants_verified': True, 'overengineering_risk': 'low', 'outcome': 'grounded', 'evidence': 'OK.'}], 'invariant_checks': inv, 'findings': []}
			raw_ok = json.dumps(v_ok).encode('utf-8')
			rec_ok = ReviewStore(proj, auth_fn=lambda *_a, **_k: {'final_response_sha256': hashlib.sha256(raw_ok).hexdigest(), 'proof': 'ok'}).record_review(raw_ok, parent_id=_PARENT_ID, reviewer_id=f'{_REV_PFX}99')
			self.assertEqual(0, rec_ok['convergence']['rounds_since_pivot'])
			self.assertEqual([], rec_ok['convergence']['blocking_counts_history'])
			self.assertIsNone(rec_ok['convergence']['pivot_target_sloc_cap'])
if '__main__' == __name__:
	unittest.main()