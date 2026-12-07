# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from pathlib import Path
import json
import subprocess
import sys
import unittest
_SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
if str(_SCRIPTS) not in sys.path:
	sys.path.insert(0, str(_SCRIPTS))
# 2026-12-07 "Implement Df.Harness.Command dialect shell lexer and CPython CLI parser": https://github.com/dmitry-ai/harness/issues/564
class TestCommandIr(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_cpython_cli_fsm_matches_live_interpreter(self) -> None:
		from Df.Harness.Command.CommandParser import CommandParser
		probe = 'import json, sys; print(json.dumps({"argv": sys.argv, "x": dict(sys._xoptions)}))'
		cases = [
			(['-X', 'lazy_imports=all', '-c', probe, 'a1'], True, 'inline_code', ('lazy_imports=all',), ('a1',))
			,(['-Xlazy_imports=all', '-c', probe, 'a2'], True, 'inline_code', ('lazy_imports=all',), ('a2',))
			,(['-qXlazy_imports=all', '-c', probe], True, 'inline_code', ('lazy_imports=all',), ())
			,(['-I', '-W', 'ignore', '-u', '-B', '-c', probe], True, 'inline_code', (), ())
			,(['-IuB', '-Wignore', '-c', probe], True, 'inline_code', (), ())
			,(['--check-hash-based-pycs', 'never', '-c', probe], True, 'inline_code', (), ())
			,(['-qV', '-c', probe], False, 'non_exec', (), ())
			,(['-qh', '-c', probe], False, 'non_exec', (), ())
			,(['--help-xoptions', '-c', probe], False, 'non_exec', (), ())
			,(['-X', 'utf8', '-m', 'json.tool', '--help'], True, 'module', ('utf8',), ('--help',))
		]
		for cli_args, should_exec, expected_kind, expected_x, expected_tail in cases:
			joined = ' '.join(subprocess.list2cmdline([a]) for a in cli_args)
			parsed = CommandParser.parse_first(f'python {joined}')
			self.assertIsNotNone(parsed, joined)
			self.assertTrue(parsed.is_python)
			self.assertEqual(expected_kind, parsed.python_target_kind)
			self.assertEqual(not should_exec, parsed.is_non_exec)
			self.assertEqual(expected_x, parsed.x_options)
			self.assertEqual(expected_tail, parsed.args)
			proc = subprocess.run([sys.executable, *cli_args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15, check=False)
			if not should_exec:
				self.assertEqual(0, proc.returncode)
				self.assertNotIn('"argv"', proc.stdout)
			elif 'inline_code' == expected_kind:
				self.assertEqual(0, proc.returncode, proc.stderr)
				live = json.loads(proc.stdout.strip())
				self.assertEqual(['-c', *expected_tail], live['argv'])
	# @used-by :mod:`unittest`
	def test_cpython_script_and_double_dash_parsing(self) -> None:
		from Df.Harness.Command.CommandParser import CommandParser
		cmd = 'python -I -X lazy_imports=all -W ignore -- "C:\\work\\scripts\\df_github_issue.py" fetch --issue 561'
		inv = CommandParser.parse_first(cmd)
		self.assertIsNotNone(inv)
		self.assertTrue(inv.is_python)
		self.assertFalse(inv.is_non_exec)
		self.assertEqual('script', inv.python_target_kind)
		self.assertEqual('C:\\work\\scripts\\df_github_issue.py', inv.python_target)
		self.assertEqual(('fetch', '--issue', '561'), inv.args)
		self.assertEqual(('lazy_imports=all',), inv.x_options)
		self.assertEqual(('ignore',), inv.w_options)
		self.assertTrue(CommandParser.is_df_issue_command(cmd))
		self.assertEqual(('df_github_issue', 'fetch'), CommandParser.classify_harness_tool(cmd))
		self.assertTrue(CommandParser.is_sanctioned_runner(cmd))
	# @used-by :mod:`unittest`
	def test_facade_helpers_cover_watchdog_masking_and_recovery(self) -> None:
		from Df.Harness.Command.CommandParser import CommandParser
		wd_cmd = 'python -X lazy_imports=all "scripts/harness.py" test-watchdog --timeout 60 -- python -m pytest -x tests/test_a.py'
		is_wd, inner = CommandParser.unwrap_watchdog(wd_cmd)
		self.assertTrue(is_wd)
		self.assertIn('pytest', inner)
		inner_inv = CommandParser.parse_first(inner)
		self.assertIsNotNone(inner_inv)
		self.assertEqual('module', inner_inv.python_target_kind)
		self.assertEqual('pytest', inner_inv.python_target)
		inline_cmd = 'python -c "import os; print(\'df_github_issue.py fetch\')" ; git status'
		masked = CommandParser.mask_inline_code(inline_cmd)
		self.assertNotIn('df_github_issue.py', masked)
		self.assertIn('git status', masked)
		self.assertFalse(CommandParser.is_df_issue_command(inline_cmd))
		rec_ok = 'python -X lazy_imports=all "scripts/harness.py" recover-checkpoint "C:/work/proj" --conversation abc'
		rec_bad = 'python -V "scripts/harness.py" recover-checkpoint "C:/work/proj"'
		self.assertTrue(CommandParser.is_clean_harness_recovery(rec_ok))
		self.assertFalse(CommandParser.is_clean_harness_recovery(rec_bad))
	# @used-by :mod:`unittest`
	def test_local_binding_resolver_respects_single_quote_verbatim(self) -> None:
		from Df.Harness.Command.CommandParser import CommandParser
		cmd = "$s = 'C:\\work\\scripts\\df_github_issue.py'; $env:GIT_OPTIONAL_LOCKS = '0'; python -X lazy_imports=all \"$s\" fetch --issue 561; echo '$s'"
		invs = CommandParser.parse_all(cmd)
		py_invs = [i for i in invs if i.is_python]
		self.assertEqual(1, len(py_invs))
		self.assertEqual('C:\\work\\scripts\\df_github_issue.py', py_invs[0].python_target)
		self.assertTrue(CommandParser.is_df_issue_command(cmd))
		echo_invs = [i for i in invs if 'echo' == i.executable]
		self.assertEqual(1, len(echo_invs))
		self.assertEqual(('$s',), echo_invs[0].args)
		expanded = CommandParser.expand_local_vars(cmd)
		self.assertIn('C:\\work\\scripts\\df_github_issue.py', expanded)
		self.assertIn("'$s'", expanded)
		bindings = CommandParser.extract_local_bindings(cmd)
		self.assertEqual('0', bindings['env'].get('GIT_OPTIONAL_LOCKS'))
		self.assertEqual('C:\\work\\scripts\\df_github_issue.py', bindings['local'].get('s'))
	# @used-by :mod:`unittest`
	def test_powershell_foreach_and_herestring_heredoc_isolation(self) -> None:
		from Df.Harness.Command.CommandParser import CommandParser
		here_cmd = "@'\npython df_github_issue.py fetch --issue 561\n'@ | Set-Content out.txt"
		self.assertFalse(CommandParser.is_df_issue_command(here_cmd))
		heredoc_cmd = "cat <<'EOF'\npython df_github_issue.py fetch --issue 561\nEOF\n"
		self.assertFalse(CommandParser.is_df_issue_command(heredoc_cmd))
		loop_cmd = '$ids = 561, 563; foreach ($n in $ids) { python -X lazy_imports=all scripts/df_github_issue.py fetch --issue $n }'
		invs = CommandParser.parse_all(loop_cmd)
		issue_invs = [i for i in invs if i.is_python and i.python_target.endswith('df_github_issue.py')]
		self.assertEqual(1, len(issue_invs))
		self.assertTrue(issue_invs[0].is_inside_loop)
		self.assertEqual(('fetch', '--issue', '$n'), issue_invs[0].args)
	# @used-by :mod:`unittest`
	def test_powershell_parser_differential_quoting_and_operators(self) -> None:
		from Df.Harness.Command.ShellLexer import ShellLexer
		samples = [
			"& 'C:\\Program Files\\Python\\python.exe' -X lazy_imports=all 'scripts\\harness.py' turn-begin"
			,'. "C:\\work\\env.ps1"; python -c "print(`"hi`")"'
			,"echo 'it''s' \"a\"\"b\" 'C:\\a\\b\\'"
		]
		ps_code = (
			'$in = [Console]::In.ReadToEnd() | ConvertFrom-Json;'
			'$out = @();'
			'foreach ($s in $in) {'
			'  $tokens = $null; $errs = $null;'
			'  [void][System.Management.Automation.Language.Parser]::ParseInput($s, [ref]$tokens, [ref]$errs);'
			'  $vals = @($tokens | Where-Object { $_.Kind -ne "EndOfInput" -and $_.Kind -ne "NewLine" } | ForEach-Object { if ($null -ne $_.Value) { [string]$_.Value } else { $_.Text } });'
			'  $out += ,@($vals)'
			'};'
			'$out | ConvertTo-Json -Compress -Depth 4'
		)
		proc = subprocess.run(['powershell', '-NoProfile', '-Command', ps_code], input=json.dumps(samples), capture_output=True, text=True, timeout=15, check=False)
		self.assertEqual(0, proc.returncode, proc.stderr)
		ps_parsed = json.loads(proc.stdout)
		for idx, sample in enumerate(samples):
			toks = [t.value for t in ShellLexer(sample).tokenize() if t.kind in ('word', 'op')]
			raw_ps = ps_parsed[idx]
			expected = raw_ps['value'] if isinstance(raw_ps, dict) and 'value' in raw_ps else raw_ps
			self.assertEqual(expected, toks, f'Mismatch on sample {idx}: {sample}')
	# @used-by :mod:`unittest`
	def test_segments_wrappers_and_python_edge_modes(self) -> None:
		from Df.Harness.Command.CommandParser import CommandParser
		from Df.Harness.Command.ShellLexer import ShellLexer
		segs = ShellLexer('echo "a; b" ; py -3.15 -I - ; npx -y vitest run && (echo sub)').split_segments()
		self.assertEqual(4, len(segs))
		py_stdin = CommandParser.parse_first('py -3.15 -I - arg1')
		self.assertIsNotNone(py_stdin)
		self.assertEqual('stdin', py_stdin.python_target_kind)
		self.assertEqual(('arg1',), py_stdin.args)
		py_bad = CommandParser.parse_first('python --check-hash-based-pycs=never script.py')
		self.assertIsNotNone(py_bad)
		self.assertTrue(py_bad.is_non_exec)
		py_missing = CommandParser.parse_first('python -X')
		self.assertIsNotNone(py_missing)
		self.assertTrue(py_missing.is_non_exec)
		npx_inv = CommandParser.parse_first('npx -p pkg -- vitest run')
		self.assertIsNotNone(npx_inv)
		self.assertEqual('vitest', npx_inv.executable)
		self.assertFalse(CommandParser.is_sanctioned_runner('python -c "print(1)"'))
		self.assertEqual((False, 'git status'), CommandParser.unwrap_watchdog('git status'))
		braced = CommandParser.expand_local_vars('FOO=bar; echo ${FOO} $env:FOO')
		self.assertIn('bar', braced)
		red_inv = CommandParser.parse_first('echo hi > out.txt 2>&1')
		self.assertIsNotNone(red_inv)
		self.assertEqual((('>', 'out.txt'), ('2>&1', '')), red_inv.redirects)
	# @used-by :mod:`unittest`
	def test_shell_lexer_value_objects_and_wrappers(self) -> None:
		from Df.Harness.Command.AnchorSpan import AnchorSpan
		from Df.Harness.Command.CommandParser import CommandParser
		from Df.Harness.Command.ShellLexer import ShellLexer
		from Df.Harness.Command.ShellToken import ShellToken
		from Df.Harness.Command.WrapperInvocation import WrapperInvocation
		toks = ShellLexer('env FOO=bar uv run --no-sync python -X utf8 -m pytest -x').tokenize()
		self.assertTrue(all(isinstance(t, ShellToken) and isinstance(t.span, AnchorSpan) for t in toks))
		inv = CommandParser.parse_first('env FOO=bar uv run --no-sync python -X utf8 -m pytest -x')
		self.assertIsNotNone(inv)
		self.assertEqual(2, len(inv.wrappers))
		self.assertTrue(all(isinstance(w, WrapperInvocation) for w in inv.wrappers))
		self.assertEqual(('env', 'uv_run'), tuple(w.kind for w in inv.wrappers))
		self.assertIn(('FOO', 'bar'), inv.env_overrides)
		self.assertTrue(inv.is_python)
		self.assertEqual('module', inv.python_target_kind)
		self.assertEqual('pytest', inv.python_target)
		self.assertEqual(('-x',), inv.args)
	# @used-by :mod:`unittest`
	def test_stdlib_only_cold_start_import_budget(self) -> None:
		code = (
			'import json, sys; sys.path.insert(0, ' + repr(str(_SCRIPTS)) + '); '
			'before = set(sys.modules); '
			'import Df.Harness.Command; '
			'after_pkg = set(sys.modules) - before; '
			'from Df.Harness.Command.CommandParser import CommandParser; '
			'CommandParser.parse_first("python -X lazy_imports=all scripts/harness.py git-read status"); '
			'after_use = set(sys.modules) - before; '
			'print(json.dumps({"pkg": sorted(after_pkg), "use_count": len(after_use), "has_re": "re" in after_use, "has_shlex": "shlex" in after_use}))'
		)
		proc = subprocess.run([sys.executable, '-I', '-c', code], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15, check=False)
		self.assertEqual(0, proc.returncode, proc.stderr)
		info = json.loads(proc.stdout.strip())
		self.assertFalse(info['has_re'], info)
		self.assertFalse(info['has_shlex'], info)
		self.assertLessEqual(info['use_count'], 45, info)
if '__main__' == __name__:
	unittest.main()
