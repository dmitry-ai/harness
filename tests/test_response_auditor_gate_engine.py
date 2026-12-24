# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Switch ResponseAuditor onto GateEngine and EvidenceIndexProvider": https://github.com/dmitry-ai/harness/issues/876
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :meth:`ResponseAuditorGateEngineTests.test_02_response_auditor_routes_through_gate_engine_and_honors_aspect_waivers()`
# @used-by :meth:`ResponseAuditorGateEngineTests.test_04_composite_deliverable_honors_independent_chat_reply_and_plan_artifact_waivers()`
def _seed_project(base: Path) -> tuple[Path, str]:
	proj = base / 'proj'
	(proj / '\ua616/KB/Evidence/HTTP/obs1').mkdir(parents=True)
	(proj / '\ua616/KB/Evidence/HTTP/obs2').mkdir(parents=True)
	(proj / '\U0001f56e').mkdir(parents=True)
	(proj / 'source').mkdir(parents=True)
	(proj / '\ua616/project.json').write_text(json.dumps({'fs_version': 2, 'label': 'demo'}), encoding='utf-8')
	(proj / '\ua616/KB/Analysis.json').write_text(json.dumps({'sources': ['https://docs.example.com/guide']}), encoding='utf-8')
	(proj / '\ua616/KB/Evidence/HTTP/obs1/observation.json').write_text(json.dumps({'content_type': 'text/html', 'final_url': 'https://docs.example.com/guide', 'status': 200, 'url': 'https://docs.example.com/guide'}), encoding='utf-8')
	(proj / '\ua616/KB/Evidence/HTTP/obs1/response.bin').write_text('<html><head><title>Official Runtime Behavior Guide</title></head><body><p>Official guide explains verified runtime behavior in full detail here.</p></body></html>', encoding='utf-8')
	(proj / '\ua616/KB/Evidence/HTTP/obs2/observation.json').write_text(json.dumps({'content_type': 'text/html', 'final_url': 'https://vendor.example.org/page', 'status': 200, 'url': 'https://vendor.example.org/page'}), encoding='utf-8')
	(proj / '\ua616/KB/Evidence/HTTP/obs2/response.bin').write_text('<html><head><title>Apex Page</title></head><body><p>Apex page works cleanly.</p></body></html>', encoding='utf-8')
	(proj / 'source/notes.md').write_text('# Real Heading\nCount is 12 records.\n', encoding='utf-8')
	response = (
		'See [Completely Wrong Unrelated Title](https://docs.example.com/guide) with quote \u00abThis exact sentence is completely fabricated and absent from evidence\u00bb.  \n\n'
		'Also check [Uncaptured External Article](https://uncaptured.example.net/article) and https://www.vendor.example.org/page.  \n\n'
		'According to [notes.md](source/notes.md), the file reports 98765 records.  \n'
	)
	return (proj, response)
# @used-by :mod:`unittest`
class ResponseAuditorGateEngineTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_stage_context_evidence_index_is_lazy_and_memoized(self) -> None:
		from Df.Harness.Aspect.Providers.EvidenceIndexProvider import EvidenceIndexProvider
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		_, ctx = StageAdapter.for_answer_prepare('Plain text reply.  \n')
		idx1 = ctx.evidence_index()
		idx2 = ctx.evidence_index()
		self.assertIsInstance(idx1, EvidenceIndexProvider)
		self.assertIs(idx1, idx2)
	# @used-by :mod:`unittest`
	def test_02_response_auditor_routes_through_gate_engine_and_honors_aspect_waivers(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Grounding.EvidenceBundleIngestor import EvidenceBundleIngestor
		from Df.Harness.Grounding.ResponseAuditor import ResponseAuditor
		with tempfile.TemporaryDirectory() as td:
			proj, response = _seed_project(Path(td).resolve())
			aud_full = ResponseAuditor(proj, response, [], skip_df_analysis=True)
			errs_full = aud_full.validate()
			self.assertTrue(any(('KB-1 / KB-3:' in e for e in errs_full)), errs_full)
			self.assertTrue(any(('LINK-5:' in e for e in errs_full)), errs_full)
			self.assertTrue(any(('contradicts saved observation title' in e for e in errs_full)), errs_full)
			self.assertTrue(any(('is absent from the saved observation' in e for e in errs_full)), errs_full)
			self.assertTrue(any(('has no saved observation' in e for e in errs_full)), errs_full)
			self.assertIn('https://docs.example.com/guide', aud_full.observed_urls)
			self.assertIn('vendor.example.org', aud_full.working_apex_hosts)
			part_state = {'aspect_policy': {'effective': {'grants': {'kb1.url_membership': ['chat_reply'], 'link5.non_www_policy': ['chat_reply']}, 'restrictions': {}}}}
			errs_part = ResponseAuditor(proj, response, [], turn_state=part_state, skip_df_analysis=True).validate()
			self.assertFalse(any(('KB-1 / KB-3:' in e for e in errs_part)), errs_part)
			self.assertFalse(any(('LINK-5:' in e for e in errs_part)), errs_part)
			self.assertTrue(any(('contradicts saved observation title' in e for e in errs_part)), errs_part)
			all_grants = {aid: ['chat_reply'] for aid in AspectCatalog.RESPONSE_AUDITOR_ASPECT_IDS}
			all_state = {'aspect_policy': {'effective': {'grants': all_grants, 'restrictions': {}}}}
			with patch.object(EvidenceBundleIngestor, 'ingest', autospec=True) as m_ing:
				errs_all = ResponseAuditor(proj, response, [], turn_state=all_state, skip_df_analysis=True).validate()
			self.assertEqual([], errs_all)
			self.assertEqual(0, m_ing.call_count)
	# @used-by :mod:`unittest`
	def test_03_response_auditor_delegation_surface_and_hot_hook_budgets_preserved(self) -> None:
		from Df.Harness.Grounding.ResponseAuditor import ResponseAuditor
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		self.assertFalse(hasattr(ResponseAuditor, '_ResponseAuditor__collect_observations'))
		self.assertFalse(hasattr(ResponseAuditor, '_ResponseAuditor__check_link5'))
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, ('scripts/Df/Harness/Aspect/StageContext.py', 'scripts/Df/Harness/Grounding/ResponseAuditor.py')))
	# @used-by :mod:`unittest`
	def test_04_composite_deliverable_honors_independent_chat_reply_and_plan_artifact_waivers(self) -> None:
		from Df.Harness.Artifact.DeliverableEnvelopeCodec import DeliverableEnvelopeCodec
		from Df.Harness.Artifact.TurnArtifactDescriptor import TurnArtifactDescriptor
		from Df.Harness.Grounding.ResponseAuditor import ResponseAuditor
		with tempfile.TemporaryDirectory() as td:
			proj, _ = _seed_project(Path(td).resolve())
			chat = 'See https://www.vendor.example.org/page for chat.  \n'
			plan = '# 1. Plan\n\nCheck https://www.vendor.example.org/page for plan.  \n'
			art = TurnArtifactDescriptor('implementation_plan.md', plan, user_facing=True).to_dict()
			comp = DeliverableEnvelopeCodec.build(chat, [art])['composite_text']
			chat_only = {'aspect_policy': {'effective': {'grants': {'link5.non_www_policy': ['chat_reply']}, 'restrictions': {}}}}
			errs_chat_waived = ResponseAuditor(proj, comp, [], turn_state=chat_only, skip_df_analysis=True).validate()
			link5_cw = [e for e in errs_chat_waived if 'LINK-5:' in e]
			self.assertEqual(1, len(link5_cw), errs_chat_waived)
			self.assertTrue(link5_cw[0].startswith('[artifact implementation_plan.md] '), link5_cw)
			plan_only = {'aspect_policy': {'effective': {'grants': {'link5.non_www_policy': ['plan_artifact']}, 'restrictions': {}}}}
			errs_plan_waived = ResponseAuditor(proj, comp, [], turn_state=plan_only, skip_df_analysis=True).validate()
			link5_pw = [e for e in errs_plan_waived if 'LINK-5:' in e]
			self.assertEqual(1, len(link5_pw), errs_plan_waived)
			self.assertFalse(link5_pw[0].startswith('[artifact '), link5_pw)
if '__main__' == __name__:
	unittest.main()