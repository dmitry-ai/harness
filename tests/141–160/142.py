# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.Checks.Verify1LocalNumbersCheck import Verify1LocalNumbersCheck as _warm_v1
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Grounding.LocalSourceAuditor import LocalSourceAuditor as _warm_lsa
from Df.Harness.lib.grounding import dfh_markdown_parser
from agent_tools import path_registry as _warm_pr
import tempfile
import unittest
# 2026-12-29
# "Align cross-platform plan_artifact surface classification on PRE_TOOL":
# https://github.com/dmitry-ai/harness/issues/1278
# @used-by :mod:`unittest`
class T142(unittest.TestCase):
	_CID = '11111111-2222-3333-4444-555555555555'
	_WARM = (AspectCatalog.sub_registry(AspectCatalog.MARKDOWN_ASPECT_IDS), dfh_markdown_parser(), _warm_v1, _warm_lsa, _warm_pr.project_paths(Path('.'), exact_root=True))
	# 2026-12-29
	# "Align cross-platform plan_artifact surface classification on PRE_TOOL":
	# https://github.com/dmitry-ai/harness/issues/1278
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		plans = (f'C:/ag/brain/{self._CID}/implementation_plan.md', f'C:/ag/brain/{self._CID}/sub/design.md', 'C:/repo/.opencode/plans/p.md', 'C:/repo/.opencode/artifacts/a.md', 'C:/repo/.opencode/implementation_plan.md', 'C:/repo/.opencode/plan.md', 'C:/repo/.opencode/walkthrough.md', 'C:/repo/🕮/Plans/2026/a.md', 'C:/repo/plans/p.md')
		for p in plans:
			self.assertEqual('plan_artifact', StageAdapter.infer_surface(p), p)
		non_plans = (f'C:/ag/brain/{self._CID}/task.md', f'C:/ag/brain/{self._CID}/implementation_plan.resolved.md', f'C:/ag/brain/{self._CID}/.system_generated/log.md', f'C:/ag/brain/{self._CID}/scratch/tmp.md', 'C:/repo/.opencode/notes.md', 'C:/repo/readme.md')
		for p in non_plans:
			self.assertEqual('markdown_file', StageAdapter.infer_surface(p), p)
		self.assertEqual('rule_file', StageAdapter.infer_surface('C:/repo/rules/04-statement-structure.md'))
		self.assertEqual('chat_reply', StageAdapter.infer_surface('C:/repo/ꘖ/data/scratch/answer-abc.md'))
	# 2026-12-29
	# "Align cross-platform plan_artifact surface classification on PRE_TOOL":
	# https://github.com/dmitry-ai/harness/issues/1278
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		spec = AspectCatalog.default_registry().get('verify1.local_numbers')
		self.assertIsNotNone(spec)
		assert None is not spec
		self.assertEqual(frozenset({'markdown_file', 'plan_artifact', 'rule_file'}), spec.allowed_surfaces)
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'source.md').write_text('Order 55110 has 12 rows.\n', encoding='utf-8')
			plan_p = root / '🕮/Plans/check.md'
			bad_md = 'See [source](../../source.md) showing 99999 rows.  \n'
			pay = {'cwd': str(root), 'toolCall': {'args': {'Content': bad_md, 'Path': str(plan_p)}, 'name': 'write_file'}}
			reg = AspectCatalog.sub_registry({'verify1.local_numbers'})
			tgt_enf, ctx_enf = StageAdapter.for_pre_tool(pay, raw_text=bad_md, extra={'project_root': str(root)}, policy=TurnAspectPolicy.empty())
			res_enf = GateEngine(reg).evaluate(Stage.PRE_TOOL, tgt_enf, ctx_enf)
			self.assertTrue('plan_artifact' == ctx_enf.target.surface and 'deny' == res_enf['decision'])
			waived = TurnAspectPolicy(grants={'verify1.local_numbers': frozenset({'plan_artifact'})})
			tgt_w, ctx_w = StageAdapter.for_pre_tool(pay, raw_text=bad_md, extra={'project_root': str(root)}, policy=waived)
			self.assertEqual('allow', GateEngine(reg).evaluate(Stage.PRE_TOOL, tgt_w, ctx_w)['decision'])
if '__main__' == __name__:
	unittest.main()