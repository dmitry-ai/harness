# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Unify composite answer envelopes and completion checks on GateEngine":
# https://github.com/dmitry-ai/harness/issues/860
from __future__ import annotations
from pathlib import Path
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_CID = '55555555-5555-4555-8555-555555555555'
_TABLE = '| ColA | ColB |\n| --- | --- |\n| 1 | 2 |\n'
# @used-by :meth:`CompositeAnswerGateEngineTests.test_01_composite_segments_split_chat_reply_and_plan_artifact_preserving_line_numbers()`
# @used-by :meth:`CompositeAnswerGateEngineTests.test_02_independent_chat_reply_and_plan_artifact_waivers_in_doc4_and_link6()`
def _build_composite(chat_body: str, art_body: str, *, art_id: str='implementation_plan.md') -> str:
	from Df.Harness.Artifact.DeliverableEnvelopeCodec import DeliverableEnvelopeCodec
	from Df.Harness.Artifact.TurnArtifactDescriptor import TurnArtifactDescriptor
	art = TurnArtifactDescriptor(art_id, art_body, user_facing=True).to_dict()
	return DeliverableEnvelopeCodec.build(chat_body, [art])['composite_text']
# @used-by :mod:`unittest`
class CompositeAnswerGateEngineTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_composite_segments_split_chat_reply_and_plan_artifact_preserving_line_numbers(self) -> None:
		from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
		comp = _build_composite('# 1. Summary\n\nChat sentence.  \n', '# 1. Plan\n\nPlan sentence.  \n')
		segs = PlanDeliverableSpecification.split_composite_segments(comp)
		self.assertEqual(2, len(segs))
		self.assertEqual(('chat_reply', None), (segs[0]['surface'], segs[0]['segment_id']))
		self.assertEqual(('plan_artifact', 'implementation_plan.md'), (segs[1]['surface'], segs[1]['segment_id']))
		self.assertIn('Chat sentence.', segs[0]['text'])
		self.assertNotIn('Plan sentence.', segs[0]['text'])
		self.assertIn('Plan sentence.', segs[1]['text'])
		self.assertNotIn('Chat sentence.', segs[1]['text'])
		pairs = PlanDeliverableSpecification.composite_targets(comp)
		self.assertEqual([('chat_reply', None), ('plan_artifact', 'implementation_plan.md')], [(t.surface, t.segment_id) for t, _ in pairs])
	# @used-by :mod:`unittest`
	def test_02_independent_chat_reply_and_plan_artifact_waivers_in_doc4_and_link6(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
		from agent_tools.links import chat_reply_link_issues
		comp = _build_composite('# 1. Chat\n\n' + _TABLE, '# 1. Plan\n\n' + _TABLE)
		pol_chat = TurnAspectPolicy.from_dict({'effective': {'grants': {'doc4.markdown_table': ['chat_reply']}}, 'policy_sha256': 's-chat'})
		errs_chat = PlanDeliverableSpecification.evaluate_answer_aspects(comp, AspectCatalog.ANSWER_DOC4_ASPECT_IDS, policy=pol_chat)
		self.assertEqual(1, len(errs_chat), errs_chat)
		self.assertIn('[artifact implementation_plan.md line ', errs_chat[0])
		pol_art = TurnAspectPolicy.from_dict({'effective': {'grants': {'doc4.markdown_table': ['plan_artifact']}}, 'policy_sha256': 's-art'})
		errs_art = PlanDeliverableSpecification.evaluate_answer_aspects(comp, AspectCatalog.ANSWER_DOC4_ASPECT_IDS, policy=pol_art)
		self.assertEqual(1, len(errs_art), errs_art)
		self.assertFalse(errs_art[0].startswith('[artifact '))
		pol_both = TurnAspectPolicy.from_dict({'effective': {'grants': {'doc4.markdown_table': ['chat_reply', 'plan_artifact']}}, 'policy_sha256': 's-both'})
		self.assertEqual([], PlanDeliverableSpecification.evaluate_answer_aspects(comp, AspectCatalog.ANSWER_DOC4_ASPECT_IDS, policy=pol_both))
		bad_link = f'See [readme](file:///{WT_ROOT.as_posix()}/README.md).  \n'
		comp_l = _build_composite('# 1. Chat\n\n' + bad_link, '# 1. Plan\n\n' + bad_link)
		pol_l_chat = TurnAspectPolicy.from_dict({'effective': {'grants': {'link6.repo_blob': ['chat_reply']}}, 'policy_sha256': 's-l6'})
		l_errs = PlanDeliverableSpecification.evaluate_answer_aspects(comp_l, AspectCatalog.ANSWER_LINK6_ASPECT_IDS, policy=pol_l_chat, extra={'project_root': WT_ROOT})
		self.assertEqual(1, len(l_errs), l_errs)
		self.assertIn('[artifact implementation_plan.md', l_errs[0])
		cr_errs = chat_reply_link_issues(comp_l, root=WT_ROOT, policy=pol_l_chat)
		self.assertEqual(1, len(cr_errs), cr_errs)
		self.assertIn('[artifact implementation_plan.md', cr_errs[0])
	# @used-by :mod:`unittest`
	def test_03_resolve_answer_policy_and_o1_lazy_markdown_slop_without_substring_filter(self) -> None:
		from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
		from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository
		from Df.Harness.lib.hook_markdown_ops import dfh_markdown_slop_issues
		sys.modules.pop('Df.Harness.Aspect.Checks.Doc4MarkdownTableCheck', None)
		self.assertEqual([], dfh_markdown_slop_issues(_TABLE, allow_markdown_tables=True))
		self.assertNotIn('Df.Harness.Aspect.Checks.Doc4MarkdownTableCheck', sys.modules)
		self.assertTrue(dfh_markdown_slop_issues(_TABLE, allow_markdown_tables=False))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			turns = root / '\ua616/data/turns'
			turns.mkdir(parents=True)
			tk = 'stage3b-tk-1'
			(turns / f'{tk}.json').write_text(json.dumps({'conversation_id': _CID, 'key': tk, 'status': 'open'}), encoding='utf-8')
			TurnPolicyRepository.write_policy(turns, tk, {'effective': {'grants': {'doc4.markdown_table': ['plan_artifact']}}, 'policy_sha256': 's-pol', 'schema_version': 1}, conversation_id=_CID)
			pol = PlanDeliverableSpecification.resolve_answer_policy(root=root, conversation_id=_CID, turn_key=tk)
			self.assertIn('plan_artifact', pol.grants.get('doc4.markdown_table', ()))
			self.assertNotIn('chat_reply', pol.grants.get('doc4.markdown_table', ()))
			pol_state = PlanDeliverableSpecification.resolve_answer_policy(turn_state={'aspect_policy': {'effective': {'grants': {'link6.repo_blob': ['chat_reply']}}, 'policy_sha256': 's-st'}})
			self.assertIn('chat_reply', pol_state.grants.get('link6.repo_blob', ()))
	# @used-by :mod:`unittest`
	def test_04_hot_hook_transitive_budgets_clean_for_stage3b_expand(self) -> None:
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		targets = (
			'scripts/Df/Harness/Aspect/AspectCatalog.py',
			'scripts/Df/Harness/Aspect/Checks/Link6RepoBlobCheck.py',
			'scripts/Df/Harness/Gate/PlanDeliverableSpecification.py',
			'scripts/Df/Harness/Research/LinkAuditor.py',
			'scripts/Df/Harness/lib/hook_markdown_ops.py',
		)
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, targets))
if '__main__' == __name__:
	unittest.main()