# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Enforce 300-SLOC test module budget and decompose top slow test monoliths": https://github.com/dmitry-ai/harness/issues/868
from __future__ import annotations
from copy import deepcopy
import json
import unittest
import uuid
from historical_admission_base import HistoricalAdmissionBase
from agent_tools import completion, text_sources, text_workflow
class HistoricalAdmissionRevisionsTests(HistoricalAdmissionBase):
	# @used-by :mod:`unittest`
	def test_failed_semantic_admission_is_not_granted_by_a_later_valid_apply(self):
		for platform in ('codex', 'antigravity'):
			with self.subTest(platform=platform):
				case = self.fixture(platform, applied=False)
				original = case.text.target.read_bytes()
				case.text.target.write_bytes(b'Unadmitted changed document.\n')
				with self.assertRaisesRegex(ValueError, 'apply receipt|applied'):
					completion.prepare(case.project, case.response, **case.kwargs)
				case.text.target.write_bytes(original)
				self.assertEqual(text_workflow.apply(case.project, case.text.checked['check'])['status'], 'applied')
				self.assertTrue(text_workflow.gate(case.project)['valid'])
				case.finish(case.response)
				result = completion.sync(case.project, **case.kwargs)
				self.assertFalse(result['valid'], result)
				self.assertIn('prior preparation/admission gate failed', result['turns'][0]['detail'])
	# @used-by :mod:`unittest`
	def test_later_conflicting_probe_rejects_new_publication_but_preserves_history(self):
		from agent_tools.research import Response
		for platform in ('codex', 'antigravity'):
			with self.subTest(platform=platform):
				case = self.fixture(platform)
				self.deliver(case)
				probe = text_sources.probe_links(case.project, case.text.candidate, fetcher=lambda url, *args: Response(url, 500, 'text/html', b'Unavailable source'))
				self.assertTrue(probe['findings'])
				with self.assertRaisesRegex(ValueError, 'source|Source|conflicting'):
					text_workflow.gate_requests([case.project], case.text.op['requests'], case.response)
				self.assert_stable(case)
	# @used-by :mod:`unittest`
	def test_later_legitimate_applied_revision_does_not_invalidate_old_answer(self):
		for platform in ('codex', 'antigravity'):
			with self.subTest(platform=platform):
				case = self.fixture(platform)
				self.deliver(case)
				text = case.text
				text.op = text_workflow.begin(text.project, {'kind': 'proposal', 'mode': 'edit', 'changes': 'prose', 'target': text.op['target'], 'goal': 'Revise the captured-page wording.', 'requests': ['Apply the later document revision.']})
				text.candidate = '1. The captured page contains the concern: https://example.org/source.\n'
				self.check_and_review(text)
				self.assertEqual(text_workflow.apply(text.project, text.checked['check'])['status'], 'applied')
				self.assert_stable(case)
	# @used-by :mod:`unittest`
	def test_replaying_an_older_applied_target_is_not_a_later_legitimate_revision(self):
		for platform in ('codex', 'antigravity'):
			with self.subTest(platform=platform):
				case = self.fixture(platform)
				text = case.text
				index_path = case.project / 'ꘖ/data/texts/index.json'
				old_entry = deepcopy(json.loads(index_path.read_text(encoding='utf-8'))['targets'][text.op['target']])
				old_bytes = text.target.read_bytes()
				text.op = text_workflow.begin(text.project, {'kind': 'proposal', 'mode': 'edit', 'changes': 'prose', 'target': text.op['target'], 'goal': 'Revise the captured-page wording.', 'requests': ['Apply the newer captured-page revision.']})
				text.candidate = '1. The captured page contains the concern: https://example.org/source.\n'
				self.check_and_review(text)
				text_workflow.apply(text.project, text.checked['check'])
				self.deliver(case)
				index = json.loads(index_path.read_text(encoding='utf-8'))
				index['targets'][text.op['target']] = old_entry
				index_path.write_text(json.dumps(index), encoding='utf-8')
				text.target.write_bytes(old_bytes)
				result = completion.sync(case.project, **case.kwargs)
				self.assertFalse(result['valid'], result)
				self.assertEqual(result['turns'][0]['status'], 'conflict')
	# @used-by :mod:`unittest`
	def test_selected_review_entry_mutation_or_deletion_remains_conflict(self):
		for platform in ('codex', 'antigravity'):
			for mutation in ('change', 'delete'):
				with self.subTest(platform=platform, mutation=mutation):
					case = self.fixture(platform)
					self.deliver(case)
					path = case.project / 'ꘖ/data/texts/reviews.json'
					state = json.loads(path.read_text(encoding='utf-8'))
					if 'delete' == mutation:
						state['reviews'].clear()
					else:
						state['reviews'][0]['result'] = 'needs_changes'
					path.write_text(json.dumps(state), encoding='utf-8')
					result = completion.sync(case.project, **case.kwargs)
					self.assertFalse(result['valid'], result)
					self.assertEqual(result['turns'][0]['status'], 'conflict')
	# @used-by :mod:`unittest`
	def test_unrelated_review_entry_does_not_reapprove_or_invalidate_history(self):
		for platform in ('codex', 'antigravity'):
			with self.subTest(platform=platform):
				case = self.fixture(platform)
				self.deliver(case)
				path = case.project / 'ꘖ/data/texts/reviews.json'
				state = json.loads(path.read_text(encoding='utf-8'))
				other = deepcopy(state['reviews'][0])
				other.update(id='unrelated-review', reviewer_id=str(uuid.uuid4()), subject_sha256='00' * 32)
				state['reviews'].append(other)
				path.write_text(json.dumps(state), encoding='utf-8')
				self.assert_stable(case)
if '__main__' == __name__:
	unittest.main()