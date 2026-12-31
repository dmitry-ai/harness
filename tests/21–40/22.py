# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Aspect.AspectPolicyPresenter import AspectPolicyPresenter
from Df.Harness.Gate.CommandRegexBanPreToolGate import CommandRegexBanPreToolGate
from Df.Harness.Gate.CommandRegexBanSpecification import CommandRegexBanSpecification
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.SingleCodecAstVisitor import SingleCodecAstVisitor
from Df.Harness.Gate.StagedGates import StagedGates
from Df.Harness.Gate.TurnBeginCommandSpecification import TurnBeginCommandSpecification
from Df.Harness.Tdd.Enforcement import Enforcement
from Df.Harness.lib import hook_pre_invocation_ops
from _cli_lazy_imports import enable_cli_lazy_imports
import atexit
import importlib
import os
import sys
import tempfile
import unittest
# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
_AC = importlib.import_module('Df.Harness.Aspect.AspectCatalog').AspectCatalog
_REG = _AC.sub_registry(_AC.GIT_STAGED_ASPECT_IDS)
tuple((_REG.load_check(s) for s in _REG.all_specs()))
importlib.import_module('Df.Harness.Gate.StagedGates').StagedGates(Path(__file__).resolve().parent, ['scripts/Df/Harness/WarmDummy.py'], use_index=False).verify()
# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
class T22(unittest.TestCase):
	# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		exempt = (
			'scripts/Df/Core/Codec/FileUriCodec.py',
			'scripts/Df/Core/Codec/HtmlCodec.py',
			'scripts/Df/Harness/Codec/MarkdownLinkCodec.py',
			'scripts/Df/Harness/Codec/PathUriCodec.py',
			'scripts/Df/Harness/Codec/ShellArgCodec.py',
			'scripts/Df/Harness/Gate/SingleCodecAstVisitor.py',
			'tests/21\u201340/22.py',
			'rules/00-scope.md',
		)
		for rel in exempt:
			self.assertFalse(SingleCodecAstVisitor.is_target(rel), rel)
			self.assertEqual([], SingleCodecAstVisitor.evaluate_source("def _unquote(s):\n\treturn s.replace('\\\\\"', '\"')\n", rel_path=rel))
		for rel in ('scripts/Df/Harness/Gate/Sample.py', './scripts/agent_tools/sample.py', 'scripts\\Df\\Harness\\lib\\sample.py'):
			self.assertTrue(SingleCodecAstVisitor.is_target(rel), rel)
		bad = (
			'def _unquote(t: str) -> str:\n\treturn t[1:-1]\n',
			'class Bad:\n\t@staticmethod\n\tdef __unquote(t: str) -> str:\n\t\treturn t.strip(\'"\')\n',
			'def unquote_shell(t: str) -> str:\n\treturn t[1:-1]\n',
			'async def _unquote(t: str) -> str:\n\treturn t[1:-1]\n',
			'class ShellArgCodec:\n\t@staticmethod\n\tdef unquote(t: str) -> str:\n\t\treturn t\ndef _unquote(t: str) -> str:\n\treturn ShellArgCodec.unquote(t)\n',
			'from Df.Harness.Codec.ShellArgCodec import ShellArgCodec\nShellArgCodec = object\ndef _unquote(t: str) -> str:\n\treturn ShellArgCodec.unquote(t)\n',
			"import re\n_P = re.compile(r'^file:///+(?=[A-Za-z]:/)')\n",
			"import re\n_P = re.compile(r'^/+([A-Za-z]:/)')\n",
			"import re\ndef f(p: str):\n\treturn re.match(r'^/[A-Za-z]:/', p)\n",
			"import re\ndef f(t: str):\n\treturn re.sub(r'file:///', '', t)\n",
			"from re import compile as rc\n_P = rc(pattern=r'^/(?:cygdrive|mnt)/([a-zA-Z])')\n",
			"import re\n_PAT = r'^/[A-Za-z]:/'\n_R = re.compile(_PAT)\n",
			"def f(s: str) -> str:\n\treturn s.replace('\\\\\"', '\"')\n",
			'def f(s: str) -> str:\n\treturn s.replace("\\\\\'", "\'")\n',
			'def broken(:\n',
		)
		for src in bad:
			self.assertTrue(SingleCodecAstVisitor.evaluate_source(src, rel_path='scripts/Df/Harness/Sample.py'), src)
		chained = 'def f(s: str) -> str:\n\treturn s.replace(\'\\\\"\', \'"\').replace("\\\\\'", "\'")\n'
		self.assertEqual(2, len(SingleCodecAstVisitor.evaluate_source(chained, rel_path='scripts/Df/Harness/Sample.py')))
		good = (
			'from Df.Harness.Codec.ShellArgCodec import ShellArgCodec\ndef _unquote(t: str) -> str:\n\treturn ShellArgCodec.unquote(t)\n',
			'class JsLexer:\n\t@staticmethod\n\tdef unquote(s: str) -> str:\n\t\treturn s[1:-1]\n',
			"import re\n_WIN = re.compile(r'^[A-Za-z]:[/\\\\]')\n",
			"import re\nFILE_URI_RE = re.compile(r'<file:///[^>]+>|file:///[^\\s)>`]+', re.I)\n",
			'def esc(s: str) -> str:\n\treturn s.replace("\'", \'\\\\u0027\')\n',
		)
		for src in good:
			self.assertEqual([], SingleCodecAstVisitor.evaluate_source(src, rel_path='scripts/Df/Harness/Sample.py'), src)
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		rel = 'scripts/Df/Harness/Sample.py'
		bad = (
			"import re\npat = r'^/[A-Za-z]:/'\npat = re.compile(pat)\n",
			"import re\npat = r'^/[A-Za-z]:/'\npat: object = re.compile(pat)\n",
			"def f(raw: str) -> str:\n\tq = '\\\\\"'\n\tq = raw.replace(q, '\"')\n\treturn q\n",
			"import re\n_PAT = r'^/[A-Za-z]:/'\nclass H:\n\t_PAT = 'safe'\n_RE = re.compile(_PAT)\n",
			'from Df.Harness.Codec.ShellArgCodec import ShellArgCodec\nimport fake as ShellArgCodec\ndef _unquote(t: str) -> str:\n\treturn ShellArgCodec.unquote(t)\n',
			'from Df.Harness.Codec.ShellArgCodec import ShellArgCodec\nfrom fake import X as ShellArgCodec\ndef _unquote(t: str) -> str:\n\treturn ShellArgCodec.unquote(t)\n',
			'from Df.Harness.Codec.ShellArgCodec import ShellArgCodec\ndef _unquote(ShellArgCodec, token: str) -> str:\n\treturn ShellArgCodec.unquote(token)\n',
			'from Df.Harness.Codec.ShellArgCodec import ShellArgCodec\nShellArgCodec, _ = (object, 1)\ndef _unquote(token: str) -> str:\n\treturn ShellArgCodec.unquote(token)\n',
			'from Df.Harness.Codec.ShellArgCodec import ShellArgCodec\nfor ShellArgCodec in (object,):\n\tpass\ndef _unquote(token: str) -> str:\n\treturn ShellArgCodec.unquote(token)\n',
			'from Df.Harness.Codec.ShellArgCodec import ShellArgCodec\nwith ctx() as ShellArgCodec:\n\tpass\ndef _unquote(token: str) -> str:\n\treturn ShellArgCodec.unquote(token)\n',
			'from Df.Harness.Codec.ShellArgCodec import ShellArgCodec\ntry:\n\tpass\nexcept Exception as ShellArgCodec:\n\tpass\ndef _unquote(token: str) -> str:\n\treturn ShellArgCodec.unquote(token)\n',
			'from Df.Harness.Codec.ShellArgCodec import ShellArgCodec\nif (ShellArgCodec := object):\n\tpass\ndef _unquote(token: str) -> str:\n\treturn ShellArgCodec.unquote(token)\n',
			'from Df.Harness.Codec.ShellArgCodec import ShellArgCodec\ndef outer(ShellArgCodec):\n\tdef _unquote(token: str) -> str:\n\t\treturn ShellArgCodec.unquote(token)\n\treturn _unquote\n',
			"import re\n_PAT = r'^/[A-Za-z]:/'\nclass H:\n\t_PAT = 'safe'\n\tdef m(self, p: str):\n\t\treturn re.match(_PAT, p)\n",
			'def _helper():\n\tfrom Df.Harness.Codec.ShellArgCodec import ShellArgCodec\n\treturn ShellArgCodec\ndef _unquote(token: str) -> str:\n\treturn ShellArgCodec.unquote(token)\n',
			'from .Df.Harness.Codec.ShellArgCodec import ShellArgCodec\ndef _unquote(token: str) -> str:\n\treturn ShellArgCodec.unquote(token)\n',
			"import re\n_P = re.compile(r'^/(cygdrive|mnt)/([a-zA-Z])')\n",
			"import re\n_P = re.compile(r'^/([A-Za-z]):/')\n",
		)
		for src in bad:
			self.assertTrue(SingleCodecAstVisitor.evaluate_source(src, rel_path=rel), src)
		good = (
			"import re\nPAT = r'^/[A-Za-z]:/'\ndef safe_match(PAT: str, text: str):\n\treturn re.match(PAT, text)\n",
			"import re\nclass H:\n\t_PAT = r'^/[A-Za-z]:/'\n_RE = re.compile(_PAT)\n",
		)
		for src in good:
			self.assertEqual([], SingleCodecAstVisitor.evaluate_source(src, rel_path=rel), src)
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		rel = 'scripts/Df/Harness/SampleGuardTarget.py'
		clean = '# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# @used-by unused\ndef ok(v: str) -> str:\n\treturn v\n'
		bad = '# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# @used-by unused\ndef _unquote(t: str) -> str:\n\treturn t[1:-1]\n'
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		repo = self._tmp_root('t3')
		fp = repo / rel
		fp.parent.mkdir(parents=True)
		fp.write_text(clean, encoding='utf-8')
		self.assertEqual([], SingleCodecAstVisitor.scan_tree(repo))
		with patch.object(Enforcement, 'git_index_text', return_value=bad), patch.object(Enforcement, 'git_head_text', return_value=clean):
			self.assertTrue(any(('SingleCodecAstVisitor' in e for e in SingleCodecAstVisitor.verify_staged(repo, [rel], use_index=True))))
			self.assertEqual([], SingleCodecAstVisitor.verify_staged(repo, [rel], use_index=False))
			self.assertTrue(any(('SingleCodecAstVisitor' in e for e in StagedGates(repo, [rel], use_index=True).verify())))
		fp.write_text(bad, encoding='utf-8')
		self.assertTrue(any(('SingleCodecAstVisitor' in e for e in SingleCodecAstVisitor.scan_tree(repo))))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		seen: list[str] = []
		fake_flags = SimpleNamespace(ignore_environment=0, isolated=0)
		with patch.object(sys, 'set_lazy_imports', side_effect=seen.append, create=True), patch.object(sys, '_xoptions', {}, create=True), patch.object(sys, 'flags', fake_flags), patch.dict(os.environ, {}, clear=False):
			os.environ.pop('PYTHON_LAZY_IMPORTS', None)
			self.assertTrue(enable_cli_lazy_imports())
			self.assertEqual(['all'], seen)
		seen.clear()
		with patch.object(sys, 'set_lazy_imports', side_effect=seen.append, create=True), patch.object(sys, '_xoptions', {'lazy_imports': 'normal'}, create=True), patch.object(sys, 'flags', fake_flags):
			self.assertFalse(enable_cli_lazy_imports())
			self.assertEqual([], seen)
		with patch.object(sys, 'set_lazy_imports', side_effect=seen.append, create=True), patch.object(sys, '_xoptions', {}, create=True), patch.object(sys, 'flags', SimpleNamespace(ignore_environment=1, isolated=0)), patch.dict(os.environ, {'PYTHON_LAZY_IMPORTS': 'none'}, clear=False):
			self.assertTrue(enable_cli_lazy_imports())
			self.assertEqual(['all'], seen)
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		self.assertEqual(9, len(CommandRegexBanSpecification.PROSE_REGEX_ALLOWLIST))
		self.assertNotIn(('scripts/Df/Harness/Gate/ExternalWriteGate.py', 'EXTERNAL_WRITE_INTENT_RE'), CommandRegexBanSpecification.PROSE_REGEX_ALLOWLIST)
		bad = (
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
		for src in bad:
			self.assertTrue(CommandRegexBanSpecification.evaluate_source(src, rel_path='scripts/Df/Harness/Gate/Sample.py'), src)
		allowed = 'import re\nclass BatchSynthesisGate:\n\t__WRITE_CALL_RE = re.compile(r"\\b(?:write_text|write_bytes|open\\s*\\()\\b")\n'
		self.assertEqual([], CommandRegexBanSpecification.evaluate_source(allowed, rel_path='scripts/Df/Harness/Gate/BatchSynthesisGate.py'))
		self.assertTrue(CommandRegexBanSpecification.evaluate_source(allowed.replace('__WRITE_CALL_RE', '__OTHER_RE'), rel_path='scripts/Df/Harness/Gate/BatchSynthesisGate.py'))
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		root = self._tmp_root('t5')
		fp = root / 'scripts/Df/Harness/Gate/Clean.py'
		fp.parent.mkdir(parents=True)
		fp.write_text('def ok() -> int:\n\treturn 1\n', encoding='utf-8')
		self.assertEqual([], CommandRegexBanSpecification.scan_tree(root))
		fp.write_text('import shlex\n', encoding='utf-8')
		self.assertTrue(CommandRegexBanSpecification.scan_tree(root))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		self.assertIn('command_regex_ban', PreToolRegistry.BUILTIN_TOOLS_MANIFEST)
		self.assertIn('command_regex_ban', GateEnforcementPolicy.NON_WAIVABLE_PRE_TOOL_MODULES)
		self.assertFalse(GateEnforcementPolicy.can_defer_pre_tool_module('command_regex_ban'))
		gate = CommandRegexBanPreToolGate()
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		repo = self._tmp_root('t6')
		self.assertIsNone(gate.check('write_file', {'Path': str(repo / 'tests/tmp_ok.py'), 'Content': 'import shlex\n'}, {'cwd': str(repo)}))
		bad = repo / 'scripts/Df/Harness/Gate/BadTmp.py'
		self.assertIsNotNone(gate.check('write_file', {'Path': str(bad), 'Content': 'import shlex\n'}, {'cwd': str(repo)}))
		bad.parent.mkdir(parents=True)
		bad.write_text('import re\n_BAD = re.compile(r"df_github_issue\\.py\\s+create")\n', encoding='utf-8')
		self.assertTrue(any(('CommandRegexBanSpecification' in e for e in StagedGates(repo, ['scripts/Df/Harness/Gate/BadTmp.py'], use_index=False).verify())))
	# 2026-12-26 "Restore omitted code-rule gate and return-port tests": https://github.com/dmitry-ai/harness/issues/969
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
		repo = self._tmp_root('t7')
		cid, tk = ('11111111-2222-4333-8444-555555555555', 'b' * 40)
		pay = hook_pre_invocation_ops.dfh_format_turn_begin_message(repo, {'turn_key': tk, 'conversation_id': cid})
		msg = pay['injectSteps'][0]['systemMessage']['systemMessage']
		self.assertIn('answer_prepare_cmd=python "', msg)
		self.assertNotIn('-X lazy_imports=all', msg)
		self.assertEqual([], TurnBeginCommandSpecification.evaluate_message(pay, expected_turn_key=tk, expected_conversation_id=cid))
		bad_pay = {'injectSteps': [{'systemMessage': {'systemMessage': msg.replace('answer_prepare_cmd=python ', 'answer_prepare_cmd=python -X lazy_imports=all ')}}]}
		self.assertTrue(any(('-X' in e for e in TurnBeginCommandSpecification.evaluate_message(bad_pay, expected_turn_key=tk, expected_conversation_id=cid))))
	# 2026-12-27 "Eliminate sub-100ms test duration spikes in T14/T58/T59": https://github.com/dmitry-ai/harness/issues/1030
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		rel = 'scripts/Df/Harness/SampleGuardTarget.py'
		clean = '# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# @used-by unused\ndef ok(v: str) -> str:\n\treturn v\n'
		bad = '# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# @used-by unused\ndef _unquote(t: str) -> str:\n\treturn t[1:-1]\n'
		repo = self._tmp_root('t8')
		fp = repo / rel
		fp.parent.mkdir(parents=True, exist_ok=True)
		fp.write_text(bad, encoding='utf-8')
		with patch.object(Enforcement, 'git_index_text', return_value=clean), patch.object(Enforcement, 'git_head_text', return_value=clean):
			self.assertEqual([], SingleCodecAstVisitor.verify_staged(repo, [rel], use_index=True))
			self.assertEqual([], [e for e in StagedGates(repo, [rel], use_index=True).verify() if 'SingleCodecAstVisitor' in e])
	# 2026-12-30
	# "Inject freestyle Expert Charter in PreInvocation turn-begin formatting":
	# https://github.com/dmitry-ai/harness/issues/1303
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		repo, cid, tk = (self._tmp_root('t9'), '11111111-2222-4333-8444-555555555555', 'c' * 40)
		self.assertTrue(AspectPolicyPresenter.is_freestyle_res({'aspect_policy_digest': {'presets': ['freestyle']}}))
		self.assertFalse(AspectPolicyPresenter.is_freestyle_res({'aspect_policy_digest': {'presets': ['lite']}}))
		self.assertFalse(AspectPolicyPresenter.is_freestyle_res({}))
		fs_res = {'turn_key': tk, 'conversation_id': cid, 'similar_projects': ['peer/a'], 'aspect_policy_digest': {'presets': ['freestyle'], 'policy_sha256': 'a' * 64}}
		fs_msg = hook_pre_invocation_ops.dfh_format_turn_begin_message(repo, fs_res)['injectSteps'][0]['systemMessage']['systemMessage']
		self.assertIn(AspectPolicyPresenter.FREESTYLE_CHARTER, fs_msg)
		self.assertIn('aspect_policy=presets=freestyle', fs_msg)
		for omitted in ('active_worktrees=', 'similar_peers=', 'scratch_answer=', 'answer_prepare_cmd='):
			self.assertNotIn(omitted, fs_msg)
		std_msg = hook_pre_invocation_ops.dfh_format_turn_begin_message(repo, {'turn_key': tk, 'conversation_id': cid, 'similar_projects': ['peer/a']})['injectSteps'][0]['systemMessage']['systemMessage']
		self.assertIn('similar_peers=peer/a', std_msg)
		self.assertIn('answer_prepare_cmd=', std_msg)
		self.assertNotIn(AspectPolicyPresenter.FREESTYLE_CHARTER, std_msg)
	# 2026-12-30
	# "Inject freestyle Expert Charter in PreInvocation turn-begin formatting":
	# https://github.com/dmitry-ai/harness/issues/1303
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		repo, cid, tk = (self._tmp_root('t10'), '11111111-2222-4333-8444-555555555555', 'd' * 40)
		em_res = {'turn_key': tk, 'conversation_id': cid, 'aspect_policy_digest': {'presets': ['emergency', 'freestyle']}}
		self.assertFalse(AspectPolicyPresenter.is_freestyle_res(em_res))
		em_msg = hook_pre_invocation_ops.dfh_format_turn_begin_message(repo, em_res)['injectSteps'][0]['systemMessage']['systemMessage']
		self.assertIn('answer_prepare_cmd=', em_msg)
		self.assertNotIn(AspectPolicyPresenter.FREESTYLE_CHARTER, em_msg)
		for tok in ('DOC-*', 'FILE-3', 'first principles', 'Markdown tables', 'brevity', 'checklists', 'CHECKPOINT', '$TEMP or /tmp'):
			self.assertIn(tok, AspectPolicyPresenter.FREESTYLE_CHARTER)
		# 2026-12-31
		# "Update AspectPolicyPresenter FREESTYLE_CHARTER for unrestricted user freestyle mode":
		# https://github.com/dmitry-ai/harness/issues/1489
		self.assertNotIn('without editing tracked workspace files', AspectPolicyPresenter.FREESTYLE_CHARTER)
		self.assertIn('freestyle-enable', AspectPolicyPresenter.FREESTYLE_CHARTER)
	# 2026-12-30
	# "Inject ANALYTICAL_CHARTER in PreInvocation turn-begin formatting":
	# https://github.com/dmitry-ai/harness/issues/1349
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		repo, cid, tk = (self._tmp_root('t11'), '11111111-2222-4333-8444-555555555556', 'e' * 40)
		an_res = {'turn_key': tk, 'conversation_id': cid, 'similar_projects': ['peer/a'], 'aspect_policy_digest': {'presets': ['analytical'], 'policy_sha256': 'b' * 64}}
		self.assertTrue(AspectPolicyPresenter.is_analytical_res(an_res))
		self.assertFalse(AspectPolicyPresenter.is_analytical_res({'aspect_policy_digest': {'presets': ['analytical', 'emergency']}}))
		self.assertFalse(AspectPolicyPresenter.is_analytical_res({'aspect_policy_digest': {'presets': ['analytical', 'freestyle']}}))
		an_msg = hook_pre_invocation_ops.dfh_format_turn_begin_message(repo, an_res)['injectSteps'][0]['systemMessage']['systemMessage']
		self.assertIn(AspectPolicyPresenter.ANALYTICAL_CHARTER, an_msg)
		self.assertIn('aspect_policy=presets=analytical', an_msg)
		for omitted in ('active_worktrees=', 'similar_peers=', 'scratch_answer=', 'answer_prepare_cmd='):
			self.assertNotIn(omitted, an_msg)
	# 2026-12-30
	# "Inject resolved_journals telemetry into PreInvocation turn-begin messages":
	# https://github.com/dmitry-ai/harness/issues/1420
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		repo, cid, tk = (self._tmp_root('t12'), '11111111-2222-4333-8444-555555555557', 'f' * 40)
		for rel in ('ꙮ/≺/621–640', '🕮/ꙮM/≺/201–220', 'ꘖ/data/turns'):
			(repo / rel).mkdir(parents=True, exist_ok=True)
		(repo / 'ꙮ/≺/621–640/635.md').write_text('Plan 635', encoding='utf-8')
		(repo / '🕮/ꙮM/≺/201–220/217.md').write_text('Manual 217', encoding='utf-8')
		reqs = [{'text': 'Делай ꙮ.635, сверься с ꙮM.217 и NGP.ꙮM.49'}]
		pay = hook_pre_invocation_ops.dfh_format_turn_begin_message(repo, {'conversation_id': cid, 'requests': reqs, 'turn_key': tk})
		msg = pay['injectSteps'][0]['systemMessage']['systemMessage']
		self.assertIn('resolved_journals=ꙮ.635=', msg)
		self.assertIn('ꙮM.217=', msg)
		self.assertNotIn('NGP.ꙮM.49', msg)
		self.assertLess(msg.index('resolved_journals='), msg.index('scratch_answer='))
		self.assertEqual([], TurnBeginCommandSpecification.evaluate_message(pay, expected_turn_key=tk, expected_conversation_id=cid))
		(repo / f'ꘖ/data/turns/{tk}.json').write_text('{"requests":[{"text":"Смотри ꙮ.635"}]}', encoding='utf-8')
		fs_msg = hook_pre_invocation_ops.dfh_format_turn_begin_message(repo, {'aspect_policy_digest': {'presets': ['freestyle']}, 'conversation_id': cid, 'turn_key': tk})['injectSteps'][0]['systemMessage']['systemMessage']
		an_msg = hook_pre_invocation_ops.dfh_format_turn_begin_message(repo, {'aspect_policy_digest': {'presets': ['analytical']}, 'conversation_id': cid, 'turn_key': tk})['injectSteps'][0]['systemMessage']['systemMessage']
		self.assertIn('resolved_journals=ꙮ.635=', fs_msg.split(').')[0])
		self.assertIn('resolved_journals=ꙮ.635=', an_msg.split(').')[0])
	# 2026-12-30
	# "Inject resolved_journals telemetry into PreInvocation turn-begin messages":
	# https://github.com/dmitry-ai/harness/issues/1420
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		repo, cid, tk = (self._tmp_root('t13'), '11111111-2222-4333-8444-555555555558', 'a' * 40)
		for rel in ('custom_j/≺/1–20', 'ꘖ/data/turns'):
			(repo / rel).mkdir(parents=True, exist_ok=True)
		(repo / 'custom_j/≺/1–20/7.md').write_text('Custom 7', encoding='utf-8')
		st_rel = f'ꘖ/data/turns/{tk}.json'
		(repo / st_rel).write_text('{"journal":"custom_j","requests":[{"text":"Открой ꙮ.7"}]}', encoding='utf-8')
		msg = hook_pre_invocation_ops.dfh_format_turn_begin_message(repo, {'conversation_id': cid, 'state': st_rel, 'turn_key': tk})['injectSteps'][0]['systemMessage']['systemMessage']
		self.assertIn('resolved_journals=ꙮ.7=', msg)
		self.assertIn('custom_j/≺/1–20/7.md', msg)
		with patch.object(Path, 'is_symlink', return_value=True):
			sym_msg = hook_pre_invocation_ops.dfh_format_turn_begin_message(repo, {'conversation_id': cid, 'state': st_rel, 'turn_key': tk})['injectSteps'][0]['systemMessage']['systemMessage']
		self.assertNotIn('resolved_journals=', sym_msg)
		with patch.object(hook_pre_invocation_ops, 'dfh_project_paths', side_effect=RuntimeError('boom')):
			fb_msg = hook_pre_invocation_ops.dfh_format_turn_begin_message(repo, {'conversation_id': cid, 'turn_key': tk})['injectSteps'][0]['systemMessage']['systemMessage']
		self.assertIn('resolved_journals=ꙮ.7=', fb_msg)
	# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in duration-gate tests": https://github.com/dmitry-ai/harness/issues/1021
	# @used-by :meth:`T22.t10()`
	# @used-by :meth:`T22.t11()`
	# @used-by :meth:`T22.t12()`
	# @used-by :meth:`T22.t13()`
	# @used-by :meth:`T22.t3()`
	# @used-by :meth:`T22.t5()`
	# @used-by :meth:`T22.t6()`
	# @used-by :meth:`T22.t7()`
	# @used-by :meth:`T22.t8()`
	# @used-by :meth:`T22.t9()`
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		root.mkdir(parents=True, exist_ok=True)
		return root