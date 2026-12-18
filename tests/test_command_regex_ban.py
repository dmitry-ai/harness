# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# 2026-12-07 "Encapsulate CLI lazy_imports and add CommandRegexBanSpecification": https://github.com/dmitry-ai/harness/issues/567
class TestCommandRegexBanAndCliLazyImports(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_enable_cli_lazy_imports_under_default_e_i_and_opt_out(self) -> None:
		probe = "import sys; sys.path.insert(0, r'" + str(SCRIPTS) + "'); from _cli_lazy_imports import enable_cli_lazy_imports; pre_p = 'pathlib' in sys.modules; pre_u = 'unittest' in sys.modules; ok = enable_cli_lazy_imports(); mode = sys.get_lazy_imports() if hasattr(sys, 'get_lazy_imports') else 'none'; print(pre_p, pre_u, ok, mode)"
		for extra, exp_mode in (((), 'all'), (('-E',), 'all'), (('-I',), 'all'), (('-X', 'lazy_imports=normal'), 'normal')):
			proc = subprocess.run([sys.executable, *extra, '-c', probe], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15, check=False)
			self.assertEqual(0, proc.returncode, proc.stderr)
			parts = proc.stdout.strip().split()
			self.assertEqual(('False', 'False'), (parts[0], parts[1]), proc.stdout)
			if (3, 15) <= sys.version_info[:2]:
				self.assertEqual(exp_mode, parts[3], f'flags={extra} out={proc.stdout}')
		for cli in ('harness.py', 'upwork_project.py', 'df_github_issue.py'):
			proc = subprocess.run([sys.executable, '-I', str(SCRIPTS / cli), '--help'], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20, check=False)
			self.assertEqual(0, proc.returncode, f'{cli}: {proc.stderr}')
	# @used-by :mod:`unittest`
	def test_pre_tool_gate_registry_policy_and_staged_gates(self) -> None:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		from Df.Harness.Gate.StagedGates import StagedGates
		from agent_tools.gates import command_regex_ban
		self.assertIn('command_regex_ban', PreToolRegistry.BUILTIN_TOOLS_MANIFEST)
		self.assertIn('command_regex_ban', GateEnforcementPolicy.NON_WAIVABLE_PRE_TOOL_MODULES)
		self.assertFalse(GateEnforcementPolicy.can_defer_pre_tool_module('command_regex_ban'))
		self.assertIsNone(command_regex_ban.check('write_file', {'Path': str(WT_ROOT / 'tests/tmp_ok.py'), 'Content': 'import shlex\n'}, {'cwd': str(WT_ROOT)}))
		err = command_regex_ban.check('write_file', {'Path': str(WT_ROOT / 'scripts/Df/Harness/Gate/BadTmp.py'), 'Content': 'import shlex\n'}, {'cwd': str(WT_ROOT)})
		self.assertIsNotNone(err)
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			bad = repo / 'scripts/Df/Harness/Gate/BadTmp.py'
			bad.parent.mkdir(parents=True)
			bad.write_text('import re\n_BAD = re.compile(r"df_github_issue\\.py\\s+create")\n', encoding='utf-8')
			errs = StagedGates(repo, ['scripts/Df/Harness/Gate/BadTmp.py'], use_index=False).verify()
			self.assertTrue(any(('CommandRegexBanSpecification' in e for e in errs)), errs)
	# @used-by :mod:`unittest`
	def test_specification_catches_shlex_and_command_regex_regressions(self) -> None:
		from Df.Harness.Gate.CommandRegexBanSpecification import CommandRegexBanSpecification
		bad_samples = (
			'import shlex\n',
			'from shlex import split\n',
			'import re\n_TOKEN_RE = re.compile(r"&&|\\|\\|")\n',
			'import re\n_CDP_PROTOCOL_RE = re.compile(r"127\\.0\\.0\\.1:\\d+/devtools/")\n',
			'import re\n__AUTO_CONN_RE = re.compile(r"--auto" + "Connect|--browser-url")\n',
			'import re\ndef f(cmd):\n\treturn re.search(r"\\bSet-Content\\b", cmd)\n',
			'import re\ndef f(cmd):\n\treturn re.search(r"df_github_issue\\.py\\s+create", cmd)\n',
			'import re\ndef f(cmd):\n\treturn re.search(r"\\bpython\\s+-m\\s+pytest\\b", cmd)\n',
			'import re\ndef f(cmd):\n\treturn re.search(r"\\bgh\\s+issue\\s+create\\b", cmd)\n',
		)
		for src in bad_samples:
			errs = CommandRegexBanSpecification.evaluate_source(src, rel_path='scripts/Df/Harness/Gate/Sample.py')
			self.assertTrue(errs, f'Expected violation for:\n{src}')
		allowed = 'import re\nclass BatchSynthesisGate:\n\t__WRITE_CALL_RE = re.compile(r"\\b(?:write_text|write_bytes|open\\s*\\()\\b")\n'
		self.assertEqual([], CommandRegexBanSpecification.evaluate_source(allowed, rel_path='scripts/Df/Harness/Gate/BatchSynthesisGate.py'))
		self.assertTrue(CommandRegexBanSpecification.evaluate_source(allowed.replace('__WRITE_CALL_RE', '__OTHER_RE'), rel_path='scripts/Df/Harness/Gate/BatchSynthesisGate.py'))
	# @used-by :mod:`unittest`
	def test_turn_begin_command_specification_rejects_x_flags_and_accepts_plain_python(self) -> None:
		from Df.Harness.Gate.TurnBeginCommandSpecification import TurnBeginCommandSpecification
		from Df.Harness.lib import hook_pre_invocation_ops
		cid = '11111111-2222-4333-8444-555555555555'
		tk = 'b' * 40
		pay = hook_pre_invocation_ops.dfh_format_turn_begin_message(WT_ROOT, {'turn_key': tk, 'conversation_id': cid})
		msg = pay['injectSteps'][0]['systemMessage']['systemMessage']
		self.assertIn('answer_prepare_cmd=python "', msg)
		self.assertNotIn('-X lazy_imports=all', msg)
		self.assertEqual([], TurnBeginCommandSpecification.evaluate_message(pay, expected_turn_key=tk, expected_conversation_id=cid))
		bad_pay = {'injectSteps': [{'systemMessage': {'systemMessage': msg.replace('answer_prepare_cmd=python ', 'answer_prepare_cmd=python -X lazy_imports=all ')}}]}
		errs = TurnBeginCommandSpecification.evaluate_message(bad_pay, expected_turn_key=tk, expected_conversation_id=cid)
		self.assertTrue(any(('-X' in e for e in errs)), errs)
	# @used-by :mod:`unittest`
	def test_whole_scripts_tree_has_zero_shlex_or_command_regex_violations(self) -> None:
		from Df.Harness.Gate.CommandRegexBanSpecification import CommandRegexBanSpecification
		# 2026-12-18 "Replace EXTERNAL_WRITE_INTENT_RE with RepoOwnershipSpecification and update EXEC-1/SCOPE-2 rules": https://github.com/dmitry-ai/harness/issues/784
		self.assertEqual(9, len(CommandRegexBanSpecification.PROSE_REGEX_ALLOWLIST))
		self.assertNotIn(('scripts/Df/Harness/Gate/ExternalWriteGate.py', 'EXTERNAL_WRITE_INTENT_RE'), CommandRegexBanSpecification.PROSE_REGEX_ALLOWLIST)
		self.assertEqual([], CommandRegexBanSpecification.scan_tree(WT_ROOT))
if '__main__' == __name__:
	unittest.main()
