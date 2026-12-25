# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Eliminate quadratic PreToolUse trace indexing via append-only journal and shared span reader": https://github.com/dmitry-ai/harness/issues/835
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import builtins
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
import uuid
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# 2026-12-25 "Short-circuit loose Git blobs in TracePayloadCompactor via O(1) filesystem lookup": https://github.com/dmitry-ai/harness/issues/921
from Df.Harness.Hook.TracePayloadCompactor import TracePayloadCompactor
# @used-by :func:`_build_mixed_transcript()`
# @used-by :meth:`PretoolTraceO1JournalTests.test_05_linked_worktree_under_agent_dir_still_enforces_issue_first()`
def _init_repo(repo: Path) -> None:
	git_exe = TracePayloadCompactor.system_git_exe()
	repo.mkdir(parents=True, exist_ok=True)
	subprocess.run([git_exe, '--no-optional-locks', 'init', '-b', 'main', str(repo)], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
	subprocess.run([git_exe, '--no-optional-locks', '-C', str(repo), 'remote', 'add', 'origin', 'https://github.com/acme/demo.git'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
# @used-by :meth:`PretoolTraceO1JournalTests.test_01_non_write_and_scratch_calls_open_transcript_zero_times()`
# @used-by :meth:`PretoolTraceO1JournalTests.test_02_cold_code_call_uses_shared_span_reader_append_journal_and_segment_cache()`
def _build_mixed_transcript(base: Path, *, pairs: int=80) -> tuple[Path, Path, Path, Path]:
	proj = base / 'proj'
	turns_dir = proj / '\ua616/data/turns'
	turns_dir.mkdir(parents=True, exist_ok=True)
	repo = proj / 'code'
	_init_repo(repo)
	cid = str(uuid.uuid4())
	tpath = base / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
	tpath.parent.mkdir(parents=True, exist_ok=True)
	issue_json = json.dumps({'action': 'create', 'html_url': 'https://github.com/acme/demo/issues/7', 'number': 7, 'ok': True, 'repo': 'acme/demo', 'state': 'open', 'verified': True})
	big_body = 'x = "' + ('a' * 800) + '"\n'
	rows: list[dict] = [
		{'content': 'Turn 0', 'step_index': 0, 'type': 'USER_INPUT'},
		{'content': 'Done turn 0.', 'step_index': 1, 'type': 'PLANNER_RESPONSE'},
		{'content': 'Fix https://github.com/acme/demo/issues/7', 'step_index': 2, 'type': 'USER_INPUT'},
		{'step_index': 3, 'tool_calls': [{'args': {'CommandLine': 'python scripts/df_github_issue.py create --repo acme/demo --title "Bug" --body-file b.md'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'},
		{'content': f'Command exited with code 0.\n{issue_json}\n', 'step_index': 4, 'type': 'GENERIC'},
	]
	step = 5
	for i in range(pairs):
		body = big_body if 0 == i % 2 else f'v = {i}\n'
		rows.append({'step_index': step, 'tool_calls': [{'args': {'Content': body, 'Path': str(repo / f'src/m_{i}.py')}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'})
		rows.append({'content': 'Created file.', 'step_index': step + 1, 'type': 'GENERIC'})
		step += 2
	tpath.write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in rows)), encoding='utf-8')
	return (proj, repo, tpath, turns_dir / f'{cid}-trace-index.json')
# @used-by :mod:`unittest`
class PretoolTraceO1JournalTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_non_write_and_scratch_calls_open_transcript_zero_times(self) -> None:
		from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
		from Df.Harness.lib import hook_trace_cache as htc
		htc.dfh_clear_in_process_trace_cache()
		with tempfile.TemporaryDirectory() as td:
			proj, _, tpath, _ = _build_mixed_transcript(Path(td).resolve(), pairs=30)
			target_key = os.path.normcase(str(tpath.resolve()))
			opens = [0]
			real_open = builtins.open
			# @used-by :meth:`PretoolTraceO1JournalTests.test_01_non_write_and_scratch_calls_open_transcript_zero_times()`
			def _spy_open(file, *args, **kwargs):
				try:
					if os.path.normcase(str(Path(file).resolve())) == target_key:
						opens[0] += 1
				except (OSError, TypeError, ValueError):
					pass
				return real_open(file, *args, **kwargs)
			payload = {'cwd': str(proj), 'transcriptPath': str(tpath)}
			with patch('builtins.open', side_effect=_spy_open):
				self.assertIsNone(IssueFirstPreToolEvaluator('read_file', {'Path': str(proj / 'code/src/m_0.py')}, payload).evaluate())
				self.assertIsNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': 'git --no-optional-locks status'}, payload).evaluate())
				self.assertIsNone(IssueFirstPreToolEvaluator('write_file', {'Content': 'draft\n', 'Path': str(proj / '\ua616/data/scratch/note.md')}, payload).evaluate())
				self.assertIsNone(IssueFirstPreToolEvaluator('write_file', {'Content': 'kb\n', 'Path': str(proj / '\ua616/KB/note.md')}, payload).evaluate())
				self.assertIsNone(IssueFirstPreToolEvaluator('write_file', {'Content': 'cont\n', 'Path': str(proj / '\ua616/data/continuation.md')}, payload).evaluate())
			self.assertEqual(0, opens[0])
	# @used-by :mod:`unittest`
	def test_02_cold_code_call_uses_shared_span_reader_append_journal_and_segment_cache(self) -> None:
		from Df.Harness.Hook.TraceEventCache import TraceEventCache
		from Df.Harness.Hook.TracePayloadCompactor import TracePayloadCompactor
		from Df.Harness.Hook.TraceStepJournal import TraceStepJournal
		from Df.Harness.Hook.TranscriptSpanReader import TranscriptSpanReader
		from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		from Df.Harness.lib import hook_trace_cache as htc
		with tempfile.TemporaryDirectory() as td:
			proj, repo, tpath, idx_path = _build_mixed_transcript(Path(td).resolve(), pairs=80)
			htc.dfh_clear_in_process_trace_cache()
			TraceEventCache(tpath, cwd=proj).run()
			base_before = idx_path.read_bytes()
			jpath = TraceStepJournal.journal_path(idx_path)
			with tpath.open('a', encoding='utf-8') as fh:
				fh.write(json.dumps({'step_index': 200, 'tool_calls': [{'args': {'Content': 'y = 2\n', 'Path': str(repo / 'tests/test_new.py')}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'}) + '\n')
				fh.write(json.dumps({'content': 'Created file.', 'step_index': 201, 'type': 'GENERIC'}) + '\n')
			htc.dfh_clear_in_process_trace_cache()
			target_key = os.path.normcase(str(tpath.resolve()))
			opens = [0]
			real_open = builtins.open
			# @used-by :meth:`PretoolTraceO1JournalTests.test_02_cold_code_call_uses_shared_span_reader_append_journal_and_segment_cache()`
			def _spy_open(file, *args, **kwargs):
				try:
					if os.path.normcase(str(Path(file).resolve())) == target_key:
						opens[0] += 1
				except (OSError, TypeError, ValueError):
					pass
				return real_open(file, *args, **kwargs)
			with patch('builtins.open', side_effect=_spy_open), patch.object(TracePayloadCompactor, 'compact_tool_calls', wraps=TracePayloadCompactor.compact_tool_calls) as spy_cmp, patch.object(EventsExtractor, 'antigravity_segment_is_interrupted', wraps=EventsExtractor.antigravity_segment_is_interrupted) as spy_seg:
				with TranscriptSpanReader.session():
					if_events, reqs = IssueFirstPreToolEvaluator.extract_antigravity_events(tpath, cwd=proj)
					tdd_events = EventsExtractor(tpath, cwd=proj).extract()
			self.assertLessEqual(opens[0], 2)
			self.assertEqual(base_before, idx_path.read_bytes())
			self.assertTrue(jpath.is_file())
			self.assertLessEqual(jpath.stat().st_size, 4096)
			self.assertEqual(1, spy_cmp.call_count)
			self.assertEqual(1, spy_seg.call_count)
			self.assertEqual(1, len(reqs))
			self.assertTrue(any(('issue_action' == e.get('kind') for e in if_events)))
			self.assertTrue(any(('file_write' == e.get('kind') for e in tdd_events)))
	# @used-by :mod:`unittest`
	def test_03_trace_step_journal_compacts_at_threshold_and_recovers_truncated_tail(self) -> None:
		from Df.Harness.Hook.TraceEventCache import TraceEventCache
		from Df.Harness.Hook.TracePayloadCompactor import TracePayloadCompactor
		from Df.Harness.Hook.TraceStepJournal import TraceStepJournal
		from Df.Harness.lib import hook_trace_cache as htc
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			(proj / '\ua616/data/turns').mkdir(parents=True)
			cid = str(uuid.uuid4())
			tpath = base / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
			tpath.parent.mkdir(parents=True)
			tpath.write_text(json.dumps({'content': 'Start', 'step_index': 0, 'type': 'USER_INPUT'}) + '\n', encoding='utf-8')
			htc.dfh_clear_in_process_trace_cache()
			_, st0 = TraceEventCache(tpath, cwd=proj, return_stats=True).run()
			idx_path = Path(st0['index_path'])
			jpath = TraceStepJournal.journal_path(idx_path)
			with tpath.open('a', encoding='utf-8') as fh:
				for i in range(1, 250):
					fh.write(json.dumps({'step_index': i, 'tool_calls': [{'args': {'Content': f'a={i}\n', 'Path': str(proj / 'a.py')}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'}) + '\n')
			htc.dfh_clear_in_process_trace_cache()
			rows_pre = TraceEventCache(tpath, cwd=proj).run()
			self.assertEqual(250, len(rows_pre))
			self.assertTrue(jpath.is_file())
			with jpath.open('ab') as jfh:
				jfh.write(b'{"truncated": true\n')
			with tpath.open('a', encoding='utf-8') as fh:
				fh.write(json.dumps({'content': 'Compact trigger', 'step_index': 250, 'type': 'GENERIC'}) + '\n')
			htc.dfh_clear_in_process_trace_cache()
			with patch.object(TracePayloadCompactor, 'compact_tool_calls', wraps=TracePayloadCompactor.compact_tool_calls) as spy_cmp:
				rows_post, st_post = TraceEventCache(tpath, cwd=proj, return_stats=True).run()
			self.assertTrue(st_post['cache_hit'])
			self.assertEqual(251, len(rows_post))
			self.assertFalse(jpath.exists())
			self.assertEqual(0, spy_cmp.call_count)
			saved = json.loads(idx_path.read_text(encoding='utf-8'))
			self.assertEqual(251, len(saved['rows']))
	# @used-by :mod:`unittest`
	def test_04_transcript_span_reader_closes_descriptors_on_exit(self) -> None:
		from Df.Harness.Hook.TranscriptSpanReader import TranscriptSpanReader
		with tempfile.TemporaryDirectory() as td:
			tpath = Path(td).resolve() / 'transcript_full.jsonl'
			r0 = (json.dumps({'content': 'alpha', 'step_index': 0}) + '\n').encode('utf-8')
			r1 = (json.dumps({'content': 'beta', 'step_index': 1}) + '\n').encode('utf-8')
			tpath.write_bytes(r0 + r1)
			with TranscriptSpanReader.session():
				self.assertEqual('alpha', TranscriptSpanReader.read_field(tpath, 'content', 0, len(r0)))
				self.assertEqual('beta', TranscriptSpanReader.read_field(tpath, 'content', len(r0), len(r1)))
			tpath.unlink()
			self.assertFalse(tpath.exists())
	# @used-by :mod:`unittest`
	def test_05_linked_worktree_under_agent_dir_still_enforces_issue_first(self) -> None:
		from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
		from Df.Harness.lib import hook_trace_cache as htc
		htc.dfh_clear_in_process_trace_cache()
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			wt = proj / '\ua616/data/worktrees/wt-check'
			_init_repo(wt)
			cid = str(uuid.uuid4())
			tpath = base / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
			tpath.parent.mkdir(parents=True)
			tpath.write_text(json.dumps({'content': 'Edit code', 'step_index': 0, 'type': 'USER_INPUT'}) + '\n', encoding='utf-8')
			err = IssueFirstPreToolEvaluator('write_file', {'Content': 'x = 1\n', 'Path': str(wt / 'src/app.py')}, {'cwd': str(proj), 'transcriptPath': str(tpath)}).evaluate()
			self.assertIsNotNone(err)
			self.assertIn('ISSUE-FIRST-GATE', str(err))
	# @used-by :mod:`unittest`
	def test_06_journal_prevents_concurrent_overlap_and_heals_corrupt_tail(self) -> None:
		from Df.Harness.Hook.TraceEventCache import TraceEventCache
		from Df.Harness.Hook.TraceStepJournal import TraceStepJournal
		from Df.Harness.lib import hook_trace_cache as htc
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			(proj / '\ua616/data/turns').mkdir(parents=True)
			cid = str(uuid.uuid4())
			tpath = base / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
			tpath.parent.mkdir(parents=True)
			tpath.write_text(json.dumps({'content': 'Init', 'step_index': 0, 'type': 'USER_INPUT'}) + '\n', encoding='utf-8')
			htc.dfh_clear_in_process_trace_cache()
			_, st0 = TraceEventCache(tpath, cwd=proj, return_stats=True).run()
			idx_path = Path(st0['index_path'])
			jpath = TraceStepJournal.journal_path(idx_path)
			off0 = tpath.stat().st_size
			r1 = {'content': 'One', 'step_index': 1, 'type': 'GENERIC'}
			with tpath.open('a', encoding='utf-8') as fh:
				fh.write(json.dumps(r1) + '\n')
			htc.dfh_clear_in_process_trace_cache()
			TraceEventCache(tpath, cwd=proj).run()
			r2 = {'content': 'Two', 'step_index': 2, 'type': 'GENERIC'}
			with tpath.open('a', encoding='utf-8') as fh:
				fh.write(json.dumps(r2) + '\n')
			with open(tpath, 'rb') as fh:
				TraceStepJournal.append_delta(idx_path, fh, str(tpath), off0, tpath.stat().st_size, [r1, r2], [r1, r2], 0, to_entry=htc._to_index_entry, read_slice_sha256=htc._read_slice_sha256, replace_bytes=htc.dfh_replace_bytes)
			with jpath.open('ab') as jfh:
				jfh.write(b'{"broken": true\n')
			htc.dfh_clear_in_process_trace_cache()
			rows_healed = TraceEventCache(tpath, cwd=proj).run()
			self.assertEqual([0, 1, 2], [int(r['step_index']) for r in rows_healed])
			htc.dfh_clear_in_process_trace_cache()
			rows_again, st_again = TraceEventCache(tpath, cwd=proj, return_stats=True).run()
			self.assertTrue(st_again['cache_hit'])
			self.assertEqual(0, st_again['parsed_bytes'])
			self.assertEqual([0, 1, 2], [int(r['step_index']) for r in rows_again])
			loaded = htc.dfh_load_disk_index(idx_path)
			self.assertEqual([0, 1, 2], [int(r['step_index']) for r in (loaded or {}).get('rows') or ()])
	# 2026-12-25 "Short-circuit loose Git blobs in TracePayloadCompactor via O(1) filesystem lookup": https://github.com/dmitry-ai/harness/issues/921
	# @used-by :mod:`unittest`
	def test_07_trace_payload_compactor_resolves_worktree_commondir_loose_blobs_without_spawning_git(self) -> None:
		from Df.Harness.Hook.TracePayloadCompactor import TracePayloadCompactor
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			common_git = base / 'main/.git'
			wt_git_meta = common_git / 'worktrees/wt-1'
			wt_git_meta.mkdir(parents=True)
			(wt_git_meta / 'commondir').write_text('../..\n', encoding='utf-8')
			wt = base / 'wt-1'
			wt.mkdir()
			(wt / '.git').write_text(f'gitdir: {wt_git_meta.as_posix()}\n', encoding='utf-8')
			body = 'v = "' + ('z' * 700) + '"\n'
			raw = body.encode('utf-8')
			sha = hashlib.sha1(f'blob {len(raw)}\0'.encode('ascii') + raw).hexdigest()
			obj_p = common_git / 'objects' / sha[:2] / sha[2:]
			obj_p.parent.mkdir(parents=True)
			obj_p.write_bytes(b'loose')
			crlf_tcs = [{'args': {'Content': body.replace('\n', '\r\n'), 'Path': str(wt / 'a.py')}, 'name': 'write_file'}]
			with patch('subprocess.run', side_effect=AssertionError('loose blob must not spawn git')):
				out, chg = TracePayloadCompactor.compact_tool_calls(crlf_tcs, {}, {}, wt)
			self.assertTrue(chg)
			self.assertTrue(out[0]['args']['Content']['git_committed'])
			(wt / '.git').write_text('gitdir: \0broken\n', encoding='utf-8')
			with patch('subprocess.run', side_effect=OSError('no git')):
				out_bad, _ = TracePayloadCompactor.compact_tool_calls(crlf_tcs, {}, {}, wt)
			self.assertFalse(out_bad[0]['args']['Content']['git_committed'])
			fake_shim = base / 'primary_checkout/scripts/shim'
			fake_shim.mkdir(parents=True)
			(fake_shim.parent / 'git_shim.py').write_text('# shim\n', encoding='utf-8')
			(fake_shim / ('git.exe' if 'nt' == os.name else 'git')).write_bytes(b'MZ')
			inj = f'"{fake_shim}"{os.pathsep}.{os.pathsep}' + os.environ.get('PATH', '')
			old_cwd = os.getcwd()
			try:
				os.chdir(fake_shim)
				with patch.dict(os.environ, {'PATH': inj}):
					resolved = TracePayloadCompactor.system_git_exe()
			finally:
				os.chdir(old_cwd)
			self.assertNotEqual('shim', Path(resolved).parent.name.lower())
			self.assertNotEqual('.\\git.exe', resolved.lower())
if '__main__' == __name__:
	unittest.main()