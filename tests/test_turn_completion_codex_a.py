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
class TurnCompletionCodexATests(CompletionCaseBase):
	# @used-by :mod:`unittest`
	def test_repeated_prepared_delivery_preserves_all_domain_bytes_and_mtimes(self):
		self.assert_repeated_delivery_is_read_only(prepared=True)
	# @used-by :mod:`unittest`
	def test_repeated_recovered_delivery_preserves_all_domain_bytes_and_mtimes(self):
		self.assert_repeated_delivery_is_read_only(prepared=False)
	# @used-by :mod:`unittest`
	def test_explicit_once_preserves_real_admission_scope_and_binding(self):
		foreground_sync_preserves_admitted_delivery(self, platform='codex', backend=self.home)
	# @used-by :mod:`unittest`
	def test_repeated_conflict_preserves_all_domain_bytes_and_mtimes(self):
		self.prepare('Prepared original')
		self.finish('Different native response')
		first = self.sync()
		self.assertFalse(first['valid'])
		before = self.project_snapshot()
		with patch.object(completion, '_now', return_value='2099-01-01T00:00:00+00:00'), patch.object(completion, '_policy', return_value={'future_policy': 'preserve original'}), patch.object(storage.os, 'replace', side_effect=AssertionError('A repeated conflict must not be replaced')):
			self.assertEqual(self.sync(), first)
		self.assertEqual(self.project_snapshot(), before)
	# @used-by :mod:`unittest`
	def test_recorded_receipt_identity_tampering_is_a_preserved_conflict(self):
		self.finish('Immutable receipt source')
		self.sync()
		state_file = next((self.project / 'ꘖ/data/turns').glob('*.json'))
		state = json.loads(state_file.read_text(encoding='utf-8'))
		state['journal_record']['response_file'] = str(self.root / 'unrelated.md')
		state_file.write_text(json.dumps(state), encoding='utf-8')
		result = self.sync()
		self.assertFalse(result['valid'])
		self.assertIn('verified journal identity', result['turns'][0]['detail'])
		assert_journal_response_body(self, self.saved('res'), b'Immutable receipt source')
	# @used-by :mod:`unittest`
	def test_complete_group_metadata_tamper_does_not_pass_historical_identity(self):
		self.prepare('Bound group identity')
		self.finish('Bound group identity')
		self.sync()
		group_file = next((journal.state_dir(self.project / 'ꙮ') / 'answer-groups').glob('*.json'))
		group = json.loads(group_file.read_text(encoding='utf-8'))
		group['tokens'][0] = 'changed-reservation-identity'
		group_file.write_text(json.dumps(group), encoding='utf-8')
		changed = group_file.read_bytes()
		result = self.sync()
		self.assertFalse(result['valid'])
		self.assertIn('answer-group bytes changed', result['turns'][0]['detail'])
		self.assertEqual(group_file.read_bytes(), changed)
	# @used-by :mod:`unittest`
	def test_legacy_complete_group_without_turn_state_exposes_proof_gap_without_readmission(self):
		response = 'Legacy complete group'
		native = completion._native(self.project, self.cid, platform='codex', backend=self.home)
		turn = native['turns'][0]
		directory = self.project / 'ꙮ/1 - Analysis'
		token, request_ids = completion._group(self.project, native, turn, response, directory)
		journal.record_answer(directory, [item['text'] for item in turn['requests']], response, token, request_ids)
		group_file = journal.state_dir(directory) / 'answer-groups' / (token + '.json')
		group = json.loads(group_file.read_text(encoding='utf-8'))
		group.pop('admission')
		group_file.write_text(json.dumps(group), encoding='utf-8')
		old_group = (group_file.read_bytes(), group_file.stat().st_mtime_ns)
		self.finish(response)
		with patch.object(text_workflow, 'gate_requests', side_effect=AssertionError('Historical legacy receipt is not new publication approval')):
			result = self.sync()
		self.assertTrue(result['valid'])
		self.assertEqual(result['turns'][0]['admission_verification']['status'], 'legacy_proof_gap')
		migrated_group = journal.state_dir(self.project / 'ꙮ') / 'answer-groups' / (token + '.json')
		self.assertEqual((migrated_group.read_bytes(), migrated_group.stat().st_mtime_ns), old_group)
		before = self.project_snapshot()
		self.assertEqual(self.sync(), result)
		self.assertEqual(self.project_snapshot(), before)
	# @used-by :mod:`unittest`
	def test_repeated_answer_preparation_preserves_original_recording_time(self):
		first = self.prepare('Stable prepared response')
		before = self.project_snapshot()
		with patch.object(completion, '_now', return_value='2099-01-01T00:00:00+00:00'), patch.object(storage.os, 'replace', side_effect=AssertionError('An unchanged prepared answer must not be replaced')):
			second = self.prepare('Stable prepared response')
		self.assertEqual(second['recorded_at'], first['recorded_at'])
		self.assertEqual(self.project_snapshot(), before)
	# @used-by :mod:`unittest`
	def test_begin_and_prepare_cannot_register_or_start_a_daemon_even_with_legacy_watch_true(self):
		begun = completion.begin(self.project, self.cid, platform='codex', backend=self.home, watch=True, watch_dir=self.root / 'unused daemon')
		prepared = completion.prepare(self.project, 'Explicit foreground answer', self.cid, platform='codex', backend=self.home, watch=True, watch_dir=self.root / 'unused daemon')
		self.assertEqual(begun['execution_mode'], 'foreground-only')
		self.assertTrue(prepared['ready'])
		self.assertFalse((self.root / 'unused daemon').exists())
	# @used-by :mod:`unittest`
	def test_prepared_completed_codex_tail_is_monotonic_and_read_only(self):
		completed_tail_is_immutable(self, platform='codex', backend=self.home, prepared=True)
	# @used-by :mod:`unittest`
	def test_recovered_completed_codex_tail_is_not_retroactively_prepared(self):
		completed_tail_is_immutable(self, platform='codex', backend=self.home, prepared=False)
	# @used-by :mod:`unittest`
	def test_ordinary_analysis_needs_no_article_or_fabricated_intake(self):
		result = self.begin()
		state = json.loads((self.project / result['state']).read_text(encoding='utf-8'))
		self.assertTrue(result['journal_required'])
		self.assertEqual(set(state['applicable_rules']), {'FILE-3', 'EXEC-5', 'DOC-2'})
		self.assertIn('--no-optional-locks', state['applicable_rules']['EXEC-5']['requirement'])
		self.assertEqual(state['git_optional_locks_env'], '0')
		self.assertTrue(state['exec5_check']['verified'])
		self.assertFalse(state['rule_comprehension_verified'])
		self.assertFalse((self.project / 'ꘖ/project.json').exists())
		self.assertFalse((self.project / 'ꘖ/data/text-project.json').exists())
	# @used-by :mod:`unittest`
	def test_unflagged_git_read_in_active_turn_blocks_answer_prepare(self):
		self.rows.append({'type': 'response_item', 'payload': {'type': 'custom_tool_call', 'call_id': 'bad-git', 'name': 'exec', 'input': "await Promise.allSettled([exec_command({ cmd: 'git status --short' })]);"}})
		self.write()
		with self.assertRaisesRegex(ValueError, 'EXEC-5 violation'):
			self.prepare('Blocked response')
		state = json.loads(next((self.project / 'ꘖ/data/turns').glob('*.json')).read_text(encoding='utf-8'))
		self.assertFalse(state['exec5_check']['verified'])
		self.assertFalse(state['readiness_check']['verified'])
		self.rows[-1]['payload']['input'] = "await Promise.allSettled([exec_command({ cmd: 'git --no-optional-locks status --short' })]);"
		self.write()
		result = self.prepare('Allowed response')
		self.assertTrue(result['ready'])
		self.assertTrue(result['exec5_check']['verified'])
	# @used-by :mod:`unittest`
	def test_unflagged_git_read_allows_env_assignment(self):
		from agent_tools.git_gate import unflagged_git_read_commands
		self.assertEqual(unflagged_git_read_commands('$env:GIT_OPTIONAL_LOCKS="0"; git status --short'), [])
		self.assertEqual(unflagged_git_read_commands('GIT_OPTIONAL_LOCKS=0 git status --short'), [])
		self.assertEqual(unflagged_git_read_commands('git --no-optional-locks status --short'), [])
		self.assertEqual(unflagged_git_read_commands('git status --short'), ['git status --short'])
	# @used-by :mod:`unittest`
	def test_codex_compaction_and_adhoc_http_fetch_gates(self):
		self.rows.append({'type': 'response_item', 'payload': {'type': 'custom_tool_call', 'call_id': 'c-http', 'name': 'exec', 'input': "exec_command({ cmd: 'curl.exe https://df.tips/t/2722' })"}})
		self.write()
		with self.assertRaisesRegex(ValueError, 'KB-3 / EXEC-1 violation'):
			self.prepare('Blocked HTTP fetch')
		self.rows[-1]['payload']['input'] = "exec_command({ cmd: 'echo safe' })"
		self.rows.append({'type': 'response_item', 'payload': {'type': 'custom_tool_call_output', 'call_id': 'c-http', 'output': '2722: Real title'}})
		self.rows.append({'type': 'event_msg', 'payload': {'type': 'context_compacted', 'turn_id': self.turn}})
		self.write()
		with self.assertRaisesRegex(ValueError, 'COMPACT-1 / KB-3 violation'):
			self.prepare('Blocked after compaction')
		recovered = completion.recover_checkpoint(self.project, self.cid, platform='codex', backend=self.home)
		self.assertTrue(recovered['compaction_check']['verified'])
		self.assertIn('2722: Real title', recovered['pre_checkpoint_records'][0]['outputs'][0])
		self.assertTrue(self.prepare('Allowed after recover-checkpoint')['ready'])
	# @used-by :mod:`unittest`
	def test_instruction_snapshot_inventories_sources_without_claiming_model_delivery(self):
		local = self.project / '.agents/rules/local.md'
		local.parent.mkdir(parents=True)
		local.write_bytes(b'Local instruction before the turn')
		result = self.begin()
		state = json.loads((self.project / result['state']).read_text(encoding='utf-8'))
		snapshot = state['instruction_snapshot']
		sources = {item['path']: item for item in snapshot['sources']}
		canonical = completion.PRIMARY / 'rules/05-verification-audit.md'
		self.assertEqual(sources[str(canonical.resolve())]['sha256'], completion._hash(canonical.read_bytes()))
		self.assertEqual(sources[str(local.resolve())]['sha256'], completion._hash(local.read_bytes()))
		self.assertFalse(snapshot['selection_verified'])
		self.assertFalse(snapshot['delivery_to_model_verified'])
		self.assertEqual(snapshot['capture_stage'], 'turn-begin')
		local.write_bytes(b'Changed after the first snapshot')
		self.begin()
		reread = json.loads((self.project / result['state']).read_text(encoding='utf-8'))
		self.assertEqual(reread['instruction_snapshot'], snapshot)
	# @used-by :mod:`unittest`
	def test_malformed_local_rule_registration_is_retained_as_an_inventory_error(self):
		manifest = self.project / '.agents/rules.json'
		manifest.parent.mkdir(parents=True)
		manifest.write_bytes(b'{"entries":')
		result = self.prepare('Analysis can still be recorded while investigating broken rules')
		state = json.loads((self.project / result['state']).read_text(encoding='utf-8'))
		snapshot = state['instruction_snapshot']
		self.assertTrue(snapshot['errors'])
		self.assertEqual(manifest.read_bytes(), b'{"entries":')
		self.assertEqual(next((item['sha256'] for item in snapshot['sources'] if item['path'] == str(manifest.resolve()))), completion._hash(manifest.read_bytes()))
	# @used-by :mod:`unittest`
	def test_snapshot_upgrade_is_not_misreported_as_capture_at_the_turn_start(self):
		result = self.begin()
		path = self.project / result['state']
		state = json.loads(path.read_text(encoding='utf-8'))
		del state['instruction_snapshot']
		path.write_text(json.dumps(state), encoding='utf-8')
		self.begin()
		self.assertEqual(json.loads(path.read_text(encoding='utf-8'))['instruction_snapshot']['capture_stage'], 'existing-state-upgrade')
	# 2026-12-23 "Switch completion and grounding consumers atomically to composite GateEngine": https://github.com/dmitry-ai/harness/issues/869
	# @used-by :mod:`unittest`
	def test_prepare_readback_is_exact_but_delivery_requires_native_completion(self):
		text = 'Answer with Unicode ꘖ.\r\n\r\n  Spaces preserved.  '
		result = self.prepare(text)
		self.assertTrue(result['ready'])
		self.assertFalse(result['delivery_verified'])
		assert_journal_response_body(self, self.saved('res'), text.encode())
		self.assertEqual(self.sync()['turns'], [])
		self.finish(text)
		delivered = self.sync()['turns'][0]
		self.assertTrue(delivered['delivery_verified'])
		self.assertFalse(delivered['recovered_after_delivery'])
		self.assertEqual(self.saved('req'), 'Check .agents.  \nExact.'.encode())
	# @used-by :mod:`unittest`
	def test_explicit_external_journal_binding_is_preserved_during_native_sync(self):
		selected = self.root / 'user selected journal'
		result = self.prepare('Selected journal response', journal_directory=selected)
		self.assertEqual(Path(result['response_file']), selected / 'res/1.md')
		with self.assertRaisesRegex(ValueError, 'different journal'):
			self.prepare('Selected journal response', journal_directory=self.root / 'another journal')
		self.finish('Selected journal response')
		self.assertTrue(self.sync()['turns'][0]['delivery_verified'])
		self.assertFalse((self.project / 'ꙮ').exists())
	# @used-by :mod:`unittest`
	def test_external_journal_cannot_bypass_the_current_client_document_gate(self):
		target = self.project / 'proposal.md'
		target.write_text('1. Current client text.', encoding='utf-8')
		request = codex.native_answers(self.project, self.cid, backend=self.home)['turns'][0]['requests'][0]['text']
		text_workflow.begin(self.project, {'kind': 'proposal', 'mode': 'edit', 'changes': 'prose', 'target': 'proposal.md', 'goal': 'Edit the requested document', 'requests': [request]})
		target.write_text('1. Changed directly without an apply receipt.', encoding='utf-8')
		selected = self.root / 'external journal'
		with self.assertRaisesRegex(ValueError, 'changed without a current apply receipt'):
			self.prepare('Claiming completion without the document check', journal_directory=selected)
		self.assertFalse((selected / 'res').exists())
	# @used-by :mod:`unittest`
	def test_sync_respects_the_custom_journal_of_an_unprepared_turn(self):
		selected = self.root / 'selected journal'
		self.begin(journal_directory=selected)
		self.finish('Actual final without preparation')
		self.assertTrue(self.sync()['valid'])
		assert_journal_response_body(self, (selected / 'res/1.md').read_bytes(), b'Actual final without preparation')
		self.assertFalse((self.project / 'ꙮ').exists())
	# @used-by :mod:`unittest`
	def test_native_sync_recovers_a_completely_skipped_prepare_once(self):
		self.finish('Already delivered answer.\n')
		first = self.sync()['turns'][0]
		self.assertTrue(first['recovered_after_delivery'])
		again = self.sync()['turns'][0]
		self.assertTrue(again['recovered_after_delivery'])
		self.assertEqual(again['journal_steps'], first['journal_steps'])
		self.assertEqual(len(journal.iter_side_step_files(self.project / 'ꙮ/≺')), 1)
	# @used-by :mod:`unittest`
	def test_concurrent_native_reconciliation_creates_one_pair(self):
		self.finish('One delivered response')
		with ThreadPoolExecutor(max_workers=3) as pool:
			results = list(pool.map(lambda _: self.sync(), range(3)))
		self.assertEqual([r['turns'][0]['journal_steps'] for r in results], [[1], [1], [1]])
		self.assertEqual(len(journal.iter_side_step_files(self.project / 'ꙮ/≺')), 1)
	# @used-by :mod:`unittest`
	def test_switching_active_native_turn_during_prepare_records_no_answer(self):
		second = str(uuid.uuid4())
		real = completion.begin
		# @used-by :meth:`TurnCompletionCodexATests.test_switching_active_native_turn_during_prepare_records_no_answer()`
		def switch(*args, **kwargs):
			result = real(*args, **kwargs)
			self.rows += self.turn_rows(second, 'New human request')
			self.write()
			r = result
			return r
		with patch.object(completion, 'begin', side_effect=switch):
			with self.assertRaisesRegex(ValueError, 'changed during preparation'):
				self.prepare('Stale response')
		self.assertFalse((self.project / 'ꙮ').exists())
if '__main__' == __name__:
	unittest.main()
