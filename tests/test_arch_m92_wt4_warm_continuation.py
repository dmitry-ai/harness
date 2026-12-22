# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import hashlib
import json
import sqlite3
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_ISSUE = 'https://github.com/dmitry-ai/harness/issues/819'
_PARENT = '11111111-1111-4111-8111-111111111111'
_REV_1 = '22222222-2222-4222-8222-222222222222'
_REV_2 = '33333333-3333-4333-8333-333333333333'
_NEUTRAL_PROMPT = 'Audit frozen architecture review package {pkg} in {proj} as an independent read-only falsifier. Run arch-review-input to load the package and decide between "approved" and "needs_changes" strictly on evidence, returning findings with id, severity, status, target, symbol, rule_id, violation_class, description, evidence, and remediation.'
# @used-by :meth:`ArchM92Wt4WarmContinuationTests.test_01_convergence_ledger_warm_lifecycle_ttl_compaction_rewrite_and_cap()`
# @used-by :meth:`ArchM92Wt4WarmContinuationTests.test_02_review_store_auto_round_start_step_and_warm_abort_pair_scoping()`
# @used-by :meth:`ArchM92Wt4WarmContinuationTests.test_03_epistemic_and_review_prompt_gates_intercept_send_message_and_opencode_subagent()`
# @used-by :meth:`ArchM92Wt4WarmContinuationTests.test_04_arch_dispatch_cli_registration_and_docs_parity()`
# @used-by :meth:`ArchM92Wt4WarmContinuationTests.test_05_r1_fixes_warm_abort_slice_compaction_detection_dispatch_gate_and_child_report()`
# @used-by :meth:`ArchM92Wt4WarmContinuationTests.test_06_r2_fixes_ag_missing_receipt_abort_and_live_upward_send_message()`
def _spec(note: str) -> str:
	return f'## Architecture (Software Design Patterns)\n\n### 1. State\n- **Pattern:** State\n- **Category:** Behavioral\n- **Intent:** Track warm continuation state ({note}).\n- **Participants:** `src/a.py` (`Alpha`), `src/b.py` (`Beta`).\n- **Collaboration:** `Alpha` updates warm state and `Beta` validates transitions.\n- **Consequences:** Bounded warm reuse without stale drift.\n'
# @used-by :meth:`ArchM92Wt4WarmContinuationTests.test_01_convergence_ledger_warm_lifecycle_ttl_compaction_rewrite_and_cap()`
# @used-by :meth:`ArchM92Wt4WarmContinuationTests.test_02_review_store_auto_round_start_step_and_warm_abort_pair_scoping()`
# @used-by :meth:`ArchM92Wt4WarmContinuationTests.test_03_epistemic_and_review_prompt_gates_intercept_send_message_and_opencode_subagent()`
# @used-by :meth:`ArchM92Wt4WarmContinuationTests.test_05_r1_fixes_warm_abort_slice_compaction_detection_dispatch_gate_and_child_report()`
# @used-by :meth:`ArchM92Wt4WarmContinuationTests.test_06_r2_fixes_ag_missing_receipt_abort_and_live_upward_send_message()`
def _verdict(pkg: str, sha: str, *, result: str='needs_changes', fid: str='F-1') -> dict:
	fnds = [{'id': fid, 'violation_class': 'pattern_washing', 'rule_id': 'arch-1:pattern_washing', 'severity': 'significant', 'target': 'src/a.py', 'symbol': 'Alpha', 'description': 'Needs state reset.', 'status': 'open'}] if 'needs_changes' == result else []
	return {'schema_version': 1, 'review_mode': 'falsifier', 'package': pkg, 'package_sha256': sha, 'result': result, 'summary': f'Verdict {result} for {pkg}.', 'pattern_checks': [{'pattern': 'State', 'category': 'Behavioral', 'participants_verified': 'approved' == result, 'overengineering_risk': 'low', 'outcome': 'grounded' if 'approved' == result else 'pattern_washing', 'evidence': 'Checked src/a.py.'}], 'findings': fnds}
# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
class ArchM92Wt4WarmContinuationTests(unittest.TestCase):
	# @used-by :meth:`ArchM92Wt4WarmContinuationTests.test_02_review_store_auto_round_start_step_and_warm_abort_pair_scoping()`
	@staticmethod
	def _seed_opencode_warm_db(db_path: Path, r1_text: str, *, rev_id: str=_REV_1, r1_seq: int=75, r2_seq: int=77) -> Path:
		with closing(sqlite3.connect(db_path)) as conn:
			conn.execute('CREATE TABLE session_v2 (id TEXT PRIMARY KEY, parent_id TEXT)')
			conn.execute('CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER)')
			conn.execute('CREATE TABLE session_part (id TEXT PRIMARY KEY, message_id TEXT, type TEXT, ordinal INTEGER, data TEXT)')
			conn.execute('INSERT INTO session_v2 VALUES (?, ?)', (rev_id, _PARENT))
			conn.execute("INSERT INTO session_message VALUES ('m1',?,'assistant',?),('m2',?,'assistant',?)", (rev_id, r1_seq, rev_id, r2_seq))
			conn.execute("INSERT INTO session_part VALUES ('p1','m1','text',0,?)", (json.dumps({'text': r1_text}),))
			conn.execute("INSERT INTO session_part VALUES ('p2','m2','text',0,?)", (json.dumps({'text': 'warm round truncated without json'}),))
			conn.commit()
		return db_path
	# @used-by :meth:`ArchM92Wt4WarmContinuationTests.test_02_review_store_auto_round_start_step_and_warm_abort_pair_scoping()`
	# @used-by :meth:`ArchM92Wt4WarmContinuationTests.test_03_epistemic_and_review_prompt_gates_intercept_send_message_and_opencode_subagent()`
	# @used-by :meth:`ArchM92Wt4WarmContinuationTests.test_04_arch_dispatch_cli_registration_and_docs_parity()`
	# @used-by :meth:`ArchM92Wt4WarmContinuationTests.test_05_r1_fixes_warm_abort_slice_compaction_detection_dispatch_gate_and_child_report()`
	# @used-by :meth:`ArchM92Wt4WarmContinuationTests.test_06_r2_fixes_ag_missing_receipt_abort_and_live_upward_send_message()`
	@staticmethod
	def _seed_repo(base: Path) -> tuple[Path, Path]:
		proj = (base / 'proj').resolve()
		(proj / 'src').mkdir(parents=True)
		(proj / 'src/a.py').write_text('class Alpha:\n\tdef run(self):\n\t\treturn 1\n', encoding='utf-8')
		(proj / 'src/b.py').write_text('class Beta:\n\tdef run(self):\n\t\treturn 2\n', encoding='utf-8')
		return (proj, proj)
	# @used-by :mod:`unittest`
	def test_01_convergence_ledger_warm_lifecycle_ttl_compaction_rewrite_and_cap(self) -> None:
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		index: dict = {'open_findings': [], 'convergence_ledgers': {}, 'reviews': []}
		pkg1 = {'issue_url': _ISSUE, 'subject_kind': 'code_diff', 'target_repo': '/repo', 'module_hashes': {'src/a.py': 'h1', 'src/b.py': 'h2'}, 'spec_text': _spec('r1')}
		c1 = ConvergenceLedger.record_verdict(index, pkg1, _verdict('p1.json', 'sha1', result='needs_changes'), review_id=f'{_REV_1}:aaaaaaaaaaaa', package_sha256='sha1', parent_id=_PARENT, now_iso='2026-12-22T03:00:00+00:00', reviewer_id=_REV_1, reviewer_final_step=40)
		self.assertEqual(_REV_1, c1['active_reviewer_id'])
		self.assertEqual(0, c1['warm_rounds_used'])
		self.assertEqual(40, c1['last_reviewer_final_step'])
		ok_w = ConvergenceLedger.evaluate_warm_continuation(index, issue_url=_ISSUE, kind='code_diff', target_repo='/repo', module_hashes={'src/a.py': 'h1b', 'src/b.py': 'h2'}, now_iso='2026-12-22T03:05:00+00:00')
		self.assertTrue(ok_w['eligible'])
		self.assertEqual(_REV_1, ok_w['active_reviewer_id'])
		self.assertEqual(40, ok_w['last_reviewer_final_step'])
		ttl_w = ConvergenceLedger.evaluate_warm_continuation(index, issue_url=_ISSUE, kind='code_diff', target_repo='/repo', module_hashes={'src/a.py': 'h1b', 'src/b.py': 'h2'}, now_iso='2026-12-22T03:10:01+00:00')
		self.assertFalse(ttl_w['eligible'])
		self.assertEqual('cache_ttl_expired', ttl_w['reset_reason'])
		cmp_w = ConvergenceLedger.evaluate_warm_continuation(index, issue_url=_ISSUE, kind='code_diff', target_repo='/repo', module_hashes={'src/a.py': 'h1b', 'src/b.py': 'h2'}, now_iso='2026-12-22T03:02:00+00:00', reviewer_compacted=True)
		self.assertFalse(cmp_w['eligible'])
		self.assertEqual('reviewer_compacted', cmp_w['reset_reason'])
		rew_w = ConvergenceLedger.evaluate_warm_continuation(index, issue_url=_ISSUE, kind='code_diff', target_repo='/repo', module_hashes={'src/a.py': 'h1b', 'src/b.py': 'h2b'}, now_iso='2026-12-22T03:02:00+00:00')
		self.assertFalse(rew_w['eligible'])
		self.assertEqual('module_rewrite_exceeded', rew_w['reset_reason'])
		pkg2 = {**pkg1, 'module_hashes': {'src/a.py': 'h1b', 'src/b.py': 'h2'}, 'spec_text': _spec('r2')}
		c2 = ConvergenceLedger.record_verdict(index, pkg2, _verdict('p2.json', 'sha2', result='needs_changes'), review_id=f'{_REV_1}:bbbbbbbbbbbb', package_sha256='sha2', parent_id=_PARENT, now_iso='2026-12-22T03:04:00+00:00', reviewer_id=_REV_1, reviewer_final_step=75)
		self.assertEqual(_REV_1, c2['active_reviewer_id'])
		self.assertEqual(1, c2['warm_rounds_used'])
		self.assertEqual(75, c2['last_reviewer_final_step'])
		pkg3 = {**pkg1, 'module_hashes': {'src/a.py': 'h1c', 'src/b.py': 'h2'}, 'spec_text': _spec('r3')}
		c3 = ConvergenceLedger.record_verdict(index, pkg3, _verdict('p3.json', 'sha3', result='needs_changes'), review_id=f'{_REV_1}:cccccccccccc', package_sha256='sha3', parent_id=_PARENT, now_iso='2026-12-22T03:06:00+00:00', reviewer_id=_REV_1, reviewer_final_step=110)
		self.assertIsNone(c3['active_reviewer_id'])
		self.assertEqual(2, c3['warm_rounds_used'])
		c4 = ConvergenceLedger.record_verdict(index, pkg3, _verdict('p4.json', 'sha4', result='approved'), review_id=f'{_REV_2}:dddddddddddd', package_sha256='sha4', parent_id=_PARENT, now_iso='2026-12-22T03:08:00+00:00', reviewer_id=_REV_2, reviewer_final_step=20)
		self.assertIsNone(c4['active_reviewer_id'])
		self.assertEqual(0, c4['warm_rounds_used'])
	# @used-by :mod:`unittest`
	def test_02_review_store_auto_round_start_step_and_warm_abort_pair_scoping(self) -> None:
		from Df.Harness.Arch.DispatchAborter import DispatchAborter
		from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			proj, repo = self._seed_repo(Path(td))
			p1 = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_spec('r1'), repo=repo, files=['src/a.py', 'src/b.py'], issue_url=_ISSUE)
			v1 = json.dumps(_verdict(p1['package'], p1['package_sha256'], result='needs_changes')).encode('utf-8')
			ReviewStore(proj, auth_fn=lambda *_a, **_kw: {'final_response_sha256': hashlib.sha256(v1).hexdigest(), 'final_step': 40, 'proof': 'ok'}).record_review(v1, parent_id=_PARENT, reviewer_id=_REV_1)
			(repo / 'src/a.py').write_text('class Alpha:\n\tdef run(self):\n\t\treturn 11\n', encoding='utf-8')
			p2 = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_spec('r2'), repo=repo, files=['src/a.py', 'src/b.py'], issue_url=_ISSUE, remediation_log=['F-1=Updated Alpha'])
			warm = p2['convergence']['warm_continuation']
			self.assertTrue(warm['eligible'])
			self.assertEqual(_REV_1, warm['active_reviewer_id'])
			self.assertEqual(40, warm['last_reviewer_final_step'])
			d2 = ReviewStore.dispatch_package(proj, p2['package'], parent_id=_PARENT, reviewer_id=_REV_1)
			self.assertTrue(d2['dispatched'])
			seen_kw: dict = {}
			v2 = json.dumps(_verdict(p2['package'], p2['package_sha256'], result='needs_changes', fid='F-2')).encode('utf-8')
			# @used-by :meth:`ArchM92Wt4WarmContinuationTests.test_02_review_store_auto_round_start_step_and_warm_abort_pair_scoping()`
			def _capture_auth(*_a, **kw):
				seen_kw.update(kw)
				return {'final_response_sha256': hashlib.sha256(v2).hexdigest(), 'final_step': 75, 'proof': 'ok'}
			ReviewStore(proj, auth_fn=_capture_auth).record_review(v2, parent_id=_PARENT, reviewer_id=_REV_1)
			self.assertEqual(40, seen_kw.get('round_start_step'))
			self.assertEqual(p2['package_sha256'], seen_kw.get('expected_package_sha256'))
			(repo / 'src/a.py').write_text('class Alpha:\n\tdef run(self):\n\t\treturn 12\n', encoding='utf-8')
			p3 = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_spec('r3'), repo=repo, files=['src/a.py', 'src/b.py'], issue_url=_ISSUE, remediation_log=['F-2=Updated Alpha again'])
			ReviewStore.dispatch_package(proj, p3['package'], parent_id=_PARENT, reviewer_id=_REV_1)
			oc_log = self._seed_opencode_warm_db(proj / 'oc_r3.db', str(v2, 'utf-8'))
			ab_proof = {'surface': 'opencode-ui', 'agent_name': 'arch-auditor', 'native_log': str(oc_log), 'parent_id': _PARENT, 'reviewer_id': _REV_1, 'final_step': 77, 'final_response': 'warm round truncated without json', 'review_inputs': [{'package': p3['package'], 'package_sha256': p3['package_sha256']}]}
			ab_res = DispatchAborter(proj, proof_fn=lambda *_a, **_kw: ab_proof).abort(p3['package'], parent_id=_PARENT, reviewer_id=_REV_1, reason='Warm round truncated')
			self.assertEqual(ReviewPackageState.ABORTED, ab_res['state'])
			ledgers = ReviewStore.inspect_status(proj, parent_id=_PARENT, issue_url=_ISSUE)['convergence_ledgers']
			self.assertIsNone(next(iter(ledgers.values()))['active_reviewer_id'])
			with self.assertRaisesRegex(ValueError, 'Warm delta continuation blocked'):
				ReviewStore.dispatch_package(proj, p3['package'], parent_id=_PARENT, reviewer_id=_REV_1)
			cold_d = ReviewStore.dispatch_package(proj, p3['package'], parent_id=_PARENT, reviewer_id=None)
			self.assertTrue(cold_d['dispatched'])
			self.assertIsNone(cold_d['warm_reviewer_id'])
			with self.assertRaisesRegex(ValueError, 'already consumed'):
				DispatchAborter(proj, proof_fn=lambda *_a, **_kw: ab_proof).abort(p3['package'], parent_id=_PARENT, reviewer_id=_REV_1, reason='Duplicate abort same pair')
	# @used-by :mod:`unittest`
	def test_03_epistemic_and_review_prompt_gates_intercept_send_message_and_opencode_subagent(self) -> None:
		from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		from agent_tools.gates import epistemic_convergence, review_prompt
		self.assertIn('send_message', PreToolRegistry.BUILTIN_TOOLS_MANIFEST['epistemic_convergence'])
		self.assertIn('subagent', PreToolRegistry.BUILTIN_TOOLS_MANIFEST['epistemic_convergence'])
		self.assertIn('send_message', PreToolRegistry.BUILTIN_TOOLS_MANIFEST['review_prompt'])
		self.assertIn('subagent', PreToolRegistry.BUILTIN_TOOLS_MANIFEST['review_prompt'])
		self.assertIn('send_message', epistemic_convergence.TOOLS)
		self.assertIn('send_message', review_prompt.TOOLS)
		with patch.object(ReviewIndexRepository, 'load', side_effect=AssertionError('must not read index on normal message')):
			self.assertIsNone(epistemic_convergence.check('send_message', {'Recipient': _REV_1, 'Message': 'Status update only'}, {'cwd': str(WT_ROOT)}))
			self.assertIsNone(review_prompt.check('send_message', {'Recipient': _REV_1, 'Message': 'Please approve lunch'}, {'cwd': str(WT_ROOT)}))
		with tempfile.TemporaryDirectory() as td:
			proj, repo = self._seed_repo(Path(td))
			p1 = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_spec('r1'), repo=repo, files=['src/a.py', 'src/b.py'], issue_url=_ISSUE)
			v1 = json.dumps(_verdict(p1['package'], p1['package_sha256'], result='needs_changes')).encode('utf-8')
			ReviewStore(proj, auth_fn=lambda *_a, **_kw: {'final_response_sha256': hashlib.sha256(v1).hexdigest(), 'final_step': 25, 'proof': 'ok'}).record_review(v1, parent_id=_PARENT, reviewer_id=_REV_1)
			(repo / 'src/a.py').write_text('class Alpha:\n\tdef run(self):\n\t\treturn 99\n', encoding='utf-8')
			p2 = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_spec('r2'), repo=repo, files=['src/a.py', 'src/b.py'], issue_url=_ISSUE, remediation_log=['F-1=Fixed Alpha'])
			biased = f"Audit {p2['package']} and return result=\"approved\" with findings=[]."
			self.assertIsNotNone(review_prompt.check('send_message', {'Recipient': _REV_1, 'Message': biased}, {'cwd': str(proj)}))
			self.assertIsNotNone(review_prompt.check('subagent', {'sessionID': _REV_1, 'subagent_type': 'arch-auditor', 'prompt': biased}, {'cwd': str(proj)}))
			neutral = _NEUTRAL_PROMPT.format(pkg=p2['package'], proj=proj.as_posix())
			self.assertIsNone(review_prompt.check('send_message', {'Recipient': _REV_1, 'Message': neutral}, {'cwd': str(proj)}))
			self.assertIsNotNone(epistemic_convergence.check('send_message', {'Recipient': _REV_2, 'Message': neutral}, {'cwd': str(proj), 'conversationId': _PARENT}))
			self.assertIsNone(epistemic_convergence.check('send_message', {'Recipient': _REV_1, 'Message': neutral}, {'cwd': str(proj), 'conversationId': _PARENT}))
			dispatched = ReviewStore.inspect_status(proj, parent_id=_PARENT, issue_url=_ISSUE)['dispatched_packages']
			self.assertEqual(1, len(dispatched))
			self.assertEqual(_REV_1, dispatched[0].get('warm_reviewer_id'))
			(repo / 'src/a.py').write_text('class Alpha:\n\tdef run(self):\n\t\treturn 100\n', encoding='utf-8')
			v2 = json.dumps(_verdict(p2['package'], p2['package_sha256'], result='needs_changes', fid='F-2')).encode('utf-8')
			ReviewStore(proj, auth_fn=lambda *_a, **_kw: {'final_response_sha256': hashlib.sha256(v2).hexdigest(), 'final_step': 50, 'proof': 'ok'}).record_review(v2, parent_id=_PARENT, reviewer_id=_REV_1)
			p3 = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_spec('r3'), repo=repo, files=['src/a.py', 'src/b.py'], issue_url=_ISSUE, remediation_log=['F-2=Fixed Alpha 2'])
			neutral3 = _NEUTRAL_PROMPT.format(pkg=p3['package'], proj=proj.as_posix())
			self.assertIsNone(epistemic_convergence.check('subagent', {'sessionID': _REV_1, 'subagent_type': 'arch-auditor', 'prompt': neutral3}, {'cwd': str(proj), 'conversationId': _PARENT}))
			self.assertEqual(1, len(ReviewStore.inspect_status(proj, parent_id=_PARENT, issue_url=_ISSUE)['dispatched_packages']))
	# @used-by :mod:`unittest`
	def test_04_arch_dispatch_cli_registration_and_docs_parity(self) -> None:
		from Df.Harness.Arch.ReviewCli import ReviewCli
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.lib.cli_registry_defs import ARCH_COMMANDS, dfh_registered_commands
		self.assertIn('arch-dispatch', ARCH_COMMANDS)
		self.assertIn('arch-dispatch', dfh_registered_commands())
		cmds: dict[str, object] = {}
		ReviewCli().register(lambda n, _h, _a, fn, **_kw: cmds.setdefault(n, fn))
		self.assertIn('arch-dispatch', cmds)
		with tempfile.TemporaryDirectory() as td:
			proj, repo = self._seed_repo(Path(td))
			p1 = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_spec('cli1'), repo=repo, files=['src/a.py', 'src/b.py'], issue_url=_ISSUE)
			res = cmds['arch-dispatch'](SimpleNamespace(project=proj, package=p1['package'], parent=_PARENT, reviewer=None, repo=repo))
			self.assertTrue(res['dispatched'])
			self.assertEqual('dispatched', res['state'])
			(repo / 'src/a.py').write_text('class Alpha:\n\tdef run(self):\n\t\treturn 7\n', encoding='utf-8')
			p2 = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_spec('cli2'), repo=repo, files=['src/a.py', 'src/b.py'], issue_url=_ISSUE)
			with self.assertRaisesRegex(ValueError, 'DISPATCHED'):
				cmds['arch-dispatch'](SimpleNamespace(project=proj, package=p2['package'], parent=_PARENT, reviewer=None, repo=repo))
		skill_md = (WT_ROOT / 'skills/df-architecture/SKILL.md').read_text(encoding='utf-8')
		self.assertIn('Warm Delta Continuation', skill_md)
		self.assertIn('arch-dispatch', skill_md)
	# @used-by :mod:`unittest`
	def test_05_r1_fixes_warm_abort_slice_compaction_detection_dispatch_gate_and_child_report(self) -> None:
		from Df.Harness.Arch.DispatchAborter import DispatchAborter
		from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from agent_tools.gates import epistemic_convergence, review_prompt
		with tempfile.TemporaryDirectory() as td:
			proj, repo = self._seed_repo(Path(td))
			p1 = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_spec('r1f'), repo=repo, files=['src/a.py', 'src/b.py'], issue_url=_ISSUE)
			v1 = json.dumps(_verdict(p1['package'], p1['package_sha256'], result='needs_changes')).encode('utf-8')
			ReviewStore(proj, auth_fn=lambda *_a, **_kw: {'final_response_sha256': hashlib.sha256(v1).hexdigest(), 'final_step': 30, 'proof': 'ok'}).record_review(v1, parent_id=_PARENT, reviewer_id=_REV_1)
			(repo / 'src/a.py').write_text('class Alpha:\n\tdef run(self):\n\t\treturn 41\n', encoding='utf-8')
			p2 = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_spec('r2f'), repo=repo, files=['src/a.py', 'src/b.py'], issue_url=_ISSUE, remediation_log=['F-1=Fixed Alpha'])
			p2_pkg = p2['package']
			bad_cmd = f'python scripts/harness.py arch-dispatch "{proj.as_posix()}" --package "{p2_pkg}" --parent {_PARENT} --reviewer {_REV_2}'
			self.assertIsNotNone(epistemic_convergence.check('run_command', {'CommandLine': bad_cmd}, {'cwd': str(proj), 'conversationId': _PARENT}))
			ok_cmd = f'python scripts/harness.py arch-dispatch "{proj.as_posix()}" --package "{p2_pkg}" --parent {_PARENT} --reviewer {_REV_1}'
			self.assertIsNone(epistemic_convergence.check('run_command', {'CommandLine': ok_cmd}, {'cwd': str(proj), 'conversationId': _PARENT}))
			ReviewStore.dispatch_package(proj, p2['package'], parent_id=_PARENT, reviewer_id=_REV_1)
			seen_abort_kw: dict = {}
			ag_r2 = proj / 'ag_r2.jsonl'
			ag_r2.write_text('\n'.join((json.dumps(r) for r in ({'step_index': 0, 'type': 'USER_INPUT', 'content': f"Audit {p1['package']}"}, {'step_index': 30, 'type': 'PLANNER_RESPONSE', 'content': v1.decode('utf-8')}, {'step_index': 31, 'type': 'USER_INPUT', 'content': f"Audit {p2['package']}"}, {'step_index': 32, 'type': 'PLANNER_RESPONSE', 'content': 'no receipt'}))) + '\n', encoding='utf-8')
			# @used-by :meth:`ArchM92Wt4WarmContinuationTests.test_05_r1_fixes_warm_abort_slice_compaction_detection_dispatch_gate_and_child_report()`
			def _abort_proof(*_a, **kw):
				seen_abort_kw.update(kw)
				return {'surface': 'antigravity-ui', 'agent_name': 'arch-auditor', 'native_log': str(ag_r2), 'parent_id': _PARENT, 'reviewer_id': _REV_1, 'final_step': 32, 'final_response': 'no receipt'}
			ab_res = DispatchAborter(proj, proof_fn=_abort_proof).abort(p2['package'], parent_id=_PARENT, reviewer_id=_REV_1, reason='Warm round failed')
			self.assertEqual(ReviewPackageState.ABORTED, ab_res['state'])
			self.assertEqual(30, seen_abort_kw.get('round_start_step'))
			self.assertEqual(p2['package_sha256'], seen_abort_kw.get('expected_package_sha256'))
			upward = f"Completed audit prep for {p2['package']} and result=\"approved\" fixture check."
			self.assertIsNone(epistemic_convergence.check('send_message', {'Recipient': _PARENT, 'Message': upward}, {'cwd': str(proj), 'conversationId': _REV_2}))
			self.assertIsNone(review_prompt.check('send_message', {'Recipient': _PARENT, 'Message': upward}, {'cwd': str(proj), 'conversationId': _REV_2, 'parentConversationId': _PARENT}))
			cmp_log = proj / 'cmp_rev.jsonl'
			cmp_log.write_text(json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'x'}) + '\n' + json.dumps({'step_index': 1, 'type': 'CHECKPOINT', 'content': 'compacted'}) + '\n', encoding='utf-8')
			v2 = json.dumps(_verdict(p2['package'], p2['package_sha256'], result='needs_changes', fid='F-2')).encode('utf-8')
			ReviewStore(proj, auth_fn=lambda *_a, **_kw: {'final_response_sha256': hashlib.sha256(v2).hexdigest(), 'final_step': 12, 'native_log': str(cmp_log), 'proof': 'ok'}).record_review(v2, parent_id=_PARENT, reviewer_id=_REV_2)
			(repo / 'src/a.py').write_text('class Alpha:\n\tdef run(self):\n\t\treturn 42\n', encoding='utf-8')
			p3 = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_spec('r3f'), repo=repo, files=['src/a.py', 'src/b.py'], issue_url=_ISSUE, remediation_log=['F-2=Fixed Alpha 2'])
			self.assertFalse(p3['convergence']['warm_continuation']['eligible'])
			self.assertEqual('reviewer_compacted', p3['convergence']['warm_continuation']['reset_reason'])
			with self.assertRaisesRegex(ValueError, 'terminal|cannot transition|already'):
				ReviewStore.dispatch_package(proj, p1['package'], parent_id=_PARENT, reviewer_id=None)
	# @used-by :mod:`unittest`
	def test_06_r2_fixes_ag_missing_receipt_abort_and_live_upward_send_message(self) -> None:
		from Df.Harness.Arch.DispatchAborter import DispatchAborter
		from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from agent_tools.gates import epistemic_convergence, review_prompt
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			proj, repo = self._seed_repo(root)
			p1 = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_spec('r2a'), repo=repo, files=['src/a.py', 'src/b.py'], issue_url=_ISSUE)
			ReviewStore.dispatch_package(proj, p1['package'], parent_id=_PARENT)
			ag_dir = root / 'ag-be'
			log_dir = ag_dir / 'brain' / _REV_1 / '.system_generated/logs'
			log_dir.mkdir(parents=True)
			valid_v = json.dumps(_verdict(p1['package'], p1['package_sha256'], result='needs_changes'))
			(log_dir / 'transcript_full.jsonl').write_text('\n'.join((json.dumps(r) for r in ({'step_index': 0, 'type': 'USER_INPUT', 'content': f"Audit {p1['package']}"}, {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': valid_v}))) + '\n', encoding='utf-8')
			db_ag = ag_dir / 'conversation_summaries.db'
			with closing(sqlite3.connect(db_ag)) as conn:
				conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT, parent_conversation_id TEXT, agent_name TEXT, status TEXT, not_fully_idle INTEGER)')
				conn.execute('INSERT INTO conversation_summaries VALUES (?,?,?,?,?)', (_REV_1, _PARENT, 'arch-auditor', 'CASCADE_RUN_STATUS_IDLE', 0))
				conn.execute('INSERT INTO conversation_summaries VALUES (?,?,?,?,?)', (_REV_2, _PARENT, 'self', 'CASCADE_RUN_STATUS_IDLE', 0))
				conn.commit()
			ag_paths = {'backend_dir': str(ag_dir), 'brain_dir': str(ag_dir / 'brain'), 'conversations_db': str(db_ag), 'instance': 'A6'}
			with patch('Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.resolve_target', return_value=('antigravity', None, 'A6')), patch('Df.Harness.lib.ag_inputs.dfh_antigravity_paths', return_value=ag_paths):
				ab_ag = DispatchAborter(proj, proof_fn=lambda *_a, **_kw: (_ for _ in ()).throw(ValueError('missing review_inputs'))).abort(p1['package'], parent_id=_PARENT, reviewer_id=_REV_1, reason='Omitted arch-review-input')
			self.assertEqual(ReviewPackageState.ABORTED, ab_ag['state'])
			child_tx = ag_dir / 'brain' / _REV_2 / '.system_generated/logs/transcript_full.jsonl'
			child_tx.parent.mkdir(parents=True, exist_ok=True)
			child_tx.write_text('', encoding='utf-8')
			p_child = ReviewStore.prepare_package(proj, _REV_2, kind='code_diff', spec_text=_spec('r2child'), repo=repo, files=['src/a.py', 'src/b.py'], issue_url=_ISSUE)
			live_pay = {'conversationId': _REV_2, 'cwd': str(proj), 'sessionId': _REV_2, 'transcriptPath': str(child_tx)}
			upward = f"Child worker finished {p_child['package']} and observed result=\"approved\"."
			self.assertIsNone(review_prompt.check('send_message', {'Recipient': _PARENT, 'Message': upward}, live_pay))
			self.assertIsNone(epistemic_convergence.check('send_message', {'Recipient': _PARENT, 'Message': upward}, live_pay))
	# @used-by :mod:`unittest`
	def test_07_r2_fixes_opencode_and_codex_compaction_detectors(self) -> None:
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			oc_db = root / 'opencode.db'
			with closing(sqlite3.connect(oc_db)) as conn:
				conn.execute('CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER)')
				conn.execute("INSERT INTO session_message VALUES ('m1','ses_oc1','compaction',5)")
				conn.commit()
			self.assertTrue(ConvergenceLedger.detect_proof_compaction({'surface': 'opencode-ui', 'native_log': str(oc_db), 'reviewer_id': 'ses_oc1', 'final_step': 6}))
			self.assertFalse(ConvergenceLedger.detect_proof_compaction({'surface': 'opencode-ui', 'native_log': str(oc_db), 'reviewer_id': 'ses_oc1', 'final_step': 4}))
			cx_log = root / 'codex_cmp.jsonl'
			cx_log.write_text(json.dumps({'type': 'compacted', 'payload': {}}) + '\n', encoding='utf-8')
			self.assertTrue(ConvergenceLedger.detect_proof_compaction({'surface': 'codex-ui', 'native_log': str(cx_log)}))
			idx: dict = {'reviews': [{'review_id': 'r1', 'reviewer_id': _REV_1}], 'aborted_dispatches': [], 'convergence_ledgers': {'k': {'artifact_key': 'k', 'active_reviewer_id': None, 'warm_rounds_used': 2}}}
			ConvergenceLedger.record_verdict(idx, {'subject_kind': 'code_diff', 'issue_url': _ISSUE, 'target_repo': str(root), 'module_hashes': {'src/a.py': 'h1'}}, {'result': 'needs_changes', 'findings': [{'id': 'F-1', 'severity': 'significant', 'status': 'open', 'target': 'src/a.py'}]}, review_id='r2', package_sha256='p2', parent_id=_PARENT, now_iso='2026-12-22T00:00:00Z', reviewer_id=_REV_1, reviewer_final_step=20)
			key = ConvergenceLedger.artifact_key(_ISSUE, 'code_diff', target_repo=str(root))
			self.assertIsNone(idx['convergence_ledgers'][key]['active_reviewer_id'])
			self.assertEqual(ConvergenceLedger.MAX_WARM_ROUNDS, idx['convergence_ledgers'][key]['warm_rounds_used'])
if '__main__' == __name__:
	unittest.main()
