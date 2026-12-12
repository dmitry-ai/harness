# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-12 "Exempt initial empty-repository scaffold writes in IssueFirstEvaluator": https://github.com/dmitry-ai/harness/issues/681
from __future__ import annotations
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :meth:`IssueFirstInitialScaffoldTests.test_02_existing_repo_with_head_and_bypass_guards()`
# @used-by :meth:`IssueFirstInitialScaffoldTests.test_03_unborn_head_pretool_and_dirty_scanner_allow_only_root_scaffold()`
def _git(repo: Path, *args: str) -> None:
	subprocess.run(['git', '-C', str(repo), *args], check=True, capture_output=True)
# @used-by :mod:`unittest`
class IssueFirstInitialScaffoldTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_same_turn_repo_init_allows_root_scaffold_and_subsequent_parent_issue(self) -> None:
		from Df.Harness.Issue.IssueFirstEvaluator import IssueFirstEvaluator
		from Df.Harness.Issue.RepoInitExtractor import RepoInitExtractor
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'OpenCode/Addons'
			code = proj / '\u2c0f/\u227b/\u2655/\u26ef'
			code.mkdir(parents=True)
			ev_dir = proj / '\ua616/KB/Evidence/GitHub/dmitry-ai__opencode-addons'
			ev_dir.mkdir(parents=True)
			(ev_dir / 'issue-1.json').write_text(json.dumps({'number': 1, 'repo': 'dmitry-ai/opencode-addons', 'state': 'open', 'body': '## Problem\nInitial problem.\n'}), encoding='utf-8')
			gh_cmd = 'gh repo create dmitry-ai/opencode-addons --public; gh repo create dmitry-ai/opencode-addons--meta --private'
			gh_out = ['Command exited with code 0.\n\nCommand output:\nhttps://github.com/dmitry-ai/opencode-addons\nhttps://github.com/dmitry-ai/opencode-addons--meta\n']
			init_cmd = f'$meta = "{proj}";\n$code = "$meta\\\u2c0f\\\u227b\\\u2655\\\u26ef";\ngit -C $code init -b main;\ngit -C $code remote add origin https://github.com/dmitry-ai/opencode-addons.git'
			init_out = [f'Command exited with code 0.\n\nCommand output:\nInitialized empty Git repository in {code.as_posix()}/.git/\n']
			inits = RepoInitExtractor(1, gh_cmd, gh_out, cwd=proj).extract() + RepoInitExtractor(3, init_cmd, init_out, cwd=proj).extract()
			self.assertTrue(any(('dmitry-ai/opencode-addons' == ev.get('repo_slug') for ev in inits)), inits)
			writes = [
				{'kind': 'code_write', 'step': 2, 'path': str(code / '.editorconfig'), 'rel_path': '.editorconfig', 'repo_root': str(code), 'repo_slug': 'dmitry-ai/opencode-addons', 'classification': 'non_code'}
				,{'kind': 'code_write', 'step': 2, 'path': str(code / '.gitignore'), 'rel_path': '.gitignore', 'repo_root': str(code), 'repo_slug': 'dmitry-ai/opencode-addons', 'classification': 'non_code'}
				,{'kind': 'code_write', 'step': 2, 'path': str(code / 'readme.md'), 'rel_path': 'readme.md', 'repo_root': str(code), 'repo_slug': 'dmitry-ai/opencode-addons', 'classification': 'non_code'}
			]
			parent_create = [{'kind': 'issue_action', 'step': 4, 'action': 'create', 'repo': 'dmitry-ai/opencode-addons', 'number': 1, 'state': 'open'}]
			ok = IssueFirstEvaluator([*inits, *writes, *parent_create], project_root=proj).evaluate()
			self.assertTrue(ok['verified'], ok)
			self.assertEqual([], ok['violations'])
	# @used-by :mod:`unittest`
	def test_02_existing_repo_with_head_and_bypass_guards(self) -> None:
		from Df.Harness.Issue.IssueFirstEvaluator import IssueFirstEvaluator
		from Df.Harness.Issue.RepoInitExtractor import RepoInitExtractor
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo = base / 'existing'
			repo.mkdir()
			_git(repo, 'init', '-b', 'main')
			_git(repo, 'config', 'user.email', 'test@example.com')
			_git(repo, 'config', 'user.name', 'Test User')
			(repo / 'readme.md').write_text('# Existing\n', encoding='utf-8')
			_git(repo, 'add', 'readme.md')
			_git(repo, 'commit', '-m', 'init')
			self.assertEqual([], RepoInitExtractor(1, f'git -C "{repo}" init', [f'Command exited with code 0.\n\nReinitialized existing Git repository in {repo.as_posix()}/.git/\n'], cwd=base).extract())
			self.assertEqual([], RepoInitExtractor(1, f'git -C "{repo}" init -q', ['Command exited with code 0.\n'], cwd=base).extract())
			self.assertEqual([], RepoInitExtractor(1, f'git -C "{repo}" init --bare', ['Command exited with code 0.\n\nInitialized empty Git repository\n'], cwd=base).extract())
			sh_init = RepoInitExtractor(1, 'git init --shared sub_repo', ['Command exited with code 0.\n\nInitialized empty Git repository in sub_repo/.git/\n'], cwd=base).extract()
			self.assertEqual(str((base / 'sub_repo').resolve()), sh_init[0]['repo_root'])
			rem_only = RepoInitExtractor(1, f'git -C "{repo}" remote add origin https://github.com/acme/existing.git', ['Command exited with code 0.\n'], cwd=base).extract()
			bad_rem = IssueFirstEvaluator([*rem_only, {'kind': 'code_write', 'step': 2, 'path': str(repo / '.gitignore'), 'rel_path': '.gitignore', 'repo_root': str(repo), 'repo_slug': 'acme/existing', 'classification': 'non_code'}], project_root=base).evaluate()
			self.assertFalse(bad_rem['verified'], bad_rem)
			bad_nested = IssueFirstEvaluator([{'kind': 'code_write', 'step': 1, 'path': str(repo / 'sub/readme.md'), 'repo_root': str(repo), 'repo_slug': 'acme/existing', 'classification': 'non_code'}], project_root=base).evaluate()
			self.assertFalse(bad_nested['verified'], bad_nested)
			bad_retro = IssueFirstEvaluator([{'kind': 'code_write', 'step': 1, 'path': str(repo / '.gitignore'), 'rel_path': '.gitignore', 'repo_root': str(repo), 'repo_slug': 'acme/existing', 'classification': 'non_code'}, {'kind': 'repo_init', 'step': 2, 'action': 'gh_repo_create', 'repo_slug': 'acme/existing'}], project_root=base).evaluate()
			self.assertFalse(bad_retro['verified'], bad_retro)
	# @used-by :mod:`unittest`
	def test_03_unborn_head_pretool_and_dirty_scanner_allow_only_root_scaffold(self) -> None:
		from Df.Harness.Issue.DirtyIssueFirstScanner import DirtyIssueFirstScanner
		from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
		from Df.Harness.Issue.IssueFirstEvaluator import IssueFirstEvaluator
		from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			code = proj / '\u2c0f/\u227b/\u2655/\u26ef'
			code.mkdir(parents=True)
			_git(code, 'init', '-b', 'main')
			_git(code, 'remote', 'add', 'origin', 'https://github.com/acme/brand-new.git')
			tx = base / 'transcript.jsonl'
			tx.write_text(json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'Init repo'}) + '\n', encoding='utf-8')
			self.assertIsNone(IssueFirstPreToolEvaluator('write_file', {'Path': str(code / '.editorconfig'), 'Content': 'root = true\n'}, {'cwd': str(proj), 'transcriptPath': str(tx)}).evaluate())
			self.assertIsNotNone(IssueFirstPreToolEvaluator('write_file', {'Path': str(code / 'src/app.py'), 'Content': 'X = 1\n'}, {'cwd': str(proj), 'transcriptPath': str(tx)}).evaluate())
			(code / '.editorconfig').write_text('root = true\n', encoding='utf-8')
			(code / '.gitignore').write_text('*.pyc\n', encoding='utf-8')
			(code / 'readme.md').write_text('# Brand New\n', encoding='utf-8')
			self.assertEqual([], DirtyIssueFirstScanner(EvidenceWorkspace(), 'acme/brand-new', project_root=proj, repo_root=code).scan())
			ok = IssueFirstEvaluator([{'kind': 'code_write', 'step': 1, 'path': str(code / '.editorconfig'), 'rel_path': '.editorconfig', 'repo_root': str(code), 'repo_slug': 'acme/brand-new', 'classification': 'non_code'}], project_root=proj).evaluate()
			self.assertTrue(ok['verified'], ok)
			(code / 'src').mkdir()
			(code / 'src/app.py').write_text('X = 1\n', encoding='utf-8')
			self.assertEqual(['src/app.py'], DirtyIssueFirstScanner(EvidenceWorkspace(), 'acme/brand-new', project_root=proj, repo_root=code).scan())
			bad_prod = IssueFirstEvaluator([{'kind': 'code_write', 'step': 1, 'path': str(code / '.editorconfig'), 'rel_path': '.editorconfig', 'repo_root': str(code), 'repo_slug': 'acme/brand-new', 'classification': 'non_code'}, {'kind': 'code_write', 'step': 2, 'path': str(code / 'src/app.py'), 'rel_path': 'src/app.py', 'repo_root': str(code), 'repo_slug': 'acme/brand-new', 'classification': 'production'}], project_root=proj).evaluate()
			self.assertFalse(bad_prod['verified'], bad_prod)
	# @used-by :mod:`unittest`
	def test_04_issue_first_gate_shell_and_turn_helpers(self) -> None:
		from agent_tools import issue_first_gate
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			cmd = 'gh repo create acme/new-repo --public'
			out = 'Command exited with code 0.\n\nhttps://github.com/acme/new-repo\n'
			self.assertTrue(issue_first_gate.is_turn_issue_shell_command(cmd))
			turn_evs = issue_first_gate.build_turn_shell_issue_events(1, cmd, [out], cwd=root)
			self.assertEqual(1, len(turn_evs))
			self.assertEqual('repo_init', turn_evs[0]['kind'])
			recorded: list[dict] = []
			issue_first_gate.record_shell_issue_first_events(recorded, 1, cmd, root, cmd_outputs=[out])
			self.assertEqual(1, len(recorded))
			self.assertEqual('acme/new-repo', recorded[0]['repo_slug'])
if '__main__' == __name__:
	unittest.main()
