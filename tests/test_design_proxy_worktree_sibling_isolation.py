# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Isolate unified worktree design proxy scoping across sibling subtasks": https://github.com/dmitry-ai/harness/issues/738
from __future__ import annotations
from pathlib import Path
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
_CID = '73800000-0000-4000-8000-000000000738'
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
_REV = '73811111-1111-4111-8111-111111111738'
_SLUG = 'dmitry-ai/harness'
# @used-by :meth:`DesignProxyWorktreeSiblingIsolationTests.test_02_untracked_r2_edit_and_disjoint_worktree_unified_design_isolation()`
# @used-by :meth:`DesignProxyWorktreeSiblingIsolationTests.test_03_empty_turn_urls_after_sibling_close_preserves_worktree_policy_and_main_guard()`
def _git(repo: Path, *args: str) -> None:
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=False, creationflags=_NO_WINDOW)
	if 0 != proc.returncode:
		raise AssertionError(f'git {args} failed: {proc.stdout}\n{proc.stderr}')
# @used-by :meth:`DesignProxyWorktreeSiblingIsolationTests.test_02_untracked_r2_edit_and_disjoint_worktree_unified_design_isolation()`
# @used-by :meth:`DesignProxyWorktreeSiblingIsolationTests.test_03_empty_turn_urls_after_sibling_close_preserves_worktree_policy_and_main_guard()`
def _seed_issue(root: Path, num: int, *, state: str='open', parent_number: int | None=None) -> str:
	url = f'https://github.com/{_SLUG}/issues/{num}'
	ev_dir = root / '\ua616/KB/Evidence/GitHub/dmitry-ai__harness'
	ev_dir.mkdir(parents=True, exist_ok=True)
	rec: dict = {'number': num, 'state': state, 'html_url': url, 'body': f'Parent: [Issue #{parent_number}](https://github.com/{_SLUG}/issues/{parent_number})\n' if None is not parent_number else 'Root.\n'}
	if None is not parent_number:
		rec['parent_number'] = parent_number
	(ev_dir / f'issue-{num}.json').write_text(json.dumps(rec), encoding='utf-8')
	return url
# @used-by :meth:`DesignProxyWorktreeSiblingIsolationTests.test_02_untracked_r2_edit_and_disjoint_worktree_unified_design_isolation()`
# @used-by :meth:`DesignProxyWorktreeSiblingIsolationTests.test_03_empty_turn_urls_after_sibling_close_preserves_worktree_policy_and_main_guard()`
def _record_approved(root: Path, prep: dict) -> None:
	from Df.Harness.Arch.ReviewStore import ReviewStore
	verdict = {'schema_version': 1, 'review_mode': 'falsifier', 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'result': 'approved', 'summary': 'Approved.', 'pattern_checks': [{'pattern': 'Proxy', 'category': 'Structural', 'participants_verified': True, 'overengineering_risk': 'low', 'outcome': 'grounded', 'evidence': 'Checked.'}], 'findings': []}
	raw = json.dumps(verdict).encode('utf-8')
	ReviewStore(root, auth_fn=lambda *_a, **_k: {'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'ok'}).record_review(raw, parent_id=_CID, reviewer_id=_REV)
class DesignProxyWorktreeSiblingIsolationTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_active_turn_issue_urls_excludes_closed_issues(self) -> None:
		from Df.Harness.Arch.DesignIssueScopeResolver import DesignIssueScopeResolver
		u_open = f'https://github.com/{_SLUG}/issues/733'
		u_closed = f'https://github.com/{_SLUG}/issues/732'
		u_legacy = f'https://github.com/{_SLUG}/issues/731'
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			turns = root / '\ua616/data/turns'
			turns.mkdir(parents=True)
			payload = {'status': 'open', 'conversation_id': _CID, 'github_issues': {'a': {'url': u_open, 'state': 'open'}, 'b': {'url': u_closed, 'state': 'closed'}, 'c': {'url': u_legacy}}}
			(turns / 'tk1.json').write_text(json.dumps(payload), encoding='utf-8')
			got = DesignIssueScopeResolver.active_turn_issue_urls([root], None, _CID)
			self.assertEqual([u_open, u_legacy], got)
	# @used-by :mod:`unittest`
	def test_02_untracked_r2_edit_and_disjoint_worktree_unified_design_isolation(self) -> None:
		from Df.Harness.Arch.DesignProxyEvaluator import DesignProxyEvaluator
		from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			repo = proj / 'code'
			(repo / 'scripts/Df/Harness/Arch').mkdir(parents=True)
			(repo / 'scripts/Df/Harness/Arch/A.py').write_text('class A:\n\tpass\n', encoding='utf-8')
			for args in (('init', '-b', 'main'), ('config', 'user.email', 't@example.com'), ('config', 'user.name', 'Test'), ('remote', 'add', 'origin', f'https://github.com/{_SLUG}.git'), ('add', '.'), ('commit', '--no-verify', '-m', 'init')):
				_git(repo, *args)
			wt_a = (proj / '\ua616/data/worktrees/wt-a').resolve()
			wt_b = (proj / '\ua616/data/worktrees/wt-b').resolve()
			wt_a.parent.mkdir(parents=True, exist_ok=True)
			_git(repo, 'worktree', 'add', '-b', 'task/a', str(wt_a), 'main')
			_git(repo, 'worktree', 'add', '-b', 'task/b', str(wt_b), 'main')
			_seed_issue(proj, 731, state='open')
			u732 = _seed_issue(proj, 732, state='open', parent_number=731)
			u733 = _seed_issue(proj, 733, state='open', parent_number=731)
			spec_a = '- **Pattern:** Proxy\n- **Category:** Structural\n- **Intent:** Worktree A unified.\n- **Participants:** `scripts/Df/Harness/Arch/A.py` (`A`)\n- **Collaboration:** `A` handles A.\n- **Consequences:** Scoped to wt-a.\n'
			(wt_a / 'scripts/Df/Harness/Arch/A.py').write_text(f'# 2026-12-14 "A": {u732}\nclass A:\n\tdef run(self) -> int:\n\t\treturn 1\n', encoding='utf-8')
			prep_a = ReviewStore.prepare_package(proj, _CID, kind='code_diff', spec_text=spec_a, repo=wt_a, files=['scripts/Df/Harness/Arch/A.py'], issue_url=u732)
			_record_approved(proj, prep_a)
			turns = proj / '\ua616/data/turns'
			turns.mkdir(parents=True, exist_ok=True)
			(turns / 'tk1.json').write_text(json.dumps({'status': 'open', 'conversation_id': _CID, 'github_issues': {u732: {'url': u732, 'state': 'open'}, u733: {'url': u733, 'state': 'open'}}}), encoding='utf-8')
			idx = ReviewIndexRepository.load(proj)
			old_b = f'# 2026-12-14 "B": {u733}\nclass B:\n\tdef run(self) -> int:\n\t\treturn 1\n'
			new_b = f'# 2026-12-14 "B": {u733}\nclass B:\n\tdef run(self) -> int:\n\t\treturn 2\n'
			(wt_b / 'scripts/Df/Harness/Arch/B.py').write_text(old_b, encoding='utf-8')
			st_r2, _ = DesignProxyEvaluator.evaluate_pre_tool_write('scripts/Df/Harness/Arch/B.py', old_b, new_b, {'triggered': True}, idx, [proj], repo=wt_b, conversation_id=_CID)
			self.assertEqual('no_governing_design', st_r2)
			st_no_url, _ = DesignProxyEvaluator.evaluate_pre_tool_write('scripts/Df/Harness/Arch/Other.py', None, 'class Other:\n\tdef run(self) -> int:\n\t\treturn 1\n', {'triggered': True}, idx, [proj], repo=wt_b, conversation_id=_CID)
			self.assertEqual('no_governing_design', st_no_url)
			st_same_wt, err_same = DesignProxyEvaluator.evaluate_pre_tool_write('scripts/Df/Harness/Arch/Unlisted.py', None, f'# {u732}\nclass Unlisted:\n\tpass\n', {'triggered': True}, idx, [proj], repo=wt_a, conversation_id=_CID)
			self.assertEqual('design_mismatch', st_same_wt)
			self.assertIsNotNone(err_same)
	# @used-by :mod:`unittest`
	def test_03_empty_turn_urls_after_sibling_close_preserves_worktree_policy_and_main_guard(self) -> None:
		from Df.Harness.Arch.DesignProxyEvaluator import DesignProxyEvaluator
		from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			repo = proj / 'code'
			(repo / 'scripts/Df/Harness/Arch').mkdir(parents=True)
			(repo / 'scripts/Df/Harness/Arch/A.py').write_text('class A:\n\tpass\n', encoding='utf-8')
			for args in (('init', '-b', 'main'), ('config', 'user.email', 't@example.com'), ('config', 'user.name', 'Test'), ('remote', 'add', 'origin', f'https://github.com/{_SLUG}.git'), ('add', '.'), ('commit', '--no-verify', '-m', 'init')):
				_git(repo, *args)
			wt_a = (proj / '\ua616/data/worktrees/wt-a').resolve()
			wt_b = (proj / '\ua616/data/worktrees/wt-b').resolve()
			wt_a.parent.mkdir(parents=True, exist_ok=True)
			_git(repo, 'worktree', 'add', '-b', 'task/a', str(wt_a), 'main')
			_git(repo, 'worktree', 'add', '-b', 'task/b', str(wt_b), 'main')
			_seed_issue(proj, 731, state='open')
			u732 = _seed_issue(proj, 732, state='open', parent_number=731)
			spec_a = '- **Pattern:** Proxy\n- **Category:** Structural\n- **Intent:** Worktree A unified.\n- **Participants:** `scripts/Df/Harness/Arch/A.py` (`A`)\n- **Collaboration:** `A` handles A.\n- **Consequences:** Scoped to wt-a.\n'
			(wt_a / 'scripts/Df/Harness/Arch/A.py').write_text(f'# 2026-12-14 "A": {u732}\nclass A:\n\tdef run(self) -> int:\n\t\treturn 1\n', encoding='utf-8')
			_record_approved(proj, ReviewStore.prepare_package(proj, _CID, kind='code_diff', spec_text=spec_a, repo=wt_a, files=['scripts/Df/Harness/Arch/A.py'], issue_url=u732))
			turns = proj / '\ua616/data/turns'
			turns.mkdir(parents=True, exist_ok=True)
			(turns / 'tk1.json').write_text(json.dumps({'status': 'open', 'conversation_id': _CID, 'github_issues': {u732: {'url': u732, 'state': 'closed'}}}), encoding='utf-8')
			idx = ReviewIndexRepository.load(proj)
			st_wt, err_wt = DesignProxyEvaluator.evaluate_pre_tool_write('scripts/Df/Harness/Arch/Fresh.py', None, 'class Fresh:\n\tdef run(self) -> int:\n\t\treturn 1\n', {'triggered': True}, idx, [proj], repo=wt_b, conversation_id=_CID)
			self.assertEqual('no_governing_design', st_wt)
			self.assertIsNotNone(err_wt)
			st_main, err_main = DesignProxyEvaluator.evaluate_pre_tool_write('scripts/Df/Harness/Arch/MainEdit.py', None, 'class MainEdit:\n\tdef run(self) -> int:\n\t\treturn 1\n', {'triggered': True}, idx, [proj], repo=repo, conversation_id=_CID)
			self.assertEqual('no_governing_design', st_main)
			self.assertIsNotNone(err_main)
if '__main__' == __name__:
	unittest.main()