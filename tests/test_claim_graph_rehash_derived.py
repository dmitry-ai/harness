# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Add topological ClaimGraph derived_from rehashing to save-analysis": https://github.com/dmitry-ai/harness/issues/633
from __future__ import annotations
from argparse import ArgumentParser
from copy import deepcopy
from pathlib import Path
from typing import override
import json
import sys
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.Analysis.ClaimGraph import ClaimGraph
from Df.Harness.lib.cli_domain_ops import OPERATION_HANDLERS
from Df.Harness.lib.cli_operation_defs import dfh_add_operation_parsers
from agent_tools.analysis import analysis_issues, save_analysis
from agent_tools.analysis_merge import save_merged_analysis
from agent_tools.claims import claim_digest, claim_index
from agent_tools.diagnostics import ValidationError
from agent_tools.evidence import evidence_issues
from test_agent_tools import TemporaryCase
from test_evidence_contract import claim_metadata, v3_analysis
_STALE_HASH = '0' * 64
# @used-by :meth:`ClaimGraphRehashDerivedTests.test_01_rehash_topological_multi_hop_intra_section_and_diamond()`
# @used-by :meth:`ClaimGraphRehashDerivedTests.test_03_save_analysis_rehash_derived_opt_in_and_default_reject()`
# @used-by :meth:`ClaimGraphRehashDerivedTests.test_05_cli_save_analysis_rehash_derived_flag_wiring()`
def _build_multi_hop_analysis(project: Path) -> dict:
	doc = v3_analysis(project)
	fact_root = doc['facts'][0]
	fact_derived = _derived_claim('F-DERIVED-2', ['F-PRIMARY-1'], section='facts')
	doc['facts'] = [fact_derived, fact_root]
	doc['claims'] = [_derived_claim('CL-1', ['F-DERIVED-2'], section='facts')]
	doc['identity'] = [_derived_claim('H-ID-1', ['F-PRIMARY-1'], section='identity')]
	c1 = _derived_claim('H-CONCERN-1', ['F-PRIMARY-1', 'F-DERIVED-2'], section='concerns')
	c2 = _derived_claim('H-CONCERN-2', ['H-CONCERN-1'], section='concerns')
	doc['concerns'] = [c2, c1]
	doc['misconceptions'] = [_derived_claim('H-MISC-1', ['F-DERIVED-2', 'H-ID-1'], section='misconceptions')]
	doc['causes'] = [_derived_claim('H-CAUSE-1', ['H-CONCERN-1', 'H-CONCERN-2'], section='causes', addresses=['H-CONCERN-1'])]
	doc['methods'] = [_derived_claim('M-METHOD-1', ['H-CAUSE-1', 'CL-1', 'H-MISC-1'], section='methods', addresses=['H-CAUSE-1'])]
	return doc
# @used-by :func:`_build_multi_hop_analysis()`
# @used-by :meth:`ClaimGraphRehashDerivedTests.test_02_rehash_preserves_cycles_and_unknown_deps_for_validator()`
# @used-by :meth:`ClaimGraphRehashDerivedTests.test_04_save_merged_analysis_rehash_derived_partial_and_full_commit()`
def _derived_claim(cid: str, dep_ids: list[str], *, section: str='concerns', addresses: list[str] | None=None) -> dict:
	is_method = 'methods' == section
	is_fact = 'facts' == section
	kind = 'observation' if is_fact else ('recommendation' if is_method else 'hypothesis')
	status = 'verified' if is_fact else 'limited'
	claim = claim_metadata(cid, knowledge_type=kind, status=status)
	claim['derived_from'] = [{'claim_id': d, 'sha256': _STALE_HASH} for d in dep_ids]
	if not is_fact:
		claim['for'] = [{'argument': f'Derived from {dep_ids[0]}.', 'claim_id': dep_ids[0]}]
		claim['against'] = []
		claim['counterevidence'] = {'status': 'unavailable', 'reviewed_sources': ['https://example.org/source'], 'limitations': 'Synthetic test fixture.'}
		claim['addresses'] = list(addresses or ())
		claim['score_percent' if is_method else 'probability_percent'] = 60
	if section in ('causes', 'misconceptions'):
		claim.update(category='causal', alternative_explanations=['Alternative config explanation.'], discriminating_check='Inspect authorized settings.')
	if is_method:
		claim.update(criterion='Direct remediation fit', applicability=['Confirm cause first.'], validation='Re-run check after fix.')
	return claim
# @used-by :meth:`ClaimGraphRehashDerivedTests.test_05_cli_save_analysis_rehash_derived_flag_wiring()`
def _parse_save_analysis_cli(argv: list[str]):
	parser = ArgumentParser()
	sub = parser.add_subparsers(dest='command', required=True)
	dfh_add_operation_parsers(sub, target_cmd='save-analysis')
	return parser.parse_args(argv)
class ClaimGraphRehashDerivedTests(TemporaryCase):
	# @used-by :mod:`unittest`
	# @see :meth:`test_agent_tools.TemporaryCase.setUp()`
	@override
	def setUp(self) -> None:
		super().setUp()
		self.project = self.root / 'project'
		self.project.mkdir()
	# @used-by :mod:`unittest`
	def test_01_rehash_topological_multi_hop_intra_section_and_diamond(self) -> None:
		doc = _build_multi_hop_analysis(self.project)
		snap = deepcopy(doc)
		updated = ClaimGraph.rehash_derived_dependencies(doc)
		self.assertEqual(snap, doc)
		idx = claim_index(updated)
		for cid in ('F-DERIVED-2', 'CL-1', 'H-ID-1', 'H-CONCERN-1', 'H-CONCERN-2', 'H-MISC-1', 'H-CAUSE-1', 'M-METHOD-1'):
			for dep in idx[cid]['derived_from']:
				self.assertEqual(claim_digest(idx[dep['claim_id']]), dep['sha256'])
		self.assertEqual([], ClaimGraph(updated).structural_issues())
		self.assertEqual(updated, ClaimGraph.rehash_derived_dependencies(updated))
	# @used-by :mod:`unittest`
	def test_02_rehash_preserves_cycles_and_unknown_deps_for_validator(self) -> None:
		doc = v3_analysis(self.project)
		fact_child = _derived_claim('F-CHILD', ['F-PRIMARY-1'], section='facts')
		doc['facts'].append(fact_child)
		cyc_a = _derived_claim('H-CYC-A', ['H-CYC-B'], section='concerns')
		cyc_b = _derived_claim('H-CYC-B', ['H-CYC-A'], section='concerns')
		cyc_self = _derived_claim('H-SELF', ['H-SELF'], section='concerns')
		unk = _derived_claim('H-UNK', ['F-PRIMARY-1', 'F-MISSING'], section='concerns')
		doc['concerns'] = [cyc_a, cyc_b, cyc_self, unk]
		updated = ClaimGraph.rehash_derived_dependencies(doc)
		idx = claim_index(updated)
		self.assertEqual(claim_digest(idx['F-PRIMARY-1']), idx['F-CHILD']['derived_from'][0]['sha256'])
		self.assertEqual(_STALE_HASH, idx['H-CYC-A']['derived_from'][0]['sha256'])
		self.assertEqual(_STALE_HASH, idx['H-CYC-B']['derived_from'][0]['sha256'])
		self.assertEqual(_STALE_HASH, idx['H-SELF']['derived_from'][0]['sha256'])
		unk_deps = {d['claim_id']: d['sha256'] for d in idx['H-UNK']['derived_from']}
		self.assertEqual(claim_digest(idx['F-PRIMARY-1']), unk_deps['F-PRIMARY-1'])
		self.assertEqual(_STALE_HASH, unk_deps['F-MISSING'])
		codes = {item['code'] for item in ClaimGraph(updated).structural_issues()}
		self.assertIn('claim.cycle', codes)
		self.assertIn('claim.reference', codes)
		self.assertEqual(['not-a-dict'], ClaimGraph.rehash_derived_dependencies(['not-a-dict']))
	# @used-by :mod:`unittest`
	def test_03_save_analysis_rehash_derived_opt_in_and_default_reject(self) -> None:
		doc = _build_multi_hop_analysis(self.project)
		with self.assertRaises(ValidationError) as ctx:
			save_analysis(self.project, doc)
		self.assertIn('claim.stale_dependency', str(ctx.exception))
		res = save_analysis(self.project, doc, rehash_derived=True)
		self.assertTrue(res['schema_valid'])
		saved = json.loads(Path(res['target']).read_text(encoding='utf-8'))
		self.assertEqual([], analysis_issues(saved))
		self.assertEqual([], evidence_issues(self.project, saved))
		stale_doc = deepcopy(saved)
		stale_doc['facts'][1]['verification_status'] = 'stale'
		stale_doc['facts'][1]['missing_checks'] = ['Re-verify premise.']
		with self.assertRaises(ValidationError) as stale_ctx:
			save_analysis(self.project, stale_doc, expected_sha256=res['sha256'], rehash_derived=True)
		self.assertIn('claim.stale_dependency', str(stale_ctx.exception))
	# @used-by :mod:`unittest`
	def test_04_save_merged_analysis_rehash_derived_partial_and_full_commit(self) -> None:
		base_doc = v3_analysis(self.project)
		fact_root = base_doc['facts'][0]
		c_id = _derived_claim('H-ID-1', ['F-PRIMARY-1'], section='identity')
		c1 = _derived_claim('H-CONCERN-1', ['F-PRIMARY-1'], section='concerns')
		patch1 = {'facts': [fact_root], 'identity': [c_id], 'concerns': [c1], 'notes': {'misconceptions': 'Not established.', 'causes': 'Pending.', 'methods': 'Pending.'}, 'websites': [{'role': 'client', 'url': None, 'basis_id': 'H-ID-1'}]}
		with self.assertRaises(ValidationError) as ctx:
			save_merged_analysis(self.project, patch1, partial=True)
		self.assertIn('claim.stale_dependency', str(ctx.exception))
		draft_res = save_merged_analysis(self.project, patch1, partial=True, rehash_derived=True)
		self.assertTrue(draft_res['partial'])
		draft = json.loads((self.project / '\ua616/data/analysis-draft.json').read_text(encoding='utf-8'))
		d_idx = claim_index(draft)
		self.assertEqual(claim_digest(d_idx['F-PRIMARY-1']), d_idx['H-CONCERN-1']['derived_from'][0]['sha256'])
		fact_updated = deepcopy(fact_root)
		fact_updated['assessment_basis'] = 'Updated verbatim basis on captured public source.'
		cause = _derived_claim('H-CAUSE-1', ['H-CONCERN-1'], section='causes', addresses=['H-CONCERN-1'])
		method = _derived_claim('M-METHOD-1', ['H-CAUSE-1'], section='methods', addresses=['H-CAUSE-1'])
		patch2 = {'facts': [fact_updated], 'causes': [cause], 'methods': [method], 'red_flags': []}
		final_res = save_merged_analysis(self.project, patch2, partial=False, rehash_derived=True)
		self.assertTrue(final_res['draft_cleared'])
		saved = json.loads(Path(final_res['target']).read_text(encoding='utf-8'))
		s_idx = claim_index(saved)
		self.assertEqual(claim_digest(s_idx['F-PRIMARY-1']), s_idx['H-CONCERN-1']['derived_from'][0]['sha256'])
		self.assertEqual(claim_digest(s_idx['H-CONCERN-1']), s_idx['H-CAUSE-1']['derived_from'][0]['sha256'])
		self.assertEqual(claim_digest(s_idx['H-CAUSE-1']), s_idx['M-METHOD-1']['derived_from'][0]['sha256'])
		self.assertEqual([], analysis_issues(saved))
	# @used-by :mod:`unittest`
	def test_05_cli_save_analysis_rehash_derived_flag_wiring(self) -> None:
		doc = _build_multi_hop_analysis(self.project)
		scratch = self.project / '\ua616/data/scratch'
		scratch.mkdir(parents=True, exist_ok=True)
		cand_file = scratch / 'cand.json'
		cand_file.write_text(json.dumps(doc, ensure_ascii=False), encoding='utf-8')
		default_args = _parse_save_analysis_cli(['save-analysis', str(self.project), '--candidate', str(cand_file)])
		self.assertFalse(default_args.rehash_derived)
		direct_args = _parse_save_analysis_cli(['save-analysis', str(self.project), '--candidate', str(cand_file), '--rehash-derived'])
		self.assertTrue(direct_args.rehash_derived)
		res = OPERATION_HANDLERS['save-analysis'](direct_args)
		self.assertTrue(res['schema_valid'])
		patch_file = scratch / 'patch.json'
		fact_mod = deepcopy(doc['facts'][1])
		fact_mod['assessment_basis'] = 'Re-confirmed captured bytes via CLI merge.'
		patch_file.write_text(json.dumps({'facts': [fact_mod]}, ensure_ascii=False), encoding='utf-8')
		merge_args = _parse_save_analysis_cli(['save-analysis', str(self.project), '--candidate', str(patch_file), '--merge', '--expected-sha256', res['sha256'], '--rehash-derived'])
		merged_res = OPERATION_HANDLERS['save-analysis'](merge_args)
		self.assertTrue(merged_res['merged'])
		saved = json.loads(Path(merged_res['target']).read_text(encoding='utf-8'))
		self.assertEqual([], analysis_issues(saved))
		partial_args = _parse_save_analysis_cli(['save-analysis', str(self.project), '--candidate', str(patch_file), '--partial', '--rehash-derived'])
		partial_res = OPERATION_HANDLERS['save-analysis'](partial_args)
		self.assertTrue(partial_res['partial'])
if '__main__' == __name__:
	unittest.main()