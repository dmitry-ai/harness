# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_CID = '33333333-4444-4555-8666-777777777777'
# @used-by :meth:`CompactionSha256RecoveryTests.test_01_unchanged_pre_checkpoint_file_auto_verified_after_recover_checkpoint()`
# @used-by :meth:`CompactionSha256RecoveryTests.test_02_modified_or_deleted_file_after_checkpoint_still_blocks_evicted_citations()`
# @used-by :meth:`CompactionSha256RecoveryTests.test_04_r1_no_circular_self_hash_multi_checkpoint_baseline_unreread_analysis_and_file_uri_decoding()`
# @used-by :meth:`CompactionSha256RecoveryTests.test_04b_r1_file_uri_decoding_and_v1_active_worktrees()`
# @used-by :meth:`CompactionSha256RecoveryTests.test_05_r2_post_allow_digest_isolation_subdir_scanner_exclusion_multi_cp_and_v1_root()`
def _make_fake_ops(root: Path, pre_reads: list[str], evicted: list[str], *, last_cp: int=5, post_writes: list[str] | None=None) -> tuple[dict, dict]:
	turn = {
		'turn_id': 't0',
		'start_step': 0,
		'owned': True,
		'aborted': False,
		'requests': [{'id': 'r1', 'native_step': 0, 'text': 'Verify compaction'}],
		'compaction': {
			'occurred': True,
			'checkpoint_steps': [last_cp],
			'last_checkpoint_step': last_cp,
			'pre_checkpoint_tool_steps': [1],
			'pre_checkpoint_read_files': list(pre_reads),
			'post_checkpoint_read_files': [],
			'post_checkpoint_written_files': list(post_writes or ()),
			'evicted_unreread_files': list(evicted),
			'pre_checkpoint_records': [{'step': 1, 'tools': ['read_file'], 'outputs': ['primary source text']}],
			'recovered_in_trace': False,
		},
	}
	native = {'primary': True, 'platform': 'antigravity', 'conversation_id': _CID, 'native_backend': str(root / 'ag'), 'backend': str(root / 'ag'), 'active_turn_id': 't0', 'turns': [turn]}
	ops = {'native': lambda *_a, **_k: native, 'key': lambda _n, _t: 'k-sha256', 'now': lambda: '2026-12-21T18:30:00Z'}
	return (turn, ops)
# 2026-12-21 "Implement SHA-256 COMPACT-1 verification and live active_worktrees diagnostics": https://github.com/dmitry-ai/harness/issues/806
# @used-by :mod:`unittest`
class CompactionSha256RecoveryTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_unchanged_pre_checkpoint_file_auto_verified_after_recover_checkpoint(self) -> None:
		from Df.Harness.lib import completion_checks as cchk, completion_compaction as cc, completion_recovery as cr
		from Df.Harness.lib.path_resolve import dfh_project_paths
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '\ua616/data/turns').mkdir(parents=True)
			src = root / 'source/brief.md'
			src.parent.mkdir(parents=True)
			src.write_text('# Brief\nExact metric 9182.\n', encoding='utf-8')
			pp = dfh_project_paths(root, exact_root=True)
			from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
			self.assertEqual('allow', PreToolRegistry().run('read_file', {'Path': str(src)}, {'cwd': str(root), 'conversationId': _CID}, record_stall=False)['decision'])
			turn, ops = _make_fake_ops(root, [str(src)], [str(src)])
			folder_fn = lambda r: r / '\ua616/data/turns'
			read_fn = lambda p: json.loads(p.read_text(encoding='utf-8'))
			st_before = cc.dfh_compaction_status(root, 'k-sha256', turn, folder_fn=folder_fn, read_fn=read_fn, is_deliv_fn=lambda _p, _r: False)
			self.assertFalse(st_before['verified'])
			self.assertEqual([str(src)], st_before['evicted_unreread_files'])
			self.assertEqual([], st_before['unchanged_verified_files'])
			self.assertEqual([str(src)], cc.dfh_find_evicted_cited_files(root, pp, 'k-sha256', st_before, 'See [brief.md](source/brief.md).'))
			dry = cr.dfh_recover_checkpoint(root, _CID, dry_run=True, ops=ops)
			self.assertTrue(dry['dry_run'])
			self.assertEqual(1, dry['compaction_check']['evicted_unreread_count'])
			rec = cr.dfh_recover_checkpoint(root, _CID, dry_run=False, ops=ops)
			self.assertTrue(rec['compaction_check']['verified'])
			self.assertEqual(0, rec['compaction_check']['evicted_unreread_count'])
			self.assertEqual(1, rec['compaction_check']['unchanged_verified_count'])
			self.assertEqual([str(src)], rec['unchanged_verified_files'])
			receipt = read_fn(root / rec['recovery_file'])
			self.assertIn('source/brief.md', receipt['file_hashes'])
			st_after = cc.dfh_compaction_status(root, 'k-sha256', turn, folder_fn=folder_fn, read_fn=read_fn, is_deliv_fn=lambda _p, _r: False)
			self.assertTrue(st_after['verified'])
			self.assertEqual([], st_after['evicted_unreread_files'])
			self.assertEqual([str(src)], st_after['unchanged_verified_files'])
			self.assertEqual([], cc.dfh_find_evicted_cited_files(root, pp, 'k-sha256', st_after, 'See [brief.md](source/brief.md).'))
			gate_val = {'readiness_check': {'gate_id': 'evicted_citations', 'cited_files': [str(src)]}, 'compaction_check': st_after}
			self.assertTrue(cchk.dfh_gate_resolved(root, turn, gate_val))
	# @used-by :mod:`unittest`
	def test_02_modified_or_deleted_file_after_checkpoint_still_blocks_evicted_citations(self) -> None:
		from Df.Harness.lib import completion_checks as cchk, completion_compaction as cc, completion_recovery as cr
		from Df.Harness.lib.path_resolve import dfh_project_paths
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '\ua616/data/turns').mkdir(parents=True)
			src = root / 'source/brief.md'
			gone = root / '\ua616/KB/note.md'
			src.parent.mkdir(parents=True)
			gone.parent.mkdir(parents=True)
			src.write_text('# Brief v1\n', encoding='utf-8')
			gone.write_text('# Note v1\n', encoding='utf-8')
			pp = dfh_project_paths(root, exact_root=True)
			from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
			reg = PreToolRegistry()
			self.assertEqual('allow', reg.run('read_file', {'Path': str(src)}, {'cwd': str(root), 'conversationId': _CID}, record_stall=False)['decision'])
			self.assertEqual('allow', reg.run('read_file', {'Path': str(gone)}, {'cwd': str(root), 'conversationId': _CID}, record_stall=False)['decision'])
			turn, ops = _make_fake_ops(root, [str(src), str(gone)], [str(src), str(gone)])
			folder_fn = lambda r: r / '\ua616/data/turns'
			read_fn = lambda p: json.loads(p.read_text(encoding='utf-8'))
			cr.dfh_recover_checkpoint(root, _CID, dry_run=False, ops=ops)
			src.write_text('# Brief v2 modified on disk\n', encoding='utf-8')
			gone.unlink()
			st_mod = cc.dfh_compaction_status(root, 'k-sha256', turn, folder_fn=folder_fn, read_fn=read_fn, is_deliv_fn=lambda _p, _r: False)
			self.assertEqual([str(src), str(gone)], st_mod['evicted_unreread_files'])
			self.assertEqual([], st_mod['unchanged_verified_files'])
			cited = cc.dfh_find_evicted_cited_files(root, pp, 'k-sha256', st_mod, 'See [brief.md](source/brief.md) and [note.md](\ua616/KB/note.md).')
			self.assertEqual([str(src), str(gone)], cited)
			gate_val = {'readiness_check': {'gate_id': 'evicted_citations', 'cited_files': [str(src)]}, 'compaction_check': st_mod}
			self.assertFalse(cchk.dfh_gate_resolved(root, turn, gate_val))
			rec_again = cr.dfh_recover_checkpoint(root, _CID, dry_run=False, ops=ops)
			self.assertEqual(2, rec_again['compaction_check']['evicted_unreread_count'])
			self.assertEqual([], rec_again['unchanged_verified_files'])
	# @used-by :mod:`unittest`
	def test_03_stale_receipt_written_files_and_verifier_edge_cases(self) -> None:
		from Df.Harness.Completion.CompactionHashVerifier import CompactionHashVerifier
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			doc = root / 'source/spec.md'
			doc.parent.mkdir(parents=True)
			doc.write_text('Spec v1\n', encoding='utf-8')
			sha = CompactionHashVerifier.hash_file(doc)
			self.assertIsNotNone(sha)
			self.assertIsNone(CompactionHashVerifier.hash_file(root / 'missing.md'))
			self.assertIsNone(CompactionHashVerifier.hash_file(doc.parent))
			stale_rc = {'covered_checkpoint_step': 3, 'file_hashes': {'source/spec.md': sha}}
			rem_stale, ok_stale = CompactionHashVerifier.verify_evicted_files(root, [str(doc)], receipt=stale_rc, last_checkpoint_step=9)
			self.assertEqual([str(doc)], rem_stale)
			self.assertEqual([], ok_stale)
			fresh_rc = {'covered_checkpoint_step': 9, 'file_hashes': {}}
			idx_payload = {'covered_checkpoint_step': 9, 'file_index': [{'path': 'source/spec.md', 'sha256': sha}]}
			rem_idx, ok_idx = CompactionHashVerifier.verify_evicted_files(root, [str(doc)], receipt=fresh_rc, index_payload=idx_payload, last_checkpoint_step=9)
			self.assertEqual([], rem_idx)
			self.assertEqual([str(doc)], ok_idx)
			rem_wr, ok_wr = CompactionHashVerifier.verify_evicted_files(root, [str(doc)], post_writes=[str(doc)], receipt=fresh_rc, index_payload=idx_payload, last_checkpoint_step=9)
			self.assertEqual([str(doc)], rem_wr)
			self.assertEqual([], ok_wr)
	# @used-by :mod:`unittest`
	def test_04_r1_no_circular_self_hash_multi_checkpoint_baseline_unreread_analysis_and_file_uri_decoding(self) -> None:
		from Df.Harness.Gate.BulkSourceReadGate import BulkSourceReadGate
		from Df.Harness.Git.ActiveWorktreeLocator import ActiveWorktreeLocator
		from Df.Harness.lib import completion_compaction as cc, completion_recovery as cr
		from Df.Harness.lib.path_resolve import dfh_project_paths
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '\ua616/data/turns').mkdir(parents=True)
			untracked = root / 'source/no baseline.md'
			tracked = root / 'source/tracked.md'
			untracked.parent.mkdir(parents=True)
			untracked.write_text('No pre-read baseline\n', encoding='utf-8')
			tracked.write_text('Tracked v1\n', encoding='utf-8')
			from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
			self.assertEqual('allow', PreToolRegistry().run('read_file', {'Path': str(tracked)}, {'cwd': str(root), 'conversationId': _CID}, record_stall=False)['decision'])
			tracked.write_text('Tracked v2 mutated before recover\n', encoding='utf-8')
			turn, ops = _make_fake_ops(root, [str(untracked), str(tracked)], [str(untracked), str(tracked)])
			rec1 = cr.dfh_recover_checkpoint(root, _CID, dry_run=False, ops=ops)
			self.assertEqual([], rec1['unchanged_verified_files'])
			self.assertEqual(2, rec1['compaction_check']['evicted_unreread_count'])
			clean_doc = root / 'source/clean.md'
			clean_doc.write_text('Clean v1\n', encoding='utf-8')
			self.assertEqual('allow', PreToolRegistry().run('read_file', {'Path': str(clean_doc)}, {'cwd': str(root), 'conversationId': _CID}, record_stall=False)['decision'])
			turn2, ops2 = _make_fake_ops(root, [str(clean_doc)], [str(clean_doc)], last_cp=5, post_writes=[str(root / 'draft.md')])
			rec_c1 = cr.dfh_recover_checkpoint(root, _CID, dry_run=False, ops=ops2)
			self.assertEqual([str(clean_doc)], rec_c1['unchanged_verified_files'])
			folder_fn = lambda r: r / '\ua616/data/turns'
			read_fn = lambda p: json.loads(p.read_text(encoding='utf-8'))
			st_deliv = cc.dfh_compaction_status(root, 'k-sha256', turn2, folder_fn=folder_fn, read_fn=read_fn, is_deliv_fn=lambda p, _r: p.endswith('/draft.md'))
			self.assertTrue(st_deliv['verified'], st_deliv)
			self.assertEqual([], st_deliv['unreread_analysis_sources'])
			clean_doc.write_text('Clean v2 mutated before cp2\n', encoding='utf-8')
			turn2['compaction']['checkpoint_steps'] = [5, 12]
			turn2['compaction']['last_checkpoint_step'] = 12
			rec_c2 = cr.dfh_recover_checkpoint(root, _CID, dry_run=False, ops=ops2)
			self.assertEqual([], rec_c2['unchanged_verified_files'])
			self.assertEqual(1, rec_c2['compaction_check']['evicted_unreread_count'])
	# @used-by :mod:`unittest`
	def test_04b_r1_file_uri_decoding_and_v1_active_worktrees(self) -> None:
		from Df.Harness.Git.ActiveWorktreeLocator import ActiveWorktreeLocator
		from Df.Harness.lib import completion_compaction as cc
		from Df.Harness.lib.path_resolve import dfh_project_paths
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '\ua616/data/turns').mkdir(parents=True)
			untracked = root / 'source/no baseline.md'
			untracked.parent.mkdir(parents=True)
			untracked.write_text('No pre-read baseline\n', encoding='utf-8')
			turn, _ = _make_fake_ops(root, [str(untracked)], [str(untracked)])
			folder_fn = lambda r: r / '\ua616/data/turns'
			read_fn = lambda p: json.loads(p.read_text(encoding='utf-8'))
			pp = dfh_project_paths(root, exact_root=True)
			st_un = cc.dfh_compaction_status(root, 'k-sha256', turn, folder_fn=folder_fn, read_fn=read_fn, is_deliv_fn=lambda _p, _r: False)
			enc_p = untracked.as_posix().replace(' ', '%20')
			resp_links = f'See [nb](file:///{enc_p}?v=1) and [m](mailto:a@b.com) and [c](conversation://abc) and [h](HTTP://example.com).'
			cited = cc.dfh_find_evicted_cited_files(root, pp, 'k-sha256', st_un, resp_links)
			self.assertEqual([str(untracked)], cited)
			v1_proj = Path(td).resolve() / 'v1_proj'
			v1_gd = v1_proj / '_/\ua616/data/worktrees/v1-gd'
			v1_gd.mkdir(parents=True)
			(v1_gd / 'HEAD').write_text('ref: refs/heads/task/v1\n', encoding='utf-8')
			v1_wt = v1_proj / '_/\ua616/data/worktrees/v1-task'
			v1_wt.mkdir(parents=True)
			(v1_wt / '.git').write_text(f'gitdir: {v1_gd.as_posix()}\n', encoding='utf-8')
			v1_found = ActiveWorktreeLocator.list_active_worktrees(v1_proj)
			self.assertEqual([{'branch': 'task/v1', 'name': 'v1-task', 'path': v1_wt.resolve().as_posix()}], v1_found)
	# @used-by :mod:`unittest`
	def test_05_r2_post_allow_digest_isolation_subdir_scanner_exclusion_multi_cp_and_v1_root(self) -> None:
		from Df.Harness.Completion.CompactionHashVerifier import CompactionHashVerifier
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		from Df.Harness.lib import completion_recovery as cr
		from Df.Harness.lib.hook_runtime_ops import dfh_iter_turn_state_files
		from Df.Harness.lib.journal_integrity_ops import dfh_turn_index_for_project
		from Df.Harness.lib.lite_lease import dfh_latest_conversation_turn
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			turns = root / '\ua616/data/turns'
			turns.mkdir(parents=True)
			doc = root / 'source/doc.md'
			doc.parent.mkdir(parents=True)
			doc.write_text('Doc V1\n', encoding='utf-8')
			blocked = root / 'User Data/Default/DevToolsActivePort'
			blocked.parent.mkdir(parents=True)
			blocked.write_text('9222\n/devtools/browser/x\n', encoding='utf-8')
			reg = PreToolRegistry()
			deny_res = reg.run('read_file', {'Path': str(blocked)}, {'cwd': str(root), 'conversationId': _CID}, record_stall=False)
			self.assertEqual('deny', deny_res['decision'])
			self.assertFalse((turns / 'read-digests' / f'{_CID}.json').exists())
			allow_res = reg.run('read_file', {'Path': str(doc)}, {'cwd': str(root), 'conversationId': _CID}, record_stall=False)
			self.assertEqual('allow', allow_res['decision'])
			self.assertTrue((turns / 'read-digests' / f'{_CID}.json').is_file())
			self.assertEqual([], list(dfh_iter_turn_state_files(turns)))
			self.assertIsNone(dfh_latest_conversation_turn(turns, _CID))
			self.assertEqual(({}, {}), dfh_turn_index_for_project(root))
			turn, ops = _make_fake_ops(root, [str(doc)], [str(doc)], last_cp=5)
			rec1 = cr.dfh_recover_checkpoint(root, _CID, dry_run=False, ops=ops)
			self.assertEqual([str(doc)], rec1['unchanged_verified_files'])
			doc.write_text('Doc V2 updated\n', encoding='utf-8')
			self.assertEqual('allow', reg.run('read_file', {'Path': str(doc)}, {'cwd': str(root), 'conversationId': _CID}, record_stall=False)['decision'])
			turn['compaction']['checkpoint_steps'] = [5, 12]
			turn['compaction']['last_checkpoint_step'] = 12
			rec2 = cr.dfh_recover_checkpoint(root, _CID, dry_run=False, ops=ops)
			self.assertEqual([str(doc)], rec2['unchanged_verified_files'])
	# @used-by :mod:`unittest`
	def test_05b_r2_legacy_v1_relative_digest_root_resolution(self) -> None:
		from Df.Harness.Completion.CompactionHashVerifier import CompactionHashVerifier
		with tempfile.TemporaryDirectory() as td:
			v1_root = Path(td).resolve() / 'v1_proj'
			(v1_root / '_/\ua616/data/turns').mkdir(parents=True)
			v1_doc = v1_root / 'notes.md'
			v1_doc.write_text('Legacy v1 body\n', encoding='utf-8')
			self.assertTrue(CompactionHashVerifier.record_pre_read_digest('notes.md', {'cwd': str(v1_root), 'conversationId': _CID}))
			saved_v1 = json.loads((v1_root / '_/\ua616/data/turns/read-digests' / f'{_CID}.json').read_text(encoding='utf-8'))
			self.assertIn('notes.md', saved_v1['digests'])
if '__main__' == __name__:
	unittest.main()