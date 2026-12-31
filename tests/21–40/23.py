# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
# 2026-12-26 "Fix cold-start duration spikes in T17 and T23 via lazy SSH resolution": https://github.com/dmitry-ai/harness/issues/973
from Df.Harness.Arch.ReviewStore import ReviewStore
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
# 2026-12-27 "Fix cold-start duration spikes in staged and policy test modules": https://github.com/dmitry-ai/harness/issues/1006
from Df.Harness.Aspect.StageAdapter import StageAdapter
# 2026-12-31
# "Rewrite shell nul redirections in SubprocessHygienePreToolGate":
# https://github.com/dmitry-ai/harness/issues/1552
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.GatePolicyInvariantSpecification import GatePolicyInvariantSpecification
from Df.Harness.Gate.LegacyPowerShellGate import LegacyPowerShellGate
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
# 2026-12-27 "Fix cold-start duration spikes in staged and policy test modules": https://github.com/dmitry-ai/harness/issues/1006
from Df.Harness.Gate.RepoLinkGate import RepoLinkGate
from Df.Harness.Gate.StagedGates import StagedGates
from Df.Harness.Gate.SubprocessHygieneChecker import SubprocessHygieneChecker
from Df.Harness.Gate.SubprocessHygienePreToolGate import SubprocessHygienePreToolGate
from Df.Harness.Gate.SubprocessHygieneStagedGate import SubprocessHygieneStagedGate
# 2026-12-27 "Fix cold-start duration spikes in staged and policy test modules": https://github.com/dmitry-ai/harness/issues/1006
from Df.Harness.Gate.XrefStagedGate import XrefStagedGate
from Df.Harness.Tdd.Enforcement import Enforcement
from Df.Harness.lib import path_resolve
from agent_tools.gates import subprocess_hygiene
from git_fixture_cache import clone_template_git_repo
import json
import tempfile
import unittest
# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
class T23(unittest.TestCase):
	# 2026-12-26 "Fix cold-start duration spikes in T17 and T23 via lazy SSH resolution": https://github.com/dmitry-ai/harness/issues/973
	# 2026-12-27 "Fix cold-start duration spikes in staged and policy test modules": https://github.com/dmitry-ai/harness/issues/1006
	_WARM = (PreToolRegistry.discover(tool_name='run_command'), PreToolRegistry().run('run_command', {'CommandLine': 'echo warm'}, {}, record_stall=False), (lambda reg: tuple((reg.load_check(s) for s in reg.all_specs())))(AspectCatalog.sub_registry(AspectCatalog.GIT_STAGED_ASPECT_IDS)), path_resolve.dfh_load_registry(), ReviewStore, StageAdapter.resolve_live_policy(Path('.')), RepoLinkGate().verify_staged(Path('.'), [], use_index=False), XrefStagedGate(Path('.'), [], use_index=False).verify(), GateEnforcementPolicy.allows_staged_gate('rules_audit', None))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		bad_test = 'import subprocess, sys\ndef run_it():\n\treturn subprocess.run([sys.executable, "-c", "pass"], capture_output=True)\n'
		errs_test = SubprocessHygieneChecker('tests/1–20/9.py', bad_test).check()
		self.assertEqual(2, len(errs_test), errs_test)
		self.assertTrue(any(('stdin' in e for e in errs_test)) and any(('timeout' in e for e in errs_test)))
		errs_launch = SubprocessHygieneChecker('scripts/agent_tools/runtime_launchers.py', 'from subprocess import Popen\ndef launch(cmd):\n\treturn Popen(cmd)\n').check()
		self.assertEqual(1, len(errs_launch))
		self.assertIn('stdin', errs_launch[0])
		self.assertEqual(2, len(SubprocessHygieneChecker('tests/1–20/9.py', 'import subprocess\nsubprocess.run(["echo"], stdin=None, timeout=None)\n').check()))
		good_src = 'import subprocess\nsubprocess.run(["echo"], stdin=subprocess.DEVNULL, timeout=10)\nsubprocess.run(["echo"], input=b"", timeout=10)\nsubprocess.Popen(["echo"], stdin=subprocess.DEVNULL)\n'
		self.assertEqual([], SubprocessHygieneChecker('tests/1–20/9.py', good_src).check())
		self.assertEqual([], SubprocessHygieneChecker('scripts/agent_tools/notes_helper.py', bad_test).check())
		self.assertEqual([], SubprocessHygieneChecker('tests/1–20/9.py', bad_test + 'X = 1\n', baseline_source=bad_test).check())
		self.assertEqual(2, len(SubprocessHygieneChecker('tests/1–20/9.py', bad_test + 'def run_two():\n\treturn subprocess.run(["echo"], capture_output=True)\n', baseline_source=bad_test).check()))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		bad_body = 'import subprocess\ndef run_it():\n\treturn subprocess.run(["echo", "bad"], capture_output=True)\n'
		good_body = 'import subprocess\ndef run_it():\n\treturn subprocess.run(["echo", "ok"], stdin=subprocess.DEVNULL, capture_output=True, timeout=10)\n'
		gate = SubprocessHygienePreToolGate()
		with tempfile.TemporaryDirectory() as td:
			repo = clone_template_git_repo(Path(td).resolve() / 'r')
			rel = 'tests/1–20/9.py'
			fp = repo / rel
			fp.parent.mkdir(parents=True)
			fp.write_text(bad_body, encoding='utf-8')
			with patch.object(Enforcement, 'git_head_text', return_value=None):
				self.assertTrue(any(('SUBPROCESS-HYGIENE' in m for m in SubprocessHygieneStagedGate(repo, [rel], use_index=False).verify())))
				self.assertIn('SUBPROCESS-HYGIENE', str(gate.check('write_file', {'Path': str(fp), 'Content': bad_body}, {'cwd': str(repo)}) or ''))
				self.assertIsNone(gate.check('write_file', {'Path': str(fp), 'Content': good_body}, {'cwd': str(repo)}))
				with patch.object(Enforcement, 'git_index_text', return_value=good_body):
					self.assertEqual([], SubprocessHygieneStagedGate(repo, [rel], use_index=True).verify())
			with patch.object(Enforcement, 'git_head_text', return_value=bad_body):
				fp.write_text(bad_body + '# note\n', encoding='utf-8')
				self.assertEqual([], SubprocessHygieneStagedGate(repo, [rel], use_index=False).verify())
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		gate = SubprocessHygienePreToolGate()
		# 2026-12-31
		# "Rewrite shell nul redirections in SubprocessHygienePreToolGate":
		# https://github.com/dmitry-ai/harness/issues/1552
		rewritten = (
			('echo a >nul', 'echo a >$null'),
			('echo a 2>nul', 'echo a 2>$null'),
			('echo a >> nul', 'echo a >> $null'),
			('echo a 1>NUL', 'echo a 1>$null'),
			('>nul', '>$null'),
			('FOO=1 >nul', 'FOO=1 >$null'),
		)
		blocked = (
			'echo a > ./nul',
			'echo a > nul.txt',
			'echo a > "nul -c echo"',
			'echo a > con',
			'echo a > prn',
			'echo a > aux',
			'echo a > com1',
			'echo a > lpt9',
			'bash -c "echo a >nul"',
			"C:/tools/cygwin/bin/bash.exe -lc 'ls 2>NUL'",
			'pwsh -NoProfile -c "echo a >nul"',
			'echo a &>nul',
			'echo a &>>nul',
			'echo a >|nul',
			'echo a 2>|nul',
			'echo a >&nul',
			'echo a > C:nul',
			'echo a > nul:stream',
			'(echo a >nul)',
			'echo $(echo a >nul)',
			'& { echo a >nul }',
			'pwsh -NoProfile -c echo ">nul"',
			'$s = ">nul"; pwsh -NoProfile -c echo $s',
			'$r = ">con"; cmd /c echo a $r',
			'python -c "import subprocess; subprocess.run([\'C:/tools/cygwin/bin/bash.exe\', \'-c\', \'echo a >nul\'])"',
			'python -c "import os; os.system(\'echo a 2>nul\')"',
		)
		allowed = (
			'cmd /c "echo a 2>nul"',
			'$r = ">nul"; cmd /c echo a $r',
			'bash -c "echo a >/dev/null 2>&1"',
			'pwsh -NoProfile -c "echo a > $null"',
			'pwsh -NoProfile -c "echo a | Out-Null"',
			'echo "nul"',
			'python -c "print(\'nul\')"',
			'git --no-optional-locks status 2>&1',
			'echo ok > output.txt',
			'echo ok > nullable.txt',
			'pwsh -NoProfile -c \'Write-Output "echo a >nul"\'',
			'pwsh -NoProfile -File script.ps1',
			'echo 2>&1 nul',
			'grep 2>&1 aux.py',
			'echo 1>&2 con',
			'echo a >&2',
			'echo a >&-',
		)
		for cmd, exp in rewritten:
			res = gate.check('run_command', {'CommandLine': cmd}, {})
			self.assertTrue(isinstance(res, dict) and 'allow' == res.get('decision') and exp == res.get('overwrite', {}).get('CommandLine'), cmd)
		for cmd in blocked:
			self.assertTrue(isinstance(res := gate.check('run_command', {'CommandLine': cmd}, {}), str) and 'SUBPROCESS-HYGIENE' in res, cmd)
		for cmd in allowed:
			self.assertIsNone(gate.check('run_command', {'CommandLine': cmd}, {}), cmd)
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		# 2026-12-31
		# "Rewrite shell nul redirections in SubprocessHygienePreToolGate":
		# https://github.com/dmitry-ai/harness/issues/1552
		expected = ShellCallNormalizer.SHELL_TOOLS | frozenset({'edit_file', 'write_file'})
		self.assertEqual(expected, SubprocessHygienePreToolGate.TOOLS)
		self.assertEqual(expected, subprocess_hygiene.TOOLS)
		self.assertEqual(expected, PreToolRegistry.BUILTIN_TOOLS_MANIFEST['subprocess_hygiene'])
		self.assertIn('subprocess_hygiene', GateEnforcementPolicy.NON_WAIVABLE_PRE_TOOL_MODULES)
		self.assertIn('SUBPROCESS-HYGIENE-GATE', [g['name'] for g in PreToolRegistry.discover(tool_name='run_command')])
		res = PreToolRegistry().run('run_command', {'CommandLine': 'echo a >nul'}, {}, record_stall=False)
		self.assertEqual('allow', res['decision'])
		self.assertEqual('echo a >$null', res['overwrite']['CommandLine'])
		self.assertIn('SUBPROCESS-HYGIENE-GATE', res['reason'])
		res_con = PreToolRegistry().run('run_command', {'CommandLine': 'echo a >con'}, {}, record_stall=False)
		self.assertEqual('deny', res_con['decision'])
		self.assertIn('SUBPROCESS-HYGIENE-GATE', res_con['reason'])
		for legacy_cmd in ('pwsh -NoProfile -c "Write-Output hi;" powershell.exe', '$x = "powershell.exe"; pwsh -NoProfile -c $x -NoProfile'):
			self.assertIsNotNone(LegacyPowerShellGate().check('run_command', {'CommandLine': legacy_cmd}, {}), legacy_cmd)
		with patch('ast.parse') as m_parse:
			self.assertIsNone(SubprocessHygienePreToolGate().check('run_command', {'CommandLine': 'python -c "print(4879*3589)"'}, {}))
		m_parse.assert_not_called()
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		targets = (
			'scripts/Df/Harness/Gate/StallCircuitState.py',
			'scripts/agent_tools/gates/ask_question_gate.py',
			'scripts/Df/Harness/Completion/BudgetEvaluator.py',
			'scripts/Df/Harness/lib/hook_markdown_ops.py',
			'scripts/Df/Harness/Analysis/SchemaHelp.py',
			'skills/upwork-init/references/review.example.json',
			'scripts/Df/Harness/lib/trace_review.py',
			'scripts/Df/Harness/Review/ReviewerPromptBuilder.py',
		)
		skips = (
			'scripts/Df/Harness/Gate/GatePolicyInvariantSpecification.py',
			'tests/21–40/23.py',
			'rules/00-scope.md',
			'scripts/Df/Harness/Journal/Publisher.py',
		)
		for rel in targets:
			self.assertTrue(GatePolicyInvariantSpecification.is_target(rel), rel)
		for rel in skips:
			self.assertFalse(GatePolicyInvariantSpecification.is_target(rel), rel)
		lite_msg = "def msg() -> str:\n\treturn 'Ask user for one-shot lite permission or stay in strict mode.'\n"
		for rel in ('scripts/Df/Harness/Gate/AskQuestionGate.py', 'scripts/Df/Harness/Gate/LiteOverrideCli.py', 'scripts/Df/Harness/Gate/LiteOverrideStore.py', 'scripts/Df/Harness/Gate/GateEnforcementPolicy.py', 'scripts/agent_tools/gates/ask_question_gate.py'):
			self.assertEqual([], GatePolicyInvariantSpecification.evaluate_source(lite_msg, rel_path=rel), rel)
		bad = (
			('scripts/Df/Harness/Completion/BudgetEvaluator.py', "class BudgetEvaluator:\n\tdef run(self):\n\t\treturn {'max_tool_steps': 120, 'graceful_checkpoint_required': False}\n"),
			('scripts/Df/Harness/Completion/BudgetEvaluator.py', 'DEFAULT_MAX_TOOL_STEPS: int = 120\n'),
			('scripts/Df/Harness/Completion/BudgetEvaluator.py', "class BudgetEvaluator:\n\tdef run(self):\n\t\treturn {'max_checkpoints': None, 'graceful_checkpoint_required': True}\n"),
			('scripts/Df/Harness/Completion/BudgetEvaluator.py', "def f(lim):\n\treturn {'max_tool_steps': lim, 'graceful_checkpoint_required': bool(lim)}\n"),
			('scripts/Df/Harness/lib/hook_markdown_ops.py', 'def dfh_check_turn_budget_gate(root):\n\treturn None\n'),
			('scripts/Df/Harness/Gate/PreToolRegistry.py', "BUILTIN_TOOLS_MANIFEST = {'turn_budget': frozenset({'run_command'})}\n"),
			('scripts/Df/Harness/Gate/PreToolRegistry.py', 'from Df.Harness.Gate.TurnBudgetPreToolGate import TurnBudgetPreToolGate\n'),
			('scripts/Df/Harness/Gate/PreToolRegistry.py', "KEY = 'turn_' + 'budget'\n"),
			('scripts/Df/Harness/Gate/TurnBudgetPreToolGate.py', 'class TurnBudgetPreToolGate:\n\tpass\n'),
			('scripts/Df/Harness/Gate/StallCircuitState.py', "def check(k):\n\treturn f'Stalled ({k}); ask the user for one-shot lite permission to bypass.'\n"),
			('scripts/Df/Harness/Gate/WorktreeIsolationGate.py', "MSG = 'Request ' + 'one-shot lite permission' + ' now.'\n"),
			('scripts/Df/Harness/Gate/StallCircuitState.py', 'def broken(:\n'),
		)
		for rel, src in bad:
			self.assertTrue(GatePolicyInvariantSpecification.evaluate_source(src, rel_path=rel), rel)
		self.assertEqual([], GatePolicyInvariantSpecification.evaluate_source("class B:\n\tdef run(self):\n\t\treturn {'max_tool_steps': None, 'max_checkpoints': None, 'max_window_5h_tool_steps': None, 'graceful_checkpoint_required': False}\n", rel_path='scripts/Df/Harness/Completion/BudgetEvaluator.py'))
		self.assertEqual([], GatePolicyInvariantSpecification.evaluate_source("def f(k, p):\n\treturn (f'turn_{k}budget', p + 'turn_budget')\n", rel_path='scripts/Df/Harness/Gate/StallCircuitState.py'))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		rev = 'skills/upwork-init/references/review.example.json'
		bad_jsons = (
			'{invalid json',
			'[]',
			json.dumps({'schema_version': 99, 'review_mode': 'falsifier', 'package': 'p', 'package_sha256': 's', 'scope': ['response'], 'result': 'approved | needs_changes', 'summary': 'ok', 'disproved_claims': [], 'findings': []}),
			json.dumps({'schema_version': 2, 'review_mode': 'falsifier', 'package': 'p', 'package_sha256': 's', 'scope': ['response'], 'result': 'approved', 'summary': 'ok', 'disproved_claims': [], 'findings': []}),
			json.dumps({'schema_version': 2, 'review_mode': 'falsifier', 'package': 'p', 'package_sha256': 's', 'scope': ['response'], 'result': 'approved | needs_changes', 'summary': 'ok', 'disproved_claims': 'bad', 'findings': ['bad']}),
		)
		for raw in bad_jsons:
			self.assertTrue(GatePolicyInvariantSpecification.evaluate_source(raw, rel_path=rev), raw)
		bad_py = (
			('scripts/Df/Harness/Analysis/SchemaHelp.py', "class SchemaHelp:\n\tdef __review(self):\n\t\treturn {'minimal_example': {'schema_version': 2, 'result': 'approved', 'findings': []}}\n"),
			('scripts/Df/Harness/Analysis/SchemaHelp.py', 'class SchemaHelp:\n\tpass\n'),
			('scripts/Df/Harness/Analysis/SchemaHelp.py', "class SchemaHelp:\n\tdef __review(self):\n\t\treturn {'minimal_example': {'schema_version': 2, 'review_mode': 'falsifier', 'package': 'p', 'package_sha256': 's', 'result': DEFAULT_RESULT, 'scope': [], 'summary': 'x', 'disproved_claims': [None], 'findings': ['bad']}}\n"),
			('scripts/Df/Harness/Review/ReviewerPromptBuilder.py', "class ReviewerPromptBuilder:\n\tdef build(self):\n\t\treturn 'Return result=\"approved\" with findings=[]'\n"),
			('scripts/Df/Harness/Review/ReviewerPromptBuilder.py', "class ReviewerPromptBuilder:\n\tdef build(self, h):\n\t\treturn f\"{h('result=\\\"approved\\\"')}\" + '\\n'\n"),
			('scripts/Df/Harness/lib/trace_review.py', "def dfh_prompt_bias_issues(txt):\n\treturn []\n"),
			('scripts/Df/Harness/Gate/StallCircuitState.py', "def f(h):\n\treturn f\"prefix {h('turn_budget')}\" + ' suffix'\n"),
			('scripts/Df/Harness/Gate/StallCircuitState.py', "def f(h):\n\treturn h('one-shot lite permission') + ' a' + ' b'\n"),
		)
		for rel, src in bad_py:
			self.assertTrue(GatePolicyInvariantSpecification.evaluate_source(src, rel_path=rel), rel)
		neutral = "class ReviewerPromptBuilder:\n\tdef build(self, pkg):\n\t\ta = f'Set \"result\": \"approved\" for {pkg} or \"needs_changes\" otherwise.'\n\t\tb = '\"result\": \"approved\" ' + 'or \"needs_changes\"'\n\t\treturn a + b\n"
		self.assertEqual([], GatePolicyInvariantSpecification.evaluate_source(neutral, rel_path='scripts/Df/Harness/Review/ReviewerPromptBuilder.py'))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		rel = 'scripts/Df/Harness/Completion/BudgetEvaluator.py'
		clean = "# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nclass BudgetEvaluator:\n\t# @used-by unused\n\tdef run(self) -> dict:\n\t\treturn {'max_tool_steps': None, 'max_checkpoints': None, 'max_window_5h_tool_steps': None, 'graceful_checkpoint_required': False}\n"
		bad = "# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nclass BudgetEvaluator:\n\t# @used-by unused\n\tdef run(self) -> dict:\n\t\treturn {'max_tool_steps': 120, 'graceful_checkpoint_required': True}\n"
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			fp = repo / rel
			fp.parent.mkdir(parents=True)
			fp.write_text(clean, encoding='utf-8')
			self.assertEqual([], GatePolicyInvariantSpecification.scan_tree(repo))
			# 2026-12-26 "Fix cold-start duration spikes in T17 and T23 via lazy SSH resolution": https://github.com/dmitry-ai/harness/issues/973
			with patch.object(Enforcement, 'git_index_text', return_value=bad), patch.object(Enforcement, 'git_head_text', return_value=clean), patch('Df.Harness.Gate.StagedGates.verify_staged_arch_audit', return_value=[]):
				self.assertTrue(any(('GatePolicyInvariantSpecification' in e for e in GatePolicyInvariantSpecification.verify_staged(repo, [rel], use_index=True))))
				self.assertEqual([], GatePolicyInvariantSpecification.verify_staged(repo, [rel], use_index=False))
				self.assertTrue(any(('GatePolicyInvariantSpecification' in e for e in StagedGates(repo, [rel], use_index=True).verify())))
			fp.write_text(bad, encoding='utf-8')
			self.assertTrue(any(('GatePolicyInvariantSpecification' in e for e in GatePolicyInvariantSpecification.scan_tree(repo))))
			with patch.object(Enforcement, 'git_index_text', return_value=clean), patch.object(Enforcement, 'git_head_text', return_value=clean), patch('Df.Harness.Gate.StagedGates.verify_staged_arch_audit', return_value=[]):
				self.assertEqual([], GatePolicyInvariantSpecification.verify_staged(repo, [rel], use_index=True))
				self.assertEqual([], [e for e in StagedGates(repo, [rel], use_index=True).verify() if 'GatePolicyInvariantSpecification' in e])