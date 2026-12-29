# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.ShellWriteTargetInspector import ShellWriteTargetInspector
from Df.Harness.Gate.RepoOwnershipSpecification import RepoOwnershipSpecification as _warm_ros
from Df.Harness.Git.RepoGate import RepoGate as _warm_rg
from Df.Harness.Hook.ActiveSegmentCache import ActiveSegmentCache as _warm_asc
from Df.Harness.Issue.IssueFirstBgScanner import IssueFirstBgScanner as _warm_bg
from Df.Harness.Issue.IssueFirstCheckpointStore import IssueFirstCheckpointStore as _warm_cs
from Df.Harness.Issue.IssueFirstEvaluator import IssueFirstEvaluator as _warm_ife
from Df.Harness.Issue.IssueFirstInheritor import IssueFirstInheritor as _warm_inh
from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
from Df.Harness.Issue.PendingRepoResolver import PendingRepoResolver as _warm_pr
from agent_tools import path_registry as _warm_pr2
from agent_tools import trace_event_cache as _warm_tec
import atexit
import json
import shutil
import tempfile
import unittest
# 2026-12-27
# "Track virtual working directories across shell write-target analysis":
# https://github.com/dmitry-ai/harness/issues/1099
class T105(unittest.TestCase):
	_TMP_ROOT = Path(tempfile.mkdtemp(prefix='df_t105_')).resolve()
	_REPO = _TMP_ROOT / 'shared_repo'
	_SCRATCH = _REPO / '\ua616/data/scratch'
	_TP = _TMP_ROOT / 'ag/brain/11111111-1111-1111-1111-111111111199/.system_generated/logs/transcript_full.jsonl'
	_PAY = {'cwd': str(_REPO), 'transcriptPath': str(_TP)}
	_WARM = ((_REPO / '.git/refs/heads').mkdir(parents=True, exist_ok=True), (_REPO / '.git/HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8'), (_REPO / '.git/refs/heads/main').write_text('a' * 40 + '\n', encoding='utf-8'), (_REPO / '.git/config').write_text('[core]\n\trepositoryformatversion = 0\n[remote "origin"]\n\turl = https://github.com/acme/m2.git\n', encoding='utf-8'), _SCRATCH.mkdir(parents=True, exist_ok=True), _TP.parent.mkdir(parents=True, exist_ok=True), _TP.write_text(json.dumps({'content': 'edit', 'step_index': 0, 'type': 'USER_INPUT'}) + '\n', encoding='utf-8'), _warm_asc, _warm_bg, _warm_cs, _warm_ife, _warm_inh, _warm_pr, _warm_rg, _warm_tec, _warm_pr2.project_paths(_REPO), _warm_ros.governed_origin_slug(_REPO), ShellWriteTargetInspector.concrete_write_targets('echo ok', cwd=_REPO), IssueFirstPreToolEvaluator('run_command', {'CommandLine': "Set-Content scripts/foo.py 'x'"}, _PAY).evaluate())
	atexit.register(shutil.rmtree, _TMP_ROOT, True)
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root = self._case_dir('cd_literal')
		self.assertEqual([root / 'subrepo/app/foo.py'], ShellWriteTargetInspector.concrete_write_targets("cd subrepo && Set-Content app/foo.py 'x'", cwd=root))
		self.assertEqual([root / 'subrepo/a.py'], ShellWriteTargetInspector.concrete_write_targets('Set-Location -Path subrepo; echo hi > a.py', cwd=root))
		self.assertEqual([root / 'sub$dir/x.py'], ShellWriteTargetInspector.concrete_write_targets("sl -LiteralPath:'sub$dir'; Set-Content x.py '1'", cwd=root))
		self.assertEqual([root / 'subrepo/nested/dst.py'], ShellWriteTargetInspector.concrete_write_targets('cd -- subrepo && chdir nested && cp src.py dst.py', cwd=root))
		self.assertFalse(ShellWriteTargetInspector.has_unresolved_dynamic_write("cd subrepo && Set-Content app/foo.py 'x'", cwd=root))
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root = self._case_dir('push_pop')
		cmd1 = "Push-Location subrepo; Set-Content a.py 'x'; Pop-Location; Set-Content b.py 'x'"
		self.assertEqual([root / 'subrepo/a.py', root / 'b.py'], ShellWriteTargetInspector.concrete_write_targets(cmd1, cwd=root))
		cmd2 = "pushd a; pushd b; Set-Content x.py '1'; popd; Set-Content y.py '1'; popd; Set-Content z.py '1'"
		self.assertEqual([root / 'a/b/x.py', root / 'a/y.py', root / 'z.py'], ShellWriteTargetInspector.concrete_write_targets(cmd2, cwd=root))
		self.assertEqual([], ShellWriteTargetInspector.concrete_write_targets("Pop-Location; Set-Content a.py 'x'", cwd=root))
		self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write("Pop-Location; Set-Content a.py 'x'", cwd=root))
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root = self._case_dir('taint_clear')
		for cmd in ("cd $dir && Set-Content app/foo.py 'x'", 'cd ~ && echo hi > a.py', 'cd && echo hi > a.py', 'cd - && echo hi > a.py', "Push-Location -StackName custom sub; Set-Content a.py 'x'"):
			self.assertEqual([], ShellWriteTargetInspector.concrete_write_targets(cmd, cwd=root), cmd)
			self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write(cmd, cwd=root), cmd)
		abs_f, abs_sub = (root / 'abs/out.py', root / 'abs/sub')
		self.assertEqual([abs_f], ShellWriteTargetInspector.concrete_write_targets(f"cd $dir && Set-Content '{abs_f.as_posix()}' 'x'", cwd=root))
		self.assertFalse(ShellWriteTargetInspector.has_unresolved_dynamic_write(f"cd $dir && Set-Content '{abs_f.as_posix()}' 'x'", cwd=root))
		self.assertEqual([abs_sub / 'ok.py'], ShellWriteTargetInspector.concrete_write_targets(f"cd $dir && cd '{abs_sub.as_posix()}' && Set-Content ok.py 'x'", cwd=root))
		self.assertFalse(ShellWriteTargetInspector.has_unresolved_dynamic_write(f"cd $dir && cd '{abs_sub.as_posix()}' && Set-Content ok.py 'x'", cwd=root))
		cmd_rec = "Push-Location $dir; Set-Content a.py 'x'; Pop-Location; Set-Content b.py 'x'"
		self.assertEqual([root / 'b.py'], ShellWriteTargetInspector.concrete_write_targets(cmd_rec, cwd=root))
		self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write(cmd_rec, cwd=root))
		self.assertFalse(ShellWriteTargetInspector.has_unresolved_dynamic_write('cd $dir && ls', cwd=root))
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root = self._case_dir('pull_and_gate')
		subproj, store = (root / 'subproj', root / 'subproj/store')
		self._seed_git_repo(store, 'acme/m2')
		(subproj / '\ua616').mkdir(parents=True, exist_ok=True)
		(subproj / '\ua616/environments.json').write_text(json.dumps({'environments': {'local': {'root_dir': store.as_posix()}}}), encoding='utf-8')
		self.assertEqual([store], ShellWriteTargetInspector.magento_pull_snapshot_targets('cd subproj && python harness.py magento-sync pull-snapshot . --env production', cwd=root))
		self.assertEqual([subproj / 'local_store'], ShellWriteTargetInspector.magento_pull_snapshot_targets('cd subproj && python harness.py magento-sync pull-snapshot --store-root local_store --env production', cwd=root))
		self.assertEqual([], ShellWriteTargetInspector.magento_pull_snapshot_targets('cd $dir && python harness.py magento-sync pull-snapshot . --env production', cwd=root))
		self.assertTrue(ShellWriteTargetInspector.has_unresolved_magento_pull_snapshot('cd $dir && python harness.py magento-sync pull-snapshot . --env production'))
		self.assertFalse(ShellWriteTargetInspector.has_unresolved_magento_pull_snapshot('cd $dir && python harness.py magento-sync pull-snapshot . --env production --dry-run'))
		dyn_toks = ShellWriteTargetInspector.unresolved_dynamic_write_targets('cd subproj/store && Set-Content "app/$f" x', cwd=root)
		self.assertTrue(bool(dyn_toks) and ShellWriteTargetInspector.dynamic_probe_path(dyn_toks[0], cwd=root) == store / 'app')
		tp = root / 'ag/brain/11111111-1111-1111-1111-111111111194/.system_generated/logs/transcript_full.jsonl'
		tp.parent.mkdir(parents=True, exist_ok=True)
		tp.write_text(json.dumps({'content': 'edit', 'step_index': 0, 'type': 'USER_INPUT'}) + '\n', encoding='utf-8')
		err_lit = IssueFirstPreToolEvaluator('run_command', {'CommandLine': "cd subproj/store && Set-Content app/foo.py 'x'"}, {'cwd': str(root), 'transcriptPath': str(tp)}).evaluate()
		err_dyn = IssueFirstPreToolEvaluator('run_command', {'CommandLine': 'cd subproj/store && Set-Content "app/$f" x'}, {'cwd': str(root), 'transcriptPath': str(tp)}).evaluate()
		self.assertTrue(None is not err_lit and 'acme/m2' in err_lit and None is not err_dyn and 'unresolved dynamic' in err_dyn.lower())
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		pay = self._PAY
		for cmd in ("if ($false) { cd \ua616/data/scratch }; Set-Content scripts/foo.py 'x'", "if ($false) { cd C:/ } else { Set-Content scripts/foo.py 'x' }", "false && cd C:/; Set-Content scripts/foo.py 'x'", "true || cd C:/; Set-Content scripts/foo.py 'x'", "echo hi | cd C:/; Set-Content scripts/foo.py 'x'", "x=$(cd C:/); Set-Content scripts/foo.py 'x'", "try { cd C:/ } catch { Set-Content scripts/foo.py 'x' }", "foreach ($i in $items) { cd C:/ }; Set-Content scripts/foo.py 'x'"):
			self.assertIsNotNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': cmd}, pay).evaluate(), cmd)
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		pay, scratch, tp = (self._PAY, self._SCRATCH, self._TP)
		for cmd in ("cd $dir && Set-Content '../../../../../../../../scripts/foo.py' 'x'", "cd $dir && Set-Content '\ua616/data/scratch/foo.py' 'x'", 'cd $dir && Set-Content "../../$f" x', "cd \ua616/data/scratch; [System.IO.File]::WriteAllText('scripts/foo.py', 'x')"):
			self.assertIsNotNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': cmd}, pay).evaluate(), cmd)
		self.assertIsNotNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': "cd $dir && Set-Content scripts/foo.py 'x'"}, {'cwd': str(scratch), 'transcriptPath': str(tp)}).evaluate())
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		repo, pay = (self._REPO, self._PAY)
		for cmd in ("Set-Location -Path -; Set-Content scripts/foo.py 'x'", "Set-Location +; Set-Content scripts/foo.py 'x'", "cd harn* && Set-Content scripts/foo.py 'x'", "Set-Location -Path sub*; Set-Content scripts/foo.py 'x'", "Push-Location C:/; Push-Location \ua616/data/scratch; popd +1; Set-Content scripts/foo.py 'x'", "Push-Location C:/; popd -n; Set-Content scripts/foo.py 'x'", "Push-Location C:/; Pop-Location -S custom; Set-Content scripts/foo.py 'x'", "cd D:subrepo && Set-Content scripts/foo.py 'x'", "cd env: && Set-Content scripts/foo.py 'x'"):
			self.assertIsNotNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': cmd}, pay).evaluate(), cmd)
		self.assertEqual([repo / 'sub*dir/x.py'], ShellWriteTargetInspector.concrete_write_targets("Set-Location -LiteralPath 'sub*dir'; Set-Content x.py '1'", cwd=repo))
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		pay = self._PAY
		cmds = (
			"cd \ua616/data/scratch; $(cd ../..); Set-Content scripts/foo.py 'x'",
			"cd \ua616/data/scratch; & { cd ../.. }; Set-Content scripts/foo.py 'x'",
			"cd \ua616/data/scratch; . { cd ../.. }; Set-Content scripts/foo.py 'x'",
			"cd \ua616/data/scratch; echo $(cd ../..); Set-Content scripts/foo.py 'x'",
			"cd \ua616/data/scratch; if ($null -eq (cd ../..)) { echo 1 }; Set-Content scripts/foo.py 'x'",
		)
		for cmd in cmds:
			self.assertIsNotNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': cmd}, pay).evaluate(), cmd)
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		pay = self._PAY
		cmds = (
			"false && cd C:/ && $x = 1; if ($true) { Set-Content scripts/foo.py 'x' }",
			"cd C:/ && if ($true) { echo 1 }; if ($true) { Set-Content scripts/foo.py 'x' }",
			"if false; then\ncd \ua616/data/scratch; fi; echo hi > scripts/foo.py",
			"for x in a; do\ncd \ua616/data/scratch; done; echo hi > scripts/foo.py",
			"env cd \ua616/data/scratch; Set-Content scripts/foo.py 'x'",
		)
		for cmd in cmds:
			self.assertIsNotNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': cmd}, pay).evaluate(), cmd)
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		pay = self._PAY
		cmds = (
			"cd \ua616/data/scratch; Push-Location -LP:../..; Set-Content scripts/foo.py 'x'",
			"cd \ua616/data/scratch; Push-Location -L:../..; Set-Content scripts/foo.py 'x'",
			"cd \ua616/data/scratch; Push-Location C:/; Set-Location -StackName custom; Pop-Location; Set-Content scripts/foo.py 'x'",
			"cd \ua616/data/scratch; Set-Location @p; Set-Content scripts/foo.py 'x'",
			"cd \ua616/data/scratch; Push-Location C:/ @p; Set-Content scripts/foo.py 'x'",
			'cd \ua616/data/scratch; [System.IO.File]::WriteAllText("scripts/$env:F", "x")',
		)
		for cmd in cmds:
			self.assertIsNotNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': cmd}, pay).evaluate(), cmd)
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		repo = self._REPO
		for cmd in ('python harness.py magento-sync pull-snapshot D:subproj --env production', 'python harness.py magento-sync pull-snapshot --store-root D:store --env production', 'cd $dir && python harness.py magento-sync pull-snapshot --env production'):
			self.assertTrue(ShellWriteTargetInspector.has_unresolved_magento_pull_snapshot(cmd, cwd=repo), cmd)
			self.assertTrue(bool(ShellWriteTargetInspector.unresolved_dynamic_write_targets(cmd, cwd=repo)), cmd)
		unres = ShellWriteTargetInspector.unresolved_dynamic_write_targets('cd $dir && python harness.py magento-sync pull-snapshot ../../store --env production', cwd=repo)
		self.assertEqual(['$PWD/../../store'], unres)
		self.assertEqual(repo, ShellWriteTargetInspector.dynamic_probe_path(unres[0], cwd=repo))
		for cmd in ('cd subrepo && echo hi | Set-Content a.py', 'cd subrepo && echo hi | Out-File a.py', 'cd subrepo && echo hi | tee a.py'):
			self.assertEqual([repo / 'subrepo/a.py'], ShellWriteTargetInspector.concrete_write_targets(cmd, cwd=repo), cmd)
			self.assertEqual([], ShellWriteTargetInspector.unresolved_dynamic_write_targets(cmd, cwd=repo), cmd)
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		pay = self._PAY
		cmds = ("cd \ua616/data/scratch; & { & cd ../../.. }; Set-Content scripts/foo.py 'x'", "cd \ua616/data/scratch; $(& cd ../../..); Set-Content scripts/foo.py 'x'", 'cd \ua616/data/scratch; echo "$(& cd ../../..)"; Set-Content scripts/foo.py x', "cd \ua616/data/scratch; & { $null = cd ../../.. }; Set-Content scripts/foo.py 'x'", "cd \ua616/data/scratch; & { FOO=1 cd ../../.. }; Set-Content scripts/foo.py 'x'", "cd \ua616/data/scratch; { > /dev/null cd ../../..; }; Set-Content scripts/foo.py 'x'")
		for cmd in cmds:
			self.assertIsNotNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': cmd}, pay).evaluate(), cmd)
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		repo, pay = (self._REPO, self._PAY)
		cmds = ("cd \ua616/data/scratch; if cd ../../..; then echo ok; fi; Set-Content scripts/foo.py 'x'", "cd \ua616/data/scratch; while cd ../../..; do break; done; Set-Content scripts/foo.py 'x'", "cd \ua616/data/scratch; if true; then ! cd ../../..; fi; Set-Content scripts/foo.py 'x'", "cd \ua616/data/scratch; @(cd ../../..); Set-Content scripts/foo.py 'x'", "cd \ua616/data/scratch; @(echo 1; cd ../../..); Set-Content scripts/foo.py 'x'", "if false; then if true; then echo 1; fi; cd \ua616/data/scratch; fi; Set-Content scripts/foo.py 'x'")
		for cmd in cmds:
			self.assertIsNotNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': cmd}, pay).evaluate(), cmd)
		self.assertEqual([repo / 'sub/a.py'], ShellWriteTargetInspector.concrete_write_targets("if ($true)\n{\n echo 1\n}\ncd sub\nSet-Content a.py 'x'", cwd=repo))
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		pay = self._PAY
		cmds = (
			"Set-Location -P \ua616/data/scratch; Set-Content scripts/foo.py 'x'",
			"Set-Location -e \ua616/data/scratch; Set-Content scripts/foo.py 'x'",
			"cd /d \ua616/data/scratch; Set-Content scripts/foo.py 'x'",
			"cd -- -Path \ua616/data/scratch; Set-Content scripts/foo.py 'x'",
			"Set-Location -Path \ua616/data/scratch -LiteralPath ../../..; Set-Content scripts/foo.py 'x'",
			"Set-Location -Path \ua616/data/scratch -BogusFlag; Set-Content scripts/foo.py 'x'",
			"Set-Location -Path \ua616/data/scratch sub2; Set-Content scripts/foo.py 'x'",
		)
		for cmd in cmds:
			self.assertIsNotNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': cmd}, pay).evaluate(), cmd)
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		repo, pay = (self._REPO, self._PAY)
		for cmd in ("cd \ua616/data/scratch && Set-Content $f 'x'", "cd \ua616/data/scratch && Set-Content $PWD/../../../scripts/foo.py 'x'", "cd \ua616/data/scratch && Set-Content (Join-Path ../../.. scripts/foo.py) 'x'"):
			self.assertIsNotNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': cmd}, pay).evaluate(), cmd)
		for raw_cmd in ("Set-Content D:foo.py 'x'", "Set-Content /foo.py 'x'", "Set-Content C:/a:b.py 'x'"):
			inv = CommandParser.parse_all(raw_cmd)[0]
			self.assertEqual([], ShellWriteTargetInspector.concrete_targets_for_invocation(inv, cwd=repo), raw_cmd)
			self.assertTrue(bool(ShellWriteTargetInspector.unresolved_targets_for_invocation(inv)), raw_cmd)
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		pay, scratch, tp = (self._PAY, self._SCRATCH, self._TP)
		cmds = ('. cd C:/; echo hi > scripts/foo.py', "> /dev/null cd C:/; Set-Content scripts/foo.py 'x'", "& & cd C:/; Set-Content scripts/foo.py 'x'", 'cd \ua616/data/scratch; echo "$(echo 1)foo$(echo x; cd ../..)"; Set-Content scripts/foo.py x', "cd \ua616/data/scratch; ,(cd ../..); Set-Content scripts/foo.py 'x'", "cd \ua616/data/scratch; !(cd ../..); Set-Content scripts/foo.py 'x'", "cd \ua616/data/scratch; $x=1+(cd ../..); Set-Content scripts/foo.py 'x'", "if ! echo {1}; then\ncd \ua616/data/scratch\nfi\nSet-Content scripts/foo.py 'x'", "time if false; then\ncd \ua616/data/scratch\nfi\nSet-Content scripts/foo.py 'x'")
		for cmd in cmds:
			self.assertIsNotNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': cmd}, pay).evaluate(), cmd)
		for dn_cmd in ('[System.IO.File]::WriteAllText("$f", "x")', 'cd ..; [System.IO.File]::WriteAllText("$f", "x")'):
			self.assertIsNotNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': dn_cmd}, {'cwd': str(scratch), 'transcriptPath': str(tp)}).evaluate(), dn_cmd)
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :mod:`unittest`
	def t17(self) -> None:
		pay = self._PAY
		cmds = ('Push-Location \ua616/data/scratch; Push-Location "a*no_match"; Pop-Location; Set-Content scripts/foo.py x', 'Push-Location \ua616/data/scratch; Push-Location $env:NO_SUCH; Pop-Location; Set-Content scripts/foo.py x', "Set-Location '-Path' \ua616/data/scratch; Set-Content scripts/foo.py 'x'", "Set-Location '-Path:\ua616/data/scratch'; Set-Content scripts/foo.py 'x'", "Set-Location -Path=\ua616/data/scratch; Set-Content scripts/foo.py 'x'", "Set-Location -Verbose:bogus \ua616/data/scratch; Set-Content scripts/foo.py 'x'", "Set-Location -ErrorAction -Bogus \ua616/data/scratch; Set-Content scripts/foo.py 'x'", 'cd \ua616/data/scratch; pushd ../..; popd -Verbose; echo hi > scripts/foo.py')
		for cmd in cmds:
			self.assertIsNotNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': cmd}, pay).evaluate(), cmd)
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`T105.t1()`
	# @used-by :meth:`T105.t2()`
	# @used-by :meth:`T105.t3()`
	# @used-by :meth:`T105.t4()`
	@classmethod
	def _case_dir(cls, name: str) -> Path:
		d = cls._TMP_ROOT / name
		d.mkdir(parents=True, exist_ok=True)
		return d
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`T105.t4()`
	@staticmethod
	def _seed_git_repo(repo: Path, slug: str) -> None:
		(repo / '.git/refs/heads').mkdir(parents=True, exist_ok=True)
		(repo / '.git/HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8')
		(repo / '.git/refs/heads/main').write_text('a' * 40 + '\n', encoding='utf-8')
		(repo / '.git/config').write_text(f'[core]\n\trepositoryformatversion = 0\n[remote "origin"]\n\turl = https://github.com/{slug}.git\n', encoding='utf-8')