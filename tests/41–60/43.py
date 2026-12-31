# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Aspect.Checks.StagedAstGuardsCheck import StagedAstGuardsCheck
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Gate.CommandRegexBanPreToolGate import CommandRegexBanPreToolGate
from Df.Harness.Gate.NlParserBanSpecification import NlParserBanSpecification
from Df.Harness.Tdd.Enforcement import Enforcement
from Df.Harness.lib import hook_budget_ops
from agent_tools.gates import command_regex_ban
import tempfile
import unittest
# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
class T43(unittest.TestCase):
	_REL = 'scripts/Df/Harness/Gate/SampleNl.py'
	_WT = Path(__file__).resolve().parents[2]
	_WARM = (hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(_WT, [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]),)
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		bad = (
			'import spacy\n',
			'from nltk.tokenize import word_tokenize\n',
			'import pymorphy3 as pm\n',
			"import importlib\nmod = importlib.import_module('natasha')\n",
			"mod = __import__('langdetect')\n",
		)
		for src in bad:
			self.assertTrue(NlParserBanSpecification.evaluate_source(src, rel_path=self._REL), src)
			self.assertTrue(NlParserBanSpecification.evaluate_source(src, rel_path=self._REL, baseline_source=src), src)
		self.assertEqual([], NlParserBanSpecification.evaluate_source('import ast\nimport re\n', rel_path=self._REL))
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		bad = (
			"import re\n_P = re.compile(r'(?:\u0440\u0430\u0437\u0440\u0435\u0448|\u043e\u0442\u043a\u043b\u044e\u0447)\\s+\u0433\u0435\u0439\u0442')\n",
			"import re\n_P = re.compile(r'\\\\u043f\\\\u0440\\\\u043e\\\\u043f\\\\u0443\\\\u0441\\\\u0442')\n".replace('\\\\', '\\'),
			"import re\n_A = '\u0441\u0430\u043c ' + '\u0441\u0434\u0435\u043b\u0430\u0439'\n_P = re.compile(_A)\n",
			"from re import search as rs\ndef f(s):\n\treturn rs(r'\u0431\u0435\u0437\\s+\u0436\u0443\u0440\u043d\u0430\u043b\u0430', s)\n",
		)
		for src in bad:
			self.assertTrue(NlParserBanSpecification.evaluate_source(src, rel_path=self._REL), src)
		good = (
			"import re\n_CYR = re.compile(r'[\\u0400-\\u04FF]')\n",
			"import re\n_CYR2 = re.compile(r'[\u0410-\u042f\u0430-\u044f\u0401\u0451]+')\n",
			"import re\n_URL = re.compile(r'^https://github\\.com/[A-Za-z0-9_.-]+')\n",
		)
		for src in good:
			self.assertEqual([], NlParserBanSpecification.evaluate_source(src, rel_path=self._REL), src)
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		bad = (
			"import re\n_CONSENT_RE = re.compile(r'^ok$')\n",
			"import re\n_USER_INTENT_RE = re.compile(r'^go$')\n",
			"import re\n_OPT_OUT_RE = re.compile(r'^no$')\n",
			"import re\n_P = re.compile(r'(?i)(?:skip\\s+gate|disable\\s+gate|do\\s+not\\s+journal)')\n",
			"import re\ndef f(s):\n\treturn re.search(r'(?i)(?:please\\s+proceed|go\\s+ahead|turn\\s+off)', s)\n",
		)
		for src in bad:
			self.assertTrue(NlParserBanSpecification.evaluate_source(src, rel_path=self._REL), src)
		good = (
			"import re\n_ISSUE_RE = re.compile(r'^#\\d+$')\n",
			"import re\n_EXT_RE = re.compile(r'\\.(?:py|js|php)$')\n",
		)
		for src in good:
			self.assertEqual([], NlParserBanSpecification.evaluate_source(src, rel_path=self._REL), src)
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		bad = (
			"_INTENT_PHRASES = ('skip gate', 'disable gate')\n",
			"_WAIVER_KEYWORDS = frozenset({'\u0441\u0430\u043c \u0432\u0441\u0451 \u0441\u0434\u0435\u043b\u0430\u0439', '\u043e\u0442\u043a\u043b\u044e\u0447\u0438 \u043f\u0440\u043e\u0432\u0435\u0440\u043a\u0443'})\n",
			"def f(text: str) -> bool:\n\treturn any((p in text.lower() for p in ('\u0431\u0435\u0437 \u0436\u0443\u0440\u043d\u0430\u043b\u0430', '\u043d\u0435 \u043f\u0440\u043e\u0432\u0435\u0440\u044f\u0439')))\n",
		)
		for src in bad:
			self.assertTrue(NlParserBanSpecification.evaluate_source(src, rel_path=self._REL), src)
		good = (
			"_STAGES = ('PRE_TOOL', 'GIT_STAGED')\n",
			"_SURFACES = frozenset({'chat_reply', 'code_file'})\n",
		)
		for src in good:
			self.assertEqual([], NlParserBanSpecification.evaluate_source(src, rel_path=self._REL), src)
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		self.assertFalse(NlParserBanSpecification.is_target('scripts/Df/Harness/Gate/NlParserBanSpecification.py'))
		self.assertFalse(NlParserBanSpecification.is_target('tests/41\u201360/43.py'))
		self.assertTrue(NlParserBanSpecification.is_target(self._REL))
		legacy = "import re\n_OLD = re.compile(r'(?:\u0440\u0430\u0437\u0440\u0435\u0448|\u043e\u0442\u043a\u043b\u044e\u0447)')\n"
		self.assertEqual([], NlParserBanSpecification.evaluate_source(legacy + 'X = 1\n', rel_path=self._REL, baseline_source=legacy))
		added = legacy + "_NEW = re.compile(r'\u043f\u0440\u043e\u043f\u0443\u0441\u0442\u0438\u0442\u044c\\s+\u0433\u0435\u0439\u0442')\n"
		self.assertTrue(NlParserBanSpecification.evaluate_source(added, rel_path=self._REL, baseline_source=legacy))
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		bad = "import re\n_P = re.compile(r'(?i)(?:skip\\s+gate|disable\\s+gate)')\n"
		legacy = "import re\n_OLD = re.compile(r'\u0431\u0435\u0437\\s+\u0436\u0443\u0440\u043d\u0430\u043b\u0430')\n"
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / '.git').mkdir()
			fp = repo / self._REL
			fp.parent.mkdir(parents=True)
			fp.write_text(legacy, encoding='utf-8')
			gate = CommandRegexBanPreToolGate()
			with patch.object(Enforcement, 'git_head_text', return_value=None):
				self.assertIn('NlParserBanSpecification', str(gate.check('write_file', {'Path': str(fp), 'Content': bad}, {'cwd': str(repo)}) or ''))
			with patch.object(Enforcement, 'git_head_text', return_value=legacy):
				self.assertIsNone(gate.check('edit_file', {'Path': str(fp), 'Target': legacy, 'Replacement': legacy + 'Y = 2\n'}, {'cwd': str(repo)}))
				self.assertIn('NlParserBanSpecification', str(gate.check('edit_file', {'Path': str(fp), 'Target': legacy, 'Replacement': legacy + bad}, {'cwd': str(repo)}) or ''))
		_, ctx_bad = StageAdapter.for_git_staged(self._REL, bad, baseline_text=None)
		self.assertTrue(any(('NlParserBanSpecification' in v.message for v in StagedAstGuardsCheck().evaluate(ctx_bad))))
		_, ctx_ok = StageAdapter.for_git_staged(self._REL, legacy + 'Z = 3\n', baseline_text=legacy)
		self.assertEqual((), StagedAstGuardsCheck().evaluate(ctx_ok))
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		all_roots = [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]
		self.assertEqual([], hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(self._WT, all_roots))
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		base_re = "import re\n_OLD_RE = re.compile(r'\u0440\u0430\u0437\u0440\u0435\u0448|\u043e\u0442\u043a\u043b\u044e\u0447')\n"
		self.assertEqual([], NlParserBanSpecification.evaluate_source("import re\n_OLD_RE = re.compile(r'\u0440\u0430\u0437\u0440\u0435\u0448')\n", rel_path=self._REL, baseline_source=base_re))
		self.assertTrue(NlParserBanSpecification.evaluate_source("import re\n_OLD_RE = re.compile(r'\u0440\u0430\u0437\u0440\u0435\u0448|\u043e\u0442\u043a\u043b\u044e\u0447|\u043f\u0440\u043e\u043f\u0443\u0441\u0442\u0438')\n", rel_path=self._REL, baseline_source=base_re))
		base_ph = "_OLD_PHRASES = ('skip gate', 'disable gate')\n"
		self.assertEqual([], NlParserBanSpecification.evaluate_source("_OLD_PHRASES = ('skip gate',)\n", rel_path=self._REL, baseline_source=base_ph))
		self.assertTrue(NlParserBanSpecification.evaluate_source("_OLD_PHRASES = ('skip gate', 'disable gate', 'bypass gate')\n", rel_path=self._REL, baseline_source=base_ph))
		long_base = "import re\ndef f(s):\n\treturn re.search(r'" + ('x' * 85) + "|\u0440\u0430\u0437\u0440\u0435\u0448', s)\n"
		long_exp = long_base.replace('\u0440\u0430\u0437\u0440\u0435\u0448', '\u0440\u0430\u0437\u0440\u0435\u0448|\u043e\u0442\u043a\u043b\u044e\u0447\u0438')
		self.assertTrue(NlParserBanSpecification.evaluate_source(long_exp, rel_path=self._REL, baseline_source=long_base))
		self.assertTrue(NlParserBanSpecification.evaluate_source("import re\n_P = re.compile(r'(?i)(?:opt[- ]?out|bypass\\s+gate)')\n", rel_path=self._REL))
		self.assertTrue(NlParserBanSpecification.evaluate_source("import re\n_P = re.compile(r'\\[\u0440\u0430\u0437\u0440\u0435\u0448-\u043e\u0442\u043a\u043b\u044e\u0447\u0438\\]')\n", rel_path=self._REL))
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		bad = (
			"import re\n_P = re.compile(pattern=r'\u0440\u0430\u0437\u0440\u0435\u0448|\u043e\u0442\u043a\u043b\u044e\u0447\u0438 \u0433\u0435\u0439\u0442')\n",
			"import importlib\nimportlib.import_module(name='spacy')\n",
			"__import__(name='nltk')\n",
			"from importlib import import_module as im\nim('spacy')\n",
			"import re\n_A = '\u0440\u0430\u0437\u0440\u0435\u0448'\n_B = '\u043e\u0442\u043a\u043b\u044e\u0447\u0438'\n_P = re.compile(f'{_A}|{_B}')\n",
			"_INTENT_PHRASES = {'\u043e\u0442\u043a\u043b\u044e\u0447\u0438 \u0433\u0435\u0439\u0442': 'gate.tdd', '\u0431\u0435\u0437 \u0436\u0443\u0440\u043d\u0430\u043b\u0430': 'file3.journal_required'}\n",
		)
		for src in bad:
			self.assertTrue(NlParserBanSpecification.evaluate_source(src, rel_path=self._REL), src)
		good = (
			"import re\n_STATUS_RE = re.compile(r'^(?:approved|waived)$')\n",
			"import re\n_FLAG_RE = re.compile(r'^--(approve|confirm|bypass)$')\n",
		)
		for src in good:
			self.assertEqual([], NlParserBanSpecification.evaluate_source(src, rel_path=self._REL), src)
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		bad = "import re\n_P = re.compile(r'\u0440\u0430\u0437\u0440\u0435\u0448|\u043e\u0442\u043a\u043b\u044e\u0447\u0438 \u0433\u0435\u0439\u0442')\n"
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / '.git').mkdir()
			gdir = repo / 'scripts/Df/Harness/Gate'
			gdir.mkdir(parents=True)
			nested = repo / 'subpkg/scripts/tool.py'
			nested.parent.mkdir(parents=True)
			with patch.object(Enforcement, 'git_head_text', return_value=None):
				self.assertIn('NlParserBanSpecification', str(command_regex_ban.check('write_file', {'Path': 'Demo.py', 'Content': bad}, {'cwd': str(gdir)}) or ''))
				self.assertIsNone(CommandRegexBanPreToolGate().check('write_file', {'Path': str(nested), 'Content': bad}, {'cwd': str(repo)}))
				self.assertIn('NlParserBanSpecification', str(CommandRegexBanPreToolGate().check('write_file', {'Path': str(repo / 'Scripts/Case.py'), 'Content': bad}, {'cwd': str(repo)}) or ''))
	# 2026-12-26 "Enforce static AST ban on natural-language parsers in Harness": https://github.com/dmitry-ai/harness/issues/994
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		grp_base = "import re\n_P = re.compile(r'(?:\u0440\u0430\u0437\u0440\u0435\u0448|\u043e\u0442\u043a\u043b\u044e\u0447|\u043f\u0440\u043e\u043f\u0443\u0441\u0442\u0438)\\s+\u0433\u0435\u0439\u0442')\n"
		self.assertEqual([], NlParserBanSpecification.evaluate_source("import re\n_P = re.compile(r'(?:\u0440\u0430\u0437\u0440\u0435\u0448|\u043e\u0442\u043a\u043b\u044e\u0447)\\s+\u0433\u0435\u0439\u0442')\n", rel_path=self._REL, baseline_source=grp_base))
		self.assertEqual([], NlParserBanSpecification.evaluate_source("import re\n_P = re.compile(r'\u0440\u0430\u0437\u0440\u0435\u0448\\s+\u0433\u0435\u0439\u0442')\n", rel_path=self._REL, baseline_source=grp_base))
		cons_base = "import re\n_CONSENT_RE = re.compile(r'^(?:ok|yes|sure)$')\n"
		self.assertEqual([], NlParserBanSpecification.evaluate_source("import re\n_CONSENT_RE = re.compile(r'^(?:ok|yes)$')\n", rel_path=self._REL, baseline_source=cons_base))
		self.assertTrue(NlParserBanSpecification.evaluate_source("import re\n_CONSENT_RE = re.compile(r'^(?:ok|yes|sure|agreed)$')\n", rel_path=self._REL, baseline_source=cons_base))
		scoped_ok = "import re\ndef helper():\n\tpattern = '\u043f\u0440\u0438\u0432\u0435\u0442 \u043c\u0438\u0440'\n\treturn pattern\ndef match_user(pattern: str, text: str):\n\treturn re.search(pattern, text)\n"
		self.assertEqual([], NlParserBanSpecification.evaluate_source(scoped_ok, rel_path=self._REL))
		scoped_bad = "import re\ndef parse_intent(t):\n\tpat = r'\u0440\u0430\u0437\u0440\u0435\u0448|\u043e\u0442\u043a\u043b\u044e\u0447'\n\treturn re.search(pat, t)\ndef parse_id(t):\n\tpat = r'^#\\d+$'\n\treturn re.search(pat, t)\n"
		self.assertTrue(NlParserBanSpecification.evaluate_source(scoped_bad, rel_path=self._REL))
		self.assertTrue(NlParserBanSpecification.evaluate_source("import re\ndef f(ok, t):\n\tif ok:\n\t\treturn re.search(r'\u0440\u0430\u0437\u0440\u0435\u0448', t)\n\treturn None\n", rel_path=self._REL))
		self.assertEqual([], NlParserBanSpecification.evaluate_source('from .pattern import SomeHelper\n', rel_path=self._REL))
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		bad = (
			"import re\nclass G:\n\t__PAT = r'\u0434\u0430\u0432\u0430\u0439|\u0441\u0434\u0435\u043b\u0430\u0439'\n\t@classmethod\n\tdef run(cls, t):\n\t\treturn re.search(cls.__PAT, t)\n",
			"import re\nclass G:\n\t__PAT = r'\u0440\u0430\u0437\u0440\u0435\u0448|\u043e\u0442\u043a\u043b\u044e\u0447'\n\tdef run(self, t):\n\t\treturn re.search(self.__PAT, t)\n",
			"import re\nclass G:\n\t__PAT = r'\u043f\u0440\u043e\u043f\u0443\u0441\u0442'\ndef run(t):\n\treturn re.search(G.__PAT, t)\n",
			"import re\nA, B = (r'\u0440\u0430\u0437\u0440\u0435\u0448|\u043e\u0442\u043a\u043b\u044e\u0447', 1)\n_P = re.compile(A)\n",
			"import re\n_P = re.compile('|'.join(['\u0434\u0430\u0432\u0430\u0439', '\u0441\u0434\u0435\u043b\u0430\u0439']))\n",
			"import re\ndef f(t, pat=r'\u043f\u0440\u043e\u043f\u0443\u0441\u0442\u0438\\s+\u0433\u0435\u0439\u0442'):\n\treturn re.search(pat, t)\n",
			"import re\n@dec(re.compile(r'\u043e\u0442\u043a\u043b\u044e\u0447\u0438\\s+\u0433\u0435\u0439\u0442'))\ndef f():\n\treturn 1\n",
			"import regex as rx\ndef f(t):\n\treturn rx.search(r'\u0440\u0430\u0437\u0440\u0435\u0448|\u043e\u0442\u043a\u043b\u044e\u0447', t)\n",
			"import re\nclass G:\n\tdef __init__(self):\n\t\tself._consent_re = re.compile(r'^ok$')\n",
		)
		for src in bad:
			self.assertTrue(NlParserBanSpecification.evaluate_source(src, rel_path=self._REL), src)
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		bad = (
			"WORDS = ['\u0434\u0435\u043b\u0430\u0439', '\u0438\u0441\u043f\u0440\u0430\u0432\u044c']\ndef f(t):\n\treturn any((w in t for w in WORDS))\n",
			"class G:\n\t__W = ('\u0441\u0434\u0435\u043b\u0430\u0439 ', '\u0434\u0430\u0432\u0430\u0439 ')\n\tdef f(self, t):\n\t\treturn t.startswith(self.__W)\n",
			"def f(t):\n\treturn t.startswith(('\u0441\u0434\u0435\u043b\u0430\u0439 ', '\u0434\u0430\u0432\u0430\u0439 '))\n",
			"def f(t):\n\treturn t.endswith(('\u0431\u0435\u0437 \u0433\u0435\u0439\u0442\u043e\u0432', '\u0431\u0435\u0437 \u0436\u0443\u0440\u043d\u0430\u043b\u0430'))\n",
		)
		for src in bad:
			self.assertTrue(NlParserBanSpecification.evaluate_source(src, rel_path=self._REL), src)
		ok = (
			"def f(log):\n\treturn log.startswith(('\u041e\u0448\u0438\u0431\u043a\u0430:', '\u041f\u0440\u0435\u0434\u0443\u043f\u0440\u0435\u0436\u0434\u0435\u043d\u0438\u0435:'))\n",
			"LABELS = ('\u0421\u0442\u0430\u0442\u0443\u0441 \u043f\u0440\u043e\u0432\u0435\u0440\u043a\u0438', '\u0421\u0431\u043e\u0440\u043a\u0430 \u0437\u0430\u0432\u0435\u0440\u0448\u0435\u043d\u0430')\ndef f(log):\n\treturn any((lbl in log for lbl in LABELS))\n",
		)
		for src in ok:
			self.assertEqual([], NlParserBanSpecification.evaluate_source(src, rel_path=self._REL), src)
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		good = (
			"import re\ndef f(log_text):\n\treturn re.search(r'\u0421\u0442\u0430\u0442\u0443\u0441 \u043f\u0440\u043e\u0432\u0435\u0440\u043a\u0438', log_text)\n",
			"import re\n_OK = re.compile(r'\u0421\u0431\u043e\u0440\u043a\u0430 \u0437\u0430\u0432\u0435\u0440\u0448\u0435\u043d\u0430:\\s+\\d+')\n",
		)
		for src in good:
			self.assertEqual([], NlParserBanSpecification.evaluate_source(src, rel_path=self._REL), src)
		resolver_rel = 'scripts/Df/Harness/Gate/NlPatternResolver.py'
		self.assertEqual([], NlParserBanSpecification.evaluate_source((self._WT / resolver_rel).read_text(encoding='utf-8'), rel_path=resolver_rel))
	# 2026-12-27
	# "Decompose NlParserBanSpecification with pure AST NlPatternResolver":
	# https://github.com/dmitry-ai/harness/issues/1085
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		iso_ok = "import re\nclass G:\n\tdef helper(self):\n\t\tp = r'\u0434\u0430\u0432\u0430\u0439|\u0441\u0434\u0435\u043b\u0430\u0439'\n\t\treturn p\n\tdef set_pat(self, p: str):\n\t\tself._pat = p\n\tdef run(self, t):\n\t\treturn re.search(self._pat, t)\n"
		self.assertEqual([], NlParserBanSpecification.evaluate_source(iso_ok, rel_path=self._REL))
		bad = (
			"import re\nclass G:\n\t_pat: str | None = None\n\tdef run(self, t):\n\t\treturn re.search(self._pat, t)\n\tdef __init__(self):\n\t\tself._pat = r'\u0434\u0430\u0432\u0430\u0439|\u0441\u0434\u0435\u043b\u0430\u0439'\n",
			"import re\nclass G:\n\t__PAT = r'\u0434\u0430\u0432\u0430\u0439|\u0441\u0434\u0435\u043b\u0430\u0439'\n\tdef __init__(self, pat=None):\n\t\tif pat:\n\t\t\tself.__PAT = pat\n\tdef run(self, t):\n\t\treturn re.search(self.__PAT, t)\n",
			"import re\nclass G:\n\t__PAT = r'\u0434\u0430\u0432\u0430\u0439|\u0441\u0434\u0435\u043b\u0430\u0439'\n\tdef run(self, t, pat=__PAT):\n\t\treturn re.search(pat, t)\n",
			"import re\nclass G:\n\t__PAT = r'\u0434\u0430\u0432\u0430\u0439|\u0441\u0434\u0435\u043b\u0430\u0439'\n\tdef run(self, t, rx=re.compile(__PAT)):\n\t\treturn rx.search(t)\n",
			"import re\nif True:\n\t_PAT = r'\u0434\u0430\u0432\u0430\u0439|\u0441\u0434\u0435\u043b\u0430\u0439'\n\tdef run(t):\n\t\treturn re.search(_PAT, t)\n",
			"import re\nclass G:\n\tif True:\n\t\t__PAT = r'\u0434\u0430\u0432\u0430\u0439|\u0441\u0434\u0435\u043b\u0430\u0439'\n\tdef run(self, t):\n\t\treturn re.search(self.__PAT, t)\n",
			"import re\n_CONSENT_RE, _X = (re.compile(r'^ok$'), 1)\n",
			"_INTENT_PHRASES, _X = (('skip gate', 'disable gate'), 1)\n",
			"import re\n_X = _CONSENT_RE = re.compile(r'^ok$')\n",
			"import re\nclass G:\n\tpass\nG.__PAT = r'\u0434\u0430\u0432\u0430\u0439|\u0441\u0434\u0435\u043b\u0430\u0439'\ndef run(t):\n\treturn re.search(G.__PAT, t)\n",
		)
		for src in bad:
			self.assertTrue(NlParserBanSpecification.evaluate_source(src, rel_path=self._REL), src)
	# 2026-12-29
	# "Harden NlPatternResolver AST coverage in NlParserBanSpecification":
	# https://github.com/dmitry-ai/harness/issues/1215
	# @used-by :mod:`unittest`
	# @uses :class:`Df.Harness.Gate.NlPatternResolver.NlPatternResolver`
	def t16(self) -> None:
		bad = (
			"WORDS = ('делай', 'исправь')\ndef f(t):\n\tfor w in WORDS:\n\t\tif w in t:\n\t\t\treturn True\n\treturn False\n",
			"def f(t):\n\treturn t in ('сделай это', 'давай уже')\n",
			"WORDS = ('отключи гейт', 'без журнала')\ndef f(t):\n\treturn t not in WORDS\n",
			"import re\nclass Base:\n\t_PAT = r'разреш|отключ'\nclass Sub(Base):\n\tdef run(self, t):\n\t\treturn re.search(self._PAT, t)\n",
			"import re\n_S = re.search\ndef f(t):\n\treturn _S(r'разреш|отключ', t)\n",
			"import re\n_A = 'разреш'\n_B = 'отключ'\n_P = re.compile('{}|{}'.format(_A, _B))\n",
			"import re\n_A = 'разреш'\n_B = 'отключ'\n_P = re.compile('%s|%s' % (_A, _B))\n",
			"import re\n_P = re.compile('%(a)s|%(b)s' % {'a': 'разреш', 'b': 'отключ'})\n",
		)
		for src in bad:
			self.assertTrue(NlParserBanSpecification.evaluate_source(src, rel_path=self._REL), src)
	# 2026-12-29
	# "Harden NlPatternResolver AST coverage in NlParserBanSpecification":
	# https://github.com/dmitry-ai/harness/issues/1215
	# @used-by :mod:`unittest`
	def t17(self) -> None:
		good = (
			"import re\ndef f(line):\n\treturn re.search(r'^\\| Статус \\| Результат \\|$', line)\n",
			"import re\ndef f(line):\n\treturn re.search(r'Системный журнал синхронизирован', line)\n",
			"import re\ndef f(line):\n\treturn re.search(r'Операция отменена сервером', line)\n",
			"import re\ndef f(line):\n\treturn re.search(r'Гейт проверен успешно', line)\n",
			"def f(obj):\n\tx = '{0.attr}'.format(obj)\n\ty = '{0[key]}'.format(obj)\n\treturn x + y\n",
		)
		for src in good:
			self.assertEqual([], NlParserBanSpecification.evaluate_source(src, rel_path=self._REL), src)
		bad = (
			"import re\ndef f(t):\n\treturn re.search(r'без\\s+журнала', t)\n",
			"import re\ndef f(t):\n\treturn re.search(r'отмени\\s+проверку', t)\n",
			"import re\ndef f(t):\n\treturn re.search(r'исправь\\s+ошибку', t)\n",
			"import re\ndef f(t):\n\treturn re.search(r'продолжай\\s+работу', t)\n",
			"import re\ndef f(line):\n\treturn re.search(r'Статус\\\\|Результат', line)\n",
		)
		for src in bad:
			self.assertTrue(NlParserBanSpecification.evaluate_source(src, rel_path=self._REL), src)
	# 2026-12-31
	# "Decode printable Unicode escapes in NlParserBanSpecification ratchet signatures":
	# https://github.com/dmitry-ai/harness/issues/1510
	# @used-by :mod:`unittest`
	def t18(self) -> None:
		bs = chr(92)
		base = f"import re\n_P = re.compile(r'{bs}U00000434{bs}u0430{bs}u0432{bs}u0430{bs}u0439{bs}u2014|{bs}u0441{bs}u0434{bs}u0435{bs}u043b{bs}u0430{bs}u0439')\n"
		lit = "import re\n_P = re.compile(r'давай—|сделай')\n"
		added = "import re\n_P = re.compile(r'давай—|сделай|игнор')\n"
		even_ok = f"import re\n_P = re.compile(r'{bs}{bs}u0434авай')\n"
		even_base = f"import re\n_P = re.compile(r'давай|{bs}{bs}u0438гнор')\n"
		even_cand = f"import re\n_P = re.compile(r'давай|{bs}игнор')\n"
		ascii_sur = f"import re\n_P = re.compile(r'давай{bs}u007c{bs}ud800')\n"
		self.assertEqual([], NlParserBanSpecification.evaluate_source(lit, rel_path=self._REL, baseline_source=base))
		self.assertTrue(NlParserBanSpecification.evaluate_source(added, rel_path=self._REL, baseline_source=base))
		self.assertEqual([], NlParserBanSpecification.evaluate_source(even_ok, rel_path=self._REL))
		self.assertTrue(NlParserBanSpecification.evaluate_source(even_cand, rel_path=self._REL, baseline_source=even_base))
		self.assertTrue(NlParserBanSpecification.evaluate_source(ascii_sur, rel_path=self._REL))
		self.assertEqual([], NlParserBanSpecification.evaluate_source(ascii_sur, rel_path=self._REL, baseline_source=ascii_sur))
		self.assertEqual([], NlParserBanSpecification.evaluate_source(f"import re\n_P = re.compile(r'слово{bs}u007cтекст{bs}ud800')\n", rel_path=self._REL))
