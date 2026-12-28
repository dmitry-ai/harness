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
from Df.Harness.Tdd.TddCheckpointProjection import TddCheckpointProjection
from Df.Harness.lib.codex_trace import SUBAGENT_PARENT_CACHE, _parse_codex_rollout_rows
from pathlib import Path
# 2026-12-28
# "Add JsonlSplitlinesBanSpecification static AST guard":
# https://github.com/dmitry-ai/harness/issues/1169
from unittest.mock import patch
import hashlib
import json
import tempfile
import unittest
# 2026-12-28
# "Migrate Codex and checkpoint JSONL readers to JsonlLineCodec":
# https://github.com/dmitry-ai/harness/issues/1142
class T102(unittest.TestCase):
	_TRICKY = 'a\x85b\x1ec\u2028d\u2029e\rf'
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
		for rel_x in ('scripts/Df/Harness/Codec/JsonlLineCodec.py', 'scripts/Df/Harness/Gate/JsonlSplitlinesBanSpecification.py', 'tests/101\u2013120/102.py'):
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