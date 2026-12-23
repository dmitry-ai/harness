# 2026-11-03 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Enforce 300-SLOC test module budget and decompose top slow test monoliths": https://github.com/dmitry-ai/harness/issues/868
from __future__ import annotations
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
import json
import shutil
import unittest
from historical_admission_base import HistoricalAdmissionBase, Later, restore_tree_in_place
from agent_tools import completion, text_claims, text_review, text_workflow
class HistoricalAdmissionTests(HistoricalAdmissionBase):
	# @used-by :mod:`unittest`
	def test_aged_real_source_and_nested_semantic_approval_preserve_both_platforms(self):
		for platform in ('codex', 'antigravity'):
			with self.subTest(platform=platform):
				case = self.fixture(platform)
				with patch.object(text_review, 'authorize', wraps=text_review.authorize) as authorize:
					self.assertTrue(text_workflow.gate(case.project)['valid'])
					self.assertGreater(authorize.call_count, 0)
				self.deliver(case)
				with patch('agent_tools.text_sources.datetime', Later):
					with self.assertRaisesRegex(ValueError, 'source|Source|stale'):
						text_workflow.gate_requests([case.project], case.text.op['requests'], case.response)
				self.assert_stable(case)
	# @used-by :mod:`unittest`
	def test_legacy_record_has_visible_proof_gap_and_unchanged_history(self):
		for platform in ('codex', 'antigravity'):
			with self.subTest(platform=platform):
				case = self.fixture(platform)
				self.deliver(case)
				path, state = self.state(case)
				for field in ('prepared', 'journal_record', 'delivery'):
					if state.get(field):
						state[field].pop('admission', None)
						state[field].pop('group_sha256', None)
				path.write_text(json.dumps(state), encoding='utf-8')
				recorded = state.get('journal_record') or state['prepared']
				group_path = Path(recorded['group_file'])
				group = json.loads(group_path.read_text(encoding='utf-8'))
				group.pop('admission', None)
				group_path.write_text(json.dumps(group), encoding='utf-8')
				before = case.project_snapshot()
				with patch('agent_tools.text_sources.datetime', Later):
					result = completion.sync(case.project, **case.kwargs)
				self.assertTrue(result['valid'], result)
				self.assertEqual(result['turns'][0]['admission_verification']['status'], 'legacy_proof_gap')
				self.assertEqual(case.project_snapshot(), before)
	# @used-by :mod:`unittest`
	def test_new_admission_still_rejects_aged_sources_and_cannot_recover_failed_gate(self):
		for platform in ('codex', 'antigravity'):
			with self.subTest(platform=platform):
				case = self.fixture(platform)
				with patch('agent_tools.text_sources.datetime', Later):
					with self.assertRaisesRegex(ValueError, 'source|Source|stale'):
						completion.prepare(case.project, case.response, **case.kwargs)
				case.finish(case.response)
				result = completion.sync(case.project, **case.kwargs)
				self.assertFalse(result['valid'], result)
				self.assertEqual(result['turns'][0]['status'], 'conflict')
				self.assertIn('prior preparation/admission gate failed', result['turns'][0]['detail'])
				self.assertFalse((case.project / 'ꙮ/1 - Analysis/res/1.md').exists())
				self.assertFalse((case.project / 'ꙮ/≺/1–20/1.md').exists())
	# @used-by :mod:`unittest`
	def test_proof_evidence_review_document_and_journal_changes_remain_conflicts(self):
		for platform in ('codex', 'antigravity'):
			case = self.fixture(platform)
			self.deliver(case)
			snap_dir = case.project.parent / f'_delivered_snapshot_{platform}'
			shutil.copytree(case.project, snap_dir)
			_, base_state = self.state(case)
			recorded = base_state.get('journal_record') or base_state['prepared']
			entry = text_workflow._index(case.project)['targets'][case.text.op['target']]
			paths = {'proof': Path(recorded['admission']['file']), 'source': case.project / case.text.source['source_check'], 'evidence': case.project / 'ꘖ/KB' / case.text.source['spec']['evidence']['observation'], 'check': case.project / case.text.checked['check'], 'applied': case.project / entry['receipt'], 'review': case.project / case.text.review['report'], 'target': case.text.target, 'journal': Path(recorded['response_file']), 'group': Path(recorded['group_file'])}
			for kind in ('proof', 'source', 'evidence', 'check', 'applied', 'review', 'target', 'journal', 'group'):
				for mutation in ('change', 'delete'):
					with self.subTest(platform=platform, kind=kind, mutation=mutation):
						restore_tree_in_place(snap_dir, case.project)
						path = paths[kind]
						if 'evidence' == kind:
							path = path.with_name('response.bin')
						self.assertTrue(path.resolve().is_relative_to(case.project.resolve()))
						if 'delete' == mutation:
							path.unlink()
						else:
							path.write_bytes(path.read_bytes() + b'\nTampered bytes')
						result = completion.sync(case.project, **case.kwargs)
						self.assertFalse(result['valid'], result)
						self.assertEqual(result['turns'][0]['status'], 'conflict')
	# @used-by :mod:`unittest`
	def test_unrelated_registry_revision_and_target_do_not_invalidate_selected_history(self):
		for platform in ('codex', 'antigravity'):
			with self.subTest(platform=platform):
				case = self.fixture(platform)
				self.deliver(case)
				registry = json.loads((case.project / 'ꘖ/KB/TextClaims.json').read_text(encoding='utf-8'))
				other = deepcopy(registry['facts'][0])
				other['id'] = 'F-UNRELATED'
				for index, ref in enumerate(other['evidence'], 1):
					ref['id'] = 'E-UNRELATED-' + str(index)
				registry['facts'].append(other)
				text_claims.save_registry(case.project, registry, expected_sha256=text_claims.digest((case.project / 'ꘖ/KB/TextClaims.json').read_bytes()))
				case.text.start('1. Unrelated original.\n', target='result/EN/other.md', requests=['Edit another target.'])
				self.assert_stable(case)
if '__main__' == __name__:
	unittest.main()