# 2026-12-05 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from pathlib import Path
from typing import override
from unittest.mock import patch
import hashlib
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WT_ROOT / 'scripts'))
from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
from Df.Harness.Arch.ReviewStore import ReviewStore
from Df.Harness.Arch.ThrashCircuitState import ThrashCircuitState
from Df.Harness.Gate.ArchThrashGate import ArchThrashGate
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
_CONV_A = '11111111-1111-4111-8111-111111111111'
_CONV_B = '22222222-2222-4222-8222-222222222222'
_ISSUE_A = 'https://github.com/dmitry-ai/harness/issues/546'
_ISSUE_B = 'https://github.com/dmitry-ai/harness/issues/543'
_REV_A = '33333333-3333-4333-8333-333333333331'
_REV_B = '33333333-3333-4333-8333-333333333332'
_REV_C = '33333333-3333-4333-8333-333333333333'
_SPEC = '- **Pattern:** Strategy\n- **Category:** Behavioral\n- **Intent:** Swap.\n- **Participants:** `Engine`\n- **Collaboration:** Calls.\n- **Consequences:** Clean.\n'
# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
class CrossIssueDesignIsolationTests(unittest.TestCase):
	# @used-by :meth:`CrossIssueDesignIsolationTests.__trip_design_scope()`
	# @used-by :meth:`CrossIssueDesignIsolationTests.test_04_half_open_lifecycle_pinning_cached_promotion_and_abort()`
	def __record(self, prep: dict, result: str, rev_id: str) -> dict:
		findings = [] if 'approved' == result else [{'id': 'F-1', 'violation_class': 'pattern_washing', 'severity': 'significant', 'status': 'open', 'target': 'scripts/Df/Harness/Arch/ReviewStore.py', 'description': 'Mismatch.'}]
		verdict = {'schema_version': 1, 'review_mode': 'falsifier', 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'result': result, 'summary': 'Audit.', 'pattern_checks': [{'pattern': 'Strategy', 'category': 'Behavioral', 'outcome': 'grounded' if 'approved' == result else 'pattern_washing', 'participants_verified': 'approved' == result, 'overengineering_risk': 'low', 'evidence': 'Checked.'}], 'findings': findings}
		raw = json.dumps(verdict).encode('utf-8')
		return ReviewStore(self.root, auth_fn=lambda *_a, **_kw: {'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'ok'}).record_review(raw, parent_id=_CONV_A, reviewer_id=rev_id)
	# @used-by :meth:`CrossIssueDesignIsolationTests.test_03_lite_lease_single_newest_turn_and_handoff()`
	# @used-by :meth:`CrossIssueDesignIsolationTests.test_04_half_open_lifecycle_pinning_cached_promotion_and_abort()`
	# @used-by :meth:`CrossIssueDesignIsolationTests.test_05_transcript_bound_and_multi_scope_write_gating()`
	def __seed_turn_and_lease(self, turns_dir: Path, cid: str, tk: str, *, status: str='open', start_step: int=0, updated_at: str='2026-12-05T01:00:00+00:00', enable_lite: bool=True, handoff: Path | None=None) -> None:
		turns_dir.mkdir(parents=True, exist_ok=True)
		st = {'conversation_id': cid, 'key': tk, 'status': status, 'native_start_step': start_step, 'created_at': updated_at, 'updated_at': updated_at}
		if None is not handoff:
			st['handed_off_to'] = {'project_root': str(handoff)}
		(turns_dir / f'{tk}.json').write_text(json.dumps(st), encoding='utf-8')
		if enable_lite:
			LiteOverrideStore.enable(turns_dir, cid, tk, consent={'authorized': True, 'source': 'user_prompt', 'text': 'use lite mode'}, reason='Recovery')
	# @used-by :meth:`CrossIssueDesignIsolationTests.test_04_half_open_lifecycle_pinning_cached_promotion_and_abort()`
	# @used-by :meth:`CrossIssueDesignIsolationTests.test_05_transcript_bound_and_multi_scope_write_gating()`
	def __trip_design_scope(self, issue_url: str) -> tuple[dict, dict]:
		p1 = ReviewStore.prepare_package(self.root, _CONV_A, kind='design', spec_text=_SPEC + 'R1', issue_url=issue_url)
		self.__record(p1, 'needs_changes', _REV_A)
		p2 = ReviewStore.prepare_package(self.root, _CONV_A, kind='design', spec_text=_SPEC + 'R2', issue_url=issue_url)
		self.__record(p2, 'needs_changes', _REV_B)
		return (p1, p2)
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self) -> None:
		self.temp = tempfile.TemporaryDirectory()
		self.addCleanup(self.temp.cleanup)
		self.root = Path(self.temp.name).resolve()
	# @used-by :mod:`unittest`
	def test_01_finding_scope_prefix_worktree_config_and_dotted_target_parsing(self) -> None:
		self.assertTrue(FindingScopeSpecification.target_matches('\ua616/data/worktrees/wt-547/scripts/Df/Harness/Arch/ReviewStore.py', 'scripts/Df/Harness/Arch/ReviewStore.py'))
		self.assertTrue(FindingScopeSpecification.target_matches('_/\ua616/data/worktrees/wt-547/scripts/harness.py', 'scripts/harness.py'))
		self.assertFalse(FindingScopeSpecification.target_matches('scripts/harness.py', 'other/harness.py'))
		self.assertTrue(FindingScopeSpecification.target_matches('harness.py', 'other/harness.py'))
		self.assertFalse(FindingScopeSpecification.target_matches('\ua616/data/scratch/runtime.json', 'runtime.json'))
		self.assertFalse(FindingScopeSpecification.target_matches('.agents/runtime.json', 'runtime.json'))
		self.assertTrue(FindingScopeSpecification.target_matches('\u2c0f/\u227b/\u2655/\u26ef/runtime.json', 'runtime.json'))
		self.assertFalse(FindingScopeSpecification.target_matches('\u2c0f/\u227b/\u2655/\u26ef/runtime.json', 'sub/runtime.json'))
		self.assertTrue(FindingScopeSpecification.target_matches('Df.Harness.Arch.ReviewStore.ReviewStore.prepare_package', 'scripts/Df/Harness/Arch/ReviewStore.py'))
		self.assertTrue(FindingScopeSpecification.target_matches('Df.Harness.Arch.ReviewStore.prepare_package', 'scripts/Df/Harness/Arch/ReviewStore.py'))
		for non_code in ('e.g.', 'github.com', 'State.HALF_OPEN', 'index.html', '1.2.3', 'self.value', 'README.rst'):
			self.assertFalse(FindingScopeSpecification.target_matches(non_code, 'scripts/e.py'))
			self.assertFalse(FindingScopeSpecification.target_matches(non_code, 'scripts/State.py'))
			self.assertFalse(FindingScopeSpecification.target_matches(non_code, 'scripts/github.py'))
	# @used-by :mod:`unittest`
	def test_02_design_finding_isolation_across_null_repo_and_disjoint_worktrees(self) -> None:
		f_mod = {'subject_kind': 'design', 'target': 'scripts/Df/Harness/Arch/DispatchAborter.py', 'target_repo': None, 'issue_url': _ISSUE_A, 'parent_id': _CONV_A}
		f_wt = {'subject_kind': 'design', 'target': '\ua616/data/worktrees/wt-a/scripts/Df/Harness/Arch/DispatchAborter.py', 'target_repo': str(self.root / 'wt-a'), 'issue_url': _ISSUE_A, 'parent_id': _CONV_A}
		f_empty = {'subject_kind': 'design', 'target': '', 'target_repo': None, 'issue_url': _ISSUE_A, 'parent_id': _CONV_A}
		self.assertFalse(FindingScopeSpecification.applies_to_write(f_mod, _CONV_A, 'scripts/Df/Harness/Text/Browser/GuardedCdp.py', True, {}, repo_root=self.root / 'wt-b'))
		self.assertTrue(FindingScopeSpecification.applies_to_write(f_mod, _CONV_A, 'scripts/Df/Harness/Arch/DispatchAborter.py', True, {}, repo_root=self.root / 'wt-b'))
		self.assertFalse(FindingScopeSpecification.applies_to_commit(f_mod, None, ['scripts/Df/Harness/Text/Browser/GuardedCdp.py'], {}, repo_root=self.root / 'wt-b'))
		self.assertTrue(FindingScopeSpecification.applies_to_commit(f_mod, None, ['scripts/Df/Harness/Arch/DispatchAborter.py'], {}, repo_root=self.root / 'wt-b'))
		self.assertFalse(FindingScopeSpecification.applies_to_commit(f_wt, None, ['scripts/Df/Harness/Text/Browser/GuardedCdp.py'], {}, repo_root=self.root / 'wt-b'))
		self.assertTrue(FindingScopeSpecification.applies_to_commit(f_empty, None, ['scripts/Df/Harness/Text/Browser/GuardedCdp.py'], {}, repo_root=self.root / 'wt-b'))
		pkg_null = {'subject_kind': 'design', 'subject_sha256': 'new', 'issue_url': _ISSUE_A, 'target_repo': None}
		self.assertTrue(FindingScopeSpecification.is_superseded_by_rejection(f_wt, pkg_null, _CONV_A, {}))
	# @used-by :mod:`unittest`
	def test_03_lite_lease_single_newest_turn_and_handoff(self) -> None:
		from Df.Harness.lib.lite_lease import dfh_resolve_effective_turns_dir, dfh_resolve_turn_lite_lease, dfh_same_turns_root
		t_launcher = self.root / '\ua616/data/turns'
		target_proj = self.root / 'target-proj'
		t_target = target_proj / '\ua616/data/turns'
		self.__seed_turn_and_lease(t_launcher, _CONV_A, 'tk-old-open', status='open', start_step=1, updated_at='2026-12-05T01:00:00+00:00')
		self.__seed_turn_and_lease(t_launcher, _CONV_A, 'tk-handed', status='handed_off', start_step=5, updated_at='2026-12-05T02:00:00+00:00', enable_lite=False, handoff=target_proj)
		self.__seed_turn_and_lease(t_target, _CONV_A, 'tk-target-open', status='open', start_step=5, updated_at='2026-12-05T02:01:00+00:00')
		eff_dir, latest = dfh_resolve_effective_turns_dir(self.root, _CONV_A)
		self.assertEqual(t_target.resolve(), eff_dir.resolve())
		self.assertEqual('tk-target-open', latest['key'])
		self.assertTrue(dfh_same_turns_root(t_target, self.root, conversation_id=_CONV_A))
		self.assertIsNotNone(dfh_resolve_turn_lite_lease(t_target, _CONV_A, 'tk-target-open', allow_prepared=False, require_on_disk_turn=True))
		self.__seed_turn_and_lease(t_target, _CONV_A, 'tk-target-prep', status='prepared', start_step=9, updated_at='2026-12-05T03:00:00+00:00')
		self.assertIsNone(dfh_resolve_turn_lite_lease(t_target, _CONV_A, 'tk-target-prep', allow_prepared=False, require_on_disk_turn=True))
		self.assertIsNotNone(dfh_resolve_turn_lite_lease(t_target, _CONV_A, 'tk-target-prep', allow_prepared=True, require_on_disk_turn=True))
		self.__seed_turn_and_lease(t_target, _CONV_A, 'tk-conflict', status='conflict', start_step=12, updated_at='2026-12-05T04:00:00+00:00')
		self.assertIsNone(dfh_resolve_turn_lite_lease(t_target, _CONV_A, 'tk-conflict', allow_prepared=True, require_on_disk_turn=True))
		with patch('Df.Harness.lib.lite_lease._load_disk_turn_state', side_effect=AssertionError('must not probe disk for unsafe turn_key')):
			self.assertIsNone(dfh_resolve_turn_lite_lease(t_target, _CONV_A, '../outside', allow_prepared=True, require_on_disk_turn=True))
	# @used-by :mod:`unittest`
	def test_04_half_open_lifecycle_pinning_cached_promotion_and_abort(self) -> None:
		turns_dir = self.root / '\ua616/data/turns'
		_, p2 = self.__trip_design_scope(_ISSUE_A)
		self.__seed_turn_and_lease(turns_dir, _CONV_A, 'tk-1', status='open', start_step=1)
		with self.assertRaisesRegex(ValueError, 'revised'):
			ReviewStore.prepare_package(self.root, _CONV_A, kind='design', spec_text=_SPEC + 'R2', issue_url=_ISSUE_A)
		p3 = ReviewStore.prepare_package(self.root, _CONV_A, kind='design', spec_text=_SPEC + 'R3', issue_url=_ISSUE_A)
		self.assertEqual(ReviewPackageState.FROZEN, p3['package_state'])
		st1 = ReviewStore.inspect_thrash_state(self.root, parent_id=_CONV_A)
		sk = ReviewPackageState.scope_key(_CONV_A, _ISSUE_A, 'design')
		self.assertEqual(ThrashCircuitState.HALF_OPEN, st1['thrash_circuits'][sk]['state'])
		self.assertIn('tk-1', st1['thrash_circuits'][sk]['consumed_lite_turn_keys'])
		self.assertEqual(p3['package_sha256'], ReviewStore.prepare_package(self.root, _CONV_A, kind='design', spec_text=_SPEC + 'R3', issue_url=_ISSUE_A)['package_sha256'])
		with self.assertRaisesRegex(ValueError, 'HALF_OPEN'):
			ReviewStore.prepare_package(self.root, _CONV_A, kind='design', spec_text=_SPEC + 'R3-alt', issue_url=_ISSUE_A)
		self.assertFalse(ReviewStore.mark_package_dispatched(self.root, p2['package'], parent_id=_CONV_A)['allowed'])
		self.assertTrue(ReviewStore.mark_package_dispatched(self.root, p3['package'], parent_id=_CONV_A)['allowed'])
		self.__record(p3, 'approved', _REV_C)
		st2 = ReviewStore.inspect_thrash_state(self.root, parent_id=_CONV_A)
		self.assertEqual(ThrashCircuitState.OPEN, st2['thrash_circuits'][sk]['state'])
		self.assertIn('tk-1', st2['thrash_circuits'][sk]['consumed_lite_turn_keys'])
		self.__trip_design_scope(_ISSUE_B)
		self.__seed_turn_and_lease(turns_dir, _CONV_A, 'tk-cached', status='open', start_step=10)
		p_cache = ReviewStore.prepare_package(self.root, _CONV_A, kind='design', spec_text=_SPEC + 'CacheRec', issue_url=_ISSUE_B)
		sk_b = ReviewPackageState.scope_key(_CONV_A, _ISSUE_B, 'design')
		self.assertEqual(ThrashCircuitState.HALF_OPEN, ReviewStore.inspect_thrash_state(self.root, parent_id=_CONV_A)['thrash_circuits'][sk_b]['state'])
		idx_path = self.root / '\ua616/data/arch-reviews/index.json'
		idx_data = json.loads(idx_path.read_text(encoding='utf-8'))
		idx_data.setdefault('approved_subjects', {})[p_cache['subject_sha256']] = {'kind': 'design', 'review_id': 'ext:1', 'parent_id': _CONV_A}
		idx_path.write_text(json.dumps(idx_data, ensure_ascii=False, indent='\t'), encoding='utf-8')
		p_promoted = ReviewStore.prepare_package(self.root, _CONV_A, kind='design', spec_text=_SPEC + 'CacheRec', issue_url=_ISSUE_B)
		self.assertEqual(ReviewPackageState.CACHED, p_promoted['package_state'])
		st_b = ReviewStore.inspect_thrash_state(self.root, parent_id=_CONV_A)['thrash_circuits'][sk_b]
		self.assertEqual(ThrashCircuitState.OPEN, st_b['state'])
		self.assertIn('tk-cached', st_b['consumed_lite_turn_keys'])
	# @used-by :mod:`unittest`
	def test_05_transcript_bound_and_multi_scope_write_gating(self) -> None:
		turns_dir = self.root / '\ua616/data/turns'
		self.__seed_turn_and_lease(turns_dir, _CONV_A, 'tk-stale-open', status='open', start_step=1, updated_at='2026-12-05T01:00:00+00:00')
		self.__seed_turn_and_lease(turns_dir, _CONV_A, 'tk-cur-prep', status='prepared', start_step=5, updated_at='2026-12-05T02:00:00+00:00')
		self.__trip_design_scope(_ISSUE_A)
		with patch.object(GateEnforcementPolicy, 'resolve_pre_tool_turn_binding', return_value=(turns_dir, _CONV_A, 'tk-cur-prep')):
			cmd = f'python harness.py arch-prepare "{self.root}" --parent {_CONV_A} --kind design --issue {_ISSUE_A}'
			err = ArchThrashGate().check('run_command', {'CommandLine': cmd}, {'conversationId': _CONV_A, 'cwd': str(self.root)})
		self.assertIsNotNone(err)
		self.assertFalse(GateEnforcementPolicy.can_defer_pre_tool_violation('arch_thrash', 'TRIPPED_LOCKED', tool_name='write_file'))
		self.assertFalse(GateEnforcementPolicy.can_defer_pre_tool_violation('arch_thrash', 'HALF_OPEN', tool_name='edit_file'))
		self.assertFalse(GateEnforcementPolicy.can_defer_pre_tool_violation('arch_thrash', 'escape churn', tool_name='run_command'))
		self.assertTrue(GateEnforcementPolicy.can_defer_pre_tool_violation('arch_thrash', 'escape churn', tool_name='edit_file'))
		self.assertTrue(GateEnforcementPolicy.can_defer_pre_tool_violation('code_size', 'too large', tool_name='write_file'))
		idx = {'packages': {'s1': {'parent_id': _CONV_A, 'issue_url': _ISSUE_A, 'subject_kind': 'code_diff', 'module_hashes': {'scripts/a.py': 'h1'}}, 's2': {'parent_id': _CONV_A, 'issue_url': _ISSUE_B, 'subject_kind': 'code_diff', 'module_hashes': {'scripts/a.py': 'h2'}}}, 'thrash_circuits': {ReviewPackageState.scope_key(_CONV_A, _ISSUE_A, 'code_diff'): {'state': ThrashCircuitState.TRIPPED_LOCKED, 'consumed_lite_turn_keys': []}, ReviewPackageState.scope_key(_CONV_A, _ISSUE_B, 'code_diff'): {'state': ThrashCircuitState.HALF_OPEN, 'recovery_package_sha256': 's2'}}}
		self.assertIsNotNone(ThrashCircuitState.tripped_write_message(idx, _CONV_A, 'scripts/a.py', project_root=self.root, bound_lite_turn_key='tk-open'))
	# @used-by :mod:`unittest`
	def test_06_half_open_abort_and_pretool_registry_deferral_plumbing(self) -> None:
		sk = ReviewPackageState.scope_key(_CONV_A, _ISSUE_A, 'design')
		idx = {'thrash_circuits': {sk: {'state': ThrashCircuitState.HALF_OPEN, 'consecutive_rejections': 0, 'consecutive_aborts': 0, 'consumed_lite_turn_keys': ['tk-1'], 'recovery_package_sha256': 'p1', 'recovery_turn_key': 'tk-1'}}}
		after = ThrashCircuitState.record_abort(idx, sk, reviewer_id=_REV_A, package_sha256='p1')
		self.assertEqual(ThrashCircuitState.TRIPPED_LOCKED, after['state'])
		self.assertEqual('half_open_recovery_aborted', after['tripped_reason'])
		self.assertEqual(['tk-1'], after['consumed_lite_turn_keys'])
		self.assertNotIn('recovery_package_sha256', after)
		idx_rej = {'thrash_circuits': {sk: {'state': ThrashCircuitState.HALF_OPEN, 'consecutive_rejections': 0, 'consecutive_aborts': 3, 'consumed_lite_turn_keys': ['tk-1'], 'recovery_package_sha256': 'p1', 'recovery_turn_key': 'tk-1'}}}
		after_rej = ThrashCircuitState.record_verdict(idx_rej, sk, 'needs_changes', review_id='r1', package_sha256='p1')
		self.assertEqual(ThrashCircuitState.TRIPPED_LOCKED, after_rej['state'])
		self.assertEqual(['tk-1'], after_rej['consumed_lite_turn_keys'])
		fake_gate = {'name': 'ARCH-THRASH-GATE', 'priority': 135, 'check': lambda *_a: 'ARCH-THRASH-GATE: ThrashCircuitState == TRIPPED_LOCKED', 'module': 'agent_tools.gates.arch_thrash', 'tools': frozenset({'write_file'})}
		with patch.object(PreToolRegistry, 'discover', return_value=[fake_gate]), patch.object(GateEnforcementPolicy, 'resolve_pre_tool_lease', return_value=(self.root, _CONV_A, 'tk-1', {'status': 'active'})):
			res = PreToolRegistry().run('write_file', {}, {'conversationId': _CONV_A}, record_stall=False)
		self.assertEqual('deny', res['decision'])
if '__main__' == __name__:
	unittest.main()
