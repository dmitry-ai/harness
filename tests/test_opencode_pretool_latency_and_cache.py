# 2026-12-13 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from pathlib import Path
from unittest import mock
import json
import sqlite3
import subprocess
import unittest
from test_agent_tools import TemporaryCase
from Df.Harness.Issue.RepoInitExtractor import RepoInitExtractor
from Df.Harness.Receipt.AtomicJsonlAppender import AtomicJsonlAppender
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from Df.Harness.Tdd.Evaluator import Evaluator
from Df.Harness.lib import hook_opencode_pretool_ops
# 2026-12-13 "Eliminate redundant OpenCode PreToolUse scanning and outcome regex overhead": https://github.com/dmitry-ai/harness/issues/698
class OpenCodePreToolLatencyAndCacheTests(TemporaryCase):
	# @used-by :meth:`OpenCodePreToolLatencyAndCacheTests.test_01_scoped_snapshot_opens_sqlite_once_across_issue_first_and_tdd()`
	# @used-by :meth:`OpenCodePreToolLatencyAndCacheTests.test_03_repo_init_and_tdd_shell_skip_outcome_parser_on_ordinary_commands()`
	# @used-by :meth:`OpenCodePreToolLatencyAndCacheTests.test_05_f1_root_parent_uses_metadata_only_and_reuses_cached_snapshot()`
	# @used-by :meth:`OpenCodePreToolLatencyAndCacheTests.test_07_f3_tdd_cmd_event_resolves_unnormalized_workdir()`
	@staticmethod
	def _init_db(db_path: Path) -> sqlite3.Connection:
		db_path.parent.mkdir(parents=True, exist_ok=True)
		conn = sqlite3.connect(db_path)
		conn.execute('CREATE TABLE session_v2 (id TEXT PRIMARY KEY, project_id TEXT, parent_id TEXT, directory TEXT, title TEXT, version TEXT, agent TEXT, model TEXT, tokens_input INTEGER DEFAULT 0, tokens_output INTEGER DEFAULT 0, tokens_reasoning INTEGER DEFAULT 0, tokens_cache_read INTEGER DEFAULT 0, tokens_cache_write INTEGER DEFAULT 0, time_created INTEGER, time_updated INTEGER, time_busy INTEGER, time_idle INTEGER, idle_outcome TEXT)')
		conn.execute('CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, time_updated INTEGER, data TEXT)')
		conn.execute('CREATE TABLE session_part (message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT, call_id TEXT, time_created INTEGER, time_updated INTEGER, data TEXT, PRIMARY KEY (message_id, ordinal))')
		return conn
	# @used-by :meth:`OpenCodePreToolLatencyAndCacheTests.test_01_scoped_snapshot_opens_sqlite_once_across_issue_first_and_tdd()`
	# @used-by :meth:`OpenCodePreToolLatencyAndCacheTests.test_03_repo_init_and_tdd_shell_skip_outcome_parser_on_ordinary_commands()`
	# @used-by :meth:`OpenCodePreToolLatencyAndCacheTests.test_07_f3_tdd_cmd_event_resolves_unnormalized_workdir()`
	@staticmethod
	def _init_repo(repo: Path, *, origin: str | None=None) -> None:
		repo.mkdir(parents=True, exist_ok=True)
		cmds = [('init', '-q'), ('config', 'user.email', 'test@example.com'), ('config', 'user.name', 'Test')]
		if origin:
			cmds.append(('remote', 'add', 'origin', origin))
		for args in cmds:
			subprocess.run(['git', *args], cwd=str(repo), check=True, stdin=subprocess.DEVNULL, timeout=30)
		(repo / 'README.md').write_text('# Demo\n', encoding='utf-8')
		for args in (('add', 'README.md'), ('commit', '-q', '-m', 'init')):
			subprocess.run(['git', *args], cwd=str(repo), check=True, stdin=subprocess.DEVNULL, timeout=30)
	# @used-by :meth:`OpenCodePreToolLatencyAndCacheTests.test_01_scoped_snapshot_opens_sqlite_once_across_issue_first_and_tdd()`
	# @used-by :meth:`OpenCodePreToolLatencyAndCacheTests.test_03_repo_init_and_tdd_shell_skip_outcome_parser_on_ordinary_commands()`
	# @used-by :meth:`OpenCodePreToolLatencyAndCacheTests.test_07_f3_tdd_cmd_event_resolves_unnormalized_workdir()`
	@staticmethod
	def _put_part(conn: sqlite3.Connection, mid: str, sid: str, ordinal: int, name: str, inp: dict, *, meta: dict | None=None, out: str='ok') -> None:
		state = {'input': inp, 'output': out, 'status': 'completed'}
		if None is not meta:
			state['metadata'] = meta
		conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', (mid, sid, ordinal, 'tool', f'c_{mid}_{ordinal}', 1797075002000 + ordinal, 1797075002000 + ordinal, json.dumps({'name': name, 'state': state, 'type': 'tool'})))
	# @used-by :mod:`unittest`
	def test_01_scoped_snapshot_opens_sqlite_once_across_issue_first_and_tdd(self):
		from Df.Harness.Platform.OpenCode.PreToolSnapshotCache import PreToolSnapshotCache
		proj = (self.root / 'cache_repo').resolve()
		self._init_repo(proj, origin='https://github.com/dmitry-ai/demo-cache.git')
		test_py = proj / 'tests/test_c.py'
		test_py.parent.mkdir(parents=True)
		test_py.write_text('import unittest\nclass C(unittest.TestCase):\n\tdef test_x(self):\n\t\tself.assertEqual(1, 2)\n', encoding='utf-8')
		db = (self.root / 'opencode.db').resolve()
		conn = self._init_db(db)
		try:
			conn.execute('INSERT INTO session_v2 VALUES (?,?,?,?,?,?,?,?,0,0,0,0,0,100,200,100,200,?)', ('ses_Cache1', 'p1', None, proj.as_posix(), '1', '2.5.1', 'build', '{}', 'succeeded'))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u1', 'ses_Cache1', 'user', 1, 1797075001000, 1797075001000, json.dumps({'text': 'Fix #9'})))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('a1', 'ses_Cache1', 'assistant', 2, 1797075002000, 1797075002500, json.dumps({'finish': 'tool-calls'})))
			self._put_part(conn, 'a1', 'ses_Cache1', 0, 'write', {'content': test_py.read_text(encoding='utf-8'), 'path': str(test_py)})
			iss_9 = json.dumps({'action': 'create', 'html_url': 'https://github.com/dmitry-ai/demo-cache/issues/9', 'number': 9, 'ok': True, 'repo': 'dmitry-ai/demo-cache', 'state': 'open'})
			self._put_part(conn, 'a1', 'ses_Cache1', 1, 'shell', {'command': 'python df_github_issue.py create --repo dmitry-ai/demo-cache && pytest -x tests/test_c.py', 'workdir': str(proj)}, meta={'exit': 1}, out=f'{iss_9}\nFAILED tests/test_c.py::C::test_x\n1 failed in 0.1s\n')
			conn.commit()
		finally:
			conn.close()
		pay = {'conversationId': 'ses_Cache1', 'cwd': str(proj), 'dbPath': str(db), 'platform': 'opencode', 'sessionId': 'ses_Cache1'}
		orig_connect = sqlite3.connect
		with mock.patch('sqlite3.connect', wraps=orig_connect) as m_conn, PreToolSnapshotCache.scoped_cache():
			if_evs, reqs, root_p = hook_opencode_pretool_ops.dfh_oc_extract_issue_first_events(pay, cwd=proj)
			tdd_evs = hook_opencode_pretool_ops.dfh_oc_extract_tdd_events(pay, proj)
		self.assertEqual(1, m_conn.call_count)
		self.assertIsNone(root_p)
		self.assertEqual(['Fix #9'], [r.get('text') for r in reqs])
		self.assertEqual([9], [e.get('number') for e in if_evs if 'issue_action' == e.get('kind')])
		tdd_eval = Evaluator(tdd_evs, require_final_full_green=False, project_root=proj).evaluate()
		self.assertTrue(any(('RED_VERIFIED' == st.get('state') for st in tdd_eval['scopes'].values())), tdd_eval)
	# @used-by :mod:`unittest`
	def test_02_scoped_receipt_cache_reads_jsonl_once_and_invalidates_on_append(self):
		turns_dir = (self.root / '\ua616/data/turns').resolve()
		turns_dir.mkdir(parents=True)
		rf = turns_dir / ExecutionReceiptRepository.RECEIPT_FILENAME
		base_recs = [
			{'action': 'create', 'conversation_id': 'ses_Rec1', 'exit_code': 0, 'kind': 'issue_action', 'number': 7, 'repo': 'dmitry-ai/demo', 'state': 'open', 'ts': '2026-12-13T01:00:00+00:00'},
			{'conversation_id': 'ses_Rec1', 'exit_code': 1, 'failed': 1, 'is_full_suite': False, 'kind': 'test_run', 'passed': 0, 'run_id': 'r1', 'ts': '2026-12-13T01:01:00+00:00'},
			{'conversation_id': 'ses_Rec1', 'exit_code': 0, 'kind': 'worktree_land', 'main_repo': str(self.root), 'ok': True, 'ts': '2026-12-13T01:02:00+00:00'},
		]
		rf.write_text('\n'.join((json.dumps(r) for r in base_recs)) + '\n', encoding='utf-8')
		orig_read = AtomicJsonlAppender.read_records
		with mock.patch.object(AtomicJsonlAppender, 'read_records', autospec=True, side_effect=orig_read) as m_read, ExecutionReceiptRepository.scoped_read_cache():
			iss = ReceiptEventAdapter.load_issue_receipts(turns_dir=turns_dir, conversation_id='ses_Rec1')
			tdd = ReceiptEventAdapter.load_tdd_receipts(turns_dir=turns_dir, conversation_id='ses_Rec1')
			self.assertEqual(1, len(iss))
			self.assertEqual(2, len(tdd))
			self.assertEqual(1, m_read.call_count)
			AtomicJsonlAppender(rf).append_line({'action': 'create', 'conversation_id': 'ses_Rec1', 'exit_code': 0, 'kind': 'issue_action', 'number': 8, 'repo': 'dmitry-ai/demo', 'state': 'open', 'ts': '2026-12-13T01:03:00+00:00'})
			iss_after = ReceiptEventAdapter.load_issue_receipts(turns_dir=turns_dir, conversation_id='ses_Rec1')
			self.assertEqual([7, 8], [r.get('number') for r in iss_after])
			self.assertEqual(2, m_read.call_count)
	# @used-by :mod:`unittest`
	def test_03_repo_init_and_tdd_shell_skip_outcome_parser_on_ordinary_commands(self):
		with mock.patch('Df.Harness.Issue.RepoInitExtractor.parse_command_outcome', side_effect=AssertionError('must not parse outcome for non-init command')):
			self.assertEqual([], RepoInitExtractor(1, 'pytest -x tests/test_a.py', ['FAILED 1 test']).extract())
			self.assertEqual([], RepoInitExtractor(2, 'git status --short', ['M a.py']).extract())
		init_evs = RepoInitExtractor(3, 'git init', ['Initialized empty Git repository in C:/tmp/demo/.git/'], cwd=self.root).extract()
		self.assertEqual(1, len(init_evs))
		self.assertEqual('git_init', init_evs[0]['action'])
		self.assertEqual([], RepoInitExtractor(4, 'git init', ['Command exited with code 1\nInitialized empty Git repository'], cwd=self.root).extract())
		proj = (self.root / 'skip_repo').resolve()
		self._init_repo(proj)
		db = (self.root / 'skip.db').resolve()
		conn = self._init_db(db)
		try:
			conn.execute('INSERT INTO session_v2 VALUES (?,?,?,?,?,?,?,?,0,0,0,0,0,100,200,100,200,?)', ('ses_Skip1', 'p1', None, proj.as_posix(), '1', '2.5.1', 'build', '{}', 'succeeded'))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u1', 'ses_Skip1', 'user', 1, 100, 100, json.dumps({'text': 'Inspect'})))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('a1', 'ses_Skip1', 'assistant', 2, 200, 200, json.dumps({'finish': 'tool-calls'})))
			self._put_part(conn, 'a1', 'ses_Skip1', 0, 'shell', {'command': 'git status --short', 'workdir': str(proj)}, meta={'exit': 0}, out='x' * 50000)
			conn.commit()
		finally:
			conn.close()
		pay = {'conversationId': 'ses_Skip1', 'cwd': str(proj), 'dbPath': str(db), 'platform': 'opencode', 'sessionId': 'ses_Skip1'}
		with mock.patch('Df.Harness.Tdd.OutcomeParser.OutcomeParser.parse', side_effect=AssertionError('must not parse outcome on non-test/commit/rebase shell part')):
			self.assertEqual([], hook_opencode_pretool_ops.dfh_oc_extract_tdd_events(pay, proj))
	# @used-by :mod:`unittest`
	def test_04_code_classifier_scoped_scope_cache_deduplicates_deleted_worktree_resolution(self):
		proj = (self.root / 'wt_proj').resolve()
		code_repo = proj / '\u2c0f/\u227b/\u2655/\u26ef'
		(code_repo / '.git').mkdir(parents=True)
		(code_repo / 'scripts').mkdir(parents=True)
		(code_repo / 'scripts/a.py').write_text('x = 1\n', encoding='utf-8')
		deleted_a = proj / '\ua616/data/worktrees/wt-gone/scripts/a.py'
		deleted_b = proj / '\ua616/data/worktrees/wt-gone/scripts/b.py'
		from Df.Harness.lib import path_resolve
		orig_pp = path_resolve.dfh_project_paths
		with mock.patch.object(path_resolve, 'dfh_project_paths', wraps=orig_pp) as m_pp, CodeClassifier.scoped_scope_cache():
			s1 = CodeClassifier.resolve_code_scope(deleted_a)
			s2 = CodeClassifier.resolve_code_scope(deleted_a)
			s3 = CodeClassifier.resolve_code_scope(deleted_b)
		self.assertEqual(code_repo.resolve(), s1)
		self.assertEqual(s1, s2)
		self.assertEqual(s1, s3)
		self.assertLessEqual(m_pp.call_count, 1)
	# @used-by :mod:`unittest`
	def test_05_f1_root_parent_uses_metadata_only_and_reuses_cached_snapshot(self):
		from Df.Harness.Platform.OpenCode.PreToolSnapshotCache import PreToolSnapshotCache
		proj = (self.root / 'meta_repo').resolve()
		proj.mkdir()
		db = (self.root / 'meta.db').resolve()
		conn = self._init_db(db)
		try:
			conn.execute('INSERT INTO session_v2 VALUES (?,?,?,?,?,?,?,?,0,0,0,0,0,100,200,100,200,?)', ('ses_RootM', 'p1', None, proj.as_posix(), '1', '2.5.1', 'build', '{}', 'succeeded'))
			conn.execute('INSERT INTO session_v2 VALUES (?,?,?,?,?,?,?,?,0,0,0,0,0,100,200,100,200,?)', ('ses_ChildM', 'p1', 'ses_RootM', proj.as_posix(), '1', '2.5.1', 'build', '{}', 'succeeded'))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u1', 'ses_ChildM', 'user', 1, 100, 100, json.dumps({'text': 'Child'})))
			conn.commit()
		finally:
			conn.close()
		pay = {'conversationId': 'ses_ChildM', 'cwd': str(proj), 'dbPath': str(db), 'platform': 'opencode', 'sessionId': 'ses_ChildM'}
		with mock.patch('Df.Harness.Platform.OpenCode.PreToolSnapshotCache.dfh_oc_current_turn_user_rows', side_effect=AssertionError('root parent lookup must not scan turn parts')):
			self.assertEqual('ses_RootM', hook_opencode_pretool_ops.dfh_oc_root_parent_cid(pay, 'ses_ChildM'))
		orig_connect = sqlite3.connect
		with mock.patch('sqlite3.connect', wraps=orig_connect) as m_conn, PreToolSnapshotCache.scoped_cache():
			hook_opencode_pretool_ops.dfh_oc_extract_issue_first_events(pay, cwd=proj)
			self.assertEqual('ses_RootM', hook_opencode_pretool_ops.dfh_oc_root_parent_cid(pay, 'ses_ChildM'))
		self.assertEqual(1, m_conn.call_count)
	# @used-by :mod:`unittest`
	def test_06_f2_receipt_cache_invalidates_when_backup_file_changes(self):
		turns_dir = (self.root / 'backup_turns').resolve()
		turns_dir.mkdir(parents=True)
		rf = turns_dir / ExecutionReceiptRepository.RECEIPT_FILENAME
		bk = AtomicJsonlAppender(rf).backup_path()
		rec = {'action': 'create', 'conversation_id': 'ses_Bk1', 'exit_code': 0, 'kind': 'issue_action', 'number': 55, 'repo': 'dmitry-ai/demo', 'state': 'open', 'ts': '2026-12-13T02:00:00+00:00'}
		with ExecutionReceiptRepository.scoped_read_cache():
			self.assertEqual([], ReceiptEventAdapter.load_issue_receipts(turns_dir=turns_dir, conversation_id='ses_Bk1'))
			bk.write_text(json.dumps(rec) + '\n', encoding='utf-8')
			got = ReceiptEventAdapter.load_issue_receipts(turns_dir=turns_dir, conversation_id='ses_Bk1')
		self.assertEqual([55], [r.get('number') for r in got])
	# @used-by :mod:`unittest`
	def test_07_f3_tdd_cmd_event_resolves_unnormalized_workdir(self):
		proj = (self.root / 'norm_repo').resolve()
		self._init_repo(proj)
		(proj / 'sub').mkdir()
		db = (self.root / 'norm.db').resolve()
		conn = self._init_db(db)
		try:
			conn.execute('INSERT INTO session_v2 VALUES (?,?,?,?,?,?,?,?,0,0,0,0,0,100,200,100,200,?)', ('ses_Norm1', 'p1', None, proj.as_posix(), '1', '2.5.1', 'build', '{}', 'succeeded'))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u1', 'ses_Norm1', 'user', 1, 100, 100, json.dumps({'text': 'Test'})))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('a1', 'ses_Norm1', 'assistant', 2, 200, 200, json.dumps({'finish': 'tool-calls'})))
			self._put_part(conn, 'a1', 'ses_Norm1', 0, 'shell', {'command': 'pytest -x tests/test_a.py', 'workdir': str(proj / 'sub' / '..')}, meta={'exit': 1}, out='FAILED 1 test')
			conn.commit()
		finally:
			conn.close()
		pay = {'conversationId': 'ses_Norm1', 'cwd': str(proj), 'dbPath': str(db), 'platform': 'opencode', 'sessionId': 'ses_Norm1'}
		evs = hook_opencode_pretool_ops.dfh_oc_extract_tdd_events(pay, proj)
		self.assertEqual(1, len(evs))
		self.assertEqual(str(proj.resolve()), evs[0]['cwd'])
if '__main__' == __name__:
	unittest.main()