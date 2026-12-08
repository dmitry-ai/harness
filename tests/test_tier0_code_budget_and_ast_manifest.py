# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import subprocess
import sys
import tempfile
import unittest
_REPO = Path(__file__).resolve().parents[1]
_SCRIPTS = _REPO / 'scripts'
if str(_SCRIPTS) not in sys.path:
	sys.path.insert(0, str(_SCRIPTS))
_PARENT = '11111111-1111-4111-8111-111111111111'
_ISSUE = 'https://github.com/dmitry-ai/harness/issues/602'
class Tier0CodeBudgetAndAstManifestTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_stdlib_layers_code_size_ops_and_hook_budget_ops_parity(self) -> None:
		from Df.Harness.Gate.CodeSizeAnalyzer import CodeSizeAnalyzer
		from Df.Harness.Gate.CodeSizeChecker import CodeSizeChecker
		from Df.Harness.Gate.HookStartupBudgetSpecification import HookStartupBudgetSpecification
		from Df.Harness.lib import code_size_ops, hook_budget_ops
		probe = (
			f'import json, sys; sys.path.insert(0, {str(_SCRIPTS)!r}); '
			'import Df.Harness.lib.code_size_ops, Df.Harness.lib.hook_budget_ops; '
			"bad = [m for m in sys.modules if (m.startswith(('Df.', 'agent_tools')) and m not in ('Df', 'Df.Harness', 'Df.Harness.lib', 'Df.Harness.lib.code_size_ops', 'Df.Harness.lib.hook_budget_ops'))]; "
			'print(json.dumps(sorted(bad)))'
		)
		proc = subprocess.run([sys.executable, '-c', probe], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=True)
		self.assertEqual([], json.loads(proc.stdout.strip()))
		sample = 'class Foo:\n\tdef run(self, x: int) -> int:\n\t\treturn x + 1\n'
		self.assertEqual(CodeSizeAnalyzer(sample).analyze(), code_size_ops.dfh_analyze_python_source(sample))
		self.assertEqual(CodeSizeChecker('scripts/foo.py', sample).check(), code_size_ops.dfh_check_python_budget('scripts/foo.py', sample, is_test=False))
		self.assertEqual(HookStartupBudgetSpecification.TARGET_RULES, hook_budget_ops.HOOK_TARGET_RULES)
		bad_hook = 'import Df.Harness.Arch.ReviewStore\n'
		self.assertEqual(HookStartupBudgetSpecification.evaluate_source('scripts/check_pre_invocation.py', bad_hook), hook_budget_ops.dfh_evaluate_hook_source('scripts/check_pre_invocation.py', bad_hook))
	# @used-by :mod:`unittest`
	def test_02_selected_spec_markdown_and_symbol_contract_active_filtering(self) -> None:
		from Df.Harness.Arch.SpecValidator import SpecValidator
		from Df.Harness.Arch.SymbolContractVerifier import SymbolContractVerifier
		md = (
			'## Framing\n'
			'```markdown\n'
			'### Fake Heading (Rejected)\n'
			'```\n'
			'### M-1 (Rejected)\n'
			'- **Pattern:** Adapter\n'
			'- **Participants:** `scripts/Df/Harness/Arch/SampleRo.py` (read-only), `scripts/Df/Harness/Arch/NewBad.py` (`One`, `Two`)\n'
			'- **Collaboration:** Calls `SampleRo.nonexistent_method` and sees https://example.org/uncollected-rejected\n'
			'### M-2 (Selected)\n'
			'- **Pattern:** Specification\n'
			'- **Category:** Behavioral\n'
			'- **Intent:** Check rules.\n'
			'- **Participants:** `scripts/Df/Harness/Arch/SampleRo.py` (read-only)\n'
			'- **Collaboration:** Calls `SampleRo.real_method`.\n'
			'- **Consequences:** Clean.\n'
			'### M-3 (Neutral)\n'
			'See https://docs.python.org/3/library/neutral-uncollected.html\n'
			'- **Pattern:** Strategy\n'
			'- **Participants:** `scripts/Df/Harness/Arch/IgnoredNeutral.py` (`IgnoredNeutral`)\n'
		)
		sel = SpecValidator.selected_spec_markdown(md)
		self.assertIn('Fake Heading (Rejected)', sel)
		self.assertIn('SampleRo.real_method', sel)
		self.assertNotIn('nonexistent_method', sel)
		self.assertNotIn('IgnoredNeutral', sel)
		self.assertNotIn('neutral-uncollected.html', sel)
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			ro = repo / 'scripts/Df/Harness/Arch/SampleRo.py'
			ro.parent.mkdir(parents=True)
			ro.write_text('class SampleRo:\n\tdef real_method(self) -> int:\n\t\treturn 1\n', encoding='utf-8')
			self.assertEqual([], SymbolContractVerifier.verify(repo, md, kind='design'))
	# @used-by :mod:`unittest`
	def test_03_preprepare_specless_code_diff_lazy_ratchet_and_ast_manifest(self) -> None:
		from Df.Harness.Arch.PrePrepareStaticGate import PrePrepareStaticGate
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Tdd.Enforcement import Enforcement as TddEnforcement
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, repo = (base / 'proj', base / 'repo')
			mod = repo / 'scripts/Df/Harness/Sample/ModA.py'
			mod.parent.mkdir(parents=True)
			mod.write_text('import json\nclass ModA:\n\tdef run(self) -> int:\n\t\treturn 1\n', encoding='utf-8')
			with patch.object(TddEnforcement, 'git_head_text', side_effect=AssertionError('compliant file must not shell out to git')):
				self.assertEqual([], PrePrepareStaticGate._PrePrepareStaticGate__filter_code_budgets('code_diff', repo, ['scripts/Df/Harness/Sample/ModA.py'], False))
			chk_ok = PrePrepareStaticGate.check('code_diff', spec_text=None, repo=repo, target_rels=['scripts/Df/Harness/Sample/ModA.py'], root=proj)
			self.assertTrue(chk_ok['valid'], chk_ok)
			prep = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=None, repo=repo, files=['scripts/Df/Harness/Sample/ModA.py'], issue_url=_ISSUE)
			pkg = json.loads((proj / prep['package']).read_text(encoding='utf-8'))
			self.assertIn('ast_manifest', pkg)
			m_info = pkg['ast_manifest']['scripts/Df/Harness/Sample/ModA.py']
			self.assertIn('ModA', m_info['classes'])
			self.assertGreater(m_info['file_sloc'], 0)
			hook_f = repo / 'scripts/check_pre_invocation.py'
			hook_f.write_text('from Df.Harness.Arch.ReviewStore import ReviewStore\n', encoding='utf-8')
			chk_hook = PrePrepareStaticGate.check('code_diff', spec_text=None, repo=repo, target_rels=['scripts/check_pre_invocation.py'], root=proj)
			self.assertFalse(chk_hook['valid'])
			self.assertTrue(any(('HookStartupBudgetSpecification' in v for v in chk_hook['violations'])))
			big_lines = ['class BigMod:', '\tdef huge(self) -> int:'] + [f'\t\tx{i} = {i}' for i in range(25)] + ['\t\treturn x0']
			big_f = repo / 'scripts/Df/Harness/Sample/BigMod.py'
			big_f.write_text('\n'.join(big_lines) + '\n', encoding='utf-8')
			with patch.object(TddEnforcement, 'git_head_text', return_value=None):
				chk_big = PrePrepareStaticGate.check('code_diff', spec_text=None, repo=repo, target_rels=['scripts/Df/Harness/Sample/BigMod.py'], root=proj)
			self.assertFalse(chk_big['valid'])
			self.assertTrue(any(('CODE-4' in v for v in chk_big['violations'])))
	# @used-by :mod:`unittest`
	def test_04_arch_protocol_documents_ast_manifest_and_forbids_manual_code4(self) -> None:
		from agent_tools import links
		import check_markdown_slop
		proto = _REPO / 'agents/arch-protocol.md'
		ptxt = proto.read_text(encoding='utf-8')
		self.assertIn('ast_manifest', ptxt)
		self.assertIn('CODE-1', ptxt)
		self.assertEqual([], links.validate_file(proto, local_anchors=True, readable_links=True))
		self.assertEqual([], check_markdown_slop.markdown_slop_issues(ptxt))
if '__main__' == __name__:
	unittest.main()
