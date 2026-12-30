# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Command.CommandParser import CommandParser
# 2026-12-30
# "Handle POSIX escaped single quotes in ShellLexer": https://github.com/dmitry-ai/harness/issues/1323
from Df.Harness.Command.ShellLexer import ShellLexer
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
# 2026-12-28
# "Expand shell iteration constructs fail-closed during static command parsing":
# https://github.com/dmitry-ai/harness/issues/1148
class T107(unittest.TestCase):
	_TMP_ROOT = Path(tempfile.mkdtemp(prefix='df_t107_')).resolve()
	_REPO = _TMP_ROOT / 'shared_repo'
	_SCRATCH = _REPO / '\ua616/data/scratch'
	_TP = _TMP_ROOT / 'ag/brain/11111111-1111-1111-1111-111111111148/.system_generated/logs/transcript_full.jsonl'
	_PAY = {'cwd': str(_REPO), 'transcriptPath': str(_TP)}
	_WARM = ((_REPO / '.git/refs/heads').mkdir(parents=True, exist_ok=True), (_REPO / '.git/HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8'), (_REPO / '.git/refs/heads/main').write_text('a' * 40 + '\n', encoding='utf-8'), (_REPO / '.git/config').write_text('[core]\n\trepositoryformatversion = 0\n[remote "origin"]\n\turl = https://github.com/acme/m2.git\n', encoding='utf-8'), _SCRATCH.mkdir(parents=True, exist_ok=True), _TP.parent.mkdir(parents=True, exist_ok=True), _TP.write_text(json.dumps({'content': 'edit', 'step_index': 0, 'type': 'USER_INPUT'}) + '\n', encoding='utf-8'), _warm_asc, _warm_bg, _warm_cs, _warm_ife, _warm_inh, _warm_pr, _warm_rg, _warm_tec, _warm_pr2.project_paths(_REPO), _warm_ros.governed_origin_slug(_REPO), ShellWriteTargetInspector.concrete_write_targets('echo ok', cwd=_REPO), IssueFirstPreToolEvaluator('run_command', {'CommandLine': "Set-Content scripts/foo.py 'x'"}, _PAY).evaluate())
	atexit.register(shutil.rmtree, _TMP_ROOT, True)
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		repo = self._REPO
		cmd1 = 'for f in a.py b.py; do cp "$f" "dst/$f"; done'
		self.assertEqual([repo / 'dst/a.py', repo / 'dst/b.py'], ShellWriteTargetInspector.concrete_write_targets(cmd1, cwd=repo))
		self.assertFalse(ShellWriteTargetInspector.has_unresolved_dynamic_write(cmd1, cwd=repo))
		cmd2 = 'for f in \'one.py\' "two.py"\ndo\n\techo hi > "out/$f"\ndone'
		self.assertEqual([repo / 'out/one.py', repo / 'out/two.py'], ShellWriteTargetInspector.concrete_write_targets(cmd2, cwd=repo))
		self.assertFalse(ShellWriteTargetInspector.has_unresolved_dynamic_write(cmd2, cwd=repo))
		cmd3 = 'for f in a.py b.py; do cp "$f" "dst/$f"; done; cp x.py "dst/$f"'
		self.assertEqual([repo / 'dst/a.py', repo / 'dst/b.py'], ShellWriteTargetInspector.concrete_write_targets(cmd3, cwd=repo))
		self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write(cmd3, cwd=repo))
		cmd4 = "for f in 'lit$a.py'; do echo hi > \"dst/$f\"; done"
		self.assertEqual([repo / 'dst/lit$a.py'], ShellWriteTargetInspector.concrete_write_targets(cmd4, cwd=repo))
		self.assertFalse(ShellWriteTargetInspector.has_unresolved_dynamic_write(cmd4, cwd=repo))
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		repo = self._REPO
		cmds = (
			'for f in $(ls src); do cp "$f" "dst/$f"; done',
			'for f in *.py; do cp "$f" "dst/$f"; done',
			'for f in $files; do cp "$f" "dst/$f"; done',
			'for f; do cp "$f" "dst/$f"; done',
			'for ((i=0; i<2; i++)); do echo x > "dst/$i.py"; done',
			'f="safe.txt"; for f in *.py; do echo hi > "$f"; done',
			'for f in {a,b}.py; do echo hi > "dst/$f"; done',
			'for f in ~/a.py; do echo hi > "dst/$f"; done',
		)
		for cmd in cmds:
			self.assertEqual([], ShellWriteTargetInspector.concrete_write_targets(cmd, cwd=repo), cmd)
			self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write(cmd, cwd=repo), cmd)
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		repo = self._REPO
		for ro in ('for f in *.py; do cat "$f"; done', 'for f in $(ls src); do ls -la "$f"; done', 'for f in a b; do echo "$f"; done'):
			self.assertEqual([], ShellWriteTargetInspector.concrete_write_targets(ro, cwd=repo), ro)
			self.assertFalse(ShellWriteTargetInspector.has_unresolved_dynamic_write(ro, cwd=repo), ro)
		nested = 'for a in x y; do for b in 1 2; do echo hi > "dst/$a-$b.py"; done; done'
		self.assertEqual([repo / 'dst/x-1.py', repo / 'dst/x-2.py', repo / 'dst/y-1.py', repo / 'dst/y-2.py'], ShellWriteTargetInspector.concrete_write_targets(nested, cwd=repo))
		self.assertFalse(ShellWriteTargetInspector.has_unresolved_dynamic_write(nested, cwd=repo))
		redir_lit = 'for f in a b; do echo "$f"; done > scripts/out.py'
		self.assertEqual([repo / 'scripts/out.py'], ShellWriteTargetInspector.concrete_write_targets(redir_lit, cwd=repo))
		self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write('for f in a b; do echo "$f"; done >> "scripts/$x"', cwd=repo))
		self.assertEqual([repo / 'dst/a.py', repo / 'dst/b.py'], ShellWriteTargetInspector.concrete_write_targets('for f in a.py b.py; do echo hi | tee "dst/$f"; done', cwd=repo))
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		repo, pay = (self._REPO, self._PAY)
		hdr_sub = 'for f in $(echo hi > scripts/evil.py); do echo "$f"; done'
		self.assertEqual([repo / 'scripts/evil.py'], ShellWriteTargetInspector.concrete_write_targets(hdr_sub, cwd=repo))
		cd_in_for = 'for f in a; do cd \ua616/data/scratch; done; echo hi > scripts/foo.py'
		self.assertIsNotNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': cd_in_for}, pay).evaluate())
		big_items = ' '.join((f'f{i}.py' for i in range(16)))
		overflow = f'for a in {big_items}; do for b in {big_items}; do cp "$a" "dst/$a/$b"; done; done'
		self.assertLessEqual(len(CommandParser.parse_all(overflow)), 80)
		self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write(overflow, cwd=repo))
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		repo = self._REPO
		c1 = "@('a.py', 'b.py') | ForEach-Object { Set-Content \"dst/$_\" 'x' }"
		self.assertEqual([repo / 'dst/a.py', repo / 'dst/b.py'], ShellWriteTargetInspector.concrete_write_targets(c1, cwd=repo))
		self.assertFalse(ShellWriteTargetInspector.has_unresolved_dynamic_write(c1, cwd=repo))
		c2 = "'a.py', 'b.py' | % { Copy-Item \"src/$PSItem\" \"dst/$PSItem\" }"
		self.assertEqual([repo / 'dst/a.py', repo / 'dst/b.py'], ShellWriteTargetInspector.concrete_write_targets(c2, cwd=repo))
		self.assertFalse(ShellWriteTargetInspector.has_unresolved_dynamic_write(c2, cwd=repo))
		c3 = "('x.py', 'y.py') | foreach { Set-Content -Path \"dst/$_\" -Value 1 }"
		self.assertEqual([repo / 'dst/x.py', repo / 'dst/y.py'], ShellWriteTargetInspector.concrete_write_targets(c3, cwd=repo))
		c4 = "Write-Output 'p.py' 'q.py' | ForEach-Object -Process { echo ok > \"dst/$_\" }"
		self.assertEqual([repo / 'dst/p.py', repo / 'dst/q.py'], ShellWriteTargetInspector.concrete_write_targets(c4, cwd=repo))
		c5 = "@('a.py') | % { Set-Content \"dst/$_\" 'x' }; Set-Content \"dst/$_\" 'y'"
		self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write(c5, cwd=repo))
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		repo = self._REPO
		dyn_cmds = (
			'$files | ForEach-Object { Set-Content $_ \'x\' }',
			'Get-ChildItem | % { Copy-Item $_.FullName "dst/$_" }',
			"$_ = 'safe.txt'; $files | % { Set-Content \"$_\" 'x' }",
			"$PSItem = 'safe.txt'; ls | ForEach-Object { echo x > \"$PSItem\" }",
			"@($missing, 'b.py') | % { Set-Content \"dst/$_\" 'x' }",
			'cat list.txt | ForEach-Object -Process { Set-Content "dst/$_" \'x\' }',
		)
		for cmd in dyn_cmds:
			self.assertEqual([], ShellWriteTargetInspector.concrete_write_targets(cmd, cwd=repo), cmd)
			self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write(cmd, cwd=repo), cmd)
		for ro in ('$files | % { Get-Content $_ }', 'Get-ChildItem | ForEach-Object { Write-Host $_ }'):
			self.assertEqual([], ShellWriteTargetInspector.concrete_write_targets(ro, cwd=repo), ro)
			self.assertFalse(ShellWriteTargetInspector.has_unresolved_dynamic_write(ro, cwd=repo), ro)
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		repo = self._REPO
		scr = (repo / '\ua616/data/scratch/ok.txt').as_posix()
		loop_mut = f'p="{scr}"; for f in a b; do echo hi > "$p"; p="scripts/evil.py"; done'
		self.assertIn(repo / 'scripts/evil.py', ShellWriteTargetInspector.concrete_write_targets(loop_mut, cwd=repo))
		self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write(f'p="{scr}"; for f in *.py; do echo x > "$p"; p="scripts/evil.py"; done', cwd=repo))
		self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write(f"$p = '{scr}'; $files | % {{ Set-Content \"$p\" x; $p = 'scripts/evil.py' }}", cwd=repo))
		bpe = "@('a.py', 'b.py') | ForEach-Object -Begin { Set-Content 'dst/init.py' 1 } -Process { Set-Content \"dst/$_\" 2 } -End { Set-Content 'dst/end.py' 3 }"
		self.assertEqual([repo / 'dst/init.py', repo / 'dst/a.py', repo / 'dst/b.py', repo / 'dst/end.py'], ShellWriteTargetInspector.concrete_write_targets(bpe, cwd=repo))
		self.assertFalse(ShellWriteTargetInspector.has_unresolved_dynamic_write(bpe, cwd=repo))
		bound_arr = "$a = 'a.py'; @($a, 'b.py') | % { Set-Content \"dst/$_\" 'x' }"
		self.assertEqual([repo / 'dst/a.py', repo / 'dst/b.py'], ShellWriteTargetInspector.concrete_write_targets(bound_arr, cwd=repo))
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		pay = self._PAY
		err_posix_lit = IssueFirstPreToolEvaluator('run_command', {'CommandLine': 'for f in a.py b.py; do cp "$f" "scripts/$f"; done'}, pay).evaluate()
		err_posix_dyn = IssueFirstPreToolEvaluator('run_command', {'CommandLine': 'for f in $(ls src); do cp "$f" "scripts/$f"; done'}, pay).evaluate()
		err_ps_lit = IssueFirstPreToolEvaluator('run_command', {'CommandLine': "@('a.py') | % { Set-Content \"scripts/$_\" 'x' }"}, pay).evaluate()
		err_ps_dyn = IssueFirstPreToolEvaluator('run_command', {'CommandLine': '$files | ForEach-Object { Set-Content "scripts/$_" \'x\' }'}, pay).evaluate()
		self.assertTrue(None is not err_posix_lit and 'acme/m2' in err_posix_lit)
		self.assertTrue(None is not err_posix_dyn and 'unresolved dynamic' in err_posix_dyn.lower())
		self.assertTrue(None is not err_ps_lit and 'acme/m2' in err_ps_lit)
		self.assertTrue(None is not err_ps_dyn and 'unresolved dynamic' in err_ps_dyn.lower())
		self.assertIsNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': 'for f in *.py; do cat "$f"; done'}, pay).evaluate())
		self.assertIsNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': '$files | % { Get-Content $_ }'}, pay).evaluate())
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		repo = self._REPO
		ro_arith = 'for ((i=10; i>0; i--)); do echo "$i"; done'
		self.assertEqual([], ShellWriteTargetInspector.concrete_write_targets(ro_arith, cwd=repo))
		self.assertFalse(ShellWriteTargetInspector.has_unresolved_dynamic_write(ro_arith, cwd=repo))
		sub_arith = 'for ((i=0; i<$(echo 2 > scripts/evil.py); i++)); do echo "$i"; done'
		self.assertEqual([repo / 'scripts/evil.py'], ShellWriteTargetInspector.concrete_write_targets(sub_arith, cwd=repo))
		comma_wo = "Write-Output 'a.py', 'b.py' | ForEach-Object { Set-Content \"dst/$_\" 'x' }"
		self.assertEqual([repo / 'dst/a.py', repo / 'dst/b.py'], ShellWriteTargetInspector.concrete_write_targets(comma_wo, cwd=repo))
		for_cmd = 'for f in a.py b.py; do cp "$f" "dst/$f"; done'
		invs = CommandParser.parse_all(for_cmd)
		self.assertEqual('cp "$f" "dst/$f"', for_cmd[invs[0].span.start:invs[0].span.end])
		ps_cmd = "@('a.py') | % { Set-Content \"dst/$_\" 'x' }"
		ps_invs = [inv for inv in CommandParser.parse_all(ps_cmd) if 'set-content' == inv.executable]
		self.assertEqual('Set-Content "dst/$_" \'x\'', ps_cmd[ps_invs[0].span.start:ps_invs[0].span.end])
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		repo, scr = (self._REPO, (self._REPO / '\ua616/data/scratch/ok.txt').as_posix())
		brace_cp = 'for f in {a,b}.py; do cp "$f" "dst/$f"; done'
		self.assertEqual([], ShellWriteTargetInspector.concrete_write_targets(brace_cp, cwd=repo))
		self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write(brace_cp, cwd=repo))
		brace_ev = f'f="{scr}"; for f in {{a,b}}.py; do echo hi > "$f"; done'
		self.assertEqual([], ShellWriteTargetInspector.concrete_write_targets(brace_ev, cwd=repo))
		self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write(brace_ev, cwd=repo))
		nl_in = 'for f\nin a.py b.py\ndo cp "$f" "dst/$f"\ndone'
		self.assertEqual([repo / 'dst/a.py', repo / 'dst/b.py'], ShellWriteTargetInspector.concrete_write_targets(nl_in, cwd=repo))
		self.assertFalse(ShellWriteTargetInspector.has_unresolved_dynamic_write(nl_in, cwd=repo))
		sub_hdr = f'p="scripts/evil.py"; for f in $(p="{scr}"; echo a); do echo hi > "$p"; done'
		self.assertEqual([repo / 'scripts/evil.py'], ShellWriteTargetInspector.concrete_write_targets(sub_hdr, cwd=repo))
		sub_done = f'p="scripts/evil.py"; for f in a; do cat; done < $(p="{scr}"; echo /dev/null); echo hi > "$p"'
		self.assertEqual([repo / 'scripts/evil.py'], ShellWriteTargetInspector.concrete_write_targets(sub_done, cwd=repo))
		pre_inc = f'i="{scr}"; for ((; i<2; ++i)); do echo hi > "$i"; done'
		self.assertEqual([], ShellWriteTargetInspector.concrete_write_targets(pre_inc, cwd=repo))
		self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write(pre_inc, cwd=repo))
	# 2026-12-28
	# "Expand shell iteration constructs fail-closed during static command parsing":
	# https://github.com/dmitry-ai/harness/issues/1148
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		repo, scr = (self._REPO, (self._REPO / '\ua616/data/scratch/ok.txt').as_posix())
		dyn_cases = (
			f"$p = '{scr}'; $files | ForEach-Object -Begin {{ $p = 'scripts/evil.py' }} -Process {{ Set-Content \"$p\" 'x' }}",
			f"$p = '{scr}'; @('a.py') | ForEach-Object -Process {{ $p = 'scripts/evil.py' }} -End {{ Set-Content \"$p\" 'x' }}",
			f"$_ = '{scr}'; $files | & '%' {{ Set-Content \"$_\" 'x' }}",
			f"$i = '{scr}'; for ($i = 0; $i -lt 2; $i++) {{ Set-Content \"$i\" 'x' }}",
			f"x=\"ok.txt scripts/evil.py\"; for f in '{scr[:-6]}'$x; do echo hi > \"$f\"; done",
			"cd \ua616/data/scratch; $p = @('../../../scripts/evil.py'); Write-Output @p | ForEach-Object { Set-Content $_ 'x' }",
			f"$a = '{scr[:-6]}'; @($a+'../../../scripts/evil.py') | ForEach-Object {{ Set-Content $_ 'x' }}",
			"$i = '1'; @($i..3) | % { Set-Content \"scripts/$_.py\" 'x' }",
		)
		for cmd in dyn_cases:
			self.assertEqual([], ShellWriteTargetInspector.concrete_write_targets(cmd, cwd=repo), cmd)
			self.assertTrue(ShellWriteTargetInspector.has_unresolved_dynamic_write(cmd, cwd=repo), cmd)
		ml_pipe = "@('a.py', 'b.py') |\n  ForEach-Object { Set-Content \"dst/$_\" 'x' }"
		self.assertEqual([repo / 'dst/a.py', repo / 'dst/b.py'], ShellWriteTargetInspector.concrete_write_targets(ml_pipe, cwd=repo))
		self.assertFalse(ShellWriteTargetInspector.has_unresolved_dynamic_write(ml_pipe, cwd=repo))
	# 2026-12-30
	# "Handle POSIX escaped single quotes in ShellLexer": https://github.com/dmitry-ai/harness/issues/1323
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		repo, pay = (self._REPO, self._PAY)
		cmd = "C:/tools/cygwin/bin/bash.exe -lc 'php -r '\\''$pdo->query(\"SELECT 1\");'\\'''"
		toks = ShellLexer(cmd).tokenize()
		self.assertEqual((3, 'single', 'php -r \'$pdo->query("SELECT 1");\''), (len(toks), toks[2].quote, toks[2].value))
		invs = CommandParser.parse_all(cmd)
		self.assertEqual((1, 'bash', ()), (len(invs), invs[0].executable, invs[0].redirects))
		self.assertEqual(([], False, None), (ShellWriteTargetInspector.concrete_write_targets(cmd, cwd=repo), ShellWriteTargetInspector.has_unresolved_dynamic_write(cmd, cwd=repo), IssueFirstPreToolEvaluator('run_command', {'CommandLine': cmd}, pay).evaluate()))
		sub = ShellLexer("echo $(bash -lc 'echo '\\''a)b'\\''')").tokenize()
		self.assertEqual((2, 'subshell'), (len(sub), sub[1].kind))
		keep = ShellLexer("echo 'don''t' 'don'\\''t' C:\\work\\a.py").tokenize()
		self.assertEqual((['echo', "don't", "don't", 'C:\\work\\a.py'], ['', 'single', 'single', '']), ([t.value for t in keep], [t.quote for t in keep]))