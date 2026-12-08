# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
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
_ISSUE_556 = 'https://github.com/dmitry-ai/harness/issues/556'
_ISSUE_561 = 'https://github.com/dmitry-ai/harness/issues/561'
_ISSUE_573 = 'https://github.com/dmitry-ai/harness/issues/573'
_REV_PFX = 'cccccccc-3333-4333-8333-3333333333'
# @used-by :meth:`EpistemicConvergenceTests.test_01_replay_a388_556_converges_and_routes_r3_to_delta_verify()`
# @used-by :meth:`EpistemicConvergenceTests.test_02_replay_a330_561_40_modules_disjoint_stays_converging()`
# @used-by :meth:`EpistemicConvergenceTests.test_03_oscillation_repeat_hash_cycle_low_novelty_and_late_discovery_exemption()`
# @used-by :meth:`EpistemicConvergenceTests.test_04_design_split_and_compaction_guard()`
# @used-by :meth:`EpistemicConvergenceTests.test_05_code_diff_red_test_unblock_and_rotation_cap()`
# @used-by :meth:`EpistemicConvergenceTests.test_07_gate_enforces_compaction_rotation_via_recovery_receipt()`
def _record(root: Path, parent: str, rev_idx: int, prep: dict, *, result: str='needs_changes', grounded: bool=False, findings: list[dict] | None=None) -> dict:
	from Df.Harness.Arch.ReviewStore import ReviewStore
	check = {'pattern': 'Facade', 'category': 'Structural', 'participants_verified': grounded or 'approved' == result, 'overengineering_risk': 'low', 'outcome': 'grounded' if grounded or 'approved' == result else 'pattern_washing', 'evidence': 'Checked.'}
	verdict = {'schema_version': 1, 'review_mode': 'falsifier', 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'result': result, 'summary': f'R{rev_idx}.', 'pattern_checks': [check], 'findings': [] if 'approved' == result else (findings or [])}
	raw = json.dumps(verdict).encode('utf-8')
	return ReviewStore(root, auth_fn=lambda *_a, **_kw: {'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'ok'}).record_review(raw, parent_id=parent, reviewer_id=f'{_REV_PFX}{rev_idx:02d}')
# @used-by :meth:`EpistemicConvergenceTests.test_01_replay_a388_556_converges_and_routes_r3_to_delta_verify()`
# @used-by :meth:`EpistemicConvergenceTests.test_03_oscillation_repeat_hash_cycle_low_novelty_and_late_discovery_exemption()`
# @used-by :meth:`EpistemicConvergenceTests.test_05_code_diff_red_test_unblock_and_rotation_cap()`
def _seed_repo(repo: Path, files: dict[str, str]) -> Path:
	for rel, content in files.items():
		p = repo / rel
		p.parent.mkdir(parents=True, exist_ok=True)
		p.write_text(content, encoding='utf-8', newline='\n')
	for args in (('init', '-b', 'main'), ('config', 'user.email', 't@example.com'), ('config', 'user.name', 'Test'), ('add', '.'), ('commit', '--no-verify', '-m', 'init')):
		subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
	return repo
# @used-by :meth:`EpistemicConvergenceTests.test_01_replay_a388_556_converges_and_routes_r3_to_delta_verify()`
# @used-by :meth:`EpistemicConvergenceTests.test_02_replay_a330_561_40_modules_disjoint_stays_converging()`
# @used-by :meth:`EpistemicConvergenceTests.test_03_oscillation_repeat_hash_cycle_low_novelty_and_late_discovery_exemption()`
# @used-by :meth:`EpistemicConvergenceTests.test_04_design_split_and_compaction_guard()`
# @used-by :meth:`EpistemicConvergenceTests.test_05_code_diff_red_test_unblock_and_rotation_cap()`
# @used-by :meth:`EpistemicConvergenceTests.test_06_gate_never_locks_writes_enforces_single_flight_and_zero_lite_ask()`
# @used-by :meth:`EpistemicConvergenceTests.test_07_gate_enforces_compaction_rotation_via_recovery_receipt()`
def _spec(count: int, note: str) -> str:
	parts = ', '.join((f'`scripts/m{i:02d}.py`' for i in range(count)))
	return f'- **Pattern:** Facade  \n- **Category:** Structural  \n- **Intent:** {note}  \n- **Participants:** {parts}  \n- **Collaboration:** Ordered facade layers for {note}.  \n- **Consequences:** Convergent architecture ({note}).  \n'
class EpistemicConvergenceTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_replay_a388_556_converges_and_routes_r3_to_delta_verify(self) -> None:
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, repo = (base / 'proj', _seed_repo(base / 'repo', {f'scripts/m{i:02d}.py': f'class M{i:02d}:\n\tdef run(self) -> int:\n\t\treturn {i}\n' for i in range(17)}))
			files = [f'scripts/m{i:02d}.py' for i in range(17)]
			p1 = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec(17, '556-R1'), repo=repo, files=files, issue_url=_ISSUE_556)
			r1 = _record(proj, _CONV_A, 1, p1, findings=[{'id': f'F-1{i}', 'violation_class': 'pattern_washing', 'severity': 'significant', 'status': 'open', 'target': f'scripts/m0{i}.py', 'symbol': 'run', 'rule_id': 'r1', 'description': 'R1.'} for i in range(4)])
			self.assertEqual(ConvergenceLedger.CONVERGING, r1['convergence']['state'])
			self.assertEqual(8, r1['convergence']['max_rounds'])
			p2 = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec(17, '556-R2 fixed R1'), repo=repo, files=files, issue_url=_ISSUE_556)
			r2 = _record(proj, _CONV_A, 2, p2, findings=[{'id': f'F-2{i}', 'violation_class': 'participant_mismatch', 'severity': 'significant', 'status': 'open', 'target': f'scripts/m0{4 + i}.py', 'symbol': 'run', 'rule_id': 'r2', 'description': 'R2.'} for i in range(3)])
			self.assertEqual(ConvergenceLedger.CONVERGING, r2['convergence']['state'])
			p3 = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec(17, '556-R3 patterns verified'), repo=repo, files=files, issue_url=_ISSUE_556)
			r3 = _record(proj, _CONV_A, 3, p3, grounded=True, findings=[{'id': f'F-3{i}', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': f'scripts/m0{7 + i}.py', 'symbol': 'run', 'rule_id': 'r3', 'description': 'R3.'} for i in range(2)])
			self.assertEqual(ConvergenceLedger.DELTA_VERIFY, r3['convergence']['state'])
			self.assertEqual(p3['package_sha256'], r3['convergence']['base_approved_sha256'])
			(repo / 'scripts/m07.py').write_text('class M07:\n\tdef run(self) -> int:\n\t\treturn 70\n', encoding='utf-8', newline='\n')
			p4 = ReviewStore.prepare_package(proj, _CONV_A, kind='code_diff', spec_text=_spec(17, '556-R4 delta fix'), repo=repo, files=files, issue_url=_ISSUE_556)
			pkg4 = json.loads((proj / p4['package']).read_text(encoding='utf-8'))
			self.assertEqual(p3['package_sha256'], pkg4['delta_verify_context']['base_approved_sha256'])
			self.assertIn('scripts/m00.py', pkg4['delta_verify_context']['unchanged_pinned_modules'])
			self.assertIn('scripts/m07.py', pkg4['delta_verify_context']['changed_modules_since_base'])
			r4 = _record(proj, _CONV_A, 4, p4, result='approved')
			self.assertEqual(ConvergenceLedger.OPEN, r4['convergence']['state'])
	# @used-by :mod:`unittest`
	def test_02_replay_a330_561_40_modules_disjoint_stays_converging(self) -> None:
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			for idx, (cnt, off) in enumerate(((5, 0), (2, 5), (3, 7)), 1):
				prep = ReviewStore.prepare_package(proj, _CONV_A, kind='design', spec_text=_spec(40, f'561-R{idx} distinct revision {idx}'), issue_url=_ISSUE_561)
				self.assertEqual(7, len(prep['audit_clusters']))
				findings = [{'id': f'R{idx}-F{j}', 'violation_class': 'participant_mismatch', 'severity': 'significant', 'status': 'open', 'target': f'scripts/m{off + j:02d}.py', 'symbol': 'run', 'rule_id': f'c{idx}', 'description': 'Disjoint.'} for j in range(cnt)]
				rec = _record(proj, _CONV_A, idx, prep, findings=findings)
				self.assertEqual(ConvergenceLedger.CONVERGING, rec['convergence']['state'])
				self.assertEqual(8, rec['convergence']['max_rounds'])
			p4 = ReviewStore.prepare_package(proj, _CONV_A, kind='design', spec_text=_spec(40, '561-R4 converged cleanly'), issue_url=_ISSUE_561)
			self.assertTrue(p4['valid'])
	# @used-by :mod:`unittest`
	def test_03_oscillation_repeat_hash_cycle_low_novelty_and_late_discovery_exemption(self) -> None:
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, repo = (base / 'proj_osc', _seed_repo(base / 'repo_osc', {'scripts/m00.py': 'class M00:\n\tpass\n', 'scripts/m01.py': 'class M01:\n\tpass\n'}))
			p1 = ReviewStore.prepare_package(proj, _CONV_A, kind='design', spec_text=_spec(2, 'osc round one alpha'), issue_url=_ISSUE_573)
			_record(proj, _CONV_A, 1, p1, findings=[{'id': 'A', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/m00.py', 'symbol': 's1', 'rule_id': 'r1', 'description': 'A.'}])
			p2 = ReviewStore.prepare_package(proj, _CONV_A, kind='design', spec_text=_spec(2, 'osc round two beta completely revised'), issue_url=_ISSUE_573)
			_record(proj, _CONV_A, 2, p2, findings=[{'id': 'B', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/m01.py', 'symbol': 's2', 'rule_id': 'r2', 'description': 'B.'}])
			p3 = ReviewStore.prepare_package(proj, _CONV_A, kind='design', spec_text=_spec(2, 'osc round three gamma regression'), issue_url=_ISSUE_573)
			r3 = _record(proj, _CONV_A, 3, p3, findings=[{'id': 'A2', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/m00.py', 'symbol': 's1', 'rule_id': 'r1', 'description': 'Regressed A.'}])
			self.assertEqual(ConvergenceLedger.CONTEXT_ROTATION_REQUIRED, r3['convergence']['state'])
			self.assertIn('oscillation_regression', r3['convergence']['thrash_reasons'])
			proj_late = base / 'proj_late'
			pl1 = ReviewStore.prepare_package(proj_late, _CONV_A, kind='code_diff', spec_text=_spec(2, 'late-R1'), repo=repo, files=['scripts/m00.py', 'scripts/m01.py'], issue_url=_ISSUE_573)
			rl1 = _record(proj_late, _CONV_A, 1, pl1, findings=[{'id': 'L1', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/m00.py', 'description': 'Flag m00.'}])
			self.assertEqual(1, rl1['convergence']['effective_rounds'])
			(repo / 'scripts/m00.py').write_text('class M00:\n\tval = 2\n', encoding='utf-8', newline='\n')
			pl2 = ReviewStore.prepare_package(proj_late, _CONV_A, kind='code_diff', spec_text=_spec(2, 'late-R2 edited m00 only'), repo=repo, files=['scripts/m00.py', 'scripts/m01.py'], issue_url=_ISSUE_573)
			rl2 = _record(proj_late, _CONV_A, 2, pl2, findings=[{'id': 'L2', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/m01.py', 'description': 'Late finding on unchanged m01.'}])
			self.assertEqual(1, rl2['convergence']['effective_rounds'])
			self.assertEqual(ConvergenceLedger.CONVERGING, rl2['convergence']['state'])
			proj_nov = base / 'proj_nov'
			long_spec = _spec(2, 'novelty check ' + ('detailed architectural specification text ' * 8))
			pn1 = ReviewStore.prepare_package(proj_nov, _CONV_A, kind='design', spec_text=long_spec + 'v1.\n', issue_url=_ISSUE_573)
			_record(proj_nov, _CONV_A, 1, pn1, findings=[{'id': 'N1', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/m00.py', 'symbol': 'x', 'rule_id': 'r', 'description': 'Repeat.'}])
			pn2 = ReviewStore.prepare_package(proj_nov, _CONV_A, kind='design', spec_text=long_spec + 'v2.\n', issue_url=_ISSUE_573)
			rn2 = _record(proj_nov, _CONV_A, 2, pn2, findings=[{'id': 'N2', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/m00.py', 'symbol': 'x', 'rule_id': 'r', 'description': 'Still repeated.'}])
			self.assertEqual(ConvergenceLedger.CONTEXT_ROTATION_REQUIRED, rn2['convergence']['state'])
			self.assertIn('low_novelty_resubmission', rn2['convergence']['thrash_reasons'])
	# @used-by :mod:`unittest`
	def test_04_design_split_and_compaction_guard(self) -> None:
		from Df.Harness.Arch.RemediationPolicy import RemediationPolicy
		from Df.Harness.Arch.ReviewStore import ReviewStore
		self.assertFalse(RemediationPolicy.should_rotate_for_compaction(1))
		self.assertTrue(RemediationPolicy.should_rotate_for_compaction(2))
		with tempfile.TemporaryDirectory() as td:
			proj_d = Path(td).resolve() / 'proj_d'
			pd1 = ReviewStore.prepare_package(proj_d, _CONV_A, kind='design', spec_text=_spec(10, 'big design r1'), issue_url=_ISSUE_573)
			_record(proj_d, _CONV_A, 1, pd1, findings=[{'id': 'D1', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/m00.py', 'symbol': 'a', 'rule_id': 'r', 'description': 'S1.'}])
			pd2 = ReviewStore.prepare_package(proj_d, _CONV_A, kind='design', spec_text=_spec(10, 'big design r2 with major rewrite'), issue_url=_ISSUE_573)
			_record(proj_d, _CONV_A, 2, pd2, findings=[{'id': 'D2', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/m00.py', 'symbol': 'a', 'rule_id': 'r', 'description': 'S2.'}])
			pd3 = ReviewStore.prepare_package(proj_d, _CONV_A, kind='design', spec_text=_spec(10, 'big design r3 third distinct rewrite'), issue_url=_ISSUE_573)
			rd3 = _record(proj_d, _CONV_A, 3, pd3, findings=[{'id': 'D3', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/m00.py', 'symbol': 'a', 'rule_id': 'r', 'description': 'S3.'}])
			self.assertEqual('split_design_into_child_tasks', rd3['convergence']['remediation']['action'])
			with self.assertRaisesRegex(ValueError, 'CONTEXT_ROTATION_REQUIRED'):
				ReviewStore.prepare_package(proj_d, _CONV_A, kind='design', spec_text=_spec(10, 'still 10 modules'), issue_url=_ISSUE_573)
			pd_split = ReviewStore.prepare_package(proj_d, _CONV_A, kind='design', spec_text=_spec(5, 'split into 5-module child'), issue_url=_ISSUE_573)
			self.assertTrue(pd_split['valid'])
			with self.assertRaisesRegex(ValueError, 'CONTEXT_ROTATION_REQUIRED'):
				ReviewStore.prepare_package(proj_d, _CONV_A, kind='design', spec_text=_spec(5, 'compaction guard check'), issue_url=_ISSUE_573, compaction_count=2)
	# @used-by :mod:`unittest`
	def test_05_code_diff_red_test_unblock_and_rotation_cap(self) -> None:
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo = _seed_repo(base / 'repo_c', {'rules/12-architecture.md': '# Architecture\n', 'scripts/m00.py': 'class M00:\n\tdef run(self) -> int:\n\t\treturn 1\n', 'tests/test_m00.py': 'def test_ok():\n\tassert True\n'})
			proj_c = repo
			pc1 = ReviewStore.prepare_package(proj_c, _CONV_A, kind='code_diff', spec_text=_spec(1, 'code r1'), repo=repo, files=['scripts/m00.py'], issue_url=_ISSUE_573)
			_record(proj_c, _CONV_A, 1, pc1, findings=[{'id': 'C1', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/m00.py', 'symbol': 'run', 'rule_id': 'r', 'description': 'C1.'}])
			self.assertIn('C1', Enforcement.evaluate_pre_tool_use('edit_file', {'Path': str(repo / 'scripts/m00.py'), 'Target': 'return 1', 'Replacement': 'return 9'}, {'cwd': str(repo), 'conversationId': _CONV_B}) or '')
			(repo / 'scripts/m00.py').write_text('class M00:\n\tdef run(self) -> int:\n\t\treturn 2\n', encoding='utf-8', newline='\n')
			pc2 = ReviewStore.prepare_package(proj_c, _CONV_A, kind='code_diff', spec_text=_spec(1, 'code r2 major edit'), repo=repo, files=['scripts/m00.py'], issue_url=_ISSUE_573)
			_record(proj_c, _CONV_A, 2, pc2, findings=[{'id': 'C2', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/m00.py', 'symbol': 'run', 'rule_id': 'r', 'description': 'C2.'}])
			(repo / 'scripts/m00.py').write_text('class M00:\n\tdef run(self) -> int:\n\t\treturn 3\n', encoding='utf-8', newline='\n')
			pc3 = ReviewStore.prepare_package(proj_c, _CONV_A, kind='code_diff', spec_text=_spec(1, 'code r3 third edit'), repo=repo, files=['scripts/m00.py'], issue_url=_ISSUE_573)
			rc3 = _record(proj_c, _CONV_A, 3, pc3, findings=[{'id': 'C3', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/m00.py', 'symbol': 'run', 'rule_id': 'r', 'description': 'C3.'}])
			self.assertEqual('add_red_first_test_or_rotate', rc3['convergence']['remediation']['action'])
			self.assertIsNone(Enforcement.evaluate_pre_tool_use('edit_file', {'Path': str(repo / 'scripts/m00.py'), 'Target': 'return 3', 'Replacement': 'return 4'}, {'cwd': str(repo), 'conversationId': _CONV_B}))
			(repo / 'tests/test_m00_red.py').write_text('def test_red_first():\n\tassert 4 == 4\n', encoding='utf-8', newline='\n')
			pc_unblocked = ReviewStore.prepare_package(proj_c, _CONV_A, kind='code_diff', spec_text=_spec(1, 'code r4 with red test'), repo=repo, files=['scripts/m00.py'], issue_url=_ISSUE_573)
			self.assertTrue(pc_unblocked['valid'])
			pc_rot = ReviewStore.prepare_package(proj_c, _CONV_B, kind='code_diff', spec_text=_spec(1, 'code r5 fresh context rotation'), repo=repo, files=['scripts/m00.py'], issue_url=_ISSUE_573)
			_record(proj_c, _CONV_B, 5, pc_rot, findings=[{'id': 'C5', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/m00.py', 'symbol': 'run', 'rule_id': 'r', 'description': 'Still open.'}])
			(repo / 'scripts/m00.py').write_text('class M00:\n\tdef run(self) -> int:\n\t\treturn 5\n', encoding='utf-8', newline='\n')
			pc6 = ReviewStore.prepare_package(proj_c, _CONV_B, kind='code_diff', spec_text=_spec(1, 'code r6 post-rotation repeat'), repo=repo, files=['scripts/m00.py'], issue_url=_ISSUE_573)
			rc6 = _record(proj_c, _CONV_B, 6, pc6, findings=[{'id': 'C6', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/m00.py', 'symbol': 'run', 'rule_id': 'r', 'description': 'Post-rotation repeat.'}])
			self.assertEqual(ConvergenceLedger.HARD_BLOCKED, rc6['convergence']['state'])
	# @used-by :mod:`unittest`
	def test_06_gate_never_locks_writes_enforces_single_flight_and_zero_lite_ask(self) -> None:
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Gate.EpistemicConvergenceGate import EpistemicConvergenceGate
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		import agent_tools.gates.epistemic_convergence as gate_shim
		self.assertEqual(frozenset({'invoke_subagent', 'run_command'}), gate_shim.TOOLS)
		self.assertNotIn('write_file', gate_shim.TOOLS)
		self.assertNotIn('edit_file', gate_shim.TOOLS)
		self.assertIn('epistemic_convergence', GateEnforcementPolicy.NON_WAIVABLE_PRE_TOOL_MODULES)
		self.assertIn('EPISTEMIC-CONVERGENCE-GATE', {g['name'] for g in PreToolRegistry.discover()})
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			p1 = ReviewStore.prepare_package(proj, _CONV_A, kind='design', spec_text=_spec(2, 'single flight r1'), issue_url=_ISSUE_573)
			self.assertIsNone(EpistemicConvergenceGate.check('write_file', {'Path': str(proj / 'scripts/m00.py'), 'Content': 'x'}, {'cwd': str(proj), 'conversationId': _CONV_A}))
			self.assertIsNone(EpistemicConvergenceGate.check('invoke_subagent', {'TypeName': 'arch-auditor', 'Prompt': f"Audit {p1['package']} in {proj.as_posix()}"}, {'cwd': str(proj), 'conversationId': _CONV_A}))
			cmd_dup = f'python scripts/harness.py arch-prepare "{proj.as_posix()}" --parent {_CONV_A} --kind design --issue {_ISSUE_573}'
			err_dup = EpistemicConvergenceGate.check('run_command', {'CommandLine': cmd_dup}, {'cwd': str(proj), 'conversationId': _CONV_A})
			self.assertIsNotNone(err_dup)
			self.assertIn('DISPATCHED', err_dup or '')
			self.assertNotIn('lite', (err_dup or '').lower())
			self.assertNotIn('ask_question', (err_dup or '').lower())
	# 2026-12-08 "Implement TurnCompactionAdapter and DispatchAborter trace-defect duality": https://github.com/dmitry-ai/harness/issues/609
	# @used-by :mod:`unittest`
	def test_07_gate_enforces_compaction_rotation_via_recovery_receipt(self) -> None:
		from Df.Harness.Arch.ReviewStore import ReviewStore
		import agent_tools.gates.epistemic_convergence as gate_shim
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			p1 = ReviewStore.prepare_package(proj, _CONV_A, kind='design', spec_text=_spec(2, 'compaction gate r1'), issue_url=_ISSUE_573)
			_record(proj, _CONV_A, 1, p1, findings=[{'id': 'K1', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/m00.py', 'symbol': 'run', 'rule_id': 'r', 'description': 'K1.'}])
			turns_dir = proj / '\ua616/data/turns'
			turns_dir.mkdir(parents=True, exist_ok=True)
			(turns_dir / 'tk-one.json').write_text(json.dumps({'key': 'tk-one', 'conversation_id': _CONV_A, 'status': 'open', 'native_start_step': 1}), encoding='utf-8')
			(turns_dir / 'tk-one-checkpoint-recovery.json').write_text(json.dumps({'checkpoint_steps': [120]}), encoding='utf-8')
			cmd = f'python scripts/harness.py arch-prepare "{proj.as_posix()}" --parent {_CONV_A} --kind design --issue {_ISSUE_573}'
			self.assertIsNone(gate_shim.check('run_command', {'CommandLine': cmd}, {'cwd': str(proj), 'conversationId': _CONV_A}))
			(turns_dir / 'tk-one-checkpoint-recovery.json').write_text(json.dumps({'checkpoint_steps': [120, 240]}), encoding='utf-8')
			err_comp = gate_shim.check('run_command', {'CommandLine': cmd}, {'cwd': str(proj), 'conversationId': _CONV_A})
			self.assertIsNotNone(err_comp)
			self.assertIn('CONTEXT_ROTATION_REQUIRED', err_comp or '')
			self.assertNotIn('lite', (err_comp or '').lower())
if '__main__' == __name__:
	unittest.main()
