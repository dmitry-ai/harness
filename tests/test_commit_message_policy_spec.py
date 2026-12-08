# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.Git.GitWriteAudit import GitWriteAudit
from Df.Harness.Git.IssueWorkflowVerifier import IssueWorkflowVerifier
from Df.Harness.Git.PushValidator import PushValidator
from Df.Harness.Git.RepoGate import RepoGate
from git_fixture_cache import clone_template_git_repo
_ISSUE_URL = 'https://github.com/acme/demo/issues/621'
# @used-by :func:`_init_repo()`
# @used-by :meth:`CommitMessagePolicySpecificationTests.test_02_push_validator_allows_untracked_and_blocks_tracked_prose()`
# @used-by :meth:`CommitMessagePolicySpecificationTests.test_03_issue_workflow_verifier_gates_urls_and_staged_diff_on_is_issue_tracked()`
def _git(repo: Path, *args: str) -> None:
	subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=30, check=True)
# @used-by :meth:`CommitMessagePolicySpecificationTests.test_02_push_validator_allows_untracked_and_blocks_tracked_prose()`
# @used-by :meth:`CommitMessagePolicySpecificationTests.test_03_issue_workflow_verifier_gates_urls_and_staged_diff_on_is_issue_tracked()`
def _init_repo(repo: Path, *, tracked: bool, origin_url: str) -> Path:
	if tracked:
		(repo.parent / '_').mkdir(parents=True, exist_ok=True)
	clone_template_git_repo(repo)
	_git(repo, 'remote', 'add', 'origin', origin_url)
	return repo
# 2026-12-08 "Move commit-message issue URL policy to OS-argv boundary behind CommitMessagePolicySpecification": https://github.com/dmitry-ai/harness/issues/621
class CommitMessagePolicySpecificationTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_specification_tracked_vs_untracked_messages(self) -> None:
		from Df.Harness.Git.CommitMessagePolicySpecification import CommitMessagePolicySpecification
		tracked_spec = CommitMessagePolicySpecification(SimpleNamespace(is_issue_tracked=lambda: True))
		self.assertTrue(tracked_spec.is_issue_tracked())
		self.assertTrue(tracked_spec.is_satisfied_by(None))
		self.assertIsNone(tracked_spec.verify(None))
		self.assertTrue(tracked_spec.is_satisfied_by(_ISSUE_URL))
		self.assertEqual(_ISSUE_URL, tracked_spec.verify(_ISSUE_URL))
		commented = f'# header comment\n{_ISSUE_URL}\n# trailing comment\n'
		self.assertTrue(tracked_spec.is_satisfied_by(commented))
		self.assertEqual(_ISSUE_URL, tracked_spec.verify(commented))
		self.assertFalse(tracked_spec.is_satisfied_by('Plain prose commit message'))
		self.assertFalse(tracked_spec.is_satisfied_by(f'# {_ISSUE_URL}'))
		with self.assertRaisesRegex(ValueError, 'Commit message for an agent commit must contain only the GitHub Issue URL'):
			tracked_spec.verify('Plain prose commit message')
		with self.assertRaisesRegex(ValueError, 'EXEC-5 violation: commit message for an agent commit must contain only the GitHub Issue URL'):
			tracked_spec.verify('Plain prose commit message', prefix='EXEC-5 violation: ')
		untracked_spec = CommitMessagePolicySpecification(SimpleNamespace(is_issue_tracked=lambda: False))
		self.assertFalse(untracked_spec.is_issue_tracked())
		self.assertTrue(untracked_spec.is_satisfied_by(None))
		self.assertTrue(untracked_spec.is_satisfied_by('Plain prose commit message'))
		self.assertTrue(untracked_spec.is_satisfied_by(_ISSUE_URL))
		self.assertIsNone(untracked_spec.verify(None))
		self.assertEqual('Plain prose commit message', untracked_spec.verify('Plain prose commit message'))
		self.assertEqual('Plain prose', untracked_spec.verify('# comment\nPlain prose\n', prefix='EXEC-5 violation: '))
	# @used-by :mod:`unittest`
	def test_02_push_validator_allows_untracked_and_blocks_tracked_prose(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			meta_repo = _init_repo(base / 'harness--meta', tracked=False, origin_url='https://github.com/acme/meta.git')
			(meta_repo / 'notes.md').write_text('Meta journal entry\n', encoding='utf-8')
			_git(meta_repo, 'add', 'notes.md')
			meta_gate = RepoGate(meta_repo)
			self.assertFalse(meta_gate.is_issue_tracked())
			PushValidator(meta_gate).validate(['commit', '-m', 'Update meta notes &|<>^', '--', 'notes.md'], cwd=meta_repo, agent_context=True)
			with self.assertRaisesRegex(ValueError, '--no-verify/-n is prohibited'):
				PushValidator(meta_gate).validate(['commit', '--no-verify', '-m', 'Plain prose'], cwd=meta_repo, agent_context=True)
			with self.assertRaisesRegex(ValueError, '-a/--all is prohibited'):
				PushValidator(meta_gate).validate(['commit', '-a', '-m', 'Plain prose'], cwd=meta_repo, agent_context=True)
			code_repo = _init_repo(base / 'proj/code', tracked=True, origin_url='https://github.com/acme/demo.git')
			ev_dir = base / 'proj/ꘖ/KB/Evidence/GitHub/acme__demo'
			ev_dir.mkdir(parents=True, exist_ok=True)
			(ev_dir / 'issue-621.json').write_text('{"issue": {"number": 621, "state": "open", "body": "ok"}}', encoding='utf-8')
			(code_repo / 'notes.md').write_text('Tracked doc note\n', encoding='utf-8')
			_git(code_repo, 'add', 'notes.md')
			code_gate = RepoGate(code_repo)
			self.assertTrue(code_gate.is_issue_tracked())
			with self.assertRaisesRegex(ValueError, 'EXEC-5 violation: commit message for an agent commit must contain only the GitHub Issue URL'):
				PushValidator(code_gate).validate(['commit', '-m', 'Plain prose', '--', 'notes.md'], cwd=code_repo, agent_context=True)
			PushValidator(code_gate).validate(['commit', '-m', _ISSUE_URL, '--', 'notes.md'], cwd=code_repo, agent_context=True)
	# @used-by :mod:`unittest`
	def test_03_issue_workflow_verifier_gates_urls_and_staged_diff_on_is_issue_tracked(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			meta_repo = _init_repo(base / 'harness--meta', tracked=False, origin_url='https://github.com/acme/meta.git')
			(meta_repo / 'helper.py').write_text('x = 1\n', encoding='utf-8')
			_git(meta_repo, 'add', 'helper.py')
			meta_gate = RepoGate(meta_repo)
			self.assertFalse(meta_gate.is_issue_tracked())
			IssueWorkflowVerifier(meta_gate).verify(['helper.py'], message='Add meta helper script', agent_context=True)
			msg_file = meta_repo / '.git/COMMIT_EDITMSG'
			msg_file.write_text('Add meta helper script\n', encoding='utf-8')
			self.assertEqual(0, meta_gate.run_hook('commit-msg', [str(msg_file)], agent_context=True))
			code_repo = _init_repo(base / 'proj/code', tracked=True, origin_url='https://github.com/acme/demo.git')
			ev_dir = base / 'proj/ꘖ/KB/Evidence/GitHub/acme__demo'
			ev_dir.mkdir(parents=True, exist_ok=True)
			(ev_dir / 'issue-621.json').write_text('{"issue": {"number": 621, "state": "open", "body": "ok"}}', encoding='utf-8')
			(code_repo / 'helper.py').write_text('x = 1\n', encoding='utf-8')
			_git(code_repo, 'add', 'helper.py')
			code_gate = RepoGate(code_repo)
			self.assertTrue(code_gate.is_issue_tracked())
			with self.assertRaisesRegex(ValueError, 'Commit message for an agent commit must contain only the GitHub Issue URL'):
				IssueWorkflowVerifier(code_gate).verify(['helper.py'], message='Add tracked helper script', agent_context=True)
			with self.assertRaisesRegex(ValueError, 'Issue-tracked code file lacks a GitHub Issue URL'):
				IssueWorkflowVerifier(code_gate).verify(['helper.py'], message=_ISSUE_URL, agent_context=True)
			(code_repo / 'helper.py').write_text(f'# {_ISSUE_URL}\nx = 1\n', encoding='utf-8')
			_git(code_repo, 'add', 'helper.py')
			IssueWorkflowVerifier(code_gate).verify(['helper.py'], message=_ISSUE_URL, agent_context=True)
	# @used-by :mod:`unittest`
	def test_04_git_write_audit_allows_prose_messages_and_retains_unconditional_bans(self) -> None:
		self.assertEqual([], GitWriteAudit('git commit -m "plain prose"').detect())
		self.assertEqual([], GitWriteAudit('git commit -m "fix &|<>^ and \'quotes\'"').detect())
		self.assertEqual([], GitWriteAudit("git commit -m 'plain prose with \"double quotes\"'").detect())
		no_verify_hits = GitWriteAudit('git commit --no-verify -m "plain prose"').detect()
		self.assertEqual(1, len(no_verify_hits))
		self.assertIn('--no-verify/-n', no_verify_hits[0])
		short_n_hits = GitWriteAudit('git commit -n -m "plain prose"').detect()
		self.assertEqual(1, len(short_n_hits))
		self.assertIn('--no-verify/-n', short_n_hits[0])
		short_a_hits = GitWriteAudit('git commit -a -m "plain prose"').detect()
		self.assertEqual(1, len(short_a_hits))
		self.assertIn('-a/--all', short_a_hits[0])
		long_all_hits = GitWriteAudit('git commit --all -m "plain prose"').detect()
		self.assertEqual(1, len(long_all_hits))
		self.assertIn('-a/--all', long_all_hits[0])
		filter_hits = GitWriteAudit('git filter-branch -f').detect()
		self.assertEqual(1, len(filter_hits))
		self.assertIn('filter-branch', filter_hits[0])
		combo_hits = GitWriteAudit('git commit -an -m "plain prose" && git filter-branch -f').detect()
		self.assertEqual(3, len(combo_hits))
if '__main__' == __name__:
	unittest.main()
