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
from turn_completion_bases import AntigravityCompletionBase, CompletionCaseBase, assert_journal_response_body, completed_tail_is_immutable, foreground_sync_preserves_admitted_delivery, wire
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
class CompletionCase(CompletionCaseBase):
	pass
class AntigravityCompletionTests(AntigravityCompletionBase):
	# 2026-10-31
	# "Enforce EXEC-5 code/issue lifecycle gate in answer-prepare, URL-only commit messages, git_shim/hook commit interception, and worktree isolation":
	# https://github.com/dmitry-ai/harness/issues/31
	# @used-by :mod:`unittest`
	def test_code_and_issue_lifecycle_gate_blocks_uncommitted_unpushed_and_open_issue_in_prepare(self):
		import subprocess
		bare = self.root / 'remote.git'
		# 2026-12-21 "Extend git_fixture_cache and migrate WT-5.1 slow test fixtures": https://github.com/dmitry-ai/harness/issues/804
		clone_template_bare_repo(bare)
		code_repo = self.project / 'code'
		(self.project / '_/ꘖ').mkdir(parents=True, exist_ok=True)
		# 2026-11-26 "Enforce pushed Git tags on issue-closing commits in lifecycle gates": https://github.com/dmitry-ai/harness/issues/263
		clone_template_git_repo(code_repo, remote_url=bare.as_posix())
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
		# 2026-12-21 "Extend git_fixture_cache and migrate WT-5.1 slow test fixtures": https://github.com/dmitry-ai/harness/issues/804
		clone_template_bare_repo(bare)
		# 2026-12-08 "Move commit-message issue URL policy to OS-argv boundary behind CommitMessagePolicySpecification": https://github.com/dmitry-ai/harness/issues/621
		repo = self.root / 'blob-proj/code'
		list(map(Path.mkdir, (repo.parent, repo.parent / '_')))
		clone_template_git_repo(repo, remote_url=bare.as_posix())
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
			# 2026-12-21 "Extend git_fixture_cache and migrate WT-5.1 slow test fixtures": https://github.com/dmitry-ai/harness/issues/804
			clone_template_bare_repo(bare)
			project = base / 'proj'
			(project / '_/\ua616').mkdir(parents=True, exist_ok=True)
			code_repo = project / 'code'
			# 2026-11-26 "Enforce pushed Git tags on issue-closing commits in lifecycle gates": https://github.com/dmitry-ai/harness/issues/263
			clone_template_git_repo(code_repo, remote_url='https://github.com/dmitry-ai/antigravity-addons.git', push_url=bare.as_posix(), instead_of='https://github.com/dmitry-ai/antigravity-addons.git')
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
			# 2026-12-21 "Extend git_fixture_cache and migrate WT-5.1 slow test fixtures": https://github.com/dmitry-ai/harness/issues/804
			clone_template_bare_repo(bare)
			project = base / 'proj'
			(project / '_/\ua616').mkdir(parents=True, exist_ok=True)
			code_repo = project / 'code'
			# 2026-11-26 "Enforce pushed Git tags on issue-closing commits in lifecycle gates": https://github.com/dmitry-ai/harness/issues/263
			clone_template_git_repo(code_repo, remote_url='https://github.com/dmitry-ai/antigravity-addons.git', push_url=bare.as_posix(), instead_of='https://github.com/dmitry-ai/antigravity-addons.git')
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
			# 2026-12-21 "Extend git_fixture_cache and migrate WT-5.1 slow test fixtures": https://github.com/dmitry-ai/harness/issues/804
			clone_template_bare_repo(bare)
			project = base / 'proj'
			(project / '_/\ua616').mkdir(parents=True, exist_ok=True)
			code_repo = project / 'code'
			# 2026-11-26 "Enforce pushed Git tags on issue-closing commits in lifecycle gates": https://github.com/dmitry-ai/harness/issues/263
			clone_template_git_repo(code_repo, remote_url='https://github.com/dmitry-ai/antigravity-addons.git', push_url=bare.as_posix(), instead_of='https://github.com/dmitry-ai/antigravity-addons.git')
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
			# 2026-12-21 "Extend git_fixture_cache and migrate WT-5.1 slow test fixtures": https://github.com/dmitry-ai/harness/issues/804
			cli_dry = run_harness_inprocess(['turn-begin', str(proj_a), '--conversation', primary_cid, '--platform', 'antigravity', '--dry-run'], env=sub_env)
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
			# 2026-12-21 "Extend git_fixture_cache and migrate WT-5.1 slow test fixtures": https://github.com/dmitry-ai/harness/issues/804
			clone_template_git_repo(code_repo, remote_url='https://github.com/dmitry-ai/harness.git')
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
			# 2026-12-21 "Extend git_fixture_cache and migrate WT-5.1 slow test fixtures": https://github.com/dmitry-ai/harness/issues/804
			bad_proc = run_harness_inprocess(['answer-check', str(proj), '--response-file', str(bad_cand), '--conversation', primary_cid, '--platform', 'antigravity'], env=sub_env)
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
			good_proc = run_harness_inprocess(['answer-check', str(proj), '--response-file', str(good_cand), '--conversation', child_cid, '--platform', 'antigravity'], env=sub_env)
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
			# 2026-12-21 "Extend git_fixture_cache and migrate WT-5.1 slow test fixtures": https://github.com/dmitry-ai/harness/issues/804
			cli_res = run_harness_inprocess(['sync-conversation-title', str(proj), '--conversation', cid_a, '--platform', 'antigravity', '--dry-run'], env=sub_env)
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
			# 2026-12-21 "Extend git_fixture_cache and migrate WT-5.1 slow test fixtures": https://github.com/dmitry-ai/harness/issues/804
			for p, bare, peer_other, slug in ((peer_a, bare_a, peer_b, 'test-org/peer-a'), (peer_b, bare_b, peer_a, 'test-org/peer-b')):
				(p / '\ua66e/\u227b/1\u201320').mkdir(parents=True)
				(p / '\ua66e/\u227a/1\u201320').mkdir(parents=True)
				(p / '_/\ua616').mkdir(parents=True)
				(p / '_/\ua616/paths.json').write_text(json.dumps({'profile': 'dual_repo', 'similar_projects': [peer_other.as_posix()]}), encoding='utf-8')
				clone_template_committed_pair(p / 'code', bare, key=f'parity-{slug}', files={'app.py': 'x = 0\n'}, commit_message=f'https://github.com/{slug}/issues/1', remote_url=f'https://github.com/{slug}.git')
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
