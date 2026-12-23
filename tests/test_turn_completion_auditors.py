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
from turn_completion_bases import assert_journal_response_body, wire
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
class ResponseEvidenceAuditorTests(unittest.TestCase):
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
	# @used-by :mod:`unittest`
	def test_retired_journal_watch_commands_are_removed(self):
		self.assertNotIn('journal-watch', completion.COMMANDS)
		self.assertNotIn('journal-unwatch', completion.COMMANDS)
if '__main__' == __name__:
	unittest.main()
