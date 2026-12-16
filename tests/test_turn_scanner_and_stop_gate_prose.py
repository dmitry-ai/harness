# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Guard TurnScanner fallback and add PostSubagentProseSpecification in StopGate": https://github.com/dmitry-ai/harness/issues/518
from __future__ import annotations
from pathlib import Path
import json
import sqlite3
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
TESTS = WT_ROOT / 'tests'
for _p in (SCRIPTS, TESTS):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
from test_stop_gate_contract import _setup_fixture, make_ag2_stop_payload
PARENT_CID = 'a1b2c3d4-1111-4222-8333-444444444444'
CHILD_CID = 'b2c3d4e5-2222-4333-8444-555555555555'
# @used-by :meth:`TurnScannerAndStopGateProseTests.test_stop_gate_blocks_post_subagent_prose_and_allows_silent_wait()`
def _create_summary_db(backend: Path, rows: list[tuple[str, str, str, int, int, str]]) -> None:
	db = backend / 'conversation_summaries.db'
	db.parent.mkdir(parents=True, exist_ok=True)
	conn = sqlite3.connect(db)
	try:
		conn.execute('CREATE TABLE conversation_summaries(conversation_id TEXT,parent_conversation_id TEXT,status TEXT,not_fully_idle INTEGER,killed INTEGER,last_modified_time TEXT)')
		for row in rows:
			conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?)', row)
		conn.commit()
	finally:
		conn.close()
# @used-by :func:`_setup_phantom_action_trace()`
# @used-by :meth:`TurnScannerAndStopGateProseTests.test_turn_scanner_multi_request_returns_real_native_bytes_not_disk_fallback()`
def _setup_multi_request_scan(base: Path, *, final_row: dict, final_step_status: tuple[int, int]) -> tuple[Path, Path]:
	from Df.Harness.lib.journal_core import dfh_journal_pair_dirs, dfh_resolve_journal_dir, dfh_state_dir, dfh_step_file
	root, ag = (base / 'proj', base / 'ag')
	logs = ag / f'brain/{PARENT_CID}/.system_generated/logs'
	logs.mkdir(parents=True)
	(ag / 'conversations').mkdir(parents=True)
	jdir = dfh_resolve_journal_dir(root)
	req_dir, res_dir = dfh_journal_pair_dirs(jdir)
	req_dir.mkdir(parents=True, exist_ok=True)
	res_dir.mkdir(parents=True, exist_ok=True)
	for st in (1, 2):
		step_p = dfh_step_file(res_dir, st, directory=jdir)
		step_p.parent.mkdir(parents=True, exist_ok=True)
		step_p.write_text('Prepared answer v1', encoding='utf-8')
	gdir = dfh_state_dir(jdir) / 'answer-groups'
	gdir.mkdir(parents=True, exist_ok=True)
	group = {'status': 'complete', 'steps': [1, 2], 'request_ids': [f'{PARENT_CID}-0', f'{PARENT_CID}-5'], 'requests': ['Req 1', 'Req 2']}
	(gdir / 'native-k1.json').write_text(json.dumps(group), encoding='utf-8')
	sconn = sqlite3.connect(str(ag / 'conversation_summaries.db'))
	sconn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT, parent_conversation_id TEXT, title TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_modified_time TEXT, last_user_input_step_index INTEGER, workspace_uris TEXT)')
	sconn.execute('INSERT INTO conversation_summaries VALUES (?,?,?,?,?,?,?,?,?)', (PARENT_CID, '', 'T', 'CASCADE_RUN_STATUS_IDLE', 0, 0, '2026-12-02T00:00:00Z', 5, json.dumps([root.as_uri()])))
	sconn.commit()
	sconn.close()
	cconn = sqlite3.connect(str(ag / f'conversations/{PARENT_CID}.db'))
	cconn.execute('CREATE TABLE steps (idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
	cconn.execute('INSERT INTO steps VALUES (0, 14, 3, 0, ?)', (b'\x9a\x01\x07\x12\x05Req 1',))
	cconn.execute('INSERT INTO steps VALUES (2, 15, 3, 0, ?)', (b'',))
	cconn.execute('INSERT INTO steps VALUES (5, 14, 3, 0, ?)', (b'\x9a\x01\x07\x12\x05Req 2',))
	cconn.execute('INSERT INTO steps VALUES (9, ?, ?, 0, ?)', (final_step_status[0], final_step_status[1], b''))
	cconn.commit()
	cconn.close()
	rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Req 1'}, {'step_index': 2, 'type': 'PLANNER_RESPONSE', 'content': 'Intermediate non-stub reply before follow-up.', 'tool_calls': []}, {'step_index': 5, 'type': 'USER_INPUT', 'content': 'Req 2'}, final_row]
	(logs / 'transcript_full.jsonl').write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
	return (root, ag)
# 2026-12-16 "Filter non-shell tool outputs from TurnScanner issue action extraction": https://github.com/dmitry-ai/harness/issues/769
# @used-by :meth:`TurnScannerAndStopGateProseTests.test_turn_scanner_filters_non_shell_and_unittest_issue_actions()`
def _setup_phantom_action_trace(base: Path, real_create: str, fake_close: str, trunc_log: str) -> tuple[Path, Path]:
	phantom_rows = [
		{'step_index': 6, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'name': 'invoke_subagent', 'args': {'TypeName': 'arch-auditor', 'Role': 'Auditor', 'Prompt': 'Check'}}]},
		{'step_index': 7, 'type': 'GENERIC', 'content': json.dumps({'conversationId': CHILD_CID})},
		{'step_index': 8, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python scripts/df_github_issue.py create --repo dmitry-ai/harness --title X --body-file b.md'}}]},
		{'step_index': 9, 'type': 'GENERIC', 'content': real_create},
	]
	root, ag = _setup_multi_request_scan(base / 'filter', final_row=phantom_rows[-1], final_step_status=(15, 3))
	tx_p = ag / f'brain/{PARENT_CID}/.system_generated/logs/transcript_full.jsonl'
	prev_rows = [json.loads(ln) for ln in tx_p.read_text(encoding='utf-8').splitlines() if ln.strip()][:-1]
	tx_p.write_text('\n'.join((json.dumps(r) for r in [*prev_rows, *phantom_rows])) + '\n', encoding='utf-8')
	child_logs = ag / f'brain/{CHILD_CID}/.system_generated/logs'
	child_logs.mkdir(parents=True, exist_ok=True)
	child_rows = [
		{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python -m unittest tests/test_parent_child_commit_specification.py'}}]},
		{'step_index': 2, 'type': 'GENERIC', 'content': f'Task id "{CHILD_CID}/task-46"'},
		{'step_index': 3, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'name': 'manage_task', 'args': {'Action': 'status', 'TaskId': f'{CHILD_CID}/task-46'}}]},
		{'step_index': 4, 'type': 'GENERIC', 'content': trunc_log},
		{'step_index': 5, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'name': 'read_file', 'args': {'Path': 'task-51.log'}}]},
		{'step_index': 6, 'type': 'GENERIC', 'content': f'Created At: 2026-12-16\n{fake_close}'},
	]
	(child_logs / 'transcript_full.jsonl').write_text('\n'.join((json.dumps(r) for r in child_rows)) + '\n', encoding='utf-8')
	return (root, ag)
class TurnScannerAndStopGateProseTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_hook_subagent_ops_tracks_and_resets_post_subagent_planner_text(self) -> None:
		from Df.Harness.lib.hook_subagent_ops import dfh_extract_segment_subagent_state
		pre_invoke = [
			{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': 'Pre-activation status note.', 'tool_calls': []},
			{'step_index': 2, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'name': 'invoke_subagent', 'args': {'TypeName': 'arch-auditor', 'Role': 'Auditor', 'Prompt': 'Check'}}]},
			{'step_index': 3, 'type': 'GENERIC', 'content': json.dumps({'conversationId': CHILD_CID})},
		]
		st_silent = dfh_extract_segment_subagent_state(pre_invoke)
		self.assertEqual('Pre-activation status note.', st_silent['last_planner_text'])
		self.assertEqual('', st_silent['post_subagent_planner_text'])
		self.assertTrue(st_silent['subagent_activated'])
		with_post_prose = [*pre_invoke, {'step_index': 4, 'type': 'PLANNER_RESPONSE', 'content': 'Waiting for auditor...', 'tool_calls': []}]
		st_prose = dfh_extract_segment_subagent_state(with_post_prose)
		self.assertEqual('Waiting for auditor...', st_prose['post_subagent_planner_text'])
		after_send = [*with_post_prose, {'step_index': 5, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'name': 'send_message', 'args': {'Recipient': CHILD_CID, 'Message': 'Continue'}}]}]
		st_send = dfh_extract_segment_subagent_state(after_send)
		self.assertEqual('', st_send['post_subagent_planner_text'])
		after_send_prose = [*after_send, {'step_index': 6, 'type': 'PLANNER_RESPONSE', 'content': 'Post send prose.', 'tool_calls': []}]
		self.assertEqual('Post send prose.', dfh_extract_segment_subagent_state(after_send_prose)['post_subagent_planner_text'])
	# @used-by :mod:`unittest`
	def test_stop_gate_blocks_post_subagent_prose_and_allows_silent_wait(self) -> None:
		from Df.Harness.Hook.StopGate import StopGate
		base_state = {'key': 'turn518', 'conversation_id': PARENT_CID, 'native_turn_id': f'ag-{PARENT_CID}-0', 'native_start_step': 0, 'status': 'open', 'prepared': None}
		db_rows = [(PARENT_CID, '', 'CASCADE_RUN_STATUS_IDLE', 0, 0, '2026-12-02 00:10:00+00:00'), (CHILD_CID, PARENT_CID, 'CASCADE_RUN_STATUS_RUNNING', 1, 0, '2026-12-02 00:10:00+00:00')]
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			pre_rows = [
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': 'Checking repo...', 'tool_calls': []},
				{'step_index': 2, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'name': 'invoke_subagent', 'args': {'TypeName': 'arch-auditor', 'Role': 'Auditor', 'Prompt': 'Check'}}]},
				{'step_index': 3, 'type': 'GENERIC', 'content': json.dumps({'conversationId': CHILD_CID})},
			]
			proj_ok, be_ok, log_ok, _ = _setup_fixture(base / 'silent', PARENT_CID, extra_rows=pre_rows, turn_state=base_state, include_draft_reply=False)
			_create_summary_db(be_ok, db_rows)
			self.assertEqual('allow', StopGate(make_ag2_stop_payload(proj_ok, PARENT_CID, log_ok), backend_override=be_ok).run()['decision'])
			prose_rows = [*pre_rows, {'step_index': 4, 'type': 'PLANNER_RESPONSE', 'content': 'Unprepared reply while auditor runs.', 'tool_calls': []}]
			proj_blk, be_blk, log_blk, _ = _setup_fixture(base / 'prose', PARENT_CID, extra_rows=prose_rows, turn_state=base_state, include_draft_reply=False)
			_create_summary_db(be_blk, db_rows)
			self.assertEqual('continue', StopGate(make_ag2_stop_payload(proj_blk, PARENT_CID, log_blk), backend_override=be_blk).run()['decision'])
			send_rows = [*prose_rows, {'step_index': 5, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'name': 'send_message', 'args': {'Recipient': CHILD_CID, 'Message': 'Resume'}}]}]
			proj_sm, be_sm, log_sm, _ = _setup_fixture(base / 'send', PARENT_CID, extra_rows=send_rows, turn_state=base_state, include_draft_reply=False)
			_create_summary_db(be_sm, db_rows)
			self.assertEqual('allow', StopGate(make_ag2_stop_payload(proj_sm, PARENT_CID, log_sm), backend_override=be_sm).run()['decision'])
	# @used-by :mod:`unittest`
	def test_turn_scanner_multi_request_returns_real_native_bytes_not_disk_fallback(self) -> None:
		from Df.Harness.Platform.Antigravity.TurnScanner import TurnScanner
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			root_fin, ag_fin = _setup_multi_request_scan(base / 'fin', final_row={'step_index': 9, 'type': 'PLANNER_RESPONSE', 'content': 'Divergent unprepared final reply', 'tool_calls': []}, final_step_status=(15, 3))
			scan_fin = TurnScanner(root_fin, PARENT_CID, backend=ag_fin).scan()
			self.assertEqual(1, len(scan_fin['turns']))
			self.assertEqual(2, len(scan_fin['turns'][0]['requests']))
			self.assertTrue(scan_fin['turns'][0]['completed'])
			self.assertEqual('Divergent unprepared final reply', scan_fin['turns'][0]['response'])
			root_nf, ag_nf = _setup_multi_request_scan(base / 'nonfinal', final_row={'step_index': 9, 'type': 'GENERIC', 'content': 'tool out'}, final_step_status=(15, 3))
			scan_nf = TurnScanner(root_nf, PARENT_CID, backend=ag_nf).scan()
			self.assertEqual(1, len(scan_nf['turns']))
			self.assertTrue(scan_nf['turns'][0]['completed'])
			self.assertEqual('Prepared answer v1', scan_nf['turns'][0]['response'])
	# 2026-12-16 "Filter non-shell tool outputs from TurnScanner issue action extraction": https://github.com/dmitry-ai/harness/issues/769
	# @used-by :mod:`unittest`
	def test_turn_scanner_filters_non_shell_and_unittest_issue_actions(self) -> None:
		from Df.Harness.Git.IssueActionExtractor import IssueActionExtractor
		from Df.Harness.Platform.Antigravity.TurnScanner import TurnScanner
		fake_close = json.dumps({'ok': True, 'action': 'close', 'repo': 'smokeday-com/m', 'number': 40, 'state': 'closed', 'consumed_files': []})
		temp_ev = json.dumps({'ok': True, 'action': 'edit', 'repo': 'smokeday-com/m', 'number': 41, 'state': 'open', 'evidence': r'C:\Users\u\AppData\Local\Temp\tmp1\issue-41.json'})
		trunc_log = f'Task: {CHILD_CID}/task-46\nStatus: DONE\nLog output:\n<truncated 175 lines>\n{fake_close}\n'
		self.assertEqual([], IssueActionExtractor([temp_ev, trunc_log]).extract())
		real_create = json.dumps({'ok': True, 'action': 'create', 'repo': 'dmitry-ai/harness', 'number': 769, 'state': 'open', 'consumed_files': []})
		real_close = json.dumps({'ok': True, 'action': 'close', 'repo': 'dmitry-ai/harness', 'number': 770, 'state': 'closed', 'consumed_files': []})
		bg_cmds = {f'{CHILD_CID}/task-46': {'cmd': 'python -m unittest tests/test_parent_child_commit_specification.py'}}
		calls_ag = [
			{'name': 'read_file', 'args': {'Path': 'task-51.log'}},
			{'name': 'manage_task', 'args': {'Action': 'status', 'TaskId': f'{CHILD_CID}/task-46'}},
			{'name': 'exec_command', 'arguments': json.dumps({'cmd': 'python -m unittest tests/test_x.py'})},
			{'name': 'bash', 'input': {'command': 'python scripts/df_github_issue.py close --repo dmitry-ai/harness --issue 770'}},
			{'name': 'run_command', 'args': {'CommandLine': 'python scripts/df_github_issue.py create --repo dmitry-ai/harness --title X --body-file b.md'}},
		]
		extracted = IssueActionExtractor.extract_for_calls(calls_ag, [fake_close, fake_close, fake_close, real_close, real_create], bg_index=bg_cmds)
		self.assertEqual([770, 769], [int(a['number']) for a in extracted])
		with tempfile.TemporaryDirectory() as td:
			root, ag = _setup_phantom_action_trace(Path(td).resolve(), real_create, fake_close, trunc_log)
			acts = TurnScanner(root, PARENT_CID, backend=ag).scan()['turns'][0]['issue_actions']
			self.assertEqual([769], [int(a['number']) for a in acts], acts)
if '__main__' == __name__:
	unittest.main()
