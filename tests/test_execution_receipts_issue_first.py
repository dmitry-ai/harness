# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import argparse
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
_SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
if str(_SCRIPTS) not in sys.path:
	sys.path.insert(0, str(_SCRIPTS))
# 2026-12-07 "Add ExecutionReceiptRepository and migrate Issue-First gate off command regexes": https://github.com/dmitry-ai/harness/issues/565
class TestExecutionReceiptsIssueFirst(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_atomic_appender_rotation_concurrency_and_no_stray_dir(self) -> None:
		from Df.Harness.Receipt.AtomicJsonlAppender import AtomicJsonlAppender
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			missing = root / 'nonexistent' / 'execution-receipts.jsonl'
			self.assertFalse(AtomicJsonlAppender(missing).append_line({'kind': 'issue_action'}))
			self.assertFalse(missing.parent.exists())
			turns = root / '\ua616/data/turns'
			turns.mkdir(parents=True)
			ledger = turns / 'execution-receipts.jsonl'
			app = AtomicJsonlAppender(ledger, max_bytes=350)
			with ThreadPoolExecutor(max_workers=4) as pool:
				results = [f.result() for f in [pool.submit(app.append_line, {'kind': 'issue_action', 'seq': i, 'payload': 'x' * 40}) for i in range(12)]]
			self.assertTrue(all(results))
			self.assertGreaterEqual(len(app.read_records()), 4)
			self.assertTrue(ledger.with_name(ledger.name + '.1').is_file())
	# @used-by :mod:`unittest`
	def test_codex_and_antigravity_multihop_parent_resolution_and_builders(self) -> None:
		from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
		from Df.Harness.Meta.Builders import Builders
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			cx_home = base / 'codex_home'
			sess = cx_home / 'sessions'
			sess.mkdir(parents=True)
			p_cid = '11111111-1111-4111-8111-111111111111'
			c1_cid = '22222222-2222-4222-8222-222222222222'
			c2_cid = '33333333-3333-4333-8333-333333333333'
			(sess / f'{p_cid}.jsonl').write_text(json.dumps({'type': 'session_meta', 'payload': {'id': p_cid}}) + '\n', encoding='utf-8')
			(sess / f'{c1_cid}.jsonl').write_text(json.dumps({'type': 'session_meta', 'payload': {'id': c1_cid, 'source': {'subagent': {'thread_spawn': {'parent_thread_id': p_cid}}}}}) + '\n', encoding='utf-8')
			(sess / f'{c2_cid}.jsonl').write_text(json.dumps({'type': 'session_meta', 'payload': {'id': c2_cid, 'source': {'subagent': {'thread_spawn': {'parent_thread_id': c1_cid}}}}}) + '\n', encoding='utf-8')
			with closing(sqlite3.connect(cx_home / 'state_1.sqlite')) as conn:
				conn.execute('CREATE TABLE threads(id TEXT PRIMARY KEY, rollout_path TEXT)')
				for cid in (p_cid, c1_cid, c2_cid):
					conn.execute('INSERT INTO threads VALUES(?, ?)', (cid, str(sess / f'{cid}.jsonl')))
				conn.commit()
			env = {'CODEX_HOME': str(cx_home), 'CODEX_THREAD_ID': c2_cid}
			self.assertEqual(p_cid, TurnScopeResolver.resolve_primary_cid('codex', c2_cid, env=env))
			t_file = base / 'turn.json'
			targets, rec_cid, _ = TurnScopeResolver([(t_file, 'codex', p_cid)], 'codex', c2_cid, env=env).select()
			self.assertEqual([t_file], targets)
			self.assertEqual(p_cid, rec_cid)
			meta = Builders(base, env=env).build_github_issue(issue_url='https://github.com/dmitry-ai/harness/issues/565')
			self.assertEqual(p_cid, meta['Trace']['Conversation ID'])
			self.assertEqual(c2_cid, meta['Trace']['Subagent ID'])
	# @used-by :mod:`unittest`
	def test_hook_trace_cache_preserves_optional_timestamps_and_key_count(self) -> None:
		from Df.Harness.lib import hook_trace_cache as htc
		from agent_tools import trace_event_cache
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			(proj / '\ua616/data/turns').mkdir(parents=True)
			tx = base / 'brain/11111111-1111-4111-8111-111111111111/.system_generated/logs/transcript_full.jsonl'
			tx.parent.mkdir(parents=True)
			lines = [
				json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'Fix #565', 'created_at': '2026-12-07T01:00:00Z'})
				,json.dumps({'step_index': 1, 'type': 'GENERIC', 'content': 'ok'})
			]
			tx.write_text('\n'.join(lines) + '\n', encoding='utf-8')
			htc.dfh_clear_in_process_trace_cache()
			rows = trace_event_cache.load_transcript_rows_cached(tx, cwd=proj)
			self.assertEqual(2, len(rows))
			self.assertEqual('2026-12-07T01:00:00Z', rows[0].get('created_at'))
			self.assertNotIn('created_at', rows[1])
			htc.dfh_clear_in_process_trace_cache()
			rows_disk = trace_event_cache.load_transcript_rows_cached(tx, cwd=proj)
			self.assertEqual('2026-12-07T01:00:00Z', rows_disk[0].get('created_at'))
			self.assertNotIn('created_at', rows_disk[1])
	# @used-by :mod:`unittest`
	def test_issue_command_detection_uses_command_parser_without_regexes(self) -> None:
		from Df.Harness.lib.issue import dfh_is_df_issue_command_text
		self.assertTrue(dfh_is_df_issue_command_text('python -I -X lazy_imports=all -W ignore "scripts/df_github_issue.py" fetch --repo dmitry-ai/harness --issue 561'))
		self.assertTrue(dfh_is_df_issue_command_text('$s = "scripts/df_github_issue.py"; python -X utf8 "$s" create --repo dmitry-ai/harness'))
		self.assertTrue(dfh_is_df_issue_command_text('foreach ($n in 561,563) { python -X lazy_imports=all scripts/df_github_issue.py fetch --issue $n }'))
		self.assertFalse(dfh_is_df_issue_command_text('echo "python scripts/df_github_issue.py fetch --issue 561"'))
		self.assertFalse(dfh_is_df_issue_command_text('python -V scripts/df_github_issue.py fetch --issue 561'))
		self.assertFalse(dfh_is_df_issue_command_text('python -c "print(\'df_github_issue.py fetch\')"'))
		self.assertFalse(dfh_is_df_issue_command_text("@'\npython df_github_issue.py fetch --issue 561\n'@ | Set-Content out.txt"))
	# @used-by :mod:`unittest`
	def test_issue_fetcher_and_service_emit_receipts_and_satisfy_issue_first(self) -> None:
		from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
		from Df.Harness.Issue.IssueFetcher import IssueFetcher
		from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
		from Df.Harness.Issue.Service import Service
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.lib.completion_checks import dfh_issue_first_status
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve() / 'proj'
			turns = proj / '\ua616/data/turns'
			turns.mkdir(parents=True)
			cid = 'aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee'
			fake_issue = {'number': 561, 'id': 101, 'state': 'open', 'title': 'Recognize flags', 'body': 'Body', 'html_url': 'https://github.com/dmitry-ai/harness/issues/561'}
			svc = Service(api_fn=lambda ep, **kw: fake_issue, workspace=EvidenceWorkspace(), conversation_id=cid)
			with patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}):
				args = argparse.Namespace(repo='dmitry-ai/harness', issue=561, project_root=str(proj), conversation=cid)
				self.assertEqual(0, IssueFetcher(svc, args).fetch())
				recs = ExecutionReceiptRepository.query(turns_dir=turns, kind='issue_action', conversation_id=cid)
				self.assertEqual(1, len(recs))
				self.assertEqual(('fetch', 561, 'open'), (recs[0]['action'], recs[0]['number'], recs[0]['state']))
				tx = proj / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
				tx.parent.mkdir(parents=True)
				rows = [
					{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Fix it', 'created_at': '2026-12-07T00:00:00+00:00'}
					,{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-07T00:00:01+00:00', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'Invoke-MyWrapper @args'}}]}
					,{'step_index': 2, 'type': 'GENERIC', 'content': 'Command exited with code 0.\n(truncated)'}
				]
				tx.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
				events, _ = IssueFirstPreToolEvaluator.extract_antigravity_events(tx, cwd=proj, payload={'conversationId': cid}, turns_dir=turns)
				issue_evs = [e for e in events if 'issue_action' == e.get('kind')]
				self.assertEqual(1, len(issue_evs))
				self.assertEqual(561, issue_evs[0]['number'])
				turn_obj = {'conversation_id': cid, 'request_timestamp': '2026-12-07T00:00:00+00:00', 'requests': [{'text': 'Fix it'}], 'issue_first_events': [{'kind': 'code_write', 'step': 5, 'path': str(proj / 'scripts/a.py'), 'rel_path': 'scripts/a.py', 'repo_root': str(proj), 'repo_slug': 'dmitry-ai/harness', 'classification': 'production'}], 'step_timestamps': {5: '2099-01-01T00:00:00+00:00'}}
				status = dfh_issue_first_status(proj, turn_obj, conversation_id=cid)
				self.assertTrue(status['verified'], status)
	# @used-by :mod:`unittest`
	def test_receipt_repository_suppression_and_no_perf_import(self) -> None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		self.assertTrue(ExecutionReceiptRepository.is_suppressed())
		with ExecutionReceiptRepository.suppress_context():
			self.assertTrue(ExecutionReceiptRepository.is_suppressed(env={}))
		code = (
			'import json, sys; sys.path.insert(0, ' + repr(str(_SCRIPTS)) + '); '
			'from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository; '
			'from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter; '
			'print(json.dumps({"has_perf": any(m.startswith("Df.Harness.Perf") for m in sys.modules), "sup": ExecutionReceiptRepository.is_suppressed(env={})}))'
		)
		proc = subprocess.run([sys.executable, '-I', '-c', code], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15, check=False)
		self.assertEqual(0, proc.returncode, proc.stderr)
		out = json.loads(proc.stdout.strip())
		self.assertFalse(out['has_perf'], out)
		self.assertFalse(out['sup'], out)
if '__main__' == __name__:
	unittest.main()
