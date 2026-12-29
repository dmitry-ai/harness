# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Apps.Magento.Aspect.ForeignVendorPatchCheck import ForeignVendorPatchCheck
from Df.Harness.Arch.ReviewerCallFilter import ReviewerCallFilter
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.LocalBindingResolver import LocalBindingResolver
from Df.Harness.Command.ShellWriteTargetInspector import ShellWriteTargetInspector
from Df.Harness.Git.IssueActionExtractor import IssueActionExtractor as _warm_iae
from Df.Harness.Git.RepoGate import RepoGate as _warm_rg
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace as _warm_ew
from Df.Harness.Issue.IssueFirstBgScanner import IssueFirstBgScanner as _warm_bg
from Df.Harness.Issue.IssueFirstCheckpointStore import IssueFirstCheckpointStore as _warm_cs
from Df.Harness.Issue.IssueFirstEvaluator import IssueFirstEvaluator as _warm_ife
from Df.Harness.Issue.IssueFirstInheritor import IssueFirstInheritor as _warm_inh
from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
from Df.Harness.Issue.PendingRepoResolver import PendingRepoResolver as _warm_pr
from Df.Harness.Issue.RepoInitExtractor import RepoInitExtractor
from Df.Harness.Tdd.CommandInspector import CommandInspector
from Df.Harness.lib import hook_opencode_ops as _warm_oc
from agent_tools import issue_first_gate as _warm_ifg
from agent_tools import path_registry as _warm_path
from agent_tools import tdd_gate as _warm_tg
import json
import tempfile
import unittest
# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
class T62(unittest.TestCase):
	_WARM = (_warm_bg, _warm_cs, _warm_ew, _warm_iae, _warm_ife, _warm_ifg, _warm_inh, _warm_oc, _warm_path, _warm_pr, _warm_rg, _warm_tg)
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			src, dst = (root / '2025-09-03', root / '2026-12-26')
			cmd = f"$src = '{src.as_posix()}'; $dst = '{dst.as_posix()}'; foreach ($f in @('.gitignore', 'composer.json', 'composer.lock')) {{ Copy-Item \"$src/$f\" \"$dst/$f\" }}; Copy-Item \"$src/a.txt\" \"$dst/$f\""
			invs = CommandParser.parse_all(cmd)
			self.assertEqual(4, len(invs))
			self.assertEqual([dst / '.gitignore', dst / 'composer.json', dst / 'composer.lock'], CommandInspector.shell_write_targets(cmd, cwd=root))
			cmd_comma = f"foreach ($x in 'one.php', 'two.php') {{ Set-Content -Path \"{dst.as_posix()}/$x\" -Value ok }}"
			self.assertEqual([dst / 'one.php', dst / 'two.php'], CommandInspector.shell_write_targets(cmd_comma, cwd=root))
			self.assertFalse(CommandInspector.has_unresolved_dynamic_write(cmd_comma, cwd=root))
			self.assertTrue(CommandInspector.has_unresolved_dynamic_write(cmd, cwd=root))
			self.assertEqual(('f', ['.gitignore', 'composer.json']), LocalBindingResolver().parse_foreach_literal_header("$f in @('.gitignore', 'composer.json')"))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			dyn = f"$src = '{root.as_posix()}/a'; $dst = '{root.as_posix()}/b'; foreach ($f in $files) {{ Copy-Item \"$src/$f\" \"$dst/$f\" }}"
			self.assertEqual([], CommandInspector.concrete_write_targets(dyn, cwd=root))
			self.assertEqual([], CommandInspector.shell_write_targets(dyn, cwd=root))
			self.assertTrue(CommandInspector.has_unresolved_dynamic_write(dyn, cwd=root))
			self.assertEqual([f'{root.as_posix()}/b/$f'], CommandInspector.unresolved_dynamic_write_targets(dyn, cwd=root))
			self.assertTrue(CommandInspector.has_unresolved_dynamic_write('echo hi > "%OUT%/app.php"', cwd=root))
			self.assertTrue(CommandInspector.has_unresolved_dynamic_write('Copy-Item a.txt (Get-Path)', cwd=root))
			self.assertFalse(CommandInspector.has_unresolved_dynamic_write('foreach ($f in $files) { Get-Content "$f" }', cwd=root))
			self.assertFalse(CommandInspector.has_unresolved_dynamic_write("Set-Content -Path 'foo$bar.txt' -Value 1", cwd=root))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			cmd = f"Copy-Item -Destination '{(root / 'dst.php').as_posix()}' -Path '{(root / 'src.php').as_posix()}' -Force"
			self.assertEqual([root / 'dst.php'], CommandInspector.concrete_write_targets(cmd, cwd=root))
			cmd_mv = f"Move-Item -Path '{(root / 'a.php').as_posix()}' -Destination '{(root / 'b.php').as_posix()}'"
			self.assertEqual([root / 'b.php'], CommandInspector.concrete_write_targets(cmd_mv, cwd=root))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		self.assertTrue(ReviewerCallFilter.is_unsafe_reviewer_command('foreach ($f in $files) { Copy-Item "a/$f" "b/$f" }'))
		self.assertTrue(ReviewerCallFilter.is_unsafe_reviewer_command('echo hi > "${out}/x.txt"'))
		self.assertFalse(ReviewerCallFilter.is_unsafe_reviewer_command('foreach ($f in $files) { Get-Content "$f" }'))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			store = self._seed_magento_proj(root)
			chk = ForeignVendorPatchCheck()
			ctx_dyn = StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='shell_command', repo_root=str(store), tool_name='run_command'), tool_args={'CommandLine': 'foreach ($f in $files) { Copy-Item "a/$f" "vendor/$f" }'})
			self.assertTrue(bool(chk.evaluate(ctx_dyn)))
			ctx_ro = StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='shell_command', repo_root=str(store), tool_name='run_command'), tool_args={'CommandLine': 'foreach ($f in $files) { Get-Content "$f" }'})
			self.assertEqual((), chk.evaluate(ctx_ro))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			src, dst = (root / '2025-09-03', root / '2026-12-26')
			self._seed_git_repo(src, 'innomuebles/m2')
			dst.mkdir()
			cmd_ps = f"Copy-Item -Recurse -Path '{(src / '.git').as_posix()}' -Destination '{(dst / '.git').as_posix()}'"
			evs = RepoInitExtractor(1, cmd_ps, (), cwd=root, require_success=False).extract()
			self.assertEqual(1, len(evs))
			self.assertEqual(('git_dir_copy', 'innomuebles/m2', str(dst)), (evs[0]['action'], evs[0]['repo_slug'], evs[0]['repo_root']))
			cmd_cp = f"cp -r '{(src / '.git').as_posix()}' '{dst.as_posix()}'"
			evs2 = RepoInitExtractor(2, cmd_cp, (), cwd=root, require_success=False).extract()
			self.assertEqual(('git_dir_copy', 'innomuebles/m2', str(dst)), (evs2[0]['action'], evs2[0]['repo_slug'], evs2[0]['repo_root']))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			src = root / '2025-09-03'
			self._seed_git_repo(src, 'innomuebles/m2')
			tp = self._seed_transcript(root, [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'sync'}])
			pay = {'cwd': str(src), 'transcriptPath': str(tp)}
			err_dyn = IssueFirstPreToolEvaluator('run_command', {'CommandLine': f'foreach ($f in $files) {{ Copy-Item "{src.as_posix()}/$f" "{src.as_posix()}/out/$f" }}'}, pay).evaluate()
			self.assertTrue(None is not err_dyn and 'unresolved dynamic' in err_dyn.lower())
			self.assertIsNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': f'Set-Content -Path "{(src / "\ua616/data/scratch").as_posix()}/$name.txt" -Value ok'}, pay).evaluate())
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			proj, store = (root / 'proj', root / 'proj/store')
			self._seed_git_repo(store, 'innomuebles/m2')
			(proj / '\ua616').mkdir(parents=True)
			(proj / '\ua616/environments.json').write_text(json.dumps({'environments': {'local': {'root_dir': store.as_posix()}}}), encoding='utf-8')
			tp = self._seed_transcript(root, [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'pull'}])
			cmd_live = f'python harness.py magento-sync pull-snapshot "{proj.as_posix()}" --env production --mode delta'
			err = IssueFirstPreToolEvaluator('run_command', {'CommandLine': cmd_live}, {'cwd': str(proj), 'transcriptPath': str(tp)}).evaluate()
			self.assertTrue(None is not err and 'innomuebles/m2' in err)
			cmd_dry = cmd_live + ' --dry-run'
			self.assertIsNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': cmd_dry}, {'cwd': str(proj), 'transcriptPath': str(tp)}).evaluate())
			tp_ok = self._seed_transcript(root, [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'pull'}, {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python df_github_issue.py create --repo innomuebles/m2'}}]}, {'step_index': 2, 'type': 'GENERIC', 'content': json.dumps({'action': 'create', 'html_url': 'https://github.com/innomuebles/m2/issues/62', 'number': 62, 'ok': True, 'repo': 'innomuebles/m2', 'state': 'open', 'verified': True})}])
			self.assertIsNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': cmd_live}, {'cwd': str(proj), 'transcriptPath': str(tp_ok)}).evaluate())
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			src, dst = (root / '2025-09-03', root / '2026-12-26')
			self._seed_git_repo(src, 'innomuebles/m2')
			dst.mkdir()
			tp = self._seed_transcript(root, [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'sync'}])
			cmd_git = f"Copy-Item -Recurse '{(src / '.git').as_posix()}' '{(dst / '.git').as_posix()}'; foreach ($f in @('.gitignore', 'composer.json')) {{ Copy-Item \"{(src).as_posix()}/$f\" \"{(dst).as_posix()}/$f\" }}"
			err_git = IssueFirstPreToolEvaluator('run_command', {'CommandLine': cmd_git}, {'cwd': str(root), 'transcriptPath': str(tp)}).evaluate()
			self.assertTrue(None is not err_git and 'innomuebles/m2' in err_git)
			tp_ok = self._seed_transcript(root, [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'sync'}, {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python df_github_issue.py create --repo innomuebles/m2'}}]}, {'step_index': 2, 'type': 'GENERIC', 'content': json.dumps({'action': 'create', 'html_url': 'https://github.com/innomuebles/m2/issues/62', 'number': 62, 'ok': True, 'repo': 'innomuebles/m2', 'state': 'open', 'verified': True})}])
			self.assertIsNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': cmd_git}, {'cwd': str(root), 'transcriptPath': str(tp_ok)}).evaluate())
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			store = self._seed_magento_proj(root)
			chk = ForeignVendorPatchCheck()
			vendor_f = (store / 'vendor/magento/module-catalog/Block/Product.php').as_posix()
			ctx_var = StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='shell_command', repo_root=str(store), tool_name='run_command'), tool_args={'CommandLine': f"$p = '{vendor_f}'; Set-Content -Path \"$p\" -Value 'x'"})
			self.assertTrue(bool(chk.evaluate(ctx_var)))
			ctx_sub = StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='shell_command', repo_root=str(store), tool_name='run_command'), tool_args={'CommandLine': 'pwsh -Command \'foreach ($f in $files) { Copy-Item a.php "vendor/$f" }\''})
			self.assertTrue(bool(chk.evaluate(ctx_sub)))
			scr = (root / '\ua616/data/scratch').as_posix()
			ctx_scr = StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='shell_command', repo_root=str(store), tool_name='run_command'), tool_args={'CommandLine': f'Set-Content -Path "{scr}/$name.txt" -Value ok'})
			self.assertEqual((), chk.evaluate(ctx_scr))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write('echo hi > $(Get-Path)', cwd=root))
			self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write('echo hi > (Get-Path)', cwd=root))
			self.assertTrue(ReviewerCallFilter.is_unsafe_reviewer_command('echo hi > $(Get-Path)'))
			cmd_var = f"$dst = '{root.as_posix()}'; echo hi > \"$dst/a.php\""
			self.assertEqual([root / 'a.php'], ShellWriteTargetInspector.concrete_write_targets(cmd_var, cwd=root))
			self.assertFalse(ShellWriteTargetInspector.has_unresolved_dynamic_write(cmd_var, cwd=root))
			cmd_fe = f"foreach ($f in @('a.php', 'b.php')) {{ echo hi > \"{root.as_posix()}/$f\" }}"
			self.assertEqual([root / 'a.php', root / 'b.php'], ShellWriteTargetInspector.concrete_write_targets(cmd_fe, cwd=root))
			self.assertFalse(ShellWriteTargetInspector.has_unresolved_dynamic_write(cmd_fe, cwd=root))
			self.assertEqual([root / 'foo$bar.txt'], ShellWriteTargetInspector.concrete_write_targets("echo hi > 'foo$bar.txt'", cwd=root))
			self.assertFalse(ShellWriteTargetInspector.has_unresolved_dynamic_write("echo hi > 'foo$bar.txt'", cwd=root))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			for cmd in ('$p = $(Get-Location); Set-Content -Path "$p/a.php" -Value x', '$p = (Get-Item foo).FullName; Set-Content -Path "$p" -Value x', "$p = Join-Path $root 'a.php'; Set-Content -Path \"$p\" -Value x", "$p = 'C:/ok'; $p = $(Get-Location); Set-Content -Path \"$p/a.php\" -Value x"):
				self.assertEqual([], ShellWriteTargetInspector.concrete_write_targets(cmd, cwd=root), cmd)
				self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write(cmd, cwd=root), cmd)
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			src, dst = (root / '2025-09-03', root / '2026-12-26')
			self._seed_git_repo(src, 'innomuebles/m2')
			dst.mkdir()
			tp = self._seed_transcript(root, [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'sync'}, {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python df_github_issue.py create --repo innomuebles/m2'}}]}, {'step_index': 2, 'type': 'GENERIC', 'content': json.dumps({'action': 'create', 'html_url': 'https://github.com/innomuebles/m2/issues/62', 'number': 62, 'ok': True, 'repo': 'innomuebles/m2', 'state': 'open', 'verified': True})}, {'step_index': 3, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f"Copy-Item -Recurse '{(src / '.git').as_posix()}' '{(dst / '.git').as_posix()}'"}}]}, {'step_index': 4, 'type': 'GENERIC', 'content': 'Command exited with code 0.'}, {'step_index': 5, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python df_github_issue.py close --repo innomuebles/m2 --issue 62'}}]}, {'step_index': 6, 'type': 'GENERIC', 'content': json.dumps({'action': 'close', 'html_url': 'https://github.com/innomuebles/m2/issues/62', 'number': 62, 'ok': True, 'repo': 'innomuebles/m2', 'state': 'closed', 'verified': True})}])
			out_f = (root / 'scratch/out.txt').as_posix()
			err = IssueFirstPreToolEvaluator('run_command', {'CommandLine': f'echo hi > "{out_f}"'}, {'cwd': str(root), 'transcriptPath': str(tp)}).evaluate()
			self.assertIsNone(err)
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			proj, store = (root / 'proj', root / 'proj/store')
			self._seed_git_repo(store, 'innomuebles/m2')
			(proj / '\ua616').mkdir(parents=True)
			(proj / '\ua616/environments.json').write_text(json.dumps({'environments': {'local': {'root_dir': store.as_posix()}}}), encoding='utf-8')
			self.assertEqual([store], ShellWriteTargetInspector.magento_pull_snapshot_targets(f'python harness.py magento-sync pull-snapshot --format json "{proj.as_posix()}" --env production', cwd=root))
			self.assertEqual([store], ShellWriteTargetInspector.magento_pull_snapshot_targets(f'python upwork_project.py magento-sync --env production pull-snapshot "{proj.as_posix()}"', cwd=root))
			proj_p = root / 'proj_paths'
			(proj_p / '\ua616').mkdir(parents=True)
			(proj_p / '\ua616/paths.json').write_text(json.dumps({'paths': {'client_code_dir': store.as_posix()}, 'version': 1}), encoding='utf-8')
			self.assertEqual(store, ShellWriteTargetInspector.resolve_project_store(proj_p))
			self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write('python harness.py magento-sync pull-snapshot "$proj" --env production', cwd=root))
			self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write('python -c "open(\'$dst/$f\', \'w\').write(\'x\')"', cwd=root))
			self.assertEqual([], ShellWriteTargetInspector.concrete_write_targets('python -c "open(\'$dst/$f\', \'w\').write(\'x\')"', cwd=root))
			self.assertEqual([root / 'x.txt'], ShellWriteTargetInspector.concrete_write_targets(f"$p = '{(root / 'x.txt').as_posix()}'; [System.IO.File]::WriteAllText(\"$p\", 'hi')", cwd=root))
			self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write('[System.IO.File]::WriteAllText((Get-Path), "hi")', cwd=root))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			src, dst = (root / '2025-09-03', root / '2026-12-26')
			self._seed_git_repo(src, 'innomuebles/m2')
			dst.mkdir()
			for cmd in (f"Copy-Item -Path '{(src / '.git').as_posix()}' '{(dst / '.git').as_posix()}'", f"Copy-Item -Path:'{(src / '.git').as_posix()}' -Destination:'{(dst / '.git').as_posix()}'", f"cp --target-directory='{dst.as_posix()}' '{(src / '.git').as_posix()}'"):
				evs = RepoInitExtractor(1, cmd, (), cwd=root, require_success=False).extract()
				self.assertEqual(1, len(evs), cmd)
				self.assertEqual(('git_dir_copy', 'innomuebles/m2', str(dst)), (evs[0]['action'], evs[0]['repo_slug'], evs[0]['repo_root']), cmd)
			items = ', '.join((f"'{i}'" for i in range(16)))
			nested = f'foreach ($a in @({items})) {{ foreach ($b in @({items})) {{ Copy-Item "src/$a/$b" "dst/$a/$b" }} }}'
			invs = CommandParser.parse_all(nested)
			self.assertLessEqual(len(invs), 80)
			self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write(nested, cwd=root))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			scr = (root / '\ua616/data/scratch/ok.txt').as_posix()
			for cmd in (f"$f = '{scr}'; foreach ($f in $files) {{ Copy-Item 'a.php' \"$f\" }}", f"f='{scr}'; foreach ($f in $files) {{ Copy-Item 'a.php' \"$f\" }}", f"$p = '{scr}'; foreach ($f in $files) {{ $p = $f }}; Set-Content -Path \"$p\" -Value 'x'", f"$p = '{scr}'; foreach ($f in @('vendor/a.php')) {{ $p = $f }}; Set-Content -Path \"$p\" -Value 'x'", f"$f = '{(root / 'ok.txt').as_posix()}'; foreach ($f in @('a.php')) {{ Copy-Item 's' \"$f\" }}; Copy-Item 's' \"$f\"", "$p=(Get-Location); Copy-Item 'a.php' \"C:/repo/$p\"", f"$p = '{scr}'; $p=(Join-Path $root 'vendor/a.php'); Set-Content \"$p\" x", f"$p = '{scr}'; $p = & Get-Location; Set-Content \"$p\" x"):
				self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write(cmd, cwd=root), cmd)
			self.assertEqual([], ShellWriteTargetInspector.concrete_write_targets("$p=(Get-Location); Copy-Item 'a.php' \"C:/repo/$p\"", cwd=root))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :mod:`unittest`
	def t17(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			src, dst = (root / 'src', root / 'dst')
			self._seed_git_repo(src, 'innomuebles/m2')
			dst.mkdir()
			for cmd in ("$out = Copy-Item 'a.php' 'vendor/a.php'", "$x = $(Copy-Item 'a.php' 'vendor/a.php')", "$x = 'hi' > 'vendor/a.php'", 'x=$(cp a.php vendor/a.php)', "$x=$(Copy-Item 'a.php' 'vendor/a.php')", "$x = [System.IO.File]::WriteAllText('vendor/a.php','x')", "$x=[System.IO.File]::WriteAllText('vendor/a.php','x')", "$x = \"$(Copy-Item 'a.php' 'vendor/a.php')\""):
				self.assertEqual([root / 'vendor/a.php'], ShellWriteTargetInspector.concrete_write_targets(cmd, cwd=root), cmd)
			evs = RepoInitExtractor(1, f"$null = Copy-Item -Recurse '{(src / '.git').as_posix()}' '{(dst / '.git').as_posix()}'", (), cwd=root, require_success=False).extract()
			self.assertEqual(1, len(evs))
			self.assertEqual('innomuebles/m2', evs[0]['repo_slug'])
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :mod:`unittest`
	def t18(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			proj, store = (root / 'proj', root / 'proj/store')
			self._seed_git_repo(store, 'innomuebles/m2')
			(proj / '\ua616').mkdir(parents=True)
			(proj / '\ua616/environments.json').write_text(json.dumps({'environments': {'local': {'root_dir': store.as_posix()}}}), encoding='utf-8')
			tp = self._seed_transcript(root, [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'pull'}])
			err1 = IssueFirstPreToolEvaluator('run_command', {'CommandLine': 'python harness.py magento-sync pull-snapshot "$proj" --env production'}, {'cwd': str(proj), 'transcriptPath': str(tp)}).evaluate()
			self.assertTrue(None is not err1 and 'unresolved dynamic' in err1.lower())
			err2 = IssueFirstPreToolEvaluator('run_command', {'CommandLine': 'Copy-Item a.php "$dst/x.php"'}, {'cwd': str(proj), 'transcriptPath': str(tp)}).evaluate()
			self.assertTrue(None is not err2 and 'unresolved dynamic' in err2.lower())
			self.assertEqual([], ShellWriteTargetInspector.magento_pull_snapshot_targets(f'python harness.py magento-sync pull-snapshot "{proj.as_posix()}" --store-root "$store" --env production', cwd=proj))
			self.assertIsNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': f'Set-Content -Path "{(proj / "\ua616/data/scratch").as_posix()}/$n.txt" -Value ok'}, {'cwd': str(proj), 'transcriptPath': str(tp)}).evaluate())
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :mod:`unittest`
	def t19(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			proj = root / 'mproj'
			store = self._seed_magento_proj(proj)
			wt_store = proj / '\ua616/data/worktrees/task1'
			(wt_store / 'app/etc').mkdir(parents=True)
			chk = ForeignVendorPatchCheck()
			mk = lambda rr, cmd: StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='shell_command', repo_root=str(rr), tool_name='run_command'), tool_args={'CommandLine': cmd})
			self.assertTrue(bool(chk.evaluate(mk(wt_store, 'foreach ($f in $files) { Copy-Item "a/$f" "vendor/$f" }'))))
			self.assertTrue(bool(chk.evaluate(mk(root, f'cd "{proj.as_posix()}"; Set-Content "$p" x'))))
			self.assertEqual((), chk.evaluate(mk(root, f'cd "{proj.as_posix()}"; Set-Content -Path "\ua616/data/scratch/$n.txt" -Value ok')))
			dual = root / 'dual'
			(dual / '_/\ua616/apps/magento').mkdir(parents=True)
			(dual / '_/\ua616/apps/magento/config.json').write_text(json.dumps({'owned_modules': {'acme/core': 'dedicated'}}), encoding='utf-8')
			self.assertEqual((), chk.evaluate(mk(dual, 'Set-Content -Path "_/\ua616/data/scratch/$n.txt" -Value ok')))
			self.assertTrue(bool(chk.evaluate(mk(dual / '_/\ua616/data/worktrees/t1', 'Copy-Item a.php "vendor/$f"'))))
			self.assertEqual((), chk.evaluate(mk(store, f'echo ok > "{root.as_posix()}/Temp/$run.log"')))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :mod:`unittest`
	def t20(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			self.assertEqual([root / 'vendor/a.php'], ShellWriteTargetInspector.concrete_write_targets("Copy-Item -Path:'src/a.php' 'vendor/a.php'", cwd=root))
			self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write('Move-Item -LiteralPath:"src/a.php" "vendor/$f"', cwd=root))
			self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write("cp --target-directory='vendor/'$pkg'/src' a.php", cwd=root))
			self.assertEqual([], ShellWriteTargetInspector.concrete_write_targets("cp --target-directory='vendor/'$pkg'/src' a.php", cwd=root))
			self.assertEqual([root / 'foo$bar.txt'], ShellWriteTargetInspector.concrete_write_targets("Set-Content -Path:'foo$bar.txt' -Value ok", cwd=root))
			self.assertFalse(ShellWriteTargetInspector.has_unresolved_dynamic_write("Set-Content -Path:'foo$bar.txt' -Value ok", cwd=root))
			lit_store = root / 'foo$bar'
			self.assertEqual([lit_store], ShellWriteTargetInspector.magento_pull_snapshot_targets(f"python harness.py magento-sync pull-snapshot --store-root='{lit_store.as_posix()}' --env production", cwd=root))
			self.assertFalse(ShellWriteTargetInspector.has_unresolved_magento_pull_snapshot(f"python harness.py magento-sync pull-snapshot --store-root='{lit_store.as_posix()}' --env production"))
			src, dst = (root / 'src', root / 'dst')
			(src / '.git').mkdir(parents=True)
			(src / '.git/config').write_text('[core]\n\tbare\n[remote "origin"]\n\turl = "https://github.com/innomuebles/m2.git"\n\tfetch = +refs/heads/*:refs/remotes/origin/*\n\tfetch = +refs/tags/*:refs/tags/*\n', encoding='utf-8')
			dst.mkdir()
			evs = RepoInitExtractor(1, f"Copy-Item -Recurse '{(src / '.git').as_posix()}' '{(dst / '.git').as_posix()}'", (), cwd=root, require_success=False).extract()
			self.assertEqual(1, len(evs))
			self.assertEqual('innomuebles/m2', evs[0]['repo_slug'])
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :mod:`unittest`
	def t21(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			scr = (root / '\ua616/data/scratch/ok.txt').as_posix()
			for cmd in ('FOO=$(id) cp a.php vendor/a.php', 'FOO=$(echo 1) cp a.php vendor/a.php', 'FOO="a$(echo 1)" cp a.php vendor/a.php', 'FOO=$(id) BAR=$(echo 1) cp a.php vendor/a.php'):
				self.assertEqual([root / 'vendor/a.php'], ShellWriteTargetInspector.concrete_write_targets(cmd, cwd=root), cmd)
			for cmd in (f"$p = 'vendor/a.php'; if ($false) {{ $p = '{scr}' }}; Set-Content -Path \"$p\" -Value 'x'", f"if ($false) {{ $p = '{scr}' }} else {{ Set-Content -Path \"$p\" -Value 'x' }}", f"$p = '{scr}'; foreach ($f in $files) {{ Set-Content -Path \"$p\" -Value 'x'; $p = 'vendor/a.php' }}"):
				self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write(cmd, cwd=root), cmd)
			loop_mut = f"$p = '{scr}'; foreach ($f in @('1', '2')) {{ Set-Content -Path \"$p\" -Value 'x'; $p = 'vendor/a.php' }}"
			self.assertIn(root / 'vendor/a.php', ShellWriteTargetInspector.concrete_write_targets(loop_mut, cwd=root))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`T62.t13()`
	# @used-by :meth:`T62.t14()`
	# @used-by :meth:`T62.t15()`
	# @used-by :meth:`T62.t17()`
	# @used-by :meth:`T62.t18()`
	# @used-by :meth:`T62.t6()`
	# @used-by :meth:`T62.t7()`
	# @used-by :meth:`T62.t8()`
	# @used-by :meth:`T62.t9()`
	@staticmethod
	def _seed_git_repo(repo: Path, slug: str) -> None:
		(repo / '.git').mkdir(parents=True, exist_ok=True)
		(repo / '.git/HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8')
		(repo / '.git/refs/heads').mkdir(parents=True, exist_ok=True)
		(repo / '.git/refs/heads/main').write_text('a' * 40 + '\n', encoding='utf-8')
		(repo / '.git/config').write_text(f'[core]\n\trepositoryformatversion = 0\n[remote "origin"]\n\turl = https://github.com/{slug}.git\n', encoding='utf-8')
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`T62.t10()`
	# @used-by :meth:`T62.t19()`
	# @used-by :meth:`T62.t5()`
	@staticmethod
	def _seed_magento_proj(root: Path) -> Path:
		store = root / 'store'
		(root / '\ua616/apps/magento').mkdir(parents=True, exist_ok=True)
		(root / '\ua616/apps/magento/config.json').write_text(json.dumps({'owned_modules': {'acme/core': 'dedicated'}}), encoding='utf-8')
		(store / 'app/etc').mkdir(parents=True, exist_ok=True)
		return store
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`T62.t13()`
	# @used-by :meth:`T62.t18()`
	# @used-by :meth:`T62.t7()`
	# @used-by :meth:`T62.t8()`
	# @used-by :meth:`T62.t9()`
	@staticmethod
	def _seed_transcript(root: Path, rows: list[dict]) -> Path:
		t_path = root / 'ag/brain/11111111-1111-1111-1111-111111111111/.system_generated/logs/transcript_full.jsonl'
		t_path.parent.mkdir(parents=True, exist_ok=True)
		t_path.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
		return t_path