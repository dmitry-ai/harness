# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Enforce 300-SLOC test module budget and decompose top slow test monoliths": https://github.com/dmitry-ai/harness/issues/868
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from typing import override
from unittest.mock import patch
import json
import os
import sqlite3
import sys
import tempfile
import time
import unittest
import uuid
SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
TESTS = Path(__file__).resolve().parent
for _p in (SCRIPTS, TESTS):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
from git_fixture_cache import clone_template_bare_repo, clone_template_committed_pair, clone_template_git_repo, run_harness_inprocess
from agent_tools import completion, journal, metadata, repo_tags, storage, workflow, text_workflow
from agent_tools.causal_checks import unsupported_probability_claims
from agent_tools.env_isolation_contracts import isolated_host_env
from agent_tools.platforms import codex, antigravity
from turn_completion_bases import CompletionCaseBase, assert_journal_response_body, completed_tail_is_immutable, foreground_sync_preserves_admitted_delivery, wire
class TurnCompletionCodexBTests(CompletionCaseBase):
	# @used-by :mod:`unittest`
	def test_steering_during_begin_invalidates_the_prepared_request_snapshot(self):
		original = completion.begin
		# @used-by :meth:`TurnCompletionCodexBTests.test_steering_during_begin_invalidates_the_prepared_request_snapshot()`
		def steer(*args, **kwargs):
			result = original(*args, **kwargs)
			self.rows.append(self.turn_rows(self.turn, 'New constraint during preparation')[2])
			self.write()
			r = result
			return r
		with patch.object(completion, 'begin', side_effect=steer):
			with self.assertRaisesRegex(ValueError, 'changed during preparation'):
				self.prepare('Response to the earlier request')
		self.assertFalse((self.project / 'ꙮ').exists())
	# @used-by :mod:`unittest`
	def test_waiting_for_writer_lock_does_not_allow_a_stale_ready_result(self):
		original = completion.locked
		calls = 0
		# @used-by :meth:`TurnCompletionCodexBTests.test_waiting_for_writer_lock_does_not_allow_a_stale_ready_result()`
		@contextmanager
		def switch_after_wait(*args, **kwargs):
			nonlocal calls
			calls += 1
			with original(*args, **kwargs):
				if 2 == calls:
					self.rows += self.turn_rows(str(uuid.uuid4()), 'A different active turn')
					self.write()
				yield
		with patch.object(completion, 'locked', side_effect=switch_after_wait):
			with self.assertRaisesRegex(ValueError, 'changed during preparation'):
				self.prepare('Stale response after waiting')
		self.assertFalse((self.project / 'ꙮ').exists())
	# @used-by :mod:`unittest`
	def test_steering_during_journal_write_preserves_history_without_granting_readiness(self):
		original = completion._record
		# @used-by :meth:`TurnCompletionCodexBTests.test_steering_during_journal_write_preserves_history_without_granting_readiness()`
		def steer(*args, **kwargs):
			result = original(*args, **kwargs)
			self.rows.append(self.turn_rows(self.turn, 'Late additional condition')[2])
			self.write()
			r = result
			return r
		with patch.object(completion, '_record', side_effect=steer):
			with self.assertRaisesRegex(ValueError, 'changed during preparation'):
				self.prepare('Already recorded original response')
		assert_journal_response_body(self, self.saved('res'), b'Already recorded original response')
		state = json.loads(next((self.project / 'ꘖ/data/turns').glob('*.json')).read_text(encoding='utf-8'))
		self.assertEqual(state['status'], 'preparation_unverified')
		self.assertFalse(state['readiness_check']['verified'])
		self.finish('Response accounting for the late condition')
		result = self.sync()
		self.assertFalse(result['valid'])
		assert_journal_response_body(self, self.saved('res'), b'Already recorded original response')
		self.assertEqual((self.project / result['turns'][0]['evidence']).read_bytes(), b'Response accounting for the late condition')
	# @used-by :mod:`unittest`
	def test_tracked_initial_analysis_still_requires_answer_bound_approval(self):
		self.tracked()
		with patch('agent_tools.review.authorize', side_effect=ValueError('Need approved A.A review')):
			with self.assertRaisesRegex(ValueError, 'approved A.A'):
				self.prepare('Unapproved response')
		self.assertFalse((self.project / 'ꙮ').exists())
	# @used-by :mod:`unittest`
	def test_tracked_prepare_preserves_finalizer_receipt_without_duplicate_pair(self):
		path = self.tracked()
		# @used-by :meth:`TurnCompletionCodexBTests.test_tracked_prepare_preserves_finalizer_receipt_without_duplicate_pair()`
		def update(root, event, change):
			state = workflow.load(root)
			change(state)
			path.write_text(json.dumps(state), encoding='utf-8')
			r = {'workflow': str(path)}
			return r
		approval = {'package': 'test-review-package', 'response_sha256': completion._hash(b'Approved')}
		with patch('agent_tools.review.authorize', return_value=approval), patch.object(workflow, 'update', side_effect=update):
			result = self.prepare('Approved')
			self.assertEqual(self.prepare('Approved')['journal_steps'], [1])
		saved = workflow.load(self.project)['requests'][0]['response_prepared']
		self.assertEqual(saved['sha256'], result['body_sha256'])
		self.assertEqual(result['response_sha256'], completion._hash(self.saved('res')))
		self.assertEqual(saved['review_approval'], approval)
		self.finish('Approved')
		self.assertEqual(self.sync()['turns'][0]['journal_steps'], [1])
	# @used-by :mod:`unittest`
	def test_begun_but_unprepared_turn_is_reported_as_late_recovery(self):
		self.begin()
		self.finish('Answer.')
		self.assertTrue(self.sync()['turns'][0]['recovered_after_delivery'])
	# @used-by :mod:`unittest`
	def test_changed_delivery_preserves_prepared_journal_and_native_conflict_bytes(self):
		self.prepare('Prepared answer.')
		self.finish('Different actually delivered answer.')
		result = self.sync()
		self.assertFalse(result['valid'])
		assert_journal_response_body(self, self.saved('res'), 'Prepared answer.'.encode())
		conflict = self.project / result['turns'][0]['evidence']
		self.assertEqual(conflict.read_bytes(), 'Different actually delivered answer.'.encode())
		self.assertEqual(self.sync()['turns'][0]['status'], 'conflict')
	# @used-by :mod:`unittest`
	def test_changed_prepared_bytes_and_new_uncovered_request_do_not_overwrite(self):
		self.prepare('Original')
		reprep = self.prepare('Changed')
		self.assertTrue(reprep.get('reprepared_before_delivery'))
		assert_journal_response_body(self, self.saved('res'), b'Changed')
		self.rows.append(self.turn_rows(self.turn, 'One more condition.')[2])
		self.write()
		with self.assertRaisesRegex(ValueError, 'new native request'):
			self.prepare('Changed')
		assert_journal_response_body(self, self.saved('res'), b'Changed')
		self.finish('Response including the new condition')
		result = self.sync()
		self.assertFalse(result['valid'])
		state = json.loads(next((self.project / 'ꘖ/data/turns').glob('*.json')).read_text(encoding='utf-8'))
		self.assertEqual(state['uncovered_requests'][0]['text'], 'One more condition.')
		self.assertEqual((self.project / result['turns'][0]['evidence']).read_bytes(), b'Response including the new condition')
	# @used-by :mod:`unittest`
	def test_same_words_in_two_native_turns_are_two_exchanges(self):
		self.finish('Same')
		second = str(uuid.uuid4())
		self.rows += self.turn_rows(second, 'Check .agents.  \nExact.')
		self.finish('Same', turn=second)
		result = self.sync()
		self.assertEqual([x['journal_steps'] for x in result['turns']], [[1], [2]])
	# @used-by :mod:`unittest`
	def test_matching_native_request_ids_reuse_an_existing_record_answer_group(self):
		native = codex.native_answers(self.project, self.cid, backend=self.home)
		request = native['turns'][0]['requests'][0]
		journal.record_answer(self.project / 'ꙮ/1 - Analysis', [request['text']], 'Exact', 'older-record-api', [request['id']])
		self.finish('Exact')
		self.assertEqual(self.sync()['turns'][0]['journal_steps'], [1])
		self.assertFalse((self.project / 'ꙮ/1 - Analysis').exists())
		self.assertEqual(len(journal.iter_side_step_files(self.project / 'ꙮ/≺')), 1)
	# @used-by :mod:`unittest`
	def test_old_exact_native_turn_receipts_are_not_duplicated(self):
		journal.record_answer(self.project / 'ꙮ/1 - Analysis', ['Check .agents.  \nExact.'], 'Exact', self.turn)
		self.finish('Exact')
		result = self.sync()['turns'][0]
		self.assertEqual(result['journal_steps'], [1])
		self.assertFalse(result['recovered_after_delivery'])
		self.assertFalse(result['preparation_verified'])
		self.assertEqual(result['completion_provenance'], 'existing_journal')
	# @used-by :mod:`unittest`
	def test_partial_final_aborted_turn_and_commentary_are_not_delivery(self):
		self.rows.append({'type': 'response_item', 'payload': {'type': 'message', 'role': 'assistant', 'phase': 'commentary', 'content': [{'type': 'output_text', 'text': 'Working'}]}})
		self.finish('Incomplete', completed=False)
		self.assertEqual(self.sync()['turns'], [])
		self.rows.append({'type': 'event_msg', 'payload': {'type': 'turn_aborted', 'turn_id': self.turn}})
		self.write()
		self.assertEqual(self.sync()['turns'], [])
		self.assertFalse((self.project / 'ꙮ').exists())
	# @used-by :mod:`unittest`
	def test_partial_jsonl_and_disagreeing_native_final_are_not_verified(self):
		with self.path.open('ab') as stream:
			stream.write(b'{"partial":')
		with self.assertRaisesRegex(ValueError, 'partial record'):
			self.sync()
		self.finish('Actual', event_text='Different')
		with self.assertRaisesRegex(ValueError, 'disagree'):
			self.sync()
	# @used-by :mod:`unittest`
	def test_child_foreign_root_and_foreign_profile_never_create_user_pairs(self):
		self.rows[0] = self.meta(child=True)
		self.write()
		self.assertFalse(self.begin()['journal_required'])
		with self.assertRaisesRegex(ValueError, 'child'):
			self.prepare('No')
		self.assertFalse((self.project / 'ꙮ').exists())
		self.rows = [self.meta(root=self.root), *self.turn_rows(self.turn, 'Foreign')]
		self.rows[2]['payload']['cwd'] = str(self.root)
		self.write()
		with self.assertRaisesRegex(ValueError, 'belonging entirely'):
			self.begin()
		with self.assertRaisesRegex(ValueError, 'owned'):
			self.sync()
		other = self.root / 'other-profile'
		other.mkdir()
		with self.assertRaisesRegex(ValueError, 'missing or ambiguous'):
			completion.begin(self.project, self.cid, platform='codex', backend=other, watch=False)
	# @used-by :mod:`unittest`
	def test_injected_user_context_is_excluded_and_steered_requests_are_both_saved(self):
		injected = self.turn_rows(self.turn, '<environment_context>injected</environment_context>')[2]
		injected['payload']['internal_chat_message_metadata_passthrough']['content_item_kinds'] = ['environments.environment_context']
		self.rows += [injected, self.turn_rows(self.turn, 'Clarification.')[2]]
		self.finish('One answer to two requests.')
		result = self.sync()['turns'][0]
		self.assertEqual(result['journal_steps'], [1, 2])
		self.assertEqual(self.saved('req', 2), 'Clarification.'.encode())
	# @used-by :mod:`unittest`
	def test_foreground_integrity_check_detects_changed_journal_without_native_changes(self):
		self.registered_delivery()
		native_before = self.path.read_bytes()
		response = self.project / 'ꙮ/≺/1–20/1.md'
		original_saved = response.read_bytes()
		assert_journal_response_body(self, original_saved, b'Original native final')
		response.write_bytes(b'Externally changed response')
		result = self.sync()
		self.assertFalse(result['valid'])
		self.assertEqual(response.read_bytes(), b'Externally changed response')
		self.assertEqual(self.path.read_bytes(), native_before)
		evidence = self.project / result['turns'][0]['evidence']
		self.assertEqual(evidence.read_bytes(), b'Original native final')
		response.write_bytes(original_saved)
		restored = self.sync()
		self.assertTrue(restored['valid'])
		self.assertTrue(restored['turns'][0]['recovered_after_delivery'])
		self.assertEqual(restored['turns'][0]['completion_provenance'], 'recovered_native')
	# @used-by :mod:`unittest`
	def test_foreground_integrity_check_preserves_a_deleted_completed_journal_file(self):
		self.registered_delivery()
		request = self.project / 'ꙮ/≻/1–20/1.md'
		request.unlink()
		result = self.sync()
		self.assertFalse(result['valid'])
		self.assertFalse(request.exists())
		assert_journal_response_body(self, self.saved('res'), b'Original native final')
		self.assertEqual(len(journal.iter_side_step_files(self.project / 'ꙮ/≺')), 1)
	# @used-by :mod:`unittest`
	def test_missing_completed_group_receipt_cannot_create_a_duplicate_exchange(self):
		self.registered_delivery()
		groups = journal.state_dir(self.project / 'ꙮ') / 'answer-groups'
		next(groups.glob('*.json')).unlink()
		result = self.sync()
		self.assertFalse(result['valid'])
		assert_journal_response_body(self, self.saved('res'), b'Original native final')
		self.assertEqual(len(journal.iter_side_step_files(self.project / 'ꙮ/≺')), 1)
	# @used-by :mod:`unittest`
	def test_temporary_permission_failure_reading_actual_journal_retries_next_pass(self):
		self.registered_delivery()
		response = self.project / 'ꙮ/≺/1–20/1.md'
		original = Path.read_bytes
		# @used-by :meth:`TurnCompletionCodexBTests.test_temporary_permission_failure_reading_actual_journal_retries_next_pass()`
		def unavailable(path):
			if path == response:
				raise PermissionError('Temporary denial of journal read')
			r = original(path)
			return r
		with patch.object(Path, 'read_bytes', unavailable):
			failed = self.sync()
		self.assertFalse(failed['valid'])
		self.assertTrue(failed['retryable'])
		retried = self.sync()
		self.assertTrue(retried['valid'])
		self.assertTrue(retried['turns'][0]['recovered_after_delivery'])
		assert_journal_response_body(self, response.read_bytes(), b'Original native final')
	# @used-by :mod:`unittest`
	def test_begin_reconciles_previous_delivery_in_the_same_foreground_call(self):
		self.finish('Foreground reconciliation at next turn')
		second = str(uuid.uuid4())
		self.rows += self.turn_rows(second, 'Next explicit work')
		self.write()
		result = completion.begin(self.project, self.cid, platform='codex', backend=self.home, watch=True)
		self.assertEqual(result['execution_mode'], 'foreground-only')
		self.assertTrue(result['native_reconciliation']['turns'][0]['delivery_verified'])
		assert_journal_response_body(self, self.saved('res'), b'Foreground reconciliation at next turn')
if '__main__' == __name__:
	unittest.main()
