# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Add ReviewPackageState lifecycle tracking in ReviewStore": https://github.com/dmitry-ai/harness/issues/519
from __future__ import annotations
from pathlib import Path
import hashlib
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
for _p in (SCRIPTS, Path(__file__).resolve().parent):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
CONV_A = 'aaaaaaaa-1111-4111-8111-111111111111'
CONV_B = 'bbbbbbbb-2222-4222-8222-222222222222'
ISSUE_A = 'https://github.com/dmitry-ai/harness/issues/509'
ISSUE_B = 'https://github.com/dmitry-ai/harness/issues/519'
REVIEWER = 'cccccccc-3333-4333-8333-333333333333'
RESP_TEXT = '## Target Architecture\n\nImplement `src/state.py` with `class ReviewPackageState` in `PreToolUse` registry.  \n- **Pattern:** State  \n- **Category:** Behavioral  \n- **Intent:** Track package lifecycle.  \n- **Participants:** `ReviewPackageState`, `ReviewStore`  \n- **Collaboration:** Store delegates state transitions.  \n- **Consequences:** Auditable rounds.  \n\n# Notes\nInitial note.  \n'
SPEC_TEXT = '- **Pattern:** State\n- **Category:** Behavioral\n- **Intent:** Track package lifecycle transitions.\n- **Participants:** `ReviewPackageState`, `ReviewStore`\n- **Collaboration:** Store persists transitions.\n- **Consequences:** Auditable rounds.\n'
# @used-by :meth:`ReviewPackageStateTests.test_cached_approval_persists_terminal_cached_state_without_deadlock()`
# @used-by :meth:`ReviewPackageStateTests.test_full_lifecycle_frozen_dispatched_recorded_and_inspect_status()`
# @used-by :meth:`ReviewPackageStateTests.test_reprepare_preserves_dispatched_and_recorded_unless_superseded_by_cached()`
# @used-by :meth:`ReviewPackageStateTests.test_scope_key_and_pending_dispatched_isolation()`
# @used-by :meth:`ReviewPackageStateTests.test_terminal_recorded_and_cached_invariants_in_register_package()`
def _idx_path(root: Path) -> Path:
	return root / '\ua616/data/arch-reviews/index.json'
# @used-by :meth:`ReviewPackageStateTests.test_cached_approval_persists_terminal_cached_state_without_deadlock()`
# @used-by :meth:`ReviewPackageStateTests.test_full_lifecycle_frozen_dispatched_recorded_and_inspect_status()`
# @used-by :meth:`ReviewPackageStateTests.test_reprepare_preserves_dispatched_and_recorded_unless_superseded_by_cached()`
# @used-by :meth:`ReviewPackageStateTests.test_terminal_recorded_and_cached_invariants_in_register_package()`
def _record_verdict(root: Path, prep: dict, parent_id: str, *, result: str='approved', fid: str | None=None) -> dict:
	from Df.Harness.Arch.ReviewStore import ReviewStore
	ok = 'approved' == result
	findings = [] if ok else [{'id': fid or 'F-1', 'violation_class': 'missing_pattern', 'severity': 'significant', 'target': 'Participants', 'description': 'Missing state detail.', 'status': 'open'}]
	check = {'pattern': 'State', 'category': 'Behavioral', 'participants_verified': ok, 'overengineering_risk': 'low', 'outcome': 'grounded' if ok else 'missing_pattern', 'evidence': 'Checked.'}
	raw = json.dumps({'schema_version': 1, 'review_mode': 'falsifier', 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'result': result, 'summary': 'Verdict.', 'pattern_checks': [check], 'findings': findings}).encode('utf-8')
	return ReviewStore(root, auth_fn=lambda *a, **kw: {'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'ok'}).record_review(raw, parent_id=parent_id, reviewer_id=REVIEWER)
# @used-by :meth:`ReviewPackageStateTests.test_cached_approval_persists_terminal_cached_state_without_deadlock()`
# @used-by :meth:`ReviewPackageStateTests.test_full_lifecycle_frozen_dispatched_recorded_and_inspect_status()`
# @used-by :meth:`ReviewPackageStateTests.test_reprepare_preserves_dispatched_and_recorded_unless_superseded_by_cached()`
# @used-by :meth:`ReviewPackageStateTests.test_scope_key_and_pending_dispatched_isolation()`
# @used-by :meth:`ReviewPackageStateTests.test_terminal_recorded_and_cached_invariants_in_register_package()`
def _seed_project(base: Path) -> Path:
	proj = base / 'proj'
	(proj / 'rules').mkdir(parents=True)
	(proj / 'rules/12-architecture.md').write_text('# Architecture\n', encoding='utf-8')
	return proj
class ReviewPackageStateTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_cached_approval_persists_terminal_cached_state_without_deadlock(self) -> None:
		from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_project(Path(td).resolve())
			p1 = ReviewStore.prepare_package(proj, CONV_A, kind='response', response_text=RESP_TEXT)
			self.assertFalse(p1['cached_approval'])
			self.assertEqual(ReviewPackageState.FROZEN, p1['package_state'])
			_record_verdict(proj, p1, CONV_A, result='approved')
			edited_resp = RESP_TEXT.replace('Initial note.', 'Updated non-architectural note.')
			p2 = ReviewStore.prepare_package(proj, CONV_A, kind='response', response_text=edited_resp)
			self.assertTrue(p2['cached_approval'])
			self.assertEqual(ReviewPackageState.CACHED, p2['package_state'])
			idx = json.loads(_idx_path(proj).read_text(encoding='utf-8'))
			entry = idx['packages'][p2['package_sha256']]
			self.assertEqual(ReviewPackageState.CACHED, entry['state'])
			self.assertEqual(ReviewPackageState.scope_key(CONV_A, None, 'response'), entry['scope_key'])
			self.assertTrue(bool(entry.get('created_at')))
			self.assertIsNone(ReviewPackageState.mark_dispatched(idx, p2['package']))
			self.assertIsNone(ReviewPackageState.mark_dispatched(idx, p2['package_sha256']))
			self.assertFalse(ReviewPackageState.mark_recorded(idx, p2['package_sha256'], result='approved', review_id='rev-x'))
			self.assertEqual(ReviewPackageState.CACHED, entry['state'])
			status = ReviewStore.inspect_status(proj, parent_id=CONV_A)
			self.assertTrue(status['valid'])
			self.assertEqual([], status['dispatched_packages'])
	# @used-by :mod:`unittest`
	def test_full_lifecycle_frozen_dispatched_recorded_and_inspect_status(self) -> None:
		from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_project(Path(td).resolve())
			p1 = ReviewStore.prepare_package(proj, CONV_A, kind='design', spec_text=SPEC_TEXT, issue_url=ISSUE_A)
			self.assertFalse(p1['cached_approval'])
			self.assertEqual(ReviewPackageState.FROZEN, p1['package_state'])
			self.assertEqual([], ReviewStore.inspect_status(proj)['dispatched_packages'])
			idx_f = _idx_path(proj)
			idx = json.loads(idx_f.read_text(encoding='utf-8'))
			self.assertEqual(ReviewPackageState.FROZEN, idx['packages'][p1['package_sha256']]['state'])
			self.assertEqual(p1['package_sha256'], ReviewPackageState.mark_dispatched(idx, p1['package'].replace('/', '\\')))
			disp_at = idx['packages'][p1['package_sha256']].get('dispatched_at')
			self.assertTrue(bool(disp_at))
			self.assertIsNone(ReviewPackageState.mark_dispatched(idx, p1['package_sha256']))
			self.assertEqual(disp_at, idx['packages'][p1['package_sha256']].get('dispatched_at'))
			idx_f.write_text(json.dumps(idx, ensure_ascii=False, indent='\t'), encoding='utf-8')
			st_all = ReviewStore.inspect_status(proj)
			self.assertTrue(st_all['valid'])
			self.assertEqual([p1['package_sha256']], [d['package_sha256'] for d in st_all['dispatched_packages']])
			self.assertEqual(1, len(ReviewStore.inspect_status(proj, parent_id=CONV_A, issue_url=ISSUE_A)['dispatched_packages']))
			self.assertEqual([], ReviewStore.inspect_status(proj, parent_id=CONV_B)['dispatched_packages'])
			self.assertEqual([], ReviewStore.inspect_status(proj, issue_url=ISSUE_B)['dispatched_packages'])
			rec = _record_verdict(proj, p1, CONV_A, result='needs_changes', fid='F-519')
			idx2 = json.loads(idx_f.read_text(encoding='utf-8'))
			p1_entry = idx2['packages'][p1['package_sha256']]
			self.assertEqual(ReviewPackageState.RECORDED, p1_entry['state'])
			self.assertEqual('needs_changes', p1_entry['result'])
			self.assertEqual(rec['review_id'], p1_entry['review_id'])
			self.assertTrue(bool(p1_entry.get('recorded_at')))
			self.assertIsNone(ReviewPackageState.mark_dispatched(idx2, p1['package']))
			self.assertEqual([], ReviewStore.inspect_status(proj, parent_id=CONV_A)['dispatched_packages'])
			p2 = ReviewStore.prepare_package(proj, CONV_A, kind='design', spec_text=SPEC_TEXT + 'Round 2.\n', issue_url=ISSUE_A)
			rec2 = _record_verdict(proj, p2, CONV_A, result='approved')
			idx3 = json.loads(idx_f.read_text(encoding='utf-8'))
			self.assertEqual(ReviewPackageState.RECORDED, idx3['packages'][p2['package_sha256']]['state'])
			self.assertEqual('approved', idx3['packages'][p2['package_sha256']]['result'])
			self.assertEqual(rec2['review_id'], idx3['packages'][p2['package_sha256']]['review_id'])
	# @used-by :mod:`unittest`
	def test_reprepare_preserves_dispatched_and_recorded_unless_superseded_by_cached(self) -> None:
		from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_project(Path(td).resolve())
			(proj / 'src').mkdir()
			(proj / 'src/mod.py').write_text('class StateMod:\n\tpass\n', encoding='utf-8')
			p1 = ReviewStore.prepare_package(proj, CONV_A, kind='design', spec_text=SPEC_TEXT, issue_url=ISSUE_A)
			idx_f = _idx_path(proj)
			idx = json.loads(idx_f.read_text(encoding='utf-8'))
			created_1 = idx['packages'][p1['package_sha256']]['created_at']
			self.assertEqual(p1['package_sha256'], ReviewPackageState.mark_dispatched(idx, p1['package_sha256']))
			disp_1 = idx['packages'][p1['package_sha256']]['dispatched_at']
			idx_f.write_text(json.dumps(idx, ensure_ascii=False, indent='\t'), encoding='utf-8')
			p1_again = ReviewStore.prepare_package(proj, CONV_A, kind='design', spec_text=SPEC_TEXT, issue_url=ISSUE_A)
			self.assertEqual(ReviewPackageState.DISPATCHED, p1_again['package_state'])
			idx_after = json.loads(idx_f.read_text(encoding='utf-8'))
			self.assertEqual(ReviewPackageState.DISPATCHED, idx_after['packages'][p1['package_sha256']]['state'])
			self.assertEqual(created_1, idx_after['packages'][p1['package_sha256']]['created_at'])
			self.assertEqual(disp_1, idx_after['packages'][p1['package_sha256']]['dispatched_at'])
			rec_nc = _record_verdict(proj, p1, CONV_A, result='needs_changes', fid='F-REC')
			# 2026-12-14 "Enforce artifact-hash anti-ping-pong and guarded sibling supersession lifecycle": https://github.com/dmitry-ai/harness/issues/733
			with self.assertRaisesRegex(ValueError, 'ping-pong'):
				ReviewStore.prepare_package(proj, CONV_A, kind='design', spec_text=SPEC_TEXT, issue_url=ISSUE_A)
			idx_rec = json.loads(idx_f.read_text(encoding='utf-8'))
			self.assertEqual(ReviewPackageState.RECORDED, idx_rec['packages'][p1['package_sha256']]['state'])
			self.assertEqual(rec_nc['review_id'], idx_rec['packages'][p1['package_sha256']]['review_id'])
			p_mod = ReviewStore.prepare_package(proj, CONV_A, kind='code_diff', spec_text=SPEC_TEXT, repo=proj, files=['src/mod.py'], issue_url=ISSUE_B)
			idx_m = json.loads(idx_f.read_text(encoding='utf-8'))
			self.assertEqual(p_mod['package_sha256'], ReviewPackageState.mark_dispatched(idx_m, p_mod['package']))
			idx_f.write_text(json.dumps(idx_m, ensure_ascii=False, indent='\t'), encoding='utf-8')
			# 2026-12-02 "Implement ThrashCircuitState and ArchThrashGate anti-thrashing circuit breaker": https://github.com/dmitry-ai/harness/issues/520
			p_ok = ReviewStore.prepare_package(proj, CONV_B, kind='code_diff', spec_text=SPEC_TEXT + 'Approved.\n', repo=proj, files=['src/mod.py'], issue_url=ISSUE_B)
			_record_verdict(proj, p_ok, CONV_B, result='approved')
			p_mod_cached = ReviewStore.prepare_package(proj, CONV_A, kind='code_diff', spec_text=SPEC_TEXT, repo=proj, files=['src/mod.py'], issue_url=ISSUE_B)
			self.assertTrue(p_mod_cached['cached_approval'])
			self.assertEqual(ReviewPackageState.CACHED, p_mod_cached['package_state'])
			self.assertEqual([], ReviewStore.inspect_status(proj, issue_url=ISSUE_B)['dispatched_packages'])
	# @used-by :mod:`unittest`
	def test_scope_key_and_pending_dispatched_isolation(self) -> None:
		from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
		from Df.Harness.Arch.ReviewStore import ReviewStore
		# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
		self.assertEqual(frozenset({'aborted', 'cached', 'dispatched', 'frozen', 'recorded'}), ReviewPackageState.VALID_STATES)
		self.assertEqual(ReviewPackageState.CACHED, ReviewPackageState.initial_state(True))
		self.assertEqual(ReviewPackageState.FROZEN, ReviewPackageState.initial_state(False))
		sk_iss_design = ReviewPackageState.scope_key(CONV_A.upper(), ISSUE_A + '/', 'design')
		sk_iss_code = ReviewPackageState.scope_key(CONV_A, ISSUE_A, 'code_diff')
		self.assertEqual(sk_iss_design, sk_iss_code)
		sk_null_resp = ReviewPackageState.scope_key(CONV_A, None, 'response')
		sk_null_design = ReviewPackageState.scope_key(CONV_A, None, 'design')
		sk_other_conv = ReviewPackageState.scope_key(CONV_B, ISSUE_A, 'design')
		self.assertEqual(4, len({sk_iss_design, sk_null_resp, sk_null_design, sk_other_conv}))
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_project(Path(td).resolve())
			p_iss_a = ReviewStore.prepare_package(proj, CONV_A, kind='design', spec_text=SPEC_TEXT, issue_url=ISSUE_A)
			p_iss_a2 = ReviewStore.prepare_package(proj, CONV_A, kind='design', spec_text=SPEC_TEXT + 'Extra.\n', issue_url=ISSUE_A)
			p_iss_b = ReviewStore.prepare_package(proj, CONV_A, kind='design', spec_text=SPEC_TEXT, issue_url=ISSUE_B)
			p_null_r = ReviewStore.prepare_package(proj, CONV_A, kind='response', response_text=RESP_TEXT)
			p_null_d = ReviewStore.prepare_package(proj, CONV_A, kind='design', spec_text=SPEC_TEXT)
			p_conv_b = ReviewStore.prepare_package(proj, CONV_B, kind='design', spec_text=SPEC_TEXT, issue_url=ISSUE_A)
			idx = json.loads(_idx_path(proj).read_text(encoding='utf-8'))
			for prep in (p_iss_a, p_iss_b, p_null_r, p_null_d, p_conv_b):
				self.assertEqual(prep['package_sha256'], ReviewPackageState.mark_dispatched(idx, prep['package']))
			pend_a = ReviewPackageState.pending_dispatched(idx, parent_id=CONV_A, issue_url=ISSUE_A, subject_kind='code_diff')
			self.assertEqual([p_iss_a['package_sha256']], [d['package_sha256'] for d in pend_a])
			self.assertEqual([], ReviewPackageState.pending_dispatched(idx, parent_id=CONV_A, issue_url=ISSUE_A, subject_kind='design', exclude_pkg_sha=p_iss_a['package_sha256']))
			self.assertEqual([p_null_r['package_sha256']], [d['package_sha256'] for d in ReviewPackageState.pending_dispatched(idx, parent_id=CONV_A, issue_url=None, subject_kind='response')])
			self.assertEqual([p_null_d['package_sha256']], [d['package_sha256'] for d in ReviewPackageState.pending_dispatched(idx, parent_id=CONV_A, issue_url=None, subject_kind='design')])
			self.assertEqual([p_conv_b['package_sha256']], [d['package_sha256'] for d in ReviewPackageState.pending_dispatched(idx, parent_id=CONV_B, issue_url=ISSUE_A, subject_kind='design')])
			self.assertNotIn(p_iss_a2['package_sha256'], [d['package_sha256'] for d in ReviewPackageState.all_dispatched(idx)])
			self.assertEqual(5, len(ReviewPackageState.all_dispatched(idx)))
			self.assertEqual(4, len(ReviewPackageState.all_dispatched(idx, parent_id=CONV_A)))
			self.assertEqual(2, len(ReviewPackageState.all_dispatched(idx, issue_url=ISSUE_A)))
			self.assertEqual(1, len(ReviewPackageState.all_dispatched(idx, parent_id=CONV_A, issue_url=ISSUE_A)))
			idx['packages']['legacy_sha'] = {'package': '\ua616/data/arch-reviews/packages/legacy.json', 'parent_id': CONV_A, 'issue_url': None, 'subject_kind': 'response'}
			self.assertEqual('legacy_sha', ReviewPackageState.mark_dispatched(idx, 'legacy_sha'))
			self.assertTrue(ReviewPackageState.mark_recorded(idx, 'legacy_sha', result='approved', review_id='rev-leg'))
			self.assertFalse(ReviewPackageState.mark_recorded(idx, 'legacy_sha', result='approved', review_id='rev-leg-2'))
	# @used-by :mod:`unittest`
	def test_terminal_recorded_and_cached_invariants_in_register_package(self) -> None:
		from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_project(Path(td).resolve())
			(proj / 'src').mkdir()
			(proj / 'src/mod.py').write_text('class StateMod:\n\tpass\n', encoding='utf-8')
			p_nc = ReviewStore.prepare_package(proj, CONV_A, kind='code_diff', spec_text=SPEC_TEXT, repo=proj, files=['src/mod.py'], issue_url=ISSUE_A)
			rec_nc = _record_verdict(proj, p_nc, CONV_A, result='needs_changes', fid='F-TERM')
			p_ok = ReviewStore.prepare_package(proj, CONV_A, kind='code_diff', spec_text=SPEC_TEXT + 'Fixed.\n', repo=proj, files=['src/mod.py'], issue_url=ISSUE_A)
			_record_verdict(proj, p_ok, CONV_A, result='approved')
			p_nc_again = ReviewStore.prepare_package(proj, CONV_A, kind='code_diff', spec_text=SPEC_TEXT, repo=proj, files=['src/mod.py'], issue_url=ISSUE_A)
			self.assertTrue(p_nc_again['cached_approval'])
			self.assertEqual(ReviewPackageState.RECORDED, p_nc_again['package_state'])
			idx = json.loads(_idx_path(proj).read_text(encoding='utf-8'))
			nc_entry = idx['packages'][p_nc['package_sha256']]
			self.assertEqual(ReviewPackageState.RECORDED, nc_entry['state'])
			self.assertEqual('needs_changes', nc_entry['result'])
			self.assertEqual(rec_nc['review_id'], nc_entry['review_id'])
			(proj / 'src/mod2.py').write_text('class StateModTwo:\n\tpass\n', encoding='utf-8')
			p_frz = ReviewStore.prepare_package(proj, CONV_A, kind='code_diff', spec_text=SPEC_TEXT + 'Third.\n', repo=proj, files=['src/mod2.py'], issue_url=ISSUE_B)
			self.assertEqual(ReviewPackageState.FROZEN, p_frz['package_state'])
			p_frz_payload = {'subject_kind': 'code_diff', 'subject_sha256': p_frz['subject_sha256'], 'parent_id': CONV_A, 'issue_url': ISSUE_B, 'target_repo': str(proj), 'module_hashes': {'src/mod2.py': 'abc'}}
			idx2 = json.loads(_idx_path(proj).read_text(encoding='utf-8'))
			self.assertEqual(ReviewPackageState.CACHED, ReviewPackageState.register_package(idx2, p_frz['package'], p_frz['package_sha256'], p_frz_payload, cached_approval=True))
			self.assertEqual(ReviewPackageState.CACHED, ReviewPackageState.register_package(idx2, p_frz['package'], p_frz['package_sha256'], p_frz_payload, cached_approval=False))
			self.assertEqual(ReviewPackageState.CACHED, idx2['packages'][p_frz['package_sha256']]['state'])
if '__main__' == __name__:
	unittest.main()
