# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Enforce artifact-hash anti-ping-pong and guarded sibling supersession lifecycle": https://github.com/dmitry-ai/harness/issues/733
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_CONV_A = 'aaaaaaaa-1111-4111-8111-111111111111'
_CONV_B = 'bbbbbbbb-2222-4222-8222-222222222222'
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
_REPO_SLUG = 'dmitry-ai/harness'
_REV_PFX = 'eeeeeeee-5555-4555-8555-5555555555'
# @used-by :func:`_seed_wt_pair()`
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_02_sibling_code_diff_supersedes_only_closed_cleaned_sibling()`
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_03_not_planned_preflight_blocks_worktree_and_enforces_cap()`
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_05_open_sibling_cleaned_not_superseded_and_real_junction_repo_root_refused()`
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_06_r4_unlinked_parent_resolution_junction_root_and_linked_dot_git_refused()`
def _git(cwd: Path, *args: str) -> str:
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(cwd), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=False, creationflags=_NO_WINDOW)
	if 0 != proc.returncode:
		raise AssertionError(f'git {args} failed: {proc.stdout}\n{proc.stderr}')
	return proc.stdout.strip()
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_01_anti_ping_pong_hash_block_and_dead_post_adr_bonus_removed()`
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_02_sibling_code_diff_supersedes_only_closed_cleaned_sibling()`
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_03_not_planned_preflight_blocks_worktree_and_enforces_cap()`
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_04_not_planned_ignores_open_approved_ledger_and_refuses_linked_index()`
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_05_open_sibling_cleaned_not_superseded_and_real_junction_repo_root_refused()`
def _record(proj: Path, prep: dict, rev_idx: int, *, parent_id: str=_CONV_A, result: str='needs_changes', findings: list[dict] | None=None) -> dict:
	from Df.Harness.Arch.ReviewStore import ReviewStore
	ok = 'approved' == result
	check = {'pattern': 'State', 'category': 'Behavioral', 'participants_verified': ok, 'overengineering_risk': 'low', 'outcome': 'grounded' if ok else 'suboptimal_paradigm', 'evidence': 'Checked.'}
	verdict = {'schema_version': 1, 'review_mode': 'falsifier', 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'result': result, 'summary': f'R{rev_idx}.', 'pattern_checks': [check], 'findings': [] if ok else (findings or [])}
	raw = json.dumps(verdict).encode('utf-8')
	return ReviewStore(proj, auth_fn=lambda *_a, **_kw: {'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'ok'}).record_review(raw, parent_id=parent_id, reviewer_id=f'{_REV_PFX}{rev_idx:02d}')
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_02_sibling_code_diff_supersedes_only_closed_cleaned_sibling()`
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_03_not_planned_preflight_blocks_worktree_and_enforces_cap()`
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_04_not_planned_ignores_open_approved_ledger_and_refuses_linked_index()`
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_05_open_sibling_cleaned_not_superseded_and_real_junction_repo_root_refused()`
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_06_r4_unlinked_parent_resolution_junction_root_and_linked_dot_git_refused()`
def _seed_issue_ev(proj: Path, number: int, *, parent_number: int | None=None, state: str='open', state_reason: str | None=None) -> str:
	url = f'https://github.com/{_REPO_SLUG}/issues/{number}'
	ev_dir = proj / '\ua616/KB/Evidence/GitHub/dmitry-ai__harness'
	ev_dir.mkdir(parents=True, exist_ok=True)
	body = f'Parent: [Issue #{parent_number}](https://github.com/{_REPO_SLUG}/issues/{parent_number})\n' if None is not parent_number else 'Root issue.\n'
	rec: dict = {'url': url, 'html_url': url, 'repo': _REPO_SLUG, 'kind': 'issue', 'number': number, 'title': f'Issue {number}', 'state': state, 'state_reason': state_reason, 'body': body}
	if None is not parent_number:
		rec['parent_number'] = parent_number
		rec['parent_url'] = f'https://github.com/{_REPO_SLUG}/issues/{parent_number}'
	(ev_dir / f'issue-{number}.json').write_text(json.dumps(rec), encoding='utf-8')
	return url
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_02_sibling_code_diff_supersedes_only_closed_cleaned_sibling()`
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_03_not_planned_preflight_blocks_worktree_and_enforces_cap()`
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_04_not_planned_ignores_open_approved_ledger_and_refuses_linked_index()`
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_05_open_sibling_cleaned_not_superseded_and_real_junction_repo_root_refused()`
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_06_r4_unlinked_parent_resolution_junction_root_and_linked_dot_git_refused()`
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_07_not_planned_checks_dirty_main_repo_via_repo_is_dirty()`
def _seed_wt_pair(base: Path) -> tuple[Path, Path, Path, Path]:
	proj = base / 'proj'
	repo = proj / 'code'
	(repo / 'src').mkdir(parents=True)
	(repo / 'src/engine.py').write_text('class Engine:\n\tdef run(self) -> int:\n\t\treturn 1\n', encoding='utf-8', newline='\n')
	(repo / 'src/other.py').write_text('class Other:\n\tdef run(self) -> int:\n\t\treturn 1\n', encoding='utf-8', newline='\n')
	_git(repo, 'init', '-b', 'main')
	_git(repo, 'config', 'user.email', 'test@example.com')
	_git(repo, 'config', 'user.name', 'Test User')
	_git(repo, 'remote', 'add', 'origin', f'https://github.com/{_REPO_SLUG}.git')
	_git(repo, 'add', '.')
	_git(repo, 'commit', '--no-verify', '-m', 'init')
	wt_a = (proj / '\ua616/data/worktrees/wt-a').resolve()
	wt_b = (proj / '\ua616/data/worktrees/wt-b').resolve()
	wt_a.parent.mkdir(parents=True, exist_ok=True)
	_git(repo, 'worktree', 'add', '-b', 'task/a', str(wt_a), 'main')
	_git(repo, 'worktree', 'add', '-b', 'task/b', str(wt_b), 'main')
	return (proj.resolve(), repo.resolve(), wt_a, wt_b)
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_01_anti_ping_pong_hash_block_and_dead_post_adr_bonus_removed()`
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_02_sibling_code_diff_supersedes_only_closed_cleaned_sibling()`
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_03_not_planned_preflight_blocks_worktree_and_enforces_cap()`
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_04_not_planned_ignores_open_approved_ledger_and_refuses_linked_index()`
# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_05_open_sibling_cleaned_not_superseded_and_real_junction_repo_root_refused()`
def _spec(note: str, rel: str='src/engine.py', cls_name: str='Engine') -> str:
	return f'- **Pattern:** State  \n- **Category:** Behavioral  \n- **Intent:** {note}  \n- **Participants:** `{rel}` (`{cls_name}`)  \n- **Collaboration:** `{cls_name}.run` updates state ({note}).  \n- **Consequences:** Bounded convergence ({note}).  \n'
class ConvergenceSiblingAndNotPlannedTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_anti_ping_pong_hash_block_and_dead_post_adr_bonus_removed(self) -> None:
		from Df.Harness.Arch.AdrPrecedentStore import AdrPrecedentStore
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		from Df.Harness.Arch.ReviewStore import ReviewStore
		iss = f'https://github.com/{_REPO_SLUG}/issues/733'
		finding = {'id': 'F-1', 'violation_class': 'suboptimal_paradigm', 'rule_id': 'arch-1:suboptimal_paradigm', 'severity': 'significant', 'status': 'open', 'target': 'src/engine.py', 'symbol': 'Engine', 'description': 'Fix Engine.'}
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			spec_v1 = _spec('round 1 identical spec')
			p1 = ReviewStore.prepare_package(proj, _CONV_A, kind='design', spec_text=spec_v1, issue_url=iss)
			_record(proj, p1, 1, findings=[finding])
			with self.assertRaises(ValueError) as ctx:
				ReviewStore.prepare_package(proj, _CONV_A, kind='design', spec_text=spec_v1, issue_url=iss)
			msg = str(ctx.exception)
			self.assertIn('EPISTEMIC-CONVERGENCE-GATE (CONVERGING)', msg)
			self.assertIn('ping-pong', msg.lower())
			self.assertNotIn('HARD_BLOCKED', msg)
			p2 = ReviewStore.prepare_package(proj, _CONV_A, kind='design', spec_text=_spec('round 2 changed spec'), issue_url=iss)
			self.assertTrue(p2['valid'])
			_record(proj, p2, 2, findings=[finding])
			consent = AdrPrecedentStore.verify_user_adr_consent({'requests': [{'id': 'r1', 'native_step': 1, 'text': 'Approve ADR precedent for Engine State.'}], 'clarifications': []})
			art_key = ConvergenceLedger.artifact_key(iss, 'design')
			AdrPrecedentStore.record_precedent(proj, artifact_key=art_key, target='src/engine.py', symbol='Engine', violation_class='suboptimal_paradigm', decision='User explicitly approved Engine State precedent for anti-ping-pong.', issue_url=iss, consent=consent, parent_id=_CONV_A)
			idx = json.loads((proj / '\ua616/data/arch-reviews/index.json').read_text(encoding='utf-8'))
			self.assertNotIn('post_adr_bonus_rounds', idx['convergence_ledgers'][art_key])
			p3 = ReviewStore.prepare_package(proj, _CONV_A, kind='design', spec_text=_spec('round 2 changed spec'), issue_url=iss)
			self.assertTrue(p3['valid'])
	# @used-by :mod:`unittest`
	def test_02_sibling_code_diff_supersedes_only_closed_cleaned_sibling(self) -> None:
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			proj, repo, wt_a, wt_b = _seed_wt_pair(Path(td).resolve())
			_seed_issue_ev(proj, 700)
			_seed_issue_ev(proj, 799)
			u701 = _seed_issue_ev(proj, 701, parent_number=700, state='open')
			u702 = _seed_issue_ev(proj, 702, parent_number=700, state='open')
			u703 = _seed_issue_ev(proj, 703, parent_number=799, state='closed', state_reason='not_planned')
			p_a = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec('a1'), repo=wt_a, files=['src/engine.py', 'src/other.py'], issue_url=u701)
			_record(proj, p_a, 1, parent_id=_CONV_A, findings=[
				{'id': 'SIB-COVERED', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'src/engine.py', 'description': 'Covered.'},
				{'id': 'SIB-UNCOV', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'src/other.py', 'description': 'Uncovered.'},
			])
			p_for = ReviewStore.prepare_package(proj, _CONV_B, kind='code_diff', spec_text=_spec('foreign'), repo=wt_a, files=['src/engine.py'], issue_url=u701)
			_record(proj, p_for, 2, parent_id=_CONV_B, findings=[{'id': 'FOR-OWNER', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'src/engine.py', 'description': 'Foreign owner.'}])
			p_diff = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec('diff parent'), repo=wt_a, files=['src/engine.py'], issue_url=u703)
			_record(proj, p_diff, 3, parent_id=_CONV_A, findings=[{'id': 'DIFF-PARENT', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'src/engine.py', 'description': 'Different parent.'}])
			p_b1 = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec('b1 while 701 active'), repo=wt_b, files=['src/engine.py'], issue_url=u702)
			_record(proj, p_b1, 4, parent_id=_CONV_A, result='approved')
			idx_active = json.loads((proj / '\ua616/data/arch-reviews/index.json').read_text(encoding='utf-8'))
			self.assertIn('SIB-COVERED', {f['id'] for f in idx_active['open_findings'] if 'open' == f.get('status')})
			_seed_issue_ev(proj, 701, parent_number=700, state='closed', state_reason='not_planned')
			_git(repo, 'worktree', 'remove', '--force', str(wt_a))
			p_b2 = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec('b2 after 701 closed cleaned'), repo=wt_b, files=['src/engine.py'], issue_url=u702)
			_record(proj, p_b2, 5, parent_id=_CONV_A, result='approved')
			idx_done = json.loads((proj / '\ua616/data/arch-reviews/index.json').read_text(encoding='utf-8'))
			self.assertEqual({'SIB-UNCOV', 'FOR-OWNER', 'DIFF-PARENT'}, {f['id'] for f in idx_done['open_findings'] if 'open' == f.get('status')})
	# @used-by :mod:`unittest`
	def test_03_not_planned_preflight_blocks_worktree_and_enforces_cap(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.NotPlannedArchiver import NotPlannedArchiver
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Issue.Service import Service
		with tempfile.TemporaryDirectory() as td:
			proj, repo, wt_a, wt_b = _seed_wt_pair(Path(td).resolve())
			_seed_issue_ev(proj, 700)
			u701 = _seed_issue_ev(proj, 701, parent_number=700)
			u702 = _seed_issue_ev(proj, 702, parent_number=700)
			p1 = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec('cancel 701'), repo=wt_a, files=['src/engine.py'], issue_url=u701)
			_record(proj, p1, 1, findings=[{'id': 'NP-1', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'src/engine.py', 'description': 'Stuck.'}])
			dumped, api_calls, prev_v, prev_d = ([], [], Service._Service__verify_fn, Service._Service__dump_fn)
			# @used-by :meth:`ConvergenceSiblingAndNotPlannedTests.test_03_not_planned_preflight_blocks_worktree_and_enforces_cap()`
			def _api(endpoint: str, *, method: str='GET', payload=None, paginate: bool=False) -> dict:
				api_calls.append((method, endpoint))
				num = int(endpoint.rsplit('/', 1)[-1])
				return {'number': num, 'state': 'closed', 'state_reason': 'not_planned', 'html_url': f'https://github.com/{_REPO_SLUG}/issues/{num}', 'title': f'Issue {num}', 'body': f'Parent: [Issue #700](https://github.com/{_REPO_SLUG}/issues/700)\n'}
			Service.bind_runtime_hooks(verify_fn=prev_v, dump_fn=dumped.append)
			try:
				svc = Service(api_fn=_api, conversation_id=_CONV_A)
				args1 = argparse.Namespace(repo=_REPO_SLUG, issue=701, reason='not_planned', comment_file=None, comment=None, consume_input=False, target_locale='en-US', project_root=str(proj), conversation=_CONV_A)
				self.assertEqual(2, svc.cmd_close(args1))
				self.assertEqual([], api_calls)
				self.assertEqual('pre_flight_not_planned_worktree', dumped[-1]['stage'])
				_git(repo, 'worktree', 'remove', '--force', str(wt_a))
				self.assertEqual(0, svc.cmd_close(args1))
				self.assertTrue(dumped[-1]['arch_not_planned']['archived'])
				idx = json.loads((proj / '\ua616/data/arch-reviews/index.json').read_text(encoding='utf-8'))
				self.assertEqual([], Enforcement.blocking_findings(idx))
				self.assertEqual('superseded_not_planned', idx['open_findings'][0]['status'])
				self.assertEqual(1, len(idx['not_planned_replacements'][f'https://github.com/{_REPO_SLUG}/issues/700']))
				p2 = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec('cancel 702'), repo=wt_b, files=['src/engine.py'], issue_url=u702)
				_record(proj, p2, 2, findings=[{'id': 'NP-2', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'src/engine.py', 'description': 'Second cancel.'}])
				_git(repo, 'worktree', 'remove', '--force', str(wt_b))
				self.assertEqual(1, NotPlannedArchiver.MAX_PARENT_REPLACEMENTS)
				args2 = argparse.Namespace(repo=_REPO_SLUG, issue=702, reason='not_planned', comment_file=None, comment=None, consume_input=False, target_locale='en-US', project_root=str(proj), conversation=_CONV_A)
				self.assertEqual(0, svc.cmd_close(args2))
				self.assertFalse(dumped[-1]['arch_not_planned']['archived'])
				self.assertEqual('max_parent_replacements_exceeded', dumped[-1]['arch_not_planned']['reason'])
			finally:
				Service.bind_runtime_hooks(verify_fn=prev_v, dump_fn=prev_d)
	# @used-by :mod:`unittest`
	def test_04_not_planned_ignores_open_approved_ledger_and_refuses_linked_index(self) -> None:
		from Df.Harness.Arch.NotPlannedArchiver import NotPlannedArchiver
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			proj, repo, wt_a, _ = _seed_wt_pair(Path(td).resolve())
			_seed_issue_ev(proj, 700)
			u701 = _seed_issue_ev(proj, 701, parent_number=700)
			p1 = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec('approved 701'), repo=wt_a, files=['src/engine.py'], issue_url=u701)
			_record(proj, p1, 1, result='approved')
			res_open = NotPlannedArchiver.archive_on_not_planned_close(proj, _REPO_SLUG, 701, {'body': f'Parent: [Issue #700](https://github.com/{_REPO_SLUG}/issues/700)\n'}, code_repo=repo)
			self.assertFalse(res_open['archived'])
			self.assertFalse(res_open['blocked'])
			idx = json.loads((proj / '\ua616/data/arch-reviews/index.json').read_text(encoding='utf-8'))
			self.assertEqual({}, idx.get('not_planned_replacements') or {})
			with patch('Df.Harness.Arch.NotPlannedArchiver.dfh_is_linked', return_value=True):
				res_lnk = NotPlannedArchiver.archive_on_not_planned_close(proj, _REPO_SLUG, 701, {}, code_repo=repo)
				self.assertFalse(res_lnk['archived'])
				self.assertTrue(res_lnk['blocked'])
				self.assertEqual('linked_path_refused', res_lnk['reason'])
	# @used-by :mod:`unittest`
	def test_05_open_sibling_cleaned_not_superseded_and_real_junction_repo_root_refused(self) -> None:
		from Df.Harness.Arch.NotPlannedArchiver import NotPlannedArchiver
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Arch.SiblingSupersessionSpecification import SiblingSupersessionSpecification
		from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, repo, wt_a, wt_b = _seed_wt_pair(base)
			sec = base / 'stale_root'
			_seed_issue_ev(proj, 700)
			u701 = _seed_issue_ev(proj, 701, parent_number=700, state='open')
			u702 = _seed_issue_ev(proj, 702, parent_number=700, state='open')
			_seed_issue_ev(sec, 701, parent_number=700, state='closed', state_reason='not_planned')
			_git(repo, 'worktree', 'remove', '--force', str(wt_a))
			finding = {'subject_kind': 'code_diff', 'issue_url': u701, 'target_repo': str(wt_a), 'target': 'src/engine.py', 'parent_id': _CONV_A}
			pkg = {'subject_kind': 'code_diff', 'issue_url': u702, 'target_repo': str(wt_b)}
			self.assertFalse(SiblingSupersessionSpecification.supersedes(finding, pkg, _CONV_A, finding_owner=_CONV_A, target_covered=True, roots=[proj, sec]))
			p1 = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec('link test'), repo=wt_b, files=['src/engine.py'], issue_url=u702)
			_record(proj, p1, 1, findings=[{'id': 'LNK-1', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'src/engine.py', 'description': 'Linked.'}])
			junc = base / 'repo_junction'
			if 'win32' == sys.platform:
				subprocess.run(['cmd', '/c', 'mklink', '/J', str(junc), str(repo)], stdin=subprocess.DEVNULL, capture_output=True, timeout=15, check=True, creationflags=_NO_WINDOW)
			else:
				junc.symlink_to(repo, target_is_directory=True)
			args = argparse.Namespace(repo=_REPO_SLUG, issue=702, reason='not_planned', repo_root=str(junc))
			_, pre_err, pre_stage = NotPlannedArchiver.check_close_preflight(EvidenceWorkspace(), args, _REPO_SLUG, 702, [], proj)
			self.assertEqual('pre_flight_not_planned_worktree', pre_stage)
			self.assertIsNotNone(pre_err)
			out: dict = {}
			NotPlannedArchiver.apply_close_outcome(out, args, _REPO_SLUG, 702, {}, repo, proj)
			self.assertEqual('linked_path_refused', (out.get('arch_not_planned') or {}).get('reason'))
	# @used-by :mod:`unittest`
	def test_06_r4_unlinked_parent_resolution_junction_root_and_linked_dot_git_refused(self) -> None:
		from Df.Harness.Arch.NotPlannedArchiver import NotPlannedArchiver
		from Df.Harness.Arch.SiblingSupersessionSpecification import SiblingSupersessionSpecification
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, repo, wt_a, wt_b = _seed_wt_pair(base)
			_seed_issue_ev(proj, 700)
			u701 = _seed_issue_ev(proj, 701, parent_number=700, state='closed', state_reason='not_planned')
			u702 = _seed_issue_ev(proj, 702, parent_number=700, state='open')
			_git(repo, 'worktree', 'remove', '--force', str(wt_a))
			junc_proj = base / 'proj_junction'
			fake_repo = base / 'fake_repo'
			fake_repo.mkdir()
			if 'win32' == sys.platform:
				subprocess.run(['cmd', '/c', 'mklink', '/J', str(junc_proj), str(proj)], stdin=subprocess.DEVNULL, capture_output=True, timeout=15, check=True, creationflags=_NO_WINDOW)
				subprocess.run(['cmd', '/c', 'mklink', '/J', str(fake_repo / '.git'), str(repo / '.git')], stdin=subprocess.DEVNULL, capture_output=True, timeout=15, check=True, creationflags=_NO_WINDOW)
			else:
				junc_proj.symlink_to(proj, target_is_directory=True)
				(fake_repo / '.git').symlink_to(repo / '.git', target_is_directory=True)
			finding = {'subject_kind': 'code_diff', 'issue_url': u701, 'target_repo': str(wt_a), 'target': 'src/engine.py', 'parent_id': _CONV_A}
			pkg = {'subject_kind': 'code_diff', 'issue_url': u702, 'target_repo': str(wt_b)}
			self.assertFalse(SiblingSupersessionSpecification.supersedes(finding, pkg, _CONV_A, finding_owner=_CONV_A, target_covered=True, roots=[junc_proj]))
			self.assertIsNone(SiblingSupersessionSpecification.resolve_unlinked_parent_url(u702, [junc_proj]))
			self.assertEqual(f'https://github.com/{_REPO_SLUG}/issues/700', SiblingSupersessionSpecification.resolve_unlinked_parent_url(u702, [proj]))
			self.assertTrue(NotPlannedArchiver.has_unclean_worktree({str(fake_repo)}))
			self.assertTrue(NotPlannedArchiver.has_unclean_worktree({str(junc_proj)}))
	# @used-by :mod:`unittest`
	def test_07_not_planned_checks_dirty_main_repo_via_repo_is_dirty(self) -> None:
		from Df.Harness.Arch.NotPlannedArchiver import NotPlannedArchiver
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			_, repo, _, _ = _seed_wt_pair(base)
			self.assertFalse(NotPlannedArchiver.has_unclean_worktree({str(repo)}))
			(repo / 'dirty.txt').write_text('x\n', encoding='utf-8')
			self.assertTrue(NotPlannedArchiver.has_unclean_worktree({str(repo)}))
if '__main__' == __name__:
	unittest.main()