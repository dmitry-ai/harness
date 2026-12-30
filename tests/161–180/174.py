# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.Checks.Code1CanonicalTermCasingCheck import Code1CanonicalTermCasingCheck
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Gate.CanonicalTermCasingSpecification import CanonicalTermCasingSpecification
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Tdd.Enforcement import Enforcement
from pathlib import Path
from unittest.mock import patch
import tempfile
import unittest
# 2026-12-30
# "Enforce canonical technical term casing across all languages":
# https://github.com/dmitry-ai/harness/issues/1345
class T174(unittest.TestCase):
	# 2026-12-30
	# "Enforce canonical technical term casing across all languages":
	# https://github.com/dmitry-ai/harness/issues/1345
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		bad_gql = 'Graph' + 'Ql'
		bad_gh = 'Git' + 'hub'
		bad_ws = 'Web' + 'socket'
		bad_ps = 'Power' + 'shell'
		self.assertTrue(CanonicalTermCasingSpecification.violations(f'Framework/Test/Log/Handler/{bad_gql}.php', f'<?php\nfinal class {bad_gql} {{}}'))
		self.assertTrue(CanonicalTermCasingSpecification.violations(f'scripts/{bad_gh}Client.py', f'class {bad_gh}Client:\n\tpass\n'))
		self.assertTrue(CanonicalTermCasingSpecification.violations(f'web/js/{bad_ws}Adapter.js', f'class {bad_ws}Adapter {{}}\n'))
		self.assertTrue(CanonicalTermCasingSpecification.violations(f'src/{bad_ps}Runner.java', f'class {bad_ps}Runner {{}}\n'))
		self.assertEqual([], CanonicalTermCasingSpecification.violations('GraphQL/Log/Handler.php', '<?php\nfinal class Handler {}'))
		self.assertEqual([], CanonicalTermCasingSpecification.violations('scripts/GitHubClient.py', 'class GitHubClient:\n\tpass\n'))
	# 2026-12-30
	# "Enforce canonical technical term casing across all languages":
	# https://github.com/dmitry-ai/harness/issues/1345
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		vendor_php = '<?php\nnamespace Df\\GraphQL;\nuse Magento\\GraphQl\\Helper\\Query\\Logger\\LogData;\nuse Magento\\DirectoryGraphQl\\Controller\\HttpHeaderProcessor\\CurrencyProcessor;\nuse Magento\\StoreGraphQl\\Controller\\HttpHeaderProcessor\\StoreProcessor;\nuse Magento\\GraphQlCache\\Controller\\Plugin\\GraphQl;\nfinal class Handler { const K = "DF_GRAPHQL_LOG_ALL"; function f():string {return "etc/graphql/di.xml";} }'
		vendor_xml = "<config><module name='Df_GraphQL'><sequence><module name='Magento_GraphQl'/></sequence></module></config>"
		lower_py = 'def df_github_issue(graphql_url: str) -> str:\n\treturn "https://example.com/' + 'Graph' + 'Ql"\n'
		self.assertEqual([], CanonicalTermCasingSpecification.violations('GraphQL/Log/Handler.php', vendor_php))
		self.assertEqual([], CanonicalTermCasingSpecification.violations('GraphQL/etc/module.xml', vendor_xml))
		self.assertEqual([], CanonicalTermCasingSpecification.violations('scripts/tool.py', lower_py))
	# 2026-12-30
	# "Enforce canonical technical term casing across all languages":
	# https://github.com/dmitry-ai/harness/issues/1345
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		one = f"class {'Git' + 'hub'}Client:\n\tpass\n"
		two = one + f"class {'Power' + 'shell'}Runner:\n\tpass\n"
		_, ctx = StageAdapter.for_git_staged('scripts/a.py', one, baseline_text=one, surface='code_file')
		self.assertEqual((), Code1CanonicalTermCasingCheck().evaluate(ctx))
		_, ctx2 = StageAdapter.for_git_staged('scripts/a.py', two, baseline_text=one, surface='code_file')
		res = Code1CanonicalTermCasingCheck().evaluate(ctx2)
		self.assertEqual(1, len(res))
		self.assertIn('PowerShell', res[0].message)
	# 2026-12-30
	# "Enforce canonical technical term casing across all languages":
	# https://github.com/dmitry-ai/harness/issues/1345
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		aid = Code1CanonicalTermCasingCheck.ASPECT_ID
		for ids in (AspectCatalog.PYTHON_CODE_STYLE_ASPECT_IDS, AspectCatalog.NON_PY_CODE_STYLE_ASPECT_IDS, AspectCatalog.GIT_STAGED_ASPECT_IDS):
			self.assertIn(aid, ids)
		eng = GateEngine(AspectCatalog.sub_registry(frozenset({aid})))
		tgt, ctx = StageAdapter.for_git_staged('web/app.ts', f"class {'Type' + 'script'}Helper {{}}\n", surface='code_file')
		out = eng.evaluate(Stage.GIT_STAGED, tgt, ctx)
		self.assertTrue(any(('TypeScript' in v.message for v in out['violations'])))
	# 2026-12-30
	# "Enforce canonical technical term casing across all languages":
	# https://github.com/dmitry-ai/harness/issues/1345
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		_, self_ctx = StageAdapter.for_git_staged('tests/161–180/171.py', "x = '" + 'Graph' + "Ql'\n", surface='code_file')
		self.assertEqual((), Code1CanonicalTermCasingCheck().evaluate(self_ctx))
		old_xml = f"<config><module name='Df_{'Graph' + 'Ql'}'/></config>"
		new_xml = old_xml + f"<module name='Df_{'Git' + 'hub'}'/>"
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / '.git').mkdir()
			with patch.object(Enforcement, 'git_head_text', return_value=old_xml):
				self.assertEqual([], NonPyCodeStyleSpecification(repo, 'etc/module.xml', old_xml).violations())
				errs = NonPyCodeStyleSpecification(repo, 'etc/module.xml', new_xml).violations()
				self.assertEqual(1, len(errs))
				self.assertIn('GitHub', errs[0])
	# 2026-12-30
	# "Enforce canonical technical term casing across all languages":
	# https://github.com/dmitry-ai/harness/issues/1345
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		cdp = 'const url = v.webSocketDebuggerUrl;\nconst g = graphQLClient;\n'
		bad = f"const x = {'graph' + 'Ql'}Client;\nconst y = {'my' + 'Sql'}Conn;\n"
		self.assertEqual([], CanonicalTermCasingSpecification.violations('web/cdp.js', cdp))
		self.assertEqual(2, len(CanonicalTermCasingSpecification.violations('web/bad.js', bad)))
		clean_py = '# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nx = 1\n'
		self.assertFalse(CanonicalTermCasingSpecification.has_suspect_token(clean_py))
		_, ctx = StageAdapter.for_git_staged('scripts/clean.py', clean_py, surface='code_file')
		self.assertEqual((), Code1CanonicalTermCasingCheck().evaluate(ctx))
if '__main__' == __name__:
	unittest.main()