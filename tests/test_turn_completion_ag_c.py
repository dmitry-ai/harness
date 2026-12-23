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
class TurnCompletionAgCTests(AntigravityCompletionBase):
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
		self.assertIsNone(violation)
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
if '__main__' == __name__:
	unittest.main()
