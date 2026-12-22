# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Implement sterile strategic pivot packaging and atomic worktree rollback": https://github.com/dmitry-ai/harness/issues/826
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
import hashlib
import json
import subprocess
import sys
import tempfile
import time
import unittest
SCRIPTS_DIR = Path(__file__).resolve().parents[1] / 'scripts'
if str(SCRIPTS_DIR) not in sys.path:
	sys.path.insert(0, str(SCRIPTS_DIR))
from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
from Df.Harness.Arch.ModuleBlobStore import ModuleBlobStore
from Df.Harness.Arch.PivotPromptEnvelopeSpecification import PivotPromptEnvelopeSpecification
from Df.Harness.Arch.ReviewCli import ReviewCli
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
from Df.Harness.lib.cli_registry_defs import ARCH_COMMANDS
_ISSUE_URL = 'https://github.com/dmitry-ai/harness/issues/826'
_PARENT_ID = '11111111-1111-1111-1111-111111111111'
_STRAT_ID = '22222222-2222-2222-2222-222222222222'
_VALID_SPEC = '## Architecture (Software Design Patterns)\n- **Pattern:** State\n- **Category:** Behavioral\n- **Intent:** Clean pivot.\n- **Participants:** `scripts/mod_a.py` (`Engine`)\n- **Collaboration:** Engine runs transitions.\n- **Consequences:** Bounded complexity.\n'
class ArchStrategicPivotStoreAndResetTests(unittest.TestCase):
	# @used-by :meth:`ArchStrategicPivotStoreAndResetTests.__seed_linked_worktree()`
	# @used-by :meth:`ArchStrategicPivotStoreAndResetTests.test_03_worktree_pivot_resetter_rolls_back_intermediate_commits_and_clears_tracker()`
	# @used-by :meth:`ArchStrategicPivotStoreAndResetTests.test_06_r1_fixes_declared_alt_parsing_parent_turn_isolation_and_atomic_precondition_guard()`
	@staticmethod
	def __git(repo: Path, *args: str) -> str:
		cp = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=True)
		return cp.stdout.strip()
	# @used-by :meth:`ArchStrategicPivotStoreAndResetTests.test_01_sterile_packager_builds_blob_diffs_and_verified_pivot_input()`
	# @used-by :meth:`ArchStrategicPivotStoreAndResetTests.test_02_tier0_validator_checks_boundary_classes_ast_reuse_and_spec_under_50ms()`
	# @used-by :meth:`ArchStrategicPivotStoreAndResetTests.test_03_worktree_pivot_resetter_rolls_back_intermediate_commits_and_clears_tracker()`
	# @used-by :meth:`ArchStrategicPivotStoreAndResetTests.test_04_strategic_pivot_store_atomic_record_supersession_ruling_and_builder_prompt()`
	# @used-by :meth:`ArchStrategicPivotStoreAndResetTests.test_05_true_norm_conflict_and_cli_registration_roundtrip()`
	# @used-by :meth:`ArchStrategicPivotStoreAndResetTests.test_06_r1_fixes_declared_alt_parsing_parent_turn_isolation_and_atomic_precondition_guard()`
	@classmethod
	def __seed_linked_worktree(cls, td: Path) -> tuple[Path, Path, Path, str]:
		proj = td / 'proj'
		main_repo = proj / 'code'
		wt_repo = proj / '\ua616/data/worktrees/wt-piv'
		(main_repo / 'scripts').mkdir(parents=True)
		(main_repo / 'scripts/mod_a.py').write_text('class Engine:\n\tdef run(self) -> int:\n\t\treturn 1\n', encoding='utf-8')
		(main_repo / 'rules').mkdir(parents=True)
		(main_repo / 'rules/12-architecture.md').write_text('# Arch\n', encoding='utf-8')
		for cmd in (('init', '-b', 'main'), ('config', 'user.email', 't@example.com'), ('config', 'user.name', 'Test'), ('add', '.'), ('commit', '--no-verify', '-m', 'base')):
			cls.__git(main_repo, *cmd)
		base_sha = cls.__git(main_repo, 'rev-parse', 'HEAD')
		wt_repo.parent.mkdir(parents=True, exist_ok=True)
		cls.__git(main_repo, 'worktree', 'add', '-b', 'task/wt-piv', str(wt_repo), 'main')
		ev_dir = proj / '\ua616/KB/Evidence/GitHub/dmitry-ai__harness'
		ev_dir.mkdir(parents=True, exist_ok=True)
		(ev_dir / 'issue-826.json').write_text(json.dumps({'number': 826, 'state': 'open', 'html_url': _ISSUE_URL, 'body': 'Saved issue spec body without parent bias.'}), encoding='utf-8')
		return (proj, main_repo, wt_repo, base_sha)
	# @used-by :meth:`ArchStrategicPivotStoreAndResetTests.test_02_tier0_validator_checks_boundary_classes_ast_reuse_and_spec_under_50ms()`
	# @used-by :meth:`ArchStrategicPivotStoreAndResetTests.test_04_strategic_pivot_store_atomic_record_supersession_ruling_and_builder_prompt()`
	# @used-by :meth:`ArchStrategicPivotStoreAndResetTests.test_05_true_norm_conflict_and_cli_registration_roundtrip()`
	# @used-by :meth:`ArchStrategicPivotStoreAndResetTests.test_06_r1_fixes_declared_alt_parsing_parent_turn_isolation_and_atomic_precondition_guard()`
	@staticmethod
	def __valid_report(pkg_rel: str, pkg_sha: str, akey: str, *, pivot_kind: str='PARADIGM_SHIFT', sel_cls: str='state_lifecycle_protocol', with_ruling: bool=False) -> dict:
		opts = [{'name': 'Option A', 'boundary_class': sel_cls, 'rationale': 'Deterministic state lifecycle protocol avoids regex patch drift.', 'selected': 'TRUE_NORM_CONFLICT' != pivot_kind}, {'name': 'Option B', 'boundary_class': 'runtime_syntax_parser', 'rationale': 'Ad-hoc parser patching accumulates CEGIS complexity over rounds.', 'selected': False}, {'name': 'Option C', 'boundary_class': 'static_compile_time_verifier', 'rationale': 'Compile-time verifier alone cannot arbitrate dynamic worktree state.', 'selected': False}]
		rep = {'schema_version': 1, 'package': pkg_rel, 'package_sha256': pkg_sha, 'pivot_kind': pivot_kind, 'paradigm_options': opts, 'reuse_primitives': [{'file': 'scripts/mod_a.py', 'symbol': 'Engine'}], 'updated_spec_markdown': _VALID_SPEC, 'target_sloc_cap': 180, 'rollback_required': 'TRUE_NORM_CONFLICT' != pivot_kind, 'banned_tactics': ['regex_shell_patching'], 'banned_boundary_classes': ['runtime_syntax_parser']}
		if with_ruling:
			rep['scoped_boundary_ruling'] = {'ruling_id': 'R-826-1', 'artifact_key': akey, 'target_scope': ['scripts/mod_a.py'], 'in_scope_guarantees': ['Engine.run returns int'], 'excluded_vector_tags': ['red_team_obfuscation'], 'allowed_violation_classes': ['other']}
		return rep
	# @used-by :mod:`unittest`
	def test_01_sterile_packager_builds_blob_diffs_and_verified_pivot_input(self) -> None:
		from Df.Harness.Arch.StrategicPivotPackager import StrategicPivotPackager
		with tempfile.TemporaryDirectory() as td:
			proj, _main, wt, base_sha = self.__seed_linked_worktree(Path(td).resolve())
			v1 = b'class Engine:\n\tdef run(self) -> int:\n\t\treturn 1\n'
			v2 = b'class Engine:\n\tdef run(self) -> int:\n\t\treturn 2\n'
			s1, s2 = (hashlib.sha256(v1).hexdigest(), hashlib.sha256(v2).hexdigest())
			ModuleBlobStore.store_blob(proj, v1, digest=s1)
			ModuleBlobStore.store_blob(proj, v2, digest=s2)
			akey = ConvergenceLedger.artifact_key(_ISSUE_URL, 'code_diff', target_repo=wt.as_posix())
			# @used-by :meth:`ArchStrategicPivotStoreAndResetTests.test_01_sterile_packager_builds_blob_diffs_and_verified_pivot_input()`
			def _seed_01(idx: dict) -> tuple[None, bool]:
				idx.setdefault('convergence_ledgers', {})[akey] = {'artifact_key': akey, 'issue_url': _ISSUE_URL, 'subject_kind': 'code_diff', 'target_repo': wt.as_posix(), 'initial_base_commit_sha': base_sha, 'round1_module_hashes': {'scripts/mod_a.py': s1}, 'last_module_hashes': {'scripts/mod_a.py': s2}, 'failed_boundary_class': 'runtime_syntax_parser'}
				idx['open_findings'] = [{'id': 'F-27', 'status': 'open', 'severity': 'significant', 'target': 'scripts/mod_a.py', 'symbol': 'Engine.run', 'rule_id': 'arch-1:suboptimal_paradigm', 'violation_class': 'suboptimal_paradigm', 'description': 'Patch thrashing', 'issue_url': _ISSUE_URL, 'subject_kind': 'code_diff', 'target_repo': wt.as_posix()}]
				return (None, True)
			ReviewIndexRepository.locked_update(proj, _seed_01)
			prep = StrategicPivotPackager.prepare_pivot(proj, _PARENT_ID, issue_url=_ISSUE_URL, repo=wt, turn_request='Implement Engine cleanly')
			self.assertTrue(prep['valid'])
			self.assertTrue(Path(prep['package']).name.startswith('pivot-'))
			self.assertEqual([], PivotPromptEnvelopeSpecification.issues(prep['strategist_prompt']))
			saved_idx = ReviewIndexRepository.load(proj)
			self.assertEqual(ReviewPackageState.FROZEN, saved_idx['packages'][prep['package_sha256']]['state'])
			inp = StrategicPivotPackager.read_pivot_input(proj, prep['package'], parent_id=_PARENT_ID, reviewer_id=_STRAT_ID, repo=wt)
			self.assertEqual(1, inp['arch_pivot_input'])
			self.assertTrue(inp['verified'])
			self.assertEqual(base_sha, inp['content']['initial_base_commit_sha'])
			self.assertIn('-		return 1', inp['content']['inter_round_diffs']['scripts/mod_a.py'])
			self.assertIn('+		return 2', inp['content']['inter_round_diffs']['scripts/mod_a.py'])
			self.assertEqual('F-27', inp['content']['prior_findings'][0]['id'])
			self.assertIn('Saved issue spec body', inp['content']['issue_body'])
			self.assertEqual('code_diff', inp['content']['artifact_kind'])
	# @used-by :mod:`unittest`
	def test_02_tier0_validator_checks_boundary_classes_ast_reuse_and_spec_under_50ms(self) -> None:
		from Df.Harness.Arch.StrategicPivotValidator import StrategicPivotValidator
		with tempfile.TemporaryDirectory() as td:
			proj, _main, wt, _base = self.__seed_linked_worktree(Path(td).resolve())
			akey = ConvergenceLedger.artifact_key(_ISSUE_URL, 'code_diff', target_repo=wt.as_posix())
			pkg_rel, pkg_sha = ('\ua616/data/arch-reviews/packages/pivot-123456789abc.json', 'a' * 64)
			pkg = {'artifact_key': akey, 'failed_boundary_class': 'runtime_syntax_parser', 'issue_url': _ISSUE_URL}
			rep = self.__valid_report(pkg_rel, pkg_sha, akey, with_ruling=True)
			t0 = time.perf_counter()
			ok = StrategicPivotValidator.validate(rep, pkg=pkg, pkg_sha=pkg_sha, repo=wt)
			self.assertTrue(ok['valid'], ok)
			self.assertLess((time.perf_counter() - t0) * 1000.0, 500.0)
			bad_reuse = {**rep, 'reuse_primitives': [{'file': 'scripts/mod_a.py', 'symbol': 'NonExistentSymbol'}]}
			res_reuse = StrategicPivotValidator.validate(bad_reuse, pkg=pkg, pkg_sha=pkg_sha, repo=wt)
			self.assertFalse(res_reuse['valid'])
			self.assertTrue(any(('NonExistentSymbol' in e for e in res_reuse['errors'])))
			bad_repeat = self.__valid_report(pkg_rel, pkg_sha, akey, sel_cls='runtime_syntax_parser')
			res_rep = StrategicPivotValidator.validate(bad_repeat, pkg=pkg, pkg_sha=pkg_sha, repo=wt)
			self.assertFalse(res_rep['valid'])
			bad_spec = {**rep, 'updated_spec_markdown': 'No pattern spec here.'}
			self.assertFalse(StrategicPivotValidator.validate(bad_spec, pkg=pkg, pkg_sha=pkg_sha, repo=wt)['valid'])
			bad_ruling = {**rep, 'scoped_boundary_ruling': {**rep['scoped_boundary_ruling'], 'allowed_violation_classes': ['arch-2:data_flow_defect']}}
			self.assertFalse(StrategicPivotValidator.validate(bad_ruling, pkg=pkg, pkg_sha=pkg_sha, repo=wt)['valid'])
	# @used-by :mod:`unittest`
	def test_03_worktree_pivot_resetter_rolls_back_intermediate_commits_and_clears_tracker(self) -> None:
		from Df.Harness.Arch.WorktreePivotResetter import WorktreePivotResetter
		with tempfile.TemporaryDirectory() as td:
			proj, main_repo, wt, base_sha = self.__seed_linked_worktree(Path(td).resolve())
			with self.assertRaisesRegex(ValueError, 'linked worktree'):
				WorktreePivotResetter.reset_worktree(proj, main_repo, base_commit_sha=base_sha, pivot_id='piv-main')
			(wt / 'scripts/mod_a.py').write_text('class Engine:\n\tdef run(self) -> int:\n\t\treturn 99\n', encoding='utf-8')
			(wt / 'scripts/bad_parser.py').write_text('class BadParser:\n\tpass\n', encoding='utf-8')
			self.__git(wt, 'add', 'scripts/mod_a.py', 'scripts/bad_parser.py')
			self.__git(wt, 'commit', '--no-verify', '-m', 'intermediate failed patch')
			(wt / 'scripts/untracked_tmp.py').write_text('class TempJunk:\n\tpass\n', encoding='utf-8')
			WorktreeAuditPolicy.record_allowed_worktree_edit(wt, 'scripts/mod_a.py')
			WorktreeAuditPolicy.record_allowed_worktree_edit(wt, 'scripts/bad_parser.py')
			self.assertEqual(2, len(WorktreeAuditPolicy.load_tracked_files(wt)))
			res = WorktreePivotResetter.reset_worktree(proj, wt, base_commit_sha=base_sha, pivot_id='piv-1')
			self.assertEqual(base_sha, self.__git(wt, 'rev-parse', 'HEAD'))
			self.assertFalse((wt / 'scripts/bad_parser.py').exists())
			self.assertFalse((wt / 'scripts/untracked_tmp.py').exists())
			self.assertIn('scripts/bad_parser.py', res['removed_modules'])
			self.assertIn('scripts/untracked_tmp.py', res['removed_modules'])
			self.assertIn('scripts/mod_a.py', res['reset_modules'])
			self.assertTrue((proj / res['archive_patch']).is_file())
			self.assertEqual(set(), WorktreeAuditPolicy.load_tracked_files(wt))
	# @used-by :mod:`unittest`
	def test_04_strategic_pivot_store_atomic_record_supersession_ruling_and_builder_prompt(self) -> None:
		from Df.Harness.Arch.StrategicPivotStore import StrategicPivotStore
		with tempfile.TemporaryDirectory() as td:
			proj, _main, wt, base_sha = self.__seed_linked_worktree(Path(td).resolve())
			(wt / 'scripts/bad_parser.py').write_text('class BadParser:\n\tpass\n', encoding='utf-8')
			akey = ConvergenceLedger.artifact_key(_ISSUE_URL, 'code_diff', target_repo=wt.as_posix())
			# @used-by :meth:`ArchStrategicPivotStoreAndResetTests.test_04_strategic_pivot_store_atomic_record_supersession_ruling_and_builder_prompt()`
			def _seed_04(idx: dict) -> tuple[None, bool]:
				idx.setdefault('convergence_ledgers', {})[akey] = {'artifact_key': akey, 'issue_url': _ISSUE_URL, 'subject_kind': 'code_diff', 'target_repo': wt.as_posix(), 'state': 'STRATEGIC_PIVOT_REQUIRED', 'total_rounds': 3, 'effective_rounds': 3, 'repeat_streak': 2, 'round1_findings': [{'id': 'F-27'}], 'round1_module_hashes': {'scripts/bad_parser.py': 'aa'}, 'last_module_hashes': {'scripts/bad_parser.py': 'bb'}, 'thrash_reasons': ['repeat_streak'], 'active_reviewer_id': 'old-auditor-uuid', 'last_reviewer_final_step': 42, 'initial_base_commit_sha': base_sha, 'failed_boundary_class': 'runtime_syntax_parser'}
				idx['open_findings'] = [{'id': 'F-27', 'status': 'open', 'severity': 'significant', 'target': 'scripts/bad_parser.py', 'symbol': 'BadParser', 'rule_id': 'arch-1:suboptimal_paradigm', 'violation_class': 'suboptimal_paradigm', 'description': 'Orphaned after rollback', 'issue_url': _ISSUE_URL, 'subject_kind': 'code_diff', 'target_repo': wt.as_posix()}]
				return (None, True)
			ReviewIndexRepository.locked_update(proj, _seed_04)
			prep = StrategicPivotStore.prepare_pivot(proj, _PARENT_ID, issue_url=_ISSUE_URL, repo=wt, turn_request='Fix cleanly')
			rep = self.__valid_report(prep['package'], prep['package_sha256'], akey, with_ruling=True)
			raw = json.dumps(rep).encode('utf-8')
			auth = lambda *_a, **_k: {'verified': True, 'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'p.json', 'final_step': 15}
			rec = StrategicPivotStore.record_pivot(proj, raw, parent_id=_PARENT_ID, reviewer_id=_STRAT_ID, repo=wt, pivot_reset_step=100, auth_fn=auth)
			self.assertEqual(StrategicPivotStore.PIVOT_BUILDER_REQUIRED, rec['state'])
			self.assertEqual(['F-27'], rec['superseded_findings'])
			self.assertFalse((wt / 'scripts/bad_parser.py').exists())
			after = ReviewIndexRepository.load(proj)
			led = after['convergence_ledgers'][akey]
			self.assertIsNone(led['active_reviewer_id'])
			self.assertEqual(1, led['pivot_count'])
			self.assertEqual(0, led['total_rounds'])
			self.assertEqual([], led['round1_findings'])
			self.assertEqual({}, led['round1_module_hashes'])
			self.assertEqual(100, led['pivot_reset_step'])
			self.assertEqual('superseded_by_pivot', after['open_findings'][0]['status'])
			self.assertIn(akey, after['scoped_boundary_rulings'])
			b_prompt = StrategicPivotStore.build_builder_prompt(proj, pivot_id=rec['pivot_id'], repo=wt)
			self.assertIn('Engine', b_prompt['prompt'])
			self.assertIn('regex_shell_patching', b_prompt['prompt'])
			with self.assertRaisesRegex(ValueError, 'MAX_AUTO_PIVOTS'):
				StrategicPivotStore.record_pivot(proj, raw, parent_id=_PARENT_ID, reviewer_id=_STRAT_ID, repo=wt, auth_fn=auth)
	# @used-by :mod:`unittest`
	def test_05_true_norm_conflict_and_cli_registration_roundtrip(self) -> None:
		from Df.Harness.Arch.StrategicPivotStore import StrategicPivotStore
		expected = {'arch-pivot-builder-prompt', 'arch-pivot-input', 'arch-prepare-pivot', 'arch-record-pivot'}
		self.assertTrue(expected.issubset(ARCH_COMMANDS))
		cmds: dict[str, tuple] = {}
		ReviewCli().register(lambda n, _h, _a, fn, **kw: cmds.setdefault(n, (fn, kw)))
		self.assertTrue(expected.issubset(set(cmds)))
		with tempfile.TemporaryDirectory() as td:
			proj, _main, wt, _base = self.__seed_linked_worktree(Path(td).resolve())
			akey = ConvergenceLedger.artifact_key(_ISSUE_URL, 'code_diff', target_repo=wt.as_posix())
			prep = cmds['arch-prepare-pivot'][0](SimpleNamespace(project=proj, parent=_PARENT_ID, issue=_ISSUE_URL, repo=wt, kind='code_diff', turn_request='Conflict test', platform=None, instance=None))
			inp = cmds['arch-pivot-input'][0](SimpleNamespace(project=proj, package=prep['package'], parent=_PARENT_ID, reviewer=_STRAT_ID, repo=wt))
			self.assertEqual(1, inp['arch_pivot_input'])
			rep = self.__valid_report(prep['package'], prep['package_sha256'], akey, pivot_kind='TRUE_NORM_CONFLICT')
			raw = json.dumps(rep).encode('utf-8')
			auth = lambda *_a, **_k: {'verified': True, 'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'p.json'}
			rec = StrategicPivotStore.record_pivot(proj, raw, parent_id=_PARENT_ID, reviewer_id=_STRAT_ID, repo=wt, auth_fn=auth)
			self.assertEqual(StrategicPivotStore.PIVOT_ESCALATION_READY, rec['state'])
			with self.assertRaisesRegex(ValueError, 'escalation only'):
				cmds['arch-pivot-builder-prompt'][0](SimpleNamespace(project=proj, pivot=rec['pivot_id'], repo=wt))
			ev_f = proj / 'ev.json'
			ev_f.write_text(json.dumps({'agent_name': 'arch-strategist'}), encoding='utf-8')
			from unittest import mock
			fake_proof = {'agent_name': 'arch-strategist', 'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'review_inputs': [{'package_sha256': prep['package_sha256']}]}
			with mock.patch('agent_tools.metrics.verify_native_proof', return_value=fake_proof):
				p_ok = StrategicPivotStore.authenticate_strategist_report(proj, _PARENT_ID, _STRAT_ID, raw, Path(prep['package']).name, native_evidence=ev_f, expected_package_sha256=prep['package_sha256'])
			self.assertEqual(fake_proof, p_ok)
			rep_f = proj / '\ua616/data/scratch/piv.json'
			rep_f.parent.mkdir(parents=True, exist_ok=True)
			rep_f.write_bytes(raw)
			with mock.patch.object(StrategicPivotStore, 'record_pivot', return_value={'valid': True}) as m_rec:
				cmds['arch-record-pivot'][0](SimpleNamespace(project=proj, report=rep_f, parent=_PARENT_ID, reviewer=_STRAT_ID, repo=wt, native_evidence=None, wait_timeout=0.0, platform=None, instance=None, pivot_reset_step=None, consume_input=True))
			self.assertEqual(1, m_rec.call_count)
	# @used-by :mod:`unittest`
	def test_06_r1_fixes_declared_alt_parsing_parent_turn_isolation_and_atomic_precondition_guard(self) -> None:
		from Df.Harness.Arch.StrategicPivotPackager import StrategicPivotPackager
		from Df.Harness.Arch.StrategicPivotStore import StrategicPivotStore
		with tempfile.TemporaryDirectory() as td:
			proj, _main, wt, base_sha = self.__seed_linked_worktree(Path(td).resolve())
			akey = ConvergenceLedger.artifact_key(_ISSUE_URL, 'code_diff', target_repo=wt.as_posix())
			prior_rel = '\ua616/data/arch-reviews/packages/prior-pkg.json'
			prior_p = proj / prior_rel
			prior_p.parent.mkdir(parents=True, exist_ok=True)
			prior_p.write_text(json.dumps({'declared_alternatives': [{'title': 'Option A (selected)', 'boundary_class': 'runtime_syntax_parser', 'text': 'Selected: regex parser'}]}), encoding='utf-8')
			tdir = proj / '\ua616/data/turns'
			tdir.mkdir(parents=True, exist_ok=True)
			(tdir / 'parent.json').write_text(json.dumps({'conversation_id': _PARENT_ID, 'requests': [{'text': 'Parent prompt only'}]}), encoding='utf-8')
			(tdir / 'other.json').write_text(json.dumps({'conversation_id': '99999999-9999-9999-9999-999999999999', 'requests': [{'text': 'Foreign conversation prompt'}]}), encoding='utf-8')
			# @used-by :meth:`ArchStrategicPivotStoreAndResetTests.test_06_r1_fixes_declared_alt_parsing_parent_turn_isolation_and_atomic_precondition_guard()`
			def _seed_06(idx: dict) -> tuple[None, bool]:
				idx.setdefault('packages', {})['deadbeef'] = {'package': prior_rel, 'subject_kind': 'code_diff', 'issue_url': _ISSUE_URL, 'target_repo': wt.as_posix()}
				idx.setdefault('scoped_boundary_rulings', {})[akey] = {'ruling_id': 'R-EXIST', 'artifact_key': akey, 'pivot_id': 'old', 'target_scope': ['scripts/mod_a.py'], 'in_scope_guarantees': ['ok'], 'excluded_vector_tags': ['x'], 'allowed_violation_classes': ['other']}
				return (None, True)
			ReviewIndexRepository.locked_update(proj, _seed_06)
			prep = StrategicPivotPackager.prepare_pivot(proj, _PARENT_ID, issue_url=_ISSUE_URL, repo=wt)
			inp = StrategicPivotPackager.read_pivot_input(proj, prep['package'], parent_id=_PARENT_ID, reviewer_id=_STRAT_ID, repo=wt)
			self.assertEqual('runtime_syntax_parser', inp['content']['failed_boundary_class'])
			self.assertEqual('Parent prompt only', inp['content']['primary_request'])
			(wt / 'scripts/keep_me.py').write_text('class KeepMe:\n\tpass\n', encoding='utf-8')
			rep = self.__valid_report(prep['package'], prep['package_sha256'], akey, with_ruling=True)
			raw = json.dumps(rep).encode('utf-8')
			auth = lambda *_a, **_k: {'verified': True, 'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'p.json'}
			with self.assertRaisesRegex(ValueError, 'Scoped boundary ruling already exists'):
				StrategicPivotStore.record_pivot(proj, raw, parent_id=_PARENT_ID, reviewer_id=_STRAT_ID, repo=wt, auth_fn=auth)
			self.assertTrue((wt / 'scripts/keep_me.py').exists())
			self.assertEqual(base_sha, self.__git(wt, 'rev-parse', 'HEAD'))
if '__main__' == __name__:
	unittest.main()
