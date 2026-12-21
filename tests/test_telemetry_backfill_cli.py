# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-21 "Implement backfill-telemetry CLI and clean ephemeral artifacts in H.Meta": https://github.com/dmitry-ai/harness/issues/813
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import json
import os
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :meth:`TelemetryBackfillCliTests.test_01_idempotent_backfill_with_overlap_usd_null_quota_and_hook_timings()`
# @used-by :meth:`TelemetryBackfillCliTests.test_02_dry_run_limit_and_opencode_codex_safety()`
# @used-by :meth:`TelemetryBackfillCliTests.test_03_cli_registry_wiring_and_lazy_handler()`
# @used-by :meth:`TelemetryBackfillCliTests.test_04_r1_fixes_central_hook_store_preserve_live_codex_ts_and_lazy_limit()`
def _seed_backfill_project(base: Path) -> tuple[Path, Path]:
	proj = base / 'proj'
	turns = proj / '\ua616' / 'data' / 'turns'
	turns.mkdir(parents=True, exist_ok=True)
	(proj / '\ua616' / 'project.json').write_text(json.dumps({'fs_version': 2, 'project_id': 'bf-test'}, indent='\t'), encoding='utf-8')
	return (proj, turns)
# @used-by :meth:`TelemetryBackfillCliTests.test_01_idempotent_backfill_with_overlap_usd_null_quota_and_hook_timings()`
def _write_turn_fixture(turns: Path, base: Path, *, key: str, cid: str, start_ts: str, end_ts: str, out_tokens: int) -> None:
	trace = base / f'{key}-transcript.jsonl'
	rows = [
		{'step_index': 0, 'type': 'USER_INPUT', 'created_at': start_ts, 'content': 'do work'},
		{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'created_at': end_ts, 'model': 'gemini-4-carbon-high', 'input_tokens': 50000, 'cache_read_tokens': 200000, 'output_tokens': out_tokens},
	]
	trace.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
	state = {'key': key, 'status': 'delivered', 'platform': 'antigravity', 'conversation_id': cid, 'native_start_step': 0, 'delivery': {'source_file': str(trace), 'completion_step': 1, 'delivered_completed_at': end_ts}}
	(turns / f'{key}.json').write_text(json.dumps(state), encoding='utf-8')
class TelemetryBackfillCliTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_idempotent_backfill_with_overlap_usd_null_quota_and_hook_timings(self) -> None:
		from Df.Harness.Perf.TelemetryBackfillCli import TelemetryBackfillCli
		from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, turns = _seed_backfill_project(base)
			_write_turn_fixture(turns, base, key='tk-1', cid='cid-1', start_ts='2026-12-21T10:00:00Z', end_ts='2026-12-21T10:05:00Z', out_tokens=1000)
			_write_turn_fixture(turns, base, key='tk-2', cid='cid-2', start_ts='2026-12-21T10:03:00Z', end_ts='2026-12-21T10:08:00Z', out_tokens=2000)
			_write_turn_fixture(turns, base, key='tk-3', cid='cid-3', start_ts='2026-12-21T11:00:00Z', end_ts='2026-12-21T11:02:00Z', out_tokens=500)
			(turns / 'tk-1-budget.json').write_text(json.dumps({'tool_step_count': 3}), encoding='utf-8')
			t_store = proj / '\ua616' / 'data' / 'runtime-snapshots'
			t_store.mkdir(parents=True, exist_ok=True)
			hook_rows = [
				{'ts': '2026-12-21T10:01:00Z', 'script': 'check_rules', 'event': 'PreToolUse', 'conversation_id': 'cid-1', 'elapsed_ms': 42.5, 'decision': 'allow', 'snapshot_sha': 'abc'},
				{'ts': '2026-12-21T10:02:00Z', 'script': 'check_rules', 'event': 'PreToolUse', 'conversation_id': 'cid-1', 'elapsed_ms': 120.0, 'decision': 'timeout_fallback', 'snapshot_sha': 'abc', 'detail': 'hook timeout'},
			]
			(t_store / 'hook-timings.jsonl').write_text('\n'.join((json.dumps(r) for r in hook_rows)) + '\n', encoding='utf-8')
			pricing = {'gemini-4-carbon': {'cache_read': 0.2, 'input': 4.0, 'output': 20.0, 'thinking': 20.0}}
			r1 = TelemetryBackfillCli(proj, timing_store=t_store, model_pricing=pricing).run()
			r2 = TelemetryBackfillCli(proj, timing_store=t_store, model_pricing=pricing).run()
			self.assertTrue(r1['valid'])
			self.assertEqual(3, r1['written_turns'])
			self.assertEqual(3, r2['written_turns'])
			t_dir = TelemetryDigestWriter.telemetry_dir(proj)
			metrics = {m['turn_key']: m for m in TelemetryDigestWriter.read_metrics(t_dir)}
			self.assertEqual(3, len(metrics))
			self.assertIsNone(metrics['tk-1']['quota_start'])
			self.assertIsNone(metrics['tk-1']['quota_end'])
			self.assertIsNone(metrics['tk-1']['quota_delta'])
			self.assertTrue(metrics['tk-1']['concurrent_turns'])
			self.assertEqual(['tk-2'], metrics['tk-1']['concurrent_turn_keys'])
			self.assertTrue(metrics['tk-2']['concurrent_turns'])
			self.assertEqual(['tk-1'], metrics['tk-2']['concurrent_turn_keys'])
			self.assertFalse(metrics['tk-3']['concurrent_turns'])
			self.assertAlmostEqual(0.26, metrics['tk-1']['api_usd_equivalent'], places=4)
			self.assertEqual(2, metrics['tk-1']['hooks']['count'])
			self.assertTrue((t_dir / 'timelines' / 'tk-1.jsonl').is_file())
			inc_lines = [json.loads(ln) for ln in (t_dir / 'turn-incidents.jsonl').read_text(encoding='utf-8').splitlines() if ln.strip()]
			self.assertEqual(1, len(inc_lines))
			self.assertIn('hook timeout', inc_lines[0]['tail'])
	# @used-by :mod:`unittest`
	def test_02_dry_run_limit_and_opencode_codex_safety(self) -> None:
		from Df.Harness.Perf.TelemetryBackfillCli import TelemetryBackfillCli
		from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, turns = _seed_backfill_project(base)
			oc_db = base / 'opencode.db'
			oc_db.write_bytes(b'SQLite format 3\x00\xff\xfe')
			(turns / 'tk-oc.json').write_text(json.dumps({'key': 'tk-oc', 'status': 'delivered', 'platform': 'opencode', 'conversation_id': 'oc-1', 'delivery': {'source_file': str(oc_db)}}), encoding='utf-8')
			cx = base / 'rollout.jsonl'
			cx.write_text('\n'.join((json.dumps({'type': 'USER_INPUT', 'created_at': f'2026-12-21T09:0{i}:00Z'}) for i in range(4))) + '\n', encoding='utf-8')
			(turns / 'tk-cx.json').write_text(json.dumps({'key': 'tk-cx', 'status': 'delivered', 'platform': 'codex', 'conversation_id': 'cx-1', 'native_start_step': 1, 'delivery': {'source_file': str(cx), 'completion_step': 2}}), encoding='utf-8')
			dry = TelemetryBackfillCli(proj, dry_run=True, limit=1).run()
			self.assertTrue(dry['valid'])
			self.assertTrue(dry['dry_run'])
			self.assertEqual(1, dry['processed_turns'])
			self.assertEqual(0, dry['written_turns'])
			self.assertFalse((TelemetryDigestWriter.telemetry_dir(proj) / 'turn-metrics.jsonl').exists())
			live = TelemetryBackfillCli(proj).run()
			self.assertEqual(2, live['written_turns'])
			by_k = {m['turn_key']: m for m in TelemetryDigestWriter.read_metrics(TelemetryDigestWriter.telemetry_dir(proj))}
			self.assertEqual(0, by_k['tk-oc']['step_count'])
			self.assertEqual(2, by_k['tk-cx']['step_count'])
	# @used-by :mod:`unittest`
	def test_03_cli_registry_wiring_and_lazy_handler(self) -> None:
		from Df.Harness.lib.cli_registry_defs import REGISTRY, dfh_ensure_builtin_plugins
		from Df.Harness.lib.cli_registry_handlers import dfh_exec_backfill_telemetry
		dfh_ensure_builtin_plugins()
		self.assertIn('backfill-telemetry', REGISTRY)
		with tempfile.TemporaryDirectory() as td:
			proj, _ = _seed_backfill_project(Path(td).resolve())
			res = dfh_exec_backfill_telemetry(SimpleNamespace(project=proj, dry_run=True, limit=0, timing_store=None))
			self.assertTrue(res['valid'])
			self.assertEqual(0, res['processed_turns'])
	# @used-by :mod:`unittest`
	def test_04_r1_fixes_central_hook_store_preserve_live_codex_ts_and_lazy_limit(self) -> None:
		from Df.Harness.Perf.TelemetryBackfillCli import TelemetryBackfillCli
		from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, turns = _seed_backfill_project(base)
			central, cx = (base / 'central_store', base / 'cx-r1.jsonl')
			central.mkdir()
			(central / 'hook-timings.jsonl').write_text(json.dumps({'ts': '2026-12-21T10:00:30Z', 'script': 's', 'event': 'PreToolUse', 'conversation_id': 'cx-r1', 'elapsed_ms': 10.0, 'decision': 'allow', 'snapshot_sha': 'x'}) + '\n', encoding='utf-8')
			cx.write_text('\n'.join((json.dumps({'type': 'USER_INPUT', 'timestamp': '2026-12-21T10:00:00Z'}), json.dumps({'type': 'PLANNER_RESPONSE', 'timestamp': '2026-12-21T10:01:00Z', 'model': 'gpt-5', 'output_tokens': 50}))) + '\n', encoding='utf-8')
			(turns / 'tk-cx.json').write_text(json.dumps({'key': 'tk-cx', 'status': 'delivered', 'platform': 'codex', 'conversation_id': 'cx-r1', 'native_start_step': 0, 'request_timestamp': '2026-12-21T10:00:00Z', 'updated_at': '2026-12-22T18:00:00Z', 'delivery': {'source_file': str(cx), 'completion_step': 1}}), encoding='utf-8')
			(turns / 'tk-abandoned.json').write_text(json.dumps({'key': 'tk-abandoned', 'status': 'abandoned', 'platform': 'antigravity', 'conversation_id': 'ab-1', 'created_at': '2026-10-01T00:00:00Z', 'updated_at': '2026-12-22T00:00:00Z', 'prepared': {'journal_steps': [1]}}), encoding='utf-8')
			(turns / 'tk-conflict.json').write_text(json.dumps({'key': 'tk-conflict', 'status': 'conflict', 'platform': 'antigravity', 'conversation_id': 'cf-1', 'created_at': '2026-12-21T09:59:00Z', 'delivery': {'verified': False, 'source_file': str(cx), 'final_step': 1}}), encoding='utf-8')
			with mock.patch.dict(os.environ, {'HARNESS_RUNTIME_STORE': str(central)}):
				TelemetryBackfillCli(proj).run()
				t_dir = TelemetryDigestWriter.telemetry_dir(proj)
				m1 = {m['turn_key']: m for m in TelemetryDigestWriter.read_metrics(t_dir)}
				self.assertEqual((['tk-cx'], 60.0, 1, False), (list(m1.keys()), m1['tk-cx']['duration_s'], m1['tk-cx']['hooks']['count'], m1['tk-cx']['concurrent_turns']))
				cx.unlink()
				(central / 'hook-timings.jsonl').unlink()
				TelemetryBackfillCli(proj).run()
				m2 = {m['turn_key']: m for m in TelemetryDigestWriter.read_metrics(t_dir)}
				self.assertEqual((2, 1, 2), (m2['tk-cx']['step_count'], m2['tk-cx']['hooks']['count'], len((t_dir / 'timelines' / 'tk-cx.jsonl').read_text(encoding='utf-8').splitlines())))
				(turns / 'tk-a.json').write_text(json.dumps({'key': 'tk-a', 'status': 'delivered', 'platform': 'codex', 'conversation_id': 'ca', 'request_timestamp': '2026-12-21T09:59:30Z', 'delivery': {'verified': True, 'delivered_completed_at': '2026-12-21T10:00:30Z'}}), encoding='utf-8')
				TelemetryBackfillCli(proj, limit=1).run()
				m3 = {m['turn_key']: m for m in TelemetryDigestWriter.read_metrics(t_dir)}
				self.assertEqual((True, ['tk-cx']), (m3['tk-a']['concurrent_turns'], m3['tk-a']['concurrent_turn_keys']))
if '__main__' == __name__:
	unittest.main()