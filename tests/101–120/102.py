# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-28
# "Add JsonlSplitlinesBanSpecification static AST guard":
# https://github.com/dmitry-ai/harness/issues/1169
from Df.Harness.Aspect.Checks.StagedAstGuardsCheck import StagedAstGuardsCheck
from Df.Harness.Aspect.StageAdapter import StageAdapter
# 2026-12-28
# "Migrate telemetry and archive JSONL readers to JsonlLineCodec":
# https://github.com/dmitry-ai/harness/issues/1143
from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
from Df.Harness.Arch.PivotDivergenceSpecification import PivotDivergenceSpecification
# 2026-12-28
# "Migrate Codex and checkpoint JSONL readers to JsonlLineCodec":
# https://github.com/dmitry-ai/harness/issues/1142
from Df.Harness.Codec.JsonlLineCodec import JsonlLineCodec
# 2026-12-28
# "Add JsonlSplitlinesBanSpecification static AST guard":
# https://github.com/dmitry-ai/harness/issues/1169
from Df.Harness.Gate.CommandRegexBanPreToolGate import CommandRegexBanPreToolGate
from Df.Harness.Gate.JsonlSplitlinesBanSpecification import JsonlSplitlinesBanSpecification
from Df.Harness.Issue.IssueFirstCheckpointStore import IssueFirstCheckpointStore
# 2026-12-28
# "Migrate telemetry and archive JSONL readers to JsonlLineCodec":
# https://github.com/dmitry-ai/harness/issues/1143
from Df.Harness.Journal.ArtifactBackfillReconciler import ArtifactBackfillReconciler
from Df.Harness.Meta.MetricsSummarizer import MetricsSummarizer
from Df.Harness.Perf.TelemetryBackfillCli import TelemetryBackfillCli
from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
from Df.Harness.Platform.Codex.TokenSummarizer import TokenSummarizer
from Df.Harness.Platform.Codex.TurnScanner import TurnScanner
# 2026-12-28
# "Add JsonlSplitlinesBanSpecification static AST guard":
# https://github.com/dmitry-ai/harness/issues/1169
from Df.Harness.Tdd.Enforcement import Enforcement
# 2026-12-31
# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
# https://github.com/dmitry-ai/harness/issues/1469
from Df.Harness.Tdd.OutcomeParser import OutcomeParser
from Df.Harness.Tdd.TddCheckpointProjection import TddCheckpointProjection
from Df.Harness.lib.codex_trace import SUBAGENT_PARENT_CACHE, _parse_codex_rollout_rows
from pathlib import Path
# 2026-12-28
# "Add JsonlSplitlinesBanSpecification static AST guard":
# https://github.com/dmitry-ai/harness/issues/1169
from unittest.mock import patch
# 2026-12-31
# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
# https://github.com/dmitry-ai/harness/issues/1469
import atexit
import hashlib
import json
# 2026-12-31
# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
# https://github.com/dmitry-ai/harness/issues/1469
import shutil
import tempfile
import unittest
# 2026-12-28
# "Migrate Codex and checkpoint JSONL readers to JsonlLineCodec":
# https://github.com/dmitry-ai/harness/issues/1142
class T102(unittest.TestCase):
	# 2026-12-31
	# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
	# https://github.com/dmitry-ai/harness/issues/1469
	_TMP = Path(tempfile.mkdtemp(prefix='df_t102_')).resolve()
	_TRICKY = 'a\x85b\x1ec\u2028d\u2029e\rf'
	_WARM = (TddCheckpointProjection.evaluate_pre_tool(_TMP / 'none.jsonl', cwd=_TMP), IssueFirstCheckpointStore.extract_incremental(_TMP / 'none.jsonl', cwd=_TMP))
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-28
	# "Migrate Codex and checkpoint JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1142
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		r1 = json.dumps({'content': self._TRICKY, 'step_index': 1, 'type': 'PLANNER_RESPONSE'}, ensure_ascii=False)
		r2 = json.dumps({'content': 'ok', 'step_index': 2, 'type': 'GENERIC'}, ensure_ascii=False)
		raw = f'\ufeff{r1}\r\n{r2}\n'.encode('utf-8')
		self.assertEqual([(0, r1), (1, r2)], list(JsonlLineCodec.iter_indexed_lines(raw)))
		with tempfile.TemporaryDirectory() as td:
			fp = Path(td) / 'idx.jsonl'
			fp.write_bytes(raw)
			self.assertEqual([(0, r1), (1, r2)], list(JsonlLineCodec.iter_indexed_lines(fp)))
		parsed = JsonlLineCodec.parse_step_tail_lines(raw, 0)
		self.assertIsNotNone(parsed)
		rows, offs = parsed
		self.assertEqual([self._TRICKY, 'ok'], [r['content'] for r in rows])
		self.assertEqual(len(raw), offs[-1])
		self.assertIsNone(JsonlLineCodec.parse_step_tail_lines((json.dumps({'step_index': 3, 'type': 'USER_INPUT'}) + '\n').encode('utf-8'), 10))
		self.assertIsNone(JsonlLineCodec.parse_step_tail_lines(b'{bad}\n', 0))
	# 2026-12-28
	# "Migrate Codex and checkpoint JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1142
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		c_rows = [{'payload': {'id': 'cid-1', 'note': self._TRICKY}, 'type': 'session_meta'}, {'payload': {'model': 'gpt-5', 'note': self._TRICKY, 'turn_id': 't1'}, 'type': 'turn_context'}, {'payload': {'thread_id': 'cid-1', 'turn_id': 't1', 'usage': {'cached_input_tokens': 2, 'input_tokens': 10, 'output_tokens': 5}}, 'type': 'token_usage_record'}]
		raw = ('\ufeff' + '\n'.join((json.dumps(r, ensure_ascii=False) for r in c_rows)) + '\n').encode('utf-8')
		parsed = _parse_codex_rollout_rows(raw, 'cid-1')
		self.assertEqual([(0, 'session_meta'), (1, 'turn_context')], [(i, obj['type']) for i, obj in parsed])
		self.assertEqual(self._TRICKY, parsed[0][1]['payload']['note'])
		with self.assertRaisesRegex(ValueError, 'partial record'):
			_parse_codex_rollout_rows(b'\xff\xfe\n', 'cid-1')
		with tempfile.TemporaryDirectory() as td:
			rp = Path(td) / 'rollout.jsonl'
			rp.write_bytes(raw)
			summary = TokenSummarizer([rp]).run()
			self.assertEqual(10, summary['tokens']['input_tokens']['known_sum'])
	# 2026-12-28
	# "Migrate Codex and checkpoint JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1142
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		SUBAGENT_PARENT_CACHE.clear()
		with tempfile.TemporaryDirectory() as td:
			rp = Path(td) / 'child.jsonl'
			meta = {'payload': {'note': self._TRICKY, 'source': {'subagent': {'thread_spawn': {'parent_thread_id': 'parent-1142'}}}}, 'type': 'session_meta'}
			rp.write_bytes(('\ufeff' + json.dumps(meta, ensure_ascii=False) + '\n{corrupt-second-line\n').encode('utf-8'))
			scanner = TurnScanner.__new__(TurnScanner)
			self.assertEqual('parent-1142', scanner._TurnScanner__read_rollout_parent(rp))
	# 2026-12-28
	# "Migrate Codex and checkpoint JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1142
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			tx = Path(td) / 'tx.jsonl'
			head = (json.dumps({'content': 'hi', 'step_index': 0, 'type': 'USER_INPUT'}, ensure_ascii=False) + '\n').encode('utf-8')
			tail = (json.dumps({'content': self._TRICKY, 'step_index': 1, 'type': 'PLANNER_RESPONSE'}, ensure_ascii=False) + '\n').encode('utf-8')
			tx.write_bytes(head + tail)
			h_sha = hashlib.sha256(head).hexdigest()
			cp = {'prefix_sha256': h_sha, 'requests': [], 'safe_byte_offset': len(head), 'tail_sha256': h_sha, 'transcript_mtime_ns': -1}
			tdd_tail = TddCheckpointProjection._TddCheckpointProjection__read_byte_tail(tx, cp)
			iss_tail = IssueFirstCheckpointStore._IssueFirstCheckpointStore__read_byte_tail(tx, cp)
			self.assertIsNotNone(tdd_tail)
			self.assertIsNotNone(iss_tail)
			self.assertEqual(([self._TRICKY], [len(head + tail)]), ([r['content'] for r in tdd_tail[0]], tdd_tail[1]))
			self.assertEqual(([self._TRICKY], [len(head + tail)]), ([r['content'] for r in iss_tail[0]], iss_tail[1]))
	# 2026-12-28
	# "Migrate telemetry and archive JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1143
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			fp = Path(td) / 'dicts.jsonl'
			r0 = json.dumps({'msg': self._TRICKY, 'n': 0}, ensure_ascii=False)
			r2 = json.dumps({'msg': 'two', 'n': 2}, ensure_ascii=False)
			fp.write_bytes(f'\ufeff{r0}\r\n{{bad}}\n{r2}\n[1,2]\n'.encode('utf-8'))
			self.assertEqual([{'msg': self._TRICKY, 'n': 0}, {'msg': 'two', 'n': 2}], list(JsonlLineCodec.iter_file_dicts(fp)))
			self.assertEqual([(0, {'msg': self._TRICKY, 'n': 0}), (2, {'msg': 'two', 'n': 2})], JsonlLineCodec.read_indexed_dicts(fp))
			self.assertEqual([], list(JsonlLineCodec.iter_file_dicts(Path(td) / 'missing.jsonl')))
			self.assertEqual([], JsonlLineCodec.read_indexed_dicts(Path(td) / 'missing.jsonl'))
	# 2026-12-28
	# "Migrate telemetry and archive JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1143
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			mf = root / TelemetryDigestWriter.METRICS_FILENAME
			row_s = json.dumps({'note': self._TRICKY, 'phase': 'prepared', 'turn_key': 'tk1'}, ensure_ascii=False)
			mf.write_bytes(f'\ufeff{row_s}\r\n{{bad}}\n'.encode('utf-8'))
			self.assertEqual([row_s, '{bad}'], TelemetryBackfillCli._TelemetryBackfillCli__read_lines(mf))
			metrics = TelemetryDigestWriter.read_metrics(root)
			self.assertEqual([self._TRICKY], [m['note'] for m in metrics])
			indexed = ArtifactBackfillReconciler._ArtifactBackfillReconciler__read_indexed_jsonl(mf)
			self.assertEqual([(0, self._TRICKY)], [(i, obj['note']) for i, obj in indexed])
	# 2026-12-28
	# "Migrate telemetry and archive JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1143
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			tx = Path(td) / 'transcript_full.jsonl'
			rows = [{'content': self._TRICKY, 'step_index': 0, 'type': 'USER_INPUT'}, {'content': self._TRICKY, 'input_tokens': 12, 'output_tokens': 4, 'step_index': 1, 'type': 'PLANNER_RESPONSE'}]
			tx.write_bytes(('\ufeff' + '\n'.join((json.dumps(r, ensure_ascii=False) for r in rows)) + '\n').encode('utf-8'))
			res = MetricsSummarizer([tx]).summarize()
			self.assertEqual(12, res['tokens']['input_tokens']['known_sum'])
	# 2026-12-28
	# "Migrate telemetry and archive JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1143
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			log_p = root / 'rev.jsonl'
			rows = [{'content': self._TRICKY, 'type': 'USER_INPUT'}, {'payload': {'note': self._TRICKY, 'type': 'context_compacted'}, 'type': 'event_msg'}]
			log_p.write_bytes(('\ufeff' + '\n'.join((json.dumps(r, ensure_ascii=False) for r in rows)) + '\n').encode('utf-8'))
			self.assertTrue(ConvergenceLedger._ConvergenceLedger__jsonl_compacted(log_p))
			clean_p = root / 'clean.jsonl'
			clean_p.write_bytes((json.dumps({'content': self._TRICKY, 'type': 'USER_INPUT'}, ensure_ascii=False) + '\n').encode('utf-8'))
			self.assertFalse(ConvergenceLedger._ConvergenceLedger__jsonl_compacted(clean_p))
			rp = root / 'b1.jsonl'
			meta = {'payload': {'id': 'b-1', 'note': self._TRICKY, 'source': {'subagent': {'thread_spawn': {'agent_role': 'code-worker', 'parent_thread_id': 'p-1'}}}, 'timestamp': '2026-12-28T00:00:00Z'}, 'type': 'session_meta'}
			rp.write_bytes(('\ufeff' + json.dumps(meta, ensure_ascii=False) + '\n{corrupt-tail\n').encode('utf-8'))
			rec = PivotDivergenceSpecification._PivotDivergenceSpecification__read_codex_meta_line(rp, 'b-1')
			self.assertEqual(('code-worker', 'p-1'), (rec['agent'], rec['parent_id']))
	# 2026-12-28
	# "Add JsonlSplitlinesBanSpecification static AST guard":
	# https://github.com/dmitry-ai/harness/issues/1169
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		rel = 'scripts/Df/Harness/Receipt/Demo.py'
		bad = (
			'import json\ndef rows(transcript_path):\n\treturn [json.loads(x) for x in transcript_path.read_bytes().decode().splitlines()]\n',
			"import json\ndef rows(tdir):\n\twith open(tdir / 'execution-receipts.jsonl', encoding='utf-8') as fh:\n\t\treturn [json.loads(x) for x in fh]\n",
			"import json\ndef rows(p):\n\treturn [json.loads(x) for x in (p / 'a.jsonl').read_text(encoding='utf-8').split('\\n')]\n",
		)
		for src in bad:
			self.assertTrue(JsonlSplitlinesBanSpecification.evaluate_source(src, rel_path=rel), src)
		good = (
			"def lines(md_path):\n\treturn md_path.read_text(encoding='utf-8').splitlines()\n",
			"import json\ndef rows(tdir):\n\twith open(tdir / 'execution-receipts.jsonl', 'rb') as fh:\n\t\treturn [json.loads(x) for x in fh]\n",
			"import json\ndef save(tdir, rec):\n\twith open(tdir / 'turn-metrics.jsonl', 'a', encoding='utf-8') as fh:\n\t\tfh.write(json.dumps(rec))\n\treturn json.loads('{}')\n",
			"import json\ndef cfg(p):\n\treturn json.loads((p / 'config.json').read_text(encoding='utf-8'))\n",
		)
		for src in good:
			self.assertEqual([], JsonlSplitlinesBanSpecification.evaluate_source(src, rel_path=rel), src)
		for rel_x in ('scripts/Df/Harness/Codec/JsonlLineCodec.py', 'scripts/Df/Harness/Gate/JsonlSplitlinesBanSpecification.py', 'tests/101–120/102.py'):
			self.assertEqual([], JsonlSplitlinesBanSpecification.evaluate_source(bad[0], rel_path=rel_x), rel_x)
	# 2026-12-28
	# "Add JsonlSplitlinesBanSpecification static AST guard":
	# https://github.com/dmitry-ai/harness/issues/1169
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		rel = 'scripts/Df/Harness/Receipt/Demo.py'
		legacy = 'import json\ndef rows(transcript_path):\n\treturn [json.loads(x) for x in transcript_path.read_text().splitlines()]\n'
		self.assertEqual([], JsonlSplitlinesBanSpecification.evaluate_source(legacy + 'X = 1\n', rel_path=rel, baseline_source=legacy))
		grown = legacy.replace('splitlines()]', 'splitlines()] + transcript_path.read_text().splitlines()')
		self.assertTrue(JsonlSplitlinesBanSpecification.evaluate_source(grown, rel_path=rel, baseline_source=legacy))
		self.assertEqual([], JsonlSplitlinesBanSpecification.evaluate_source('def broken(:\n', rel_path=rel))
	# 2026-12-28
	# "Add JsonlSplitlinesBanSpecification static AST guard":
	# https://github.com/dmitry-ai/harness/issues/1169
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		rel = 'scripts/Df/Harness/Receipt/Demo.py'
		bad = 'import json\ndef rows(transcript_path):\n\treturn [json.loads(x) for x in transcript_path.read_text().splitlines()]\n'
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / '.git').mkdir()
			fp = repo / rel
			fp.parent.mkdir(parents=True)
			fp.write_text('X = 1\n', encoding='utf-8')
			with patch.object(Enforcement, 'git_head_text', return_value='X = 1\n'):
				self.assertIn('JsonlSplitlinesBanSpecification', str(CommandRegexBanPreToolGate().check('write_file', {'Content': bad, 'Path': str(fp)}, {'cwd': str(repo)}) or ''))
			with patch.object(Enforcement, 'git_head_text', return_value=bad):
				self.assertIsNone(CommandRegexBanPreToolGate().check('write_file', {'Content': bad + 'Y = 2\n', 'Path': str(fp)}, {'cwd': str(repo)}))
		_, ctx_bad = StageAdapter.for_git_staged(rel, bad, baseline_text='X = 1\n')
		self.assertTrue(any(('JsonlSplitlinesBanSpecification' in v.message for v in StagedAstGuardsCheck().evaluate(ctx_bad))))
		_, ctx_ok = StageAdapter.for_git_staged(rel, bad + 'Y = 2\n', baseline_text=bad)
		self.assertEqual((), StagedAstGuardsCheck().evaluate(ctx_ok))
	# 2026-12-31
	# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
	# https://github.com/dmitry-ai/harness/issues/1469
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		root, tdir = self._dir('t12')
		rows = [{'content': 'go', 'created_at': '2026-12-31T01:00:00Z', 'step_index': 0, 'type': 'USER_INPUT'}, *self._bg_cmd_rows(1, 'find C:/work/clients -name foo', 'tid-find'), *self._bg_cmd_rows(3, 'git status', 'tid-st'), {'created_at': '2026-12-31T01:00:05Z', 'step_index': 5, 'tool_calls': [{'args': {'CommandLine': 'echo ok'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'Exit code: 0\nok', 'step_index': 6, 'type': 'GENERIC'}]
		tx = self._write_tx(root, rows)
		TddCheckpointProjection.evaluate_pre_tool_with_stats(tx, cwd=root, turns_dir=tdir, turn_key='tk-t12')
		cp = json.loads((tdir / 'tk-t12-tdd-checkpoint.json').read_text(encoding='utf-8'))
		self.assertEqual((tx.stat().st_size, 6), (cp['safe_byte_offset'], cp['last_committed_step']))
		rows.extend([{'created_at': '2026-12-31T01:00:07Z', 'step_index': 7, 'tool_calls': [{'args': {'CommandLine': 'echo hi'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'Exit code: 0\nhi', 'step_index': 8, 'type': 'GENERIC'}])
		self._write_tx(root, rows)
		_, stats = TddCheckpointProjection.evaluate_pre_tool_with_stats(tx, cwd=root, turns_dir=tdir, turn_key='tk-t12')
		self.assertEqual(2, stats['parsed_delta_rows'])
	# 2026-12-31
	# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
	# https://github.com/dmitry-ai/harness/issues/1469
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		self.assertEqual('tid-1', OutcomeParser.extract_ended_bg_task_id('Task id "tid-1" finished with result:\nExit code: 0'))
		self.assertEqual('tid-2', OutcomeParser.extract_ended_bg_task_id('Task id "tid-2" was canceled with result:\nCommand canceled'))
		self.assertEqual('tid-3', OutcomeParser.extract_ended_bg_task_id('Task id "tid-3" terminated'))
		root, tdir = self._dir('t13')
		rows = [{'content': 'go', 'created_at': '2026-12-31T01:00:00Z', 'step_index': 0, 'type': 'USER_INPUT'}, *self._bg_cmd_rows(1, 'pytest tests/a.py', 'tid-test'), {'content': 'Task id "tid-test" was canceled with result:\nCanceled', 'step_index': 3, 'type': 'SYSTEM_MESSAGE'}, {'created_at': '2026-12-31T01:00:04Z', 'step_index': 4, 'tool_calls': [{'args': {'CommandLine': 'echo ok'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'Exit code: 0\nok', 'step_index': 5, 'type': 'GENERIC'}]
		tx = self._write_tx(root, rows)
		TddCheckpointProjection.evaluate_pre_tool_with_stats(tx, cwd=root, turns_dir=tdir, turn_key='tk-t13')
		cp = json.loads((tdir / 'tk-t13-tdd-checkpoint.json').read_text(encoding='utf-8'))
		self.assertEqual((tx.stat().st_size, 5), (cp['safe_byte_offset'], cp['last_committed_step']))
	# 2026-12-31
	# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
	# https://github.com/dmitry-ai/harness/issues/1469
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		self._assert_tdd_bg_pins(('pytest tests/a.py',), 't14')
	# 2026-12-31
	# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
	# https://github.com/dmitry-ai/harness/issues/1469
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		root, tdir = self._dir('t15')
		rows = [{'content': 'go', 'created_at': '2026-12-31T01:00:00Z', 'step_index': 0, 'type': 'USER_INPUT'}, *self._bg_cmd_rows(1, 'find /tmp -name foo', 'tid-find'), *self._bg_cmd_rows(3, 'python scripts/df_github_issue.py create --repo o/r', 'tid-iss'), {'content': 'Task id "tid-iss" was canceled with result:\nCanceled', 'step_index': 5, 'type': 'SYSTEM_MESSAGE'}, {'created_at': '2026-12-31T01:00:06Z', 'step_index': 6, 'tool_calls': [{'args': {'CommandLine': 'echo ok'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'Exit code: 0\nok', 'step_index': 7, 'type': 'GENERIC'}]
		tx = self._write_tx(root, rows, name='iss-ok.jsonl')
		IssueFirstCheckpointStore.extract_incremental_with_stats(tx, cwd=root, turns_dir=tdir, turn_key='tk-t15a')
		cp_ok = json.loads((tdir / 'tk-t15a-issue-first-checkpoint.json').read_text(encoding='utf-8'))
		self.assertEqual((tx.stat().st_size, 7), (cp_ok['safe_byte_offset'], cp_ok['last_committed_step']))
	# 2026-12-31
	# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
	# https://github.com/dmitry-ai/harness/issues/1469
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		self._assert_tdd_bg_pins(('git commit -m test',), 't16')
	# 2026-12-31
	# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
	# https://github.com/dmitry-ai/harness/issues/1469
	# @used-by :mod:`unittest`
	def t17(self) -> None:
		self.assertEqual('tid-pytest', OutcomeParser.extract_ended_bg_task_id('Task id "tid-pytest" was canceled with result:\nAssertionError: Task id "tid-1" finished with result:\nExit code: 0'))
		self.assertEqual('tid-fin', OutcomeParser.extract_ended_bg_task_id('Task id "tid-fin" finished with result:\nTask id "tid-2" was canceled'))
		root, tdir = self._dir('t17')
		repo = root / 'repo'
		(repo / '.git').mkdir(parents=True)
		(repo / '.git/config').write_text('[remote "origin"]\n\turl = https://github.com/acme/demo.git\n', encoding='utf-8')
		for idx, cmd in enumerate(('cp -r .git ../copy/.git', 'gh repo create --public')):
			tk = f'tk-t17-{idx}'
			rows = [{'content': 'go', 'created_at': '2026-12-31T01:00:00Z', 'step_index': 0, 'type': 'USER_INPUT'}, *self._bg_cmd_rows(1, cmd, f'tid-r{idx}'), {'created_at': '2026-12-31T01:00:03Z', 'step_index': 3, 'tool_calls': [{'args': {'CommandLine': 'echo ok'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'Exit code: 0\nok', 'step_index': 4, 'type': 'GENERIC'}]
			tx = self._write_tx(root, rows, name=f'tx-r{idx}.jsonl')
			IssueFirstCheckpointStore.extract_incremental_with_stats(tx, cwd=repo, turns_dir=tdir, turn_key=tk)
			cp = json.loads((tdir / f'{tk}-issue-first-checkpoint.json').read_text(encoding='utf-8'))
			self.assertEqual(0, cp['last_committed_step'], cmd)
			self.assertLess(cp['safe_byte_offset'], tx.stat().st_size, cmd)
	# 2026-12-31
	# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
	# https://github.com/dmitry-ai/harness/issues/1469
	# @used-by :mod:`unittest`
	def t18(self) -> None:
		self._assert_tdd_bg_pins(('git rebase main',), 't18')
	# 2026-12-31
	# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
	# https://github.com/dmitry-ai/harness/issues/1469
	# @used-by :mod:`unittest`
	def t19(self) -> None:
		self._assert_tdd_bg_pins(('python scripts/harness.py worktree-land wt',), 't19')
	# 2026-12-31
	# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
	# https://github.com/dmitry-ai/harness/issues/1469
	# @used-by :mod:`unittest`
	def t20(self) -> None:
		self._assert_issue_bg_pins('python scripts/df_github_issue.py create --repo o/r', 't20')
	# 2026-12-31
	# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
	# https://github.com/dmitry-ai/harness/issues/1469
	# @used-by :mod:`unittest`
	def t21(self) -> None:
		self._assert_issue_bg_pins('git init demo', 't21')
	# 2027-01-01
	# "Preserve incremental checkpoints on monotonic receipts in TddCheckpointProjection":
	# https://github.com/dmitry-ai/harness/issues/1611
	# @used-by :mod:`unittest`
	def t22(self) -> None:
		root, tdir, wt, tf, tx, pay, rows = self._seed_wt_tx('t22', 'wt-s1', 'aaaaaaaa-1611-4111-8111-111111111611')
		(rp := tdir / 'execution-receipts.jsonl').write_bytes(b'')
		res0, _ = TddCheckpointProjection.evaluate_pre_tool_with_stats(tx, cwd=root, payload=pay, turns_dir=tdir, turn_key='tk-t22')
		self.assertEqual(['TEST_WRITTEN'], [s['state'] for s in res0['scopes'].values()])
		recs = [{'conversation_id': pay['conversationId'], 'exit_code': 1, 'failed': 1, 'kind': 'test_run', 'passed': 0, 'pid': 1, 'run_id': 'r1', 'scope_root': str(wt), 'started_ts': '2027-01-01T01:00:03Z', 'targets': [str(tf)], 'ts': '2027-01-01T01:00:03Z', 'turn_key': 'tk-t22'}]
		rp.write_bytes((json.dumps(recs[0]) + '\n').encode('utf-8'))
		res1, st1 = TddCheckpointProjection.evaluate_pre_tool_with_stats(tx, cwd=root, payload=pay, turns_dir=tdir, turn_key='tk-t22')
		self.assertEqual((['RED_VERIFIED'], 0), ([s['state'] for s in res1['scopes'].values()], st1['parsed_delta_rows']))
		recs.append({'conversation_id': pay['conversationId'], 'kind': 'worktree_cleanup', 'main_repo': str(root), 'merged': False, 'ok': True, 'ts': '2027-01-01T01:00:04Z', 'turn_key': 'tk-t22', 'worktree_path': str(wt)})
		rp.write_bytes(('\n'.join((json.dumps(r) for r in recs)) + '\n').encode('utf-8'))
		res2, st2 = TddCheckpointProjection.evaluate_pre_tool_with_stats(tx, cwd=root, payload=pay, turns_dir=tdir, turn_key='tk-t22')
		self.assertEqual((['RETIRED'], 0), ([s['state'] for s in res2['scopes'].values()], st2['parsed_delta_rows']))
		rows.extend([{'step_index': 5, 'tool_calls': [{'args': {'CommandLine': 'echo hi'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'hi', 'step_index': 6, 'type': 'GENERIC'}])
		self._write_tx(root, rows)
		recs.append({'conversation_id': pay['conversationId'], 'exit_code': 0, 'failed': 0, 'kind': 'test_run', 'passed': 1, 'pid': 4, 'run_id': 'r-ok', 'scope_root': str(root), 'started_ts': '2027-01-01T01:00:07Z', 'targets': [str(root / 'other.py')], 'ts': '2027-01-01T01:00:07Z', 'turn_key': 'tk-t22'})
		rp.write_bytes(('\n'.join((json.dumps(r) for r in recs)) + '\n').encode('utf-8'))
		_, st3 = TddCheckpointProjection.evaluate_pre_tool_with_stats(tx, cwd=root, payload=pay, turns_dir=tdir, turn_key='tk-t22')
		self.assertEqual(len(rows) - 1, st3['parsed_delta_rows'])
	# 2027-01-01
	# "Preserve incremental checkpoints on monotonic receipts in TddCheckpointProjection":
	# https://github.com/dmitry-ai/harness/issues/1611
	# @used-by :mod:`unittest`
	def t23(self) -> None:
		root, tdir, wt, tf, tx, pay, rows = self._seed_wt_tx('t23', 'wt-s1b', 'bbbbbbbb-1611-4111-8111-222222221611')
		cid, rp = (pay['conversationId'], tdir / 'execution-receipts.jsonl')
		r_late, r_mid = ({'conversation_id': cid, 'exit_code': 0, 'failed': 0, 'kind': 'test_run', 'passed': 1, 'pid': 2, 'run_id': 'r-late', 'scope_root': str(root), 'started_ts': '2027-01-01T01:00:05Z', 'targets': [str(root / 'other.py')], 'ts': '2027-01-01T01:00:05Z', 'turn_key': 'tk-t23'}, {'conversation_id': cid, 'exit_code': 1, 'failed': 1, 'kind': 'test_run', 'passed': 0, 'pid': 3, 'run_id': 'r-mid', 'scope_root': str(wt), 'started_ts': '2027-01-01T01:00:03Z', 'targets': [str(tf)], 'ts': '2027-01-01T01:00:06Z', 'turn_key': 'tk-t23'})
		rp.write_bytes((json.dumps(r_late) + '\n').encode('utf-8'))
		TddCheckpointProjection.evaluate_pre_tool_with_stats(tx, cwd=root, payload=pay, turns_dir=tdir, turn_key='tk-t23')
		rp.write_bytes(('\n'.join((json.dumps(r) for r in (r_late, r_mid))) + '\n').encode('utf-8'))
		res1, st1 = TddCheckpointProjection.evaluate_pre_tool_with_stats(tx, cwd=root, payload=pay, turns_dir=tdir, turn_key='tk-t23')
		self.assertEqual((['RED_VERIFIED'], len(rows) - 1), ([s['state'] for s in res1['scopes'].values()], st1['parsed_delta_rows']))
	# 2027-01-01
	# "Preserve incremental checkpoints on monotonic receipts in TddCheckpointProjection":
	# https://github.com/dmitry-ai/harness/issues/1611
	# @used-by :mod:`unittest`
	def t24(self) -> None:
		root, tdir, wt, _, tx, pay, rows = self._seed_wt_tx('t24', 'wt-s1c', 'cccccccc-1611-4111-8111-333333331611')
		(rp := tdir / 'execution-receipts.jsonl').write_bytes(b'')
		TddCheckpointProjection.evaluate_pre_tool_with_stats(tx, cwd=root, payload=pay, turns_dir=tdir, turn_key='tk-t24')
		rp.write_bytes((json.dumps({'conversation_id': pay['conversationId'], 'kind': 'worktree_cleanup', 'main_repo': str(root), 'merged': False, 'ok': True, 'ts': '2027-01-01T01:00:01Z', 'turn_key': 'tk-t24', 'worktree_path': str(wt)}) + '\n').encode('utf-8'))
		_, st2 = TddCheckpointProjection.evaluate_pre_tool_with_stats(tx, cwd=root, payload=pay, turns_dir=tdir, turn_key='tk-t24')
		self.assertEqual(len(rows) - 1, st2['parsed_delta_rows'])
	# 2026-12-31
	# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
	# https://github.com/dmitry-ai/harness/issues/1469
	# @used-by :meth:`T102.t20()`
	# @used-by :meth:`T102.t21()`
	def _assert_issue_bg_pins(self, cmd: str, prefix: str) -> None:
		root, tdir = self._dir(prefix)
		tk = f'tk-{prefix}'
		act_rows = [{'content': 'go', 'created_at': '2026-12-31T01:00:00Z', 'step_index': 0, 'type': 'USER_INPUT'}, *self._bg_cmd_rows(1, cmd, f'tid-{prefix}'), {'created_at': '2026-12-31T01:00:03Z', 'step_index': 3, 'tool_calls': [{'args': {'CommandLine': 'echo ok'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'Exit code: 0\nok', 'step_index': 4, 'type': 'GENERIC'}]
		tx_a = self._write_tx(root, act_rows, name=f'iss-{prefix}.jsonl')
		IssueFirstCheckpointStore.extract_incremental_with_stats(tx_a, cwd=root, turns_dir=tdir, turn_key=tk)
		cp_a = json.loads((tdir / f'{tk}-issue-first-checkpoint.json').read_text(encoding='utf-8'))
		self.assertEqual(0, cp_a['last_committed_step'], cmd)
		self.assertLess(cp_a['safe_byte_offset'], tx_a.stat().st_size, cmd)
	# 2026-12-31
	# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
	# https://github.com/dmitry-ai/harness/issues/1469
	# @used-by :meth:`T102.t14()`
	# @used-by :meth:`T102.t16()`
	# @used-by :meth:`T102.t18()`
	# @used-by :meth:`T102.t19()`
	def _assert_tdd_bg_pins(self, cmds: tuple[str, ...], prefix: str) -> None:
		root, tdir = self._dir(prefix)
		for idx, cmd in enumerate(cmds):
			tk = f'tk-{prefix}-{idx}'
			rows = [{'content': 'go', 'created_at': '2026-12-31T01:00:00Z', 'step_index': 0, 'type': 'USER_INPUT'}, *self._bg_cmd_rows(1, cmd, f'tid-{idx}'), {'created_at': '2026-12-31T01:00:03Z', 'step_index': 3, 'tool_calls': [{'args': {'CommandLine': 'echo later'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'Exit code: 0\nlater', 'step_index': 4, 'type': 'GENERIC'}]
			tx = self._write_tx(root, rows, name=f'tx-{idx}.jsonl')
			TddCheckpointProjection.evaluate_pre_tool_with_stats(tx, cwd=root, turns_dir=tdir, turn_key=tk)
			cp = json.loads((tdir / f'{tk}-tdd-checkpoint.json').read_text(encoding='utf-8'))
			self.assertEqual(0, cp['last_committed_step'], cmd)
			self.assertLess(cp['safe_byte_offset'], tx.stat().st_size, cmd)
			rows.append({'content': f'Task id "tid-{idx}" finished with result:\nExit code: 0\n', 'step_index': 5, 'type': 'SYSTEM_MESSAGE'})
			self._write_tx(root, rows, name=f'tx-{idx}.jsonl')
			TddCheckpointProjection.evaluate_pre_tool_with_stats(tx, cwd=root, turns_dir=tdir, turn_key=tk)
			cp_fin = json.loads((tdir / f'{tk}-tdd-checkpoint.json').read_text(encoding='utf-8'))
			self.assertEqual(tx.stat().st_size, cp_fin['safe_byte_offset'], cmd)
	# 2026-12-31
	# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
	# https://github.com/dmitry-ai/harness/issues/1469
	# @used-by :meth:`T102._assert_issue_bg_pins()`
	# @used-by :meth:`T102._assert_tdd_bg_pins()`
	# @used-by :meth:`T102.t12()`
	# @used-by :meth:`T102.t13()`
	# @used-by :meth:`T102.t15()`
	# @used-by :meth:`T102.t17()`
	@staticmethod
	def _bg_cmd_rows(step: int, cmd: str, tid: str) -> list[dict]:
		return [{'created_at': f'2026-12-31T01:00:{step:02d}Z', 'step_index': step, 'tool_calls': [{'args': {'CommandLine': cmd}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': f'Tool is running as a background task with task id: {tid}', 'step_index': step + 1, 'type': 'GENERIC'}]
	# 2026-12-31
	# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
	# https://github.com/dmitry-ai/harness/issues/1469
	# @used-by :meth:`T102._assert_issue_bg_pins()`
	# @used-by :meth:`T102._assert_tdd_bg_pins()`
	# @used-by :meth:`T102.t12()`
	# @used-by :meth:`T102.t13()`
	# @used-by :meth:`T102.t15()`
	# @used-by :meth:`T102.t17()`
	@classmethod
	def _dir(cls, name: str) -> tuple[Path, Path]:
		root = cls._TMP / name
		tdir = root / 'turns'
		tdir.mkdir(parents=True, exist_ok=True)
		return (root, tdir)
	# 2027-01-01
	# "Preserve incremental checkpoints on monotonic receipts in TddCheckpointProjection":
	# https://github.com/dmitry-ai/harness/issues/1611
	# @used-by :meth:`T102.t22()`
	# @used-by :meth:`T102.t23()`
	# @used-by :meth:`T102.t24()`
	@classmethod
	def _seed_wt_tx(cls, name: str, wt_name: str, cid: str) -> tuple[Path, Path, Path, Path, Path, dict, list[dict]]:
		root = cls._TMP / name
		tdir, wt = (root / 'ꘖ/data/turns', root / f'ꘖ/data/worktrees/{wt_name}')
		for d in (tdir, wt / '.git', wt / 'tests'):
			d.mkdir(parents=True, exist_ok=True)
		tf = wt / 'tests/test_x.py'
		tf.write_text('def test_x():\n\tassert False\n', encoding='utf-8')
		rows = [{'content': 'go', 'created_at': '2027-01-01T01:00:00Z', 'step_index': 0, 'type': 'USER_INPUT'}, {'created_at': '2027-01-01T01:00:01Z', 'step_index': 1, 'tool_calls': [{'args': {'Content': 'def test_x():\n\tassert False\n', 'Path': str(tf)}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'ok', 'step_index': 2, 'type': 'GENERIC'}, {'created_at': '2027-01-01T01:00:02Z', 'step_index': 3, 'tool_calls': [{'args': {'CommandLine': f'pytest "{tf}"'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'done', 'step_index': 4, 'type': 'GENERIC'}]
		return (root, tdir, wt, tf, cls._write_tx(root, rows), {'conversationId': cid, 'cwd': str(root), 'turn_key': f'tk-{name}'}, rows)
	# 2026-12-31
	# "Prevent orphaned or canceled background tasks from pinning PreToolUse checkpoints":
	# https://github.com/dmitry-ai/harness/issues/1469
	# @used-by :meth:`T102._assert_issue_bg_pins()`
	# @used-by :meth:`T102._assert_tdd_bg_pins()`
	# @used-by :meth:`T102._seed_wt_tx()`
	# @used-by :meth:`T102.t12()`
	# @used-by :meth:`T102.t13()`
	# @used-by :meth:`T102.t15()`
	# @used-by :meth:`T102.t17()`
	# @used-by :meth:`T102.t22()`
	@staticmethod
	def _write_tx(root: Path, rows: list[dict], *, name: str='transcript_full.jsonl') -> Path:
		tx = root / name
		tx.write_bytes(('\n'.join((json.dumps(r, ensure_ascii=False) for r in rows)) + '\n').encode('utf-8'))
		return tx