# 2026-10-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from typing import override
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import uuid
SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
# 2026-11-26 "Enforce pushed Git tags on issue-closing commits in lifecycle gates": https://github.com/dmitry-ai/harness/issues/263
from agent_tools import completion, journal, metadata, repo_tags, storage, workflow, text_workflow
from agent_tools.causal_checks import unsupported_probability_claims
from agent_tools.platforms import codex, antigravity
# 2026-11-23
# "Prepend JSON metadata headers to new journal responses":
# https://github.com/dmitry-ai/harness/issues/151
# @used-by :meth:`AntigravityCompletionTests.test_idle_and_native_terminal_status_are_both_required()`
# @used-by :meth:`CompletionCase.test_begin_reconciles_previous_delivery_in_the_same_foreground_call()`
# @used-by :meth:`CompletionCase.test_changed_delivery_preserves_prepared_journal_and_native_conflict_bytes()`
# @used-by :meth:`CompletionCase.test_changed_prepared_bytes_and_new_uncovered_request_do_not_overwrite()`
# @used-by :meth:`CompletionCase.test_foreground_integrity_check_detects_changed_journal_without_native_changes()`
# @used-by :meth:`CompletionCase.test_foreground_integrity_check_preserves_a_deleted_completed_journal_file()`
# @used-by :meth:`CompletionCase.test_missing_completed_group_receipt_cannot_create_a_duplicate_exchange()`
# @used-by :meth:`CompletionCase.test_prepare_readback_is_exact_but_delivery_requires_native_completion()`
# @used-by :meth:`CompletionCase.test_recorded_receipt_identity_tampering_is_a_preserved_conflict()`
# @used-by :meth:`CompletionCase.test_steering_during_journal_write_preserves_history_without_granting_readiness()`
# @used-by :meth:`CompletionCase.test_sync_respects_the_custom_journal_of_an_unprepared_turn()`
# @used-by :meth:`CompletionCase.test_temporary_permission_failure_reading_actual_journal_retries_next_pass()`
# @used-by :meth:`TurnJournalReconcilerTests.test_compacted_status5_steps_single_pass_authorize_and_group_helpers()`
def assert_journal_response_body(case, raw, expected):
	text = raw.decode('utf-8') if isinstance(raw, (bytes, bytearray)) else raw
	expected_text = expected.decode('utf-8') if isinstance(expected, (bytes, bytearray)) else expected
	case.assertTrue(text.startswith('```json\n{\n\t"Time":'), text[:120])
	parsed_meta, body = metadata.extract_leading_metadata_header(text)
	case.assertIsNotNone(parsed_meta)
	case.assertEqual(body, expected_text)
	return parsed_meta
# @used-by :meth:`AntigravityAddonsIntegrationTests.test_answer_check_detects_link5_doc4_verify1_and_exec5_without_disk_side_effects()`
# @used-by :meth:`AntigravityAddonsIntegrationTests.test_antigravity_journal_conversation_auto_titling_and_comma_append()`
# @used-by :meth:`AntigravityAddonsIntegrationTests.test_compaction_index_offload_stdout_bounds_delivery_cleanup_and_dry_run_non_bypass()`
# @used-by :meth:`AntigravityAddonsIntegrationTests.test_pre_invocation_hook_idempotent_turn_begin_child_skip_terminate_and_dry_run()`
# @used-by :meth:`AntigravityAddonsIntegrationTests.test_registered_empty_launcher_project_tracks_pre_init_failures_and_hands_off_to_daily_project()`
# @used-by :meth:`AntigravityAddonsIntegrationTests.test_similar_projects_parity_gate_stop_hook_pre_invocation_and_exemption()`
# @used-by :meth:`AntigravityCompletionTests.setUp()`
# @used-by :meth:`AntigravityCompletionTests.test_unfinished_parallel_subagent_turn_merges_with_next_request_and_blocks_english_stub_on_russian_request()`
# @used-by :meth:`TurnJournalReconcilerTests.test_compacted_status5_steps_single_pass_authorize_and_group_helpers()`
# @used-by :meth:`test_historical_admission.HistoricalAdmissionTests.fixture()`
# @used-by :meth:`test_path_registry.PathRegistryTests.test_redirected_userprofile_separates_os_user_home_preserves_sandboxes_and_auto_detects_a6()`
def wire(field, payload):
	# @used-by :func:`wire()`
	def varint(value):
		out = bytearray()
		while value >= 128:
			out.append(value & 127 | 128)
			value >>= 7
		out.append(value)
		r = bytes(out)
		return r
	return varint(field << 3 | 2) + varint(len(payload)) + payload
# 2026-11-03
# "Replace persistent journal daemon with foreground-only idempotent reconciliation":
# https://github.com/dmitry-ai/harness/issues/41
# @used-by :meth:`AntigravityCompletionTests.test_prepared_completed_antigravity_tail_is_monotonic_and_read_only()`
# @used-by :meth:`AntigravityCompletionTests.test_recovered_completed_antigravity_tail_is_not_retroactively_prepared()`
# @used-by :meth:`CompletionCase.test_prepared_completed_codex_tail_is_monotonic_and_read_only()`
# @used-by :meth:`CompletionCase.test_recovered_completed_codex_tail_is_not_retroactively_prepared()`
def completed_tail_is_immutable(case, *, platform, backend, prepared):
	kwargs = {'conversation': case.cid, 'platform': platform, 'backend': backend, 'watch': True}
	response = 'Immutable completed tail'
	if prepared:
		completion.prepare(case.project, response, **kwargs)
	case.finish(response)
	case.sync()
	before = case.project_snapshot()
	native = completion._native(case.project, case.cid, platform=platform, backend=backend)
	with patch.object(completion, '_now', return_value='2099-01-01T00:00:00+00:00'), patch.object(completion, '_policy', return_value={'future_policy': 'preserve completed tail'}), patch.object(storage.os, 'replace', side_effect=AssertionError('A completed tail must not be rewritten')):
		with case.assertRaisesRegex(ValueError, 'No active native user turn'):
			completion.begin(case.project, **kwargs)
		with case.assertRaisesRegex(ValueError, 'No active native user turn'):
			completion.prepare(case.project, response, **kwargs)
		case.assertEqual(case.project_snapshot(), before)
		tail = {**native, 'active_turn_id': native['turns'][-1]['turn_id']}
		with patch.object(completion, '_native', return_value=tail):
			begun = completion.begin(case.project, **kwargs)
			again = completion.prepare(case.project, response, **kwargs)
			with case.assertRaisesRegex(ValueError, 'Delivered response bytes are immutable'):
				completion.prepare(case.project, 'A different proposed response', **kwargs)
	case.assertEqual(begun['status'], 'delivered')
	case.assertEqual(again['status'], 'delivered')
	case.assertTrue(again['delivery_verified'])
	case.assertEqual(again['preparation_verified'], prepared)
	case.assertEqual(case.project_snapshot(), before)
	state_file = next((case.project / 'ꘖ/data/turns').glob('*.json'))
	state = json.loads(state_file.read_text(encoding='utf-8'))
	case.assertEqual(state['status'], 'delivered')
	case.assertEqual(state['prepared'] is not None, prepared)
# 2026-11-03
# "Replace persistent journal daemon with foreground-only idempotent reconciliation":
# https://github.com/dmitry-ai/harness/issues/41
# 2026-11-20
# "Remove retired journal-watch subsystem and prune delivered checkpoint recovery directories":
# https://github.com/dmitry-ai/harness/issues/105
# @used-by :meth:`AntigravityCompletionTests.test_explicit_sync_preserves_real_antigravity_admission_scope()`
# @used-by :meth:`CompletionCase.test_explicit_once_preserves_real_admission_scope_and_binding()`
def foreground_sync_preserves_admitted_delivery(case, *, platform, backend):
	case.finish('Foreground admission result')
	first = completion.sync(case.project, case.cid, platform=platform, backend=backend)
	case.assertTrue(first['valid'], first)
	case.assertEqual(first['turns'][0]['admission_verification']['scope'], 'original_publication_admission')
	before = {path.relative_to(case.root).as_posix(): (path.read_bytes(), path.stat().st_mtime_ns) for path in case.root.rglob('*') if path.is_file()}
	with patch.object(completion, '_now', return_value='2099-01-01T00:00:00+00:00'), patch.object(storage.os, 'replace', side_effect=AssertionError('Repeated explicit scans must preserve admission and turn bytes')):
		case.assertEqual(completion.sync(case.project, case.cid, platform=platform, backend=backend), first)
	after = {path.relative_to(case.root).as_posix(): (path.read_bytes(), path.stat().st_mtime_ns) for path in case.root.rglob('*') if path.is_file()}
	case.assertEqual(after, before)
# 2026-11-13
# "Extract AnswerPreparationRunner class from prepare in completion.py, add typed gate_id readiness tracking, deduplicate native trace loading, and unify resolve_journal_dir":
# https://github.com/dmitry-ai/harness/issues/57
class AnswerPreparationRunnerTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_gate_id_auto_clearing_and_resolve_journal_dir(self):
		with tempfile.TemporaryDirectory() as temp:
			base = Path(temp)
			meta = base / 'meta'
			(meta / '_/ꙮ').mkdir(parents=True, exist_ok=True)
			root_j = base / 'root_j'
			(root_j / 'ꙮ').mkdir(parents=True, exist_ok=True)
			(root_j / 'ꙮ/README.md').write_text('# Journal\n', encoding='utf-8')
			legacy_proj = base / 'legacy_proj'
			(legacy_proj / 'ꙮ/1 - Analysis/req').mkdir(parents=True, exist_ok=True)
			proj = base / 'proj'
			(proj / 'ꘖ/KB').mkdir(parents=True, exist_ok=True)
			(proj / 'ꘖ/data').mkdir(parents=True, exist_ok=True)
			(proj / 'ꘖ/project.json').write_text('{"job_id":"p1"}', encoding='utf-8')
			self.assertEqual((meta / '_/ꙮ').resolve(), journal.resolve_journal_dir(meta))
			self.assertEqual((root_j / 'ꙮ').resolve(), journal.resolve_journal_dir(root_j))
			self.assertEqual((legacy_proj / 'ꙮ/1 - Analysis').resolve(), journal.resolve_journal_dir(legacy_proj))
			self.assertEqual((proj / 'ꙮ').resolve(), journal.resolve_journal_dir(proj))
			note = proj / 'ꘖ/KB/Notes.md'
			note.write_text('Unregistered H-1 hypothesis.\n', encoding='utf-8')
			wf_path = proj / 'ꘖ/data/workflow.json'
			wf_base = {'schema_version': 1, 'project_root': str(proj.resolve()), 'job_id': 'p1', 'stages': {}, 'questions': {}, 'reviews': [], 'events': []}
			wf_path.write_text(json.dumps({**wf_base, 'requests': []}), encoding='utf-8')
			req = {'id': 'r-1', 'text': 'Check system behavior', 'native_step': 1}
			turn = {'turn_id': 't-1', 'start_step': 1, 'owned': True, 'aborted': False, 'completed': False, 'requests': [req], 'touched_files': [str(note)]}
			native = {'platform': 'antigravity', 'native_backend': str(base), 'conversation_id': str(uuid.uuid4()), 'primary': True, 'active_turn_id': 't-1', 'turns': [turn], 'source_file': 'trace.jsonl'}
			with patch.object(completion, '_native', return_value=native):
				res_begin = completion.begin(proj, native['conversation_id'], platform='antigravity', backend=base)
				with self.assertRaisesRegex(ValueError, 'KB-2 / DOC-1 violation'):
					completion.AnswerPreparationRunner(proj.resolve(), 'Verified answer text for user request.', res_begin, native, turn).run()
				state_path = proj / 'ꘖ/data/turns' / (res_begin['turn_key'] + '.json')
				saved = json.loads(state_path.read_text(encoding='utf-8'))
				self.assertEqual('factual_kb_note', saved['readiness_check']['gate_id'])
				note.write_text('Purely factual observation note.\n', encoding='utf-8')
				_, cleared = completion._state(proj, native, turn)
				self.assertNotIn('readiness_check', cleared)
				completion._persist(state_path, cleared)
				with self.assertRaisesRegex(ValueError, 'Adopt current requests'):
					completion.AnswerPreparationRunner(proj.resolve(), 'Verified answer text for user request.', res_begin, native, turn).run()
				saved_wf = json.loads(state_path.read_text(encoding='utf-8'))
				self.assertEqual('workflow_adoption', saved_wf['readiness_check']['gate_id'])
				wf_path.write_text(json.dumps({**wf_base, 'requests': [req]}), encoding='utf-8')
				_, cleared_wf = completion._state(proj, native, turn)
				self.assertNotIn('readiness_check', cleared_wf)
				completion._persist(state_path, cleared_wf)
				src_doc = proj / 'ꘖ/KB/Module.md'
				src_doc.write_text('Fact line.\n', encoding='utf-8')
				ev_turn = {**turn, 'compaction': {'occurred': True, 'last_checkpoint_step': 5, 'checkpoint_steps': [5], 'pre_checkpoint_tool_steps': [2], 'recovered_in_trace': True, 'evicted_unreread_files': [src_doc.resolve().as_posix()]}}
				ev_native = {**native, 'turns': [ev_turn]}
				cite_resp = f'Confirmed in [Module.md](file:///{src_doc.resolve().as_posix()}).'
				with self.assertRaisesRegex(ValueError, 'cited in response without re-reading'):
					completion.AnswerPreparationRunner(proj.resolve(), cite_resp, res_begin, ev_native, ev_turn).run()
				_, still_blocked = completion._state(proj, ev_native, ev_turn)
				self.assertEqual('evicted_citations', still_blocked['readiness_check']['gate_id'])
				reread_turn = {**ev_turn, 'compaction': {**ev_turn['compaction'], 'evicted_unreread_files': []}}
				_, cleared_ev = completion._state(proj, {**native, 'turns': [reread_turn]}, reread_turn)
				self.assertNotIn('readiness_check', cleared_ev)
	# 2026-11-21
	# "Wire automatic journal upgrade and bucketed step resolution across Harness subsystems":
	# https://github.com/dmitry-ai/harness/issues/109
	# @used-by :mod:`unittest`
	def test_automatic_journal_only_upgrade_and_cli_subcommand(self):
		from contextlib import redirect_stdout
		from io import StringIO
		from agent_tools import path_registry, upwork_project as up
		with tempfile.TemporaryDirectory() as temp:
			base = Path(temp)
			v1 = base / 'v1_proj'
			(v1 / 'KB').mkdir(parents=True, exist_ok=True)
			(v1 / 'KB/Project.md').write_text('# Manual KB\n', encoding='utf-8')
			(v1 / 'ꙮ/0').mkdir(parents=True, exist_ok=True)
			(v1 / 'ꙮ/0/Context.md').write_text('# Legacy context\n', encoding='utf-8')
			(v1 / 'ꙮ/1 - Analysis/req').mkdir(parents=True, exist_ok=True)
			(v1 / 'ꙮ/1 - Analysis/res').mkdir(parents=True, exist_ok=True)
			(v1 / 'ꙮ/1 - Analysis/req/1.md').write_text('Req 1\n', encoding='utf-8')
			(v1 / 'ꙮ/1 - Analysis/res/1.md').write_text('Res 1\n', encoding='utf-8')
			(v1 / 'ꙮ/1 - Analysis/req/25.md').write_text('Req 25\n', encoding='utf-8')
			(v1 / 'ꙮ/1 - Analysis/res/25.md').write_text('Res 25\n', encoding='utf-8')
			(v1 / '.agents').mkdir(parents=True, exist_ok=True)
			(v1 / '.agents/paths.json').write_text(json.dumps({'version': 1, 'profile': 'upwork', 'paths': {'journal_dir': '${JOURNAL_ROOT_DIR}/1 - Analysis'}}), encoding='utf-8')
			buf_dry = StringIO()
			with redirect_stdout(buf_dry):
				self.assertEqual(0, up.main(['journal-upgrade', str(v1), '--dry-run']))
			dry = json.loads(buf_dry.getvalue())
			self.assertFalse(dry['upgraded'])
			self.assertTrue(dry['dry_run'])
			self.assertEqual(4, dry['moved_files'])
			self.assertTrue((v1 / 'ꙮ/1 - Analysis/req/1.md').is_file())
			req = {'id': 'r-1', 'text': 'Next work on project', 'native_step': 1}
			turn = {'turn_id': 't-1', 'start_step': 1, 'owned': True, 'aborted': False, 'completed': False, 'requests': [req], 'touched_files': []}
			native = {'platform': 'antigravity', 'native_backend': str(base), 'conversation_id': str(uuid.uuid4()), 'primary': True, 'active_turn_id': 't-1', 'turns': [turn], 'source_file': 'trace.jsonl'}
			with patch.object(completion, '_native', return_value=native):
				completion.begin(v1, native['conversation_id'], platform='antigravity', backend=base)
			self.assertFalse((v1 / 'ꙮ/1 - Analysis').exists())
			self.assertEqual('Req 1\n', (v1 / 'ꙮ/≻/1–20/1.md').read_text(encoding='utf-8'))
			self.assertEqual('Res 25\n', (v1 / 'ꙮ/≺/21–40/25.md').read_text(encoding='utf-8'))
			self.assertEqual('# Legacy context\n', (v1 / 'ꙮ/0/Context.md').read_text(encoding='utf-8'))
			self.assertEqual('# Manual KB\n', (v1 / 'KB/Project.md').read_text(encoding='utf-8'))
			pp = path_registry.project_paths(v1, exact_root=True)
			self.assertEqual(1, pp.fs_version)
			self.assertEqual(3, pp.journal_version)
			self.assertEqual('${JOURNAL_ROOT_DIR}', json.loads((v1 / '.agents/paths.json').read_text(encoding='utf-8'))['paths']['journal_dir'])
			buf_idemp = StringIO()
			with redirect_stdout(buf_idemp):
				self.assertEqual(0, up.main(['journal-upgrade', str(v1)]))
			idemp = json.loads(buf_idemp.getvalue())
			self.assertFalse(idemp['upgraded'])
			self.assertEqual(3, idemp['to_version'])
			self.assertEqual(2, idemp['verified_steps'])
# 2026-11-13
# "Extract CodexTurnScanner class from native_answers in platforms/codex.py with completion_service_steps parity and cached subagent indexing":
# https://github.com/dmitry-ai/harness/issues/61
class CodexTurnScannerTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_service_steps_parity_subagent_cache_and_bfs_depth_cap(self):
		with tempfile.TemporaryDirectory() as temp:
			base = Path(temp)
			proj = base / 'proj'
			proj.mkdir()
			home = base / 'codex'
			(home / 'sessions').mkdir(parents=True)
			parent_id = str(uuid.uuid4())
			turn_id = str(uuid.uuid4())
			rows = [{'type': 'session_meta', 'payload': {'id': parent_id, 'cwd': str(proj), 'source': 'vscode'}}, {'type': 'event_msg', 'payload': {'type': 'task_started', 'turn_id': turn_id}}, {'type': 'turn_context', 'payload': {'turn_id': turn_id, 'cwd': str(proj)}}, {'type': 'response_item', 'payload': {'type': 'message', 'role': 'user', 'internal_chat_message_metadata_passthrough': {'content_item_kinds': ['user.text'], 'turn_id': turn_id}, 'content': [{'type': 'input_text', 'text': 'Inspect Codex scanner parity.'}]}}, {'type': 'response_item', 'payload': {'type': 'function_call', 'name': 'exec_command', 'call_id': 'c1', 'arguments': json.dumps({'cmd': 'python harness.py turn-begin'})}}, {'type': 'response_item', 'payload': {'type': 'function_call', 'name': 'write_file', 'call_id': 'c2', 'arguments': json.dumps({'Path': str(proj / 'ꘖ/data/scratch/answer-x.md')})}}, {'type': 'response_item', 'payload': {'type': 'function_call', 'name': 'read_file', 'call_id': 'c3', 'arguments': json.dumps({'Path': str(proj / 'notes.md')})}}]
			p_path = home / 'sessions' / (parent_id + '.jsonl')
			p_path.write_text(''.join((json.dumps(r_item) + '\n' for r_item in rows)), encoding='utf-8')
			conn = sqlite3.connect(home / 'state_5.sqlite')
			conn.execute('CREATE TABLE IF NOT EXISTS threads(id TEXT PRIMARY KEY,rollout_path TEXT,agent_path TEXT)')
			conn.execute('INSERT OR REPLACE INTO threads VALUES(?,?,NULL)', (parent_id, str(p_path)))
			chain_parent = parent_id
			chain_ids = []
			for depth_idx in range(1, 7):
				cid = str(uuid.uuid4())
				chain_ids.append(cid)
				c_rows = [{'type': 'session_meta', 'payload': {'id': cid, 'cwd': str(proj), 'source': {'subagent': {'thread_spawn': {'parent_thread_id': chain_parent, 'agent_path': f'/root/af_{depth_idx}'}}}}}, {'type': 'response_item', 'payload': {'type': 'function_call', 'name': 'write_file', 'call_id': f'sc_{depth_idx}', 'arguments': json.dumps({'Path': f'depth_{depth_idx}.txt'})}}]
				c_path = home / 'sessions' / (cid + '.jsonl')
				c_path.write_text(''.join((json.dumps(x) + '\n' for x in c_rows)), encoding='utf-8')
				conn.execute('INSERT OR REPLACE INTO threads VALUES(?,?,?)', (cid, str(c_path), f'/root/af_{depth_idx}'))
				chain_parent = cid
			conn.commit()
			conn.close()
			codex._SUBAGENT_PARENT_CACHE.clear()
			res1 = codex.native_answers(proj, parent_id, backend=home)
			del1 = res1['turns'][0]['delegation']
			self.assertEqual(3, del1['tool_step_count'])
			self.assertEqual(1, del1['max_unpersisted_step_streak'])
			self.assertEqual([str(proj / 'ꘖ/data/scratch/answer-x.md'), 'depth_1.txt', 'depth_2.txt', 'depth_3.txt', 'depth_4.txt'], res1['turns'][0]['touched_files'])
			self.assertEqual(6, len(codex._SUBAGENT_PARENT_CACHE))
			orig_open = Path.open
			child_names = {cid + '.jsonl' for cid in chain_ids}
			opened_headers = []
			# @used-by :meth:`CodexTurnScannerTests.test_service_steps_parity_subagent_cache_and_bfs_depth_cap()`
			def tracked_open(self_p, mode='r', *a, **kw):
				if 'r' == mode and self_p.name in child_names:
					opened_headers.append(self_p.name)
				return orig_open(self_p, mode, *a, **kw)
			with patch.object(Path, 'open', tracked_open):
				res2 = codex.native_answers(proj, parent_id, backend=home)
			self.assertEqual([], opened_headers)
			self.assertEqual(res1['turns'][0]['touched_files'], res2['turns'][0]['touched_files'])
# 2026-10-23
# "Implement turn-completion contract, journal watcher, primary source admission, and Codex root AGENTS.md loader":
# https://github.com/dmitry-ai/harness/issues/16
# 2026-10-31
# "Reorganize AI into universal harness repository, translate rules and documentation to English, format per P.md, and enforce issue-driven Git workflow":
# https://github.com/dmitry-ai/harness/issues/26
class CompletionCase(unittest.TestCase):
	# 2026-11-26
	# "Apply cross-reference annotations across Harness Python and JavaScript":
	# https://github.com/dmitry-ai/harness/issues/305
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self):
		self.temp = tempfile.TemporaryDirectory()
		self.addCleanup(self.temp.cleanup)
		self.root = Path(self.temp.name)
		self.project = self.root / 'ordinary analysis'
		self.project.mkdir()
		self.home = self.root / 'codex'
		(self.home / 'sessions').mkdir(parents=True)
		self.cid, self.turn = (str(uuid.uuid4()), str(uuid.uuid4()))
		self.path = self.home / 'sessions' / (self.cid + '.jsonl')
		self.rows = [self.meta(), *self.turn_rows(self.turn, 'Check .agents.  \nExact.')]
		self.write()
	# @used-by :meth:`CompletionCase.setUp()`
	# @used-by :meth:`CompletionCase.test_child_foreign_root_and_foreign_profile_never_create_user_pairs()`
	def meta(self, *, root=None, child=False):
		return {'type': 'session_meta', 'payload': {'id': self.cid, 'cwd': str(root or self.project), 'source': {'subagent': {'thread_spawn': {'parent_thread_id': str(uuid.uuid4())}}} if child else 'vscode'}}
	# @used-by :meth:`CompletionCase.setUp()`
	# @used-by :meth:`CompletionCase.test_begin_reconciles_previous_delivery_in_the_same_foreground_call()`
	# @used-by :meth:`CompletionCase.test_changed_prepared_bytes_and_new_uncovered_request_do_not_overwrite()`
	# @used-by :meth:`CompletionCase.test_child_foreign_root_and_foreign_profile_never_create_user_pairs()`
	# @used-by :meth:`CompletionCase.test_injected_user_context_is_excluded_and_steered_requests_are_both_saved()`
	# @used-by :meth:`CompletionCase.test_same_words_in_two_native_turns_are_two_exchanges()`
	# @used-by :meth:`CompletionCase.test_steering_during_begin_invalidates_the_prepared_request_snapshot()`
	# @used-by :meth:`CompletionCase.test_steering_during_journal_write_preserves_history_without_granting_readiness()`
	# @used-by :meth:`CompletionCase.test_switching_active_native_turn_during_prepare_records_no_answer()`
	# @used-by :meth:`CompletionCase.test_waiting_for_writer_lock_does_not_allow_a_stale_ready_result()`
	# @used-by :meth:`test_historical_admission.HistoricalAdmissionTests.fixture()`
	def turn_rows(self, turn, text):
		return [{'type': 'event_msg', 'payload': {'type': 'task_started', 'turn_id': turn}}, {'type': 'turn_context', 'payload': {'turn_id': turn, 'cwd': str(self.project)}}, {'type': 'response_item', 'payload': {'type': 'message', 'role': 'user', 'internal_chat_message_metadata_passthrough': {'content_item_kinds': ['user.text'], 'turn_id': turn}, 'content': [{'type': 'input_text', 'text': text}]}}]
	# @used-by :meth:`CompletionCase.finish()`
	# @used-by :meth:`CompletionCase.setUp()`
	# @used-by :meth:`CompletionCase.test_begin_reconciles_previous_delivery_in_the_same_foreground_call()`
	# @used-by :meth:`CompletionCase.test_changed_prepared_bytes_and_new_uncovered_request_do_not_overwrite()`
	# @used-by :meth:`CompletionCase.test_child_foreign_root_and_foreign_profile_never_create_user_pairs()`
	# @used-by :meth:`CompletionCase.test_codex_compaction_and_adhoc_http_fetch_gates()`
	# @used-by :meth:`CompletionCase.test_partial_final_aborted_turn_and_commentary_are_not_delivery()`
	# @used-by :meth:`CompletionCase.test_steering_during_begin_invalidates_the_prepared_request_snapshot()`
	# @used-by :meth:`CompletionCase.test_steering_during_journal_write_preserves_history_without_granting_readiness()`
	# @used-by :meth:`CompletionCase.test_switching_active_native_turn_during_prepare_records_no_answer()`
	# @used-by :meth:`CompletionCase.test_unflagged_git_read_in_active_turn_blocks_answer_prepare()`
	# @used-by :meth:`CompletionCase.test_waiting_for_writer_lock_does_not_allow_a_stale_ready_result()`
	def write(self):
		self.path.write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in self.rows)), encoding='utf-8')
		connection = sqlite3.connect(self.home / 'state_5.sqlite')
		connection.execute('CREATE TABLE IF NOT EXISTS threads(id TEXT PRIMARY KEY,rollout_path TEXT,agent_path TEXT)')
		connection.execute('INSERT OR REPLACE INTO threads VALUES(?,?,NULL)', (self.cid, str(self.path)))
		connection.commit()
		connection.close()
	# @used-by :meth:`CompletionCase.assert_repeated_delivery_is_read_only()`
	# @used-by :meth:`CompletionCase.registered_delivery()`
	# @used-by :meth:`CompletionCase.test_begin_reconciles_previous_delivery_in_the_same_foreground_call()`
	# @used-by :meth:`CompletionCase.test_begun_but_unprepared_turn_is_reported_as_late_recovery()`
	# @used-by :meth:`CompletionCase.test_changed_delivery_preserves_prepared_journal_and_native_conflict_bytes()`
	# @used-by :meth:`CompletionCase.test_changed_prepared_bytes_and_new_uncovered_request_do_not_overwrite()`
	# @used-by :meth:`CompletionCase.test_complete_group_metadata_tamper_does_not_pass_historical_identity()`
	# @used-by :meth:`CompletionCase.test_concurrent_native_reconciliation_creates_one_pair()`
	# @used-by :meth:`CompletionCase.test_explicit_external_journal_binding_is_preserved_during_native_sync()`
	# @used-by :meth:`CompletionCase.test_injected_user_context_is_excluded_and_steered_requests_are_both_saved()`
	# @used-by :meth:`CompletionCase.test_legacy_complete_group_without_turn_state_exposes_proof_gap_without_readmission()`
	# @used-by :meth:`CompletionCase.test_matching_native_request_ids_reuse_an_existing_record_answer_group()`
	# @used-by :meth:`CompletionCase.test_native_sync_recovers_a_completely_skipped_prepare_once()`
	# @used-by :meth:`CompletionCase.test_old_exact_native_turn_receipts_are_not_duplicated()`
	# @used-by :meth:`CompletionCase.test_partial_final_aborted_turn_and_commentary_are_not_delivery()`
	# @used-by :meth:`CompletionCase.test_partial_jsonl_and_disagreeing_native_final_are_not_verified()`
	# @used-by :meth:`CompletionCase.test_prepare_readback_is_exact_but_delivery_requires_native_completion()`
	# @used-by :meth:`CompletionCase.test_recorded_receipt_identity_tampering_is_a_preserved_conflict()`
	# @used-by :meth:`CompletionCase.test_repeated_conflict_preserves_all_domain_bytes_and_mtimes()`
	# @used-by :meth:`CompletionCase.test_same_words_in_two_native_turns_are_two_exchanges()`
	# @used-by :meth:`CompletionCase.test_steering_during_journal_write_preserves_history_without_granting_readiness()`
	# @used-by :meth:`CompletionCase.test_sync_respects_the_custom_journal_of_an_unprepared_turn()`
	# @used-by :meth:`CompletionCase.test_tracked_prepare_preserves_finalizer_receipt_without_duplicate_pair()`
	def finish(self, text, *, turn=None, completed=True, event_text=None):
		self.rows.append({'type': 'response_item', 'payload': {'type': 'message', 'role': 'assistant', 'status': 'completed', 'phase': 'final_answer', 'content': [{'type': 'output_text', 'text': text}]}})
		if completed:
			self.rows.append({'type': 'event_msg', 'payload': {'type': 'task_complete', 'turn_id': turn or self.turn, 'last_agent_message': text if None is event_text else event_text}})
		self.write()
	# @used-by :meth:`CompletionCase.test_begun_but_unprepared_turn_is_reported_as_late_recovery()`
	# @used-by :meth:`CompletionCase.test_child_foreign_root_and_foreign_profile_never_create_user_pairs()`
	# @used-by :meth:`CompletionCase.test_instruction_snapshot_inventories_sources_without_claiming_model_delivery()`
	# @used-by :meth:`CompletionCase.test_ordinary_analysis_needs_no_article_or_fabricated_intake()`
	# @used-by :meth:`CompletionCase.test_snapshot_upgrade_is_not_misreported_as_capture_at_the_turn_start()`
	# @used-by :meth:`CompletionCase.test_sync_respects_the_custom_journal_of_an_unprepared_turn()`
	def begin(self, **kw):
		return completion.begin(self.project, self.cid, platform='codex', backend=self.home, watch=False, **kw)
	# @used-by :meth:`CompletionCase.assert_repeated_delivery_is_read_only()`
	# @used-by :meth:`CompletionCase.test_changed_delivery_preserves_prepared_journal_and_native_conflict_bytes()`
	# @used-by :meth:`CompletionCase.test_changed_prepared_bytes_and_new_uncovered_request_do_not_overwrite()`
	# @used-by :meth:`CompletionCase.test_child_foreign_root_and_foreign_profile_never_create_user_pairs()`
	# @used-by :meth:`CompletionCase.test_codex_compaction_and_adhoc_http_fetch_gates()`
	# @used-by :meth:`CompletionCase.test_complete_group_metadata_tamper_does_not_pass_historical_identity()`
	# @used-by :meth:`CompletionCase.test_explicit_external_journal_binding_is_preserved_during_native_sync()`
	# @used-by :meth:`CompletionCase.test_external_journal_cannot_bypass_the_current_client_document_gate()`
	# @used-by :meth:`CompletionCase.test_malformed_local_rule_registration_is_retained_as_an_inventory_error()`
	# @used-by :meth:`CompletionCase.test_prepare_readback_is_exact_but_delivery_requires_native_completion()`
	# @used-by :meth:`CompletionCase.test_repeated_answer_preparation_preserves_original_recording_time()`
	# @used-by :meth:`CompletionCase.test_repeated_conflict_preserves_all_domain_bytes_and_mtimes()`
	# @used-by :meth:`CompletionCase.test_steering_during_begin_invalidates_the_prepared_request_snapshot()`
	# @used-by :meth:`CompletionCase.test_steering_during_journal_write_preserves_history_without_granting_readiness()`
	# @used-by :meth:`CompletionCase.test_switching_active_native_turn_during_prepare_records_no_answer()`
	# @used-by :meth:`CompletionCase.test_tracked_initial_analysis_still_requires_answer_bound_approval()`
	# @used-by :meth:`CompletionCase.test_tracked_prepare_preserves_finalizer_receipt_without_duplicate_pair()`
	# @used-by :meth:`CompletionCase.test_unflagged_git_read_in_active_turn_blocks_answer_prepare()`
	# @used-by :meth:`CompletionCase.test_waiting_for_writer_lock_does_not_allow_a_stale_ready_result()`
	def prepare(self, text, **kw):
		return completion.prepare(self.project, text, self.cid, platform='codex', backend=self.home, watch=False, **kw)
	# @used-by :meth:`CompletionCase.assert_repeated_delivery_is_read_only()`
	# @used-by :meth:`CompletionCase.registered_delivery()`
	# @used-by :meth:`CompletionCase.test_begun_but_unprepared_turn_is_reported_as_late_recovery()`
	# @used-by :meth:`CompletionCase.test_changed_delivery_preserves_prepared_journal_and_native_conflict_bytes()`
	# @used-by :meth:`CompletionCase.test_changed_prepared_bytes_and_new_uncovered_request_do_not_overwrite()`
	# @used-by :meth:`CompletionCase.test_child_foreign_root_and_foreign_profile_never_create_user_pairs()`
	# @used-by :meth:`CompletionCase.test_complete_group_metadata_tamper_does_not_pass_historical_identity()`
	# @used-by :meth:`CompletionCase.test_concurrent_native_reconciliation_creates_one_pair()`
	# @used-by :meth:`CompletionCase.test_explicit_external_journal_binding_is_preserved_during_native_sync()`
	# @used-by :meth:`CompletionCase.test_foreground_integrity_check_detects_changed_journal_without_native_changes()`
	# @used-by :meth:`CompletionCase.test_foreground_integrity_check_preserves_a_deleted_completed_journal_file()`
	# @used-by :meth:`CompletionCase.test_injected_user_context_is_excluded_and_steered_requests_are_both_saved()`
	# @used-by :meth:`CompletionCase.test_legacy_complete_group_without_turn_state_exposes_proof_gap_without_readmission()`
	# @used-by :meth:`CompletionCase.test_matching_native_request_ids_reuse_an_existing_record_answer_group()`
	# @used-by :meth:`CompletionCase.test_missing_completed_group_receipt_cannot_create_a_duplicate_exchange()`
	# @used-by :meth:`CompletionCase.test_native_sync_recovers_a_completely_skipped_prepare_once()`
	# @used-by :meth:`CompletionCase.test_old_exact_native_turn_receipts_are_not_duplicated()`
	# @used-by :meth:`CompletionCase.test_partial_final_aborted_turn_and_commentary_are_not_delivery()`
	# @used-by :meth:`CompletionCase.test_partial_jsonl_and_disagreeing_native_final_are_not_verified()`
	# @used-by :meth:`CompletionCase.test_prepare_readback_is_exact_but_delivery_requires_native_completion()`
	# @used-by :meth:`CompletionCase.test_recorded_receipt_identity_tampering_is_a_preserved_conflict()`
	# @used-by :meth:`CompletionCase.test_repeated_conflict_preserves_all_domain_bytes_and_mtimes()`
	# @used-by :meth:`CompletionCase.test_same_words_in_two_native_turns_are_two_exchanges()`
	# @used-by :meth:`CompletionCase.test_steering_during_journal_write_preserves_history_without_granting_readiness()`
	# @used-by :meth:`CompletionCase.test_sync_respects_the_custom_journal_of_an_unprepared_turn()`
	# @used-by :meth:`CompletionCase.test_temporary_permission_failure_reading_actual_journal_retries_next_pass()`
	# @used-by :meth:`CompletionCase.test_tracked_prepare_preserves_finalizer_receipt_without_duplicate_pair()`
	def sync(self, **kw):
		return completion.sync(self.project, self.cid, platform='codex', backend=self.home, **kw)
	# @used-by :meth:`CompletionCase.test_begin_reconciles_previous_delivery_in_the_same_foreground_call()`
	# @used-by :meth:`CompletionCase.test_changed_delivery_preserves_prepared_journal_and_native_conflict_bytes()`
	# @used-by :meth:`CompletionCase.test_changed_prepared_bytes_and_new_uncovered_request_do_not_overwrite()`
	# @used-by :meth:`CompletionCase.test_foreground_integrity_check_preserves_a_deleted_completed_journal_file()`
	# @used-by :meth:`CompletionCase.test_injected_user_context_is_excluded_and_steered_requests_are_both_saved()`
	# @used-by :meth:`CompletionCase.test_missing_completed_group_receipt_cannot_create_a_duplicate_exchange()`
	# @used-by :meth:`CompletionCase.test_prepare_readback_is_exact_but_delivery_requires_native_completion()`
	# @used-by :meth:`CompletionCase.test_recorded_receipt_identity_tampering_is_a_preserved_conflict()`
	# @used-by :meth:`CompletionCase.test_steering_during_journal_write_preserves_history_without_granting_readiness()`
	# @used-by :meth:`CompletionCase.test_tracked_prepare_preserves_finalizer_receipt_without_duplicate_pair()`
	def saved(self, sub, step=1):
		side = '≻' if sub in ('req', '≻') else '≺'
		return journal.step_file(self.project / 'ꙮ' / side, step).read_bytes()
	# 2026-11-03
	# "Replace persistent journal daemon with foreground-only idempotent reconciliation":
	# https://github.com/dmitry-ai/harness/issues/41
	# @used-by :meth:`CompletionCase.assert_repeated_delivery_is_read_only()`
	# @used-by :meth:`CompletionCase.test_legacy_complete_group_without_turn_state_exposes_proof_gap_without_readmission()`
	# @used-by :meth:`CompletionCase.test_repeated_answer_preparation_preserves_original_recording_time()`
	# @used-by :meth:`CompletionCase.test_repeated_conflict_preserves_all_domain_bytes_and_mtimes()`
	def project_snapshot(self):
		return {path.relative_to(self.project).as_posix(): (path.read_bytes(), path.stat().st_mtime_ns) for path in self.project.rglob('*') if path.is_file()}
	# @used-by :meth:`CompletionCase.test_repeated_prepared_delivery_preserves_all_domain_bytes_and_mtimes()`
	# @used-by :meth:`CompletionCase.test_repeated_recovered_delivery_preserves_all_domain_bytes_and_mtimes()`
	def assert_repeated_delivery_is_read_only(self, *, prepared):
		if prepared:
			self.prepare('Stable native response')
		self.finish('Stable native response')
		first = self.sync()
		before = self.project_snapshot()
		with patch.object(completion, '_now', return_value='2099-01-01T00:00:00+00:00'), patch.object(completion, '_policy', return_value={'future_policy': 'must not replace historical grounds'}), patch.object(storage.os, 'replace', side_effect=AssertionError('An unchanged domain state must not be replaced')):
			self.assertEqual(self.sync(), first)
		self.assertEqual(self.project_snapshot(), before)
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
	# 2026-10-24
	# "Enforce Git --no-optional-locks read gate, add git_shim.py wrapper, and add PreToolUse rules budget and server hygiene gates":
	# https://github.com/dmitry-ai/harness/issues/17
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
	# 2026-10-31
	# "Prevent rogue ꘖ directory outside harness meta repo, remove mirror logic, and recognize GIT_OPTIONAL_LOCKS in git gate":
	# https://github.com/dmitry-ai/harness/issues/28
	# @used-by :mod:`unittest`
	def test_unflagged_git_read_allows_env_assignment(self):
		from agent_tools.git_gate import unflagged_git_read_commands
		self.assertEqual(unflagged_git_read_commands('$env:GIT_OPTIONAL_LOCKS="0"; git status --short'), [])
		self.assertEqual(unflagged_git_read_commands('GIT_OPTIONAL_LOCKS=0 git status --short'), [])
		self.assertEqual(unflagged_git_read_commands('git --no-optional-locks status --short'), [])
		self.assertEqual(unflagged_git_read_commands('git status --short'), ['git status --short'])
	# 2026-10-30
	# "Harden answer-prepare against CHECKPOINT context compaction data loss, ad-hoc shell HTTP bypasses, and mature-project journal deadlocks":
	# https://github.com/dmitry-ai/harness/issues/21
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
	# @used-by :mod:`unittest`
	def test_prepare_readback_is_exact_but_delivery_requires_native_completion(self):
		text = 'Answer with Unicode ꘖ.\r\n  Spaces preserved.  '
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
		# @used-by :meth:`CompletionCase.test_switching_active_native_turn_during_prepare_records_no_answer()`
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
	# @used-by :mod:`unittest`
	def test_steering_during_begin_invalidates_the_prepared_request_snapshot(self):
		original = completion.begin
		# @used-by :meth:`CompletionCase.test_steering_during_begin_invalidates_the_prepared_request_snapshot()`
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
		# @used-by :meth:`CompletionCase.test_waiting_for_writer_lock_does_not_allow_a_stale_ready_result()`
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
		# @used-by :meth:`CompletionCase.test_steering_during_journal_write_preserves_history_without_granting_readiness()`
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
	# @used-by :meth:`CompletionCase.test_tracked_initial_analysis_still_requires_answer_bound_approval()`
	# @used-by :meth:`CompletionCase.test_tracked_prepare_preserves_finalizer_receipt_without_duplicate_pair()`
	def tracked(self):
		native = codex.native_answers(self.project, self.cid, backend=self.home)
		request = native['turns'][0]['requests'][0]
		marker = self.project / 'ꘖ/project.json'
		marker.parent.mkdir(parents=True, exist_ok=True)
		marker.write_text(json.dumps({'job_id': '~1234567890123456789'}), encoding='utf-8')
		state = workflow.load(self.project)
		state['requests'] = [request]
		path = workflow.state_path(self.project)
		path.parent.mkdir(parents=True, exist_ok=True)
		path.write_text(json.dumps(state), encoding='utf-8')
		r = path
		return r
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
		# @used-by :meth:`CompletionCase.test_tracked_prepare_preserves_finalizer_receipt_without_duplicate_pair()`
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
		# 2026-11-10
		# "Isolate turn scratch answer files, allow pre-delivery response re-preparation, and enforce preemptive step/compaction budget stop":
		# https://github.com/dmitry-ai/harness/issues/49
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
	# @used-by :meth:`CompletionCase.test_foreground_integrity_check_detects_changed_journal_without_native_changes()`
	# @used-by :meth:`CompletionCase.test_foreground_integrity_check_preserves_a_deleted_completed_journal_file()`
	# @used-by :meth:`CompletionCase.test_missing_completed_group_receipt_cannot_create_a_duplicate_exchange()`
	# @used-by :meth:`CompletionCase.test_temporary_permission_failure_reading_actual_journal_retries_next_pass()`
	def registered_delivery(self):
		self.finish('Original native final')
		self.assertTrue(self.sync()['valid'])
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
		# @used-by :meth:`CompletionCase.test_temporary_permission_failure_reading_actual_journal_retries_next_pass()`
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
	# 2026-11-03
	# "Replace persistent journal daemon with foreground-only idempotent reconciliation":
	# https://github.com/dmitry-ai/harness/issues/41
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
# 2026-10-23
# "Implement turn-completion contract, journal watcher, primary source admission, and Codex root AGENTS.md loader":
# https://github.com/dmitry-ai/harness/issues/16
# 2026-10-31
# "Reorganize AI into universal harness repository, translate rules and documentation to English, format per P.md, and enforce issue-driven Git workflow":
# https://github.com/dmitry-ai/harness/issues/26
class AntigravityCompletionTests(unittest.TestCase):
	# @used-by :meth:`AntigravityCompletionTests.test_orphan_pair_adopted_without_duplicate_and_overwritten_claimed_pair_flags_conflict()`
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self):
		self.temp = tempfile.TemporaryDirectory()
		self.addCleanup(self.temp.cleanup)
		self.root = Path(self.temp.name)
		self.project = self.root / 'project'
		self.project.mkdir()
		self.backend = self.root / 'ag'
		(self.backend / 'conversations').mkdir(parents=True)
		self.cid = str(uuid.uuid4())
		self.path = self.backend / 'brain' / self.cid / '.system_generated/logs/transcript_full.jsonl'
		self.path.parent.mkdir(parents=True)
		self.rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Native user'}]
		c = sqlite3.connect(self.backend / 'conversation_summaries.db')
		c.execute('CREATE TABLE conversation_summaries(conversation_id TEXT,parent_conversation_id TEXT,workspace_uris TEXT,status TEXT,not_fully_idle INTEGER,killed INTEGER,last_user_input_step_index INTEGER)')
		c.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?,?)', (self.cid, '', json.dumps([self.project.as_uri()]), 'CASCADE_RUN_STATUS_RUNNING', 1, 0, 0))
		c.commit()
		c.close()
		c = sqlite3.connect(self.backend / 'conversations' / (self.cid + '.db'))
		c.execute('CREATE TABLE steps(idx INTEGER,step_type INTEGER,status INTEGER,step_format INTEGER,step_payload BLOB)')
		c.execute('INSERT INTO steps VALUES(0,14,3,0,?)', (wire(19, wire(2, 'Native user'.encode())),))
		c.commit()
		c.close()
		self.write()
	# @used-by :meth:`AntigravityCompletionTests.finish()`
	# @used-by :meth:`AntigravityCompletionTests.setUp()`
	# @used-by :meth:`AntigravityCompletionTests.test_adhoc_http_fetch_in_shell_blocks_and_collect_http_persists()`
	# @used-by :meth:`AntigravityCompletionTests.test_code_and_issue_lifecycle_gate_blocks_uncommitted_unpushed_and_open_issue_in_prepare()`
	# @used-by :meth:`AntigravityCompletionTests.test_excessive_unpersisted_tool_steps_without_subagent_or_kb_write_blocks()`
	# @used-by :meth:`AntigravityCompletionTests.test_issue51_post_finalize_deliverable_decoupling_journal_persistence_and_grounding_cache()`
	# @used-by :meth:`AntigravityCompletionTests.test_kb_persistence_checks_target_path_not_scratch_content()`
	# @used-by :meth:`AntigravityCompletionTests.test_mid_turn_checkpoint_blocks_until_recover_checkpoint()`
	# @used-by :meth:`AntigravityCompletionTests.test_post_checkpoint_unreread_source_blocks_analysis_and_response()`
	# @used-by :meth:`AntigravityCompletionTests.test_recover_turn_violation_unblocks_prepare_and_gate_blocks_direct_journal_writes()`
	# @used-by :meth:`AntigravityCompletionTests.test_unfinished_parallel_subagent_turn_merges_with_next_request_and_blocks_english_stub_on_russian_request()`
	# @used-by :meth:`AntigravityCompletionTests.test_unpersisted_source_reads_and_af_worker_cannot_bypass_substantive_review()`
	def write(self):
		self.path.write_text(''.join((json.dumps(row) + '\n' for row in self.rows)), encoding='utf-8')
	# @used-by :meth:`AntigravityCompletionTests.assert_repeated_delivery_is_read_only()`
	# @used-by :meth:`AntigravityCompletionTests.test_crlf_prepared_journal_and_system_message_subagent_completion_do_not_conflict()`
	# @used-by :meth:`AntigravityCompletionTests.test_git_blob_size_gates_cygwin_paths_and_stale_credential_locks()`
	# @used-by :meth:`AntigravityCompletionTests.test_idle_and_native_terminal_status_are_both_required()`
	# @used-by :meth:`AntigravityCompletionTests.test_issue51_post_finalize_deliverable_decoupling_journal_persistence_and_grounding_cache()`
	# @used-by :meth:`AntigravityCompletionTests.test_journal_sync_adopt_conflict_recovers_failed_turn()`
	# @used-by :meth:`AntigravityCompletionTests.test_mid_turn_checkpoint_blocks_until_recover_checkpoint()`
	# @used-by :meth:`AntigravityCompletionTests.test_orphan_pair_adopted_without_duplicate_and_overwritten_claimed_pair_flags_conflict()`
	# @used-by :meth:`AntigravityCompletionTests.test_partial_step_and_child_are_not_completed_public_answers()`
	# @used-by :meth:`AntigravityCompletionTests.test_repeated_conflict_preserves_all_domain_bytes_and_mtimes()`
	# @used-by :meth:`AntigravityCompletionTests.test_single_turn_conversation_with_minus_one_last_user_index_syncs()`
	# @used-by :meth:`AntigravityCompletionTests.test_sync_rechecks_native_step_status_without_a_transcript_or_summary_change()`
	# @used-by :meth:`AntigravityCompletionTests.test_unencoded_file_uri_accepted_in_prepare_and_reconciled_in_sync()`
	def finish(self, content='Final ꘖ', *, idle=True, partial=False):
		self.rows += [{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': content}]
		c = sqlite3.connect(self.backend / 'conversations' / (self.cid + '.db'))
		c.execute('INSERT INTO steps VALUES(1,15,?,0,NULL)', (1 if partial else 3,))
		c.commit()
		c.close()
		c = sqlite3.connect(self.backend / 'conversation_summaries.db')
		c.execute('UPDATE conversation_summaries SET status=?,not_fully_idle=?', ('CASCADE_RUN_STATUS_IDLE' if idle else 'CASCADE_RUN_STATUS_RUNNING', 0 if idle else 1))
		c.commit()
		c.close()
		self.write()
	# @used-by :meth:`AntigravityCompletionTests.assert_repeated_delivery_is_read_only()`
	# @used-by :meth:`AntigravityCompletionTests.test_crlf_prepared_journal_and_system_message_subagent_completion_do_not_conflict()`
	# @used-by :meth:`AntigravityCompletionTests.test_git_blob_size_gates_cygwin_paths_and_stale_credential_locks()`
	# @used-by :meth:`AntigravityCompletionTests.test_idle_and_native_terminal_status_are_both_required()`
	# @used-by :meth:`AntigravityCompletionTests.test_issue51_post_finalize_deliverable_decoupling_journal_persistence_and_grounding_cache()`
	# @used-by :meth:`AntigravityCompletionTests.test_journal_sync_adopt_conflict_recovers_failed_turn()`
	# @used-by :meth:`AntigravityCompletionTests.test_mid_turn_checkpoint_blocks_until_recover_checkpoint()`
	# @used-by :meth:`AntigravityCompletionTests.test_orphan_pair_adopted_without_duplicate_and_overwritten_claimed_pair_flags_conflict()`
	# @used-by :meth:`AntigravityCompletionTests.test_partial_step_and_child_are_not_completed_public_answers()`
	# @used-by :meth:`AntigravityCompletionTests.test_repeated_conflict_preserves_all_domain_bytes_and_mtimes()`
	# @used-by :meth:`AntigravityCompletionTests.test_single_turn_conversation_with_minus_one_last_user_index_syncs()`
	# @used-by :meth:`AntigravityCompletionTests.test_sync_rechecks_native_step_status_without_a_transcript_or_summary_change()`
	# @used-by :meth:`AntigravityCompletionTests.test_unencoded_file_uri_accepted_in_prepare_and_reconciled_in_sync()`
	def sync(self):
		return completion.sync(self.project, self.cid, platform='antigravity', backend=self.backend)
	# 2026-11-03
	# "Replace persistent journal daemon with foreground-only idempotent reconciliation":
	# https://github.com/dmitry-ai/harness/issues/41
	# @used-by :meth:`AntigravityCompletionTests.assert_repeated_delivery_is_read_only()`
	# @used-by :meth:`AntigravityCompletionTests.test_repeated_antigravity_preparation_preserves_all_domain_bytes_and_mtimes()`
	# @used-by :meth:`AntigravityCompletionTests.test_repeated_conflict_preserves_all_domain_bytes_and_mtimes()`
	def project_snapshot(self):
		return {path.relative_to(self.project).as_posix(): (path.read_bytes(), path.stat().st_mtime_ns) for path in self.project.rglob('*') if path.is_file()}
	# @used-by :meth:`AntigravityCompletionTests.test_repeated_prepared_delivery_preserves_all_domain_bytes_and_mtimes()`
	# @used-by :meth:`AntigravityCompletionTests.test_repeated_recovered_delivery_preserves_all_domain_bytes_and_mtimes()`
	def assert_repeated_delivery_is_read_only(self, *, prepared):
		if prepared:
			completion.prepare(self.project, 'Stable Antigravity response', self.cid, platform='antigravity', backend=self.backend)
		self.finish('Stable Antigravity response')
		first = self.sync()
		before = self.project_snapshot()
		with patch.object(completion, '_now', return_value='2099-01-01T00:00:00+00:00'), patch.object(completion, '_policy', return_value={'future_policy': 'preserve Antigravity grounds'}), patch.object(storage.os, 'replace', side_effect=AssertionError('An unchanged Antigravity delivery must not be replaced')):
			self.assertEqual(self.sync(), first)
		self.assertEqual(self.project_snapshot(), before)
	# @used-by :mod:`unittest`
	def test_repeated_prepared_delivery_preserves_all_domain_bytes_and_mtimes(self):
		self.assert_repeated_delivery_is_read_only(prepared=True)
	# @used-by :mod:`unittest`
	def test_repeated_recovered_delivery_preserves_all_domain_bytes_and_mtimes(self):
		self.assert_repeated_delivery_is_read_only(prepared=False)
	# @used-by :mod:`unittest`
	def test_repeated_conflict_preserves_all_domain_bytes_and_mtimes(self):
		completion.prepare(self.project, 'Antigravity prepared original', self.cid, platform='antigravity', backend=self.backend)
		self.finish('Different Antigravity native response')
		first = self.sync()
		self.assertFalse(first['valid'])
		before = self.project_snapshot()
		with patch.object(completion, '_now', return_value='2099-01-01T00:00:00+00:00'), patch.object(storage.os, 'replace', side_effect=AssertionError('An unchanged Antigravity conflict must not be replaced')):
			self.assertEqual(self.sync(), first)
		self.assertEqual(self.project_snapshot(), before)
	# @used-by :mod:`unittest`
	def test_antigravity_begin_and_prepare_never_register_or_start_background_work(self):
		begun = completion.begin(self.project, self.cid, platform='antigravity', backend=self.backend, watch=True)
		prepared = completion.prepare(self.project, 'Foreground Antigravity preparation', self.cid, platform='antigravity', backend=self.backend, watch=True)
		self.assertEqual(begun['execution_mode'], 'foreground-only')
		self.assertTrue(prepared['ready'])
	# @used-by :mod:`unittest`
	def test_repeated_antigravity_preparation_preserves_all_domain_bytes_and_mtimes(self):
		first = completion.prepare(self.project, 'Stable Antigravity preparation', self.cid, platform='antigravity', backend=self.backend)
		before = self.project_snapshot()
		with patch.object(completion, '_now', return_value='2099-01-01T00:00:00+00:00'), patch.object(storage.os, 'replace', side_effect=AssertionError('An unchanged preparation must not be replaced')):
			second = completion.prepare(self.project, 'Stable Antigravity preparation', self.cid, platform='antigravity', backend=self.backend)
		self.assertEqual(second['recorded_at'], first['recorded_at'])
		self.assertEqual(self.project_snapshot(), before)
	# 2026-11-20
	# "Remove retired journal-watch subsystem and prune delivered checkpoint recovery directories":
	# https://github.com/dmitry-ai/harness/issues/105
	# @used-by :mod:`unittest`
	def test_explicit_sync_preserves_real_antigravity_admission_scope(self):
		foreground_sync_preserves_admitted_delivery(self, platform='antigravity', backend=self.backend)
	# @used-by :mod:`unittest`
	def test_prepared_completed_antigravity_tail_is_monotonic_and_read_only(self):
		completed_tail_is_immutable(self, platform='antigravity', backend=self.backend, prepared=True)
	# @used-by :mod:`unittest`
	def test_recovered_completed_antigravity_tail_is_not_retroactively_prepared(self):
		completed_tail_is_immutable(self, platform='antigravity', backend=self.backend, prepared=False)
	# @used-by :mod:`unittest`
	def test_idle_and_native_terminal_status_are_both_required(self):
		self.finish(idle=False)
		self.assertEqual(self.sync()['turns'], [])
		c = sqlite3.connect(self.backend / 'conversation_summaries.db')
		c.execute("UPDATE conversation_summaries SET status='CASCADE_RUN_STATUS_IDLE',not_fully_idle=0")
		c.commit()
		c.close()
		result = self.sync()['turns'][0]
		self.assertTrue(result['delivery_verified'])
		assert_journal_response_body(self, (self.project / 'ꙮ/≺/1–20/1.md').read_text(encoding='utf-8'), 'Final ꘖ')
	# @used-by :mod:`unittest`
	def test_partial_step_and_child_are_not_completed_public_answers(self):
		self.finish(partial=True)
		self.assertEqual(self.sync()['turns'], [])
		c = sqlite3.connect(self.backend / 'conversation_summaries.db')
		c.execute('UPDATE conversation_summaries SET parent_conversation_id=?', (str(uuid.uuid4()),))
		c.commit()
		c.close()
		with self.assertRaisesRegex(ValueError, 'child'):
			self.sync()
	# @used-by :mod:`unittest`
	def test_sync_rechecks_native_step_status_without_a_transcript_or_summary_change(self):
		self.finish(partial=True)
		self.assertEqual(self.sync()['turns'], [])
		c = sqlite3.connect(self.backend / 'conversations' / (self.cid + '.db'))
		c.execute('UPDATE steps SET status=3 WHERE idx=1')
		c.commit()
		c.close()
		self.assertTrue(self.sync()['turns'][0]['delivery_verified'])
	# 2026-10-30
	# "Harden answer-prepare against CHECKPOINT context compaction data loss, ad-hoc shell HTTP bypasses, and mature-project journal deadlocks":
	# https://github.com/dmitry-ai/harness/issues/21
	# @used-by :mod:`unittest`
	def test_mid_turn_checkpoint_blocks_until_recover_checkpoint(self):
		self.rows += [{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'c1', 'name': 'run_command', 'args': {'CommandLine': 'echo ok'}}]}, {'step_index': 2, 'type': 'GENERIC', 'content': '2722: Resolving Next.js interference'}, {'step_index': 3, 'type': 'CHECKPOINT', 'content': 'Compacted summary omitting 2722'}]
		self.write()
		with self.assertRaisesRegex(ValueError, 'COMPACT-1 / KB-3 violation'):
			completion.prepare(self.project, 'Response after compaction.', self.cid, platform='antigravity', backend=self.backend, watch=False)
		recovered = completion.recover_checkpoint(self.project, self.cid, platform='antigravity', backend=self.backend)
		self.assertTrue(recovered['compaction_check']['verified'])
		self.assertIn('2722: Resolving Next.js interference', recovered['pre_checkpoint_records'][0]['outputs'][0])
		t_key = recovered['turn_key']
		turns_dir = self.project / 'ꘖ/data/turns'
		self.assertTrue((turns_dir / f'{t_key}-recovery').is_dir())
		self.assertTrue((turns_dir / f'{t_key}-checkpoint-recovery.json').is_file())
		prepared = completion.prepare(self.project, 'Response after compaction.', self.cid, platform='antigravity', backend=self.backend, watch=False)
		self.assertTrue(prepared['ready'])
		self.finish('Response after compaction.')
		synced = self.sync()
		self.assertTrue(synced['valid'])
		self.assertFalse((turns_dir / f'{t_key}-recovery').exists())
		self.assertFalse((turns_dir / f'{t_key}-checkpoint-recovery.json').exists())
	# 2026-10-30
	# "Harden answer-prepare against CHECKPOINT context compaction data loss, ad-hoc shell HTTP bypasses, and mature-project journal deadlocks":
	# https://github.com/dmitry-ai/harness/issues/21
	# @used-by :mod:`unittest`
	def test_adhoc_http_fetch_in_shell_blocks_and_collect_http_persists(self):
		from agent_tools import research
		self.rows += [{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'c1', 'name': 'run_command', 'args': {'CommandLine': 'python -c "import urllib.request; urllib.request.urlopen(\'https://df.tips/tag/google-analytics.json\')"'}}]}]
		self.write()
		with self.assertRaisesRegex(ValueError, 'KB-3 / EXEC-1 violation'):
			completion.prepare(self.project, 'Blocked ad-hoc HTTP.', self.cid, platform='antigravity', backend=self.backend, watch=False)
		fake_html = b'<html><head><title>Resolving Next.js interference</title></head><body><h1>Resolving Next.js interference</h1></body></html>'
		obs = research.collect_http(self.project, 'https://df.tips/t/2722', fetcher=lambda u, h, t: research.Response(u, 200, 'text/html', fake_html))
		self.assertEqual(obs['status'], 200)
		self.assertTrue((self.project / 'ꘖ/data/http-index.json').is_file())
	# 2026-10-30
	# "Harden answer-prepare against CHECKPOINT context compaction data loss, ad-hoc shell HTTP bypasses, and mature-project journal deadlocks":
	# https://github.com/dmitry-ai/harness/issues/21
	# @used-by :mod:`unittest`
	def test_external_article_link_requires_kb_grounding_and_matching_observed_title(self):
		marker = self.project / 'ꘖ/project.json'
		marker.parent.mkdir(parents=True, exist_ok=True)
		marker.write_text(json.dumps({'job_id': '~123456'}), encoding='utf-8')
		kb_dir = self.project / 'ꘖ/KB'
		kb_dir.mkdir(parents=True, exist_ok=True)
		bad_resp = 'See [How to set up client-side events for Google Analytics in Google Tag Manager for Magento?](https://df.tips/t/2722).'
		with self.assertRaisesRegex(ValueError, 'KB-1 / KB-3: External URL in response is missing from ꘖ/KB'):
			completion.prepare(self.project, bad_resp, self.cid, platform='antigravity', backend=self.backend, watch=False)
		(kb_dir / 'GA4-Audit.md').write_text('Source: https://df.tips/t/2722\n', encoding='utf-8')
		with self.assertRaisesRegex(ValueError, 'VERIFY-1 / KB-3: External article link .* has no saved observation'):
			completion.prepare(self.project, bad_resp, self.cid, platform='antigravity', backend=self.backend, watch=False)
		ev_dir = kb_dir / 'Evidence'
		ev_dir.mkdir(parents=True, exist_ok=True)
		(ev_dir / 'df-tips.json').write_text(json.dumps({'url': 'https://df.tips/tag/google-analytics.json', 'topic_list': {'topics': [{'id': 2722, 'title': "Resolving Next.js interference with the Google tag's cross-domain measurement linker", 'slug': 'resolving-next-js-interference'}]}}), encoding='utf-8')
		with self.assertRaisesRegex(ValueError, 'VERIFY-1 / LINK-1: Link title .* contradicts saved observation title'):
			completion.prepare(self.project, bad_resp, self.cid, platform='antigravity', backend=self.backend, watch=False)
		good_resp = "See [Resolving Next.js interference with the Google tag's cross-domain measurement linker](https://df.tips/t/2722)."
		prepared = completion.prepare(self.project, good_resp, self.cid, platform='antigravity', backend=self.backend, watch=False)
		self.assertTrue(prepared['ready'])
	# 2026-10-31
	# "Extract universal harness.py CLI, add CDP browser fallback on port 9222, and harden source/quote/anchor verification in answer-prepare":
	# https://github.com/dmitry-ai/harness/issues/27
	# @used-by :mod:`unittest`
	def test_universal_source_kb_check_blocks_reddit_js_shell_unverified_short_links_missing_anchors_and_fake_quotes(self):
		from agent_tools import research
		self.assertFalse((self.project / 'ꘖ/project.json').exists())
		reddit_url = 'https://www.reddit.com/r/GoogleGeminiAI/comments/1abc/post/'
		short_link_resp = f'Author [u/Kooky-Split-8432]({reddit_url}#t1_nvz0p8c) wrote: «I hit a brick wall with Google Antigravity».'
		with self.assertRaisesRegex(ValueError, 'VERIFY-1 / KB-3: External article link .* has no saved observation'):
			completion.prepare(self.project, short_link_resp, self.cid, platform='antigravity', backend=self.backend, watch=False)
		js_shell = ('<!DOCTYPE html><html><head><title>Reddit</title><style>' + ('body{}' * 1400) + '</style></head><body><form><input type="hidden" name="js_challenge" value="1"/></form></body></html>').encode('utf-8')
		research.collect_http(self.project, reddit_url, fetcher=lambda u, h, t: research.Response(u, 200, 'text/html', js_shell), browser='never')
		with self.assertRaisesRegex(ValueError, 'VERIFY-1 / KB-3: External article link .* has no valid saved observation in ꘖ/KB/Evidence \\(browser_check_required=True'):
			completion.prepare(self.project, short_link_resp, self.cid, platform='antigravity', backend=self.backend, watch=False)
		html_no_anchor = b'<html><head><title>Google Antigravity Thread</title></head><body><h1>Google Antigravity Thread</h1><p>I hit a brick wall with Google Antigravity in production.</p></body></html>'
		research.collect_http(self.project, reddit_url, fetcher=lambda u, h, t: research.Response(u, 200, 'text/html', html_no_anchor), browser='never', refresh_reason='replace shell with body lacking anchor')
		with self.assertRaisesRegex(ValueError, 'VERIFY-1 / LINK-2: External link .* references anchor "#t1_nvz0p8c" which is absent from the saved observation'):
			completion.prepare(self.project, short_link_resp, self.cid, platform='antigravity', backend=self.backend, watch=False)
		html_with_anchor = b'<html><head><title>Google Antigravity Thread</title></head><body><h1>Google Antigravity Thread</h1><div id="t1_nvz0p8c"><p>I hit a brick wall with Google Antigravity in production.</p></div></body></html>'
		research.collect_http(self.project, reddit_url, fetcher=lambda u, h, t: research.Response(u, 200, 'text/html', html_with_anchor), browser='never', refresh_reason='add verified anchor')
		fake_quote_resp = f'Author [u/Kooky-Split-8432]({reddit_url}#t1_nvz0p8c) wrote: «Completely fabricated quote from search snippet».'
		with self.assertRaisesRegex(ValueError, 'VERIFY-1 / LINK-1: Verbatim quote .* attributed to .* is absent from the saved observation'):
			completion.prepare(self.project, fake_quote_resp, self.cid, platform='antigravity', backend=self.backend, watch=False)
		prepared = completion.prepare(self.project, short_link_resp, self.cid, platform='antigravity', backend=self.backend, watch=False)
		self.assertTrue(prepared['ready'])
	# 2026-10-30
	# "Harden answer-prepare against CHECKPOINT context compaction data loss, ad-hoc shell HTTP bypasses, and mature-project journal deadlocks":
	# https://github.com/dmitry-ai/harness/issues/21
	# @used-by :mod:`unittest`
	def test_unadopted_substantive_followup_in_tracked_project_cannot_bypass_review(self):
		marker = self.project / 'ꘖ/project.json'
		marker.parent.mkdir(parents=True, exist_ok=True)
		marker.write_text(json.dumps({'job_id': '~123456'}), encoding='utf-8')
		state = workflow.load(self.project)
		state['requests'] = [{'id': 'old-turn-0', 'text': 'Old request'}]
		state.setdefault('stages', {}).setdefault('finalize', {})['status'] = 'complete'
		wpath = workflow.state_path(self.project)
		wpath.parent.mkdir(parents=True, exist_ok=True)
		wpath.write_text(json.dumps(state), encoding='utf-8')
		with self.assertRaisesRegex(ValueError, 'REVIEW-3 / REVIEW-4: Adopt current requests'):
			completion.prepare(self.project, 'Hypothesis H-1: score 85%.', self.cid, platform='antigravity', backend=self.backend, watch=False)
		prepared_ordinary = completion.prepare(self.project, 'Ordinary reply after analysis completion (90.77%) mentioning ꘖ/KB.', self.cid, platform='antigravity', backend=self.backend, watch=False)
		self.assertTrue(prepared_ordinary['ready'])
	# 2026-10-30
	# "Harden answer-prepare against CHECKPOINT context compaction data loss, ad-hoc shell HTTP bypasses, and mature-project journal deadlocks":
	# https://github.com/dmitry-ai/harness/issues/21
	# @used-by :mod:`unittest`
	def test_kb_persistence_checks_target_path_not_scratch_content(self):
		self.rows.append({'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'c1', 'name': 'write_file', 'args': {'Path': 'ꘖ/data/scratch/answer.md', 'Content': 'Mentions ꘖ/KB and ꘖ\\KB.'}}]})
		self.write()
		res1 = completion.begin(self.project, self.cid, platform='antigravity', backend=self.backend, watch=False)
		self.assertEqual(res1['delegation_check']['kb_persistence_step_count'], 0)
		self.rows.append({'step_index': 2, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'c2', 'name': 'write_file', 'args': {'Path': 'ꘖ/KB/Module.md', 'Content': 'New KB content'}}]})
		self.write()
		res2 = completion.begin(self.project, self.cid, platform='antigravity', backend=self.backend, watch=False)
		self.assertEqual(res2['delegation_check']['kb_persistence_step_count'], 1)
	# 2026-10-30
	# "Harden answer-prepare against CHECKPOINT context compaction data loss, ad-hoc shell HTTP bypasses, and mature-project journal deadlocks":
	# https://github.com/dmitry-ai/harness/issues/21
	# @used-by :mod:`unittest`
	def test_adopt_requests_isolates_foreign_answer_group_mismatch(self):
		jdir = self.project / 'ꙮ/1 - Analysis'
		(jdir / 'req').mkdir(parents=True, exist_ok=True)
		(jdir / 'res').mkdir(parents=True, exist_ok=True)
		(jdir / 'req/99.md').write_text('Edited foreign req', encoding='utf-8')
		(jdir / 'res/99.md').write_text('Foreign res', encoding='utf-8')
		gdir = journal.state_dir(jdir) / 'answer-groups'
		gdir.mkdir(parents=True, exist_ok=True)
		(gdir / 'native-foreign.json').write_text(json.dumps({'turn': 'native-foreign', 'journal': str(jdir.resolve()), 'status': 'complete', 'steps': [99], 'requests': ['Original foreign req'], 'request_ids': ['foreign-cid-0'], 'response_sha256': '00' * 32}), encoding='utf-8')
		self.assertEqual(journal.answer_groups(jdir, request_ids={f'{self.cid}-0'}), [])
	# 2026-10-30
	# "Harden answer-prepare against CHECKPOINT context compaction data loss, ad-hoc shell HTTP bypasses, and mature-project journal deadlocks":
	# https://github.com/dmitry-ai/harness/issues/21
	# @used-by :mod:`unittest`
	def test_unencoded_file_uri_accepted_in_prepare_and_reconciled_in_sync(self):
		with self.assertRaisesRegex(ValueError, 'LINK-5'):
			completion.prepare(self.project, 'See [File](file:///C:/work/with%20space.md).', self.cid, platform='antigravity', backend=self.backend, watch=False)
		prepared = completion.prepare(self.project, 'See [File](C:/work/test.md).', self.cid, platform='antigravity', backend=self.backend, watch=False)
		self.assertTrue(prepared['ready'])
		self.finish('See [File](file:///C:/work/test.md).')
		synced = self.sync()['turns'][0]
		self.assertEqual(synced['status'], 'delivered')
		self.assertTrue(synced['delivery_verified'])
	# 2026-10-30
	# "Harden answer-prepare against CHECKPOINT context compaction data loss, ad-hoc shell HTTP bypasses, and mature-project journal deadlocks":
	# https://github.com/dmitry-ai/harness/issues/21
	# @used-by :mod:`unittest`
	def test_single_turn_conversation_with_minus_one_last_user_index_syncs(self):
		c = sqlite3.connect(self.backend / 'conversation_summaries.db')
		c.execute('UPDATE conversation_summaries SET last_user_input_step_index=-1')
		c.commit()
		c.close()
		self.finish('Single turn reply.')
		synced = self.sync()['turns'][0]
		self.assertEqual(synced['status'], 'delivered')
		self.assertTrue(synced['delivery_verified'])
	# 2026-10-30
	# "Harden answer-prepare against CHECKPOINT context compaction data loss, ad-hoc shell HTTP bypasses, and mature-project journal deadlocks":
	# https://github.com/dmitry-ai/harness/issues/21
	# @used-by :mod:`unittest`
	def test_excessive_unpersisted_tool_steps_without_subagent_or_kb_write_blocks(self):
		marker = self.project / 'ꘖ/project.json'
		marker.parent.mkdir(parents=True, exist_ok=True)
		marker.write_text(json.dumps({'job_id': '~123456'}), encoding='utf-8')
		for idx in range(1, 43):
			self.rows.append({'step_index': idx, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': f'c{idx}', 'name': 'read_file', 'args': {'Path': 'README.md'}}]})
		self.write()
		with self.assertRaisesRegex(ValueError, 'REVIEW-1 / KB-3 violation in active turn: bulk primary-agent research'):
			completion.prepare(self.project, 'Simple reply.', self.cid, platform='antigravity', backend=self.backend, watch=False)
		self.rows.append({'step_index': 43, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'c43', 'name': 'invoke_subagent', 'args': {'TypeName': 'af-worker'}}]})
		self.write()
		prepared = completion.prepare(self.project, 'Simple reply.', self.cid, platform='antigravity', backend=self.backend, watch=False)
		self.assertTrue(prepared['ready'])
	# 2026-10-31
	# "Prevent intermediate subagent status replies from polluting the journal, enforce TEXT-1 language gate in completion, and codify background task timeouts":
	# https://github.com/dmitry-ai/harness/issues/30
	# @used-by :mod:`unittest`
	def test_unfinished_parallel_subagent_turn_merges_with_next_request_and_blocks_english_stub_on_russian_request(self):
		req1 = '\u041f\u0440\u043e\u0432\u0435\u0440\u044c \u0434\u0432\u0435 \u0437\u0430\u0434\u0430\u0447\u0438 \u0432 \u0440\u0435\u043f\u043e\u0437\u0438\u0442\u043e\u0440\u0438\u0438.'
		req2 = '\u041a\u0430\u043a\u043e\u0439 \u0441\u0442\u0430\u0442\u0443\u0441 \u043f\u043e \u0437\u0430\u0434\u0430\u0447\u0430\u043c?'
		self.rows = [
			{'step_index': 0, 'type': 'USER_INPUT', 'content': req1},
			{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 's1', 'name': 'invoke_subagent', 'args': {'TypeName': 'self'}}, {'id': 's2', 'name': 'invoke_subagent', 'args': {'TypeName': 'self'}}]},
			{'step_index': 2, 'type': 'EPHEMERAL_MESSAGE', 'content': '<SYSTEM_MESSAGE>\nSubagent 111 completed.\n</SYSTEM_MESSAGE>'},
			{'step_index': 3, 'type': 'PLANNER_RESPONSE', 'content': 'Subagent 1 finished. Waiting for the remaining 1 subagent to complete.'},
			{'step_index': 4, 'type': 'USER_INPUT', 'content': req2}
		]
		self.write()
		c = sqlite3.connect(self.backend / 'conversations' / (self.cid + '.db'))
		c.execute('DELETE FROM steps')
		c.execute('INSERT INTO steps VALUES(0,14,3,0,?)', (wire(19, wire(2, req1.encode('utf-8'))),))
		c.execute('INSERT INTO steps VALUES(3,15,3,0,NULL)')
		c.execute('INSERT INTO steps VALUES(4,14,3,0,?)', (wire(19, wire(2, req2.encode('utf-8'))),))
		c.commit()
		c.close()
		c = sqlite3.connect(self.backend / 'conversation_summaries.db')
		c.execute('UPDATE conversation_summaries SET last_user_input_step_index=4')
		c.commit()
		c.close()
		native = antigravity.native_answers(self.project, self.cid, backend=self.backend)
		self.assertEqual(1, len(native['turns']))
		self.assertEqual([f'{self.cid}-0', f'{self.cid}-4'], [r['id'] for r in native['turns'][0]['requests']])
		with self.assertRaisesRegex(ValueError, 'FILE-3 / REVIEW-1'):
			completion.prepare(self.project, 'Waiting for the remaining 1 subagent to complete.', self.cid, platform='antigravity', backend=self.backend, watch=False)
		with self.assertRaisesRegex(ValueError, 'TEXT-1'):
			completion.prepare(self.project, 'All subagent tasks were verified and completed without errors.', self.cid, platform='antigravity', backend=self.backend, watch=False)
		final_ru = '\u041e\u0431\u0435 \u0437\u0430\u0434\u0430\u0447\u0438 \u0432\u044b\u043f\u043e\u043b\u043d\u0435\u043d\u044b \u0438 \u043f\u0440\u043e\u0432\u0435\u0440\u0435\u043d\u044b.'
		prepared = completion.prepare(self.project, final_ru, self.cid, platform='antigravity', backend=self.backend, watch=False)
		self.assertTrue(prepared['ready'])
		self.assertEqual([1, 2], prepared['journal_steps'])
	# 2026-10-31
	# "Enforce EXEC-5 code/issue lifecycle gate in answer-prepare, URL-only commit messages, git_shim/hook commit interception, and worktree isolation":
	# https://github.com/dmitry-ai/harness/issues/31
	# @used-by :mod:`unittest`
	def test_code_and_issue_lifecycle_gate_blocks_uncommitted_unpushed_and_open_issue_in_prepare(self):
		import subprocess
		bare = self.root / 'remote.git'
		subprocess.run(['git', 'init', '--bare', str(bare)], check=True, capture_output=True)
		code_repo = self.project / 'code'
		(self.project / '_/ꘖ').mkdir(parents=True, exist_ok=True)
		code_repo.mkdir(parents=True, exist_ok=True)
		# 2026-11-26 "Enforce pushed Git tags on issue-closing commits in lifecycle gates": https://github.com/dmitry-ai/harness/issues/263
		subprocess.run(['git', 'init'], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
		(code_repo / '.git/config').write_text((code_repo / '.git/config').read_text(encoding='utf-8') + f'[user]\n\temail = test@example.com\n\tname = Test\n[remote "origin"]\n\turl = {bare.as_posix()}\n\tfetch = +refs/heads/*:refs/remotes/origin/*\n', encoding='utf-8')
		mod = code_repo / 'mod.py'
		mod.write_text('x = 1\n', encoding='utf-8')
		# 2026-11-23
		# "Enforce cross-platform TDD lifecycle gate across turn completion and CLI":
		# https://github.com/dmitry-ai/harness/issues/138
		test_mod = code_repo / 'tests/test_mod.py'
		test_mod.parent.mkdir(parents=True, exist_ok=True)
		test_mod.write_text('# https://github.com/dmitry-ai/antigravity-addons/issues/999\nimport unittest\nclass T(unittest.TestCase):\n\tdef test_x(self):\n\t\tself.assertEqual(1, 1)\n', encoding='utf-8')
		self.rows.extend([
			{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'wt1', 'name': 'write_file', 'args': {'Path': str(test_mod)}}]},
			{'step_index': 2, 'type': 'GENERIC', 'content': 'Created file.'},
			{'step_index': 3, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'rt1', 'name': 'run_command', 'args': {'CommandLine': f'python -m unittest "{test_mod}"'}}]},
			{'step_index': 4, 'type': 'GENERIC', 'content': 'Command exited with code 1.\n\nCommand output:\nAssertionError\nFAILED (failures=1)\n'},
			{'step_index': 5, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'w1', 'name': 'write_file', 'args': {'Path': str(mod)}}]},
			{'step_index': 6, 'type': 'GENERIC', 'content': 'Created file.'},
			{'step_index': 7, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'rt2', 'name': 'run_command', 'args': {'CommandLine': f'python -m unittest "{test_mod}"'}}]},
			{'step_index': 8, 'type': 'GENERIC', 'content': 'Command exited with code 0.\n\nCommand output:\nRan 1 test in 0.01s\nOK\n'},
		])
		self.write()
		with self.assertRaisesRegex(ValueError, 'EXEC-5 violation in active turn \\(code/issue lifecycle incomplete\\)'):
			completion.prepare(self.project, 'Done.', self.cid, platform='antigravity', backend=self.backend, watch=False)
		mod.write_text('# https://github.com/dmitry-ai/antigravity-addons/issues/999\nx = 1\n', encoding='utf-8')
		subprocess.run(['git', 'add', 'mod.py', 'tests/test_mod.py'], cwd=code_repo, check=True, capture_output=True)
		subprocess.run(['git', 'commit', '-m', 'https://github.com/dmitry-ai/antigravity-addons/issues/999'], cwd=code_repo, check=True, capture_output=True)
		subprocess.run(['git', 'branch', '-M', 'main'], cwd=code_repo, check=True, capture_output=True)
		subprocess.run(['git', 'push', '-u', 'origin', 'main'], cwd=code_repo, check=True, capture_output=True)
		mod.write_text('# https://github.com/dmitry-ai/antigravity-addons/issues/999\nx = 2\n', encoding='utf-8')
		subprocess.run(['git', 'add', 'mod.py'], cwd=code_repo, check=True, capture_output=True)
		subprocess.run(['git', 'commit', '-m', 'https://github.com/dmitry-ai/antigravity-addons/issues/999'], cwd=code_repo, check=True, capture_output=True)
		with self.assertRaisesRegex(ValueError, 'has not been pushed to upstream'):
			completion.prepare(self.project, 'Done.', self.cid, platform='antigravity', backend=self.backend, watch=False)
		# 2026-11-26 "Enforce pushed Git tags on issue-closing commits in lifecycle gates": https://github.com/dmitry-ai/harness/issues/263
		subprocess.run(['git', 'push'], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
		repo_tags.ensure_commit_tag(code_repo, push=True)
		ev_file = self.project / '_/ꘖ/KB/Evidence/GitHub/dmitry-ai__antigravity-addons/issue-999.json'
		ev_file.parent.mkdir(parents=True, exist_ok=True)
		ev_file.write_text(json.dumps({'url': 'https://github.com/dmitry-ai/antigravity-addons/issues/999', 'issue': {'number': 999, 'state': 'OPEN'}}), encoding='utf-8')
		with self.assertRaisesRegex(ValueError, 'remains open; close it via df_github_issue.py close'):
			completion.prepare(self.project, 'Done.', self.cid, platform='antigravity', backend=self.backend, watch=False)
		ev_file.write_text(json.dumps({'url': 'https://github.com/dmitry-ai/antigravity-addons/issues/999', 'issue': {'number': 999, 'state': 'CLOSED'}}), encoding='utf-8')
		prepared = completion.prepare(self.project, 'Done.', self.cid, platform='antigravity', backend=self.backend, watch=False)
		self.assertTrue(prepared['ready'])
		self.assertTrue(prepared['code_lifecycle_check']['verified'])
	# 2026-11-01
	# "Eliminate local/external quote, metric, and identifier fabrication via local source grounding, Stop hook, fresh-read provenance, and A.A audit gates":
	# https://github.com/dmitry-ai/harness/issues/34
	# @used-by :mod:`unittest`
	def test_local_source_grounding_blocks_fabricated_quotes_identifiers_and_currencies(self):
		src_dir = self.project / 'source/Nexcess/support/48401406/KB'
		src_dir.mkdir(parents=True, exist_ok=True)
		src_file = src_dir / 'source.md'
		src_file.write_text('# Case 48401406\nAuthor: Brent\nInvoice #4901796 on 2026-06-22 charged $425.00 for XS Plan.\nMessage: "Please review our XS Plan renewal invoice."\n', encoding='utf-8')
		bad_quote_resp = 'In [source.md](source/Nexcess/support/48401406/KB/source.md) the invoice states `"5697111 2026-10-22 $475.27 PAID"`.'
		with self.assertRaisesRegex(ValueError, 'VERIFY-1 / LINK-1'):
			completion.prepare(self.project, bad_quote_resp, self.cid, platform='antigravity', backend=self.backend, watch=False)
		bad_id_resp = 'In [source.md](source/Nexcess/support/48401406/KB/source.md) invoice `#5697111` charged `$425.00`.'
		with self.assertRaisesRegex(ValueError, 'VERIFY-1 / DOC-1: Unverified numeric figure or identifier'):
			completion.prepare(self.project, bad_id_resp, self.cid, platform='antigravity', backend=self.backend, watch=False)
		bad_amt_resp = 'In [source.md](source/Nexcess/support/48401406/KB/source.md) invoice `#4901796` charged `$475.27`.'
		with self.assertRaisesRegex(ValueError, 'VERIFY-1 / DOC-1: Unverified numeric figure or identifier'):
			completion.prepare(self.project, bad_amt_resp, self.cid, platform='antigravity', backend=self.backend, watch=False)
		bad_count_resp = 'In [source.md](source/Nexcess/support/48401406/KB/source.md) invoice `#4901796` had `65` occurrences and cost `EUR 300`.'
		with self.assertRaisesRegex(ValueError, 'VERIFY-1 / DOC-1: Unverified numeric figure or identifier'):
			completion.prepare(self.project, bad_count_resp, self.cid, platform='antigravity', backend=self.backend, watch=False)
		bad_rel_mod = 'In [source.md](source/Nexcess/support/48401406/KB/source.md) the file was modified directly inside `vendor/mirasvit/`.'
		with self.assertRaisesRegex(ValueError, 'VERIFY-1 / LINK-1: Relational modification claim requires at least two distinct primary source operands'):
			completion.prepare(self.project, bad_rel_mod, self.cid, platform='antigravity', backend=self.backend, watch=False)
		good_resp = 'In [source.md](source/Nexcess/support/48401406/KB/source.md) invoice `#4901796` charged `$425.00`: «Please review our XS Plan renewal invoice.»'
		prepared = completion.prepare(self.project, good_resp, self.cid, platform='antigravity', backend=self.backend, watch=False)
		self.assertTrue(prepared['ready'])
	# 2026-11-01
	# "Eliminate local/external quote, metric, and identifier fabrication via local source grounding, Stop hook, fresh-read provenance, and A.A audit gates":
	# https://github.com/dmitry-ai/harness/issues/34
	# @used-by :mod:`unittest`
	def test_post_checkpoint_unreread_source_blocks_analysis_and_response(self):
		src_dir = self.project / 'source/Nexcess/support/48401406/KB'
		src_dir.mkdir(parents=True, exist_ok=True)
		src_file = src_dir / 'source.md'
		src_file.write_text('# Case 48401406\nInvoice #4901796 charged $425.00.\n', encoding='utf-8')
		an_file = src_dir / 'analysis.md'
		an_file.write_text('In [source.md](source.md) invoice `#4901796` charged `$425.00`.\n', encoding='utf-8')
		self.rows += [
			{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'r1', 'name': 'read_file', 'args': {'Path': str(src_file)}}]},
			{'step_index': 2, 'type': 'GENERIC', 'content': '# Case 48401406'},
			{'step_index': 3, 'type': 'CHECKPOINT', 'content': 'Compacted summary'},
			{'step_index': 4, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'w1', 'name': 'write_file', 'args': {'Path': str(an_file)}}]}
		]
		self.write()
		completion.recover_checkpoint(self.project, self.cid, platform='antigravity', backend=self.backend)
		with self.assertRaisesRegex(ValueError, 'COMPACT-1 / KB-3 violation in active turn: analysis.md written after CHECKPOINT without re-reading evicted sibling source.md'):
			completion.prepare(self.project, 'Summary.', self.cid, platform='antigravity', backend=self.backend, watch=False)
		self.rows.append({'step_index': 5, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'r2', 'name': 'read_file', 'args': {'Path': str(src_file)}}]})
		self.write()
		prepared = completion.prepare(self.project, 'In [source.md](source/Nexcess/support/48401406/KB/source.md) invoice `#4901796` charged `$425.00`.', self.cid, platform='antigravity', backend=self.backend, watch=False)
		self.assertTrue(prepared['ready'])
	# 2026-11-01
	# "Eliminate local/external quote, metric, and identifier fabrication via local source grounding, Stop hook, fresh-read provenance, and A.A audit gates":
	# https://github.com/dmitry-ai/harness/issues/34
	# @used-by :mod:`unittest`
	def test_unpersisted_source_reads_and_af_worker_cannot_bypass_substantive_review(self):
		marker = self.project / '\ua616/project.json'
		marker.parent.mkdir(parents=True, exist_ok=True)
		marker.write_text(json.dumps({'job_id': '~123456'}), encoding='utf-8')
		for idx in range(1, 11):
			self.rows.append({'step_index': idx, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': f'sr{idx}', 'name': 'read_file', 'args': {'Path': f'source/Nexcess/support/{idx}/KB/source.md'}}]})
		self.write()
		with self.assertRaisesRegex(ValueError, 'REVIEW-1 / KB-3 violation in active turn: bulk primary-agent research'):
			completion.prepare(self.project, 'Simple reply.', self.cid, platform='antigravity', backend=self.backend, watch=False)
		self.rows.append({'step_index': 11, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'af1', 'name': 'invoke_subagent', 'args': {'TypeName': 'af-worker'}}]})
		self.write()
		state = workflow.load(self.project)
		state['requests'] = [{'id': 'old-turn-0', 'text': 'Old request'}]
		state.setdefault('stages', {}).setdefault('finalize', {})['status'] = 'complete'
		wpath = workflow.state_path(self.project)
		wpath.parent.mkdir(parents=True, exist_ok=True)
		wpath.write_text(json.dumps(state), encoding='utf-8')
		with self.assertRaisesRegex(ValueError, 'REVIEW-3 / REVIEW-4: Adopt current requests'):
			completion.prepare(self.project, 'Method M-SRV-1: score 90%.', self.cid, platform='antigravity', backend=self.backend, watch=False)
	# 2026-11-02
	# "Prevent journal-watch duplicate pairs on orphan steps, block direct journal writes bypassing answer-prepare, add recover-turn-violation, and harden watcher lifecycle":
	# https://github.com/dmitry-ai/harness/issues/36
	# @used-by :mod:`unittest`
	def test_orphan_pair_adopted_without_duplicate_and_overwritten_claimed_pair_flags_conflict(self):
		jdir = self.project / 'ꙮ/1 - Analysis'
		(jdir / 'req').mkdir(parents=True, exist_ok=True)
		(jdir / 'res').mkdir(parents=True, exist_ok=True)
		(jdir / 'req/75.md').write_bytes(b'Native user\r\n')
		(jdir / 'res/75.md').write_bytes('Final ꘖ\r\n'.encode('utf-8'))
		self.finish('Final ꘖ')
		synced = self.sync()['turns'][0]
		self.assertEqual(synced['status'], 'delivered')
		self.assertEqual(synced['journal_steps'], [75])
		self.assertEqual(synced['completion_provenance'], 'existing_journal')
		self.assertFalse(synced['recovered_after_delivery'])
		self.assertTrue((self.project / 'ꙮ/≻/61–80/75.md').is_file())
		self.assertIsNone(journal.find_step_file(self.project / 'ꙮ/≻', 76))
		again = self.sync()['turns'][0]
		self.assertEqual(again['status'], 'delivered')
		self.assertEqual(again['journal_steps'], [75])
		other = AntigravityCompletionTests()
		other.setUp()
		self.addCleanup(other.doCleanups)
		ojdir = other.project / 'ꙮ/1 - Analysis'
		(ojdir / 'req').mkdir(parents=True, exist_ok=True)
		(ojdir / 'res').mkdir(parents=True, exist_ok=True)
		gdir = journal.state_dir(ojdir) / 'answer-groups'
		gdir.mkdir(parents=True, exist_ok=True)
		(gdir / 'native-owner36.json').write_text(json.dumps({'version': 1, 'journal': str(ojdir.resolve()), 'turn': 'native-owner36', 'status': 'complete', 'steps': [36], 'requests': ['Original step 36 request'], 'response_sha256': '11' * 32, 'tokens': ['tok36'], 'request_ids': ['other-conv-112']}), encoding='utf-8')
		(ojdir / 'req/36.md').write_text('Native user', encoding='utf-8')
		(ojdir / 'res/36.md').write_text('Overwritten 36 response', encoding='utf-8')
		other.finish('Overwritten 36 response')
		conflict_res = other.sync()
		self.assertFalse(conflict_res['valid'])
		self.assertEqual(conflict_res['turns'][0]['status'], 'conflict')
		self.assertIn('claimed by another answer group', conflict_res['turns'][0]['detail'])
		self.assertTrue((other.project / 'ꙮ/≻/21–40/36.md').is_file())
		self.assertIsNone(journal.find_step_file(other.project / 'ꙮ/≻', 37))
	# 2026-11-02
	# "Prevent journal-watch duplicate pairs on orphan steps, block direct journal writes bypassing answer-prepare, add recover-turn-violation, and harden watcher lifecycle":
	# https://github.com/dmitry-ai/harness/issues/36
	# @used-by :mod:`unittest`
	def test_recover_turn_violation_unblocks_prepare_and_gate_blocks_direct_journal_writes(self):
		import check_rules_and_server_gate as gate
		self.assertIsNotNone(gate.check_journal_write_gate('write_file', {'Path': 'C:/work/project/ꙮ/1 - \u0410\u043d\u0430\u043b\u0438\u0437/req/36.md'}))
		self.assertIsNotNone(gate.check_journal_write_gate('edit_file', {'Path': 'C:/work/project/ꙮ/res/120.md'}))
		self.assertIsNotNone(gate.check_journal_write_gate('write_file', {'Path': 'C:/work/project/ꙮ/≺/201–220/202.md'}))
		self.assertIsNotNone(gate.check_journal_write_gate('run_command', {'CommandLine': 'python scripts/record_step.py --dir ꙮ'}))
		self.assertIsNone(gate.check_journal_write_gate('write_file', {'Path': 'C:/work/project/ꘖ/data/scratch/answer.md'}))
		self.rows += [
			{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'g1', 'name': 'run_command', 'args': {'CommandLine': 'git status --short'}}, {'id': 'h1', 'name': 'run_command', 'args': {'CommandLine': 'curl.exe https://example.com/'}}]}
		]
		self.write()
		with self.assertRaisesRegex(ValueError, 'EXEC-5 violation'):
			completion.prepare(self.project, 'Final after recovery.', self.cid, platform='antigravity', backend=self.backend, watch=False)
		rec = completion.recover_turn_violation(self.project, self.cid, reason='Verified retrospective violation recovery', platform='antigravity', backend=self.backend)
		self.assertTrue(rec['exec5_check']['verified'])
		self.assertTrue(rec['exec5_check'].get('recovered_via_receipt'))
		self.assertTrue(rec['http_fetch_check']['verified'])
		self.assertTrue(rec['http_fetch_check'].get('recovered_via_receipt'))
		prepared = completion.prepare(self.project, 'Final after recovery.', self.cid, platform='antigravity', backend=self.backend, watch=False)
		self.assertTrue(prepared['ready'])
	# 2026-11-02
	# "Prevent journal-watch duplicate pairs on orphan steps, block direct journal writes bypassing answer-prepare, add recover-turn-violation, and harden watcher lifecycle":
	# https://github.com/dmitry-ai/harness/issues/36
	# @used-by :mod:`unittest`
	def test_crlf_prepared_journal_and_system_message_subagent_completion_do_not_conflict(self):
		prepared = completion.prepare(self.project, 'Line 1\r\nLine 2\r\n', self.cid, platform='antigravity', backend=self.backend, watch=False)
		self.assertTrue(prepared['ready'])
		self.finish('Line 1\nLine 2')
		synced = self.sync()['turns'][0]
		self.assertEqual(synced['status'], 'delivered')
		self.assertTrue(synced['delivery_verified'])
	# 2026-11-02
	# "Replace special-case grounding/locale regexes with universal locale, relational claim arity, standalone-number, capability, and review gates":
	# https://github.com/dmitry-ai/harness/issues/37
	# @used-by :mod:`unittest`
	def test_universal_gates_m1_to_m6_for_external_writes_dict_issues_and_kb_mutations(self):
		import check_rules_and_server_gate as gate
		self.assertIsNotNone(gate.check_external_write_gate('run_command', {'CommandLine': 'gh issue create --repo smokeday-com/m --title T --body B'}))
		self.assertIsNotNone(gate.check_external_write_gate('run_command', {'CommandLine': 'gh api repos/smokeday-com/m/issues/37/comments -X POST'}))
		marker = self.project / 'ꘖ/project.json'
		marker.parent.mkdir(parents=True, exist_ok=True)
		marker.write_text(json.dumps({'job_id': '~123456'}), encoding='utf-8')
		res_begin = completion.begin(self.project, self.cid, platform='antigravity', backend=self.backend, watch=False)
		body_p = self.project / 'ꘖ/data/scratch/issue.md'
		body_p.parent.mkdir(parents=True, exist_ok=True)
		body_p.write_text('## Root Cause\nBody.\n', encoding='utf-8')
		self.assertIsNotNone(gate.check_external_write_gate('run_command', {'CommandLine': f'python df_github_issue.py create --repo smokeday-com/m --title T --body-file "{body_p}"'}))
		tpath = self.project / res_begin['state']
		tdata = json.loads(tpath.read_text(encoding='utf-8'))
		tdata['github_issues'] = {
			'https://github.com/smokeday-com/m/issues/48': {
				'repo': 'smokeday-com/m',
				'number': 48,
				'url': 'https://github.com/smokeday-com/m/issues/48',
				'state': 'open',
				'last_action': 'create',
			}
		}
		tpath.write_text(json.dumps(tdata), encoding='utf-8')
		ev_p = self.project / 'ꘖ/KB/Evidence/GitHub/smokeday-com__m/issue-48.json'
		ev_p.parent.mkdir(parents=True, exist_ok=True)
		ev_p.write_text(json.dumps({'url': 'https://github.com/smokeday-com/m/issues/48', 'number': 48, 'state': 'open', 'title': '\u0420\u0443\u0441\u0441\u043a\u0438\u0439 \u0437\u0430\u0433\u043e\u043b\u043e\u0432\u043e\u043a', 'body': '\u0420\u0443\u0441\u0441\u043a\u0438\u0439 \u0442\u0435\u043a\u0441\u0442 \u043e\u043f\u0438\u0441\u0430\u043d\u0438\u044f \u0437\u0430\u0434\u0430\u0447\u0438 \u0441 \u043a\u043e\u0434\u043e\u043c `test`.'}), encoding='utf-8')
		with self.assertRaisesRegex(ValueError, 'EXEC-5 violation in active turn \\(code/issue lifecycle incomplete\\).*LOCALE_MISMATCH'):
			completion.prepare(self.project, 'Summary.', self.cid, platform='antigravity', backend=self.backend, watch=False)
	# 2026-11-02
	# "Eliminate quadratic HTML extraction bloat, enforce output and Git blob size invariants, and protect Cygwin Git hooks and credential locks":
	# https://github.com/dmitry-ai/harness/issues/38
	# @used-by :mod:`unittest`
	def test_git_blob_size_gates_cygwin_paths_and_stale_credential_locks(self):
		import os
		import subprocess
		import git_shim
		from agent_tools import git_gate
		self.assertEqual(git_gate.normalize_host_path('/cygdrive/c/work/research'), Path('C:/work/research'))
		eff_read, _ = git_shim.prepare_git_invocation(['-C', '/cygdrive/c/work/research', 'status', '--short'])
		self.assertEqual(eff_read[:3], ['--no-optional-locks', '-C', 'C:/work/research'])
		lock_old = self.root / 'old.git-credentials.lock'
		lock_fresh = self.root / 'fresh.git-credentials.lock'
		lock_old.write_text('', encoding='utf-8')
		lock_fresh.write_text('', encoding='utf-8')
		old_ts = time.time() - 60.0
		os.utime(lock_old, (old_ts, old_ts))
		removed = git_gate.cleanup_stale_credential_locks(10.0, candidates=[lock_old, lock_fresh], check_running=False)
		self.assertEqual(removed, [str(lock_old)])
		self.assertFalse(lock_old.exists())
		self.assertTrue(lock_fresh.exists())
		bare = self.root / 'remote-blobs.git'
		subprocess.run(['git', 'init', '--bare', str(bare)], check=True, capture_output=True)
		# 2026-12-08 "Move commit-message issue URL policy to OS-argv boundary behind CommitMessagePolicySpecification": https://github.com/dmitry-ai/harness/issues/621
		repo = self.root / 'blob-proj/code'
		list(map(Path.mkdir, (repo.parent, repo.parent / '_', repo)))
		subprocess.run(['git', 'init'], cwd=repo, check=True, capture_output=True)
		subprocess.run(['git', 'config', 'user.email', 'test@example.com'], cwd=repo, check=True, capture_output=True)
		subprocess.run(['git', 'config', 'user.name', 'Test'], cwd=repo, check=True, capture_output=True)
		subprocess.run(['git', 'remote', 'add', 'origin', str(bare)], cwd=repo, check=True, capture_output=True)
		har_file = repo / 'source/session.har'
		har_file.parent.mkdir(parents=True, exist_ok=True)
		har_file.write_bytes(b'H' * 1024)
		ext_file = repo / 'Evidence/HTTP/obs1/cap1/extracted-html.json'
		ext_file.parent.mkdir(parents=True, exist_ok=True)
		ext_file.write_bytes(b'E' * 2048)
		subprocess.run(['git', 'add', 'source/session.har', 'Evidence/HTTP/obs1/cap1/extracted-html.json'], cwd=repo, check=True, capture_output=True)
		git_gate.verify_staged_blob_sizes(repo)
		with patch.object(git_gate, 'EXTRACTED_MAX_BYTES', 1500):
			with self.assertRaisesRegex(ValueError, 'Staged derived extraction file .* exceeding MAX_BYTES'):
				git_gate.verify_staged_blob_sizes(repo)
		with patch.object(git_gate, 'GITHUB_MAX_BLOB_BYTES', 512):
			with self.assertRaisesRegex(ValueError, 'Staged Git blob .* exceeding GitHub GH001 hard limit'):
				git_gate.verify_staged_blob_sizes(repo)
		subprocess.run(['git', 'commit', '-m', 'Initial files kept in git'], cwd=repo, check=True, capture_output=True)
		git_gate.verify_push_blob_sizes(repo)
		with patch.object(git_gate, 'EXTRACTED_MAX_BYTES', 1500):
			with self.assertRaisesRegex(ValueError, 'Unpushed derived extraction blob .* exceeding MAX_BYTES'):
				git_gate.verify_push_blob_sizes(repo)
		with patch.object(git_gate, 'GITHUB_MAX_BLOB_BYTES', 512):
			with self.assertRaisesRegex(ValueError, 'Unpushed Git blob .* exceeding GitHub GH001 hard limit'):
				git_gate.verify_push_blob_sizes(repo)
		eff_push, _ = git_shim.prepare_git_invocation(['-C', str(repo), 'push', 'origin', 'HEAD'])
		self.assertEqual(eff_push[:2], ['-c', 'credentialstore.locktimeoutms=5000'])
		# 2026-11-02
		# "Enforce GitHub Issue URL commit requirement across all repositories for agents while exempting human user commits by invocation context":
		# https://github.com/dmitry-ai/harness/issues/39
		self.assertFalse(git_gate.is_agent_git_context(env={}, ancestor_names=('python.exe', 'sh.exe', 'git.exe', 'bash.exe', 'windowsterminal.exe', 'explorer.exe')))
		self.assertTrue(git_gate.is_agent_git_context(env={'ANTIGRAVITY_AGENT': '1'}, ancestor_names=('python.exe', 'bash.exe')))
		self.assertTrue(git_gate.is_agent_git_context(env={}, ancestor_names=('python.exe', 'sh.exe', 'git.exe', 'powershell.exe', 'language_server.exe', 'antigravity.exe')))
		self.assertTrue(git_gate.is_agent_git_context(env={}, ancestor_names=('python.exe', 'sh.exe', 'git.exe', 'codex-command-runner.exe', 'codex.exe')))
		msg_file = repo / '.git/COMMIT_EDITMSG'
		msg_file.write_text('2026-11-02\n', encoding='utf-8')
		(repo / 'note.md').write_text('human note\n', encoding='utf-8')
		subprocess.run(['git', 'add', 'note.md'], cwd=repo, check=True, capture_output=True)
		self.assertEqual(git_gate.run_git_hook('pre-commit', cwd=repo, agent_context=False), 0)
		self.assertEqual(git_gate.run_git_hook('commit-msg', [str(msg_file)], cwd=repo, agent_context=False), 0)
		self.assertEqual(git_gate.run_git_hook('commit-msg', [str(msg_file)], cwd=repo, agent_context=True), 2)
		with self.assertRaisesRegex(ValueError, 'commit message for an agent commit must contain only the GitHub Issue URL'):
			git_gate.verify_git_write_invocation(['-C', str(repo), 'commit', '-m', '2026-11-02'], agent_context=True)
		git_gate.verify_git_write_invocation(['-C', str(repo), 'commit', '-am', '2026-11-02'], agent_context=False)
		msg_file.write_text('https://github.com/dmitry-ai/harness/issues/39\n', encoding='utf-8')
		self.assertEqual(git_gate.run_git_hook('commit-msg', [str(msg_file)], cwd=repo, agent_context=True), 0)
		# 2026-11-02
		# "Eliminate flashing Git console windows on Windows by enforcing CREATE_NO_WINDOW and skipping redundant Git subprocesses in journal-watch":
		# https://github.com/dmitry-ai/harness/issues/40
		self.assertEqual(git_gate._NO_WINDOW, getattr(subprocess, 'CREATE_NO_WINDOW', 0))
		with patch.object(completion, '_code_and_issue_lifecycle_status', side_effect=AssertionError('sync must not run git lifecycle checks')):
			self.finish('Delivered without git storm in sync.')
			synced = self.sync()['turns'][0]
			self.assertTrue(synced['delivery_verified'])
	# 2026-11-03
	# "Isolate post-finalize turns from authorize gate, reset readiness state, and enable conflict journal recovery":
	# https://github.com/dmitry-ai/harness/issues/43
	# @used-by :mod:`unittest`
	def test_post_finalize_turn_with_adopted_request_skips_authorize_when_non_substantive(self):
		pj = self.project / 'ꘖ/project.json'
		pj.parent.mkdir(parents=True, exist_ok=True)
		pj.write_text(json.dumps({'job_id': '~987654'}), encoding='utf-8')
		wf_path = self.project / 'ꘖ/data/workflow.json'
		wf_path.parent.mkdir(parents=True, exist_ok=True)
		wf_state = {
			'schema_version': 1,
			'project_root': str(self.project),
			'job_id': '~987654',
			'legacy': True,
			'stages': {'finalize': {'status': 'complete'}},
			'questions': {},
			'reviews': [],
			'events': [],
			'requests': [{'id': f'{self.cid}-0', 'text': 'Native user', 'native_step': 0, 'native_conversation_id': self.cid}]
		}
		wf_path.write_text(json.dumps(wf_state), encoding='utf-8')
		completion.begin(self.project, self.cid, platform='antigravity', backend=self.backend, watch=False)
		prepared = completion.prepare(self.project, 'Simple answer without any HM tags.', self.cid, platform='antigravity', backend=self.backend, watch=False)
		self.assertTrue(prepared['ready'])
		updated_wf = json.loads(wf_path.read_text(encoding='utf-8'))
		req = next(r for r in updated_wf['requests'] if r['id'] == f'{self.cid}-0')
		self.assertIsNotNone(req.get('response_prepared'))
	# 2026-11-03
	# "Isolate post-finalize turns from authorize gate, reset readiness state, and enable conflict journal recovery":
	# https://github.com/dmitry-ai/harness/issues/43
	# @used-by :mod:`unittest`
	def test_adopt_and_unadopt_requests_lifecycle(self):
		pj = self.project / 'ꘖ/project.json'
		pj.parent.mkdir(parents=True, exist_ok=True)
		pj.write_text(json.dumps({'job_id': '~987654'}), encoding='utf-8')
		wf_path = self.project / 'ꘖ/data/workflow.json'
		wf_path.parent.mkdir(parents=True, exist_ok=True)
		wf_state = {
			'schema_version': 1,
			'project_root': str(self.project),
			'job_id': '~987654',
			'legacy': True,
			'stages': {'finalize': {'status': 'complete'}},
			'questions': {},
			'reviews': [],
			'events': [],
			'requests': []
		}
		wf_path.write_text(json.dumps(wf_state), encoding='utf-8')
		from agent_tools import workflow as flow
		with self.assertRaisesRegex(ValueError, 'Initial analysis finalize stage is already complete'):
			flow.adopt_requests(self.project, self.cid, backend=self.backend, platform='antigravity')
		flow.adopt_requests(self.project, self.cid, allow_finalized=True, backend=self.backend, platform='antigravity')
		updated_wf = json.loads(wf_path.read_text(encoding='utf-8'))
		self.assertEqual(len(updated_wf['requests']), 1)
		flow.unadopt_requests(self.project, conversation_id=self.cid)
		updated_wf2 = json.loads(wf_path.read_text(encoding='utf-8'))
		self.assertEqual(len(updated_wf2['requests']), 0)
	# 2026-11-03
	# "Isolate post-finalize turns from authorize gate, reset readiness state, and enable conflict journal recovery":
	# https://github.com/dmitry-ai/harness/issues/43
	# @used-by :mod:`unittest`
	def test_journal_sync_adopt_conflict_recovers_failed_turn(self):
		pj = self.project / 'ꘖ/project.json'
		pj.parent.mkdir(parents=True, exist_ok=True)
		pj.write_text(json.dumps({'job_id': '~987654'}), encoding='utf-8')
		completion.begin(self.project, self.cid, platform='antigravity', backend=self.backend, watch=False)
		state_file = next((self.project / 'ꘖ/data/turns').glob('*.json'))
		state_val = json.loads(state_file.read_text(encoding='utf-8'))
		state_val['readiness_check'] = {'verified': False, 'checked_at': '2026-11-03T00:00:00+00:00', 'detail': 'Simulated gate failure'}
		state_file.write_text(json.dumps(state_val), encoding='utf-8')
		self.finish('Direct chat response.')
		ordinary_sync = self.sync()
		self.assertFalse(ordinary_sync['valid'])
		self.assertEqual(ordinary_sync['turns'][0]['status'], 'conflict')
		recovered_sync = completion.sync(self.project, self.cid, platform='antigravity', backend=self.backend, adopt_conflict=True)
		self.assertTrue(recovered_sync['valid'])
		turn_res = recovered_sync['turns'][0]
		self.assertEqual(turn_res['status'], 'delivered')
		self.assertTrue(turn_res['delivery_verified'])
		self.assertTrue(turn_res['recovered_after_delivery'])
	# 2026-11-10
	# "Isolate turn scratch answer files, allow pre-delivery response re-preparation, and enforce preemptive step/compaction budget stop":
	# https://github.com/dmitry-ai/harness/issues/49
	# @used-by :mod:`unittest`
	def test_parallel_turn_scratch_isolation_and_budget_gate(self):
		import argparse
		from agent_tools.operations import _operation_input
		from check_markdown_slop import check_markdown_content
		res_begin = completion.begin(self.project, self.cid, platform='antigravity', backend=self.backend, watch=False)
		turn_key = res_begin['turn_key']
		self.assertIn('budget_check', res_begin)
		scratch = self.project / 'ꘖ/data/scratch'
		scratch.mkdir(parents=True, exist_ok=True)
		shared_ans = scratch / 'answer.md'
		shared_ans.write_text('Shared answer.', encoding='utf-8')
		other_turn = self.project / 'ꘖ/data/turns/otherturn123.json'
		other_turn.write_text(json.dumps({'status': 'open', 'conversation_id': str(uuid.uuid4()), 'budget_check': {'graceful_checkpoint_required': True, 'continuation_saved': False}}), encoding='utf-8')
		args = argparse.Namespace(command='answer-prepare', project=self.project, conversation=self.cid, consume_input=True, expected_sha256=None)
		with self.assertRaisesRegex(ValueError, 'answer-<turn_key>\\.md'):
			_operation_input(args, shared_ans)
		isolated_ans = scratch / f'answer-{turn_key}.md'
		isolated_ans.write_text('Isolated answer.', encoding='utf-8')
		args_bad_sha = argparse.Namespace(command='answer-prepare', project=self.project, conversation=self.cid, consume_input=True, expected_sha256='0' * 64)
		with self.assertRaisesRegex(ValueError, 'SHA-256 mismatch'):
			_operation_input(args_bad_sha, isolated_ans)
		deliverable = self.project / 'Letters/1.md'
		deliverable.parent.mkdir(parents=True, exist_ok=True)
		violation = check_markdown_content('Single sentence.  \n', str(deliverable))
		# 2026-12-08 "Disable turn volume and compaction ceilings across all workspaces and ban compaction blocked-report": https://github.com/dmitry-ai/harness/issues/629
		self.assertIsNone(violation)
	# 2026-11-10
	# "Enforce source grounding and review.authorize across external client deliverables, edit_file calls, and post-compaction tool outputs":
	# https://github.com/dmitry-ai/harness/issues/50
	# @used-by :mod:`unittest`
	def test_client_deliverable_grounding_and_evicted_step_output_gate(self):
		from agent_tools.source_grounding import local_source_grounding_issues
		deliverable = self.project / 'Letters/1.md'
		deliverable.parent.mkdir(parents=True, exist_ok=True)
		unlinked = 'Order `#3100110539` with auth_code `00456Z` at https://example.com/sales/order/view/order_id/1021242/ failed.  \n'
		errs = local_source_grounding_issues(self.project, unlinked, doc_path=deliverable)
		self.assertTrue(any(('without linking to a Tier 0 primary source' in e for e in errs)), errs)
		ev_file = self.project / 'ꘖ/KB/Evidence/order-1021240.json'
		ev_file.parent.mkdir(parents=True, exist_ok=True)
		ev_file.write_text('{"increment_id": "3100110537", "order_id": "1021240", "auth_code": "06319G"}', encoding='utf-8')
		wrong_linked = f'See [order-1021240.json]({ev_file.as_posix()}) for `#3100110539` and `00456Z` at https://example.com/sales/order/view/order_id/1021242/.  \n'
		errs2 = local_source_grounding_issues(self.project, wrong_linked, doc_path=deliverable)
		self.assertTrue(any(('order_id/1021242' in e for e in errs2)), errs2)
		self.assertTrue(any(('00456Z' in e for e in errs2)), errs2)
		comp_turn = {'compaction': {'occurred': True, 'last_checkpoint_step': 10, 'pre_checkpoint_tool_steps': [5], 'post_checkpoint_recovery_steps': [11], 'recovered_in_trace': True, 'pre_checkpoint_read_files': ['C:/Users/test/.system_generated/steps/5/output.txt'], 'post_checkpoint_read_files': [], 'post_checkpoint_written_files': [str(deliverable)], 'evicted_unreread_files': ['C:/Users/test/.system_generated/steps/5/output.txt']}}
		c_status = completion._compaction_status(self.project, 'k1', comp_turn)
		self.assertFalse(c_status['verified'])
		self.assertIn('C:/Users/test/.system_generated/steps/5/output.txt', c_status['unreread_analysis_sources'])
	# 2026-11-10
	# "Fix Antigravity executor/generation model mismatch in native-review-proof, decouple post-finalize deliverable reviews from initial Analysis.json, cache source grounding, and preserve journal recording on gate failure":
	# https://github.com/dmitry-ai/harness/issues/51
	# @used-by :mod:`unittest`
	def test_issue51_post_finalize_deliverable_decoupling_journal_persistence_and_grounding_cache(self):
		from agent_tools import source_grounding
		pj = self.project / 'ꘖ/project.json'
		pj.parent.mkdir(parents=True, exist_ok=True)
		pj.write_text(json.dumps({'job_id': '~515151'}), encoding='utf-8')
		ev_file = self.project / 'ꘖ/KB/Evidence/db-matrix.json'
		ev_file.parent.mkdir(parents=True, exist_ok=True)
		ev_file.write_text(json.dumps({'sku': 'SKU-51', 'rows': 42, 'mem_total': 16384}), encoding='utf-8')
		deliverable = self.project / 'Letters/my/2026/11/10/result/Sections/Proposed/5 - Product Matrix.md'
		deliverable.parent.mkdir(parents=True, exist_ok=True)
		deliverable.write_text(f'Verified 42 rows in [db-matrix.json]({ev_file.as_posix()}).  \n', encoding='utf-8')
		wf_path = self.project / 'ꘖ/data/workflow.json'
		wf_path.parent.mkdir(parents=True, exist_ok=True)
		wf_path.write_text(json.dumps({'schema_version': 1, 'project_root': str(self.project), 'job_id': '~515151', 'stages': {'finalize': {'status': 'complete'}}, 'questions': {}, 'reviews': [], 'events': [], 'requests': []}), encoding='utf-8')
		self.rows += [
			{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'w1', 'name': 'write_file', 'args': {'Path': str(deliverable), 'Content': deliverable.read_text(encoding='utf-8')}}]},
			{'step_index': 2, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'c1', 'name': 'run_command', 'args': {'CommandLine': 'python harness.py answer-prepare'}}]},
			{'step_index': 3, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'c2', 'name': 'run_command', 'args': {'CommandLine': 'python harness.py native-review-proof'}}]},
		]
		self.write()
		begun = completion.begin(self.project, self.cid, platform='antigravity', backend=self.backend, watch=False)
		self.assertEqual(begun['delegation_check']['unpersisted_step_streak'], 1)
		ans_text = f'Updated [5 - Product Matrix.md]({deliverable.as_posix()}) with 42 rows from [db-matrix.json]({ev_file.as_posix()}).  \n'
		prepared = completion.prepare(self.project, ans_text, self.cid, platform='antigravity', backend=self.backend, watch=False)
		self.assertTrue(prepared['ready'])
		self.assertEqual(prepared['journal_steps'], [1])
		disc = source_grounding.discover_entity_tier0_sources(self.project, 'Check mem_total metric.')
		self.assertTrue((self.project / 'ꘖ/data/grounding-cache.json').is_file())
		self.assertTrue(any(('db-matrix.json' in d['path'] for d in disc)))
		state_file = next((self.project / 'ꘖ/data/turns').glob('*.json'))
		st_val = json.loads(state_file.read_text(encoding='utf-8'))
		st_val['readiness_check'] = {'verified': False, 'checked_at': '2026-11-10T04:10:12+00:00', 'detail': 'REVIEW-1 / KB-3 violation in active turn: stale resolved check'}
		state_file.write_text(json.dumps(st_val), encoding='utf-8')
		self.finish(ans_text)
		synced = self.sync()
		self.assertTrue(synced['valid'])
		self.assertEqual(synced['turns'][0]['status'], 'delivered')
# 2026-10-23
# "Implement turn-completion contract, journal watcher, primary source admission, and Codex root AGENTS.md loader":
# https://github.com/dmitry-ai/harness/issues/16
# 2026-10-31
# "Reorganize AI into universal harness repository, translate rules and documentation to English, format per P.md, and enforce issue-driven Git workflow":
# https://github.com/dmitry-ai/harness/issues/26
class CausalBasisTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_observed_ignorance_to_equal_probability_error_is_rejected(self):
		text = 'Scores are conditional: equal percentages mean there is no evidentiary basis to prefer one over the other.'
		self.assertTrue(unsupported_probability_claims(text))
	# @used-by :mod:`unittest`
	def test_quotes_code_negation_and_explicit_symmetric_prior_are_allowed(self):
		bad = 'equal percentages mean there is no evidentiary basis'
		for text in ['> ' + bad, '```text\n' + bad + '\n```', 'The source writes: «' + bad + '».', 'Absence of data does not mean equal probabilities.', 'Equal prior probabilities are given by the symmetric experiment condition.']:
			self.assertFalse(unsupported_probability_claims(text), text)
# 2026-11-13
# "Extract issue_lifecycle.py from completion.py, fix open backlog-issue lifecycle gating, and consolidate Git/issue helpers in git_gate.py":
# https://github.com/dmitry-ai/harness/issues/53
class IssueLifecycleTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_mixed_multi_commit_closed_issues_and_open_backlog_issue(self):
		import subprocess
		from agent_tools import issue_lifecycle
		with tempfile.TemporaryDirectory() as temp:
			base = Path(temp)
			bare = base / 'remote.git'
			subprocess.run(['git', 'init', '--bare', str(bare)], check=True, capture_output=True)
			project = base / 'proj'
			(project / '_/\ua616').mkdir(parents=True, exist_ok=True)
			code_repo = project / 'code'
			code_repo.mkdir(parents=True, exist_ok=True)
			# 2026-11-26 "Enforce pushed Git tags on issue-closing commits in lifecycle gates": https://github.com/dmitry-ai/harness/issues/263
			subprocess.run(['git', 'init'], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			(code_repo / '.git/config').write_text((code_repo / '.git/config').read_text(encoding='utf-8') + f'[user]\n\temail = test@example.com\n\tname = Test\n[remote "origin"]\n\turl = https://github.com/dmitry-ai/antigravity-addons.git\n\tpushurl = {bare.as_posix()}\n\tfetch = +refs/heads/*:refs/remotes/origin/*\n[url "{bare.as_posix()}"]\n\tinsteadOf = https://github.com/dmitry-ai/antigravity-addons.git\n', encoding='utf-8')
			url_a = 'https://github.com/dmitry-ai/antigravity-addons/' + 'issues/901'
			url_b = 'https://github.com/dmitry-ai/antigravity-addons/' + 'issues/902'
			url_backlog = 'https://github.com/dmitry-ai/antigravity-addons/' + 'issues/903'
			file_a = code_repo / 'a.py'
			file_b = code_repo / 'b.py'
			file_a.write_text('# ' + url_a + '\nx = 1\n', encoding='utf-8')
			# 2026-11-26 "Enforce pushed Git tags on issue-closing commits in lifecycle gates": https://github.com/dmitry-ai/harness/issues/263
			subprocess.run(['git', 'add', 'a.py'], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			subprocess.run(['git', 'commit', '-m', url_a], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			repo_tags.ensure_commit_tag(code_repo, push=False)
			file_b.write_text('# ' + url_b + '\ny = 2\n', encoding='utf-8')
			subprocess.run(['git', 'add', 'b.py'], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			subprocess.run(['git', 'commit', '-m', url_b], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			repo_tags.ensure_commit_tag(code_repo, push=False)
			subprocess.run(['git', 'branch', '-M', 'main'], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			subprocess.run(['git', 'push', '-u', 'origin', 'main', '--tags'], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			ev_dir = project / '_/\ua616/KB/Evidence/GitHub/dmitry-ai__antigravity-addons'
			ev_dir.mkdir(parents=True, exist_ok=True)
			(ev_dir / 'issue-901.json').write_text(json.dumps({'url': url_a, 'issue': {'number': 901, 'state': 'OPEN', 'title': 'Fix A', 'body': '# Scope\nDetails.\n'}}), encoding='utf-8')
			(ev_dir / 'issue-902.json').write_text(json.dumps({'url': url_b, 'issue': {'number': 902, 'state': 'CLOSED', 'title': 'Fix B', 'body': '# Scope\nDetails.\n'}}), encoding='utf-8')
			(ev_dir / 'issue-903.json').write_text(json.dumps({'url': url_backlog, 'issue': {'number': 903, 'state': 'OPEN', 'title': 'Backlog C', 'body': '# Scope\nFuture refactoring.\n'}}), encoding='utf-8')
			turn = {'touched_files': [str(file_a), str(file_b)], 'issue_actions': [{'action': 'close', 'repo': 'dmitry-ai/antigravity-addons', 'number': 902, 'url': url_b, 'state': 'closed'}, {'action': 'create', 'repo': 'dmitry-ai/antigravity-addons', 'number': 903, 'url': url_backlog, 'state': 'open'}]}
			unclosed_first = issue_lifecycle.code_and_issue_lifecycle_status(project, turn, turn_state={})
			self.assertFalse(unclosed_first['verified'])
			self.assertTrue(any(('issues/901 remains open' in v for v in unclosed_first['violations'])), unclosed_first['violations'])
			self.assertFalse(any(('issues/903 remains open' in v for v in unclosed_first['violations'])), unclosed_first['violations'])
			(ev_dir / 'issue-901.json').write_text(json.dumps({'url': url_a, 'issue': {'number': 901, 'state': 'CLOSED', 'title': 'Fix A', 'body': '# Scope\nDetails.\n'}}), encoding='utf-8')
			verified = issue_lifecycle.code_and_issue_lifecycle_status(project, turn, turn_state={})
			self.assertTrue(verified['verified'], verified['violations'])
	# 2026-11-18
	# "Enforce parent problem issues and per-subtask child issue commits across issue and Git lifecycle gates":
	# https://github.com/dmitry-ai/harness/issues/84
	# @used-by :mod:`unittest`
	def test_multi_subtask_parent_and_child_commits_enforced_in_lifecycle(self):
		import subprocess
		from agent_tools import issue_lifecycle
		with tempfile.TemporaryDirectory() as temp:
			base = Path(temp)
			bare = base / 'remote.git'
			subprocess.run(['git', 'init', '--bare', str(bare)], check=True, capture_output=True)
			project = base / 'proj'
			(project / '_/\ua616').mkdir(parents=True, exist_ok=True)
			code_repo = project / 'code'
			code_repo.mkdir(parents=True, exist_ok=True)
			# 2026-11-26 "Enforce pushed Git tags on issue-closing commits in lifecycle gates": https://github.com/dmitry-ai/harness/issues/263
			subprocess.run(['git', 'init'], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			(code_repo / '.git/config').write_text((code_repo / '.git/config').read_text(encoding='utf-8') + f'[user]\n\temail = test@example.com\n\tname = Test\n[remote "origin"]\n\turl = https://github.com/dmitry-ai/antigravity-addons.git\n\tpushurl = {bare.as_posix()}\n\tfetch = +refs/heads/*:refs/remotes/origin/*\n[url "{bare.as_posix()}"]\n\tinsteadOf = https://github.com/dmitry-ai/antigravity-addons.git\n', encoding='utf-8')
			url_mono = 'https://github.com/dmitry-ai/antigravity-addons/' + 'issues/910'
			url_p = 'https://github.com/dmitry-ai/antigravity-addons/' + 'issues/920'
			url_c1 = 'https://github.com/dmitry-ai/antigravity-addons/' + 'issues/921'
			url_c2 = 'https://github.com/dmitry-ai/antigravity-addons/' + 'issues/922'
			f_mono = code_repo / 'mono.py'
			f_mono.write_text('# ' + url_mono + '\nx = 1\n', encoding='utf-8')
			# 2026-11-26 "Enforce pushed Git tags on issue-closing commits in lifecycle gates": https://github.com/dmitry-ai/harness/issues/263
			subprocess.run(['git', 'add', 'mono.py'], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			subprocess.run(['git', 'commit', '-m', url_mono], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			repo_tags.ensure_commit_tag(code_repo, push=False)
			subprocess.run(['git', 'branch', '-M', 'main'], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			subprocess.run(['git', 'push', '-u', 'origin', 'main', '--tags'], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			ev_dir = project / '_/\ua616/KB/Evidence/GitHub/dmitry-ai__antigravity-addons'
			ev_dir.mkdir(parents=True, exist_ok=True)
			(ev_dir / 'issue-910.json').write_text(json.dumps({'url': url_mono, 'issue': {'number': 910, 'state': 'CLOSED', 'title': 'Monolithic fix', 'body': '## Problem\nSingle issue.\n'}}), encoding='utf-8')
			multi_resp = 'Implemented both recommendations:\n1. **M-1**: First subtask.\n1. **M-2**: Second subtask.\n'
			mono_turn = {'touched_files': [str(f_mono)], 'issue_actions': [{'action': 'create', 'repo': 'dmitry-ai/antigravity-addons', 'number': 910, 'url': url_mono, 'state': 'open'}, {'action': 'close', 'repo': 'dmitry-ai/antigravity-addons', 'number': 910, 'url': url_mono, 'state': 'closed'}]}
			mono_res = issue_lifecycle.code_and_issue_lifecycle_status(project, mono_turn, turn_state={}, response=multi_resp)
			self.assertFalse(mono_res['verified'])
			self.assertTrue(any(('autonomous M-* subtasks' in v for v in mono_res['violations'])), mono_res['violations'])
			f_c1 = code_repo / 'c1.py'
			f_c2 = code_repo / 'c2.py'
			f_c1.write_text('# ' + url_c1 + '\na = 1\n', encoding='utf-8')
			# 2026-11-26 "Enforce pushed Git tags on issue-closing commits in lifecycle gates": https://github.com/dmitry-ai/harness/issues/263
			subprocess.run(['git', 'add', 'c1.py'], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			subprocess.run(['git', 'commit', '-m', url_c1], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			repo_tags.ensure_commit_tag(code_repo, push=False)
			f_c2.write_text('# ' + url_c2 + '\nb = 2\n', encoding='utf-8')
			subprocess.run(['git', 'add', 'c2.py'], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			subprocess.run(['git', 'commit', '-m', url_c2], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			repo_tags.ensure_commit_tag(code_repo, push=False)
			subprocess.run(['git', 'push', 'origin', 'main', '--tags'], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			(ev_dir / 'issue-920.json').write_text(json.dumps({'url': url_p, 'issue': {'number': 920, 'state': 'CLOSED', 'title': 'Parent problem report', 'body': '## Problem\nRoot causes.\n'}}), encoding='utf-8')
			(ev_dir / 'issue-921.json').write_text(json.dumps({'url': url_c1, 'number': 921, 'parent_number': 920, 'state': 'CLOSED', 'title': 'Implement M-1', 'body': f'Parent: #920\n\n## Scope\nFirst subtask.\n'}), encoding='utf-8')
			(ev_dir / 'issue-922.json').write_text(json.dumps({'url': url_c2, 'number': 922, 'parent_number': 920, 'state': 'CLOSED', 'title': 'Implement M-2', 'body': f'Parent: #920\n\n## Scope\nSecond subtask.\n'}), encoding='utf-8')
			decomposed_turn = {
				'touched_files': [str(f_c1), str(f_c2)],
				'issue_actions': [
					{'action': 'create', 'repo': 'dmitry-ai/antigravity-addons', 'number': 920, 'url': url_p, 'state': 'open'},
					{'action': 'create', 'repo': 'dmitry-ai/antigravity-addons', 'number': 921, 'url': url_c1, 'state': 'open', 'parent_number': 920},
					{'action': 'close', 'repo': 'dmitry-ai/antigravity-addons', 'number': 921, 'url': url_c1, 'state': 'closed', 'parent_number': 920},
					{'action': 'create', 'repo': 'dmitry-ai/antigravity-addons', 'number': 922, 'url': url_c2, 'state': 'open', 'parent_number': 920},
					{'action': 'close', 'repo': 'dmitry-ai/antigravity-addons', 'number': 922, 'url': url_c2, 'state': 'closed', 'parent_number': 920},
					{'action': 'close', 'repo': 'dmitry-ai/antigravity-addons', 'number': 920, 'url': url_p, 'state': 'closed'},
				],
			}
			# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
			ok_res = issue_lifecycle.code_and_issue_lifecycle_status(project, decomposed_turn, turn_state={}, response=multi_resp + 'Tracked in dmitry-ai/antigravity-addons#920, dmitry-ai/antigravity-addons#921, dmitry-ai/antigravity-addons#922.\n')
			self.assertTrue(ok_res['verified'], ok_res['violations'])
	# 2026-11-18
	# "Fix post-audit edge cases in parent-child issue validation and turn-scoped lifecycle checks":
	# https://github.com/dmitry-ai/harness/issues/87
	# @used-by :mod:`unittest`
	def test_post_audit_turn_isolation_diagnostic_parent_and_unclosed_parent_checks(self):
		import subprocess
		from agent_tools import issue_lifecycle
		with tempfile.TemporaryDirectory() as temp:
			base = Path(temp)
			bare = base / 'remote.git'
			subprocess.run(['git', 'init', '--bare', str(bare)], check=True, capture_output=True)
			project = base / 'proj'
			(project / '_/\ua616').mkdir(parents=True, exist_ok=True)
			code_repo = project / 'code'
			code_repo.mkdir(parents=True)
			# 2026-11-26 "Enforce pushed Git tags on issue-closing commits in lifecycle gates": https://github.com/dmitry-ai/harness/issues/263
			subprocess.run(['git', 'init'], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			(code_repo / '.git/config').write_text((code_repo / '.git/config').read_text(encoding='utf-8') + f'[user]\n\temail = test@example.com\n\tname = Test\n[remote "origin"]\n\turl = https://github.com/dmitry-ai/antigravity-addons.git\n\tpushurl = {bare.as_posix()}\n\tfetch = +refs/heads/*:refs/remotes/origin/*\n[url "{bare.as_posix()}"]\n\tinsteadOf = https://github.com/dmitry-ai/antigravity-addons.git\n', encoding='utf-8')
			url_single = 'https://github.com/dmitry-ai/antigravity-addons/' + 'issues/931'
			url_backlog = 'https://github.com/dmitry-ai/antigravity-addons/' + 'issues/932'
			url_foreign = 'https://github.com/dmitry-ai/antigravity-addons/' + 'issues/999'
			f_single = code_repo / 'single.py'
			f_single.write_text('# ' + url_single + '\nx = 1\n', encoding='utf-8')
			# 2026-11-26 "Enforce pushed Git tags on issue-closing commits in lifecycle gates": https://github.com/dmitry-ai/harness/issues/263
			subprocess.run(['git', 'add', 'single.py'], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			subprocess.run(['git', 'commit', '-m', url_single], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			repo_tags.ensure_commit_tag(code_repo, push=False)
			subprocess.run(['git', 'branch', '-M', 'main'], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			subprocess.run(['git', 'push', '-u', 'origin', 'main', '--tags'], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			ev_dir = project / '_/\ua616/KB/Evidence/GitHub/dmitry-ai__antigravity-addons'
			ev_dir.mkdir(parents=True)
			(ev_dir / 'issue-931.json').write_text(json.dumps({'url': url_single, 'issue': {'number': 931, 'state': 'CLOSED', 'title': 'Single bugfix', 'body': '## Problem\nSingle fix.\n'}}), encoding='utf-8')
			(ev_dir / 'issue-932.json').write_text(json.dumps({'url': url_backlog, 'issue': {'number': 932, 'state': 'OPEN', 'title': 'Separate backlog note', 'body': '## Problem\nBacklog.\n'}}), encoding='utf-8')
			turn_single = {'touched_files': [str(f_single)], 'issue_actions': [{'action': 'create', 'repo': 'dmitry-ai/antigravity-addons', 'number': 931, 'url': url_single, 'state': 'closed'}, {'action': 'create', 'repo': 'dmitry-ai/antigravity-addons', 'number': 932, 'url': url_backlog, 'state': 'open'}]}
			tstate = {'platform': 'antigravity', 'conversation_id': 'conv-1', 'github_issues': {url_foreign: {'repo': 'dmitry-ai/antigravity-addons', 'number': 999, 'url': url_foreign, 'state': 'open', 'last_action': 'create', 'actions': ['create'], 'recorded_platform': 'codex', 'recorded_conversation_id': 'conv-other'}}}
			deferred_resp = 'Fixed single bug.\n\n## Deferred\n\n### M-3: Future work\n\n1. M-4 Deferred bullet.\n'
			self.assertEqual(issue_lifecycle._extract_implemented_m_roots_from_response(deferred_resp), [])
			# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
			res_single = issue_lifecycle.code_and_issue_lifecycle_status(project, turn_single, turn_state=tstate, response=deferred_resp + 'Tracked in dmitry-ai/antigravity-addons#931 and dmitry-ai/antigravity-addons#932.\n')
			self.assertTrue(res_single['verified'], res_single['violations'])
			diag_resp = '## Diagnosis\n1. `H-1` in `single.py`.\n1. `M-1` in `single.py`.\n'
			(ev_dir / 'issue-940.json').write_text(json.dumps({'url': 'https://github.com/dmitry-ai/antigravity-addons/issues/940', 'number': 940, 'state': 'OPEN', 'title': 'Diagnostic parent issue', 'body': '## Problem\nRoot causes.\n'}), encoding='utf-8')
			(ev_dir / 'issue-941.json').write_text(json.dumps({'url': 'https://github.com/dmitry-ai/antigravity-addons/issues/941', 'number': 941, 'parent_number': 940, 'state': 'OPEN', 'title': 'Diagnostic child issue', 'body': 'Parent: #940\n\n## Scope\nChild only.\n'}), encoding='utf-8')
			diag_child_turn = {'touched_files': [], 'issue_actions': [{'action': 'create', 'repo': 'dmitry-ai/antigravity-addons', 'number': 941, 'url': 'https://github.com/dmitry-ai/antigravity-addons/issues/941', 'state': 'open', 'parent_number': 940}]}
			self.assertFalse(issue_lifecycle.code_and_issue_lifecycle_status(project, diag_child_turn, turn_state={}, response=diag_resp)['verified'])
			diag_parent_turn = {'touched_files': [], 'issue_actions': [{'action': 'create', 'repo': 'dmitry-ai/antigravity-addons', 'number': 940, 'url': 'https://github.com/dmitry-ai/antigravity-addons/issues/940', 'state': 'open'}]}
			self.assertTrue(issue_lifecycle.code_and_issue_lifecycle_status(project, diag_parent_turn, turn_state={}, response=diag_resp + 'Tracked in dmitry-ai/antigravity-addons#940.\n')['verified'])
			url_p = 'https://github.com/dmitry-ai/antigravity-addons/' + 'issues/950'
			url_c1 = 'https://github.com/dmitry-ai/antigravity-addons/' + 'issues/951'
			url_c2 = 'https://github.com/dmitry-ai/antigravity-addons/' + 'issues/952'
			f_c1 = code_repo / 'c1.py'
			f_c2 = code_repo / 'c2.py'
			f_c1.write_text('# ' + url_c1 + '\na = 1\n', encoding='utf-8')
			subprocess.run(['git', 'add', 'c1.py'], cwd=code_repo, check=True, capture_output=True)
			# 2026-11-26 "Enforce pushed Git tags on issue-closing commits in lifecycle gates": https://github.com/dmitry-ai/harness/issues/263
			subprocess.run(['git', 'commit', '-m', url_c1], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			repo_tags.ensure_commit_tag(code_repo, push=False)
			f_c2.write_text('# ' + url_c2 + '\nb = 2\n', encoding='utf-8')
			subprocess.run(['git', 'add', 'c2.py'], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			subprocess.run(['git', 'commit', '-m', url_c2], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			repo_tags.ensure_commit_tag(code_repo, push=False)
			subprocess.run(['git', 'push', 'origin', 'main', '--tags'], cwd=code_repo, check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			(ev_dir / 'issue-950.json').write_text(json.dumps({'url': url_p, 'number': 950, 'state': 'OPEN', 'title': 'Parent problem issue', 'body': '## Problem\nRoot.\n'}), encoding='utf-8')
			(ev_dir / 'issue-951.json').write_text(json.dumps({'url': url_c1, 'number': 951, 'parent_number': 950, 'state': 'CLOSED', 'title': 'Child 1', 'body': 'Parent: #950\n\n## Scope\nA.\n'}), encoding='utf-8')
			(ev_dir / 'issue-952.json').write_text(json.dumps({'url': url_c2, 'number': 952, 'parent_number': 950, 'state': 'CLOSED', 'title': 'Child 2', 'body': 'Parent: #950\n\n## Scope\nB.\n'}), encoding='utf-8')
			open_parent_turn = {'touched_files': [str(f_c1), str(f_c2)], 'issue_actions': [{'action': 'close', 'repo': 'dmitry-ai/antigravity-addons', 'number': 951, 'url': url_c1, 'state': 'closed', 'parent_number': 950}, {'action': 'close', 'repo': 'dmitry-ai/antigravity-addons', 'number': 952, 'url': url_c2, 'state': 'closed', 'parent_number': 950}]}
			open_parent_res = issue_lifecycle.code_and_issue_lifecycle_status(project, open_parent_turn, turn_state={}, response='1. M-1 Done\n1. M-2 Done\n')
			self.assertFalse(open_parent_res['verified'])
			self.assertTrue(any(('remains open after all tracked child subtask issues are closed' in v for v in open_parent_res['violations'])), open_parent_res['violations'])
# 2026-11-13
# "Extract ResponseEvidenceAuditor class into response_grounding.py from response_source_and_kb_issues and helpers in completion.py":
# https://github.com/dmitry-ai/harness/issues/56
class ResponseEvidenceAuditorTests(unittest.TestCase):
	# 2026-11-13
	# "Unify quote normalization, MarkdownIt link/quote traversal, locale checks, numeric corpus tokenization, and Evidence loading across response_grounding.py, completion.py, source_grounding.py, claims.py, and review.py":
	# https://github.com/dmitry-ai/harness/issues/59
	# @used-by :mod:`unittest`
	def test_multi_segment_quote_and_thousand_grouped_numeric_tokens(self):
		from agent_tools.claims import source_numeric_tokens
		from agent_tools.response_grounding import ResponseEvidenceAuditor
		self.assertIn('12345', source_numeric_tokens('Processed 12,345 orders and 67 890 events.'))
		self.assertIn('67890', source_numeric_tokens('Processed 12,345 orders and 67 890 events.'))
		with tempfile.TemporaryDirectory() as temp:
			project = Path(temp) / 'proj'
			obs_dir = project / '\ua616/KB/Evidence/HTTP/obs-1'
			obs_dir.mkdir(parents=True, exist_ok=True)
			(project / '\ua616/project.json').write_text('{"id":"p1"}', encoding='utf-8')
			(project / '\ua616/KB/Module.md').write_text('Source: https://example.com/guide\n', encoding='utf-8')
			(obs_dir / 'observation.json').write_text(json.dumps({'url': 'https://example.com/guide', 'status': 200, 'content_type': 'text/html'}), encoding='utf-8')
			(obs_dir / 'extracted-1.json').write_text(json.dumps({'title': 'Example Guide', 'anchors': [], 'text': 'Exact documented platform behavior for checkout hooks and webhooks.', 'word_count': 9}), encoding='utf-8')
			good = 'See [guide](https://example.com/guide): \u00abExact documented platform behavior [...] checkout hooks and webhooks.\u00bb'
			bad = 'See [guide](https://example.com/guide): \u00abExact documented platform behavior [...] completely fabricated tail segment.\u00bb'
			self.assertEqual([], ResponseEvidenceAuditor(project, good, [{'text': 'Check'}]).validate())
			errs = ResponseEvidenceAuditor(project, bad, [{'text': 'Check'}]).validate()
			self.assertTrue(any(('Verbatim quote' in e for e in errs)), errs)
	# @used-by :mod:`unittest`
	def test_stage_isolation_extracts_refs_and_validates_observation_bundle(self):
		from agent_tools.response_grounding import ResponseEvidenceAuditor
		with tempfile.TemporaryDirectory() as temp:
			project = Path(temp) / 'proj'
			obs_dir = project / '\ua616/KB/Evidence/HTTP/obs-1'
			obs_dir.mkdir(parents=True, exist_ok=True)
			(project / '\ua616/project.json').write_text('{"id":"p1"}', encoding='utf-8')
			(project / '\ua616/KB/Module.md').write_text('Source: https://example.com/guide#sec-1\n', encoding='utf-8')
			(obs_dir / 'observation.json').write_text(json.dumps({'url': 'https://example.com/guide', 'status': 200, 'content_type': 'text/html'}), encoding='utf-8')
			(obs_dir / 'extracted-1.json').write_text(json.dumps({'title': 'Example Platform Guide', 'anchors': ['sec-1'], 'text': 'Exact documented platform behavior for checkout hooks.', 'word_count': 7}), encoding='utf-8')
			resp = 'See [Example Platform Guide](https://example.com/guide#sec-1): \u00abExact documented platform behavior for checkout hooks.\u00bb'
			auditor = ResponseEvidenceAuditor(project, resp, [{'text': 'Check checkout hooks'}])
			auditor._extract_markdown_refs()
			self.assertEqual([('Example Platform Guide', 'https://example.com/guide#sec-1')], auditor.authored_links)
			self.assertEqual([('https://example.com/guide#sec-1', 'Exact documented platform behavior for checkout hooks.')], auditor.attributed_quotes)
			auditor.authored_links.clear()
			auditor.authored_urls.clear()
			auditor.attributed_quotes.clear()
			self.assertEqual([], auditor.validate())
			bad_auditor = ResponseEvidenceAuditor(project, 'See [Example Platform Guide](https://example.com/guide#missing-anchor).', [{'text': 'Check checkout hooks'}])
			errs = bad_auditor.validate()
			self.assertTrue(any(('missing-anchor' in e for e in errs)), errs)
	# 2026-11-16
	# "Resolve HTML heading-wrapper/Markdown fragment scopes, structural anti-bot challenge classification, and unified DOM/intake source-check provenance":
	# https://github.com/dmitry-ai/harness/issues/81
	# @used-by :mod:`unittest`
	def test_m2_m3_m5_response_grounding_markdown_stale_extraction_and_canonical_upwork_job_urls(self):
		from agent_tools.response_grounding import ResponseEvidenceAuditor
		with tempfile.TemporaryDirectory() as temp:
			project = Path(temp) / 'proj'
			job_id = '~021989674775509080169'
			(project / '\ua616/KB/Evidence/HTTP/obs-md').mkdir(parents=True, exist_ok=True)
			(project / '\ua616/KB/Evidence/HTTP/obs-dom').mkdir(parents=True, exist_ok=True)
			(project / '\ua616/project.json').write_text(json.dumps({'initialized': True, 'job_id': job_id, 'url': f'https://www.upwork.com/jobs/{job_id}'}), encoding='utf-8')
			(project / '\ua616/KB/Module.md').write_text('Sources: https://example.com/consent-md#signals and https://www.upwork.com/freelancers/~01abcdef\n', encoding='utf-8')
			md_dir = project / '\ua616/KB/Evidence/HTTP/obs-md'
			(md_dir / 'observation.json').write_text(json.dumps({'url': 'https://example.com/consent-md', 'status': 200, 'content_type': 'text/markdown; charset=utf-8'}), encoding='utf-8')
			(md_dir / 'response.bin').write_bytes(b'---\ntitle: Consent Mode Reference\n---\n## Signals &#123;#signals&#125;\nGoogle tags inspect ad_storage and analytics_storage.\n')
			dom_dir = project / '\ua616/KB/Evidence/HTTP/obs-dom'
			(dom_dir / 'observation.json').write_text(json.dumps({'url': 'https://www.upwork.com/freelancers/~01abcdef', 'kind': 'dom', 'content_type': 'text/html'}), encoding='utf-8')
			(dom_dir / 'response.bin').write_bytes(b'<!DOCTYPE html><html><head><title>Daniel M. Profile</title></head><body><main id="hist"><h1>History</h1><p>Delivered GTM Server-Side container version 12.</p></main><script src="/cdn-cgi/challenge-platform/h/b/scripts/jsd/main.js"></script></body></html>')
			(dom_dir / 'extracted-html.json').write_text(json.dumps({'extractor_version': '0000000000000000', 'browser_check_required': True, 'title': 'Daniel M. Profile', 'anchors': ['hist'], 'text': 'History\nDelivered GTM Server-Side container version 12.', 'word_count': 8}), encoding='utf-8')
			good_resp = (
				f'Job [post](https://upwork.com/jobs/GTM-Audit_{job_id}), '
				'[Consent Mode Reference](https://example.com/consent-md#signals) (\u00abGoogle tags inspect ad_storage and analytics_storage.\u00bb), '
				'and [Daniel M. Profile](https://www.upwork.com/freelancers/~01abcdef#hist) (\u00abDelivered GTM Server-Side container version 12.\u00bb).'
			)
			self.assertEqual([], ResponseEvidenceAuditor(project, good_resp, [{'text': 'Audit'}]).validate())
			foreign_job = 'Foreign [job](https://www.upwork.com/jobs/~029999999999999999999).'
			foreign_errs = ResponseEvidenceAuditor(project, foreign_job, [{'text': 'Audit'}]).validate()
			self.assertTrue(any(('missing from \ua616/KB' in e or 'no saved observation' in e for e in foreign_errs)), foreign_errs)
			chal_dir = project / '\ua616/KB/Evidence/HTTP/obs-stale-chal'
			chal_dir.mkdir(parents=True, exist_ok=True)
			(project / '\ua616/KB/Module.md').write_text('Sources: https://example.com/consent-md#signals and https://www.upwork.com/freelancers/~01abcdef and https://example.com/gated\n', encoding='utf-8')
			(chal_dir / 'observation.json').write_text(json.dumps({'url': 'https://example.com/gated', 'kind': 'dom', 'content_type': 'text/html'}), encoding='utf-8')
			(chal_dir / 'response.bin').write_bytes(b'<!DOCTYPE html><html><head><title>Un instant...</title></head><body><p>V\xc3\xa9rification de la connexion.</p><script>window._cf_chl_opt={cvId:"3"};</script></body></html>')
			(chal_dir / 'extracted-html.json').write_text(json.dumps({'extractor_version': '0000000000000000', 'browser_check_required': False, 'title': 'Un instant...', 'anchors': [], 'text': 'Verification', 'word_count': 4}), encoding='utf-8')
			stale_chal_errs = ResponseEvidenceAuditor(project, 'Blocked [page](https://example.com/gated).', [{'text': 'Audit'}]).validate()
			self.assertTrue(any(('no valid saved observation' in e for e in stale_chal_errs)), stale_chal_errs)
# 2026-11-13
# "Unify cross-platform subagent BFS traversal, tool-call effect classifier, turn accumulator, and invoke_subagent parser in platforms/trace_common.py":
# https://github.com/dmitry-ai/harness/issues/64
class TraceCommonTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_iter_antigravity_subagents_and_kb_persistence_parity(self):
		from agent_tools.platforms import trace_common
		str_call = {'name': 'invoke_subagent', 'args': json.dumps({'TypeName': 'self', 'Model': 'inherit', 'Prompt': 'Review package'})}
		self.assertEqual([{'TypeName': 'self', 'Model': 'inherit', 'Prompt': 'Review package'}], trace_common.iter_antigravity_subagents(str_call))
		invalid_subs_call = {'name': 'invoke_subagent', 'args': {'TypeName': 'self', 'Subagents': '[broken'}}
		self.assertEqual([], trace_common.iter_antigravity_subagents(invalid_subs_call))
		acc = trace_common.init_turn_accumulator()
		trace_common.record_normalized_tool_effects(Path('.'), 1, 'exec_command', {'cmd': 'Get-Content \ua616/KB/Module.md'}, '{"cmd": "Get-Content \\ua616/KB/Module.md"}', acc, track_turn_steps=True)
		trace_common.record_normalized_tool_effects(Path('.'), 2, 'read_file', {'path': '\ua616/KB/Module.md'}, '{"path": "\\ua616/KB/Module.md"}', acc, track_turn_steps=True)
		self.assertEqual([], acc['kb_persistence_steps'])
		trace_common.record_normalized_tool_effects(Path('.'), 3, 'run_command', {'CommandLine': 'python harness.py collect-browser proj --url https://example.com'}, 'python harness.py collect-browser proj --url https://example.com', acc, track_turn_steps=True)
		trace_common.record_normalized_tool_effects(Path('.'), 4, 'apply_patch', {}, '*** Begin Patch\n*** Update File: \ua616/KB/Module.md\n*** End Patch', acc, track_turn_steps=True)
		self.assertEqual([3, 4], acc['kb_persistence_steps'])
# 2026-11-14
# "Decompose completion.py into declarative turn-hygiene gates, TurnJournalReconciler, and unified answer-groups/authorize flow across completion.py, workflow.py, journal.py, text_workflow.py, and antigravity.py":
# https://github.com/dmitry-ai/harness/issues/60
class TurnJournalReconcilerTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_compacted_status5_steps_single_pass_authorize_and_group_helpers(self):
		with tempfile.TemporaryDirectory() as temp:
			base = Path(temp)
			proj = base / 'proj'
			(proj / '\ua616/data').mkdir(parents=True, exist_ok=True)
			(proj / '\ua616/project.json').write_text('{"job_id":"~777"}', encoding='utf-8')
			backend = base / 'ag'
			cid = str(uuid.uuid4())
			(backend / 'conversations').mkdir(parents=True)
			(backend / 'brain' / cid / '.system_generated/logs').mkdir(parents=True)
			sum_db = backend / 'conversation_summaries.db'
			s_conn = sqlite3.connect(sum_db)
			s_conn.execute('CREATE TABLE conversation_summaries(conversation_id TEXT,parent_conversation_id TEXT,status TEXT,not_fully_idle INTEGER,killed INTEGER,last_user_input_step_index INTEGER,workspace_uris TEXT,project_id TEXT)')
			s_conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?)', (cid, '', 'CASCADE_RUN_STATUS_IDLE', 0, 0, 0, json.dumps([proj.resolve().as_uri()]), ''))
			s_conn.commit()
			s_conn.close()
			conv_db = backend / 'conversations' / f'{cid}.db'
			c_conn = sqlite3.connect(conv_db)
			c_conn.execute('CREATE TABLE steps(idx INTEGER,step_type INTEGER,status INTEGER,step_format INTEGER,step_payload BLOB)')
			c_conn.execute('INSERT INTO steps VALUES(0,14,5,0,?)', (wire(19, wire(2, b'Compacted user request')),))
			c_conn.execute('INSERT INTO steps VALUES(1,15,5,0,NULL)')
			c_conn.commit()
			c_conn.close()
			log_path = backend / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
			log_path.write_text('\n'.join((json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'Compacted user request'}), json.dumps({'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': 'Final answer for compacted request.'}))) + '\n', encoding='utf-8')
			scanned = antigravity.native_answers(proj, cid, backend=backend)
			self.assertEqual(1, len(scanned['turns']))
			self.assertTrue(scanned['turns'][0]['completed'])
			reconciled = completion.TurnJournalReconciler(proj, cid, platform='antigravity', backend=backend).run()
			self.assertTrue(reconciled['valid'])
			self.assertEqual([1], reconciled['turns'][0]['journal_steps'])
			j_dir = journal.resolve_journal_dir(proj)
			idx = journal.completed_request_group_index(j_dir)
			self.assertIn(f'{cid}-0', idx)
			assert_journal_response_body(self, journal.matching_group_response(j_dir, [f'{cid}-0'], 'Final answer for compacted request.'), 'Final answer for compacted request.')
# 2026-11-03
# "Replace persistent journal daemon with foreground-only idempotent reconciliation":
# https://github.com/dmitry-ai/harness/issues/41
class WatcherLifecycleTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_equal_byte_replacement_does_not_create_temporary_files_or_touch_mtime(self):
		with tempfile.TemporaryDirectory() as temp:
			path = Path(temp) / 'unchanged.json'
			path.write_bytes(b'{"domain":"same"}')
			before = path.stat().st_mtime_ns
			with patch.object(storage.tempfile, 'mkstemp', side_effect=AssertionError('No file allocation for equal bytes')):
				storage.replace_bytes(path, b'{"domain":"same"}')
			self.assertEqual(path.stat().st_mtime_ns, before)
			self.assertEqual(path.read_bytes(), b'{"domain":"same"}')
	# 2026-11-20
	# "Remove retired journal-watch subsystem and prune delivered checkpoint recovery directories":
	# https://github.com/dmitry-ai/harness/issues/105
	# @used-by :mod:`unittest`
	def test_retired_journal_watch_commands_are_removed(self):
		self.assertNotIn('journal-watch', completion.COMMANDS)
		self.assertNotIn('journal-unwatch', completion.COMMANDS)
# 2026-11-19
# "Integrate declarative Antigravity addons health and sanctioning into Harness":
# https://github.com/dmitry-ai/harness/issues/92
class AntigravityAddonsIntegrationTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_sanctioned_addon_roots_and_cdp_bypass_gate(self):
		import tempfile
		from unittest.mock import patch
		import check_rules_and_server_gate as gate
		from agent_tools import runtime, shell_audit
		with tempfile.TemporaryDirectory() as tmp:
			t = Path(tmp).resolve()
			addons_code = t / 'Addons/code'
			other_code = t / 'Other/code'
			addons_code.mkdir(parents=True)
			other_code.mkdir(parents=True)
			cfg = {
				'platforms': {
					'antigravity': {
						'enabled': True,
						'browser': {'cdp_port': 9222},
						'addons': {'code_dir': str(addons_code)},
					}
				},
				'text': {
					'browser': {
						'sessions': {
							'chrome_primary': {
								'endpoint': 'http://127.0.0.1:9222',
								'devtools_active_port': 'C:/ChromeU/DevToolsActivePort',
								'profile': {'path': 'C:/ChromeU/Default'},
							}
						}
					}
				},
			}
			self.assertEqual(runtime.sanctioned_addon_code_roots(cfg), [addons_code])
			inspector = shell_audit.ShellCommandInspector()
			self.assertEqual(inspector.prohibited_cdp_bypass_commands(f'node "{addons_code}/Upgrade/upgrade.js" --check', config=cfg), [])
			self.assertEqual(inspector.prohibited_cdp_bypass_commands(f'node "{addons_code}/Upgrade/profile-endpoints.js" DevToolsActivePort', config=cfg), [])
			self.assertTrue(inspector.prohibited_cdp_bypass_commands(f'node -e "console.log(\'DevToolsActivePort\')" "{addons_code}/Upgrade/upgrade.js"', config=cfg))
			self.assertTrue(inspector.prohibited_cdp_bypass_commands(f'node "{other_code}/foo.js" DevToolsActivePort', config=cfg))
			self.assertTrue(inspector.prohibited_cdp_bypass_commands('curl http://127.0.0.1:9222/json/list', config=cfg))
			with patch('agent_tools.runtime.settings', return_value=cfg):
				self.assertIsNone(gate.check_cdp_bypass_gate('write_file', {'Path': str(addons_code / 'Upgrade/test.js'), 'Content': 'DevToolsActivePort'}))
				self.assertIsNotNone(gate.check_cdp_bypass_gate('write_file', {'Path': str(other_code / 'bad.js'), 'Content': 'http://127.0.0.1:9222/devtools/page/1'}))
				self.assertIsNotNone(gate.check_cdp_bypass_gate('read_file', {'Path': 'C:/ChromeU/DevToolsActivePort'}))
				self.assertIsNone(gate.check_cdp_bypass_gate('run_command', {'CommandLine': f'node "{addons_code}/Upgrade/runtime-health.js"'}))
				self.assertIsNotNone(gate.check_cdp_bypass_gate('run_command', {'CommandLine': 'curl http://127.0.0.1:9222/json/version'}))
	# 2026-11-19
	# "Remove Antigravity addons runtime health probing from Harness":
	# https://github.com/dmitry-ai/harness/issues/93
	# @used-by :mod:`unittest`
	def test_doctor_and_turn_begin_exclude_addons_health(self):
		import importlib.util
		import json
		import tempfile
		from unittest.mock import patch
		from agent_tools import upwork_project as up
		self.assertIsNone(importlib.util.find_spec('agent_tools.addons_health'))
		with tempfile.TemporaryDirectory() as tmp:
			t = Path(tmp).resolve()
			primary = t / 'harness/code'
			(primary / 'rules').mkdir(parents=True)
			(primary / 'skills/upwork-init').mkdir(parents=True)
			(primary / 'agents').mkdir(parents=True)
			(primary / 'rules/00-scope.md').write_text('---\ntrigger: always_on\n---\n# Scope\nUse canonical sources.  \n', encoding='utf-8')
			(primary / 'skills/upwork-init/SKILL.md').write_text('---\nname: upwork-init\ndescription: Init workflow.\n---\nBody.\n', encoding='utf-8')
			ag_home = t / 'ag/A0'
			(ag_home / '.gemini/config/projects').mkdir(parents=True)
			(ag_home / '.gemini/antigravity').mkdir(parents=True)
			udd = t / 'udd/A0'
			udd.mkdir(parents=True)
			addons_dir = t / 'addons'
			addons_dir.mkdir(parents=True)
			doc_cfg = {
				'version': 2,
				'workspace_root': str(t / 'ws'),
				'daily_root': 'proposals/daily',
				'platforms': {
					'antigravity': {
						'enabled': True,
						'folders_json': str(t / 'folders.json'),
						'addons': {'code_dir': str(addons_dir)},
						'instances': {'A0': {'enabled': True, 'primary': True, 'home': str(ag_home), 'user_data_dir': str(udd)}},
					}
				},
			}
			(primary / 'runtime.json').write_text(json.dumps(doc_cfg), encoding='utf-8')
			(t / 'folders.json').write_text('{"folders":[],"projectFolderMap":{}}', encoding='utf-8')
			with patch('agent_tools.runtime.settings', return_value=doc_cfg), patch('agent_tools.upwork_project.platform_settings', return_value=doc_cfg['platforms']['antigravity']):
				doc = up.doctor(primary=primary)
			self.assertNotIn('addons_health', doc)
			self.assertEqual(doc['valid'], doc['global_customizations']['valid'])
			proj = t / 'proj'
			(proj / '_/ꙮ/req').mkdir(parents=True)
			(proj / '_/ꙮ/res').mkdir(parents=True)
			(proj / '_/ꙮ/README.md').write_text('# Journal\n', encoding='utf-8')
			req = {'id': 'r-1', 'text': 'Check state', 'native_step': 1}
			open_turn = {'turn_id': 't-open', 'start_step': 1, 'owned': True, 'aborted': False, 'completed': False, 'requests': [req]}
			open_native = {'platform': 'antigravity', 'native_backend': str(t / 'backend'), 'conversation_id': str(uuid.uuid4()), 'primary': True, 'active_turn_id': 't-open', 'turns': [open_turn], 'source_file': 'trace.jsonl'}
			legacy_health = {'status': 'ready', 'health': {'windows': [{'collapsed': ['project:1']}]}}
			with patch.object(completion, '_native', return_value=open_native):
				begun_fresh = completion.begin(proj, open_native['conversation_id'], platform='antigravity')
				self.assertNotIn('addons_health', begun_fresh)
				open_path = proj / begun_fresh['state']
				saved_open = json.loads(open_path.read_text(encoding='utf-8'))
				self.assertNotIn('addons_health', saved_open)
				saved_open['addons_health'] = legacy_health
				open_path.write_text(json.dumps(saved_open), encoding='utf-8')
				begun = completion.begin(proj, open_native['conversation_id'], platform='antigravity')
			self.assertNotIn('addons_health', begun)
			self.assertNotIn('addons_health', json.loads(open_path.read_text(encoding='utf-8')))
			del_turn = {'turn_id': 't-del', 'start_step': 2, 'owned': True, 'aborted': False, 'completed': True, 'requests': [req]}
			del_native = {**open_native, 'active_turn_id': 't-del', 'turns': [del_turn]}
			del_key = completion._key(del_native, del_turn)
			del_state = {**saved_open, 'key': del_key, 'native_turn_id': 't-del', 'status': 'delivered', 'addons_health': legacy_health}
			(open_path.parent / (del_key + '.json')).write_text(json.dumps(del_state), encoding='utf-8')
			_, kept = completion._state(proj, del_native, del_turn)
			self.assertEqual(kept['addons_health'], legacy_health)
	# @used-by :mod:`unittest`
	def test_multi_subtask_decomposition_aggregates_across_repositories(self):
		import json
		import tempfile
		from agent_tools.issue_lifecycle import _check_multi_subtask_decomposition
		with tempfile.TemporaryDirectory() as tmp:
			t = Path(tmp).resolve()
			root = t / 'proj'
			repo_a = t / 'repo_a/code'
			repo_b = t / 'repo_b/code'
			for r, slug in ((repo_a, 'dmitry-ai/harness'), (repo_b, 'dmitry-ai/antigravity-addons')):
				(r / '.git').mkdir(parents=True)
				(r / '.git/config').write_text(f'[remote "origin"]\n\turl = https://github.com/{slug}.git\n', encoding='utf-8')
			ev = root / '_/ꘖ/KB/Evidence/GitHub'
			for slug, num in (('dmitry-ai/harness', 91), ('dmitry-ai/antigravity-addons', 51)):
				p = ev / slug.replace('/', '__') / f'issue-{num}.json'
				p.parent.mkdir(parents=True, exist_ok=True)
				p.write_text(json.dumps({'issue': {'number': num, 'state': 'closed'}}), encoding='utf-8')
			turn_issues = {
				'https://github.com/dmitry-ai/harness/issues/92': {'url': 'https://github.com/dmitry-ai/harness/issues/92', 'repo': 'dmitry-ai/harness', 'number': 92, 'state': 'closed', 'parent_number': 91, 'last_action': 'close', 'actions': ['create', 'close']},
				'https://github.com/dmitry-ai/antigravity-addons/issues/52': {'url': 'https://github.com/dmitry-ai/antigravity-addons/issues/52', 'repo': 'dmitry-ai/antigravity-addons', 'number': 52, 'state': 'closed', 'parent_number': 51, 'last_action': 'close', 'actions': ['create', 'close']},
				'https://github.com/dmitry-ai/antigravity-addons/issues/53': {'url': 'https://github.com/dmitry-ai/antigravity-addons/issues/53', 'repo': 'dmitry-ai/antigravity-addons', 'number': 53, 'state': 'closed', 'parent_number': 51, 'last_action': 'close', 'actions': ['create', 'close']},
				'https://github.com/dmitry-ai/antigravity-addons/issues/54': {'url': 'https://github.com/dmitry-ai/antigravity-addons/issues/54', 'repo': 'dmitry-ai/antigravity-addons', 'number': 54, 'state': 'closed', 'parent_number': 51, 'last_action': 'close', 'actions': ['create', 'close']},
			}
			response = '1. `M-1` ...\n2. `M-2` ...\n3. `M-3` ...\n4. `M-4` ...\n'
			repo_touched = {repo_a: {'a.py'}, repo_b: {'b.js'}}
			committed = {repo_a: {'https://github.com/dmitry-ai/harness/issues/92'}, repo_b: {'https://github.com/dmitry-ai/antigravity-addons/issues/52', 'https://github.com/dmitry-ai/antigravity-addons/issues/53', 'https://github.com/dmitry-ai/antigravity-addons/issues/54'}}
			req = {repo_a: set(committed[repo_a]), repo_b: set(committed[repo_b])}
			violations_ok = []
			_check_multi_subtask_decomposition(root, response, repo_touched, committed, turn_issues, req, [repo_a, repo_b], violations_ok)
			self.assertEqual(violations_ok, [])
			violations_missing = []
			committed_short = {repo_a: set(), repo_b: set(committed[repo_b])}
			_check_multi_subtask_decomposition(root, response, repo_touched, committed_short, turn_issues, req, [repo_a, repo_b], violations_missing)
			self.assertEqual(len(violations_missing), 2)
	# 2026-11-21
	# "Add idempotent Antigravity PreInvocation turn-begin hook and dry-run flag":
	# https://github.com/dmitry-ai/harness/issues/116
	# @used-by :mod:`unittest`
	def test_pre_invocation_hook_idempotent_turn_begin_child_skip_terminate_and_dry_run(self):
		from contextlib import closing
		import os
		import subprocess
		import check_pre_invocation
		with tempfile.TemporaryDirectory() as tmp:
			t = Path(tmp).resolve()
			proj_a = t / 'proj_a'
			proj_b = t / 'proj_b'
			for p in (proj_a, proj_b):
				(p / '\ua66e/1 - Analysis/req').mkdir(parents=True)
				(p / '\ua66e/1 - Analysis/res').mkdir(parents=True)
			ag_home = t / 'ag_home'
			backend = ag_home / '.gemini/antigravity'
			(ag_home / '.gemini/config/projects').mkdir(parents=True)
			(backend / 'conversations').mkdir(parents=True)
			primary_cid = str(uuid.uuid4())
			child_cid = str(uuid.uuid4())
			t_log = backend / 'brain' / primary_cid / '.system_generated/logs/transcript_full.jsonl'
			t_log.parent.mkdir(parents=True)
			t_log.write_text(json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'Inspect tracked project.'}) + '\n', encoding='utf-8')
			with closing(sqlite3.connect(backend / 'conversation_summaries.db')) as conn:
				conn.execute('CREATE TABLE conversation_summaries(conversation_id TEXT, parent_conversation_id TEXT, workspace_uris TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_user_input_step_index INTEGER, agent_name TEXT)')
				conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?)', (primary_cid, '', json.dumps([proj_a.as_uri()]), 'CASCADE_RUN_STATUS_RUNNING', 1, 0, 0, 'primary'))
				conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?)', (child_cid, primary_cid, json.dumps([proj_a.as_uri()]), 'CASCADE_RUN_STATUS_RUNNING', 1, 0, 0, 'self'))
				conn.commit()
			with closing(sqlite3.connect(backend / 'conversations' / f'{primary_cid}.db')) as conn:
				conn.execute('CREATE TABLE steps(idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
				conn.execute('INSERT INTO steps VALUES(0, 14, 3, 0, ?)', (wire(19, wire(2, b'Inspect tracked project.')),))
				conn.commit()
			before_dry = {p.relative_to(proj_a).as_posix(): p.read_bytes() for p in proj_a.rglob('*') if p.is_file()}
			before_dirs = sorted((p.relative_to(proj_a).as_posix() for p in proj_a.rglob('*') if p.is_dir()))
			dry_res = completion.begin(proj_a, primary_cid, platform='antigravity', backend=backend, dry_run=True)
			self.assertTrue(dry_res['dry_run'])
			self.assertEqual(dry_res['role'], 'primary')
			self.assertFalse((proj_a / '\ua616/data/turns').exists())
			self.assertEqual({p.relative_to(proj_a).as_posix(): p.read_bytes() for p in proj_a.rglob('*') if p.is_file()}, before_dry)
			self.assertEqual(sorted((p.relative_to(proj_a).as_posix() for p in proj_a.rglob('*') if p.is_dir())), before_dirs)
			sub_env = {**os.environ, 'USERPROFILE': str(ag_home), 'APPDATA': str(t / 'sandbox_roaming')}
			cli_dry = subprocess.run([sys.executable, str(SCRIPTS / 'harness.py'), 'turn-begin', str(proj_a), '--conversation', primary_cid, '--platform', 'antigravity', '--dry-run'], env=sub_env, capture_output=True, text=True, encoding='utf-8', check=False)
			self.assertEqual(cli_dry.returncode, 0, cli_dry.stderr or cli_dry.stdout)
			self.assertTrue(json.loads(cli_dry.stdout)['dry_run'])
			self.assertFalse((proj_a / '\ua616/data/turns').exists())
			child_out = check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': child_cid, 'cwd': str(proj_a), 'transcriptPath': str(t_log)}, backend_override=backend)
			self.assertEqual(child_out, {})
			self.assertFalse((proj_a / '\ua616/data/turns').exists())
			bad_out = check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': primary_cid, 'cwd': str(proj_b), 'transcriptPath': str(t_log)}, backend_override=backend)
			self.assertEqual(bad_out.get('terminationBehavior'), 'terminate', bad_out)
			self.assertTrue(any(('errorMessage' in step for step in bad_out.get('injectSteps') or [])))
			self.assertFalse((proj_b / '\ua616/data/turns').exists())
			first_out = check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': primary_cid, 'cwd': str(proj_a), 'transcriptPath': str(t_log), 'invocationNum': 0, 'initialNumSteps': 1}, backend_override=backend)
			self.assertIn('injectSteps', first_out)
			injected_msg = first_out['injectSteps'][0]['systemMessage']['systemMessage']
			self.assertIn(dry_res['turn_key'], injected_msg)
			self.assertTrue((proj_a / dry_res['state']).is_file())
			with patch('agent_tools.completion.begin', side_effect=AssertionError('Second PreInvocation of same turn must fast-exit without calling completion.begin')):
				second_out = check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': primary_cid, 'cwd': str(proj_a), 'transcriptPath': str(t_log), 'invocationNum': 1, 'initialNumSteps': 4}, backend_override=backend)
			self.assertEqual(second_out, {})
			unflushed_cid = str(uuid.uuid4())
			unflushed_log = backend / 'brain' / unflushed_cid / '.system_generated/logs/transcript_full.jsonl'
			proj_c = t / 'proj_c'
			(proj_c / '\ua66e/\u227b').mkdir(parents=True)
			(proj_c / '\ua66e/\u227a').mkdir(parents=True)
			with closing(sqlite3.connect(backend / 'conversation_summaries.db')) as conn:
				conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?)', (unflushed_cid, '', json.dumps([proj_c.as_uri()]), 'CASCADE_RUN_STATUS_RUNNING', 1, 0, 0, 'primary'))
				conn.commit()
			with closing(sqlite3.connect(backend / 'conversations' / f'{unflushed_cid}.db')) as conn:
				conn.execute('CREATE TABLE steps(idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
				conn.execute('INSERT INTO steps VALUES(0, 14, 3, 0, ?)', (wire(19, wire(2, b'Unflushed first user step.')),))
				conn.commit()
			self.assertFalse(unflushed_log.exists())
			bad_unflushed = check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': unflushed_cid, 'cwd': str(proj_b), 'transcriptPath': str(unflushed_log), 'invocationNum': 0, 'initialNumSteps': 1}, backend_override=backend)
			self.assertEqual(bad_unflushed.get('terminationBehavior'), 'terminate', bad_unflushed)
			self.assertFalse(unflushed_log.exists())
			ok_unflushed = check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': unflushed_cid, 'cwd': str(proj_c), 'transcriptPath': str(unflushed_log), 'invocationNum': 0, 'initialNumSteps': 1}, backend_override=backend)
			self.assertIn('injectSteps', ok_unflushed)
			self.assertFalse(unflushed_log.exists())
			self.assertTrue(any((proj_c / '\ua616/data/turns').glob('*.json')))
	# 2026-11-21
	# "Add read-only answer-check pre-flight validation command to harness CLI":
	# https://github.com/dmitry-ai/harness/issues/117
	# @used-by :mod:`unittest`
	def test_answer_check_detects_link5_doc4_verify1_and_exec5_without_disk_side_effects(self):
		from contextlib import closing
		import os
		import subprocess
		with tempfile.TemporaryDirectory() as tmp:
			t = Path(tmp).resolve()
			proj = t / 'proj_check'
			code_repo = proj / '\u2c0f/\u227b/\u2655/\u26ef'
			(proj / '\U0001f56e').mkdir(parents=True)
			(proj / '\ua66e/\u227b').mkdir(parents=True)
			(proj / '\ua66e/\u227a').mkdir(parents=True)
			(proj / '\ua616/KB/Evidence').mkdir(parents=True)
			subprocess.run(['git', 'init', str(code_repo)], capture_output=True, check=True)
			subprocess.run(['git', '-C', str(code_repo), 'config', 'user.email', 'test@example.com'], capture_output=True, check=True)
			subprocess.run(['git', '-C', str(code_repo), 'config', 'user.name', 'Test'], capture_output=True, check=True)
			subprocess.run(['git', '-C', str(code_repo), 'remote', 'add', 'origin', 'https://github.com/dmitry-ai/harness.git'], capture_output=True, check=True)
			mod_py = code_repo / 'mod.py'
			mod_py.write_text('# https://github.com/dmitry-ai/harness/issues/1\nx = 1\n', encoding='utf-8')
			subprocess.run(['git', '-C', str(code_repo), 'add', 'mod.py'], capture_output=True, check=True)
			subprocess.run(['git', '-C', str(code_repo), 'commit', '-m', 'https://github.com/dmitry-ai/harness/issues/1'], capture_output=True, check=True)
			doc_file = proj / '\ua616/KB/Note.md'
			doc_file.write_text('# Section One\nVerified note with count `7`.  \n', encoding='utf-8')
			mod_py.write_text('x = 2\n', encoding='utf-8')
			ag_home = t / 'ag_home'
			backend = ag_home / '.gemini/antigravity'
			(ag_home / '.gemini/config/projects').mkdir(parents=True)
			(backend / 'conversations').mkdir(parents=True)
			primary_cid = str(uuid.uuid4())
			child_cid = str(uuid.uuid4())
			t_log = backend / 'brain' / primary_cid / '.system_generated/logs/transcript_full.jsonl'
			t_log.parent.mkdir(parents=True)
			t_rows = [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Audit the workspace.'},
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(mod_py)}}]},
			]
			t_log.write_text(''.join((json.dumps(r) + '\n' for r in t_rows)), encoding='utf-8')
			child_log = backend / 'brain' / child_cid / '.system_generated/logs/transcript_full.jsonl'
			child_log.parent.mkdir(parents=True)
			child_log.write_text(json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'Child worker task.'}) + '\n', encoding='utf-8')
			with closing(sqlite3.connect(backend / 'conversation_summaries.db')) as conn:
				conn.execute('CREATE TABLE conversation_summaries(conversation_id TEXT, parent_conversation_id TEXT, workspace_uris TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_user_input_step_index INTEGER, agent_name TEXT)')
				conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?)', (primary_cid, '', json.dumps([proj.as_uri()]), 'CASCADE_RUN_STATUS_RUNNING', 1, 0, 0, 'primary'))
				conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?)', (child_cid, primary_cid, '[]', 'CASCADE_RUN_STATUS_RUNNING', 1, 0, 0, 'self'))
				conn.commit()
			for cid_item, msg_b in ((primary_cid, b'Audit the workspace.'), (child_cid, b'Child worker task.')):
				with closing(sqlite3.connect(backend / 'conversations' / f'{cid_item}.db')) as conn:
					conn.execute('CREATE TABLE steps(idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
					conn.execute('INSERT INTO steps VALUES(0, 14, 3, 0, ?)', (wire(19, wire(2, msg_b)),))
					conn.commit()
			bad_cand = t / 'bad_candidate.md'
			bad_cand.write_text(
				'First sentence here. Second sentence on same physical line.  \n'
				'Encoded link [Note](%EA%98%96/KB/Note.md#missing-anchor) and [Code](<Ⰿ/≻/♕/⛯/mod.py#L99>) and [External](https://docs.example.com/guide).  \n',
				encoding='utf-8',
			)
			before_files = {p.relative_to(proj).as_posix(): p.read_bytes() for p in proj.rglob('*') if p.is_file() and '.git/' not in p.as_posix()}
			before_dirs = sorted((p.relative_to(proj).as_posix() for p in proj.rglob('*') if p.is_dir() and '.git' not in p.parts))
			sub_env = {**os.environ, 'USERPROFILE': str(ag_home), 'APPDATA': str(t / 'sandbox_roaming')}
			bad_proc = subprocess.run([sys.executable, str(SCRIPTS / 'harness.py'), 'answer-check', str(proj), '--response-file', str(bad_cand), '--conversation', primary_cid, '--platform', 'antigravity'], env=sub_env, capture_output=True, text=True, encoding='utf-8', check=False)
			self.assertEqual(bad_proc.returncode, 2, bad_proc.stderr or bad_proc.stdout)
			bad_json = json.loads(bad_proc.stdout)
			self.assertFalse(bad_json['valid'])
			self.assertTrue(bad_json['read_only'])
			self.assertFalse(bad_json['checks']['doc4'])
			self.assertFalse(bad_json['checks']['links'])
			self.assertFalse(bad_json['checks']['source_grounding'])
			self.assertFalse(bad_json['checks']['code_lifecycle'])
			joined_msgs = '\n'.join((it['message'] for it in bad_json['issues']))
			self.assertIn('DOC-4', joined_msgs)
			self.assertIn('LINK-5', joined_msgs)
			self.assertIn('LINK-4', joined_msgs)
			self.assertIn('VERIFY-1', joined_msgs)
			self.assertIn('EXEC-5', joined_msgs)
			self.assertFalse((proj / '\ua616/data/turns').exists())
			self.assertFalse((proj / '\ua616/data/grounding-cache.json').exists())
			self.assertEqual({p.relative_to(proj).as_posix(): p.read_bytes() for p in proj.rglob('*') if p.is_file() and '.git/' not in p.as_posix()}, before_files)
			self.assertEqual(sorted((p.relative_to(proj).as_posix() for p in proj.rglob('*') if p.is_dir() and '.git' not in p.parts)), before_dirs)
			subprocess.run(['git', '-C', str(code_repo), 'checkout', '--', 'mod.py'], capture_output=True, check=True)
			good_cand = t / 'good_candidate.md'
			good_cand.write_text('Verified count is `7` in [Note.md](\ua616/KB/Note.md#section-one) and [mod.py](<\u2c0f/\u227b/\u2655/\u26ef/mod.py#L1-L2>).  \n', encoding='utf-8')
			child_res = completion.check_answer(proj, good_cand.read_text(encoding='utf-8'), child_cid, response_path=good_cand, platform='antigravity', backend=backend)
			self.assertTrue(child_res['valid'], child_res)
			self.assertEqual(child_res['role'], 'child')
			good_proc = subprocess.run([sys.executable, str(SCRIPTS / 'harness.py'), 'answer-check', str(proj), '--response-file', str(good_cand), '--conversation', child_cid, '--platform', 'antigravity'], env=sub_env, capture_output=True, text=True, encoding='utf-8', check=False)
			self.assertEqual(good_proc.returncode, 0, good_proc.stderr or good_proc.stdout)
			self.assertTrue(json.loads(good_proc.stdout)['valid'])
			self.assertFalse((proj / '\ua616/data/turns').exists())
			self.assertFalse((proj / '\ua616/data/grounding-cache.json').exists())
			real_child_cid = str(uuid.uuid4())
			real_child_log = backend / 'brain' / real_child_cid / '.system_generated/logs/transcript_full.jsonl'
			real_child_log.parent.mkdir(parents=True)
			real_child_log.write_text(
				json.dumps({'step_index': 0, 'type': 'SYSTEM_MESSAGE', 'content': 'Subagent task without step_type=14.'}) + '\n'
				+ json.dumps({'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'git status'}}]}) + '\n',
				encoding='utf-8',
			)
			with closing(sqlite3.connect(backend / 'conversation_summaries.db')) as conn:
				conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?)', (real_child_cid, primary_cid, json.dumps([proj.as_uri()]), 'CASCADE_RUN_STATUS_RUNNING', 1, 0, -1, 'self'))
				conn.commit()
			with closing(sqlite3.connect(backend / 'conversations' / f'{real_child_cid}.db')) as conn:
				conn.execute('CREATE TABLE steps(idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
				conn.execute('INSERT INTO steps VALUES(0, 101, 3, 0, ?)', (b'',))
				conn.commit()
			bad_child_res = completion.check_answer(proj, good_cand.read_text(encoding='utf-8'), real_child_cid, response_path=good_cand, platform='antigravity', backend=backend)
			self.assertFalse(bad_child_res['valid'])
			self.assertEqual(bad_child_res['role'], 'child')
			self.assertFalse(bad_child_res['checks']['exec5'])
			scratch_nested = proj / '\ua616/data/scratch/nested/draft.md'
			scratch_nested.parent.mkdir(parents=True)
			scratch_nested.write_text('Scratch-relative [Note.md](../../../KB/Note.md#section-one).  \n', encoding='utf-8')
			scratch_bad = completion.check_answer(proj, scratch_nested.read_text(encoding='utf-8'), child_cid, response_path=scratch_nested, platform='antigravity', backend=backend)
			self.assertFalse(scratch_bad['valid'])
			self.assertFalse(scratch_bad['checks']['links'])
			scratch_nested.write_text('Root-relative [Note.md](\ua616/KB/Note.md#section-one).  \n', encoding='utf-8')
			scratch_ok = completion.check_answer(proj, scratch_nested.read_text(encoding='utf-8'), child_cid, response_path=scratch_nested, platform='antigravity', backend=backend)
			self.assertTrue(scratch_ok['valid'], scratch_ok)
	# 2026-11-21
	# "Offload bulky compaction arrays to recovery index and add recover-checkpoint dry-run mode":
	# https://github.com/dmitry-ai/harness/issues/119
	# @used-by :mod:`unittest`
	def test_compaction_index_offload_stdout_bounds_delivery_cleanup_and_dry_run_non_bypass(self):
		from contextlib import closing
		import hashlib
		import os
		import subprocess
		with tempfile.TemporaryDirectory() as tmp:
			t = Path(tmp).resolve()
			proj = t / 'proj_compact'
			(proj / '\U0001f56e').mkdir(parents=True)
			(proj / '\ua66e/\u227b').mkdir(parents=True)
			(proj / '\ua66e/\u227a').mkdir(parents=True)
			(proj / '\ua616/KB/Evidence').mkdir(parents=True)
			(proj / 'source').mkdir(parents=True)
			brief = proj / 'source/brief.md'
			brief_bytes = b'# Brief\nExact metric 9182 in primary brief.  \nLine three.\n'
			brief.write_bytes(brief_bytes)
			read_files = [brief]
			for idx in range(1, 25):
				fp = proj / '\ua616/KB/Evidence' / f'ev-{idx:02d}.json'
				fp.write_text(json.dumps({'idx': idx, 'payload': 'x' * 200}), encoding='utf-8')
				read_files.append(fp)
			ag_home = t / 'ag_home'
			backend = ag_home / '.gemini/antigravity'
			(ag_home / '.gemini/config/projects').mkdir(parents=True)
			(backend / 'conversations').mkdir(parents=True)
			cid = str(uuid.uuid4())
			rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Summarize primary brief.'}]
			step_no = 1
			for idx in range(30):
				rf = read_files[idx % len(read_files)]
				rows.append({'step_index': step_no, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': f'c-{idx}', 'name': 'read_file', 'args': {'Path': str(rf)}}]})
				rows.append({'step_index': step_no + 1, 'type': 'GENERIC', 'content': f'Step {idx} output: ' + ('Z' * 1500)})
				step_no += 2
			cp_step = step_no
			rows.append({'step_index': cp_step, 'type': 'CHECKPOINT', 'content': 'Summary after 30 tool steps'})
			t_log = backend / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
			t_log.parent.mkdir(parents=True)
			t_log.write_text(''.join((json.dumps(r) + '\n' for r in rows)), encoding='utf-8')
			with closing(sqlite3.connect(backend / 'conversation_summaries.db')) as conn:
				conn.execute('CREATE TABLE conversation_summaries(conversation_id TEXT, parent_conversation_id TEXT, workspace_uris TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_user_input_step_index INTEGER, agent_name TEXT)')
				conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?)', (cid, '', json.dumps([proj.as_uri()]), 'CASCADE_RUN_STATUS_RUNNING', 1, 0, 0, 'primary'))
				conn.commit()
			with closing(sqlite3.connect(backend / 'conversations' / f'{cid}.db')) as conn:
				conn.execute('CREATE TABLE steps(idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
				conn.execute('INSERT INTO steps VALUES(0, 14, 3, 0, ?)', (wire(19, wire(2, b'Summarize primary brief.')),))
				conn.commit()
			sub_env = {**os.environ, 'USERPROFILE': str(ag_home), 'APPDATA': str(t / 'sandbox_roaming')}
			dry_proc = subprocess.run([sys.executable, str(SCRIPTS / 'harness.py'), 'recover-checkpoint', str(proj), '--conversation', cid, '--platform', 'antigravity', '--dry-run'], env=sub_env, capture_output=True, text=True, encoding='utf-8', check=False)
			self.assertEqual(dry_proc.returncode, 0, dry_proc.stderr or dry_proc.stdout)
			self.assertLess(len(dry_proc.stdout), 12000)
			dry_json = json.loads(dry_proc.stdout)
			self.assertTrue(dry_json['dry_run'])
			self.assertEqual(dry_json['file_index_count'], 25)
			self.assertEqual(dry_json['pre_checkpoint_record_count'], 30)
			brief_entry = next((it for it in dry_json['file_index'] if it['path'].endswith('source/brief.md')))
			self.assertEqual(brief_entry['sha256'], hashlib.sha256(brief_bytes).hexdigest())
			self.assertEqual(brief_entry['bytes'], len(brief_bytes))
			self.assertEqual(brief_entry['lines'], 3)
			self.assertTrue(brief_entry['evicted_unreread'])
			self.assertTrue(brief_entry['reread_required_if_cited'])
			self.assertIsNone(dry_json['compaction_check']['index_file'])
			self.assertFalse((proj / '\ua616/data/turns').exists())
			rows.append({'step_index': cp_step + 1, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'c-dry', 'name': 'run_command', 'args': {'CommandLine': f'python harness.py recover-checkpoint "{proj}" --conversation {cid} --dry-run'}}]})
			t_log.write_text(''.join((json.dumps(r) + '\n' for r in rows)), encoding='utf-8')
			with self.assertRaisesRegex(ValueError, 'COMPACT-1 / KB-3 violation'):
				completion.prepare(proj, 'Attempted answer after dry-run only.  \n', cid, platform='antigravity', backend=backend)
			begun = completion.begin(proj, cid, platform='antigravity', backend=backend)
			self.assertLess(len(json.dumps(begun)), 10000)
			self.assertNotIn('pre_checkpoint_read_files', begun['compaction_check'])
			self.assertNotIn('evicted_unreread_files', begun['compaction_check'])
			self.assertEqual(begun['compaction_check']['pre_checkpoint_read_count'], 25)
			self.assertEqual(begun['compaction_check']['evicted_unreread_count'], 25)
			idx_path = proj / begun['compaction_check']['index_file']
			self.assertTrue(idx_path.is_file())
			rec_out = completion.recover_checkpoint(proj, cid, platform='antigravity', backend=backend)
			self.assertTrue(rec_out['compact_mode'])
			self.assertTrue(rec_out['compaction_check']['verified'])
			self.assertLess(len(json.dumps(rec_out)), 8000)
			self.assertNotIn('pre_checkpoint_records', rec_out)
			self.assertEqual(len(rec_out['pre_checkpoint_records_preview']), 5)
			idx_data = json.loads(idx_path.read_text(encoding='utf-8'))
			self.assertEqual(len(idx_data['pre_checkpoint_records']), 30)
			self.assertEqual(len(idx_data['pre_checkpoint_read_files']), 25)
			self.assertEqual(len(idx_data['evicted_unreread_files']), 25)
			cited_resp = 'Verified metric `9182` in [brief.md](source/brief.md).  \n'
			with self.assertRaisesRegex(ValueError, 'cited in response without re-reading'):
				completion.prepare(proj, cited_resp, cid, platform='antigravity', backend=backend)
			rows.append({'step_index': cp_step + 2, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'c-reread', 'name': 'read_file', 'args': {'Path': str(brief)}}]})
			t_log.write_text(''.join((json.dumps(r) + '\n' for r in rows)), encoding='utf-8')
			prep_out = completion.prepare(proj, cited_resp, cid, platform='antigravity', backend=backend)
			self.assertTrue(prep_out['ready'])
			self.assertLess(len(json.dumps(prep_out)), 10000)
			self.assertNotIn('pre_checkpoint_read_files', prep_out['compaction_check'])
			idx_after_prep = json.loads(idx_path.read_text(encoding='utf-8'))
			self.assertTrue(str(idx_after_prep['pre_checkpoint_records'][0].get('output_file') or '').endswith('step-1.txt'))
			final_idx = cp_step + 3
			rows.append({'step_index': final_idx, 'type': 'PLANNER_RESPONSE', 'content': cited_resp})
			t_log.write_text(''.join((json.dumps(r) + '\n' for r in rows)), encoding='utf-8')
			with closing(sqlite3.connect(backend / 'conversations' / f'{cid}.db')) as conn:
				conn.execute('INSERT INTO steps VALUES(?, 15, 3, 0, ?)', (final_idx, b''))
				conn.commit()
			with closing(sqlite3.connect(backend / 'conversation_summaries.db')) as conn:
				conn.execute("UPDATE conversation_summaries SET status='CASCADE_RUN_STATUS_IDLE', not_fully_idle=0 WHERE conversation_id=?", (cid,))
				conn.commit()
			synced = completion.sync(proj, cid, platform='antigravity', backend=backend)
			self.assertTrue(synced['valid'], synced)
			self.assertFalse(idx_path.exists())
			self.assertFalse(idx_path.parent.exists())
	# 2026-11-22
	# "Auto-name Antigravity conversations from project journal step numbers":
	# https://github.com/dmitry-ai/harness/issues/120
	# @used-by :mod:`unittest`
	def test_antigravity_journal_conversation_auto_titling_and_comma_append(self):
		from contextlib import closing
		from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
		import os
		import subprocess
		import threading
		import check_pre_invocation
		with tempfile.TemporaryDirectory() as tmp:
			t = Path(tmp).resolve()
			proj = t / 'proj_titles'
			j_req = proj / '\ua66e/\u227b/181\u2013200'
			j_res = proj / '\ua66e/\u227a/181\u2013200'
			j_req.mkdir(parents=True)
			j_res.mkdir(parents=True)
			(j_req / '190.md').write_text('Prior request 190\n', encoding='utf-8')
			(j_res / '190.md').write_text('Prior answer 190\n', encoding='utf-8')
			ag_home = t / 'ag_home'
			backend = ag_home / '.gemini/antigravity'
			(ag_home / '.gemini/config/projects').mkdir(parents=True)
			(backend / 'conversations').mkdir(parents=True)
			(backend / 'annotations').mkdir(parents=True)
			(backend / 'daemon').mkdir(parents=True)
			summaries_db = backend / 'conversation_summaries.db'
			with closing(sqlite3.connect(summaries_db)) as conn:
				conn.execute('CREATE TABLE conversation_summaries(conversation_id TEXT, title TEXT, parent_conversation_id TEXT, workspace_uris TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_user_input_step_index INTEGER, agent_name TEXT)')
				conn.commit()
			rpc_calls: list[dict] = []
			csrf_secret = 'csrf-token-issue-120'
			class _MockLSHandler(BaseHTTPRequestHandler):
				# @used-by :meth:`AntigravityAddonsIntegrationTests.test_antigravity_journal_conversation_auto_titling_and_comma_append()`
				def log_message(self, fmt, *args):
					return
				# @used-by :meth:`AntigravityAddonsIntegrationTests.test_antigravity_journal_conversation_auto_titling_and_comma_append()`
				def do_POST(self):
					length = int(self.headers.get('Content-Length') or 0)
					raw = self.rfile.read(length).decode('utf-8')
					body = json.loads(raw) if raw.strip() else {}
					token = self.headers.get('x-codeium-csrf-token')
					rpc_calls.append({'path': self.path, 'csrf_ok': token == csrf_secret, 'proto': self.headers.get('connect-protocol-version'), 'body': body})
					if token != csrf_secret or '/exa.language_server_pb.LanguageServerService/UpdateConversationAnnotations' != self.path:
						self.send_response(403)
						self.end_headers()
						return
					new_title = str((body.get('annotations') or {}).get('title') or '')
					for target_cid in body.get('cascadeIds') or []:
						with closing(sqlite3.connect(summaries_db)) as c:
							c.execute('UPDATE conversation_summaries SET title=? WHERE conversation_id=?', (new_title, target_cid))
							c.commit()
						(backend / 'annotations' / f'{target_cid}.pbtxt').write_text(f'title:"{new_title}" last_user_view_time:{{seconds:1795349000 nanos:0}}\n', encoding='utf-8')
					resp = b'{}'
					self.send_response(200)
					self.send_header('Content-Type', 'application/json')
					self.send_header('Content-Length', str(len(resp)))
					self.end_headers()
					self.wfile.write(resp)
			server = ThreadingHTTPServer(('127.0.0.1', 0), _MockLSHandler)
			port = server.server_address[1]
			srv_thread = threading.Thread(target=server.serve_forever, daemon=True)
			srv_thread.start()
			self.addCleanup(server.shutdown)
			self.addCleanup(server.server_close)
			(backend / 'daemon' / 'hub_99999.json').write_text(json.dumps({'pid': 99999999, 'httpPort': 99999, 'csrfToken': 'dead'}), encoding='utf-8')
			(backend / 'daemon' / f'hub_{port}.json').write_text(json.dumps({'pid': os.getpid(), 'httpPort': port, 'httpsPort': 0, 'lsVersion': '2.34.0', 'csrfToken': csrf_secret}), encoding='utf-8')
			# @used-by :meth:`AntigravityAddonsIntegrationTests.test_antigravity_journal_conversation_auto_titling_and_comma_append()`
			def _add_conv(cid: str, text: str, *, parent: str='', title: str='Auto Slop Title', write_log: bool=False):
				with closing(sqlite3.connect(summaries_db)) as c:
					c.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?,?)', (cid, title, parent, json.dumps([proj.as_uri()]), 'CASCADE_RUN_STATUS_RUNNING', 1, 0, 0, 'self' if parent else ''))
					c.commit()
				with closing(sqlite3.connect(backend / 'conversations' / f'{cid}.db')) as c:
					c.execute('CREATE TABLE steps(idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
					c.execute('INSERT INTO steps VALUES(0, 14, 3, 0, ?)', (wire(19, wire(2, text.encode('utf-8'))),))
					c.commit()
				log_p = backend / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
				if write_log:
					log_p.parent.mkdir(parents=True, exist_ok=True)
					log_p.write_text(json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': text}) + '\n', encoding='utf-8')
				return log_p
			cid_a = str(uuid.uuid4())
			cid_b = str(uuid.uuid4())
			cid_c = str(uuid.uuid4())
			cid_d = str(uuid.uuid4())
			child_cid = str(uuid.uuid4())
			log_a = _add_conv(cid_a, 'First request in conversation A.', write_log=False)
			log_b = _add_conv(cid_b, 'Parallel request in conversation B.', write_log=True)
			_add_conv(child_cid, 'Child subagent task.', parent=cid_a, title='', write_log=True)
			with patch.object(antigravity, '_is_live_language_server_pid', side_effect=lambda p: p == os.getpid()):
				# Child subagent is skipped and never renamed
				self.assertEqual(check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': child_cid, 'cwd': str(proj)}, backend_override=backend), {})
				self.assertEqual(len(rpc_calls), 0)
				with self.assertRaisesRegex(ValueError, 'child executor'):
					completion.sync_conversation_title(proj, child_cid, platform='antigravity', backend=backend)
				# Dry-run turn-begin does not reserve steps or call RPC
				dry_b = completion.begin(proj, cid_b, platform='antigravity', backend=backend, dry_run=True)
				self.assertTrue(dry_b['dry_run'])
				self.assertNotIn('reserved_journal_steps', dry_b)
				self.assertEqual(len(rpc_calls), 0)
				# New conversation A via PreInvocation -> reserves 191 and renames immediately to "191"
				out_a = check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': cid_a, 'cwd': str(proj), 'transcriptPath': str(log_a), 'invocationNum': 0}, backend_override=backend)
				self.assertIn('journal_title=191', out_a['injectSteps'][0]['systemMessage']['systemMessage'])
				self.assertEqual(len(rpc_calls), 1)
				self.assertTrue(rpc_calls[-1]['csrf_ok'])
				self.assertEqual(rpc_calls[-1]['body'], {'cascadeIds': [cid_a], 'annotations': {'title': '191'}, 'mergeAnnotations': True})
				# Open reservation must not pollute get_existing_step_ids or break validate_step
				self.assertEqual(journal.get_existing_step_ids(proj / '\ua66e'), {190})
				# Parallel open conversation B -> reserves 192 (collision-free) and renames to "192"
				out_b = check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': cid_b, 'cwd': str(proj), 'transcriptPath': str(log_b), 'invocationNum': 0}, backend_override=backend)
				self.assertIn('journal_title=192', out_b['injectSteps'][0]['systemMessage']['systemMessage'])
				self.assertEqual(len(rpc_calls), 2)
				self.assertEqual(rpc_calls[-1]['body']['annotations']['title'], '192')
				# Flush transcript for A and prepare both A (191) and B (192); title already matches -> 0 redundant RPC calls
				log_a.parent.mkdir(parents=True, exist_ok=True)
				log_a.write_text(json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'First request in conversation A.'}) + '\n', encoding='utf-8')
				prep_a = completion.prepare(proj, 'Prepared response for 191.  \n', cid_a, platform='antigravity', backend=backend)
				self.assertEqual(prep_a['journal_steps'], [191])
				self.assertEqual(prep_a['conversation_title_sync']['reason'], 'already_up_to_date')
				self.assertEqual(len(rpc_calls), 2)
				prep_b = completion.prepare(proj, 'Prepared response for 192.  \n', cid_b, platform='antigravity', backend=backend)
				self.assertEqual(prep_b['journal_steps'], [192])
				self.assertEqual(len(rpc_calls), 2)
				self.assertFalse((journal.state_dir(proj / '\ua66e') / journal.TURN_RESERVATIONS_FILE).exists())
				# Complete A Turn 1, add intervening step 203, then send follow-up request in existing conversation A -> "191, 204"
				(proj / '\ua66e/\u227b/201\u2013220').mkdir(parents=True, exist_ok=True)
				(proj / '\ua66e/\u227a/201\u2013220').mkdir(parents=True, exist_ok=True)
				(proj / '\ua66e/\u227b/201\u2013220/203.md').write_text('Intervening request 203\n', encoding='utf-8')
				(proj / '\ua66e/\u227a/201\u2013220/203.md').write_text('Intervening answer 203\n', encoding='utf-8')
				log_a.write_text(
					json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'First request in conversation A.'}) + '\n'
					+ json.dumps({'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': 'Prepared response for 191.  \n'}) + '\n'
					+ json.dumps({'step_index': 2, 'type': 'USER_INPUT', 'content': 'Follow-up request in existing conversation A.'}) + '\n',
					encoding='utf-8',
				)
				with closing(sqlite3.connect(backend / 'conversations' / f'{cid_a}.db')) as c:
					c.execute('INSERT INTO steps VALUES(1, 15, 3, 0, ?)', (b'',))
					c.execute('INSERT INTO steps VALUES(2, 14, 3, 0, ?)', (wire(19, wire(2, b'Follow-up request in existing conversation A.')),))
					c.commit()
				with closing(sqlite3.connect(summaries_db)) as c:
					c.execute('UPDATE conversation_summaries SET last_user_input_step_index=2 WHERE conversation_id=?', (cid_a,))
					c.commit()
				out_a2 = check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': cid_a, 'cwd': str(proj), 'transcriptPath': str(log_a), 'invocationNum': 0}, backend_override=backend)
				self.assertIn('journal_title=191, 204', out_a2['injectSteps'][0]['systemMessage']['systemMessage'])
				self.assertEqual(len(rpc_calls), 3)
				self.assertEqual(rpc_calls[-1]['body'], {'cascadeIds': [cid_a], 'annotations': {'title': '191, 204'}, 'mergeAnnotations': True})
				prep_a2 = completion.prepare(proj, 'Prepared response for 204.  \n', cid_a, platform='antigravity', backend=backend)
				self.assertEqual(prep_a2['journal_steps'], [204])
				self.assertEqual(len(rpc_calls), 3)
				# Mid-turn steering message appends second reserved step -> "205, 206"
				log_c = _add_conv(cid_c, 'Initial prompt C.', write_log=True)
				check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': cid_c, 'cwd': str(proj), 'transcriptPath': str(log_c), 'invocationNum': 0}, backend_override=backend)
				self.assertEqual(rpc_calls[-1]['body']['annotations']['title'], '205')
				with closing(sqlite3.connect(backend / 'conversations' / f'{cid_c}.db')) as c:
					c.execute('INSERT INTO steps VALUES(2, 14, 3, 0, ?)', (wire(19, wire(2, b'Mid-turn steering C.')),))
					c.commit()
				log_c.write_text(log_c.read_text(encoding='utf-8') + json.dumps({'step_index': 2, 'type': 'USER_INPUT', 'content': 'Mid-turn steering C.'}) + '\n', encoding='utf-8')
				check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': cid_c, 'cwd': str(proj), 'transcriptPath': str(log_c), 'invocationNum': 1}, backend_override=backend)
				self.assertEqual(rpc_calls[-1]['body']['annotations']['title'], '205, 206')
				prep_c = completion.prepare(proj, 'Prepared response for 205 and 206.  \n', cid_c, platform='antigravity', backend=backend)
				self.assertEqual(prep_c['journal_steps'], [205, 206])
				# External step collision between turn-begin (207) and answer-prepare -> cleanly commits 208 and updates title to "208" (no phantom 207)
				log_d = _add_conv(cid_d, 'Collision test D.', write_log=True)
				check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': cid_d, 'cwd': str(proj), 'transcriptPath': str(log_d), 'invocationNum': 0}, backend_override=backend)
				self.assertEqual(rpc_calls[-1]['body']['annotations']['title'], '207')
				(proj / '\ua66e/\u227b/201\u2013220/207.md').write_text('External request 207\n', encoding='utf-8')
				(proj / '\ua66e/\u227a/201\u2013220/207.md').write_text('External answer 207\n', encoding='utf-8')
				prep_d = completion.prepare(proj, 'Prepared response for 208.  \n', cid_d, platform='antigravity', backend=backend)
				self.assertEqual(prep_d['journal_steps'], [208])
				self.assertEqual(rpc_calls[-1]['body']['annotations']['title'], '208')
				# Explicit sync-conversation-title dry-run and repair after title drift
				with closing(sqlite3.connect(summaries_db)) as c:
					c.execute('UPDATE conversation_summaries SET title=? WHERE conversation_id=?', ('Drifted Title', cid_a))
					c.commit()
				(backend / 'annotations' / f'{cid_a}.pbtxt').write_text('title:"Drifted Title"\n', encoding='utf-8')
				calls_before_sync = len(rpc_calls)
				dry_sync = completion.sync_conversation_title(proj, cid_a, platform='antigravity', backend=backend, dry_run=True)
				self.assertTrue(dry_sync['dry_run'])
				self.assertEqual(dry_sync['title'], '191, 204')
				self.assertEqual(len(rpc_calls), calls_before_sync)
				live_sync = completion.sync_conversation_title(proj, cid_a, platform='antigravity', backend=backend)
				self.assertTrue(live_sync['synced'])
				self.assertTrue(live_sync['changed'])
				self.assertEqual(live_sync['title'], '191, 204')
				self.assertEqual(len(rpc_calls), calls_before_sync + 1)
			# CLI dry-run smoke test
			sub_env = {**os.environ, 'USERPROFILE': str(ag_home), 'APPDATA': str(t / 'sandbox_roaming')}
			cli_res = subprocess.run([sys.executable, str(SCRIPTS / 'harness.py'), 'sync-conversation-title', str(proj), '--conversation', cid_a, '--platform', 'antigravity', '--dry-run'], env=sub_env, capture_output=True, text=True, encoding='utf-8', check=False)
			self.assertEqual(cli_res.returncode, 0, cli_res.stderr or cli_res.stdout)
			cli_json = json.loads(cli_res.stdout)
			self.assertEqual(cli_json['title'], '191, 204')
			self.assertEqual(cli_json['steps'], [191, 204])
	# 2026-11-22
	# "Enforce similar-project parity in turn lifecycle gates and Antigravity hooks":
	# https://github.com/dmitry-ai/harness/issues/123
	# @used-by :mod:`unittest`
	def test_similar_projects_parity_gate_stop_hook_pre_invocation_and_exemption(self):
		from contextlib import closing
		import os
		import subprocess
		import check_pre_invocation
		import check_stop_gate
		with tempfile.TemporaryDirectory() as tmp:
			t = Path(tmp).resolve()
			# 2026-11-26 "Enforce pushed Git tags on issue-closing commits in lifecycle gates": https://github.com/dmitry-ai/harness/issues/263
			peer_a, peer_b = (t / 'peer_a', t / 'peer_b')
			bare_a, bare_b = (t / 'bare_a.git', t / 'bare_b.git')
			# 2026-11-24
			# "Reduce subprocess overhead in PreToolUse tests and Git lifecycle checks":
			# https://github.com/dmitry-ai/harness/issues/175
			subprocess.run(['git', 'init', '--bare', '-b', 'main', str(bare_a)], check=True, capture_output=True)
			subprocess.run(['git', 'init', '--bare', '-b', 'main', str(bare_b)], check=True, capture_output=True)
			for p, bare, peer_other, slug in ((peer_a, bare_a, peer_b, 'test-org/peer-a'), (peer_b, bare_b, peer_a, 'test-org/peer-b')):
				(p / '\ua66e/\u227b/1\u201320').mkdir(parents=True)
				(p / '\ua66e/\u227a/1\u201320').mkdir(parents=True)
				(p / '_/\ua616').mkdir(parents=True)
				(p / '_/\ua616/paths.json').write_text(json.dumps({'profile': 'dual_repo', 'similar_projects': [peer_other.as_posix()]}), encoding='utf-8')
				c_dir = p / 'code'
				c_dir.mkdir(parents=True)
				subprocess.run(['git', 'init', '-b', 'main'], cwd=c_dir, check=True, capture_output=True)
				cfg = c_dir / '.git/config'
				cfg.write_text(cfg.read_text(encoding='utf-8') + f'[user]\n\temail = test@example.com\n\tname = Test\n[remote "origin"]\n\turl = https://github.com/{slug}.git\n\tpushurl = {bare.as_posix()}\n\tfetch = +refs/heads/*:refs/remotes/origin/*\n', encoding='utf-8')
				(c_dir / 'app.py').write_text('x = 0\n', encoding='utf-8')
				subprocess.run(['git', 'add', 'app.py'], cwd=c_dir, check=True, capture_output=True)
				subprocess.run(['git', 'commit', '-m', f'https://github.com/{slug}/issues/1'], cwd=c_dir, check=True, capture_output=True)
				subprocess.run(['git', 'push', '-u', 'origin', 'main'], cwd=c_dir, check=True, capture_output=True)
			ag_home = t / 'ag_home'
			backend = ag_home / '.gemini/antigravity'
			(ag_home / '.gemini/config/projects').mkdir(parents=True)
			(backend / 'conversations').mkdir(parents=True)
			summaries_db = backend / 'conversation_summaries.db'
			with closing(sqlite3.connect(summaries_db)) as conn:
				conn.execute('CREATE TABLE conversation_summaries(conversation_id TEXT, parent_conversation_id TEXT, workspace_uris TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_user_input_step_index INTEGER, agent_name TEXT)')
				conn.commit()
			# @used-by :meth:`AntigravityAddonsIntegrationTests.test_similar_projects_parity_gate_stop_hook_pre_invocation_and_exemption()`
			def _setup_conv(prompt_text: str):
				cid = str(uuid.uuid4())
				t_log = backend / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
				t_log.parent.mkdir(parents=True, exist_ok=True)
				rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': prompt_text}]
				t_log.write_text(''.join((json.dumps(r) + '\n' for r in rows)), encoding='utf-8')
				with closing(sqlite3.connect(summaries_db)) as c:
					c.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?)', (cid, '', json.dumps([peer_a.as_uri()]), 'CASCADE_RUN_STATUS_RUNNING', 1, 0, 0, 'primary'))
					c.commit()
				with closing(sqlite3.connect(backend / 'conversations' / f'{cid}.db')) as c:
					c.execute('CREATE TABLE steps(idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
					c.execute('INSERT INTO steps VALUES(0, 14, 3, 0, ?)', (wire(19, wire(2, prompt_text.encode('utf-8'))),))
					c.commit()
				return (cid, t_log, rows)
			# @used-by :meth:`AntigravityAddonsIntegrationTests.test_similar_projects_parity_gate_stop_hook_pre_invocation_and_exemption()`
			def _commit_and_close_a(mod_path: Path, issue_num: int, val: int) -> None:
				test_p = peer_a / 'code/tests/test_app.py'
				test_p.parent.mkdir(parents=True, exist_ok=True)
				test_p.write_text(f'# https://github.com/test-org/peer-a/issues/{issue_num}\nimport unittest\nclass T(unittest.TestCase):\n\tdef test_v(self):\n\t\tself.assertEqual({val}, {val})\n', encoding='utf-8')
				mod_path.write_text(f'# https://github.com/test-org/peer-a/issues/{issue_num}\nx = {val}\n', encoding='utf-8')
				subprocess.run(['git', 'add', 'app.py', 'tests/test_app.py'], cwd=peer_a / 'code', check=True, capture_output=True)
				subprocess.run(['git', 'commit', '-m', f'https://github.com/test-org/peer-a/issues/{issue_num}'], cwd=peer_a / 'code', check=True, capture_output=True)
				# 2026-11-26 "Enforce pushed Git tags on issue-closing commits in lifecycle gates": https://github.com/dmitry-ai/harness/issues/263
				subprocess.run(['git', 'push'], cwd=peer_a / 'code', check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
				repo_tags.ensure_commit_tag(peer_a / 'code', push=True)
				ev_a = peer_a / f'_/\ua616/KB/Evidence/GitHub/test-org__peer-a/issue-{issue_num}.json'
				ev_a.parent.mkdir(parents=True, exist_ok=True)
				ev_a.write_text(json.dumps({'url': f'https://github.com/test-org/peer-a/issues/{issue_num}', 'issue': {'number': issue_num, 'state': 'CLOSED'}}), encoding='utf-8')
			# 2026-11-23
			# "Enforce cross-platform TDD lifecycle gate across turn completion and CLI":
			# https://github.com/dmitry-ai/harness/issues/138
			# @used-by :meth:`AntigravityAddonsIntegrationTests.test_similar_projects_parity_gate_stop_hook_pre_invocation_and_exemption()`
			def _append_tdd_rows(rows_list: list[dict], test_paths: list[Path], prod_paths: list[Path], issue_specs: list[tuple[str, int]] = ()) -> int:
				st = max((r.get('step_index', 0) for r in rows_list), default=0) + 1
				# 2026-11-23
				# "Enforce cross-platform Issue-First gate across turn completion and Git validation":
				# https://github.com/dmitry-ai/harness/issues/146
				for slug_i, num_i in issue_specs:
					rows_list.append({'step_index': st, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': f'iss-{st}', 'name': 'run_command', 'args': {'CommandLine': f'python scripts/df_github_issue.py create --repo {slug_i} --title "Problem {num_i}" --body-file b.md'}}]})
					rows_list.append({'step_index': st + 1, 'type': 'GENERIC', 'content': 'Command exited with code 0.\n\nCommand output:\n' + json.dumps({'ok': True, 'action': 'create', 'repo': slug_i, 'number': num_i, 'state': 'open', 'html_url': f'https://github.com/{slug_i}/issues/{num_i}', 'verified': True}) + '\n'})
					st += 2
				rows_list.append({'step_index': st, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': f'wt-{i}', 'name': 'write_file', 'args': {'Path': str(tp)}} for i, tp in enumerate(test_paths)]})
				rows_list.append({'step_index': st + 1, 'type': 'GENERIC', 'content': 'Created file.'})
				st += 2
				for tp in test_paths:
					rows_list.append({'step_index': st, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': f'red-{st}', 'name': 'run_command', 'args': {'CommandLine': f'python -m unittest "{tp}"'}}]})
					rows_list.append({'step_index': st + 1, 'type': 'GENERIC', 'content': 'Command exited with code 1.\n\nCommand output:\nAssertionError\nFAILED (failures=1)\n'})
					st += 2
				rows_list.append({'step_index': st, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': f'wp-{i}', 'name': 'write_file', 'args': {'Path': str(pp)}} for i, pp in enumerate(prod_paths)]})
				rows_list.append({'step_index': st + 1, 'type': 'GENERIC', 'content': 'Created file.'})
				st += 2
				for tp in test_paths:
					rows_list.append({'step_index': st, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': f'grn-{st}', 'name': 'run_command', 'args': {'CommandLine': f'python -m unittest "{tp}"'}}]})
					rows_list.append({'step_index': st + 1, 'type': 'GENERIC', 'content': 'Command exited with code 0.\n\nCommand output:\nRan 1 test in 0.01s\nOK\n'})
					st += 2
				return st
			# Scenario 1: PreInvocation injects similar_peers and parity blocks answer-check, prepare, and Stop gate until a peer porting issue or exemption is recorded
			cid1, log1, rows1 = _setup_conv('Implement feature in peer_a.')
			pre1 = check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': cid1, 'cwd': str(peer_a), 'transcriptPath': str(log1), 'invocationNum': 0}, backend_override=backend)
			self.assertIn('similar_peers=test-org/peer-b', pre1['injectSteps'][0]['systemMessage']['systemMessage'])
			_commit_and_close_a(peer_a / 'code/app.py', 10, 1)
			next_st1 = _append_tdd_rows(rows1, [peer_a / 'code/tests/test_app.py'], [peer_a / 'code/app.py'], [('test-org/peer-a', 10)])
			log1.write_text(''.join((json.dumps(r) + '\n' for r in rows1)), encoding='utf-8')
			chk1_bad = completion.check_answer(peer_a, 'Updated peer_a.', cid1, platform='antigravity', backend=backend)
			self.assertFalse(chk1_bad['valid'])
			self.assertFalse(chk1_bad['checks']['code_lifecycle'])
			self.assertTrue(any(('parity violation' in it['message'] and 'test-org/peer-b' in it['message'] for it in chk1_bad['issues'])))
			with self.assertRaisesRegex(ValueError, 'parity violation'):
				completion.prepare(peer_a, 'Updated peer_a.', cid1, platform='antigravity', backend=backend)
			stop1_bad = check_stop_gate.evaluate_stop_payload({'terminationReason': 'NO_TOOL_CALL', 'sessionId': cid1, 'cwd': str(peer_a), 'transcriptPath': str(log1)}, backend_override=backend)
			self.assertEqual(stop1_bad['decision'], 'continue')
			self.assertIn('parity violation', stop1_bad['reason'])
			with self.assertRaisesRegex(ValueError, 'at least 30 characters'):
				completion.similar_project_exempt(peer_a, 'test-org/peer-b', 'too short', cid1, platform='antigravity', backend=backend)
			with self.assertRaisesRegex(ValueError, 'Unknown or undeclared'):
				completion.similar_project_exempt(peer_a, 'test-org/unrelated-repo', 'Valid technical reason exceeding thirty characters cleanly.', cid1, platform='antigravity', backend=backend)
			# Resolve Scenario 1 via open porting GitHub issue in test-org/peer-b with saved Evidence JSON
			ev_b = peer_a / '_/\ua616/KB/Evidence/GitHub/test-org__peer-b/issue-7.json'
			ev_b.parent.mkdir(parents=True, exist_ok=True)
			ev_b.write_text(json.dumps({'url': 'https://github.com/test-org/peer-b/issues/7', 'issue': {'number': 7, 'title': 'Port feature to peer-b', 'body': 'Port change from peer-a.', 'state': 'OPEN'}}), encoding='utf-8')
			rows1.append({'step_index': next_st1, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'gh-b7', 'name': 'run_command', 'args': {'CommandLine': 'python df_github_issue.py create'}}]})
			rows1.append({'step_index': next_st1 + 1, 'type': 'GENERIC', 'content': json.dumps({'ok': True, 'action': 'create', 'repo': 'test-org/peer-b', 'number': 7, 'state': 'open', 'html_url': 'https://github.com/test-org/peer-b/issues/7'})})
			log1.write_text(''.join((json.dumps(r) + '\n' for r in rows1)), encoding='utf-8')
			# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
			chk1_ok = completion.check_answer(peer_a, 'Updated peer_a (test-org/peer-a#10) and filed porting issue test-org/peer-b#7.', cid1, platform='antigravity', backend=backend)
			self.assertTrue(chk1_ok['valid'], chk1_ok)
			prep1_ok = completion.prepare(peer_a, 'Updated peer_a (test-org/peer-a#10) and filed porting issue test-org/peer-b#7.', cid1, platform='antigravity', backend=backend)
			self.assertTrue(prep1_ok['ready'])
			self.assertEqual(prep1_ok['code_lifecycle_check']['similar_projects']['peers'][0]['resolution'], 'peer_issue_recorded')
			final_st1 = next_st1 + 2
			rows1.append({'step_index': final_st1, 'type': 'PLANNER_RESPONSE', 'content': 'Updated peer_a (test-org/peer-a#10) and filed porting issue test-org/peer-b#7.'})
			log1.write_text(''.join((json.dumps(r) + '\n' for r in rows1)), encoding='utf-8')
			stop1_ok = check_stop_gate.evaluate_stop_payload({'terminationReason': 'NO_TOOL_CALL', 'sessionId': cid1, 'cwd': str(peer_a), 'transcriptPath': str(log1)}, backend_override=backend)
			self.assertEqual(stop1_ok['decision'], 'allow')
			# Mark turn 1 delivered before opening turn 2
			with closing(sqlite3.connect(backend / 'conversations' / f'{cid1}.db')) as conn:
				conn.execute('INSERT INTO steps VALUES(?, 15, 3, 0, ?)', (final_st1, b''))
				conn.commit()
			with closing(sqlite3.connect(summaries_db)) as conn:
				conn.execute("UPDATE conversation_summaries SET status='CASCADE_RUN_STATUS_IDLE', not_fully_idle=0 WHERE conversation_id=?", (cid1,))
				conn.commit()
			# Scenario 2: Audited similar-project-exempt via CLI subprocess unblocks without peer issue
			cid2, log2, rows2 = _setup_conv('Platform-specific tweak in peer_a.')
			pre2 = check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': cid2, 'cwd': str(peer_a), 'transcriptPath': str(log2), 'invocationNum': 0}, backend_override=backend)
			self.assertIn('turn_key=', pre2['injectSteps'][0]['systemMessage']['systemMessage'])
			_commit_and_close_a(peer_a / 'code/app.py', 11, 2)
			_append_tdd_rows(rows2, [peer_a / 'code/tests/test_app.py'], [peer_a / 'code/app.py'], [('test-org/peer-a', 11)])
			log2.write_text(''.join((json.dumps(r) + '\n' for r in rows2)), encoding='utf-8')
			sub_env = {**os.environ, 'USERPROFILE': str(ag_home), 'APPDATA': str(t / 'sandbox_roaming')}
			ex_cli = subprocess.run([sys.executable, str(SCRIPTS / 'harness.py'), 'similar-project-exempt', str(peer_a), '--peer', 'test-org/peer-b', '--reason', 'peer_a UI workaround uses an Antigravity-only DOM hook not present in peer_b.', '--conversation', cid2, '--platform', 'antigravity'], env=sub_env, capture_output=True, text=True, encoding='utf-8', check=False)
			self.assertEqual(ex_cli.returncode, 0, ex_cli.stderr or ex_cli.stdout)
			ex_data = json.loads(ex_cli.stdout)
			self.assertTrue(ex_data['code_lifecycle_check']['verified'])
			self.assertEqual(ex_data['code_lifecycle_check']['similar_projects']['peers'][0]['resolution'], 'exempted')
			# Ensure -similar-exemptions.json does not break subsequent PreInvocation or check_answer
			self.assertEqual(check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': cid2, 'cwd': str(peer_a), 'transcriptPath': str(log2), 'invocationNum': 1}, backend_override=backend), {})
			# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
			prep2_ok = completion.prepare(peer_a, 'Updated peer_a (test-org/peer-a#11) with documented exemption.', cid2, platform='antigravity', backend=backend)
			self.assertTrue(prep2_ok['ready'])
			# Scenario 3: Symmetric peer_b code update satisfies parity cleanly without exemption or open porting issue
			cid3, log3, rows3 = _setup_conv('Implement symmetric update in peer_a and peer_b.')
			completion.begin(peer_a, cid3, platform='antigravity', backend=backend)
			_commit_and_close_a(peer_a / 'code/app.py', 12, 3)
			test_b = peer_b / 'code/tests/test_app.py'
			test_b.parent.mkdir(parents=True, exist_ok=True)
			test_b.write_text('# https://github.com/test-org/peer-b/issues/8\nimport unittest\nclass T(unittest.TestCase):\n\tdef test_v(self):\n\t\tself.assertEqual(3, 3)\n', encoding='utf-8')
			(peer_b / 'code/app.py').write_text('# https://github.com/test-org/peer-b/issues/8\nx = 3\n', encoding='utf-8')
			subprocess.run(['git', 'add', 'app.py', 'tests/test_app.py'], cwd=peer_b / 'code', check=True, capture_output=True)
			subprocess.run(['git', 'commit', '-m', 'https://github.com/test-org/peer-b/issues/8'], cwd=peer_b / 'code', check=True, capture_output=True)
			subprocess.run(['git', 'push'], cwd=peer_b / 'code', check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
			repo_tags.ensure_commit_tag(peer_b / 'code', push=True)
			ev_b8 = peer_b / '_/\ua616/KB/Evidence/GitHub/test-org__peer-b/issue-8.json'
			ev_b8.parent.mkdir(parents=True, exist_ok=True)
			ev_b8.write_text(json.dumps({'url': 'https://github.com/test-org/peer-b/issues/8', 'issue': {'number': 8, 'state': 'CLOSED'}}), encoding='utf-8')
			_append_tdd_rows(rows3, [peer_a / 'code/tests/test_app.py', test_b], [peer_a / 'code/app.py', peer_b / 'code/app.py'], [('test-org/peer-a', 12), ('test-org/peer-b', 8)])
			log3.write_text(''.join((json.dumps(r) + '\n' for r in rows3)), encoding='utf-8')
			# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
			prep3_ok = completion.prepare(peer_a, 'Updated both peer_a (test-org/peer-a#12) and peer_b (test-org/peer-b#8).', cid3, platform='antigravity', backend=backend)
			self.assertTrue(prep3_ok['ready'])
			self.assertEqual(prep3_ok['code_lifecycle_check']['similar_projects']['peers'][0]['resolution'], 'peer_code_updated')
	# 2026-11-23
	# "Unify tracked workspace detection in path_registry and add launcher-to-daily handoff":
	# https://github.com/dmitry-ai/harness/issues/132
	# @used-by :mod:`unittest`
	def test_registered_empty_launcher_project_tracks_pre_init_failures_and_hands_off_to_daily_project(self):
		from contextlib import closing
		from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
		import os
		import threading
		import check_pre_invocation
		import check_stop_gate
		from agent_tools import upwork_project as up_mod
		with tempfile.TemporaryDirectory() as tmp:
			t = Path(tmp).resolve()
			launcher_fail = t / 'launcher_fail'
			launcher_ok = t / 'launcher_ok'
			daily_root = t / 'daily'
			launcher_fail.mkdir(parents=True)
			launcher_ok.mkdir(parents=True)
			daily_root.mkdir(parents=True)
			ag_home = t / 'ag_home'
			backend = ag_home / '.gemini/antigravity'
			projects_dir = ag_home / '.gemini/config/projects'
			projects_dir.mkdir(parents=True)
			(backend / 'conversations').mkdir(parents=True)
			(backend / 'annotations').mkdir(parents=True)
			(backend / 'daemon').mkdir(parents=True)
			(projects_dir / 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa.json').write_text(json.dumps({'id': 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', 'name': 'U / Init Fail', 'projectResources': {'resources': [{'folderUri': launcher_fail.as_uri()}]}}), encoding='utf-8')
			(projects_dir / 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb.json').write_text(json.dumps({'id': 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb', 'name': 'U / Init Ok', 'projectResources': {'resources': [{'folderUri': launcher_ok.as_uri()}]}}), encoding='utf-8')
			summaries_db = backend / 'conversation_summaries.db'
			with closing(sqlite3.connect(summaries_db)) as conn:
				conn.execute('CREATE TABLE conversation_summaries(conversation_id TEXT, title TEXT, parent_conversation_id TEXT, workspace_uris TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_user_input_step_index INTEGER, agent_name TEXT)')
				conn.commit()
			rpc_titles: list[tuple[str, str]] = []
			csrf_secret = 'csrf-issue-132'
			class _MockTitleHandler(BaseHTTPRequestHandler):
				# @used-by :meth:`AntigravityAddonsIntegrationTests.test_registered_empty_launcher_project_tracks_pre_init_failures_and_hands_off_to_daily_project()`
				def log_message(self, fmt, *args):
					return
				# @used-by :meth:`AntigravityAddonsIntegrationTests.test_registered_empty_launcher_project_tracks_pre_init_failures_and_hands_off_to_daily_project()`
				def do_POST(self):
					raw = self.rfile.read(int(self.headers.get('Content-Length') or 0)).decode('utf-8')
					body = json.loads(raw) if raw.strip() else {}
					new_title = str((body.get('annotations') or {}).get('title') or '')
					for target_cid in body.get('cascadeIds') or []:
						rpc_titles.append((target_cid, new_title))
						with closing(sqlite3.connect(summaries_db)) as c:
							c.execute('UPDATE conversation_summaries SET title=? WHERE conversation_id=?', (new_title, target_cid))
							c.commit()
						(backend / 'annotations' / f'{target_cid}.pbtxt').write_text(f'title:"{new_title}"\n', encoding='utf-8')
					self.send_response(200)
					self.send_header('Content-Type', 'application/json')
					self.send_header('Content-Length', '2')
					self.end_headers()
					self.wfile.write(b'{}')
			server = ThreadingHTTPServer(('127.0.0.1', 0), _MockTitleHandler)
			port = server.server_address[1]
			threading.Thread(target=server.serve_forever, daemon=True).start()
			self.addCleanup(server.server_close)
			self.addCleanup(server.shutdown)
			(backend / 'daemon' / f'hub_{port}.json').write_text(json.dumps({'pid': os.getpid(), 'httpPort': port, 'httpsPort': 0, 'lsVersion': '2.34.0', 'csrfToken': csrf_secret}), encoding='utf-8')
			# @used-by :meth:`AntigravityAddonsIntegrationTests.test_registered_empty_launcher_project_tracks_pre_init_failures_and_hands_off_to_daily_project()`
			def _make_conv(ws: Path, prompt_text: str):
				cid = str(uuid.uuid4())
				with closing(sqlite3.connect(summaries_db)) as c:
					c.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?,?)', (cid, 'Auto Title', '', json.dumps([ws.as_uri()]), 'CASCADE_RUN_STATUS_RUNNING', 1, 0, 0, ''))
					c.commit()
				with closing(sqlite3.connect(backend / 'conversations' / f'{cid}.db')) as c:
					c.execute('CREATE TABLE steps(idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
					c.execute('INSERT INTO steps VALUES(0, 14, 3, 0, ?)', (wire(19, wire(2, prompt_text.encode('utf-8'))),))
					c.commit()
				log_p = backend / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
				log_p.parent.mkdir(parents=True, exist_ok=True)
				rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': prompt_text}]
				log_p.write_text(''.join((json.dumps(r) + '\n' for r in rows)), encoding='utf-8')
				return (cid, log_p, rows)
			with patch.object(antigravity, '_is_live_language_server_pid', side_effect=lambda p: p == os.getpid()):
				# Path A: failure before init -> tracked via registered project, renamed to "1", Stop Gate + M-5 Russian enforcement in launcher_fail
				job_fail = '~022124567641351805598'
				cid_fail, log_fail, rows_fail = _make_conv(launcher_fail, f'/upwork-init  https://www.upwork.com/jobs/{job_fail}')
				pre_fail = check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': cid_fail, 'cwd': str(launcher_fail), 'transcriptPath': str(log_fail), 'invocationNum': 0}, backend_override=backend)
				sys_msg_fail = pre_fail['injectSteps'][0]['systemMessage']['systemMessage']
				self.assertIn('journal_title=1', sys_msg_fail)
				self.assertIn('user_default_locale=ru', sys_msg_fail)
				self.assertEqual(rpc_titles[-1], (cid_fail, '1'))
				self.assertFalse((launcher_fail / '\ua66e').exists())
				stop_unprep = check_stop_gate.evaluate_stop_payload({'terminationReason': 'NO_TOOL_CALL', 'sessionId': cid_fail, 'cwd': str(launcher_fail), 'transcriptPath': str(log_fail)}, backend_override=backend)
				self.assertEqual(stop_unprep['decision'], 'continue')
				with self.assertRaisesRegex(ValueError, 'TEXT-1'):
					completion.prepare(launcher_fail, 'CDP extraction failed before project initialization.', cid_fail, platform='antigravity', backend=backend)
				ru_fail_reply = '\u0418\u0437\u0432\u043b\u0435\u0447\u0435\u043d\u0438\u0435 \u043f\u0440\u0435\u0440\u0432\u0430\u043d\u043e \u0434\u043e \u0438\u043d\u0438\u0446\u0438\u0430\u043b\u0438\u0437\u0430\u0446\u0438\u0438 \u043f\u0440\u043e\u0435\u043a\u0442\u0430.  \n'
				prep_fail = completion.prepare(launcher_fail, ru_fail_reply, cid_fail, platform='antigravity', backend=backend)
				self.assertTrue(prep_fail['ready'])
				self.assertEqual(prep_fail['journal_steps'], [1])
				self.assertTrue((launcher_fail / '\ua66e/\u227a/1\u201320/1.md').is_file())
				rows_fail.append({'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': ru_fail_reply})
				log_fail.write_text(''.join((json.dumps(r) + '\n' for r in rows_fail)), encoding='utf-8')
				stop_fail_ok = check_stop_gate.evaluate_stop_payload({'terminationReason': 'NO_TOOL_CALL', 'sessionId': cid_fail, 'cwd': str(launcher_fail), 'transcriptPath': str(log_fail)}, backend_override=backend)
				self.assertEqual(stop_fail_ok['decision'], 'allow')
				# Path B: success path -> init hands off launcher_ok turn to daily project without creating launcher_ok/ꙮ
				job_ok = '~022124567641351805599'
				cid_ok, log_ok, rows_ok = _make_conv(launcher_ok, f'/upwork-init  https://www.upwork.com/jobs/{job_ok}')
				pre_ok = check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': cid_ok, 'cwd': str(launcher_ok), 'transcriptPath': str(log_ok), 'invocationNum': 0}, backend_override=backend)
				self.assertIn('journal_title=1', pre_ok['injectSteps'][0]['systemMessage']['systemMessage'])
				self.assertFalse((launcher_ok / '\ua66e').exists())
				extracted = {'job_id': job_ok, 'url': f'https://www.upwork.com/jobs/{job_ok}', 'title': 'Shopify GA4 Audit', 'description': 'Fix GA4 purchase events on Shopify storefront.', 'captured_at': '2026-11-23T00:00:00+00:00', 'coverage': {'job_details': 'complete'}}
				init_res = up_mod.initialize_upwork_project(job_ok, domain_or_topic='shopify-ga4', date_str='2026-11-23', daily_root=daily_root, extracted_data=extracted, register_native=False, launcher_root=launcher_ok)
				daily_proj = Path(init_res['project_dir']).resolve()
				self.assertEqual(len(init_res.get('launcher_handoff') or ()), 1)
				self.assertEqual(init_res['launcher_handoff'][0]['status'], 'handed_off')
				self.assertEqual(Path(init_res['launcher_handoff'][0]['target_root']).resolve(), daily_proj)
				self.assertFalse((launcher_ok / '\ua66e').exists())
				self.assertFalse((journal.state_dir(launcher_ok / '\ua66e') / journal.TURN_RESERVATIONS_FILE).exists())
				# Subsequent PreInvocation in launcher_ok fast-exits cleanly
				self.assertEqual(check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': cid_ok, 'cwd': str(launcher_ok), 'transcriptPath': str(log_ok), 'invocationNum': 1}, backend_override=backend), {})
				# Stop Gate in launcher_ok follows handoff to daily_proj and blocks until daily_proj is prepared
				stop_handoff_missing = check_stop_gate.evaluate_stop_payload({'terminationReason': 'NO_TOOL_CALL', 'sessionId': cid_ok, 'cwd': str(launcher_ok), 'transcriptPath': str(log_ok)}, backend_override=backend)
				self.assertEqual(stop_handoff_missing['decision'], 'continue')
				self.assertIn(str(daily_proj), stop_handoff_missing['reason'])
				beg_daily = completion.begin(daily_proj, cid_ok, platform='antigravity', backend=backend)
				self.assertEqual(beg_daily['status'], 'open')
				stop_handoff_unprep = check_stop_gate.evaluate_stop_payload({'terminationReason': 'NO_TOOL_CALL', 'sessionId': cid_ok, 'cwd': str(launcher_ok), 'transcriptPath': str(log_ok)}, backend_override=backend)
				self.assertEqual(stop_handoff_unprep['decision'], 'continue')
				ru_ok_reply = '\u041f\u0435\u0440\u0432\u0438\u0447\u043d\u044b\u0439 \u0430\u043d\u0430\u043b\u0438\u0437 \u0437\u0430\u0432\u0435\u0440\u0448\u0451\u043d.  \n'
				prep_daily = completion.prepare(daily_proj, ru_ok_reply, cid_ok, platform='antigravity', backend=backend)
				self.assertTrue(prep_daily['ready'])
				self.assertEqual(prep_daily['journal_steps'], [1])
				rows_ok.append({'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': ru_ok_reply})
				log_ok.write_text(''.join((json.dumps(r) + '\n' for r in rows_ok)), encoding='utf-8')
				stop_handoff_ok = check_stop_gate.evaluate_stop_payload({'terminationReason': 'NO_TOOL_CALL', 'sessionId': cid_ok, 'cwd': str(launcher_ok), 'transcriptPath': str(log_ok)}, backend_override=backend)
				self.assertEqual(stop_handoff_ok['decision'], 'allow')
				# Mark conversation completed and sync launcher_ok -> skips handed_off turn with zero duplicate journal entries
				with closing(sqlite3.connect(backend / 'conversations' / f'{cid_ok}.db')) as c:
					c.execute('INSERT INTO steps VALUES(1, 15, 3, 0, ?)', (b'',))
					c.commit()
				with closing(sqlite3.connect(summaries_db)) as c:
					c.execute("UPDATE conversation_summaries SET status='CASCADE_RUN_STATUS_IDLE', not_fully_idle=0 WHERE conversation_id=?", (cid_ok,))
					c.commit()
				sync_launcher = completion.sync(launcher_ok, cid_ok, platform='antigravity', backend=backend)
				self.assertTrue(sync_launcher['valid'], sync_launcher)
				self.assertEqual(sync_launcher['turns'][0]['status'], 'handed_off')
				self.assertEqual(sync_launcher['turns'][0]['journal_steps'], [])
				self.assertFalse((launcher_ok / '\ua66e').exists())
if '__main__' == __name__:
	unittest.main()
