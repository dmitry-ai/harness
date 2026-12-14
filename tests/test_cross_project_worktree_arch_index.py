# 2026-12-13 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-13 "Resolve bound workspace arch-reviews index for cross-project commits": https://github.com/dmitry-ai/harness/issues/706
from __future__ import annotations
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_PARENT_ID = '11111111-1111-4111-8111-111111111111'
_REVIEWER_ID = '22222222-2222-4222-8222-222222222222'
_AGENT_ENV_PREFIXES = ('ANTIGRAVITY_', 'CODEX_', 'OPENCODE_', 'HARNESS_', 'UPWORK_')
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_01_antigravity_cross_project_worktree_commit_uses_bound_workspace_receipt()`
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_02_codex_and_opencode_bound_workspace_resolution_and_handoff()`
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_06_freshness_precedence_and_corrupt_codex_db_isolation()`
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_08_bound_workspace_resolver_dual_repo_handoff_without_loading_gate_modules()`
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_09_codex_rollout_session_meta_cwd_fallback()`
def _agent_env(extra: dict[str, str]) -> dict[str, str]:
	base = {k: v for k, v in os.environ.items() if not k.upper().startswith(_AGENT_ENV_PREFIXES)}
	base.update(extra)
	return base
# @used-by :func:`_seed_harness_worktree()`
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_05_dual_repo_design_proxy_roundtrip_dedup_and_cwd_unwrap()`
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_07_dual_repo_design_rejects_unlisted_participant_and_fresh_harness_beats_stale_client()`
def _git(repo: Path, *args: str) -> None:
	subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_01_antigravity_cross_project_worktree_commit_uses_bound_workspace_receipt()`
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_02_codex_and_opencode_bound_workspace_resolution_and_handoff()`
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_03_pre_tool_use_cwd_cross_repo_scoping_and_isolation()`
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_05_dual_repo_design_proxy_roundtrip_dedup_and_cwd_unwrap()`
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_06_freshness_precedence_and_corrupt_codex_db_isolation()`
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_07_dual_repo_design_rejects_unlisted_participant_and_fresh_harness_beats_stale_client()`
def _record(root: Path, prep: dict, *, parent_id: str=_PARENT_ID, result: str='approved', outcome: str='grounded', participants_ok: bool=True, findings: list | None=None) -> dict:
	from Df.Harness.Arch.ReviewStore import ReviewStore
	verdict = {'schema_version': 1, 'review_mode': 'falsifier', 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'result': result, 'summary': 'Verified.', 'pattern_checks': [{'pattern': 'Specification', 'category': 'Behavioral', 'participants_verified': participants_ok, 'overengineering_risk': 'low', 'outcome': outcome, 'evidence': 'Checked.'}], 'findings': [] if None is findings else findings}
	raw = json.dumps(verdict).encode('utf-8')
	return ReviewStore(root, auth_fn=lambda *a, **kw: {'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'ok'}).record_review(raw, parent_id=parent_id, reviewer_id=_REVIEWER_ID)
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_01_antigravity_cross_project_worktree_commit_uses_bound_workspace_receipt()`
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_02_codex_and_opencode_bound_workspace_resolution_and_handoff()`
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_03_pre_tool_use_cwd_cross_repo_scoping_and_isolation()`
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_04_tempdir_isolation_blocks_host_bound_workspace_leakage()`
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_05_dual_repo_design_proxy_roundtrip_dedup_and_cwd_unwrap()`
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_06_freshness_precedence_and_corrupt_codex_db_isolation()`
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_07_dual_repo_design_rejects_unlisted_participant_and_fresh_harness_beats_stale_client()`
def _seed_harness_worktree(base: Path) -> tuple[Path, Path, Path]:
	h_root = base / 'harness'
	h_code = h_root / '\u2c0f/\u227b/\u2655/\u26ef'
	h_code.mkdir(parents=True, exist_ok=True)
	_git(h_code, 'init', '-b', 'main')
	_git(h_code, 'config', 'user.email', 'test@example.com')
	_git(h_code, 'config', 'user.name', 'Test')
	_git(h_code, 'remote', 'add', 'origin', 'https://github.com/dmitry-ai/harness.git')
	(h_code / 'rules').mkdir(parents=True, exist_ok=True)
	(h_code / 'rules/12-architecture.md').write_text('# Architecture\n', encoding='utf-8')
	(h_code / 'scripts').mkdir(parents=True, exist_ok=True)
	(h_code / 'scripts/mod_a.py').write_text('class OldSpec:\n\tpass\n', encoding='utf-8', newline='\n')
	_git(h_code, 'add', '.')
	_git(h_code, 'commit', '-m', 'init')
	wt = h_root / '\ua616/data/worktrees/fix-703'
	_git(h_code, 'worktree', 'add', '-b', 'task/fix-703', str(wt))
	(wt / 'scripts/mod_a.py').write_text('class NewSpec:\n\tdef ok(self) -> bool:\n\t\treturn True\n', encoding='utf-8', newline='\n')
	_git(wt, 'add', 'scripts/mod_a.py')
	return (h_root, h_code, wt)
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_01_antigravity_cross_project_worktree_commit_uses_bound_workspace_receipt()`
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_02_codex_and_opencode_bound_workspace_resolution_and_handoff()`
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_03_pre_tool_use_cwd_cross_repo_scoping_and_isolation()`
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_05_dual_repo_design_proxy_roundtrip_dedup_and_cwd_unwrap()`
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_06_freshness_precedence_and_corrupt_codex_db_isolation()`
# @used-by :meth:`CrossProjectWorktreeArchIndexTests.test_07_dual_repo_design_rejects_unlisted_participant_and_fresh_harness_beats_stale_client()`
def _spec_text() -> str:
	return '- **Pattern:** `Specification`\n- **Category:** `Behavioral`\n- **Intent:** Scope verification.\n- **Participants:** `NewSpec`\n- **Collaboration:** Evaluates `scripts/mod_a.py`.\n- **Consequences:** Scoped cleanly.\n'
class CrossProjectWorktreeArchIndexTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_antigravity_cross_project_worktree_commit_uses_bound_workspace_receipt(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			h_root, _, wt = _seed_harness_worktree(base)
			client_proj = base / 'clients/ngp'
			client_proj.mkdir(parents=True)
			ag_be = base / 'ag_home/.gemini/antigravity'
			ag_be.mkdir(parents=True)
			with closing(sqlite3.connect(ag_be / 'conversation_summaries.db')) as conn:
				conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT PRIMARY KEY, workspace_uris TEXT, project_id TEXT)')
				conn.execute('INSERT INTO conversation_summaries VALUES (?, ?, ?)', (_PARENT_ID, json.dumps([client_proj.as_uri()]), None))
				conn.commit()
			env = _agent_env({'ANTIGRAVITY_CONVERSATION_ID': _PARENT_ID, 'ANTIGRAVITY_APP_DATA_DIR': str(ag_be)})
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root), patch.dict(os.environ, env, clear=True):
				p_foreign = ReviewStore.prepare_package(client_proj, _PARENT_ID, kind='design', spec_text=_spec_text(), issue_url='https://github.com/national-glass-partitions/s/issues/9')
				_record(client_proj, p_foreign, result='needs_changes', outcome='pattern_washing', participants_ok=False, findings=[{'id': 'NGP-1', 'violation_class': 'other', 'severity': 'significant', 'target': 'scripts/mod_a.py', 'description': 'Foreign client finding.', 'status': 'open'}])
				p_ok = ReviewStore.prepare_package(client_proj, _PARENT_ID, kind='code_diff', spec_text=_spec_text(), repo=wt, files=['scripts/mod_a.py'], issue_url='https://github.com/dmitry-ai/harness/issues/703')
				_record(client_proj, p_ok, result='approved')
				self.assertEqual([], Enforcement().verify_staged(wt, ['scripts/mod_a.py'], use_index=True))
				_record(client_proj, p_ok, result='needs_changes', outcome='pattern_washing', participants_ok=False, findings=[{'id': 'HARN-1', 'violation_class': 'other', 'severity': 'significant', 'target': 'scripts/mod_a.py', 'description': 'Blocking harness finding.', 'status': 'open'}])
				errs = Enforcement().verify_staged(wt, ['scripts/mod_a.py'], use_index=True)
				self.assertTrue(any(('HARN-1' in e for e in errs)), errs)
	# @used-by :mod:`unittest`
	def test_02_codex_and_opencode_bound_workspace_resolution_and_handoff(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			h_root, _, wt = _seed_harness_worktree(base)
			launcher, client_proj = (base / 'launcher', base / 'clients/handed')
			(launcher / '\ua616/data/turns').mkdir(parents=True)
			client_proj.mkdir(parents=True)
			ActiveTurnPointer.write(launcher / '\ua616/data/turns', _PARENT_ID, {'canon_root': str(launcher), 'handoff_target_root': str(client_proj), 'role': 'primary', 'turn_key': 'tk1'})
			cx_home = base / 'codex_home'
			cx_home.mkdir(parents=True)
			with closing(sqlite3.connect(cx_home / 'state_5.sqlite')) as conn:
				conn.execute('CREATE TABLE threads (id TEXT PRIMARY KEY, rollout_path TEXT, cwd TEXT)')
				conn.execute('INSERT INTO threads VALUES (?, ?, ?)', (_PARENT_ID, '', str(launcher)))
				conn.commit()
			oc_db = base / 'opencode/opencode.db'
			oc_db.parent.mkdir(parents=True)
			oc_sid = 'ses_abc12345'
			with closing(sqlite3.connect(oc_db)) as conn:
				conn.execute('CREATE TABLE session_v2 (id TEXT PRIMARY KEY, parent_id TEXT, directory TEXT)')
				conn.execute('INSERT INTO session_v2 VALUES (?, ?, ?)', (oc_sid, None, str(client_proj)))
				conn.commit()
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root):
				p_ok = ReviewStore.prepare_package(client_proj, _PARENT_ID, kind='code_diff', spec_text=_spec_text(), repo=wt, files=['scripts/mod_a.py'], issue_url='https://github.com/dmitry-ai/harness/issues/703')
				_record(client_proj, p_ok, result='approved')
				with patch.dict(os.environ, _agent_env({'CODEX_HOME': str(cx_home), 'CODEX_THREAD_ID': _PARENT_ID}), clear=True):
					self.assertEqual([], Enforcement().verify_staged(wt, ['scripts/mod_a.py'], use_index=True))
				with patch.dict(os.environ, _agent_env({'OPENCODE_DB_PATH': str(oc_db), 'OPENCODE_SESSION_ID': oc_sid}), clear=True):
					self.assertEqual([], Enforcement().verify_staged(wt, ['scripts/mod_a.py'], use_index=True))
	# @used-by :mod:`unittest`
	def test_03_pre_tool_use_cwd_cross_repo_scoping_and_isolation(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			h_root, _, wt = _seed_harness_worktree(base)
			client_proj = base / 'clients/ngp'
			client_proj.mkdir(parents=True)
			target_f = wt / 'scripts/mod_a.py'
			new_src = 'class NewSpec:\n\tdef ok(self) -> bool:\n\t\treturn True\n'
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root):
				_record(client_proj, ReviewStore.prepare_package(client_proj, _PARENT_ID, kind='design', spec_text=_spec_text()), result='approved')
				p_ok = ReviewStore.prepare_package(client_proj, _PARENT_ID, kind='code_diff', spec_text=_spec_text(), repo=wt, files=['scripts/mod_a.py'], issue_url='https://github.com/dmitry-ai/harness/issues/703')
				_record(client_proj, p_ok, result='needs_changes', outcome='pattern_washing', participants_ok=False, findings=[{'id': 'HARN-2', 'violation_class': 'other', 'severity': 'significant', 'target': 'scripts/mod_a.py', 'description': 'Must fix.', 'status': 'open'}])
				with patch.object(subprocess, 'run', wraps=subprocess.run) as spy:
					msg = Enforcement.evaluate_pre_tool_use('write_file', {'Path': str(target_f), 'Content': new_src}, {'cwd': str(client_proj), 'conversationId': '99999999-9999-4999-8999-999999999999'})
					self.assertIsNotNone(msg)
					self.assertIn('HARN-2', msg or '')
					self.assertEqual(0, spy.call_count)
	# @used-by :mod:`unittest`
	def test_04_tempdir_isolation_blocks_host_bound_workspace_leakage(self) -> None:
		from Df.Harness.Arch.BoundWorkspaceResolver import BoundWorkspaceResolver
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			h_root, _, wt = _seed_harness_worktree(base)
			fake_host = Path('C:/nonexistent-host-project-outside-tempdir')
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root), patch.object(BoundWorkspaceResolver, 'resolve_roots', return_value=[fake_host]):
				errs = Enforcement().verify_staged(wt, ['scripts/mod_a.py'], use_index=True, conversation_id=_PARENT_ID)
				self.assertTrue(any(('lacks a matching approved' in e for e in errs)), errs)
	# @used-by :mod:`unittest`
	def test_05_dual_repo_design_proxy_roundtrip_dedup_and_cwd_unwrap(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			h_root, _, wt = _seed_harness_worktree(base)
			dual_ws = base / 'dual_proj'
			# 2026-12-14 "Implement ReviewStorageRouter and route ReviewStore to owning storage_root": https://github.com/dmitry-ai/harness/issues/722
			(dual_ws / '_/\ua616/data/arch-reviews/packages').mkdir(parents=True)
			(dual_ws / 'code').mkdir(parents=True)
			dual_pkg = dual_ws / '_/\ua616/data/arch-reviews/packages/design-dual.json'
			dual_pkg.write_text(json.dumps({'subject_kind': 'design', 'declared_participants': ['NewSpec'], 'issue_url': 'https://github.com/dmitry-ai/harness/issues/703'}), encoding='utf-8')
			(dual_ws / '_/\ua616/data/arch-reviews/index.json').write_text(json.dumps({'approved_subjects': {'s1': {'kind': 'design', 'package': '_/\ua616/data/arch-reviews/packages/design-dual.json', 'issue_url': 'https://github.com/dmitry-ai/harness/issues/703'}}, 'open_findings': [{'id': 'DUAL-1', 'status': 'open', 'severity': 'minor', 'issue_url': 'https://github.com/dmitry-ai/harness/issues/703', 'target': 'scripts/mod_a.py', 'description': 'Minor.'}]}), encoding='utf-8')
			merged, roots = RepoReceiptSpecification().load_scoped_index(wt, [], extra_cross_roots=(dual_ws, dual_ws / '_', dual_ws / 'code'))
			self.assertIn(dual_ws.resolve(), roots)
			self.assertNotIn((dual_ws / '_').resolve(), roots)
			self.assertEqual(1, len(merged['open_findings']), merged['open_findings'])
			(wt / 'scripts/mod_a.py').write_text('# https://github.com/dmitry-ai/harness/issues/703\nclass RogueUnlisted:\n\tpass\n', encoding='utf-8', newline='\n')
			_git(wt, 'add', 'scripts/mod_a.py')
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root):
				p_des = ReviewStore.prepare_package(dual_ws, _PARENT_ID, kind='design', spec_text=_spec_text(), repo=wt, issue_url='https://github.com/dmitry-ai/harness/issues/703')
				_record(dual_ws, p_des, result='approved')
				rogue_errs = Enforcement().verify_staged(wt, ['scripts/mod_a.py'], use_index=True, conversation_id=None)
				self.assertTrue(rogue_errs)
				merged_ok, roots_ok = RepoReceiptSpecification().load_scoped_index(wt, [], extra_cross_roots=(dual_ws / 'code',))
				self.assertTrue(any((rt / next(iter(merged_ok['approved_subjects'].values()))['package']).is_file() for rt in roots_ok))
				denied = Enforcement.evaluate_pre_tool_use('write_file', {'Path': str(wt / 'scripts/rogue_new.py'), 'Content': '# https://github.com/dmitry-ai/harness/issues/703\nclass RogueUnlisted:\n\tpass\n'}, {'cwd': str(dual_ws / 'code')})
				self.assertIsNotNone(denied)
	# @used-by :mod:`unittest`
	def test_06_freshness_precedence_and_corrupt_codex_db_isolation(self) -> None:
		from Df.Harness.Arch.BoundWorkspaceResolver import BoundWorkspaceResolver
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			h_root, _, wt = _seed_harness_worktree(base)
			launcher, handoff = (base / 'launcher', base / 'handoff')
			(launcher / '\ua616/data/turns').mkdir(parents=True)
			handoff.mkdir(parents=True)
			(launcher / '\ua616/data/arch-reviews').mkdir(parents=True)
			(launcher / '\ua616/data/arch-reviews/index.json').write_text(json.dumps({'approved_modules': {'dmitry-ai/harness::scripts/mod_a.py': {'sha256': '0' * 64, 'issue_url': 'https://github.com/dmitry-ai/harness/issues/703', 'recorded_at': '2020-01-01T00:00:00+00:00'}}}), encoding='utf-8')
			ActiveTurnPointer.write(launcher / '\ua616/data/turns', _PARENT_ID, {'canon_root': str(launcher), 'handoff_target_root': str(handoff), 'role': 'primary', 'turn_key': 'tk1'})
			cx_home = base / 'codex_home'
			cx_home.mkdir(parents=True)
			(cx_home / 'state_1.sqlite').write_text('not-a-sqlite-db', encoding='utf-8')
			with closing(sqlite3.connect(cx_home / 'state_5.sqlite')) as conn:
				conn.execute('CREATE TABLE threads (id TEXT PRIMARY KEY, rollout_path TEXT, cwd TEXT)')
				conn.execute('INSERT INTO threads VALUES (?, ?, ?)', (_PARENT_ID, '', str(launcher)))
				conn.commit()
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root), patch.dict(os.environ, _agent_env({'CODEX_HOME': str(cx_home), 'CODEX_THREAD_ID': _PARENT_ID}), clear=True):
				p_fresh = ReviewStore.prepare_package(handoff, _PARENT_ID, kind='code_diff', spec_text=_spec_text(), repo=wt, files=['scripts/mod_a.py'], issue_url='https://github.com/dmitry-ai/harness/issues/703')
				_record(handoff, p_fresh, result='approved')
				self.assertEqual([handoff.resolve(), launcher.resolve()], BoundWorkspaceResolver.resolve_roots(_PARENT_ID))
				self.assertEqual([], Enforcement().verify_staged(wt, ['scripts/mod_a.py'], use_index=True))
	# @used-by :mod:`unittest`
	def test_07_dual_repo_design_rejects_unlisted_participant_and_fresh_harness_beats_stale_client(self) -> None:
		from Df.Harness.Arch.BoundWorkspaceResolver import BoundWorkspaceResolver
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			h_root, _, wt = _seed_harness_worktree(base)
			stale_client = base / 'stale_client'
			(stale_client / '\ua616/data/arch-reviews').mkdir(parents=True)
			(stale_client / '\ua616/data/arch-reviews/index.json').write_text(json.dumps({'approved_modules': {'dmitry-ai/harness::scripts/mod_a.py': {'sha256': '0' * 64, 'issue_url': 'https://github.com/dmitry-ai/harness/issues/703', 'recorded_at': '2020-01-01T00:00:00+00:00'}}}), encoding='utf-8')
			p_h = ReviewStore.prepare_package(h_root, _PARENT_ID, kind='code_diff', spec_text=_spec_text(), repo=wt, files=['scripts/mod_a.py'], issue_url='https://github.com/dmitry-ai/harness/issues/703')
			_record(h_root, p_h, result='approved')
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root), patch.object(BoundWorkspaceResolver, 'resolve_roots', return_value=[stale_client]):
				self.assertEqual([], Enforcement().verify_staged(wt, ['scripts/mod_a.py'], use_index=True, conversation_id=_PARENT_ID))
			dual_ws = base / 'dual_check'
			(dual_ws / '_/\ua616/data').mkdir(parents=True)
			with patch.object(RepoReceiptSpecification, 'harness_arch_root', return_value=h_root), patch.object(BoundWorkspaceResolver, 'resolve_roots', return_value=[dual_ws]):
				p_des = ReviewStore.prepare_package(dual_ws, _PARENT_ID, kind='design', spec_text=_spec_text(), repo=wt, issue_url='https://github.com/dmitry-ai/harness/issues/703')
				_record(dual_ws, p_des, result='approved')
				(wt / 'scripts/mod_a.py').write_text('# https://github.com/dmitry-ai/harness/issues/703\nclass UnlistedRogue:\n\tpass\n', encoding='utf-8', newline='\n')
				_git(wt, 'add', 'scripts/mod_a.py')
				errs = Enforcement().verify_staged(wt, ['scripts/mod_a.py'], use_index=True, conversation_id=_PARENT_ID)
				self.assertTrue(any(('NewSpec' in e or 'Participants' in e or 'Pattern-washing' in e for e in errs)), errs)
	# @used-by :mod:`unittest`
	def test_08_bound_workspace_resolver_dual_repo_handoff_without_loading_gate_modules(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			dual_launcher = base / 'dual_launcher'
			(dual_launcher / '_/\ua616/data/turns').mkdir(parents=True)
			(dual_launcher / 'code').mkdir(parents=True)
			target = base / 'target_proj'
			target.mkdir(parents=True)
			oc_sid = 'ses_dual1234'
			(dual_launcher / '_/\ua616/data/turns' / f'{oc_sid}-active-context.json').write_text(json.dumps({'conversation_id': oc_sid, 'handoff_target_root': str(target)}), encoding='utf-8')
			oc_db = base / 'opencode/opencode.db'
			oc_db.parent.mkdir(parents=True)
			with closing(sqlite3.connect(oc_db)) as conn:
				conn.execute('CREATE TABLE session_v2 (id TEXT PRIMARY KEY, parent_id TEXT, directory TEXT)')
				conn.execute('INSERT INTO session_v2 VALUES (?, ?, ?)', (oc_sid, None, str(dual_launcher / 'code')))
				conn.commit()
			probe = (
				f'import json, sys; sys.path.insert(0, {str(SCRIPTS)!r}); '
				'from Df.Harness.Arch.BoundWorkspaceResolver import BoundWorkspaceResolver; '
				f'roots = [str(p) for p in BoundWorkspaceResolver.resolve_roots({oc_sid!r})]; '
				"gate_mods = [m for m in sys.modules if m.startswith('Df.Harness.Gate')]; "
				"print(json.dumps({'roots': roots, 'gate_mods': gate_mods}))"
			)
			proc = subprocess.run([sys.executable, '-c', probe], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=_agent_env({'OPENCODE_DB_PATH': str(oc_db), 'OPENCODE_SESSION_ID': oc_sid}), timeout=30, check=True)
			out = json.loads(proc.stdout.strip())
			self.assertEqual([], out['gate_mods'])
			self.assertEqual([str(target.resolve()), str(dual_launcher.resolve()), str((dual_launcher / 'code').resolve())], out['roots'])
	# @used-by :mod:`unittest`
	def test_09_codex_rollout_session_meta_cwd_fallback(self) -> None:
		from Df.Harness.Arch.BoundWorkspaceResolver import BoundWorkspaceResolver
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			client_proj = base / 'clients/cx_rollout'
			client_proj.mkdir(parents=True)
			cx_home = base / 'codex_home'
			rollout = cx_home / 'sessions/rollout.jsonl'
			rollout.parent.mkdir(parents=True)
			rollout.write_text(json.dumps({'type': 'session_meta', 'payload': {'id': _PARENT_ID, 'cwd': str(client_proj)}}) + '\n', encoding='utf-8')
			with closing(sqlite3.connect(cx_home / 'state_5.sqlite')) as conn:
				conn.execute('CREATE TABLE threads (id TEXT PRIMARY KEY, rollout_path TEXT, cwd TEXT)')
				conn.execute('INSERT INTO threads VALUES (?, ?, ?)', (_PARENT_ID, str(rollout), ''))
				conn.commit()
			with patch.dict(os.environ, _agent_env({'CODEX_HOME': str(cx_home), 'CODEX_THREAD_ID': _PARENT_ID}), clear=True):
				self.assertEqual([client_proj.resolve()], BoundWorkspaceResolver.resolve_roots(_PARENT_ID))
if '__main__' == __name__:
	unittest.main()