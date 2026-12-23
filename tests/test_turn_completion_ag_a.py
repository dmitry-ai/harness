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
class TurnCompletionAgATests(AntigravityCompletionBase):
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
if '__main__' == __name__:
	unittest.main()
