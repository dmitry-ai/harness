# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Implement M-92 compact review input projection and ModuleBlobStore": https://github.com/dmitry-ai/harness/issues/815
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
_WT = Path(__file__).resolve().parents[1]
_SCRIPTS = _WT / 'scripts'
if str(_SCRIPTS) not in sys.path:
	sys.path.insert(0, str(_SCRIPTS))
_CONV_A = 'aaaaaaaa-1111-4111-8111-111111111111'
_ISSUE = 'https://github.com/dmitry-ai/harness/issues/815'
_REV_PFX = 'eeeeeeee-5555-4555-8555-5555555555'
# @used-by :func:`_seed_repo()`
def _git(repo: Path, *args: str) -> None:
	subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True, timeout=30)
# @used-by :meth:`ArchM92Wt1ProjectorAndBlobsTests.test_01_module_blob_store_roundtrip_and_gc_on_retired_repo()`
# @used-by :meth:`ArchM92Wt1ProjectorAndBlobsTests.test_02_review_input_projector_r1_compaction_and_r2_code_diff()`
# @used-by :meth:`ArchM92Wt1ProjectorAndBlobsTests.test_03_strict_code_diff_files_parity_and_per_finding_remediation()`
# @used-by :meth:`ArchM92Wt1ProjectorAndBlobsTests.test_04_convergence_ledger_post_approval_delta_verify()`
def _seed_repo(repo: Path, files: dict[str, str]) -> Path:
	for rel, content in files.items():
		p = repo / rel
		p.parent.mkdir(parents=True, exist_ok=True)
		p.write_text(content, encoding='utf-8', newline='\n')
	for args in (('init', '-b', 'main'), ('config', 'user.email', 't@example.com'), ('config', 'user.name', 'Test'), ('add', '.'), ('commit', '--no-verify', '-m', 'init')):
		_git(repo, *args)
	return repo
# @used-by :meth:`ArchM92Wt1ProjectorAndBlobsTests.test_01_module_blob_store_roundtrip_and_gc_on_retired_repo()`
# @used-by :meth:`ArchM92Wt1ProjectorAndBlobsTests.test_02_review_input_projector_r1_compaction_and_r2_code_diff()`
# @used-by :meth:`ArchM92Wt1ProjectorAndBlobsTests.test_03_strict_code_diff_files_parity_and_per_finding_remediation()`
# @used-by :meth:`ArchM92Wt1ProjectorAndBlobsTests.test_04_convergence_ledger_post_approval_delta_verify()`
def _spec(note: str, paths: tuple[str, ...]) -> str:
	parts = ', '.join((f'`{p}`' for p in paths))
	return f'- **Pattern:** Memento  \n- **Category:** Behavioral  \n- **Intent:** {note}  \n- **Participants:** {parts}  \n- **Collaboration:** Isolated participants for {note}.  \n- **Consequences:** Bounded audit ({note}).  \n'
# @used-by :meth:`ArchM92Wt1ProjectorAndBlobsTests.test_01_module_blob_store_roundtrip_and_gc_on_retired_repo()`
# @used-by :meth:`ArchM92Wt1ProjectorAndBlobsTests.test_02_review_input_projector_r1_compaction_and_r2_code_diff()`
# @used-by :meth:`ArchM92Wt1ProjectorAndBlobsTests.test_03_strict_code_diff_files_parity_and_per_finding_remediation()`
# @used-by :meth:`ArchM92Wt1ProjectorAndBlobsTests.test_04_convergence_ledger_post_approval_delta_verify()`
def _record(root: Path, prep: dict, idx: int, *, result: str='needs_changes', findings: list[dict] | None=None) -> dict:
	from Df.Harness.Arch.ReviewStore import ReviewStore
	check = {'pattern': 'Memento', 'category': 'Behavioral', 'participants_verified': True, 'overengineering_risk': 'low', 'outcome': 'grounded', 'evidence': 'Checked.'}
	verdict = {'schema_version': 1, 'review_mode': 'falsifier', 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'result': result, 'summary': f'R{idx}.', 'pattern_checks': [check], 'findings': [] if 'approved' == result else (findings or [])}
	raw = json.dumps(verdict).encode('utf-8')
	return ReviewStore(root, auth_fn=lambda *_a, **_kw: {'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'ok'}).record_review(raw, parent_id=_CONV_A, reviewer_id=f'{_REV_PFX}{idx:02d}')
# @used-by :meth:`ArchM92Wt1ProjectorAndBlobsTests.test_03_strict_code_diff_files_parity_and_per_finding_remediation()`
def _prep_args(proj: Path, spec_f: Path, repo: Path, files: list[str], rem: list[str]) -> SimpleNamespace:
	return SimpleNamespace(project=proj, parent=_CONV_A, kind='code_diff', response_file=None, spec_file=spec_f, repo=repo, file=files, issue=_ISSUE, remediation_log=None, remediation=rem, consume_input=False)
class ArchM92Wt1ProjectorAndBlobsTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_module_blob_store_roundtrip_and_gc_on_retired_repo(self) -> None:
		from Df.Harness.Arch.ModuleBlobStore import ModuleBlobStore
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			repo_a = _seed_repo(base / 'wt_a', {'scripts/mod_a.py': 'class ModA:\n\tv = 1\n'})
			repo_b = _seed_repo(base / 'wt_b', {'scripts/mod_b.py': 'class ModB:\n\tv = 2\n'})
			(repo_a / 'scripts/mod_a.py').write_text('class ModA:\n\tv = 10\n', encoding='utf-8', newline='\n')
			(repo_b / 'scripts/mod_b.py').write_text('class ModB:\n\tv = 20\n', encoding='utf-8', newline='\n')
			p_a = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec('a', ('scripts/mod_a.py',)), repo=repo_a, files=['scripts/mod_a.py'], issue_url=_ISSUE)
			p_b = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec('b', ('scripts/mod_b.py',)), repo=repo_b, files=['scripts/mod_b.py'], issue_url=_ISSUE)
			sha_a, sha_b = (p_a['module_hashes']['scripts/mod_a.py'], p_b['module_hashes']['scripts/mod_b.py'])
			self.assertEqual('class ModA:\n\tv = 10\n', ModuleBlobStore.read_blob_text(proj, sha_a))
			self.assertEqual('class ModB:\n\tv = 20\n', ModuleBlobStore.read_blob_text(proj, sha_b))
			self.assertIsNone(ModuleBlobStore.read_blob_text(proj, '../bad'))
			self.assertTrue(ModuleBlobStore.store_blob(proj, b'orphan content').is_file())
			_record(proj, p_a, 1, result='approved')
			self.assertGreaterEqual(ModuleBlobStore.gc_unreferenced(proj, retired_repos=(repo_a.as_posix(),)), 2)
			self.assertIsNone(ModuleBlobStore.read_blob_text(proj, sha_a))
			self.assertEqual('class ModB:\n\tv = 20\n', ModuleBlobStore.read_blob_text(proj, sha_b))
	# @used-by :mod:`unittest`
	def test_02_review_input_projector_r1_compaction_and_r2_code_diff(self) -> None:
		from Df.Harness.Arch.ReviewInputProjector import ReviewInputProjector
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			repo = _seed_repo(base / 'repo', {'scripts/a.py': 'class A:\n\tval = 1\n', 'scripts/b.py': 'class B:\n\tval = 2\n'})
			(repo / 'scripts/a.py').write_text('class A:\n\tval = 11\n', encoding='utf-8', newline='\n')
			(repo / 'scripts/b.py').write_text('class B:\n\tval = 22\n', encoding='utf-8', newline='\n')
			p1 = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec('r1', ('scripts/a.py', 'scripts/b.py')), repo=repo, files=['scripts/a.py', 'scripts/b.py'], issue_url=_ISSUE)
			raw_pkg = json.loads((proj / p1['package']).read_text(encoding='utf-8'))
			heavy = [f'scripts/Df/Harness/LongModulePath/Consumer_{i:04d}.py' for i in range(800)]
			synth = {**raw_pkg, 'impact_manifest': {**raw_pkg['impact_manifest'], 'dependency_order': heavy, 'transitive_consumers': heavy}}
			full_b = len(json.dumps(synth['impact_manifest']).encode('utf-8'))
			compact = ReviewInputProjector.project(proj, synth, full=False)
			self.assertLess(len(json.dumps(compact['impact_manifest']).encode('utf-8')), int(full_b * 0.09))
			self.assertNotIn('dependency_order', compact['impact_manifest'])
			self.assertEqual(800, compact['impact_manifest']['transitive_consumer_count'])
			self.assertEqual(800, len(ReviewInputProjector.project(proj, synth, full=True)['impact_manifest']['transitive_consumers']))
			_record(proj, p1, 1, result='needs_changes', findings=[{'id': 'F-1', 'violation_class': 'participant_mismatch', 'severity': 'significant', 'status': 'open', 'target': 'scripts/a.py', 'symbol': 'A', 'rule_id': 'arch-1:participant_mismatch', 'description': 'Fix A.'}])
			(repo / 'scripts/a.py').write_text('class A:\n\tval = 99\n', encoding='utf-8', newline='\n')
			p2 = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec('r2', ('scripts/a.py', 'scripts/b.py')), repo=repo, files=['scripts/a.py', 'scripts/b.py'], issue_url=_ISSUE, remediation_log=[{'finding_id': 'F-1', 'summary': 'Updated A.val to 99.'}])
			inp2 = ReviewStore.read_review_input(proj, p2['package'], full=False)
			self.assertIn('-\tval = 11', inp2['content']['delta_verify_context']['code_diff']['scripts/a.py'])
			self.assertIn('+\tval = 99', inp2['content']['delta_verify_context']['code_diff']['scripts/a.py'])
			self.assertNotIn('scripts/b.py', inp2['content']['ast_manifest'])
			self.assertEqual(1, inp2['content']['ast_manifest_omitted_count'])
			self.assertIn('scripts/b.py', ReviewStore.read_review_input(proj, p2['package'], full=True)['content']['ast_manifest'])
	# @used-by :mod:`unittest`
	def test_03_strict_code_diff_files_parity_and_per_finding_remediation(self) -> None:
		from Df.Harness.Arch.ReviewCli import ReviewCli
		cmds: dict[str, tuple] = {}
		ReviewCli().register(lambda n, h, s, fn, **kw: cmds.setdefault(n, (s, fn)))
		prep_fn = cmds['arch-prepare'][1]
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			repo = _seed_repo(base / 'repo', {'scripts/a.py': 'class A:\n\tv = 1\n', 'scripts/b.py': 'class B:\n\tv = 2\n', 'scripts/del_me.py': 'class D:\n\tv = 3\n'})
			spec_f = proj / 'spec.md'
			spec_f.parent.mkdir(parents=True, exist_ok=True)
			spec_f.write_text(_spec('strict', ('scripts/a.py', 'scripts/b.py')), encoding='utf-8')
			with self.assertRaisesRegex(ValueError, 'EMPTY_CODE_DIFF_MODULES'):
				prep_fn(_prep_args(proj, spec_f, repo, [], []))
			(repo / 'scripts/a.py').write_text('class A:\n\tv = 10\n', encoding='utf-8', newline='\n')
			(repo / 'scripts/b.py').write_text('class B:\n\tv = 20\n', encoding='utf-8', newline='\n')
			(repo / 'scripts/del_me.py').unlink()
			with self.assertRaisesRegex(ValueError, 'OMITTED_DIRTY_PRODUCTION_FILE'):
				prep_fn(_prep_args(proj, spec_f, repo, ['scripts/a.py'], []))
			p1 = prep_fn(_prep_args(proj, spec_f, repo, [], []))
			self.assertEqual({'scripts/a.py', 'scripts/b.py'}, set(p1['module_hashes']))
			_record(proj, p1, 1, result='needs_changes', findings=[{'id': 'F-1', 'violation_class': 'participant_mismatch', 'severity': 'significant', 'status': 'open', 'target': 'scripts/a.py', 'symbol': 'A', 'rule_id': 'arch-1:participant_mismatch', 'description': 'Fix A.'}, {'id': 'F-2', 'violation_class': 'participant_mismatch', 'severity': 'significant', 'status': 'open', 'target': 'scripts/b.py', 'symbol': 'B', 'rule_id': 'arch-1:participant_mismatch', 'description': 'Fix B.'}])
			(repo / 'scripts/a.py').write_text('class A:\n\tv = 11\n', encoding='utf-8', newline='\n')
			(repo / 'scripts/b.py').write_text('class B:\n\tv = 21\n', encoding='utf-8', newline='\n')
			with self.assertRaisesRegex(ValueError, 'REMEDIATION_COVERAGE'):
				prep_fn(_prep_args(proj, spec_f, repo, [], []))
			with self.assertRaisesRegex(ValueError, 'BUNDLED_REMEDIATION|REMEDIATION_COVERAGE'):
				prep_fn(_prep_args(proj, spec_f, repo, [], ['F-1=fixed A; F-2=fixed B']))
			p2 = prep_fn(_prep_args(proj, spec_f, repo, [], ['F-1=fixed A', 'F-2=fixed B']))
			self.assertTrue(p2['valid'])
	# @used-by :mod:`unittest`
	def test_04_convergence_ledger_post_approval_delta_verify(self) -> None:
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			repo = _seed_repo(base / 'repo', {'scripts/a.py': 'class A:\n\tv = 1\n', 'scripts/b.py': 'class B:\n\tv = 2\n'})
			(repo / 'scripts/a.py').write_text('class A:\n\tv = 10\n', encoding='utf-8', newline='\n')
			(repo / 'scripts/b.py').write_text('class B:\n\tv = 20\n', encoding='utf-8', newline='\n')
			p1 = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec('r1', ('scripts/a.py', 'scripts/b.py')), repo=repo, files=['scripts/a.py', 'scripts/b.py'], issue_url=_ISSUE)
			r1 = _record(proj, p1, 1, result='approved')
			self.assertEqual(p1['module_hashes'], r1['convergence']['last_approved_module_hashes'])
			self.assertIn('Memento', r1['convergence']['last_approved_spec_text'])
			(repo / 'scripts/a.py').write_text('class A:\n\tv = 30\n', encoding='utf-8', newline='\n')
			p2 = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec('r1', ('scripts/a.py', 'scripts/b.py')), repo=repo, files=['scripts/a.py', 'scripts/b.py'], issue_url=_ISSUE)
			dv = ReviewStore.read_review_input(proj, p2['package'])['content']['delta_verify_context']
			self.assertEqual('DELTA_VERIFY', dv['audit_mode'])
			self.assertEqual(['scripts/b.py'], dv['unchanged_pinned_modules'])
			self.assertEqual(['scripts/a.py'], dv['changed_modules_since_base'])
			self.assertIn('+\tv = 30', dv['code_diff']['scripts/a.py'])
	# @used-by :mod:`unittest`
	def test_05_per_file_diff_cap_removal_diff_and_adr_precedent_exclusion(self) -> None:
		from Df.Harness.Arch.AdrPrecedentStore import AdrPrecedentStore
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		from Df.Harness.Arch.ModuleBlobStore import ModuleBlobStore
		from Df.Harness.Arch.ReviewInputProjector import ReviewInputProjector
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			s_old = hashlib.sha256(b'old\n').hexdigest()
			s_big = hashlib.sha256(('x = 1\n' * 3000).encode('utf-8')).hexdigest()
			s_small = hashlib.sha256(b'y = 2\n').hexdigest()
			ModuleBlobStore.store_blob(proj, b'old\n')
			ModuleBlobStore.store_blob(proj, ('x = 1\n' * 3000).encode('utf-8'))
			ModuleBlobStore.store_blob(proj, b'y = 2\n')
			pkg = {'module_hashes': {'scripts/a_big.py': s_big, 'scripts/b_small.py': s_small}, 'delta_verify_context': {'prev_module_hashes': {'scripts/a_big.py': s_old, 'scripts/b_small.py': s_old, 'scripts/c_removed.py': s_old}}}
			proj_pkg = ReviewInputProjector.project(proj, pkg)
			cd = proj_pkg['delta_verify_context']['code_diff']
			self.assertLessEqual(len(cd['scripts/a_big.py'].encode('utf-8')), 8192)
			self.assertIn('scripts/b_small.py', cd)
			self.assertIn('-old', cd['scripts/c_removed.py'])
			key = ConvergenceLedger.artifact_key(_ISSUE, 'code_diff', target_repo=proj.as_posix())
			idx = {'convergence_ledgers': {key: {'total_rounds': 1}}, 'open_findings': [{'id': 'F-1', 'status': 'open', 'severity': 'significant', 'issue_url': _ISSUE, 'subject_kind': 'code_diff', 'target_repo': proj.as_posix(), 'target': 'scripts/a.py', 'symbol': 'A', 'violation_class': 'missing_pattern'}, {'id': 'F-2', 'status': 'open', 'severity': 'significant', 'issue_url': _ISSUE, 'subject_kind': 'code_diff', 'target_repo': proj.as_posix(), 'target': 'scripts/b.py', 'symbol': 'B', 'violation_class': 'other'}], 'accepted_adr_precedents': {AdrPrecedentStore.build_precedent_key('scripts/a.py', 'A', 'missing_pattern'): {'decision': 'Accepted ADR precedent for test.'}}}
			self.assertEqual(['F-2'], ConvergenceLedger.open_blocking_finding_ids(idx, issue_url=_ISSUE, kind='code_diff', target_repo=proj.as_posix()))
if '__main__' == __name__:
	unittest.main()
