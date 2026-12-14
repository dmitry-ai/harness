# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Implement ReviewStorageRouter and route ReviewStore to owning storage_root": https://github.com/dmitry-ai/harness/issues/722
from __future__ import annotations
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import glob
import hashlib
import json
import sqlite3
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
_H_ISSUE = 'https://github.com/dmitry-ai/harness/issues/709'
# @used-by :func:`_init_harness_fixture()`
# @used-by :meth:`ArchStorageOwnerRoutingTests.test_07_real_registry_overlay_discovery_roots_and_no_issue_artifact_key()`
# @used-by :meth:`ArchStorageOwnerRoutingTests.test_09_r1_f1_to_f4_remoteless_default_canonical_dual_root_linked_repo_and_corrupt_cand()`
def _git(cwd: Path, *args: str) -> str:
	proc = subprocess.run(['git', '-C', str(cwd), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=False, creationflags=_NO_WINDOW)
	if 0 != proc.returncode:
		raise AssertionError(f'git {args} failed: {proc.stdout}\n{proc.stderr}')
	return proc.stdout.strip()
# @used-by :meth:`ArchStorageOwnerRoutingTests.test_01_prepare_input_record_roundtrip_via_repo_writes_zero_files_in_client()`
# @used-by :meth:`ArchStorageOwnerRoutingTests.test_02_design_by_issue_without_repo_and_response_locality()`
# @used-by :meth:`ArchStorageOwnerRoutingTests.test_03_direct_harness_root_active_session_fallback_and_fail_closed()`
# @used-by :meth:`ArchStorageOwnerRoutingTests.test_05_unmocked_cross_root_codex_record_review_writes_proof_in_storage_root()`
# @used-by :meth:`ArchStorageOwnerRoutingTests.test_06_symlink_refusal_and_locate_package_root_with_local_client_index()`
# @used-by :meth:`ArchStorageOwnerRoutingTests.test_08_agent_tools_facade_and_lazy_phase1_zero_registry_or_glob_calls()`
def _init_harness_fixture(base: Path) -> tuple[Path, Path, Path, Path]:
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
# @used-by :meth:`ArchStorageOwnerRoutingTests.test_01_prepare_input_record_roundtrip_via_repo_writes_zero_files_in_client()`
# @used-by :meth:`ArchStorageOwnerRoutingTests.test_02_design_by_issue_without_repo_and_response_locality()`
# @used-by :meth:`ArchStorageOwnerRoutingTests.test_03_direct_harness_root_active_session_fallback_and_fail_closed()`
# @used-by :meth:`ArchStorageOwnerRoutingTests.test_04_fresh_dual_repo_meta_ancestor_f8_and_tempdir_isolation()`
# @used-by :meth:`ArchStorageOwnerRoutingTests.test_05_unmocked_cross_root_codex_record_review_writes_proof_in_storage_root()`
# @used-by :meth:`ArchStorageOwnerRoutingTests.test_06_symlink_refusal_and_locate_package_root_with_local_client_index()`
# @used-by :meth:`ArchStorageOwnerRoutingTests.test_07_real_registry_overlay_discovery_roots_and_no_issue_artifact_key()`
# @used-by :meth:`ArchStorageOwnerRoutingTests.test_08_agent_tools_facade_and_lazy_phase1_zero_registry_or_glob_calls()`
# @used-by :meth:`ArchStorageOwnerRoutingTests.test_09_r1_f1_to_f4_remoteless_default_canonical_dual_root_linked_repo_and_corrupt_cand()`
def _spec() -> str:
	return '- **Pattern:** Facade\n- **Category:** Structural\n- **Intent:** Route storage.\n- **Participants:** `scripts/mod_a.py` (`SampleAdapter`)\n- **Collaboration:** Delegates routing.\n- **Consequences:** Zero client writes.\n'
# @used-by :meth:`ArchStorageOwnerRoutingTests.test_01_prepare_input_record_roundtrip_via_repo_writes_zero_files_in_client()`
# @used-by :meth:`ArchStorageOwnerRoutingTests.test_05_unmocked_cross_root_codex_record_review_writes_proof_in_storage_root()`
# @used-by :meth:`ArchStorageOwnerRoutingTests.test_08_agent_tools_facade_and_lazy_phase1_zero_registry_or_glob_calls()`
# @used-by :meth:`ArchStorageOwnerRoutingTests.test_09_r1_f1_to_f4_remoteless_default_canonical_dual_root_linked_repo_and_corrupt_cand()`
def _verdict_bytes(pkg_rel: str, pkg_sha: str, *, result: str='approved', findings: list[dict] | None=None) -> bytes:
	v = {'schema_version': 1, 'review_mode': 'falsifier', 'package': pkg_rel, 'package_sha256': pkg_sha, 'result': result, 'summary': f'Verdict {result}', 'pattern_checks': [{'pattern': 'Facade', 'category': 'Structural', 'participants_verified': 'approved' == result, 'overengineering_risk': 'low' if 'approved' == result else 'high', 'outcome': 'grounded' if 'approved' == result else 'suboptimal_paradigm', 'evidence': 'Checked.'}], 'findings': [] if None is findings else findings}
	return json.dumps(v).encode('utf-8')
class ArchStorageOwnerRoutingTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_prepare_input_record_roundtrip_via_repo_writes_zero_files_in_client(self) -> None:
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			client, h_root, _, h_wt = _init_harness_fixture(Path(td).resolve())
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root):
				prep = ReviewStore.prepare_package(client, _PARENT_ID, kind='code_diff', spec_text=_spec(), repo=h_wt, files=['scripts/mod_a.py'], issue_url=_H_ISSUE)
				self.assertEqual(client.as_posix(), prep['session_root'])
				self.assertEqual(h_root.as_posix(), prep['storage_root'])
				pkg_abs = Path(prep['package_abspath'])
				self.assertTrue(pkg_abs.is_file())
				self.assertTrue(pkg_abs.is_relative_to(h_root / '\ua616/data/arch-reviews/packages'))
				self.assertFalse((client / '\ua616').exists())
				for call_root, call_pkg in ((client, prep['package']), (h_root, prep['package']), (client, prep['package_abspath'])):
					inp = ReviewStore.read_review_input(call_root, call_pkg, parent_id=_PARENT_ID, reviewer_id=_REVIEWER_ID)
					self.assertEqual(h_root.as_posix(), inp['project_root'])
					self.assertEqual(h_root.as_posix(), inp['storage_root'])
					self.assertEqual(client.as_posix(), inp['session_root'])
				auth_roots: list[Path] = []
				raw_v = _verdict_bytes(prep['package'], prep['package_sha256'], result='approved')
				rec = ReviewStore(client, auth_fn=lambda rt, *a, **kw: (auth_roots.append(Path(rt).resolve()), {'final_response_sha256': hashlib.sha256(raw_v).hexdigest(), 'proof': 'ok'})[1]).record_review(raw_v, parent_id=_PARENT_ID, reviewer_id=_REVIEWER_ID)
				self.assertEqual([client], auth_roots)
				self.assertEqual(h_root.as_posix(), rec['storage_root'])
				self.assertEqual(client.as_posix(), rec['session_root'])
				self.assertFalse((client / '\ua616').exists())
				self.assertTrue((h_root / '\ua616/data/arch-reviews/index.json').is_file())
				self.assertEqual(1, ReviewStore.inspect_status(client, repo=h_wt)['approved_module_count'])
				self.assertEqual(1, ReviewStore.inspect_status(client, issue_url=_H_ISSUE)['approved_module_count'])
	# @used-by :mod:`unittest`
	def test_02_design_by_issue_without_repo_and_response_locality(self) -> None:
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			client, h_root, _, h_wt = _init_harness_fixture(Path(td).resolve())
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root):
				prep_d = ReviewStore.prepare_package(client, _PARENT_ID, kind='design', spec_text=_spec(), issue_url=_H_ISSUE)
				self.assertEqual(h_root.as_posix(), prep_d['storage_root'])
				self.assertEqual(client.as_posix(), prep_d['session_root'])
				self.assertFalse((client / '\ua616').exists())
				prep_r = ReviewStore.prepare_package(client, _PARENT_ID, kind='response', response_text=_spec(), repo=h_wt, issue_url=_H_ISSUE)
				self.assertEqual(client.as_posix(), prep_r['storage_root'])
				self.assertEqual(client.as_posix(), prep_r['session_root'])
	# @used-by :mod:`unittest`
	def test_03_direct_harness_root_active_session_fallback_and_fail_closed(self) -> None:
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			client, h_root, _, h_wt = _init_harness_fixture(base)
			ag_be = base / 'ag_backend'
			(ag_be / 'brain' / _PARENT_ID / '.system_generated/logs').mkdir(parents=True)
			(ag_be / 'brain' / _PARENT_ID / '.system_generated/logs/transcript.jsonl').write_text(json.dumps({'step_index': 1, 'type': 'USER_INPUT', 'content': 'Fix harness #709.'}) + '\n', encoding='utf-8')
			with closing(sqlite3.connect(ag_be / 'conversation_summaries.db')) as conn:
				conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT PRIMARY KEY, parent_conversation_id TEXT, workspace_uris TEXT, project_id TEXT)')
				conn.execute('INSERT INTO conversation_summaries VALUES (?, ?, ?, ?)', (_PARENT_ID, None, json.dumps([client.as_uri()]), None))
				conn.commit()
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root):
				prep = ReviewStore.prepare_package(h_root, _PARENT_ID, kind='code_diff', spec_text=_spec(), repo=h_wt, files=['scripts/mod_a.py'], issue_url=_H_ISSUE, platform='antigravity', backend=ag_be)
				self.assertEqual(client.as_posix(), prep['session_root'])
				self.assertEqual(h_root.as_posix(), prep['storage_root'])
				self.assertFalse((client / '\ua616').exists())
				with self.assertRaises(ValueError):
					ReviewStore.prepare_package(h_root, _PARENT_ID, kind='response', response_text=_spec(), platform='antigravity', backend=ag_be)
	# @used-by :mod:`unittest`
	def test_04_fresh_dual_repo_meta_ancestor_f8_and_tempdir_isolation(self) -> None:
		from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			outer = base / 'outer_ws'
			(outer / '\ua616').mkdir(parents=True)
			fresh_dual = outer / 'fresh_dual'
			(fresh_dual / '_').mkdir(parents=True)
			(fresh_dual / 'code').mkdir(parents=True)
			self.assertEqual(fresh_dual, RepoOwnerResolver.resolve_repo_owner(fresh_dual))
			self.assertEqual(fresh_dual, RepoOwnerResolver.resolve_repo_owner(fresh_dual / '_'))
			client = base / 'isolated_client'
			client.mkdir()
			prep = ReviewStore.prepare_package(client, _PARENT_ID, kind='design', spec_text=_spec(), issue_url=_H_ISSUE)
			self.assertEqual(client.as_posix(), prep['storage_root'])
	# @used-by :mod:`unittest`
	def test_05_unmocked_cross_root_codex_record_review_writes_proof_in_storage_root(self) -> None:
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from agent_tools.platforms import codex as cx_plat
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			client, h_root, _, h_wt = _init_harness_fixture(base)
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root):
				prep = ReviewStore.prepare_package(client, _PARENT_ID, kind='code_diff', spec_text=_spec(), repo=h_wt, files=['scripts/mod_a.py'], issue_url=_H_ISSUE)
				inp = ReviewStore.read_review_input(client, prep['package'], parent_id=_PARENT_ID, reviewer_id=_REVIEWER_ID)
				raw_v = _verdict_bytes(prep['package'], prep['package_sha256'], result='approved')
				cx_home = base / 'codex-home'
				sess_d = cx_home / 'sessions/2026/12/14'
				sess_d.mkdir(parents=True)
				p_p, c_p = (sess_d / f'{_PARENT_ID}.jsonl', sess_d / f'{_REVIEWER_ID}.jsonl')
				pkg_rel = prep['package']
				prompt = f'Audit {pkg_rel} in {h_root.as_posix()} as independent read-only falsifier.'
				receipt = {k: inp[k] for k in ('arch_review_input', 'verified', 'project_root', 'package', 'package_sha256', 'parent_id', 'reviewer_id')}
				p_p.write_text('\n'.join((json.dumps(r) for r in [{'type': 'session_meta', 'payload': {'id': _PARENT_ID, 'cwd': str(client), 'source': 'vscode'}}, {'type': 'turn_context', 'payload': {'model': 'gpt-5-codex', 'effort': 'high', 'cwd': str(client)}}, {'type': 'response_item', 'payload': {'type': 'message', 'role': 'user', 'content': [{'type': 'input_text', 'text': 'Audit'}]}}, {'type': 'response_item', 'payload': {'type': 'function_call', 'name': 'collaboration.spawn_agent', 'call_id': 'sp1', 'arguments': json.dumps({'task_name': 'arch-auditor', 'message': prompt})}}])) + '\n', encoding='utf-8')
				c_p.write_text('\n'.join((json.dumps(r) for r in [{'type': 'session_meta', 'payload': {'id': _REVIEWER_ID, 'cwd': str(client), 'source': {'subagent': {'thread_spawn': {'parent_thread_id': _PARENT_ID, 'agent_path': '/root/arch-auditor'}}}}}, {'type': 'turn_context', 'payload': {'model': 'gpt-5-codex', 'effort': 'high'}}, {'type': 'response_item', 'payload': {'type': 'custom_tool_call', 'call_id': 'c1', 'name': 'exec', 'input': f'python harness.py arch-review-input "{h_root}" --package "{pkg_rel}"'}}, {'type': 'response_item', 'payload': {'type': 'custom_tool_call_output', 'call_id': 'c1', 'output': [{'type': 'input_text', 'text': json.dumps(receipt)}]}}, {'type': 'response_item', 'payload': {'type': 'function_call', 'call_id': 'c2', 'name': 'read_file', 'arguments': json.dumps({'Path': str(h_wt / 'scripts/mod_a.py')})}}, {'type': 'event_msg', 'payload': {'type': 'task_complete', 'last_agent_message': raw_v.decode('utf-8')}}])) + '\n', encoding='utf-8')
				with closing(sqlite3.connect(cx_home / 'state_1.sqlite')) as conn:
					conn.execute('CREATE TABLE threads (id TEXT PRIMARY KEY, rollout_path TEXT, agent_path TEXT)')
					conn.execute('INSERT INTO threads VALUES (?,?,?)', (_PARENT_ID, str(p_p), None))
					conn.execute('INSERT INTO threads VALUES (?,?,?)', (_REVIEWER_ID, str(c_p), '/root/arch-auditor'))
					conn.commit()
				with patch.object(cx_plat, 'extract_platform_homes', return_value={'C1': str(cx_home)}), patch('Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.resolve_target', return_value=('codex', cx_home, None)):
					rec = ReviewStore(client).record_review(raw_v, parent_id=_PARENT_ID, reviewer_id=_REVIEWER_ID, platform='codex')
				self.assertEqual(h_root.as_posix(), rec['storage_root'])
				self.assertTrue((h_root / rec['native_proof']).is_file())
				self.assertFalse((client / '\ua616').exists())
	# @used-by :mod:`unittest`
	def test_06_symlink_refusal_and_locate_package_root_with_local_client_index(self) -> None:
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.ReviewStorageRouter import ReviewStorageRouter
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			client, h_root, _, h_wt = _init_harness_fixture(base)
			(client / '\ua616/data/arch-reviews').mkdir(parents=True)
			(client / '\ua616/data/arch-reviews/index.json').write_text(json.dumps({'schema_version': 1, 'packages': {}}), encoding='utf-8')
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root):
				prep = ReviewStore.prepare_package(client, _PARENT_ID, kind='code_diff', spec_text=_spec(), repo=h_wt, files=['scripts/mod_a.py'], issue_url=_H_ISSUE)
				seen_linked: list[Path] = []
				# @used-by :meth:`ArchStorageOwnerRoutingTests.test_06_symlink_refusal_and_locate_package_root_with_local_client_index()`
				def _fake_linked(p: Path) -> bool:
					seen_linked.append(p)
					return p.name == Path(prep['package']).name
				with patch('Df.Harness.Arch.ReviewStorageRouter.dfh_is_linked', side_effect=_fake_linked):
					with self.assertRaises(ValueError):
						ReviewStorageRouter.locate_package(client, prep['package'])
				self.assertTrue(any(('packages' == p.name for p in seen_linked)))
				self.assertEqual(h_root, ReviewStorageRouter.locate_package_root(client, [prep['package']]))
			dual = base / 'dual_proj'
			(dual / '_/\ua616/data/arch-reviews/packages').mkdir(parents=True)
			dual_rel = '_/\ua616/data/arch-reviews/packages/design-1-2.json'
			(dual / '_/\ua616/data/arch-reviews/index.json').write_text(json.dumps({'packages': {'sha1': {'package': dual_rel, 'state': 'frozen'}}}), encoding='utf-8')
			self.assertEqual(dual, ReviewStorageRouter.locate_package_root(client, [f'{dual.as_posix()}/{dual_rel}']))
			self.assertIsNone(ReviewStorageRouter.locate_package_root(client, [f'{dual.as_posix()}/_/\ua616/data/arch-reviews/packages/design-9-9.json']))
			host_root = WT_ROOT.parents[3]
			host_idx_pkgs = (json.loads((host_root / '\ua616/data/arch-reviews/index.json').read_text(encoding='utf-8')).get('packages') or {}).values()
			host_pkg_rel = next((str(v.get('package')) for v in host_idx_pkgs if isinstance(v, dict) and v.get('package')), None)
			if None is not host_pkg_rel:
				self.assertIsNone(ReviewStorageRouter.locate_package_root(client, [f'{host_root.as_posix()}/{host_pkg_rel}']))
	# @used-by :mod:`unittest`
	def test_07_real_registry_overlay_discovery_roots_and_no_issue_artifact_key(self) -> None:
		from Df.Harness.Arch.ReviewStorageRouter import ReviewStorageRouter
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Path.Registry import Registry
		live_cands = ReviewStorageRouter.candidate_storage_roots(WT_ROOT.parents[3])
		self.assertTrue(live_cands and all((isinstance(p, Path) for p in live_cands)))
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			client, peer_root = (base / 'harness_session', base / 'peer_addons')
			client.mkdir()
			peer_code = peer_root / '\u2c0f/\u227b/\u2655/\u26ef'
			peer_code.mkdir(parents=True)
			_git(peer_code, 'init', '-b', 'main')
			_git(peer_code, 'config', 'user.email', 'test@example.com')
			_git(peer_code, 'config', 'user.name', 'Test User')
			_git(peer_code, 'remote', 'add', 'origin', 'https://github.com/dmitry-ai/antigravity-addons.git')
			(peer_code / 'mod.py').write_text('x = 1\n', encoding='utf-8')
			_git(peer_code, 'add', '.')
			_git(peer_code, 'commit', '-m', 'init')
			prep = ReviewStore.prepare_package(client, _PARENT_ID, kind='code_diff', spec_text=_spec(), repo=peer_code, files=['mod.py'])
			self.assertEqual(peer_root.as_posix(), prep['storage_root'])
			self.assertFalse((client / '\ua616').exists())
			raw_paths = json.loads((WT_ROOT / 'paths.json').read_text(encoding='utf-8'))
			raw_paths['project_overlays']['discovery_roots'] = [peer_root.as_posix()]
			tmp_paths = base / 'paths.json'
			tmp_paths.write_text(json.dumps(raw_paths), encoding='utf-8')
			real_reg = Registry(tmp_paths, raw_paths)
			self.assertIsInstance(real_reg.overlay_discovery_roots[0], str)
			with patch('Df.Harness.Arch.ReviewStorageRouter.dfh_load_registry', return_value=real_reg):
				inp = ReviewStore.read_review_input(client, prep['package'], parent_id=_PARENT_ID)
			self.assertEqual(peer_root.as_posix(), inp['storage_root'])
			no_iss_key = f'no-issue::{peer_code.as_posix().casefold()}::code_diff'
			self.assertEqual(peer_root, ReviewStorageRouter.resolve_storage_root(client, None, kind='adr_precedent', artifact_key=no_iss_key))
	# @used-by :mod:`unittest`
	def test_08_agent_tools_facade_and_lazy_phase1_zero_registry_or_glob_calls(self) -> None:
		from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.ReviewStorageRouter import ReviewStorageRouter
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.lib import path_discovery, path_resolve
		from agent_tools.arch import review_store as rs_facade
		host_root = WT_ROOT.parents[3]
		with patch.object(path_resolve, 'dfh_load_registry', side_effect=AssertionError('Phase 1 must not load registry')), patch.object(glob, 'glob', side_effect=AssertionError('Phase 1 must not glob')), patch('Df.Harness.Arch.ReviewStorageRouter.project_paths', side_effect=AssertionError('Phase 1 must not call project_paths')):
			self.assertEqual(host_root.resolve(), next(ReviewStorageRouter.iter_candidate_storage_roots(host_root, repo=WT_ROOT, issue_url=_H_ISSUE)))
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			client, h_root, _, h_wt = _init_harness_fixture(base)
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root):
				prep = rs_facade.prepare_arch_package(client, _PARENT_ID, kind='code_diff', spec_text=_spec(), repo=h_wt, files=['scripts/mod_a.py'], issue_url=_H_ISSUE)
				with patch.object(path_resolve, 'dfh_load_registry', side_effect=AssertionError('Phase 1 must not load registry')), patch.object(glob, 'glob', side_effect=AssertionError('Phase 1 must not glob')), patch('Df.Harness.Arch.ReviewStorageRouter.project_paths', side_effect=AssertionError('Phase 1 must not call project_paths')):
					self.assertEqual(h_root, next(ReviewStorageRouter.iter_candidate_storage_roots(client, repo=h_wt, issue_url=_H_ISSUE)))
					self.assertEqual(h_root, next(ReviewStorageRouter.iter_candidate_storage_roots(client, package_ref=prep['package_abspath'])))
					self.assertEqual(h_root, next(ReviewStorageRouter.iter_candidate_storage_roots(h_root, package_ref=prep['package'])))
				with patch.object(path_discovery, 'dfh_refresh_known_overlay_links', side_effect=AssertionError('Must not refresh overlay links')), patch.object(glob, 'glob', side_effect=AssertionError('Must not glob')), patch.object(RepoOwnerResolver, '_RepoOwnerResolver__resolve_with_registry', side_effect=AssertionError('Must not scan registry')):
					inp = rs_facade.read_arch_review_input(client, prep['package'], parent_id=_PARENT_ID, reviewer_id=_REVIEWER_ID, repo=h_wt)
					inp_abs = ReviewStore.read_review_input(client, prep['package_abspath'], parent_id=_PARENT_ID, reviewer_id=_REVIEWER_ID)
					inp_loc = ReviewStore.read_review_input(h_root, prep['package'], parent_id=_PARENT_ID, reviewer_id=_REVIEWER_ID)
				self.assertEqual(h_root.as_posix(), inp['storage_root'])
				self.assertEqual(h_root.as_posix(), inp_abs['storage_root'])
				self.assertEqual(h_root.as_posix(), inp_loc['storage_root'])
				seen_store: list[Path | None] = []
				# @used-by :meth:`ArchStorageOwnerRoutingTests.test_08_agent_tools_facade_and_lazy_phase1_zero_registry_or_glob_calls()`
				def _fake_auth(r: Path, pid: str, rid: str, raw: bytes, pkg: str, **kw) -> dict:
					seen_store.append(kw.get('storage_root'))
					return {'platform': 'antigravity', 'native_proof': '\ua616/KB/Evidence/Reviews/proof.json', 'native_proof_sha256': 'a' * 64, 'reviewer_id': rid}
				with patch.object(ReviewStore, 'authenticate_report', side_effect=_fake_auth), patch.object(path_discovery, 'dfh_refresh_known_overlay_links', side_effect=AssertionError('Must not refresh overlay links')), patch.object(glob, 'glob', side_effect=AssertionError('Must not glob')), patch.object(RepoOwnerResolver, '_RepoOwnerResolver__resolve_with_registry', side_effect=AssertionError('Must not scan registry')):
					rec = rs_facade.record_arch_review(client, _verdict_bytes(prep['package'], prep['package_sha256']), parent_id=_PARENT_ID, reviewer_id=_REVIEWER_ID, repo=h_wt)
				self.assertEqual([h_root], seen_store)
				self.assertEqual(h_root.as_posix(), rec['storage_root'])
				self.assertFalse((client / '\ua616').exists())
	# @used-by :mod:`unittest`
	def test_09_r1_f1_to_f4_remoteless_default_canonical_dual_root_linked_repo_and_corrupt_cand(self) -> None:
		from Df.Harness.Arch.ReviewStorageRouter import ReviewStorageRouter
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			ws = base / 'local_ws'
			code = ws / '\u2c0f/\u227b/\u2655/\u26ef'
			code.mkdir(parents=True)
			_git(code, 'init', '-b', 'main')
			(code / 'app.py').write_text('class SampleAdapter:\n\tpass\n', encoding='utf-8')
			prep_rl = ReviewStore.prepare_package(ws, _PARENT_ID, kind='code_diff', spec_text=_spec().replace('scripts/mod_a.py', 'app.py'), files=['app.py'], issue_url='https://github.com/acme/local-app/issues/1')
			self.assertIn('app.py', prep_rl['module_hashes'])
			_git(code, 'remote', 'add', 'origin', 'https://github.com/other/repo.git')
			self.assertIsNone(ReviewStorageRouter.resolve_target_repo(ws, None, kind='code_diff', issue_url='https://github.com/acme/local-app/issues/1'))
			dual = base / 'dual_ws'
			(dual / '_/\ua616').mkdir(parents=True)
			d_code = dual / 'code'
			d_code.mkdir(parents=True)
			_git(d_code, 'init', '-b', 'main')
			(d_code / 'app.py').write_text('class SampleAdapter:\n\tpass\n', encoding='utf-8')
			prep_d = ReviewStore.prepare_package(dual, _PARENT_ID, kind='code_diff', spec_text=_spec().replace('scripts/mod_a.py', 'app.py'), repo=d_code, files=['app.py'])
			raw_vd = _verdict_bytes(prep_d['package'], prep_d['package_sha256'], result='approved')
			rec_d = ReviewStore(d_code, auth_fn=lambda *a, **kw: {'final_response_sha256': hashlib.sha256(raw_vd).hexdigest(), 'proof': 'ok'}).record_review(raw_vd, parent_id=_PARENT_ID, reviewer_id=_REVIEWER_ID)
			self.assertEqual(dual.as_posix(), rec_d['storage_root'])
			self.assertEqual(dual, ReviewStorageRouter.locate_package_root(d_code, [prep_d['package']]))
			with patch('Df.Harness.Arch.ReviewStorageRouter.dfh_is_linked', side_effect=lambda p: p == d_code):
				with self.assertRaisesRegex(ValueError, 'Linked target_repo refused'):
					ReviewStore.prepare_package(dual, _PARENT_ID, kind='code_diff', spec_text=_spec(), repo=d_code, files=['app.py'])
				with self.assertRaisesRegex(ValueError, 'Linked target_repo refused'):
					ReviewStorageRouter.resolve_target_repo(dual, None, kind='adr_precedent', artifact_key=f'no-issue::{d_code.as_posix()}::code_diff')
			bad = base / 'corrupt_cand'
			(bad / '\ua616/data/arch-reviews').mkdir(parents=True)
			(bad / '\ua616/data/arch-reviews/index.json').write_text('{bad-json', encoding='utf-8')
			with patch.object(ReviewStorageRouter, 'iter_candidate_storage_roots', side_effect=lambda *a, **kw: iter([bad, dual])):
				self.assertEqual(dual, ReviewStorageRouter.locate_package(bad, prep_d['package'])[0])
				self.assertEqual(dual, ReviewStorageRouter.locate_package_root(bad, [prep_d['package']]))
if '__main__' == __name__:
	unittest.main()