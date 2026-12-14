# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Enforce fail-fast parent requirement in Service and Git gates": https://github.com/dmitry-ai/harness/issues/750
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import argparse
import json
import os
import subprocess
import sys
import tempfile
import unittest
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
_REPO = 'dmitry-ai/harness'
_SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
if str(_SCRIPTS) not in sys.path:
	sys.path.insert(0, str(_SCRIPTS))
# @used-by :func:`_init_tracked_repo()`
# @used-by :meth:`FailFastParentRequirementGuardTests.test_03_pre_commit_and_worktree_land_block_unparented_multi_issue_turn_commit()`
# @used-by :meth:`FailFastParentRequirementGuardTests.test_06_r1_f3_f4_fetch_uncommitted_doc5_second_commit_and_subagent_walk()`
def _git(repo: Path, *args: str) -> None:
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=False, creationflags=_NO_WINDOW)
	if 0 != proc.returncode:
		raise AssertionError(f'git {args} failed: {proc.stderr or proc.stdout}')
# @used-by :meth:`FailFastParentRequirementGuardTests.test_01_create_blocks_unparented_replacement_of_child_issue_and_preserves_dirty_gate()`
# @used-by :meth:`FailFastParentRequirementGuardTests.test_02_create_blocks_active_not_planned_slot_overlap_and_admits_root_problem_or_closed_parent()`
# @used-by :meth:`FailFastParentRequirementGuardTests.test_03_pre_commit_and_worktree_land_block_unparented_multi_issue_turn_commit()`
# @used-by :meth:`FailFastParentRequirementGuardTests.test_04_single_root_fix_with_deferred_doc5_problem_and_foreign_turn_stay_unblocked()`
# @used-by :meth:`FailFastParentRequirementGuardTests.test_05_r1_f1_f2_f5_github_issues_closed_parent_fence_and_linked_refusal()`
# @used-by :meth:`FailFastParentRequirementGuardTests.test_06_r1_f3_f4_fetch_uncommitted_doc5_second_commit_and_subagent_walk()`
def _init_tracked_repo(base: Path) -> tuple[Path, Path, Path]:
	proj = base / 'proj'
	repo = proj / 'code'
	turns_dir = proj / '\ua616/data/turns'
	repo.mkdir(parents=True)
	turns_dir.mkdir(parents=True)
	(proj / '.agents').mkdir(parents=True)
	_git(repo, 'init', '-q', '-b', 'main')
	_git(repo, 'config', 'user.email', 'test@example.com')
	_git(repo, 'config', 'user.name', 'Test')
	_git(repo, 'remote', 'add', 'origin', f'https://github.com/{_REPO}.git')
	(repo / 'app.py').write_text('def f() -> int:\n\treturn 1\n', encoding='utf-8')
	_git(repo, 'add', 'app.py')
	_git(repo, 'commit', '-q', '--no-verify', '-m', 'init')
	return (proj, repo, turns_dir)
# @used-by :meth:`FailFastParentRequirementGuardTests.test_05_r1_f1_f2_f5_github_issues_closed_parent_fence_and_linked_refusal()`
def _mk_dir_link(link: Path, target: Path) -> None:
	if 'win32' == sys.platform:
		subprocess.run(['cmd', '/c', 'mklink', '/J', str(link), str(target)], stdin=subprocess.DEVNULL, capture_output=True, timeout=15, check=True, creationflags=_NO_WINDOW)
	else:
		link.symlink_to(target, target_is_directory=True)
# @used-by :meth:`FailFastParentRequirementGuardTests.test_01_create_blocks_unparented_replacement_of_child_issue_and_preserves_dirty_gate()`
# @used-by :meth:`FailFastParentRequirementGuardTests.test_02_create_blocks_active_not_planned_slot_overlap_and_admits_root_problem_or_closed_parent()`
# @used-by :meth:`FailFastParentRequirementGuardTests.test_03_pre_commit_and_worktree_land_block_unparented_multi_issue_turn_commit()`
# @used-by :meth:`FailFastParentRequirementGuardTests.test_04_single_root_fix_with_deferred_doc5_problem_and_foreign_turn_stay_unblocked()`
# @used-by :meth:`FailFastParentRequirementGuardTests.test_05_r1_f1_f2_f5_github_issues_closed_parent_fence_and_linked_refusal()`
# @used-by :meth:`FailFastParentRequirementGuardTests.test_06_r1_f3_f4_fetch_uncommitted_doc5_second_commit_and_subagent_walk()`
# @used-by :meth:`FailFastParentRequirementGuardTests.test_07_r2_f6_f2_no_local_clone_and_consumable_backed_parent_without_project_root()`
def _seed_issue(proj: Path, num: int, *, body: str='## Problem\n\nDetails.\n', parent_number: int | None=None, state: str='open', design_mode: str | None=None) -> str:
	url = f'https://github.com/{_REPO}/issues/{num}'
	ev_dir = proj / '\ua616/KB/Evidence/GitHub/dmitry-ai__harness'
	ev_dir.mkdir(parents=True, exist_ok=True)
	eff_body = f'Parent: [Issue #{parent_number}](https://github.com/{_REPO}/issues/{parent_number})  \n\n{body}' if None is not parent_number else body
	if design_mode:
		eff_body = f'Status: {design_mode}\n\n{eff_body}'
	rec = {'html_url': url, 'issue': {'body': eff_body, 'html_url': url, 'number': num, 'state': state, 'title': f'Issue {num}'}, 'number': num, 'parent_number': parent_number, 'repo': _REPO, 'state': state}
	(ev_dir / f'issue-{num}.json').write_text(json.dumps(rec, indent='\t'), encoding='utf-8')
	return url
# @used-by :meth:`FailFastParentRequirementGuardTests.test_03_pre_commit_and_worktree_land_block_unparented_multi_issue_turn_commit()`
# @used-by :meth:`FailFastParentRequirementGuardTests.test_04_single_root_fix_with_deferred_doc5_problem_and_foreign_turn_stay_unblocked()`
# @used-by :meth:`FailFastParentRequirementGuardTests.test_06_r1_f3_f4_fetch_uncommitted_doc5_second_commit_and_subagent_walk()`
def _seed_open_turn(turns_dir: Path, tk: str, cid: str, start_ts: str, receipts: list[dict]) -> None:
	from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
	(turns_dir / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'key': tk, 'started_at': start_ts, 'status': 'open'}), encoding='utf-8')
	rf = turns_dir / ExecutionReceiptRepository.RECEIPT_FILENAME
	lines = [json.dumps({'conversation_id': cid, 'exit_code': 0, 'kind': 'issue_action', 'repo': _REPO, 'ts': start_ts, 'turn_key': tk, **rec}) for rec in receipts]
	with rf.open('a', encoding='utf-8') as fh:
		fh.write('\n'.join(lines) + '\n')
class FailFastParentRequirementGuardTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_create_blocks_unparented_replacement_of_child_issue_and_preserves_dirty_gate(self) -> None:
		from Df.Harness.Issue.Service import Service
		from agent_tools.github_issue import build_parser
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, repo, _ = _init_tracked_repo(base)
			_seed_issue(proj, 700)
			_seed_issue(proj, 701, parent_number=700, state='closed')
			body_f = base / 'body.md'
			body_f.write_text('## Problem\n\nSupersedes #701 with cleaner convergence guard.  \n', encoding='utf-8')
			dumped, calls = ([], [])
			svc = Service(api_fn=lambda ep, **kw: calls.append((ep, kw)) or {})
			args_no_p = argparse.Namespace(body_file=str(body_f), consume_input=False, labels=None, parent=None, project_root=str(proj), repo=_REPO, repo_root=str(repo), target_locale='en-US', title='Replace #701 with cleaner guard', title_file=None)
			with patch.object(Service, '_Service__dump', side_effect=dumped.append):
				rc = svc.cmd_create(args_no_p)
			self.assertEqual(2, rc, dumped)
			self.assertEqual('pre_flight_parent_required', dumped[-1]['stage'], dumped[-1])
			self.assertEqual(700, dumped[-1]['required_parent'], dumped[-1])
			self.assertEqual([], calls)
			args_with_p = argparse.Namespace(**{**vars(args_no_p), 'parent': '700'})
			with patch.object(Service, '_Service__dump', side_effect=dumped.append), patch.object(Service, 'run_verified_mutation', return_value=0) as m_mut:
				self.assertEqual(0, svc.cmd_create(args_with_p))
				self.assertEqual(1, m_mut.call_count)
			(repo / 'app.py').write_text('def f() -> int:\n\treturn 2\n', encoding='utf-8')
			body_clean = base / 'root.md'
			body_clean.write_text('## Problem\n\nUnrelated defect in app.py.  \n', encoding='utf-8')
			args_dirty = argparse.Namespace(**{**vars(args_no_p), 'body_file': str(body_clean), 'title': 'Unrelated root defect'})
			with patch.object(Service, '_Service__dump', side_effect=dumped.append):
				self.assertEqual(2, svc.cmd_create(args_dirty))
			self.assertEqual('pre_flight_issue_first', dumped[-1]['stage'], dumped[-1])
			self.assertFalse(any(('--root-problem' in act.option_strings for act in build_parser()._subparsers._group_actions[0].choices['create']._actions)))
	# @used-by :mod:`unittest`
	def test_02_create_blocks_active_not_planned_slot_overlap_and_admits_root_problem_or_closed_parent(self) -> None:
		from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
		from Df.Harness.Issue.Service import Service
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, repo, _ = _init_tracked_repo(base)
			u700 = _seed_issue(proj, 700, state='open')
			u701 = _seed_issue(proj, 701, parent_number=700, state='closed')
			idx_p = ReviewIndexRepository.index_path(proj)
			idx_p.parent.mkdir(parents=True, exist_ok=True)
			idx_p.write_text(json.dumps({'not_planned_replacements': {u700.lower(): [{'archived_at': '2026-12-14T10:00:00+00:00', 'issue_url': u701.lower(), 'modules': ['scripts/Df/Harness/Arch/ConvergenceLedger.py'], 'parent_url': u700.lower()}]}}), encoding='utf-8')
			svc, dumped = (Service(api_fn=lambda *a, **k: {}), [])
			body_hit = base / 'hit.md'
			body_hit.write_text('## Problem\n\nFix `ConvergenceLedger.py` state transition bug.  \n', encoding='utf-8')
			args_hit = argparse.Namespace(body_file=str(body_hit), consume_input=False, labels=None, parent=None, project_root=str(proj), repo=_REPO, repo_root=str(repo), target_locale='en-US', title='Fix convergence ledger transition', title_file=None)
			with patch.object(Service, '_Service__dump', side_effect=dumped.append):
				self.assertEqual(2, svc.cmd_create(args_hit))
			self.assertEqual('pre_flight_parent_required', dumped[-1]['stage'], dumped[-1])
			self.assertEqual(u700.lower(), dumped[-1]['parent_url'], dumped[-1])
			body_root = base / 'root.md'
			body_root.write_text('## Problem\n\nUnrelated root defect in `Evaluator.py`.  \n', encoding='utf-8')
			args_root = argparse.Namespace(**{**vars(args_hit), 'body_file': str(body_root), 'title': 'Fix evaluator scope tracking'})
			with patch.object(Service, '_Service__dump', side_effect=dumped.append), patch.object(Service, 'run_verified_mutation', return_value=0) as m_root:
				self.assertEqual(0, svc.cmd_create(args_root))
				self.assertEqual(1, m_root.call_count)
			_seed_issue(proj, 700, state='closed')
			with patch.object(Service, '_Service__dump', side_effect=dumped.append), patch.object(Service, 'run_verified_mutation', return_value=0) as m_closed:
				self.assertEqual(0, svc.cmd_create(args_hit))
				self.assertEqual(1, m_closed.call_count)
	# @used-by :mod:`unittest`
	def test_03_pre_commit_and_worktree_land_block_unparented_multi_issue_turn_commit(self) -> None:
		from Df.Harness.Git.IssueWorkflowVerifier import IssueWorkflowVerifier
		from Df.Harness.Git.RepoGate import RepoGate
		from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, repo, turns_dir = _init_tracked_repo(base)
			_seed_issue(proj, 700, state='open')
			u701 = _seed_issue(proj, 701, parent_number=700, state='open')
			u702 = _seed_issue(proj, 702, parent_number=None, state='open')
			_seed_open_turn(turns_dir, 'tk-multi', 'conv-1c', '2026-12-14T10:00:00+00:00', [{'action': 'fetch', 'number': 700, 'state': 'open'}, {'action': 'create', 'number': 701, 'parent_number': 700, 'state': 'open'}, {'action': 'create', 'number': 702, 'state': 'open'}])
			wt = proj / '\ua616/data/worktrees/wt-1c'
			_git(repo, 'worktree', 'add', '-b', 'task/wt-1c', str(wt), 'main')
			(wt / 'app.py').write_text(f'# 2026-12-14 "Demo": {u702}\ndef f() -> int:\n\treturn 2\n', encoding='utf-8')
			_git(wt, 'add', 'app.py')
			env = {'ANTIGRAVITY_CONVERSATION_ID': 'conv-1c', 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}
			with patch.dict(os.environ, env, clear=False):
				with self.assertRaises(ValueError) as ctx:
					IssueWorkflowVerifier(RepoGate(wt)).verify(['app.py'], u702)
				self.assertIn('--parent', str(ctx.exception))
				(wt / 'app.py').write_text(f'# 2026-12-14 "Demo": {u701}\ndef f() -> int:\n\treturn 2\n', encoding='utf-8')
				_git(wt, 'add', 'app.py')
				IssueWorkflowVerifier(RepoGate(wt)).verify(['app.py'], u701)
				(wt / 'app.py').write_text(f'# 2026-12-14 "Demo": {u702}\ndef f() -> int:\n\treturn 3\n', encoding='utf-8')
				_git(wt, 'add', 'app.py')
				_git(wt, 'commit', '-q', '--no-verify', '-m', u702)
				err, _, _, _ = WorktreeRebaseVerifier(repo, wt, 'task/wt-1c', 'main', run_tests=False, workers=1).verify()
			self.assertIsNotNone(err)
			self.assertEqual('parent_required', err['stage'], err)
			self.assertIn('--parent', err['error'])
	# @used-by :mod:`unittest`
	def test_04_single_root_fix_with_deferred_doc5_problem_and_foreign_turn_stay_unblocked(self) -> None:
		from Df.Harness.Issue.ParentRequirementSpecification import ParentRequirementSpecification
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, repo, turns_dir = _init_tracked_repo(base)
			u790 = _seed_issue(proj, 790, state='open')
			u800 = _seed_issue(proj, 800, state='open')
			_seed_issue(proj, 801, state='open', design_mode='design_draft')
			_seed_open_turn(turns_dir, 'tk-single', 'conv-single', '2026-12-14T10:00:00+00:00', [{'action': 'create', 'number': 800, 'state': 'open'}, {'action': 'create', 'number': 801, 'state': 'open'}])
			_seed_open_turn(turns_dir, 'tk-foreign', 'conv-other', '2026-12-14T10:00:00+00:00', [{'action': 'fetch', 'number': 790, 'state': 'open'}, {'action': 'create', 'number': 802, 'state': 'open'}])
			env_single = {'ANTIGRAVITY_CONVERSATION_ID': 'conv-single', 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}
			with patch.dict(os.environ, env_single, clear=False):
				self.assertIsNone(ParentRequirementSpecification.check_commit_requires_parent(repo, proj, u800))
			env_other = {'ANTIGRAVITY_CONVERSATION_ID': 'conv-other', 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}
			with patch.dict(os.environ, env_other, clear=False):
				self.assertIsNone(ParentRequirementSpecification.check_commit_requires_parent(repo, proj, u790))
	# @used-by :mod:`unittest`
	def test_05_r1_f1_f2_f5_github_issues_closed_parent_fence_and_linked_refusal(self) -> None:
		from Df.Harness.Issue.ParentRequirementSpecification import ParentRequirementSpecification
		from Df.Harness.Issue.Service import Service
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, repo, turns_dir = _init_tracked_repo(base)
			_seed_issue(proj, 700, state='closed')
			_seed_issue(proj, 701, parent_number=700, state='closed')
			body_f = base / 'closed_ref.md'
			body_f.write_text('## Problem\n\nFollow-up to #701 after parent #700 closed.  \n', encoding='utf-8')
			svc, dumped = (Service(api_fn=lambda *a, **k: {}), [])
			args_cl = argparse.Namespace(body_file=str(body_f), consume_input=False, labels=None, parent=None, project_root=str(proj), repo=_REPO, repo_root=str(repo), target_locale='en-US', title='Follow-up after closed parent', title_file=None)
			with patch.object(Service, '_Service__dump', side_effect=dumped.append), patch.object(Service, 'run_verified_mutation', return_value=0) as m_ok:
				self.assertEqual(0, svc.cmd_create(args_cl))
				self.assertEqual(1, m_ok.call_count)
			_seed_issue(proj, 700, state='open')
			body_fence = base / 'fence.md'
			body_fence.write_text('## Problem\n\n```text\nReplace #701\n```\nUnrelated root defect.  \n', encoding='utf-8')
			args_f = argparse.Namespace(**{**vars(args_cl), 'body_file': str(body_fence), 'title': 'Unrelated root'})
			with patch.object(Service, '_Service__dump', side_effect=dumped.append), patch.object(Service, 'run_verified_mutation', return_value=0) as m_f:
				self.assertEqual(0, svc.cmd_create(args_f))
				self.assertEqual(1, m_f.call_count)
			junc, real_ar, ar_link = (base / 'proj_junc', base / 'ext_arch_reviews', proj / '\ua616/data/arch-reviews')
			_mk_dir_link(junc, proj)
			real_ar.mkdir()
			(real_ar / 'index.json').write_text('{}', encoding='utf-8')
			ar_link.parent.mkdir(parents=True, exist_ok=True)
			_mk_dir_link(ar_link, real_ar)
			for cand_args in (argparse.Namespace(**{**vars(args_f), 'project_root': str(junc)}), args_f):
				with patch.object(Service, '_Service__dump', side_effect=dumped.append):
					self.assertEqual(2, svc.cmd_create(cand_args))
				self.assertEqual('linked_path_refused', dumped[-1].get('reason'), dumped[-1])
			u710 = _seed_issue(proj, 710, state='open')
			u711 = _seed_issue(proj, 711, parent_number=700, state='open')
			(turns_dir / 'tk-gh.json').write_text(json.dumps({'conversation_id': 'conv-gh', 'github_issues': {u710: {'actions': ['create'], 'number': 710, 'repo': _REPO, 'state': 'open'}, u711: {'actions': ['create'], 'number': 711, 'parent_number': 700, 'repo': _REPO, 'state': 'open'}}, 'key': 'tk-gh', 'started_at': '2026-12-14T10:00:00+00:00', 'status': 'open'}), encoding='utf-8')
			with patch.dict(os.environ, {'ANTIGRAVITY_CONVERSATION_ID': 'conv-gh', 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}, clear=False):
				self.assertIsNotNone(ParentRequirementSpecification.check_commit_requires_parent(repo, proj, u710))
	# @used-by :mod:`unittest`
	def test_06_r1_f3_f4_fetch_uncommitted_doc5_second_commit_and_subagent_walk(self) -> None:
		from Df.Harness.Issue.ParentRequirementSpecification import ParentRequirementSpecification
		from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, repo, turns_dir = _init_tracked_repo(base)
			_seed_issue(proj, 500, state='closed')
			u800 = _seed_issue(proj, 800, state='open')
			u801 = _seed_issue(proj, 801, state='open')
			_seed_issue(proj, 802, state='closed')
			ev802 = proj / '\ua616/KB/Evidence/GitHub/dmitry-ai__harness/issue-802.json'
			ev802.write_text(json.dumps({**json.loads(ev802.read_text(encoding='utf-8')), 'state_reason': 'not_planned'}), encoding='utf-8')
			_seed_open_turn(turns_dir, 'tk-live', 'conv-prim', '2026-12-14T10:00:00+00:00', [{'action': 'fetch', 'number': 500, 'state': 'closed'}, {'action': 'create', 'number': 800, 'state': 'open'}, {'action': 'create', 'number': 801, 'state': 'open'}, {'action': 'create', 'number': 802, 'state': 'open'}, {'action': 'close', 'number': 802, 'state': 'closed'}])
			env_p = {'ANTIGRAVITY_CONVERSATION_ID': 'conv-prim', 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}
			with patch.dict(os.environ, env_p, clear=False):
				(repo / 'foreign.py').write_text('x = 1\n', encoding='utf-8')
				_git(repo, 'add', 'foreign.py')
				_git(repo, 'commit', '-q', '--no-verify', '-m', f'https://github.com/{_REPO}/issues/999')
				self.assertIsNone(ParentRequirementSpecification.check_commit_requires_parent(repo, proj, u800))
				(repo / 'app.py').write_text(f'# 2026-12-14 "Demo": {u800}\ndef f() -> int:\n\treturn 9\n', encoding='utf-8')
				_git(repo, 'add', 'app.py')
				_git(repo, 'commit', '-q', '--no-verify', '-m', u800)
				self.assertIsNotNone(ParentRequirementSpecification.check_commit_requires_parent(repo, proj, u801))
			ag_dir = base / 'ag_data'
			ag_dir.mkdir()
			env_sub = {'ANTIGRAVITY_ACCOUNT': '', 'ANTIGRAVITY_APP_DATA_DIR': str(ag_dir), 'ANTIGRAVITY_CONVERSATION_ID': 'conv-child', 'CODEX_HOME': '', 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}
			with patch.dict(os.environ, env_sub, clear=False), patch.object(TurnScopeResolver, 'resolve_primary_cid', return_value='conv-prim'):
				self.assertIsNotNone(ParentRequirementSpecification.check_commit_requires_parent(repo, proj, u801))
	# @used-by :mod:`unittest`
	def test_07_r2_f6_f2_no_local_clone_and_consumable_backed_parent_without_project_root(self) -> None:
		from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
		from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
		from Df.Harness.Issue.Service import Service
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			(proj / '\ua616/data/scratch').mkdir(parents=True)
			u700 = _seed_issue(proj, 700, state='open')
			u701 = _seed_issue(proj, 701, parent_number=700, state='closed')
			idx_p = ReviewIndexRepository.index_path(proj)
			idx_p.parent.mkdir(parents=True, exist_ok=True)
			idx_p.write_text(json.dumps({'not_planned_replacements': {u700.lower(): [{'archived_at': '2026-12-14T10:00:00+00:00', 'issue_url': u701.lower(), 'modules': ['scripts/Df/Harness/Arch/ConvergenceLedger.py'], 'parent_url': u700.lower()}]}}), encoding='utf-8')
			body_ref = proj / '\ua616/data/scratch/ref.md'
			body_ref.write_text('## Problem\n\nSupersedes #701 in remote-only repo.  \n', encoding='utf-8')
			body_mod = proj / '\ua616/data/scratch/mod.md'
			body_mod.write_text('## Problem\n\nFix `ConvergenceLedger.py` transition.  \n', encoding='utf-8')
			svc, dumped = (Service(api_fn=lambda *a, **k: {}), [])
			args_noclone = argparse.Namespace(body_file=str(body_ref), consume_input=False, labels=None, parent=None, project_root=str(proj), repo=_REPO, repo_root=None, target_locale='en-US', title='Replace #701', title_file=None)
			with patch.object(EvidenceWorkspace, 'find_local_code_repo', return_value=None), patch.object(Service, '_Service__dump', side_effect=dumped.append):
				self.assertEqual(2, svc.cmd_create(args_noclone))
				self.assertEqual(700, dumped[-1]['required_parent'], dumped[-1])
				args_mod = argparse.Namespace(**{**vars(args_noclone), 'body_file': str(body_mod), 'title': 'Fix ledger'})
				self.assertEqual(2, svc.cmd_create(args_mod))
				self.assertEqual(u700.lower(), dumped[-1]['parent_url'], dumped[-1])
				args_nop = argparse.Namespace(**{**vars(args_noclone), 'project_root': None})
				self.assertEqual(2, svc.cmd_create(args_nop))
				self.assertEqual(700, dumped[-1]['required_parent'], dumped[-1])
				_seed_issue(proj, 700, state='closed')
				with patch.object(Service, 'run_verified_mutation', return_value=0) as m_cl:
					self.assertEqual(0, svc.cmd_create(args_nop))
					self.assertEqual(1, m_cl.call_count)
				_seed_issue(proj, 700, state='open', design_mode='design_draft')
				with patch.object(Service, 'run_verified_mutation', return_value=0) as m_df:
					self.assertEqual(0, svc.cmd_create(args_nop))
					self.assertEqual(1, m_df.call_count)
if '__main__' == __name__:
	unittest.main()