# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement EvidenceIndexProvider and atomic ResponseAuditor aspect checks": https://github.com/dmitry-ai/harness/issues/875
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
# @used-by :meth:`ResponseAuditorAspectChecksTests.test_02_evidence_index_provider_ingests_once_across_all_six_atomic_checks()`
# @used-by :meth:`ResponseAuditorAspectChecksTests.test_03_turn_aspect_policy_waivers_skip_checks_and_skip_ingestion_when_all_waived()`
# @used-by :meth:`ResponseAuditorAspectChecksTests.test_05_project_root_key_none_root_guard_and_lazy_prepopulated_index_hydration()`
def _seed_grounding_project(base: Path) -> tuple[Path, str]:
	proj = base / 'proj'
	(proj / '\ua616/KB/Evidence/HTTP/obs1').mkdir(parents=True)
	(proj / '\ua616/KB/Evidence/HTTP/obs2').mkdir(parents=True)
	(proj / '\U0001f56e').mkdir(parents=True)
	(proj / '\ua616/project.json').write_text(json.dumps({'fs_version': 2, 'label': 'demo'}), encoding='utf-8')
	(proj / '\ua616/KB/Analysis.json').write_text(json.dumps({'sources': ['https://docs.example.com/guide']}), encoding='utf-8')
	(proj / '\ua616/KB/Evidence/HTTP/obs1/observation.json').write_text(json.dumps({'content_type': 'text/html', 'final_url': 'https://docs.example.com/guide', 'status': 200, 'url': 'https://docs.example.com/guide'}), encoding='utf-8')
	(proj / '\ua616/KB/Evidence/HTTP/obs1/response.bin').write_text('<html><head><title>Official Runtime Behavior Guide</title></head><body><p>Official guide explains verified runtime behavior in full detail here.</p></body></html>', encoding='utf-8')
	(proj / '\ua616/KB/Evidence/HTTP/obs2/observation.json').write_text(json.dumps({'content_type': 'text/html', 'final_url': 'https://vendor.example.org/page', 'status': 200, 'url': 'https://vendor.example.org/page'}), encoding='utf-8')
	(proj / '\ua616/KB/Evidence/HTTP/obs2/response.bin').write_text('<html><head><title>Apex Page</title></head><body><p>Apex page works cleanly.</p></body></html>', encoding='utf-8')
	(proj / 'source').mkdir(parents=True)
	(proj / 'source/notes.md').write_text('# Real Heading\nCount is 12 records.\n', encoding='utf-8')
	response = (
		'See [Completely Wrong Unrelated Title](https://docs.example.com/guide) with quote \u00abThis exact sentence is completely fabricated and absent from evidence\u00bb.  \n\n'
		'Also check [Uncaptured External Article](https://uncaptured.example.net/article) and https://www.vendor.example.org/page.  \n\n'
		'According to [notes.md](source/notes.md), the file reports 98765 records.  \n'
	)
	return (proj, response)
# @used-by :mod:`unittest`
class ResponseAuditorAspectChecksTests(unittest.TestCase):
	# 2026-12-24 "Switch ResponseAuditor onto GateEngine and EvidenceIndexProvider": https://github.com/dmitry-ai/harness/issues/876
	# @used-by :mod:`unittest`
	def test_01_aspect_catalog_registers_response_auditor_specs_lazily(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.Polarity import Polarity
		from Df.Harness.Aspect.Stage import Stage
		expected = frozenset({'kb1.url_membership', 'link.local_target', 'link5.non_www_policy', 'verify1.evidence_presence', 'verify1.link_title', 'verify1.quote_match'})
		self.assertEqual(expected, AspectCatalog.RESPONSE_AUDITOR_ASPECT_IDS)
		mods = ('Df.Harness.Aspect.Providers.EvidenceIndexProvider', 'Df.Harness.Aspect.Checks.Kb1UrlMembershipCheck', 'Df.Harness.Aspect.Checks.LinkLocalTargetCheck', 'Df.Harness.Aspect.Checks.Link5NonWwwPolicyCheck', 'Df.Harness.Aspect.Checks.Verify1EvidencePresenceCheck', 'Df.Harness.Aspect.Checks.Verify1LinkTitleCheck', 'Df.Harness.Aspect.Checks.Verify1QuoteMatchCheck')
		saved = {m: sys.modules.pop(m, None) for m in mods}
		try:
			reg = AspectCatalog.build_registry()
			for aid in expected:
				spec = reg.get(aid)
				self.assertIsNotNone(spec, aid)
				self.assertTrue(spec.waivable)
				self.assertEqual(Polarity.DEFAULT_ENFORCED, spec.polarity)
				self.assertIn(Stage.ANSWER_PREPARE, spec.stages)
			for m in mods:
				self.assertNotIn(m, sys.modules)
		finally:
			for m, mod in saved.items():
				if None is not mod:
					sys.modules[m] = mod
	# @used-by :mod:`unittest`
	def test_02_evidence_index_provider_ingests_once_across_all_six_atomic_checks(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Grounding.EvidenceBundleIngestor import EvidenceBundleIngestor
		with tempfile.TemporaryDirectory() as td:
			proj, response = _seed_grounding_project(Path(td).resolve())
			touched = proj / 'draft.md'
			touched.write_text('According to [notes.md](source/notes.md), the count is 54321 records.  \n', encoding='utf-8')
			resp_all = response + '\n> [Guide](https://docs.example.com/guide) \u00abThis blockquote sentence is completely fabricated and absent from evidence\u00bb  \n'
			tgt, ctx = StageAdapter.for_answer_prepare(resp_all, extra={'requests': [], 'root': proj, 'touched_files': [str(touched)]})
			engine = GateEngine(AspectCatalog.sub_registry(AspectCatalog.RESPONSE_AUDITOR_ASPECT_IDS))
			real_ingest = EvidenceBundleIngestor.ingest
			with patch.object(EvidenceBundleIngestor, 'ingest', autospec=True, side_effect=real_ingest) as m_ing:
				res = engine.evaluate(Stage.ANSWER_PREPARE, tgt, ctx)
			self.assertEqual(1, m_ing.call_count)
			ids = {v.aspect_id for v in res['violations']}
			self.assertEqual(AspectCatalog.RESPONSE_AUDITOR_ASPECT_IDS, ids)
			msgs = [v.message for v in res['violations']]
			self.assertTrue(any(('KB-1 / KB-3:' in m for m in msgs)))
			self.assertTrue(any(('LINK-5:' in m for m in msgs)))
			self.assertTrue(any(('contradicts saved observation title' in m for m in msgs)))
			self.assertTrue(any(('is absent from the saved observation' in m for m in msgs)))
			self.assertTrue(any(('has no saved observation' in m for m in msgs)))
	# @used-by :mod:`unittest`
	def test_03_turn_aspect_policy_waivers_skip_checks_and_skip_ingestion_when_all_waived(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		from Df.Harness.Grounding.EvidenceBundleIngestor import EvidenceBundleIngestor
		with tempfile.TemporaryDirectory() as td:
			proj, response = _seed_grounding_project(Path(td).resolve())
			engine = GateEngine(AspectCatalog.sub_registry(AspectCatalog.RESPONSE_AUDITOR_ASPECT_IDS))
			part_pol = TurnAspectPolicy.from_dict({'effective': {'grants': {'kb1.url_membership': ['chat_reply'], 'link5.non_www_policy': ['chat_reply']}, 'restrictions': {}}})
			tgt1, ctx1 = StageAdapter.for_answer_prepare(response, extra={'requests': [], 'root': proj}, policy=part_pol)
			res1 = engine.evaluate(Stage.ANSWER_PREPARE, tgt1, ctx1, policy=part_pol)
			ids1 = {v.aspect_id for v in res1['violations']}
			self.assertEqual({'link.local_target', 'verify1.evidence_presence', 'verify1.link_title', 'verify1.quote_match'}, ids1)
			all_grants = {aid: ['chat_reply'] for aid in AspectCatalog.RESPONSE_AUDITOR_ASPECT_IDS}
			full_pol = TurnAspectPolicy.from_dict({'effective': {'grants': all_grants, 'restrictions': {}}})
			tgt2, ctx2 = StageAdapter.for_answer_prepare(response, extra={'requests': [], 'root': proj}, policy=full_pol)
			with patch.object(EvidenceBundleIngestor, 'ingest', autospec=True) as m_ing:
				res2 = engine.evaluate(Stage.ANSWER_PREPARE, tgt2, ctx2, policy=full_pol)
			self.assertEqual(0, len(res2['violations']))
			self.assertEqual(0, m_ing.call_count)
	# @used-by :mod:`unittest`
	def test_04_hot_hook_budgets_preserved_with_stage5a1_specs(self) -> None:
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, ('scripts/Df/Harness/Aspect/AspectCatalog.py',)))
	# @used-by :mod:`unittest`
	def test_05_project_root_key_none_root_guard_and_lazy_prepopulated_index_hydration(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Providers.EvidenceIndexProvider import EvidenceIndexProvider
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		engine = GateEngine(AspectCatalog.sub_registry(AspectCatalog.RESPONSE_AUDITOR_ASPECT_IDS))
		with tempfile.TemporaryDirectory() as td:
			proj, response = _seed_grounding_project(Path(td).resolve())
			tgt1, ctx1 = StageAdapter.for_answer_prepare(response, extra={'project_root': proj, 'requests': []})
			res1 = engine.evaluate(Stage.ANSWER_PREPARE, tgt1, ctx1)
			self.assertEqual(AspectCatalog.RESPONSE_AUDITOR_ASPECT_IDS, {v.aspect_id for v in res1['violations']})
			lazy_idx = EvidenceIndexProvider(proj, response)
			tgt2, ctx2 = StageAdapter.for_answer_prepare(response, extra={'evidence_index': lazy_idx})
			res2 = engine.evaluate(Stage.ANSWER_PREPARE, tgt2, ctx2)
			self.assertEqual(AspectCatalog.RESPONSE_AUDITOR_ASPECT_IDS, {v.aspect_id for v in res2['violations']})
			tgt3, ctx3 = StageAdapter.for_answer_prepare('See [External Guide](https://example.com/guide).  \n', extra={})
			res3 = engine.evaluate(Stage.ANSWER_PREPARE, tgt3, ctx3)
			self.assertEqual(0, len(res3['violations']))
if '__main__' == __name__:
	unittest.main()