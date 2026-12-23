# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Enforce 300-SLOC test module budget and decompose top slow test monoliths": https://github.com/dmitry-ai/harness/issues/868
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import unittest
from historical_admission_base import HistoricalAdmissionBase, Later, build_legacy_state
from agent_tools import completion, text_review, text_workflow
class HistoricalAdmissionLegacyTests(HistoricalAdmissionBase):
	# @used-by :mod:`unittest`
	def test_explicit_reconciled_baseline_preserves_history_without_granting_publication(self):
		for platform in ('codex', 'antigravity'):
			with self.subTest(platform=platform):
				case = self.fixture(platform)
				self.deliver(case)
				self.reconcile_manual_baseline(case)
				with self.assertRaisesRegex(ValueError, 'baseline, not publication approval'):
					text_workflow.gate(case.project, publication=True)
				self.assert_stable(case)
				text = case.text
				text.candidate = '1. The captured page contains the concern and Alternative: https://example.org/source.\n'
				self.check_and_review(text)
				self.assertEqual(text_workflow.apply(text.project, text.checked['check'])['status'], 'applied')
				self.assertTrue(text_workflow.gate(text.project, publication=True)['valid'])
				self.assert_stable(case)
	# @used-by :mod:`unittest`
	def test_historical_successor_lineage_preserves_history_when_later_reviewer_trace_is_unverified(self):
		for platform in ('codex', 'antigravity'):
			with self.subTest(platform=platform):
				case = self.fixture(platform)
				self.deliver(case)
				text = case.text
				text.op = text_workflow.begin(text.project, {'kind': 'proposal', 'mode': 'edit', 'changes': 'prose', 'target': text.op['target'], 'goal': 'Revise the captured-page wording.', 'requests': ['Apply the later document revision.']})
				text.candidate = '1. The captured page contains the concern: https://example.org/source.\n'
				self.check_and_review(text)
				applied = text_workflow.apply(text.project, text.checked['check'])
				self.assertEqual(applied['status'], 'applied')
				with patch('agent_tools.metrics.verify_native_proof', side_effect=ValueError('Reviewer session trace was archived or mutated')):
					self.assert_stable(case)
					applied_path = text.project / applied['receipt']
					saved_applied = json.loads(applied_path.read_text(encoding='utf-8'))
					with self.assertRaisesRegex(ValueError, 'Reviewer session trace was archived or mutated'):
						text_review.approval_integrity(text.project, saved_applied['approval'], require_live_proof=True)
	# @used-by :mod:`unittest`
	def test_real_pre_change_legacy_conflict_remains_conflict_permanently(self):
		for platform in ('codex', 'antigravity'):
			with self.subTest(platform=platform):
				case = self.fixture(platform)
				self.deliver(case)
				path, state = self.state(case)
				recorded = state.get('journal_record') or state['prepared']
				group_path = Path(recorded['group_file'])
				group = json.loads(group_path.read_text(encoding='utf-8'))
				group.pop('admission', None)
				group_path.write_text(json.dumps(group), encoding='utf-8')
				delivery = {'verified': False, 'native_response_sha256': state['delivery']['native_response_sha256'], 'source_file': state['delivery']['source_file'], 'final_step': state['delivery']['final_step'], 'native_requests': state['requests'], 'conflict_evidence': 'ꘖ/data/conflicts/' + state['key'] + '-legacy.txt', 'detail': 'Historical pre-change conflict', 'retryable': False}
				path.write_text(json.dumps(build_legacy_state(case, platform, state, recorded, status='conflict', delivery=delivery)), encoding='utf-8')
				before = case.project_snapshot()
				with patch('agent_tools.text_sources.datetime', Later):
					result = completion.sync(case.project, **case.kwargs)
				self.assertFalse(result['valid'])
				self.assertEqual(result['turns'][0]['status'], 'conflict')
				self.assertFalse(result['turns'][0]['delivery_verified'])
				self.assertEqual(result['turns'][0]['admission_verification']['status'], 'legacy_proof_gap')
				self.assertEqual(case.project_snapshot(), before)
	# @used-by :mod:`unittest`
	def test_real_pre_change_legacy_record_reports_legacy_proof_gap_and_remains_stable(self):
		for platform in ('codex', 'antigravity'):
			with self.subTest(platform=platform):
				case = self.fixture(platform)
				self.deliver(case)
				path, state = self.state(case)
				recorded = state.get('journal_record') or state['prepared']
				group_path = Path(recorded['group_file'])
				group = json.loads(group_path.read_text(encoding='utf-8'))
				group.pop('admission', None)
				group_path.write_text(json.dumps(group), encoding='utf-8')
				delivery = {'journal_steps': recorded['journal_steps'], 'response_sha256': recorded['response_sha256'], 'response_file': recorded['response_file'], 'recorded_at': recorded.get('recorded_at', '2026-10-24T05:54:00+00:00'), 'group_file': recorded['group_file'], 'reused_complete_journal_group': True, 'verified': True, 'source_file': state['delivery']['source_file'], 'final_step': state['delivery']['final_step'], 'native_response_sha256': state['delivery']['native_response_sha256'], 'completion_provenance': 'existing_journal', 'preparation_verified': False, 'exec5_check': state.get('exec5_check', {'verified': True}), 'verified_at': state['delivery']['verified_at']}
				path.write_text(json.dumps(build_legacy_state(case, platform, state, recorded, status='delivered', delivery=delivery)), encoding='utf-8')
				before = case.project_snapshot()
				with patch('agent_tools.text_sources.datetime', Later):
					result = completion.sync(case.project, **case.kwargs)
				self.assertTrue(result['valid'], result)
				self.assertEqual(result['turns'][0]['status'], 'delivered')
				self.assertTrue(result['turns'][0]['delivery_verified'])
				self.assertEqual(result['turns'][0]['admission_verification']['status'], 'legacy_proof_gap')
				self.assertEqual(case.project_snapshot(), before)
	# @used-by :mod:`unittest`
	def test_reconciliation_receipt_tampering_or_deletion_remains_conflict(self):
		for platform in ('codex', 'antigravity'):
			for mutation in ('change', 'delete'):
				with self.subTest(platform=platform, mutation=mutation):
					case = self.fixture(platform)
					self.deliver(case)
					entry = self.reconcile_manual_baseline(case)
					path = case.project / entry['reconciliation']
					if 'delete' == mutation:
						path.unlink()
					else:
						path.write_bytes(path.read_bytes() + b'\nTampered reconciliation')
					result = completion.sync(case.project, **case.kwargs)
					self.assertFalse(result['valid'], result)
					self.assertEqual(result['turns'][0]['status'], 'conflict')
	# @used-by :mod:`unittest`
	def test_unreconciled_target_edit_temporary_conflict_preserves_original_delivery_provenance(self):
		for platform in ('codex', 'antigravity'):
			with self.subTest(platform=platform):
				case = self.fixture(platform)
				self.deliver(case)
				_, state_before = self.state(case)
				original_verified_at = state_before['delivery']['verified_at']
				original_provenance = state_before['delivery']['completion_provenance']
				original_bytes = case.text.target.read_bytes()
				case.text.target.write_bytes(b'1. Hand-edited target without reconcile.\n')
				result_conflict = completion.sync(case.project, **case.kwargs)
				self.assertFalse(result_conflict['valid'])
				self.assertEqual(result_conflict['turns'][0]['status'], 'conflict')
				_, state_conflict = self.state(case)
				self.assertIn('prior_verified_delivery', state_conflict)
				case.text.target.write_bytes(original_bytes)
				result_restored = completion.sync(case.project, **case.kwargs)
				self.assertTrue(result_restored['valid'])
				self.assertEqual(result_restored['turns'][0]['status'], 'delivered')
				_, state_restored = self.state(case)
				self.assertEqual(state_restored['delivery']['verified_at'], original_verified_at)
				self.assertEqual(state_restored['delivery']['completion_provenance'], original_provenance)
				self.assertNotIn('prior_verified_delivery', state_restored)
if '__main__' == __name__:
	unittest.main()