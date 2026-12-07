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
# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
_CONV_A = '11111111-1111-4111-8111-111111111111'
_ISSUE_A = 'https://github.com/dmitry-ai/harness/issues/546'
# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
class CrossIssueDesignIsolationTests(unittest.TestCase):
	# @used-by :meth:`CrossIssueDesignIsolationTests.test_03_lite_lease_single_newest_turn_and_handoff()`
	def __seed_turn_and_lease(self, turns_dir: Path, cid: str, tk: str, *, status: str='open', start_step: int=0, updated_at: str='2026-12-05T01:00:00+00:00', enable_lite: bool=True, handoff: Path | None=None) -> None:
		turns_dir.mkdir(parents=True, exist_ok=True)
		st = {'conversation_id': cid, 'key': tk, 'status': status, 'native_start_step': start_step, 'created_at': updated_at, 'updated_at': updated_at}
		if None is not handoff:
			st['handed_off_to'] = {'project_root': str(handoff)}
		(turns_dir / f'{tk}.json').write_text(json.dumps(st), encoding='utf-8')
		if enable_lite:
			LiteOverrideStore.enable(turns_dir, cid, tk, consent={'authorized': True, 'source': 'user_prompt', 'text': 'use lite mode'}, reason='Recovery')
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
if '__main__' == __name__:
	unittest.main()
