# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import sqlite3
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_DIR = WT_ROOT / 'scripts'
if str(SCRIPT_DIR) not in sys.path:
	sys.path.insert(0, str(SCRIPT_DIR))
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Platform.Codex.TurnScanner import TurnScanner as CodexTurnScanner
from Df.Harness.Platform.OpenCode.TurnScanner import TurnScanner as OpenCodeTurnScanner
from Df.Harness.lib.trace_effects import dfh_init_turn_accumulator, dfh_merge_turn_accumulators, dfh_record_normalized_tool_effects
from Df.Harness.lib.trace_inspection import dfh_classify_shell_tracking, dfh_is_scratch_path
_ARMCHAIR_CMDS = (
	'python harness.py problem-metadata . --issue https://github.com/a/b/issues/1',
	'python harness.py analysis-check . --response-file x.md',
	'python harness.py issue-metadata . --issue https://github.com/a/b/issues/1',
	'python harness.py schema-help blocked-report',
	'python harness.py rules-audit',
	'python harness.py worktree-status .',
	'python harness.py land-status .',
	'python harness.py lite-status .',
	'python harness.py arch-check .',
	'python harness.py arch-prepare . --parent u --kind design',
	'python harness.py arch-review-input . --package p.json',
	'python harness.py arch-record-review . --report r.json --parent u --reviewer c',
	'python harness.py arch-abort-dispatch . --package p.json --parent u --reviewer c --reason x',
	'python harness.py arch-record-adr-precedent . --artifact-key k --target a.py --violation-class missing_pattern --decision "long enough rationale for test"',
	'python harness.py answer-prepare . --response-file \ua616/data/scratch/answer-tk.md',
	'python validate_links.py readme.md',
	'python df_github_issue.py create --repo a/b --title T --body-file f.md',
	'python df_github_issue.py edit --repo a/b --issue 1 --body-file f.md',
	'python df_github_issue.py close --repo a/b --issue 1',
	'python df_github_issue.py comment --repo a/b --issue 1 --body-file f.md',
	'python harness.py policy-instructions --platform codex',
	'python harness.py save-analysis . --candidate x.json',
	'python harness.py review-disposition .',
	'python harness.py tdd-check .',
	'python harness.py issue-first-check .',
	'python harness.py ratchet-ok .',
	'python harness.py arch-verify-factual-claim .',
	'python harness.py record-answer .',
	'python harness.py render-analysis .',
	'python harness.py stage . analysis',
	'python harness.py xref-sync .',
	'python df_github_issue.py transfer-repo --repo a/b',
	'python df_github_issue.py --help',
	'python validate_step.py .',
	'python safe_commit.py',
	'python df_article.py',
	'python -c "print(1)"',
	'cd . ; python harness.py answer-prepare . --response-file \ua616/data/scratch/answer-tk.md',
	'[System.IO.File]::WriteAllText("\ua616/data/scratch/answer-tk.md", "draft")',
	'python -c "from pathlib import Path; Path(\'\\ua616/data/scratch/answer-1.md\').write_text(\'draft\')"',
	'python -c "open(\'\\uA616/Data/Scratch/answer-1.md\', \'w\').write(\'draft\')"',
	'echo draft > \ua616/Data/Scratch/answer-1.md',
	'$h = "C:/scripts/harness.py"; python $h problem-metadata . --issue https://github.com/a/b/issues/1',
	'$p = "C:/proj/\ua616/data/scratch/answer-1.md"; [System.IO.File]::WriteAllText($p, "draft")',
	'$p = "C:/proj/\ua616/data/scratch/answer-1.md"; Set-Content -Path $p -Value "draft"',
	'python -c "open(\'C:\\\\proj\\\\\ua616\\\\data\\\\scratch\\\\answer-1.md\', \'w\').write(\'x\')"',
	'[Console]::InputEncoding = [Console]::OutputEncoding = $OutputEncoding = [System.Text.UTF8Encoding]::new($false); python harness.py answer-prepare . --response-file x.md',
)
_F1_F4_ARMCHAIR = (
	(1, 'run_command', {'CommandLine': 'Set-Content -Path draft.md -Value "x"'}),
	(2, 'run_command', {'CommandLine': 'Out-File draft.md'}),
	(3, 'run_command', {'CommandLine': 'Add-Content draft.md "x"'}),
	(4, 'run_command', {'CommandLine': 'tee draft.md'}),
	(5, 'run_command', {'CommandLine': '[System.IO.File]::WriteAllText("draft.md", "x")'}),
	(6, 'run_command', {'CommandLine': 'python -c "from pathlib import Path; Path(\'draft.md\').write_text(\'x\')"'}),
	(7, 'run_command', {'CommandLine': 'python generate_context.py .'}),
	(8, 'run_command', {'CommandLine': 'python check_stop_gate.py'}),
	(9, 'run_command', {'CommandLine': 'git add .'}),
	(10, 'run_command', {'CommandLine': 'git commit -m "x"'}),
	(11, 'run_command', {'CommandLine': 'git push'}),
	(12, 'run_command', {'CommandLine': 'gh issue create --title t'}),
	(13, 'run_command', {'CommandLine': '[System.Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)'}),
	(14, 'run_command', {'CommandLine': 'chcp 65001; cp a b; mv b c; touch d; printf hi'}),
	(15, 'run_command', {'CommandLine': 'python -c "print(1); print(2)"'}),
	(16, 'run_command', {'CommandLine': 'python'}),
	(17, 'invoke_subagent', {'Prompt': 'audit', 'Role': 'Auditor', 'TypeName': 'arch-auditor'}),
	(18, 'send_message', {'Message': 'hi', 'Recipient': 'cid-1'}),
	(19, 'wait_agent', {'id': 'cid-1'}),
	(20, 'send_message', {'Message': 'do not call spawn_agent here', 'Recipient': 'cid-1'}),
	(21, 'wait_agent', {'id': 'cid-1', 'note': 'spawn_agent'}),
	(22, 'ask_question', {'question': 'Should we use spawn_agent?'}),
	(23, 'apply_patch', {'patchText': '*** Update File: a.py\n+spawn_agent\n'}),
	(24, 'subagent', {'agent': 'arch-auditor', 'prompt': 'audit'}),
	(25, 'collaboration.spawn_agent', {'agent_type': 'arch-auditor', 'message': 'audit'}),
	(26, 'run_command', {'CommandLine': "@'\nhello\n'@ | Set-Content \ua616/data/scratch/a.md"}),
	(27, 'run_command', {'CommandLine': "[Console]::InputEncoding = [Console]::OutputEncoding = $OutputEncoding = [System.Text.UTF8Encoding]::new($false); @'\nfrom pathlib import Path\nPath('\ua616/data/scratch/answer-1.md').write_text('draft')\n'@ | python -"}),
	(28, 'run_command', {'CommandLine': '"hello" | Set-Content a.md'}),
	(29, 'run_command', {'CommandLine': '"hello" > a.md'}),
	(30, 'run_command', {'CommandLine': "$body = 'hi'; $body | Set-Content a.md"}),
	(31, 'run_command', {'CommandLine': "cat << 'EOF' > \ua616/data/scratch/a.md"}),
	(32, 'run_command', {'CommandLine': '[System.IO.File]::AppendAllText("a.md", "x")'}),
	(33, 'run_command', {'CommandLine': 'gh api repos/a/b/issues/1 --method=POST'}),
	(34, 'run_command', {'CommandLine': 'gh api repos/a/b/issues/1 --field=title=x'}),
	(35, 'run_command', {'CommandLine': 'gh api repos/a/b/issues/1 --input=body.json'}),
	(36, 'run_command', {'CommandLine': 'gh api repos/a/b/issues/1 -XPOST'}),
	(37, 'run_command', {'CommandLine': 'python -c "def ("'}),
	(38, 'run_command', {'CommandLine': 'python -c "import json; from pathlib import Path; json.dump({\'x\': 1}, Path(\'a.json\').open(\'w\'))"'}),
	(39, 'run_command', {'CommandLine': 'python -c "import io; io.open(\'a.md\', \'w\').close()"'}),
)
_F1_F4_POSITIVE = (
	('harness_redir', [(1, 'run_command', {'CommandLine': 'python harness.py git-read . diff > \ua616/data/scratch/diff.txt'})]),
	('harness_in', [(1, 'run_command', {'CommandLine': 'python harness.py run-tests tests > \ua616/data/scratch/out.log'})]),
	('pytest_redir', [(1, 'run_command', {'CommandLine': 'pytest -x > \ua616/data/scratch/pytest.log'})]),
	('gh_view', [(1, 'run_command', {'CommandLine': 'gh issue view 450'})]),
	('gh_repo_view', [(1, 'run_command', {'CommandLine': 'gh issue -R a/b view 123'})]),
	('gh_api_get', [(1, 'run_command', {'CommandLine': 'gh api repos/a/b/issues/1 --method=GET'})]),
	('py_read', [(1, 'run_command', {'CommandLine': 'python -c "from pathlib import Path; print(Path(\'app.py\').read_text())"'})]),
	('py_stdout_write', [(1, 'run_command', {'CommandLine': 'python -c "import sys; from pathlib import Path; sys.stdout.write(Path(\'app.py\').read_text())"'})]),
	('py_herestr_read', [(1, 'run_command', {'CommandLine': "@'\nfrom pathlib import Path\nprint(Path('app.py').read_text())\n'@ | python -"})]),
	('cat_file', [(1, 'run_command', {'CommandLine': 'cat app.py > a.md'})]),
	('mcp_chrome', [(1, 'mcp_chrome-devtools_take_snapshot', {})]),
	('mcp_gemini', [(1, 'mcp_gemini-api_gemini-api-docs_gemini_search_docs', {'query': 'sdk'})]),
	('mcp_codex', [(1, 'mcp__github__get_issue', {'issue': 450})]),
	('mcp_dotted_codex', [(1, 'mcp__cua_repl.js', {'code': '1+1'})]),
	('mcp_colon_prefix', [(1, 'default_api:mcp_gemini-api_gemini_search_docs', {'query': 'sdk'})]),
	('read_url', [(1, 'read_url_content', {'Url': 'https://example.com'})]),
	('read_url_colon', [(1, 'default_api:read_url_content', {'Url': 'https://example.com'})]),
	('browser_sub', [(1, 'browser_subagent', {'Task': 'inspect'})]),
	('oc_sub_mentions_auditor', [(1, 'subagent', {'agent': 'upwork-aa', 'prompt': 'Inspect why arch-auditor rejected ReviewStore.py'})]),
	('cx_spawn_mentions_auditor', [(1, 'collaboration.spawn_agent', {'agent_type': 'research', 'message': 'Check arch-auditor logs'})]),
)
# 2026-12-14 "Track positive primary inspection steps across platform turn scanners": https://github.com/dmitry-ai/harness/issues/718
class PrimaryInspectionCounterTests(unittest.TestCase):
	# @used-by :meth:`PrimaryInspectionCounterTests.test_01_armchair_service_and_scratch_steps_yield_zero_primary_inspections()`
	# @used-by :meth:`PrimaryInspectionCounterTests.test_02_real_reads_subagents_collectors_and_chained_git_read_count_as_primary_inspection()`
	# @used-by :meth:`PrimaryInspectionCounterTests.test_04_scratch_redirects_writes_git_gh_subagents_and_mcp_tools()`
	@staticmethod
	def _build_merged(root: Path, calls: list[tuple[int, str, dict]]) -> dict:
		acc = dfh_init_turn_accumulator(extra={'issue_actions': [], 'owned': True, 'requests': [{'id': 'r-0', 'text': 'Check bug'}], 'start_step': 0, 'turn_id': 'ag-t1'})
		for step_idx, name, args in calls:
			acc['tool_steps'].append(step_idx)
			acc['tool_records'].append({'outputs': [], 'step': step_idx, 'tools': [name]})
			dfh_record_normalized_tool_effects(root, step_idx, name, args, json.dumps(args, ensure_ascii=False), acc, track_turn_steps=True)
		return dfh_merge_turn_accumulators([acc])
	# @used-by :meth:`PrimaryInspectionCounterTests.test_03_codex_and_opencode_turn_scanners_publish_primary_inspection_step_count()`
	@staticmethod
	def _seed_codex_rollout(codex_home: Path, proj: Path, cid: str) -> None:
		sdir = codex_home / 'sessions/2026/12/14'
		sdir.mkdir(parents=True, exist_ok=True)
		rows = [
			{'payload': {'cwd': proj.as_posix(), 'id': cid}, 'timestamp': '2026-12-14T02:00:00Z', 'type': 'session_meta'},
			{'payload': {'turn_id': 'cx-1', 'type': 'task_started'}, 'timestamp': '2026-12-14T02:00:01Z', 'type': 'event_msg'},
			{'payload': {'content': [{'text': 'Check turn 1', 'type': 'input_text'}], 'role': 'user', 'type': 'message'}, 'timestamp': '2026-12-14T02:00:02Z', 'type': 'response_item'},
			{'payload': {'arguments': json.dumps({'cmd': 'python harness.py problem-metadata . --issue https://github.com/a/b/issues/1'}), 'call_id': 'c1', 'name': 'exec_command', 'type': 'function_call'}, 'timestamp': '2026-12-14T02:00:03Z', 'type': 'response_item'},
			{'payload': {'arguments': json.dumps({'cmd': 'python harness.py analysis-check . --response-file x.md'}), 'call_id': 'c2', 'name': 'exec_command', 'type': 'function_call'}, 'timestamp': '2026-12-14T02:00:04Z', 'type': 'response_item'},
			{'payload': {'turn_id': 'cx-1', 'type': 'task_complete'}, 'timestamp': '2026-12-14T02:00:05Z', 'type': 'event_msg'},
			{'payload': {'turn_id': 'cx-2', 'type': 'task_started'}, 'timestamp': '2026-12-14T02:01:01Z', 'type': 'event_msg'},
			{'payload': {'content': [{'text': 'Check turn 2', 'type': 'input_text'}], 'role': 'user', 'type': 'message'}, 'timestamp': '2026-12-14T02:01:02Z', 'type': 'response_item'},
			{'payload': {'arguments': json.dumps({'cmd': 'python df_github_issue.py fetch --repo a/b --issue 1'}), 'call_id': 'c3', 'name': 'exec_command', 'type': 'function_call'}, 'timestamp': '2026-12-14T02:01:03Z', 'type': 'response_item'},
			{'payload': {'turn_id': 'cx-2', 'type': 'task_complete'}, 'timestamp': '2026-12-14T02:01:04Z', 'type': 'event_msg'},
		]
		rollout = sdir / f'rollout-2026-12-14T02-00-00-{cid}.jsonl'
		rollout.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
		conn = sqlite3.connect(codex_home / 'state_5.sqlite')
		try:
			conn.execute('CREATE TABLE threads (id TEXT PRIMARY KEY, rollout_path TEXT, cwd TEXT)')
			conn.execute('INSERT INTO threads VALUES (?,?,?)', (cid, str(rollout), proj.as_posix()))
			conn.commit()
		finally:
			conn.close()
	# @used-by :meth:`PrimaryInspectionCounterTests.test_03_codex_and_opencode_turn_scanners_publish_primary_inspection_step_count()`
	@staticmethod
	def _seed_opencode_db(db_path: Path, proj: Path, sid: str) -> None:
		db_path.parent.mkdir(parents=True, exist_ok=True)
		conn = sqlite3.connect(db_path)
		try:
			conn.execute('CREATE TABLE session_v2 (id TEXT PRIMARY KEY, project_id TEXT, parent_id TEXT, directory TEXT, title TEXT, version TEXT, agent TEXT, model TEXT, tokens_input INTEGER DEFAULT 0, tokens_output INTEGER DEFAULT 0, tokens_reasoning INTEGER DEFAULT 0, tokens_cache_read INTEGER DEFAULT 0, tokens_cache_write INTEGER DEFAULT 0, time_created INTEGER, time_updated INTEGER, time_busy INTEGER, time_idle INTEGER, idle_outcome TEXT)')
			conn.execute('CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, time_updated INTEGER, data TEXT)')
			conn.execute('CREATE TABLE session_part (message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT, call_id TEXT, time_created INTEGER, time_updated INTEGER, data TEXT, PRIMARY KEY (message_id, ordinal))')
			mod_s = json.dumps({'id': 'gemini-4-neon', 'providerID': 'google-ai-plan', 'variant': 'high'})
			conn.execute('INSERT INTO session_v2 VALUES (?,?,?,?,?,?,?,?,0,0,0,0,0,1797075000000,1797075009000,1797075000000,1797075009000,?)', (sid, 'p1', None, proj.as_posix(), '1', '2.5.1', 'build', mod_s, 'succeeded'))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u1', sid, 'user', 1, 1797075001000, 1797075001000, json.dumps({'text': 'Analyze bug 1'})))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('a1', sid, 'assistant', 2, 1797075002000, 1797075002500, json.dumps({'finish': 'tool-calls'})))
			p0 = {'name': 'write', 'state': {'input': {'content': 'draft', 'path': str(proj / '\ua616/data/scratch/answer-k.md')}, 'output': 'ok', 'status': 'completed'}, 'type': 'tool'}
			p1 = {'name': 'shell', 'state': {'input': {'command': 'python harness.py problem-metadata . --issue https://github.com/a/b/issues/1; python harness.py analysis-check . --response-file x.md'}, 'output': 'ok', 'status': 'completed'}, 'type': 'tool'}
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('a1', sid, 0, 'tool', 'c0', 1797075002001, 1797075002001, json.dumps(p0)))
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('a1', sid, 1, 'tool', 'c1', 1797075002002, 1797075002002, json.dumps(p1)))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('i1', sid, 'idle', 3, 1797075003000, 1797075003000, json.dumps({'outcome': 'succeeded'})))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u2', sid, 'user', 4, 1797075004000, 1797075004000, json.dumps({'text': 'Analyze bug 2'})))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('a2', sid, 'assistant', 5, 1797075005000, 1797075005500, json.dumps({'finish': 'tool-calls'})))
			p2 = {'name': 'shell', 'state': {'input': {'command': 'python harness.py git-read . status && python harness.py answer-check . --response-file x.md'}, 'output': 'ok', 'status': 'completed'}, 'type': 'tool'}
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('a2', sid, 0, 'tool', 'c2', 1797075005001, 1797075005001, json.dumps(p2)))
			conn.commit()
		finally:
			conn.close()
	# @used-by :mod:`unittest`
	def test_01_armchair_service_and_scratch_steps_yield_zero_primary_inspections(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			calls: list[tuple[int, str, dict]] = [
				(1, 'write_file', {'Content': 'draft', 'Path': str(root / '\ua616/Data/Scratch/answer-tk.md')}),
				(2, 'read_file', {'Path': str(root / '\ua616/Data/Scratch/answer-tk.md')}),
				(3, 'read_file', {'Path': str(root / 'Logs/Transcript_Full.JSONL')}),
			]
			for idx, cmd in enumerate(_ARMCHAIR_CMDS, 4):
				calls.append((idx, 'run_command', {'CommandLine': cmd}))
			merged = self._build_merged(root, calls)
			self.assertNotIn('inspection_steps', merged)
			self.assertEqual(0, merged['delegation']['primary_inspection_step_count'])
	# @used-by :mod:`unittest`
	def test_02_real_reads_subagents_collectors_and_chained_git_read_count_as_primary_inspection(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			cases = [
				('source_read', [(1, 'read_file', {'Path': str(root / 'scripts/app.py')})]),
				('chained_git_read_and_answer_check', [(1, 'run_command', {'CommandLine': 'python harness.py git-read . status && python harness.py answer-check . --response-file x.md'})]),
				('collect_http', [(1, 'run_command', {'CommandLine': 'python harness.py collect-http . https://example.com'})]),
				('issue_fetch', [(1, 'run_command', {'CommandLine': 'python df_github_issue.py fetch --repo a/b --issue 1'})]),
				('issue_audit_repo', [(1, 'run_command', {'CommandLine': 'python df_github_issue.py audit-repo --repo a/b'})]),
				('run_tests', [(1, 'run_command', {'CommandLine': 'python harness.py run-tests tests'})]),
				('upwork_collect', [(1, 'run_command', {'CommandLine': 'python upwork_project.py collect-http . https://example.com'})]),
				('upwork_git_read', [(1, 'run_command', {'CommandLine': 'python upwork_project.py git-read . status'})]),
				('subagent', [(1, 'invoke_subagent', {'Prompt': 'inspect', 'Role': 'Researcher', 'TypeName': 'research'})]),
				('grep_search', [(1, 'grep_search', {'Query': 'def foo', 'SearchPath': str(root)})]),
				('git_status', [(1, 'run_command', {'CommandLine': 'git --no-optional-locks status'})]),
			]
			for label, calls in cases:
				with self.subTest(case=label):
					merged = self._build_merged(root, calls)
					self.assertEqual(1, merged['delegation']['primary_inspection_step_count'], merged['delegation'])
			with patch.object(CommandParser, 'parse_all', wraps=CommandParser.parse_all) as parse_spy:
				res = dfh_classify_shell_tracking('$h = "C:/scripts/harness.py"; python $h git-read . status && python $h answer-check . --response-file x.md', False)
			self.assertEqual(1, parse_spy.call_count)
			self.assertTrue(res[4] and res[1])
			self.assertTrue(dfh_is_scratch_path('C:\\p\\\ua616\\Data\\Scratch\\answer-1.md'))
			self.assertTrue(dfh_is_scratch_path("Path('\\uA616/data/scratch/answer-1.md')"))
	# @used-by :mod:`unittest`
	def test_03_codex_and_opencode_turn_scanners_publish_primary_inspection_step_count(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp).resolve()
			proj = base / 'proj'
			proj.mkdir()
			db = base / 'opencode.db'
			self._seed_opencode_db(db, proj, 'ses_Insp1')
			oc_turns = OpenCodeTurnScanner(proj, 'ses_Insp1', backend=db).scan()['turns']
			self.assertEqual(2, len(oc_turns))
			self.assertEqual(0, oc_turns[0]['delegation']['primary_inspection_step_count'])
			self.assertEqual(1, oc_turns[1]['delegation']['primary_inspection_step_count'])
			cx_home = base / 'codex'
			cid = '11111111-2222-4333-8444-555555555555'
			self._seed_codex_rollout(cx_home, proj, cid)
			cx_turns = CodexTurnScanner(proj, cid, backend=cx_home).scan()['turns']
			self.assertEqual(2, len(cx_turns))
			self.assertEqual(0, cx_turns[0]['delegation']['primary_inspection_step_count'])
			self.assertEqual(1, cx_turns[1]['delegation']['primary_inspection_step_count'])
	# @used-by :mod:`unittest`
	def test_04_scratch_redirects_writes_git_gh_subagents_and_mcp_tools(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			self.assertEqual(0, self._build_merged(root, list(_F1_F4_ARMCHAIR))['delegation']['primary_inspection_step_count'])
			for label, calls in _F1_F4_POSITIVE:
				with self.subTest(case=label):
					self.assertEqual(1, self._build_merged(root, calls)['delegation']['primary_inspection_step_count'])
if '__main__' == __name__:
	unittest.main()
