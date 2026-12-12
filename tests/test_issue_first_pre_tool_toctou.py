# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-12 "Unify pre-git-init target resolution across PreToolUse and IssueFirstEvaluator": https://github.com/dmitry-ai/harness/issues/682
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
# @used-by :meth:`IssueFirstPreToolToctouTests.test_01_gh_repo_create_before_git_init_blocks_code_and_allows_scaffold()`
# @used-by :meth:`IssueFirstPreToolToctouTests.test_02_git_init_without_origin_resolves_pending_gh_repo_create()`
# @used-by :meth:`IssueFirstPreToolToctouTests.test_03_git_init_and_remote_add_blocked_after_earlier_unauthorized_code_write()`
# @used-by :meth:`IssueFirstPreToolToctouTests.test_04_pretool_and_post_turn_evaluator_roundtrip_parity()`
# @used-by :meth:`IssueFirstPreToolToctouTests.test_06_scoped_source_and_non_github_remote_do_not_false_positive()`
# @used-by :meth:`IssueFirstPreToolToctouTests.test_07_compound_init_scaffold_multiple_creates_and_source_dot()`
def _write_tx(path: Path, rows: list[dict]) -> Path:
	path.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), encoding='utf-8')
	return path
# @used-by :mod:`unittest`
class IssueFirstPreToolToctouTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_gh_repo_create_before_git_init_blocks_code_and_allows_scaffold(self) -> None:
		from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'OpenCode/Addons'
			code = proj / '\u2c0f/\u227b/\u2655/\u26ef'
			code.mkdir(parents=True)
			tx = _write_tx(base / 'tx.jsonl', [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Create opencode-addons'}
				,{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'gh repo create dmitry-ai/opencode-addons --public; gh repo create dmitry-ai/opencode-addons--meta --private'}}]}
				,{'step_index': 2, 'type': 'GENERIC', 'content': 'Command exited with code 0.\n\nhttps://github.com/dmitry-ai/opencode-addons\nhttps://github.com/dmitry-ai/opencode-addons--meta\n'}
			])
			self.assertIsNone(IssueFirstPreToolEvaluator('write_file', {'Path': str(code / '.editorconfig'), 'Content': 'root = true\n'}, {'cwd': str(proj), 'transcriptPath': str(tx)}).evaluate())
			self.assertIsNone(IssueFirstPreToolEvaluator('write_file', {'Path': str(proj / '.gitignore'), 'Content': '*.lock\n'}, {'cwd': str(proj), 'transcriptPath': str(tx)}).evaluate())
			err_prod = IssueFirstPreToolEvaluator('write_file', {'Path': str(code / 'src/app.py'), 'Content': 'X = 1\n'}, {'cwd': str(proj), 'transcriptPath': str(tx)}).evaluate()
			self.assertIsNotNone(err_prod)
			self.assertIn('ISSUE-FIRST-GATE', err_prod)
			self.assertIn('dmitry-ai/opencode-addons', err_prod)
			standalone = base / 'my-tool'
			standalone.mkdir()
			tx_sa = _write_tx(base / 'tx_sa.jsonl', [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Create my-tool'}
				,{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'gh repo create acme/my-tool --public'}}]}
				,{'step_index': 2, 'type': 'GENERIC', 'content': 'Command exited with code 0.\n\nhttps://github.com/acme/my-tool\n'}
			])
			err_sa = IssueFirstPreToolEvaluator('write_file', {'Path': str(standalone / 'tool.py'), 'Content': 'X = 1\n'}, {'cwd': str(base), 'transcriptPath': str(tx_sa)}).evaluate()
			self.assertIsNotNone(err_sa)
			self.assertIn('acme/my-tool', err_sa)
	# @used-by :mod:`unittest`
	def test_02_git_init_without_origin_resolves_pending_gh_repo_create(self) -> None:
		from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			custom = base / 'custom_dir'
			custom.mkdir()
			subprocess.run(['git', 'init', '-b', 'main', str(custom)], check=True, capture_output=True)
			tx = _write_tx(base / 'tx.jsonl', [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Create custom_dir'}
				,{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'gh repo create acme/custom-app --source "{custom}" --public'}}]}
				,{'step_index': 2, 'type': 'GENERIC', 'content': 'Command exited with code 0.\n\nhttps://github.com/acme/custom-app\n'}
			])
			self.assertIsNone(IssueFirstPreToolEvaluator('write_file', {'Path': str(custom / '.gitignore'), 'Content': '*.pyc\n'}, {'cwd': str(base), 'transcriptPath': str(tx)}).evaluate())
			err_prod = IssueFirstPreToolEvaluator('write_file', {'Path': str(custom / 'app.py'), 'Content': 'X = 1\n'}, {'cwd': str(base), 'transcriptPath': str(tx)}).evaluate()
			self.assertIsNotNone(err_prod)
			self.assertIn('acme/custom-app', err_prod)
	# @used-by :mod:`unittest`
	def test_03_git_init_and_remote_add_blocked_after_earlier_unauthorized_code_write(self) -> None:
		from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			fresh = base / 'fresh'
			fresh.mkdir()
			tx_bad = _write_tx(base / 'tx_bad.jsonl', [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Create fresh repo'}
				,{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(fresh / 'src/app.py'), 'Content': 'X = 1\n'}}]}
				,{'step_index': 2, 'type': 'GENERIC', 'content': 'Created file.'}
			])
			init_cmd = f'git -C "{fresh}" init -b main; git -C "{fresh}" remote add origin https://github.com/acme/fresh.git'
			err_init = IssueFirstPreToolEvaluator('run_command', {'CommandLine': init_cmd}, {'cwd': str(base), 'transcriptPath': str(tx_bad)}).evaluate()
			self.assertIsNotNone(err_init)
			self.assertIn('ISSUE-FIRST-GATE', err_init)
			tx_ok = _write_tx(base / 'tx_ok.jsonl', [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Scaffold fresh repo'}
				,{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(fresh / '.editorconfig'), 'Content': 'root = true\n'}}]}
				,{'step_index': 2, 'type': 'GENERIC', 'content': 'Created file.'}
			])
			self.assertIsNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': init_cmd}, {'cwd': str(base), 'transcriptPath': str(tx_ok)}).evaluate())
	# @used-by :mod:`unittest`
	def test_04_pretool_and_post_turn_evaluator_roundtrip_parity(self) -> None:
		from Df.Harness.Issue.IssueFirstEvaluator import IssueFirstEvaluator
		from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'OpenCode/Addons'
			code = proj / '\u2c0f/\u227b/\u2655/\u26ef'
			code.mkdir(parents=True)
			ev_dir = proj / '\ua616/KB/Evidence/GitHub/dmitry-ai__opencode-addons'
			ev_dir.mkdir(parents=True)
			(ev_dir / 'issue-1.json').write_text(json.dumps({'number': 1, 'repo': 'dmitry-ai/opencode-addons', 'state': 'open', 'body': '## Problem\nDetails.\n'}), encoding='utf-8')
			rows = [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Initialize opencode-addons'}
				,{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'gh repo create dmitry-ai/opencode-addons --public'}}]}
				,{'step_index': 2, 'type': 'GENERIC', 'content': 'Command exited with code 0.\n\nhttps://github.com/dmitry-ai/opencode-addons\n'}
			]
			tx = _write_tx(base / 'tx.jsonl', rows)
			for rel in ('.editorconfig', '.gitignore', 'readme.md'):
				self.assertIsNone(IssueFirstPreToolEvaluator('write_file', {'Path': str(code / rel), 'Content': 'x\n'}, {'cwd': str(proj), 'transcriptPath': str(tx)}).evaluate())
				rows.extend([{'step_index': len(rows), 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(code / rel)}}]}, {'step_index': len(rows) + 1, 'type': 'GENERIC', 'content': 'Created file.'}])
			_write_tx(tx, rows)
			subprocess.run(['git', 'init', '-b', 'main', str(code)], check=True, capture_output=True)
			subprocess.run(['git', '-C', str(code), 'remote', 'add', 'origin', 'https://github.com/dmitry-ai/opencode-addons.git'], check=True, capture_output=True)
			rows.extend([
				{'step_index': len(rows), 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'git -C "{code}" init -b main; git -C "{code}" remote add origin https://github.com/dmitry-ai/opencode-addons.git'}}]}
				,{'step_index': len(rows) + 1, 'type': 'GENERIC', 'content': f'Command exited with code 0.\n\nInitialized empty Git repository in {code.as_posix()}/.git/\n'}
				,{'step_index': len(rows) + 2, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python scripts/df_github_issue.py create --repo dmitry-ai/opencode-addons --title "Problem" --body-file b.md'}}]}
				,{'step_index': len(rows) + 3, 'type': 'GENERIC', 'content': 'Command exited with code 0.\n\n' + json.dumps({'ok': True, 'action': 'create', 'repo': 'dmitry-ai/opencode-addons', 'number': 1, 'state': 'open', 'html_url': 'https://github.com/dmitry-ai/opencode-addons/issues/1', 'verified': True}) + '\n'}
			])
			_write_tx(tx, rows)
			self.assertIsNone(IssueFirstPreToolEvaluator('write_file', {'Path': str(code / 'tests/test_a.py'), 'Content': 'assert True\n'}, {'cwd': str(proj), 'transcriptPath': str(tx)}).evaluate())
			events, reqs = IssueFirstPreToolEvaluator.extract_antigravity_events(tx, cwd=proj)
			res = IssueFirstEvaluator(events, requests=reqs, project_root=proj).evaluate()
			self.assertTrue(res['verified'], res)
	# @used-by :mod:`unittest`
	def test_05_turn_scanner_trace_effects_and_codex_propagate_pending_repo_inits(self) -> None:
		from Df.Harness.Issue.IssueFirstEvaluator import IssueFirstEvaluator
		from Df.Harness.lib.trace_effects import dfh_init_turn_accumulator, dfh_merge_turn_accumulators, dfh_record_normalized_tool_effects
		from agent_tools.issue_first_gate import build_turn_shell_issue_events
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			tool_dir = base / 'my-tool'
			tool_dir.mkdir()
			acc_ag = dfh_init_turn_accumulator(extra={'turn_id': 't1', 'start_step': 0, 'requests': [], 'owned': True})
			dfh_record_normalized_tool_effects(base, 1, 'run_command', {'CommandLine': 'gh repo create acme/my-tool --public'}, '', acc_ag, track_turn_steps=True, cmd_outputs=['Command exited with code 0.\n\nhttps://github.com/acme/my-tool\n'])
			dfh_record_normalized_tool_effects(base, 2, 'write_file', {'Path': str(tool_dir / 'app.py'), 'Content': 'X = 1\n'}, '', acc_ag, track_turn_steps=True, cmd_outputs=['Created file.'])
			merged_ag = dfh_merge_turn_accumulators([acc_ag])
			res_ag = IssueFirstEvaluator(merged_ag['issue_first_events'], project_root=base).evaluate()
			self.assertFalse(res_ag['verified'], res_ag)
			acc_cx = dfh_init_turn_accumulator(extra={'turn_id': 't2', 'start_step': 0, 'requests': [], 'owned': True})
			lib_p = (tool_dir / 'lib.py').as_posix()
			dfh_record_normalized_tool_effects(base, 1, 'apply_patch', {}, f'*** Begin Patch\n*** Add File: {lib_p}\n+X = 1\n*** End Patch\n', acc_cx)
			acc_cx['issue_first_events'].extend(build_turn_shell_issue_events(2, 'gh repo create acme/my-tool --public', ['Command exited with code 0.\n\nhttps://github.com/acme/my-tool\n'], cwd=base))
			merged_cx = dfh_merge_turn_accumulators([acc_cx])
			res_cx = IssueFirstEvaluator(merged_cx['issue_first_events'], project_root=base).evaluate()
			self.assertFalse(res_cx['verified'], res_cx)
	# @used-by :mod:`unittest`
	def test_06_scoped_source_and_non_github_remote_do_not_false_positive(self) -> None:
		from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			code_a = base / 'ProjA/\u2c0f/\u227b/\u2655/\u26ef'
			code_b = base / 'ProjB/\u2c0f/\u227b/\u2655/\u26ef'
			code_a.mkdir(parents=True)
			code_b.mkdir(parents=True)
			gitlab_repo = base / 'my-tool'
			gitlab_repo.mkdir()
			subprocess.run(['git', 'init', '-b', 'main', str(gitlab_repo)], check=True, capture_output=True)
			subprocess.run(['git', '-C', str(gitlab_repo), 'remote', 'add', 'origin', 'https://gitlab.com/corp/my-tool.git'], check=True, capture_output=True)
			tx_scoped = _write_tx(base / 'tx_scoped.jsonl', [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Create ProjA'}
				,{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'gh repo create acme/proj-a --source "{code_a}" --public'}}]}
				,{'step_index': 2, 'type': 'GENERIC', 'content': 'Command exited with code 0.\n\nhttps://github.com/acme/proj-a\n'}
			])
			self.assertIsNone(IssueFirstPreToolEvaluator('write_file', {'Path': str(code_b / 'app.py'), 'Content': 'X = 1\n'}, {'cwd': str(base), 'transcriptPath': str(tx_scoped)}).evaluate())
			tx_gitlab = _write_tx(base / 'tx_gitlab.jsonl', [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Create my-tool'}
				,{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'gh repo create acme/my-tool --public'}}]}
				,{'step_index': 2, 'type': 'GENERIC', 'content': 'Command exited with code 0.\n\nhttps://github.com/acme/my-tool\n'}
			])
			self.assertIsNone(IssueFirstPreToolEvaluator('write_file', {'Path': str(gitlab_repo / 'app.py'), 'Content': 'X = 1\n'}, {'cwd': str(base), 'transcriptPath': str(tx_gitlab)}).evaluate())
	# @used-by :mod:`unittest`
	def test_07_compound_init_scaffold_multiple_creates_and_source_dot(self) -> None:
		from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
		from Df.Harness.Issue.RepoInitExtractor import RepoInitExtractor
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			code = base / 'ProjC/\u2c0f/\u227b/\u2655/\u26ef'
			code.mkdir(parents=True)
			tx = _write_tx(base / 'tx.jsonl', [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Compound init'}])
			ec_p = code / '.editorconfig'
			compound = f'git -C "{code}" init -b main; git -C "{code}" remote add origin https://github.com/acme/proj-c.git; Set-Content -Path "{ec_p}" -Value "root=true"'
			self.assertIsNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': compound}, {'cwd': str(base), 'transcriptPath': str(tx)}).evaluate())
			code_a = base / 'app-a/\u2c0f/\u227b/\u2655/\u26ef'
			code_b = base / 'app-b/\u2c0f/\u227b/\u2655/\u26ef'
			code_a.mkdir(parents=True)
			code_b.mkdir(parents=True)
			tx_multi = _write_tx(base / 'tx_multi.jsonl', [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Create two'}
				,{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'gh repo create acme/app-a --public; gh repo create acme/app-b --public'}}]}
				,{'step_index': 2, 'type': 'GENERIC', 'content': 'Command exited with code 0.\n\nhttps://github.com/acme/app-a\nhttps://github.com/acme/app-b\n'}
			])
			err_b = IssueFirstPreToolEvaluator('write_file', {'Path': str(code_b / 'src/app.py'), 'Content': 'X = 1\n'}, {'cwd': str(base), 'transcriptPath': str(tx_multi)}).evaluate()
			self.assertIsNotNone(err_b)
			self.assertIn('acme/app-b', err_b)
			self.assertIsNone(IssueFirstPreToolEvaluator('write_file', {'Path': str(code / 'src/app.py'), 'Content': 'X = 1\n'}, {'cwd': str(base), 'transcriptPath': str(tx_multi)}).evaluate())
			standalone = base / 'dot-repo'
			standalone.mkdir()
			tx_dot = _write_tx(base / 'tx_dot.jsonl', [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Dot source'}
				,{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'gh repo create --source . --public'}}]}
				,{'step_index': 2, 'type': 'GENERIC', 'content': 'Command exited with code 0.\n\nhttps://github.com/acme/dot-repo\n'}
			])
			self.assertIsNotNone(IssueFirstPreToolEvaluator('write_file', {'Path': str(standalone / 'src/app.py'), 'Content': 'X = 1\n'}, {'cwd': str(standalone), 'transcriptPath': str(tx_dot)}).evaluate())
			self.assertEqual('_pending/dot-repo', RepoInitExtractor(1, 'gh repo create --source . --public', (), cwd=standalone, require_success=False).extract()[0]['repo_slug'])
			set_url = RepoInitExtractor(1, f'git -C "{standalone}" remote set-url origin https://github.com/acme/dot-repo.git', ['Command exited with code 0.\n'], cwd=base).extract()
			self.assertEqual('acme/dot-repo', set_url[0]['repo_slug'])
if '__main__' == __name__:
	unittest.main()
