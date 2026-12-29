# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Harness.Git.DiffContractTokenExtractor import DiffContractTokenExtractor
from Df.Harness.Git.DiffPlanePuritySpecification import DiffPlanePuritySpecification
import atexit
import shutil
import tempfile
import unittest
# 2026-12-27
# "Strip comments from DiffPlanePuritySpecification contract tokens"
# https://github.com/dmitry-ai/harness/issues/1060
# @used-by :mod:`unittest`
class T86(unittest.TestCase):
	_TMP_ROOT = Path(tempfile.mkdtemp(prefix='df_t86_')).resolve()
	_REPO = _TMP_ROOT / 'repo'
	_REPO.mkdir(parents=True, exist_ok=True)
	(_REPO / '.git').mkdir(exist_ok=True)
	atexit.register(shutil.rmtree, _TMP_ROOT, True)
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		prod, doc = ('scripts/Df/Harness/Alpha/AlphaGate.py', 'rules/03-language-lexicon.md')
		hdr = '2026-12-27 "Update AlphaGate only when file must check": https://github.com/dmitry-ai/harness/issues/1060'
		p_old = 'class AlphaGate:\n\tdef run_check(self) -> bool:\n\t\treturn False\n'
		p_new = f'# {hdr}\nclass AlphaGate:\n\tdef run_check(self) -> bool:\n\t\t# only when file must check\n\t\treturn True\n'
		d_old = '# Lexicon\nUse single terms.\n'
		d_new = f'<!-- {hdr} -->\n# Lexicon\nApply guillemets only when file must check [ref](https://github.com/dmitry-ai/harness/issues/1060).\n'
		blobs = {f'HEAD:{prod}': p_old, f':{prod}': p_new, f'HEAD:{doc}': d_old, f':{doc}': d_new}
		with patch.object(GitBatchBlobReader, 'read_batch_text', return_value=blobs):
			errs = DiffPlanePuritySpecification.verify_staged(self._REPO, [prod, doc], use_index=True)
		self.assertEqual(1, len(errs))
		self.assertIn('UNRELATED_NORMATIVE_DOC_DIFF', errs[0])
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		prod, doc = ('scripts/Df/Harness/Alpha/common.py', 'rules/03-language-lexicon.md')
		p_old = "URL = 'https://github.com/dmitry-ai/harness/issues/1059'\nMSG = 'only when file must pass'\n"
		p_new = "URL = 'https://github.com/dmitry-ai/harness/issues/1060'\nMSG = 'only when file must fail'\n"
		d_old = '# Lexicon\nKeep prose concise.\n'
		d_new = '# Lexicon\nSee https://github.com/dmitry-ai/harness/issues/1060 only when file must fail in common prose.\n'
		blobs = {f'HEAD:{prod}': p_old, f':{prod}': p_new, f'HEAD:{doc}': d_old, f':{doc}': d_new}
		with patch.object(GitBatchBlobReader, 'read_batch_text', return_value=blobs):
			errs = DiffPlanePuritySpecification.verify_staged(self._REPO, [prod, doc], use_index=True)
		self.assertEqual(1, len(errs))
		self.assertIn('UNRELATED_NORMATIVE_DOC_DIFF', errs[0])
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		prod, doc = ('scripts/Df/Harness/Alpha/Parser.py', 'skills/df-github-issue/SKILL.md')
		p_old = "class Parser:\n\tdef check_scope(self) -> str:\n\t\treturn 'OLD_ERR'\n"
		p_new = "class Parser:\n\tdef check_scope(self) -> str:\n\t\treturn 'NEW_SCOPE_ERR'\n"
		d_old = '# Skill\nBaseline docs.\n'
		for d_new in ('# Skill\nDocument `Parser` contract.\n', '# Skill\nHandle `NEW_SCOPE_ERR` cleanly.\n', '# Skill\nInvoke `Parser.check_scope` on input.\n'):
			blobs = {f'HEAD:{prod}': p_old, f':{prod}': p_new, f'HEAD:{doc}': d_old, f':{doc}': d_new}
			with patch.object(GitBatchBlobReader, 'read_batch_text', return_value=blobs):
				self.assertEqual([], DiffPlanePuritySpecification.verify_staged(self._REPO, [prod, doc], use_index=True), d_new)
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		prod, doc = ('scripts/Df/Harness/Gate/AlphaGate.py', 'rules/03-language-lexicon.md')
		p_old = "from Df.Harness.Gate.BaseGate import BaseGate\nMSG = 'ok'\n"
		p_new = "from Df.Harness.Gate.AlphaHelper import AlphaHelper\nMSG = 'read-only non-empty utf-8'\n"
		d_old = '# Lexicon\nBaseline.\n'
		d_new = '# Lexicon\nKeep Harness read-only non-empty utf-8 prose consistent.\n'
		blobs = {f'HEAD:{prod}': p_old, f':{prod}': p_new, f'HEAD:{doc}': d_old, f':{doc}': d_new}
		with patch.object(GitBatchBlobReader, 'read_batch_text', return_value=blobs):
			errs = DiffPlanePuritySpecification.verify_staged(self._REPO, [prod, doc], use_index=True)
		self.assertEqual(1, len(errs))
		self.assertIn('UNRELATED_NORMATIVE_DOC_DIFF', errs[0])
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		cases = (
			('scripts/Df/Harness/Arch/Evaluator.py', 'class Evaluator:\n\tdef evaluate_gate(self) -> bool:\n\t\tr = True\n\t\tif self:\n\t\t\tr = False\n\t\treturn r\n', 'class Evaluator:\n\tdef evaluate_gate(self) -> bool:\n\t\tr = True\n\t\treturn r\n', 'skills/df-architecture/SKILL.md', '# Arch\nOld.\n', '# Arch\nUpdate `evaluate_gate()`.\n'),
			('scripts/Df/Harness/Issue/Service.py', 'class Service:\n\tdef run(self) -> int:\n\t\treturn 1\n', 'class Service:\n\tdef run(self) -> int:\n\t\treturn 2\n', 'skills/df-github-issue/SKILL.md', '# Issue\nOld.\n', '# Issue\nCall `Service` directly.\n'),
			('scripts/Df/Harness/Arch/Enforcement.py', 'class Enforcement:\n\tdef ok(self) -> bool:\n\t\tr = True\n\t\tr = False\n\t\treturn r\n', 'class Enforcement:\n\tdef ok(self) -> bool:\n\t\tr = True\n\t\tr = True\n\t\treturn r\n', 'references/code-formatting/issue-comments.md', '# Ref\nUse `<!--` spans.\n', '# Ref\nUse `<!--` spans.\nSee [Enforcement](../scripts/Df/Harness/Arch/Enforcement.py) and `Enforcement()`.\n<!-- 2026-12-27 "x": https://github.com/dmitry-ai/harness/issues/1060 -->\n'),
		)
		for prod, p_old, p_new, doc, d_old, d_new in cases:
			blobs = {f'HEAD:{prod}': p_old, f':{prod}': p_new, f'HEAD:{doc}': d_old, f':{doc}': d_new}
			with patch.object(GitBatchBlobReader, 'read_batch_text', return_value=blobs):
				self.assertEqual([], DiffPlanePuritySpecification.verify_staged(self._REPO, [prod, doc], use_index=True), prod)
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		prod, doc = ('scripts/shim/launcher.js', 'rules/03-language-lexicon.md')
		hdr = '2026-12-27 "Update AlphaGate only": https://github.com/dmitry-ai/harness/issues/1060'
		blobs = {f'HEAD:{prod}': 'const x = 1;\n', f':{prod}': f'// {hdr}\nconst x = 2;\n', f'HEAD:{doc}': '# Lexicon\nOld.\n', f':{doc}': f'<!-- {hdr} -->\n# Lexicon\nUpdated prose only.\n'}
		with patch.object(GitBatchBlobReader, 'read_batch_text', return_value=blobs):
			errs = DiffPlanePuritySpecification.verify_staged(self._REPO, [prod, doc], use_index=True)
		self.assertEqual(1, len(errs))
		self.assertIn('UNRELATED_NORMATIVE_DOC_DIFF', errs[0])
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		prod, doc = ('scripts/Df/Harness/Alpha/AlphaGate.py', 'references/code-formatting/programming/python.md')
		hdr = '2026-12-27 "Update AlphaGate only": https://github.com/dmitry-ai/harness/issues/1060'
		p_old = 'class AlphaGate:\n\tdef run(self) -> int:\n\t\treturn 1\n'
		p_new = f'# {hdr}\nclass AlphaGate:\n\tdef run(self) -> int:\n\t\treturn 2\n'
		d_old = 'Example `# @used-by :mod:`unittest`` and \\`code\\`.\nKeep prose tidy.\n'
		d_new = f'Example `# @used-by :mod:`unittest`` and \\`code\\`.\n<!-- {hdr} -->\nKeep unrelated prose tidy `ok`.\n'
		blobs = {f'HEAD:{prod}': p_old, f':{prod}': p_new, f'HEAD:{doc}': d_old, f':{doc}': d_new}
		with patch.object(GitBatchBlobReader, 'read_batch_text', return_value=blobs):
			errs = DiffPlanePuritySpecification.verify_staged(self._REPO, [prod, doc], use_index=True)
		self.assertEqual(1, len(errs))
		self.assertIn('UNRELATED_NORMATIVE_DOC_DIFF', errs[0])
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		cs_old = 'class Launcher {\n\tstatic string ResolvePython() { return @"C:\\py"; }\n\tconst int MaxShimDepth = 4;\n}\n'
		cs_new = 'class Launcher {\n\tstatic string ResolvePython() { return @"C:\\py"; }\n\tconst int MaxShimDepth = 5;\n}\n'
		doc = 'rules/03-language-lexicon.md'
		blobs = {'HEAD:scripts/shim/launcher.cs': cs_old, ':scripts/shim/launcher.cs': cs_new, f'HEAD:{doc}': '# R\nOld.\n', f':{doc}': '# R\nMentions `ResolvePython` unrelatedly.\n'}
		with patch.object(GitBatchBlobReader, 'read_batch_text', return_value=blobs):
			errs = DiffPlanePuritySpecification.verify_staged(self._REPO, ['scripts/shim/launcher.cs', doc], use_index=True)
		self.assertEqual(1, len(errs))
		self.assertIn('UNRELATED_NORMATIVE_DOC_DIFF', errs[0])
		sh_old = '#!/usr/bin/env bash\npython harness.py\n'
		sh_new = '#!/usr/bin/env bash\n# 2026-12-27 "Update": https://github.com/dmitry-ai/harness/issues/1060\npython harness.py --strict-mode\n'
		blobs_ok = {'HEAD:scripts/git_hooks/pre-commit': sh_old, ':scripts/git_hooks/pre-commit': sh_new, f'HEAD:{doc}': '# R\nOld.\n', f':{doc}': '# R\nPass `--strict-mode` to hook.\n'}
		with patch.object(GitBatchBlobReader, 'read_batch_text', return_value=blobs_ok):
			self.assertEqual([], DiffPlanePuritySpecification.verify_staged(self._REPO, ['scripts/git_hooks/pre-commit', doc], use_index=True))
	# 2026-12-27
	# "Strip comments from DiffPlanePuritySpecification contract tokens"
	# https://github.com/dmitry-ai/harness/issues/1060
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		cases = (
			('scripts/Df/Harness/Alpha/Cli.py', "FLAG = '--old'\n", "FLAG = '--pivot-builder'\n", 'skills/df-architecture/SKILL.md', '# S\nOld.\n', '# S\nPass `--pivot-builder`.\n'),
			('scripts/Df/Harness/Alpha/Gate.py', 'def _private_gate() -> int:\n\treturn 1\n', 'def _private_gate() -> int:\n\treturn 2\n', 'skills/df-architecture/SKILL.md', '# S\nOld.\n', '# S\nCalls `_private_gate`.\n'),
			('scripts/validate_links.py', 'X = 1\n', 'X = 2\n', 'rules/02-link-standards.md', '# L\nOld.\n', '# L\nRun [validate_links.py](../scripts/validate_links.py).\n'),
		)
		for prod, p_old, p_new, doc, d_old, d_new in cases:
			blobs = {f'HEAD:{prod}': p_old, f':{prod}': p_new, f'HEAD:{doc}': d_old, f':{doc}': d_new}
			with patch.object(GitBatchBlobReader, 'read_batch_text', return_value=blobs):
				self.assertEqual([], DiffPlanePuritySpecification.verify_staged(self._REPO, [prod, doc], use_index=True), prod)
	# 2026-12-28
	# "Extract enclosing module and class multiline AST assignments in DiffContractTokenExtractor":
	# https://github.com/dmitry-ai/harness/issues/1172
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		src = 'MOD_CONST = (\n\t"a",\n\t"b",\n)\nANN_MAP: dict[str, int] = {\n\t"k": 1,\n}\nclass Config:\n\tCLS_TUPLE = (\n\t\t"x",\n\t)\n\tCLS_ANN: tuple[str, ...] = (\n\t\t"y",\n\t)\n\tdef run(self) -> None:\n\t\tlocal_map = {\n\t\t\t"z": 2,\n\t\t}\n'
		self.assertIn('MOD_CONST', DiffContractTokenExtractor.ast_defs_on_lines(src, {3}))
		self.assertIn('ANN_MAP', DiffContractTokenExtractor.ast_defs_on_lines(src, {6}))
		self.assertIn('CLS_TUPLE', DiffContractTokenExtractor.ast_defs_on_lines(src, {10}))
		self.assertIn('CLS_ANN', DiffContractTokenExtractor.ast_defs_on_lines(src, {13}))
		local_toks = DiffContractTokenExtractor.ast_defs_on_lines(src, {17})
		self.assertNotIn('local_map', local_toks)
		self.assertIn('Config', local_toks)
	# 2026-12-28
	# "Extract enclosing module and class multiline AST assignments in DiffContractTokenExtractor":
	# https://github.com/dmitry-ai/harness/issues/1172
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		prod, doc = ('scripts/Df/Harness/Alpha/Policies.py', 'rules/08-execution-and-tools.md')
		p_old = 'HOOK_TRANSITIVE_POLICIES: dict[str, int] = {\n\t"a": 1,\n}\n'
		p_new = 'HOOK_TRANSITIVE_POLICIES: dict[str, int] = {\n\t"a": 1,\n\t"b": 2,\n}\n'
		d_old = '# Execution\nBaseline.\n'
		d_new = '# Execution\nUpdate `HOOK_TRANSITIVE_POLICIES` budget.\n'
		blobs = {f'HEAD:{prod}': p_old, f':{prod}': p_new, f'HEAD:{doc}': d_old, f':{doc}': d_new}
		with patch.object(GitBatchBlobReader, 'read_batch_text', return_value=blobs):
			self.assertEqual([], DiffPlanePuritySpecification.verify_staged(self._REPO, [prod, doc], use_index=True))
	# 2026-12-29
	# "Resolve JS and PHP test-to-production imports in DiffPlanePuritySpecification":
	# https://github.com/dmitry-ai/harness/issues/1234
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		js_p, js_t, js_bad = ('Multi-Account/update-guard.js', 'Multi-Account/launcher.test.js', 'Folders/other.test.js')
		blobs = {f'HEAD:{js_p}': 'const a = 1;\n', f':{js_p}': 'const a = 2;\n', f'HEAD:{js_t}': 'const g = require("./update-guard");\n', f':{js_t}': 'const g = require("./update-guard");\nassert.ok(g);\n', f'HEAD:{js_bad}': 'const x = require("./folders");\n', f':{js_bad}': 'const x = require("./folders");\nassert.ok(x);\n'}
		extra = {'HEAD:src/utils/index.js': 'export const a = 1;\n', ':src/utils/index.js': 'export const a = 2;\n', 'HEAD:src/Button.tsx': 'export const B = 1;\n', ':src/Button.tsx': 'export const B = 2;\n', 'HEAD:index.js': 'module.exports = 1;\n', ':index.js': 'module.exports = 2;\n', 'HEAD:index.test.js': 'const x = require(".");\n', ':index.test.js': 'const x = require(".");\nassert.ok(x);\n', 'HEAD:test/ui.test.tsx': 'import "../src/utils";\nimport {B} from "../src/Button";\nrequire("..");\n', ':test/ui.test.tsx': 'import "../src/utils";\nimport {B} from "../src/Button";\nrequire("..");\nassert.ok(B);\n'}
		php_p, php_t = ('Model/Config/Source/Status.php', 'Test/Unit/StatusTest.php')
		php_b = {f'HEAD:{php_p}': '<?php namespace NGP\\Core\\Model\\Config\\Source; class Status {function a(){return 1;}}\n', f':{php_p}': '<?php namespace NGP\\Core\\Model\\Config\\Source; class Status {function a(){return 2;}}\n', f'HEAD:{php_t}': '<?php use function NGP\\Core\\Model\\Config\\Source\\Status;\n', f':{php_t}': '<?php use function NGP\\Core\\Model\\Config\\Source\\Status;\nself::assertSame(2, Status());\n'}
		with patch.object(GitBatchBlobReader, 'read_batch_text', return_value={**blobs, **extra}):
			self.assertEqual([], DiffPlanePuritySpecification.verify_staged(self._REPO, [js_p, js_t], use_index=True))
			self.assertEqual([], DiffPlanePuritySpecification.verify_staged(self._REPO, ['src/utils/index.js', 'src/Button.tsx', 'index.js', 'index.test.js', 'test/ui.test.tsx'], use_index=True))
			self.assertTrue(any(('UNRELATED_TEST_REFACTOR_DIFF' in e for e in DiffPlanePuritySpecification.verify_staged(self._REPO, [js_p, js_bad], use_index=True))))
		with patch.object(GitBatchBlobReader, 'read_batch_text', return_value=php_b):
			self.assertEqual([], DiffPlanePuritySpecification.verify_staged(self._REPO, [php_p, php_t], use_index=True))
if '__main__' == __name__:
	unittest.main()