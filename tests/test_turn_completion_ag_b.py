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
from turn_completion_bases import AntigravityCompletionBase, assert_journal_response_body, completed_tail_is_immutable, foreground_sync_preserves_admitted_delivery, wire
class TurnCompletionAgBTests(AntigravityCompletionBase):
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
		other = AntigravityCompletionBase()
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
	# 2026-12-23 "Switch completion and grounding consumers atomically to composite GateEngine": https://github.com/dmitry-ai/harness/issues/869
	# @used-by :mod:`unittest`
	def test_crlf_prepared_journal_and_system_message_subagent_completion_do_not_conflict(self):
		prepared = completion.prepare(self.project, 'Line 1\r\n\r\nLine 2\r\n', self.cid, platform='antigravity', backend=self.backend, watch=False)
		self.assertTrue(prepared['ready'])
		self.finish('Line 1\n\nLine 2')
		synced = self.sync()['turns'][0]
		self.assertEqual(synced['status'], 'delivered')
		self.assertTrue(synced['delivery_verified'])
	# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
	# @used-by :mod:`unittest`
	def test_universal_gates_m1_to_m6_for_external_writes_dict_issues_and_kb_mutations(self):
		import check_rules_and_server_gate as gate
		self.assertIsNotNone(gate.check_external_write_gate('run_command', {'CommandLine': 'gh issue create --repo foreign-client/m --title T --body B'}))
		self.assertIsNotNone(gate.check_external_write_gate('run_command', {'CommandLine': 'gh api repos/foreign-client/m/issues/37/comments -X POST'}))
		marker = self.project / 'ꘖ/project.json'
		marker.parent.mkdir(parents=True, exist_ok=True)
		marker.write_text(json.dumps({'job_id': '~123456'}), encoding='utf-8')
		res_begin = completion.begin(self.project, self.cid, platform='antigravity', backend=self.backend, watch=False)
		body_p = self.project / 'ꘖ/data/scratch/issue.md'
		body_p.parent.mkdir(parents=True, exist_ok=True)
		body_p.write_text('## Root Cause\nBody.\n', encoding='utf-8')
		self.assertIsNotNone(gate.check_external_write_gate('run_command', {'CommandLine': f'python df_github_issue.py create --repo foreign-client/m --title T --body-file "{body_p}"'}))
		tpath = self.project / res_begin['state']
		tdata = json.loads(tpath.read_text(encoding='utf-8'))
		tdata['github_issues'] = {
			'https://github.com/foreign-client/m/issues/48': {
				'repo': 'foreign-client/m',
				'number': 48,
				'url': 'https://github.com/foreign-client/m/issues/48',
				'state': 'open',
				'last_action': 'create',
			}
		}
		tpath.write_text(json.dumps(tdata), encoding='utf-8')
		ev_p = self.project / 'ꘖ/KB/Evidence/GitHub/foreign-client__m/issue-48.json'
		ev_p.parent.mkdir(parents=True, exist_ok=True)
		ev_p.write_text(json.dumps({'url': 'https://github.com/foreign-client/m/issues/48', 'number': 48, 'state': 'open', 'title': '\u0420\u0443\u0441\u0441\u043a\u0438\u0439 \u0437\u0430\u0433\u043e\u043b\u043e\u0432\u043e\u043a', 'body': '\u0420\u0443\u0441\u0441\u043a\u0438\u0439 \u0442\u0435\u043a\u0441\u0442 \u043e\u043f\u0438\u0441\u0430\u043d\u0438\u044f \u0437\u0430\u0434\u0430\u0447\u0438 \u0441 \u043a\u043e\u0434\u043e\u043c `test`.'}), encoding='utf-8')
		with self.assertRaisesRegex(ValueError, 'EXEC-5 violation in active turn \\(code/issue lifecycle incomplete\\).*LOCALE_MISMATCH'):
			completion.prepare(self.project, 'Summary.', self.cid, platform='antigravity', backend=self.backend, watch=False)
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
if '__main__' == __name__:
	unittest.main()
