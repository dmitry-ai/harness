# 2026-12-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections import Counter
from pathlib import Path
from unittest.mock import patch
import json
import subprocess
import sys
import tempfile
import unittest
SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.Git.ParentChildCommitSpecification import ParentChildCommitSpecification
from Df.Harness.Issue.ReadCache import ReadCache
from Df.Harness.Issue.TurnAuditor import TurnAuditor
from agent_tools import git_gate
from agent_tools.repo_tags import ensure_commit_tag
# 2026-12-01 "Implement ParentChildCommitSpecification for pre-commit blocking and post-push closure reconciliation": https://github.com/dmitry-ai/harness/issues/499
# @used-by :func:`_commit_file()`
# @used-by :func:`_init_repo()`
# @used-by :meth:`ParentChildCommitSpecificationTests.test_close_reconciles_pushed_and_tagged_parent_commit_only_after_all_children_completed()`
# @used-by :meth:`ParentChildCommitSpecificationTests.test_close_rejects_unpushed_and_no_upstream_parent_commit_when_children_exist()`
# @used-by :meth:`ParentChildCommitSpecificationTests.test_commit_msg_blocks_parent_commit_even_when_parent_url_already_in_head()`
# @used-by :meth:`ParentChildCommitSpecificationTests.test_pre_commit_and_commit_msg_block_direct_commit_to_parent_with_tracked_child()`
# @used-by :meth:`ParentChildCommitSpecificationTests.test_turn_auditor_and_read_cache_upstream_memoization_on_reconciled_parent()`
def _git(cwd: Path, *args: str) -> str:
	proc = subprocess.run(['git', '--no-optional-locks', *args], cwd=cwd, check=True, capture_output=True, text=True, encoding='utf-8', stdin=subprocess.DEVNULL, timeout=30)
	return proc.stdout.strip()
# @used-by :meth:`ParentChildCommitSpecificationTests.test_close_reconciles_pushed_and_tagged_parent_commit_only_after_all_children_completed()`
# @used-by :meth:`ParentChildCommitSpecificationTests.test_close_rejects_unpushed_and_no_upstream_parent_commit_when_children_exist()`
# @used-by :meth:`ParentChildCommitSpecificationTests.test_commit_msg_blocks_parent_commit_even_when_parent_url_already_in_head()`
# @used-by :meth:`ParentChildCommitSpecificationTests.test_turn_auditor_and_read_cache_upstream_memoization_on_reconciled_parent()`
def _commit_file(code: Path, rel: str, text: str, msg: str) -> str:
	target = code / rel
	target.parent.mkdir(parents=True, exist_ok=True)
	target.write_text(text, encoding='utf-8')
	_git(code, 'add', rel)
	_git(code, 'commit', '-m', msg)
	return _git(code, 'rev-parse', 'HEAD')
# @used-by :meth:`ParentChildCommitSpecificationTests.test_close_reconciles_pushed_and_tagged_parent_commit_only_after_all_children_completed()`
# @used-by :meth:`ParentChildCommitSpecificationTests.test_close_rejects_unpushed_and_no_upstream_parent_commit_when_children_exist()`
# @used-by :meth:`ParentChildCommitSpecificationTests.test_commit_msg_blocks_parent_commit_even_when_parent_url_already_in_head()`
# @used-by :meth:`ParentChildCommitSpecificationTests.test_pre_commit_and_commit_msg_block_direct_commit_to_parent_with_tracked_child()`
# @used-by :meth:`ParentChildCommitSpecificationTests.test_turn_auditor_and_read_cache_upstream_memoization_on_reconciled_parent()`
def _init_repo(base: Path, *, with_upstream: bool=True) -> tuple[Path, Path, Path]:
	proj = base / 'proj'
	code = proj / 'code'
	ev_dir = proj / '_/\ua616/KB/Evidence/GitHub/acme__demo'
	ev_dir.mkdir(parents=True)
	code.mkdir(parents=True)
	_git(code, 'init', '-b', 'main')
	cfg_extra = '[user]\n\temail = test@example.com\n\tname = Test\n[remote "origin"]\n\turl = https://github.com/acme/demo.git\n'
	if with_upstream:
		bare = base / 'remote.git'
		bare.mkdir(parents=True)
		_git(bare, 'init', '--bare', '-b', 'main')
		cfg_extra += f'\tpushurl = {bare.as_posix()}\n\tfetch = +refs/heads/*:refs/remotes/origin/*\n'
	cfg = code / '.git/config'
	cfg.write_text(cfg.read_text(encoding='utf-8') + cfg_extra, encoding='utf-8')
	_write_ev(ev_dir, 1, state='closed')
	(code / 'init.py').write_text('# https://github.com/acme/demo/issues/1\nINIT = 1\n', encoding='utf-8')
	_git(code, 'add', 'init.py')
	_git(code, 'commit', '-m', 'https://github.com/acme/demo/issues/1')
	if with_upstream:
		_git(code, 'push', '-u', 'origin', 'main')
	return (proj, code, ev_dir)
# @used-by :func:`_init_repo()`
# @used-by :meth:`ParentChildCommitSpecificationTests.test_close_reconciles_pushed_and_tagged_parent_commit_only_after_all_children_completed()`
# @used-by :meth:`ParentChildCommitSpecificationTests.test_close_rejects_unpushed_and_no_upstream_parent_commit_when_children_exist()`
# @used-by :meth:`ParentChildCommitSpecificationTests.test_commit_msg_blocks_parent_commit_even_when_parent_url_already_in_head()`
# @used-by :meth:`ParentChildCommitSpecificationTests.test_pre_commit_and_commit_msg_block_direct_commit_to_parent_with_tracked_child()`
# @used-by :meth:`ParentChildCommitSpecificationTests.test_turn_auditor_and_read_cache_upstream_memoization_on_reconciled_parent()`
def _write_ev(ev_dir: Path, num: int, *, state: str='open', state_reason: str | None=None, parent: int | None=None) -> None:
	url = f'https://github.com/acme/demo/issues/{num}'
	body = f'Parent: [Issue #{parent}](https://github.com/acme/demo/issues/{parent})\n' if None is not parent else 'Problem statement.\n'
	payload: dict = {'url': url, 'html_url': url, 'repo': 'acme/demo', 'kind': 'issue', 'number': num, 'state': state, 'state_reason': state_reason, 'title': f'Issue {num}', 'body': body}
	if None is not parent:
		payload['parent_number'] = parent
		payload['parent_url'] = f'https://github.com/acme/demo/issues/{parent}'
	(ev_dir / f'issue-{num}.json').write_text(json.dumps(payload), encoding='utf-8')
# 2026-12-01 "Implement ParentChildCommitSpecification for pre-commit blocking and post-push closure reconciliation": https://github.com/dmitry-ai/harness/issues/499
class ParentChildCommitSpecificationTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_close_reconciles_pushed_and_tagged_parent_commit_only_after_all_children_completed(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			proj, code, ev_dir = _init_repo(Path(tmp).resolve(), with_upstream=True)
			url40, url41 = ('https://github.com/acme/demo/issues/40', 'https://github.com/acme/demo/issues/41')
			_write_ev(ev_dir, 40, state='open')
			parent_sha = _commit_file(code, 'parent_mod.py', f'# {url40}\nVAL = 40\n', url40)
			_git(code, 'push', 'origin', 'main')
			_write_ev(ev_dir, 41, state='open', parent=40)
			child_sha = _commit_file(code, 'child_mod.py', f'# {url41}\nVAL = 41\n', url41)
			ensure_commit_tag(code, commit=child_sha, push=False)
			_git(code, 'push', 'origin', 'main', '--tags')
			with self.assertRaisesRegex(ValueError, 'while child issue\\(s\\) remain open'):
				git_gate.verify_repo_issue_ready_for_close(code, 'acme/demo', 40, project_root=proj)
			_write_ev(ev_dir, 41, state='closed', state_reason='not_planned', parent=40)
			with self.assertRaisesRegex(ValueError, 'no completed child issues'):
				git_gate.verify_repo_issue_ready_for_close(code, 'acme/demo', 40, project_root=proj)
			_write_ev(ev_dir, 41, state='closed', state_reason='completed', parent=40)
			with self.assertRaisesRegex(ValueError, 'has no valid Git tag'):
				git_gate.verify_repo_issue_ready_for_close(code, 'acme/demo', 40, project_root=proj)
			ensure_commit_tag(code, commit=parent_sha, push=False)
			with self.assertRaisesRegex(ValueError, 'is not pushed to origin'):
				git_gate.verify_repo_issue_ready_for_close(code, 'acme/demo', 40, project_root=proj)
			_git(code, 'push', 'origin', '--tags')
			res = git_gate.verify_repo_issue_ready_for_close(code, 'acme/demo', 40, project_root=proj)
			self.assertTrue(res['verified'], res)
			self.assertEqual([41], res['child_issues'])
			self.assertEqual(parent_sha, res['reconciled_parent_commit'])
			self.assertTrue(bool(res['parent_commit_tag']))
			(code / 'dirty_parent.py').write_text(f'# {url40}\nDIRTY = 1\n', encoding='utf-8')
			with self.assertRaisesRegex(ValueError, 'uncommitted file'):
				git_gate.verify_repo_issue_ready_for_close(code, 'acme/demo', 40, project_root=proj)
	# @used-by :mod:`unittest`
	def test_close_rejects_unpushed_and_no_upstream_parent_commit_when_children_exist(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp).resolve()
			url40, url41 = ('https://github.com/acme/demo/issues/40', 'https://github.com/acme/demo/issues/41')
			proj_lo, code_lo, ev_lo = _init_repo(base / 'local_only', with_upstream=False)
			_write_ev(ev_lo, 40, state='open')
			_write_ev(ev_lo, 41, state='closed', state_reason='completed', parent=40)
			child_lo = _commit_file(code_lo, 'c.py', f'# {url41}\nC = 1\n', url41)
			ensure_commit_tag(code_lo, commit=child_lo, push=False)
			_commit_file(code_lo, 'p.py', f'# {url40}\nP = 1\n', url40)
			with self.assertRaisesRegex(ValueError, 'without direct monolithic code commits'):
				git_gate.verify_repo_issue_ready_for_close(code_lo, 'acme/demo', 40, project_root=proj_lo)
			proj_up, code_up, ev_up = _init_repo(base / 'with_up', with_upstream=True)
			_write_ev(ev_up, 40, state='open')
			_write_ev(ev_up, 41, state='closed', state_reason='completed', parent=40)
			child_up = _commit_file(code_up, 'c.py', f'# {url41}\nC = 1\n', url41)
			ensure_commit_tag(code_up, commit=child_up, push=False)
			_git(code_up, 'push', 'origin', 'main', '--tags')
			unpushed_sha = _commit_file(code_up, 'p.py', f'# {url40}\nP = 1\n', url40)
			self.assertFalse(ReadCache().is_commit_on_upstream(code_up, unpushed_sha))
			with self.assertRaisesRegex(ValueError, 'without direct monolithic code commits'):
				git_gate.verify_repo_issue_ready_for_close(code_up, 'acme/demo', 40, project_root=proj_up)
	# @used-by :mod:`unittest`
	def test_commit_msg_blocks_parent_commit_even_when_parent_url_already_in_head(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			proj, code, ev_dir = _init_repo(Path(tmp).resolve(), with_upstream=True)
			url40, url41 = ('https://github.com/acme/demo/issues/40', 'https://github.com/acme/demo/issues/41')
			_write_ev(ev_dir, 40, state='open')
			_commit_file(code, 'shared.py', f'# {url40}\nX = 1\n', url40)
			_write_ev(ev_dir, 41, state='open', parent=40)
			(code / 'shared.py').write_text(f'# {url40}\nX = 2\n', encoding='utf-8')
			_git(code, 'add', 'shared.py')
			msg_file = code / '.git/COMMIT_EDITMSG'
			msg_file.write_text(f'{url40}\n', encoding='utf-8')
			self.assertEqual(2, git_gate.run_git_hook('commit-msg', [str(msg_file)], cwd=code, agent_context=True))
			with self.assertRaisesRegex(ValueError, 'already has tracked child subtask issue'):
				git_gate.verify_issue_workflow(code, ['shared.py'], message=url40)
			(code / 'shared.py').write_text(f'# {url40}\n# {url41}\nX = 2\n', encoding='utf-8')
			_git(code, 'add', 'shared.py')
			msg_file.write_text(f'{url41}\n', encoding='utf-8')
			self.assertEqual(0, git_gate.run_git_hook('commit-msg', [str(msg_file)], cwd=code, agent_context=True))
			git_gate.verify_issue_workflow(code, ['shared.py'], message=url41)
	# @used-by :mod:`unittest`
	def test_pre_commit_and_commit_msg_block_direct_commit_to_parent_with_tracked_child(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			proj, code, ev_dir = _init_repo(Path(tmp).resolve(), with_upstream=True)
			url40, url41, url50 = ('https://github.com/acme/demo/issues/40', 'https://github.com/acme/demo/issues/41', 'https://github.com/acme/demo/issues/50')
			_write_ev(ev_dir, 40, state='open')
			_write_ev(ev_dir, 41, state='open', parent=40)
			_write_ev(ev_dir, 50, state='open')
			(code / 'mod_parent.py').write_text(f'# {url40}\nX = 40\n', encoding='utf-8')
			_git(code, 'add', 'mod_parent.py')
			self.assertEqual(2, git_gate.run_git_hook('pre-commit', cwd=code, agent_context=True))
			with self.assertRaisesRegex(ValueError, 'already has tracked child subtask issue'):
				git_gate.verify_issue_workflow(code, ['mod_parent.py'], message=url40)
			_git(code, 'reset', 'HEAD', '--', 'mod_parent.py')
			(code / 'mod_parent.py').unlink()
			(code / 'mod_child.py').write_text(f'# {url41}\nX = 41\n', encoding='utf-8')
			_git(code, 'add', 'mod_child.py')
			git_gate.verify_issue_workflow(code, ['mod_child.py'], message=url41)
			_git(code, 'reset', 'HEAD', '--', 'mod_child.py')
			(code / 'mod_child.py').unlink()
			(code / 'mod_solo.py').write_text(f'# {url50}\nX = 50\n', encoding='utf-8')
			_git(code, 'add', 'mod_solo.py')
			git_gate.verify_issue_workflow(code, ['mod_solo.py'], message=url50)
			_write_ev(ev_dir, 41, state='closed', state_reason='completed', parent=40)
			with self.assertRaisesRegex(ValueError, 'already has tracked child subtask issue'):
				ParentChildCommitSpecification.verify_new_commit(url40, 40, [{'number': 41, 'url': url41, 'state': 'closed'}])
	# @used-by :mod:`unittest`
	def test_turn_auditor_and_read_cache_upstream_memoization_on_reconciled_parent(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			proj, code, ev_dir = _init_repo(Path(tmp).resolve(), with_upstream=True)
			url40, url41 = ('https://github.com/acme/demo/issues/40', 'https://github.com/acme/demo/issues/41')
			_write_ev(ev_dir, 40, state='closed', state_reason='completed')
			_write_ev(ev_dir, 41, state='closed', state_reason='completed', parent=40)
			parent_sha = _commit_file(code, 'p.py', f'# {url40}\nP = 40\n', url40)
			ensure_commit_tag(code, commit=parent_sha, push=False)
			child_sha = _commit_file(code, 'c.py', f'# {url41}\nC = 41\n', url41)
			ensure_commit_tag(code, commit=child_sha, push=False)
			_git(code, 'push', 'origin', 'main', '--tags')
			cache = ReadCache()
			counts: Counter = Counter()
			real_run = subprocess.run
			# @used-by :meth:`ParentChildCommitSpecificationTests.test_turn_auditor_and_read_cache_upstream_memoization_on_reconciled_parent()`
			def spy_run(cmd, *args, **kwargs):
				if isinstance(cmd, (list, tuple)) and 'merge-base' in cmd:
					counts['merge-base'] += 1
				return real_run(cmd, *args, **kwargs)
			with patch.object(subprocess, 'run', side_effect=spy_run):
				self.assertTrue(cache.is_commit_on_upstream(code, parent_sha))
				self.assertTrue(cache.is_commit_on_upstream(code, parent_sha))
				self.assertFalse(cache.is_commit_on_upstream(code, ''))
			self.assertEqual(1, counts['merge-base'])
			turn = {'touched_files': [], 'issue_actions': [{'url': url40, 'action': 'close', 'state': 'closed', 'repo': 'acme/demo', 'number': 40}]}
			audit = TurnAuditor(proj, turn).audit()
			self.assertTrue(audit['verified'], audit)
			self.assertEqual([], audit['violations'])
			self.assertTrue(any((parent_sha[:12] in w for w in audit['warnings'])), audit['warnings'])
			matched = [it for it in audit['issues'] if url40 == it['url']]
			self.assertEqual(parent_sha, matched[0]['reconciled_parent_commit'])
if '__main__' == __name__:
	unittest.main()
