# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
_PARENT_ID = '11111111-1111-4111-8111-111111111111'
_REVIEWER_ID = '22222222-2222-4222-8222-222222222222'
_REVIEWER_ID_2 = '33333333-3333-4333-8333-333333333333'
_H_ISSUE = 'https://github.com/dmitry-ai/harness/issues/709'
# @used-by :func:`_init_fixture()`
# @used-by :meth:`ArchCliAndGateStorageRoutingTests.test_02b_abort_dispatch_canonical_dual_repo_and_corrupt_cand_skip()`
def _git(cwd: Path, *args: str) -> str:
	proc = subprocess.run(['git', '-C', str(cwd), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=False, creationflags=_NO_WINDOW)
	if 0 != proc.returncode:
		raise AssertionError(f'git {args} failed: {proc.stdout}\n{proc.stderr}')
	return proc.stdout.strip()
# @used-by :meth:`ArchCliAndGateStorageRoutingTests.test_05a_r1_f1_f2_real_junction_refusal_in_parser_gate_and_router()`
# @used-by :meth:`ArchCliAndGateStorageRoutingTests.test_05b_r1_f3_f4_corrupt_or_linked_index_guard_and_single_repo_scan()`
def _make_dir_link(link_path: Path, target_path: Path) -> None:
	try:
		os.symlink(target_path, link_path, target_is_directory=True)
	except OSError:
		proc = subprocess.run(['cmd', '/c', 'mklink', '/J', str(link_path), str(target_path)], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=False, creationflags=_NO_WINDOW)
		if 0 != proc.returncode:
			raise AssertionError(f'mklink /J failed: {proc.stdout}\n{proc.stderr}')
# @used-by :meth:`ArchCliAndGateStorageRoutingTests.test_01_adr_precedent_consent_in_client_and_persistence_in_storage_root()`
# @used-by :meth:`ArchCliAndGateStorageRoutingTests.test_02a_abort_dispatch_without_and_with_repo_and_opencode_crash()`
# @used-by :meth:`ArchCliAndGateStorageRoutingTests.test_03_review_cli_registers_repo_flag_and_routes_commands()`
# @used-by :meth:`ArchCliAndGateStorageRoutingTests.test_04_epistemic_convergence_gate_cross_root_dispatch_prepare_unindexed_and_linked_repo()`
# @used-by :meth:`ArchCliAndGateStorageRoutingTests.test_05a_r1_f1_f2_real_junction_refusal_in_parser_gate_and_router()`
# @used-by :meth:`ArchCliAndGateStorageRoutingTests.test_05b_r1_f3_f4_corrupt_or_linked_index_guard_and_single_repo_scan()`
def _init_fixture(base: Path) -> tuple[Path, Path, Path, Path]:
	client = base / 'client_proj'
	client.mkdir(parents=True)
	h_root = base / 'harness_proj'
	h_code = h_root / '\u2c0f/\u227b/\u2655/\u26ef'
	h_code.mkdir(parents=True)
	_git(h_code, 'init', '-b', 'main')
	_git(h_code, 'config', 'user.email', 'test@example.com')
	_git(h_code, 'config', 'user.name', 'Test User')
	_git(h_code, 'remote', 'add', 'origin', 'https://github.com/dmitry-ai/harness.git')
	(h_code / 'scripts').mkdir(parents=True)
	(h_code / 'scripts/mod_a.py').write_text('class SampleAdapter:\n\tdef run(self) -> int:\n\t\treturn 1\n', encoding='utf-8')
	_git(h_code, 'add', '.')
	_git(h_code, 'commit', '-m', 'seed')
	h_wt = h_root / '\ua616/data/worktrees/fix-709'
	h_wt.parent.mkdir(parents=True, exist_ok=True)
	_git(h_code, 'worktree', 'add', '-b', 'task/fix-709', str(h_wt))
	return (client.resolve(), h_root.resolve(), h_code.resolve(), h_wt.resolve())
# @used-by :meth:`ArchCliAndGateStorageRoutingTests.test_01_adr_precedent_consent_in_client_and_persistence_in_storage_root()`
# @used-by :meth:`ArchCliAndGateStorageRoutingTests.test_02a_abort_dispatch_without_and_with_repo_and_opencode_crash()`
# @used-by :meth:`ArchCliAndGateStorageRoutingTests.test_02b_abort_dispatch_canonical_dual_repo_and_corrupt_cand_skip()`
# @used-by :meth:`ArchCliAndGateStorageRoutingTests.test_03_review_cli_registers_repo_flag_and_routes_commands()`
# @used-by :meth:`ArchCliAndGateStorageRoutingTests.test_04_epistemic_convergence_gate_cross_root_dispatch_prepare_unindexed_and_linked_repo()`
# @used-by :meth:`ArchCliAndGateStorageRoutingTests.test_05a_r1_f1_f2_real_junction_refusal_in_parser_gate_and_router()`
# @used-by :meth:`ArchCliAndGateStorageRoutingTests.test_05b_r1_f3_f4_corrupt_or_linked_index_guard_and_single_repo_scan()`
def _spec() -> str:
	return '- **Pattern:** Facade\n- **Category:** Structural\n- **Intent:** Route storage.\n- **Participants:** `scripts/mod_a.py` (`SampleAdapter`)\n- **Collaboration:** Delegates routing.\n- **Consequences:** Zero client writes.\n'
# @used-by :meth:`ArchCliAndGateStorageRoutingTests.test_01_adr_precedent_consent_in_client_and_persistence_in_storage_root()`
# @used-by :meth:`ArchCliAndGateStorageRoutingTests.test_03_review_cli_registers_repo_flag_and_routes_commands()`
def _verdict_bytes(pkg_rel: str, pkg_sha: str, *, result: str='approved', findings: list[dict] | None=None) -> bytes:
	v = {'schema_version': 1, 'review_mode': 'falsifier', 'package': pkg_rel, 'package_sha256': pkg_sha, 'result': result, 'summary': f'Verdict {result}', 'pattern_checks': [{'pattern': 'Facade', 'category': 'Structural', 'participants_verified': 'approved' == result, 'overengineering_risk': 'low' if 'approved' == result else 'high', 'outcome': 'grounded' if 'approved' == result else 'suboptimal_paradigm', 'evidence': 'Checked.'}], 'findings': [] if None is findings else findings}
	return json.dumps(v).encode('utf-8')
class ArchCliAndGateStorageRoutingTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_adr_precedent_consent_in_client_and_persistence_in_storage_root(self) -> None:
		from Df.Harness.Arch.AdrPrecedentStore import AdrPrecedentStore
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.ReviewCli import ReviewCli
		from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			client, h_root, h_code, _ = _init_fixture(Path(td).resolve())
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root):
				prep_d = ReviewStore.prepare_package(client, _PARENT_ID, kind='design', spec_text=_spec(), issue_url=_H_ISSUE)
				f1 = [{'id': 'F-1', 'violation_class': 'suboptimal_paradigm', 'severity': 'significant', 'target': 'scripts/mod_a.py', 'symbol': 'SampleAdapter', 'description': 'Prefer Facade.', 'status': 'open'}]
				for rid in (_REVIEWER_ID, _REVIEWER_ID_2):
					raw_v = _verdict_bytes(prep_d['package'], prep_d['package_sha256'], result='needs_changes', findings=f1)
					ReviewStore(client, auth_fn=lambda *a, **kw: {'final_response_sha256': hashlib.sha256(raw_v).hexdigest(), 'proof': 'ok'}).record_review(raw_v, parent_id=_PARENT_ID, reviewer_id=rid)
				led_key = next(iter(ReviewIndexRepository.load(h_root)['convergence_ledgers']))
				self.assertEqual(h_root, AdrPrecedentStore.resolve_storage_root(client, artifact_key=led_key))
				self.assertEqual(h_root, AdrPrecedentStore.resolve_storage_root(client, artifact_key=f'no-issue::{h_code.as_posix().casefold()}::code_diff'))
				self.assertEqual(client, AdrPrecedentStore.resolve_storage_root(client, artifact_key=f'{_H_ISSUE}::response', issue_url=_H_ISSUE))
				consent_roots: list[Path] = []
				args = SimpleNamespace(project=client, artifact_key=led_key, target='scripts/mod_a.py', symbol='SampleAdapter', violation_class='suboptimal_paradigm', decision='User approved Facade routing architecture over direct calls.', issue=None, repo=None, conversation=_PARENT_ID, platform='antigravity', backend=None)
				with patch.object(AdrPrecedentStore, 'resolve_active_turn_consent', side_effect=lambda rt, **kw: (consent_roots.append(Path(rt).resolve()), ({'authorized': True, 'source': 'requests'}, _PARENT_ID))[1]):
					res = ReviewCli._ReviewCli__exec_arch_record_adr_precedent(args)
				self.assertEqual([client], consent_roots)
				self.assertEqual(h_root.as_posix(), res['storage_root'])
				self.assertIn('scripts/mod_a.py|sampleadapter|suboptimal_paradigm', ReviewIndexRepository.load(h_root)['accepted_adr_precedents'])
				self.assertFalse((client / '\ua616').exists())
	# @used-by :mod:`unittest`
	def test_02a_abort_dispatch_without_and_with_repo_and_opencode_crash(self) -> None:
		from Df.Harness.Arch.DispatchAborter import DispatchAborter
		from Df.Harness.Arch.OpenCodeCrashVerifier import OpenCodeCrashVerifier
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
		from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			client, h_root, _, h_wt = _init_fixture(Path(td).resolve())
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root):
				prep = ReviewStore.prepare_package(client, _PARENT_ID, kind='code_diff', spec_text=_spec(), repo=h_wt, files=['scripts/mod_a.py'], issue_url=_H_ISSUE)
				ReviewStore.mark_package_dispatched(h_root, prep['package'], parent_id=_PARENT_ID)
				proof_calls: list[tuple[Path, Path | None]] = []
				# @used-by :meth:`ArchCliAndGateStorageRoutingTests.test_02a_abort_dispatch_without_and_with_repo_and_opencode_crash()`
				def fake_proof(rt, pid, rid, **kw):
					proof_calls.append((Path(rt).resolve(), kw.get('storage_root')))
					return {'surface': 'codex-ui', 'parent_id': pid, 'reviewer_id': rid, 'agent_name': 'arch-auditor', 'executor_metadata': {'role': 'ARCH'}, 'review_inputs': [{'package': prep['package'], 'package_sha256': prep['package_sha256']}], 'final_response': 'crashed'}
				res = ReviewStore.abort_dispatch(client, prep['package'], parent_id=_PARENT_ID, reviewer_id=_REVIEWER_ID, reason='Reviewer crashed without JSON verdict.', proof_fn=fake_proof)
				self.assertTrue(res['aborted'])
				self.assertEqual([(client, h_root)], proof_calls)
				self.assertEqual(h_root.as_posix(), res['storage_root'])
				self.assertEqual(ReviewPackageState.ABORTED, ReviewIndexRepository.load(h_root)['packages'][prep['package_sha256']]['state'])
				self.assertFalse((client / '\ua616').exists())
				prep2 = ReviewStore.prepare_package(client, _PARENT_ID, kind='design', spec_text=_spec(), issue_url=_H_ISSUE)
				ReviewStore.mark_package_dispatched(h_root, prep2['package'], parent_id=_PARENT_ID)
				oc_calls: list[tuple[Path, Path | None]] = []
				with patch.object(OpenCodeCrashVerifier, 'verify_crashed', side_effect=lambda r, *a, **kw: oc_calls.append((Path(r).resolve(), kw.get('storage_root')))), patch('Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.resolve_target', return_value=('opencode', None, None)):
					DispatchAborter(client, proof_fn=lambda *a, **kw: (_ for _ in ()).throw(ValueError('crashed')), repo=h_wt).abort(prep2['package'], parent_id=_PARENT_ID, reviewer_id='ses_crashed1', reason='crashed', platform='opencode')
				self.assertEqual([(client, h_root)], oc_calls)
	# @used-by :mod:`unittest`
	def test_02b_abort_dispatch_canonical_dual_repo_and_corrupt_cand_skip(self) -> None:
		from Df.Harness.Arch.ReviewStorageRouter import ReviewStorageRouter
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			dual = base / 'dual_ws'
			(dual / '_/\ua616').mkdir(parents=True)
			d_code = dual / 'code'
			d_code.mkdir(parents=True)
			_git(d_code, 'init', '-b', 'main')
			(d_code / 'app.py').write_text('class SampleAdapter:\n\tpass\n', encoding='utf-8')
			prep_d = ReviewStore.prepare_package(dual, _PARENT_ID, kind='code_diff', spec_text=_spec().replace('scripts/mod_a.py', 'app.py'), repo=d_code, files=['app.py'])
			ReviewStore.mark_package_dispatched(dual, prep_d['package'], parent_id=_PARENT_ID)
			bad = base / 'bad_cand'
			(bad / '\ua616/data/arch-reviews').mkdir(parents=True)
			(bad / '\ua616/data/arch-reviews/index.json').write_text('{broken', encoding='utf-8')
			with patch.object(ReviewStorageRouter, 'iter_candidate_storage_roots', side_effect=lambda *a, **kw: iter([bad, d_code])):
				res_d = ReviewStore.abort_dispatch(d_code, prep_d['package'], parent_id=_PARENT_ID, reviewer_id=_REVIEWER_ID, reason='Crashed dual abort.', proof_fn=lambda rt, pid, rid, **kw: {'surface': 'codex-ui', 'parent_id': pid, 'reviewer_id': rid, 'agent_name': 'arch-auditor', 'executor_metadata': {'role': 'ARCH'}, 'review_inputs': [{'package': prep_d['package'], 'package_sha256': prep_d['package_sha256']}], 'final_response': 'crashed'})
			self.assertEqual(dual.as_posix(), res_d['storage_root'])
	# @used-by :mod:`unittest`
	def test_03_review_cli_registers_repo_flag_and_routes_commands(self) -> None:
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.ReviewCli import ReviewCli
		from Df.Harness.Arch.ReviewStore import ReviewStore
		registered: dict[str, set[str]] = {}
		ReviewCli().register(lambda name, desc, arg_specs, *a, **kw: registered.setdefault(name, {s[0] for s in arg_specs}))
		for cmd in ('arch-record-review', 'arch-abort-dispatch', 'arch-review-input', 'arch-record-adr-precedent'):
			self.assertIn('--repo', registered[cmd])
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			client, h_root, _, h_wt = _init_fixture(base)
			spec_f = base / 'spec.md'
			spec_f.write_text(_spec(), encoding='utf-8')
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root):
				prep_args = SimpleNamespace(project=client, parent=_PARENT_ID, kind='design', response_file=None, spec_file=spec_f, repo=None, file=[], issue=_H_ISSUE, remediation_log=None, remediation=[], consume_input=False)
				prep = ReviewCli._ReviewCli__exec_arch_prepare(prep_args)
				self.assertEqual(h_root.as_posix(), prep['storage_root'])
				inp_args = SimpleNamespace(project=client, package=prep['package'], parent=_PARENT_ID, reviewer=_REVIEWER_ID, repo=h_wt)
				inp = ReviewCli._ReviewCli__exec_arch_review_input(inp_args)
				self.assertEqual(h_root.as_posix(), inp['storage_root'])
				rep_f = base / 'verdict.json'
				raw_v = _verdict_bytes(prep['package'], prep['package_sha256'], result='approved')
				rep_f.write_bytes(raw_v)
				rec_args = SimpleNamespace(project=client, report=rep_f, parent=_PARENT_ID, reviewer=_REVIEWER_ID, native_evidence=None, wait_timeout=0.0, platform=None, instance=None, repo=h_wt, consume_input=False)
				with patch.object(ReviewStore, 'authenticate_report', return_value={'final_response_sha256': hashlib.sha256(raw_v).hexdigest(), 'proof': 'ok'}):
					rec = ReviewCli._ReviewCli__exec_arch_record_review(rec_args)
				self.assertEqual(h_root.as_posix(), rec['storage_root'])
				self.assertFalse((client / '\ua616').exists())
	# @used-by :mod:`unittest`
	def test_04_epistemic_convergence_gate_cross_root_dispatch_prepare_unindexed_and_linked_repo(self) -> None:
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
		from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Gate.EpistemicConvergenceGate import EpistemicConvergenceGate
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			client, h_root, _, h_wt = _init_fixture(base)
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root):
				prep = ReviewStore.prepare_package(client, _PARENT_ID, kind='code_diff', spec_text=_spec(), repo=h_wt, files=['scripts/mod_a.py'], issue_url=_H_ISSUE)
				err_disp = EpistemicConvergenceGate.check('invoke_subagent', {'TypeName': 'arch-auditor', 'Prompt': f"Audit {prep['package']}."}, {'cwd': str(client), 'conversationId': _PARENT_ID})
				self.assertIsNone(err_disp)
				idx = ReviewIndexRepository.load(h_root)
				self.assertEqual(ReviewPackageState.DISPATCHED, ReviewPackageState.find_package(idx, prep['package_sha256'])[1]['state'])
				self.assertFalse((client / '\ua616').exists())
				err_prep = EpistemicConvergenceGate.check('run_command', {'CommandLine': f'python harness.py arch-prepare "{client}" --kind code_diff --repo "{h_wt}" --issue {_H_ISSUE} --parent {_PARENT_ID}'}, {'cwd': str(client), 'conversationId': _PARENT_ID})
				self.assertIsNotNone(err_prep)
				self.assertIn('DISPATCHED', err_prep or '')
				(client / '\ua616/data/arch-reviews').mkdir(parents=True)
				(client / '\ua616/data/arch-reviews/index.json').write_text(json.dumps({'schema_version': 1, 'packages': {}}), encoding='utf-8')
				with patch.object(ReviewStore, 'mark_packages_dispatched', side_effect=AssertionError('Unindexed ref must not lock client')):
					self.assertIsNone(EpistemicConvergenceGate.check('invoke_subagent', {'TypeName': 'arch-auditor', 'Prompt': 'Audit \ua616/data/arch-reviews/packages/design-missing-0000.json.'}, {'cwd': str(client), 'conversationId': _PARENT_ID}))
				with patch('Df.Harness.Arch.ReviewStorageRouter.dfh_is_linked', side_effect=lambda p: p == h_wt):
					err_link = EpistemicConvergenceGate.check('run_command', {'CommandLine': f'python harness.py arch-prepare "{client}" --kind code_diff --repo "{h_wt}" --issue {_H_ISSUE} --parent {_PARENT_ID}'}, {'cwd': str(client), 'conversationId': _PARENT_ID})
				self.assertIsNotNone(err_link)
				self.assertIn('Linked target_repo refused', err_link or '')
	# @used-by :mod:`unittest`
	def test_05a_r1_f1_f2_real_junction_refusal_in_parser_gate_and_router(self) -> None:
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.ReviewStorageRouter import ReviewStorageRouter
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Gate.EpistemicConvergenceGate import EpistemicConvergenceGate
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			client, h_root, _, h_wt = _init_fixture(base)
			wt_link, h_link = (base / 'wt_junction', base / 'h_junction')
			_make_dir_link(wt_link, h_wt)
			_make_dir_link(h_link, h_root)
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root):
				prep = ReviewStore.prepare_package(client, _PARENT_ID, kind='code_diff', spec_text=_spec(), repo=h_wt, files=['scripts/mod_a.py'], issue_url=_H_ISSUE)
				ReviewStore.mark_package_dispatched(h_root, prep['package'], parent_id=_PARENT_ID)
				err_j = EpistemicConvergenceGate.check('run_command', {'CommandLine': f'python harness.py arch-prepare "{client}" --kind code_diff --repo "{wt_link}" --issue {_H_ISSUE} --parent {_PARENT_ID}'}, {'cwd': str(client), 'conversationId': _PARENT_ID})
				self.assertIn('Linked target_repo refused', err_j or '')
				with self.assertRaisesRegex(ValueError, 'Linked target_repo refused'):
					ReviewStore.read_review_input(client, prep['package'], parent_id=_PARENT_ID, reviewer_id=_REVIEWER_ID, repo=wt_link)
				with self.assertRaisesRegex(ValueError, 'Linked target_repo refused'):
					ReviewStore.abort_dispatch(client, prep['package'], parent_id=_PARENT_ID, reviewer_id=_REVIEWER_ID, reason='crashed', repo=wt_link)
				linked_ref = (h_link / prep['package']).as_posix()
				self.assertIsNone(ReviewStorageRouter.extract_root_from_package_ref(linked_ref))
				self.assertIsNone(ReviewStorageRouter.locate_package_root(client, [linked_ref]))
				with self.assertRaisesRegex(ValueError, 'Linked architecture review package refused'):
					ReviewStorageRouter.locate_package(client, linked_ref)
				with self.assertRaisesRegex(ValueError, 'Linked architecture review package refused'):
					ReviewStorageRouter.locate_dispatched_target(client, linked_ref, _PARENT_ID)
	# @used-by :mod:`unittest`
	def test_05b_r1_f3_f4_corrupt_or_linked_index_guard_and_single_repo_scan(self) -> None:
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.ReviewCli import ReviewCli
		from Df.Harness.Gate.EpistemicConvergenceGate import EpistemicConvergenceGate
		from Df.Harness.Issue.RepoLocator import RepoLocator
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			client, h_root, _, h_wt = _init_fixture(base)
			idx_p = h_root / '\ua616/data/arch-reviews/index.json'
			idx_p.parent.mkdir(parents=True)
			cmd_args = {'CommandLine': f'python harness.py arch-prepare "{client}" --kind code_diff --repo "{h_wt}" --issue {_H_ISSUE} --parent {_PARENT_ID}'}
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root):
				for bad in ('{corrupt', '[]'):
					idx_p.write_text(bad, encoding='utf-8')
					self.assertIsNone(EpistemicConvergenceGate.check('run_command', cmd_args, {'cwd': str(client), 'conversationId': _PARENT_ID}))
				real_arch = base / 'real_arch_dir'
				real_arch.mkdir()
				(real_arch / 'index.json').write_text('{}', encoding='utf-8')
				linked_store = base / 'linked_store'
				(linked_store / '\ua616/data').mkdir(parents=True)
				_make_dir_link(linked_store / '\ua616/data/arch-reviews', real_arch)
				err_idx = EpistemicConvergenceGate.check('run_command', {'CommandLine': f'python harness.py arch-prepare "{linked_store}" --kind response --parent {_PARENT_ID}'}, {'cwd': str(linked_store), 'conversationId': _PARENT_ID})
				self.assertIn('Linked arch-reviews index refused', err_idx or '')
				spec_f = base / 'spec_u.md'
				spec_f.write_text(_spec(), encoding='utf-8')
				prep_args = SimpleNamespace(project=client, parent=_PARENT_ID, kind='design', response_file=None, spec_file=spec_f, repo=None, file=[], issue='https://github.com/uncloned-org/uncloned-repo/issues/9', remediation_log=None, remediation=[], consume_input=False)
				with patch.object(RepoLocator, 'find_local_code_repo', return_value=None) as spy:
					ReviewCli._ReviewCli__exec_arch_prepare(prep_args)
				self.assertEqual(1, spy.call_count)
if '__main__' == __name__:
	unittest.main()