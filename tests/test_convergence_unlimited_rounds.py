# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Remove HARD_BLOCKED and USER_ADR_REQUIRED round-cap locks from convergence gates": https://github.com/dmitry-ai/harness/issues/726
from __future__ import annotations
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_CONV_A = 'aaaaaaaa-1111-4111-8111-111111111111'
_CONV_B = 'bbbbbbbb-2222-4222-8222-222222222222'
_ISSUE = 'https://github.com/dmitry-ai/harness/issues/726'
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
_REV_PFX = 'dddddddd-4444-4444-8444-4444444444'
# @used-by :meth:`ConvergenceUnlimitedRoundsTests.test_01_rounds_1_to_5_and_normative_disagreement_stay_converging()`
# @used-by :meth:`ConvergenceUnlimitedRoundsTests.test_03_cross_layer_gates_fail_closed_through_round3_and_clear_on_round4()`
def _record(root: Path, prep: dict, rev_idx: int, *, result: str='needs_changes', grounded: bool=False, findings: list[dict] | None=None) -> dict:
	from Df.Harness.Arch.ReviewStore import ReviewStore
	ok = 'approved' == result or grounded
	check = {'pattern': 'State', 'category': 'Behavioral', 'participants_verified': ok, 'overengineering_risk': 'low' if ok else 'high', 'outcome': 'grounded' if ok else 'suboptimal_paradigm', 'evidence': 'Checked.'}
	verdict = {'schema_version': 1, 'review_mode': 'falsifier', 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'result': result, 'summary': f'R{rev_idx}.', 'pattern_checks': [check], 'findings': [] if 'approved' == result else (findings or [])}
	raw = json.dumps(verdict).encode('utf-8')
	return ReviewStore(root, auth_fn=lambda *_a, **_kw: {'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'ok'}).record_review(raw, parent_id=_CONV_A, reviewer_id=f'{_REV_PFX}{rev_idx:02d}')
# @used-by :meth:`ConvergenceUnlimitedRoundsTests.test_03_cross_layer_gates_fail_closed_through_round3_and_clear_on_round4()`
def _seed_repo(repo: Path, files: dict[str, str]) -> Path:
	for rel, content in files.items():
		p = repo / rel
		p.parent.mkdir(parents=True, exist_ok=True)
		p.write_text(content, encoding='utf-8', newline='\n')
	for args in (('init', '-b', 'main'), ('config', 'user.email', 't@example.com'), ('config', 'user.name', 'Test'), ('add', '.'), ('commit', '--no-verify', '-m', 'init')):
		subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True, creationflags=_NO_WINDOW)
	return repo
# @used-by :meth:`ConvergenceUnlimitedRoundsTests.test_01_rounds_1_to_5_and_normative_disagreement_stay_converging()`
# @used-by :meth:`ConvergenceUnlimitedRoundsTests.test_02_legacy_retired_lock_states_unblocked_while_single_flight_enforced()`
# @used-by :meth:`ConvergenceUnlimitedRoundsTests.test_03_cross_layer_gates_fail_closed_through_round3_and_clear_on_round4()`
def _spec(note: str, rel: str='scripts/mod.py') -> str:
	return f'- **Pattern:** State  \n- **Category:** Behavioral  \n- **Intent:** {note}  \n- **Participants:** `{rel}` (`Mod`)  \n- **Collaboration:** `Mod.run` advances non-blocking convergence states ({note}).  \n- **Consequences:** No terminal round-cap lockouts ({note}).  \n'
class ConvergenceUnlimitedRoundsTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_rounds_1_to_5_and_normative_disagreement_stay_converging(self) -> None:
		from Df.Harness.Arch.AdrPrecedentStore import AdrPrecedentStore
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		from Df.Harness.Arch.RemediationPolicy import RemediationPolicy
		from Df.Harness.Arch.ReviewStore import ReviewStore
		self.assertFalse(hasattr(ConvergenceLedger, 'HARD_BLOCKED'))
		self.assertFalse(hasattr(ConvergenceLedger, 'HARD_MAX_ROUNDS'))
		self.assertFalse(hasattr(ConvergenceLedger, 'USER_ADR_REQUIRED'))
		self.assertFalse(hasattr(RemediationPolicy, 'MAX_ROTATIONS'))
		f_norm = {'id': 'F-1', 'violation_class': 'suboptimal_paradigm', 'rule_id': 'arch-1:suboptimal_paradigm', 'severity': 'significant', 'status': 'open', 'target': 'scripts/mod.py', 'symbol': 'Mod', 'description': 'Normative paradigm objection.'}
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			for rnd in range(1, 6):
				prep = ReviewStore.prepare_package(proj, _CONV_A, kind='design', spec_text=_spec(f'round {rnd} revision'), issue_url=_ISSUE)
				self.assertTrue(prep['valid'])
				rec = _record(proj, prep, rnd, findings=[f_norm])
				conv = rec['convergence']
				self.assertEqual(ConvergenceLedger.CONVERGING, conv['state'])
				rem = conv.get('remediation') or {}
				self.assertNotEqual('blocked_report', rem.get('action'))
				if 2 <= rnd:
					self.assertIn('adr_escalation_card', rem)
			dec_rot = RemediationPolicy.decide({'artifact_key': f'{_ISSUE}::design', 'rotation_epoch': 5}, kind='code_diff', participant_count=2, audit_clusters=(), thrash_reasons=('repeat_stagnation',), repeat_set=('sig1',), regression_set=(), normative_findings=(f_norm,), round_idx=4)
			self.assertEqual(ConvergenceLedger.CONVERGING, dec_rot['state'])
			self.assertNotEqual('blocked_report', dec_rot['action'])
			self.assertIn('adr_escalation_card', dec_rot)
			consent = AdrPrecedentStore.verify_user_adr_consent({'requests': [{'id': 'r1', 'native_step': 1, 'text': 'Approve ADR precedent for Mod State.'}], 'clarifications': []})
			art_key = ConvergenceLedger.artifact_key(_ISSUE, 'design')
			adr = AdrPrecedentStore.record_precedent(proj, artifact_key=art_key, target='scripts/mod.py', symbol='Mod', violation_class='suboptimal_paradigm', decision='User explicitly approved State architecture for unlimited convergence.', issue_url=_ISSUE, consent=consent, parent_id=_CONV_A)
			self.assertEqual('scripts/mod.py|mod|suboptimal_paradigm', adr['precedent_key'])
	# @used-by :mod:`unittest`
	def test_02_legacy_retired_lock_states_unblocked_while_single_flight_enforced(self) -> None:
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Gate.EpistemicConvergenceGate import EpistemicConvergenceGate
		key = ConvergenceLedger.artifact_key(_ISSUE, 'code_diff', target_repo='C:/repo')
		finding = {'status': 'open', 'severity': 'significant', 'subject_kind': 'code_diff', 'parent_id': _CONV_A, 'issue_url': _ISSUE, 'target_repo': 'C:/repo', 'target': 'scripts/mod.py'}
		for legacy_state in ('CONTEXT_ROTATION_REQUIRED', 'HARD_BLOCKED', 'USER_ADR_REQUIRED'):
			idx = {'convergence_ledgers': {key: {'state': legacy_state, 'last_parent_id': _CONV_A, 'repeat_streak': 3, 'rotation_epoch': 1, 'remediation': {'state': legacy_state, 'action': 'blocked_report'}}}}
			chk = ConvergenceLedger.check_prepare_allowed(idx, issue_url=_ISSUE, kind='code_diff', parent_id=_CONV_A, target_repo='C:/repo')
			self.assertTrue(chk['allowed'])
			self.assertEqual(ConvergenceLedger.CONVERGING, chk['state'])
			self.assertFalse(FindingScopeSpecification.applies_to_write(finding, _CONV_B, 'scripts/mod.py', True, {}, repo_root='C:/repo', convergence_ledgers=idx['convergence_ledgers']))
			ConvergenceLedger.consume_rotation_on_prepare(idx, issue_url=_ISSUE, kind='code_diff', parent_id=_CONV_B, target_repo='C:/repo')
			self.assertEqual(ConvergenceLedger.CONVERGING, idx['convergence_ledgers'][key]['state'])
			self.assertEqual(2, idx['convergence_ledgers'][key]['rotation_epoch'])
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			p1 = ReviewStore.prepare_package(proj, _CONV_A, kind='design', spec_text=_spec('legacy gate test'), issue_url=_ISSUE)
			idx_p = proj / '\ua616/data/arch-reviews/index.json'
			idx = json.loads(idx_p.read_text(encoding='utf-8'))
			dkey = ConvergenceLedger.artifact_key(_ISSUE, 'design')
			idx.setdefault('convergence_ledgers', {})[dkey] = {'state': 'HARD_BLOCKED', 'thrash_reasons': ['hard_round_cap_exceeded']}
			idx_p.write_text(json.dumps(idx), encoding='utf-8')
			cmd = f'python scripts/harness.py arch-prepare "{proj.as_posix()}" --parent {_CONV_A} --kind design --issue {_ISSUE}'
			self.assertIsNone(EpistemicConvergenceGate.check('run_command', {'CommandLine': cmd}, {'cwd': proj.as_posix(), 'conversationId': _CONV_A}))
			self.assertIsNone(EpistemicConvergenceGate.check('invoke_subagent', {'TypeName': 'arch-auditor', 'Prompt': f"Audit {p1['package']} in {proj.as_posix()}"}, {'cwd': proj.as_posix(), 'conversationId': _CONV_A}))
			dup_err = EpistemicConvergenceGate.check('run_command', {'CommandLine': cmd}, {'cwd': proj.as_posix(), 'conversationId': _CONV_A})
			self.assertIn('DISPATCHED', dup_err or '')
	# @used-by :mod:`unittest`
	def test_03_cross_layer_gates_fail_closed_through_round3_and_clear_on_round4(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Gate.EpistemicConvergenceGate import EpistemicConvergenceGate
		from Df.Harness.Gate.StopChecksGate import StopChecksGate
		from agent_tools.arch.evaluator import evaluate_response_architecture
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo = _seed_repo(base / 'repo', {'rules/12-architecture.md': '# Architecture\n', 'scripts/mod.py': 'class Mod:\n\tdef run(self) -> int:\n\t\treturn 1\n'})
			f_open = {'id': 'F-1', 'violation_class': 'suboptimal_paradigm', 'rule_id': 'arch-1:suboptimal_paradigm', 'severity': 'significant', 'status': 'open', 'target': 'scripts/mod.py', 'symbol': 'Mod', 'description': 'Fix Mod.'}
			for rnd in (1, 2, 3):
				(repo / 'scripts/mod.py').write_text(f'class Mod:\n\tdef run(self) -> int:\n\t\treturn {rnd + 1}\n', encoding='utf-8', newline='\n')
				prep = ReviewStore.prepare_package(repo, _CONV_A, kind='code_diff', spec_text=_spec(f'r{rnd}'), repo=repo, files=['scripts/mod.py'], issue_url=_ISSUE)
				_record(repo, prep, rnd, findings=[f_open])
			self.assertTrue(any(('F-1' in e for e in Enforcement().verify_staged(repo, ['scripts/mod.py'], use_index=False, strict=True, conversation_id=_CONV_A))))
			ans_bad = evaluate_response_architecture(repo, {'touched_files': [str(repo / 'scripts/mod.py')], 'requests': []}, 'Completed.', conversation_id=_CONV_A)
			self.assertFalse(ans_bad['verified'])
			stop_bad = StopChecksGate().run({'status': 'prepared', 'prepared': {'response_file': ''}, 'readiness_check': {'verified': True}, 'arch_audit_check': ans_bad})
			self.assertIsNotNone(stop_bad)
			cmd_r4 = f'python scripts/harness.py arch-prepare "{repo.as_posix()}" --parent {_CONV_A} --kind code_diff --repo "{repo.as_posix()}" --issue {_ISSUE}'
			self.assertIsNone(EpistemicConvergenceGate.check('run_command', {'CommandLine': cmd_r4}, {'cwd': repo.as_posix(), 'conversationId': _CONV_A}))
			(repo / 'scripts/mod.py').write_text('class Mod:\n\tdef run(self) -> int:\n\t\treturn 5\n', encoding='utf-8', newline='\n')
			p4 = ReviewStore.prepare_package(repo, _CONV_A, kind='code_diff', spec_text=_spec('r4 clean'), repo=repo, files=['scripts/mod.py'], issue_url=_ISSUE)
			_record(repo, p4, 4, result='approved')
			self.assertEqual([], Enforcement().verify_staged(repo, ['scripts/mod.py'], use_index=False, strict=True, conversation_id=_CONV_A))
			ans_ok = evaluate_response_architecture(repo, {'touched_files': [str(repo / 'scripts/mod.py')], 'requests': []}, 'Completed.', conversation_id=_CONV_A)
			self.assertTrue(ans_ok['verified'])
			self.assertIsNone(StopChecksGate().run({'status': 'prepared', 'prepared': {'response_file': ''}, 'readiness_check': {'verified': True}, 'arch_audit_check': ans_ok}))
if '__main__' == __name__:
	unittest.main()
