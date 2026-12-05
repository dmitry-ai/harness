# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Implement ThrashCircuitState and ArchThrashGate anti-thrashing circuit breaker": https://github.com/dmitry-ai/harness/issues/520
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import hashlib
import json
import subprocess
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
ISSUE_A = 'https://github.com/dmitry-ai/harness/issues/507'
ISSUE_B = 'https://github.com/dmitry-ai/harness/issues/520'
RESP_TEXT = '## Target Architecture\n\nImplement `src/thrash.py` with `class ThrashCircuitState` in `PreToolUse` registry.  \n- **Pattern:** State  \n- **Category:** Behavioral  \n- **Intent:** Track circuit health.  \n- **Participants:** `ThrashCircuitState`, `ReviewStore`  \n- **Collaboration:** Store delegates transitions.  \n- **Consequences:** Halts retry loops.  \n\n# Notes\nInitial note.  \n'
REVIEWER = 'cccccccc-3333-4333-8333-333333333333'
SPEC_TEXT = '- **Pattern:** State\n- **Category:** Behavioral\n- **Intent:** Track anti-thrashing circuit state.\n- **Participants:** `ThrashCircuitState`, `ReviewStore`\n- **Collaboration:** Store delegates transitions.\n- **Consequences:** Halts retry loops.\n'
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_arch_thrash_gate_invoke_subagent_dispatch_blocking_and_non_arch_ignore()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_r1_remediation_escape_extraction_worktree_store_and_idempotent_replay()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_r1_remediation_spec_file_cache_idempotent_prepare_chained_cmd_and_multi_pkg_prompt()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_r2_f1_f4_atomic_multi_ref_dispatch_nested_v2_and_backtick_sha()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_r2_f3_stale_worktree_and_cross_repo_write_lock()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_r3_f1_reverse_cross_repo_and_stale_worktree_write_isolation()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_r3_f2_external_repo_escape_churn_no_untracked_index_and_counter_isolation()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_r3_f3_v2_nested_prefix_root_and_write_index_context()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_review_store_blocks_uncached_prepare_on_dispatched_or_tripped_and_allows_cached()`
def _idx_path(root: Path) -> Path:
	return root / '\ua616/data/arch-reviews/index.json'
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_r3_f1_reverse_cross_repo_and_stale_worktree_write_isolation()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_r3_f2_external_repo_escape_churn_no_untracked_index_and_counter_isolation()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_r3_f3_v2_nested_prefix_root_and_write_index_context()`
def _init_git_repo(repo: Path, remote_url: str | None=None) -> Path:
	(repo / 'src').mkdir(parents=True, exist_ok=True)
	subprocess.run(['git', '--no-optional-locks', '-C', str(repo), 'init', '-b', 'main'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
	if None is not remote_url:
		subprocess.run(['git', '--no-optional-locks', '-C', str(repo), 'remote', 'add', 'origin', remote_url], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
	return repo
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_arch_thrash_gate_command_blocks_uncached_and_allows_cached_prepare()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_arch_thrash_gate_invoke_subagent_dispatch_blocking_and_non_arch_ignore()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_arch_thrash_gate_write_and_edit_escape_churn_codec_exemption_and_tripped_lock()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_r1_remediation_escape_extraction_worktree_store_and_idempotent_replay()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_r1_remediation_spec_file_cache_idempotent_prepare_chained_cmd_and_multi_pkg_prompt()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_r2_f1_f4_atomic_multi_ref_dispatch_nested_v2_and_backtick_sha()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_r2_f3_stale_worktree_and_cross_repo_write_lock()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_r3_f1_reverse_cross_repo_and_stale_worktree_write_isolation()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_review_store_blocks_uncached_prepare_on_dispatched_or_tripped_and_allows_cached()`
def _record_verdict(root: Path, prep: dict, parent_id: str, *, result: str='approved', fid: str | None=None, target: str='Participants') -> dict:
	from Df.Harness.Arch.ReviewStore import ReviewStore
	ok = 'approved' == result
	findings = [] if ok else [{'id': fid or 'F-1', 'violation_class': 'missing_pattern', 'severity': 'significant', 'target': target, 'description': 'Missing state guard.', 'status': 'open'}]
	check = {'pattern': 'State', 'category': 'Behavioral', 'participants_verified': ok, 'overengineering_risk': 'low', 'outcome': 'grounded' if ok else 'missing_pattern', 'evidence': 'Checked.'}
	raw = json.dumps({'schema_version': 1, 'review_mode': 'falsifier', 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'result': result, 'summary': 'Verdict.', 'pattern_checks': [check], 'findings': findings}).encode('utf-8')
	return ReviewStore(root, auth_fn=lambda *a, **kw: {'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'ok'}).record_review(raw, parent_id=parent_id, reviewer_id=REVIEWER)
# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_progress_aware_circuit_allows_monotonic_convergence_and_resets_on_approval()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_progress_aware_circuit_trips_on_stall_oscillation_regression_half_open_and_ceiling()`
def _record_verdict_specs(root: Path, prep: dict, parent_id: str, *, result: str, finding_specs: list[tuple[str, str, str]], grounded_count: int=0, total_patterns: int=2) -> dict:
	from Df.Harness.Arch.ReviewStore import ReviewStore
	findings = [{'id': f'F-{idx}', 'target': tgt, 'violation_class': vcls, 'severity': sev, 'description': f'Finding {idx}.', 'status': 'open'} for idx, (tgt, vcls, sev) in enumerate(finding_specs, 1)]
	checks = [{'pattern': 'State', 'category': 'Behavioral', 'participants_verified': idx < grounded_count, 'overengineering_risk': 'low', 'outcome': 'grounded' if idx < grounded_count else 'missing_pattern', 'evidence': 'Checked.'} for idx in range(total_patterns)]
	raw = json.dumps({'schema_version': 1, 'review_mode': 'falsifier', 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'result': result, 'summary': 'Verdict.', 'pattern_checks': checks, 'findings': findings}).encode('utf-8')
	return ReviewStore(root, auth_fn=lambda *a, **kw: {'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'ok'}).record_review(raw, parent_id=parent_id, reviewer_id=REVIEWER)
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_arch_thrash_gate_command_blocks_uncached_and_allows_cached_prepare()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_arch_thrash_gate_invoke_subagent_dispatch_blocking_and_non_arch_ignore()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_arch_thrash_gate_write_and_edit_escape_churn_codec_exemption_and_tripped_lock()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_progress_aware_circuit_allows_monotonic_convergence_and_resets_on_approval()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_progress_aware_circuit_trips_on_stall_oscillation_regression_half_open_and_ceiling()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_r1_remediation_escape_extraction_worktree_store_and_idempotent_replay()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_r1_remediation_spec_file_cache_idempotent_prepare_chained_cmd_and_multi_pkg_prompt()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_r2_f1_f4_atomic_multi_ref_dispatch_nested_v2_and_backtick_sha()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_r2_f2_crlf_probe_global_cli_flags_and_py_flags()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_r2_f3_stale_worktree_and_cross_repo_write_lock()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_r3_f1_reverse_cross_repo_and_stale_worktree_write_isolation()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_r3_f2_external_repo_escape_churn_no_untracked_index_and_counter_isolation()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_r3_f3_v2_nested_prefix_root_and_write_index_context()`
# @used-by :meth:`ArchThrashCircuitBreakerTests.test_review_store_blocks_uncached_prepare_on_dispatched_or_tripped_and_allows_cached()`
def _seed_governed_repo(base: Path) -> Path:
	repo = base / 'repo'
	(repo / 'rules').mkdir(parents=True)
	(repo / 'rules/12-architecture.md').write_text('# Architecture\n', encoding='utf-8')
	subprocess.run(['git', '--no-optional-locks', '-C', str(repo), 'init', '-b', 'main'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
	return repo
class ArchThrashCircuitBreakerTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_arch_thrash_gate_command_blocks_uncached_and_allows_cached_prepare(self) -> None:
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		reg = PreToolRegistry()
		with tempfile.TemporaryDirectory() as td:
			repo = _seed_governed_repo(Path(td).resolve())
			(repo / 'src').mkdir()
			(repo / 'src/mod.py').write_text('class Mod:\n\tpass\n', encoding='utf-8')
			(repo / 'src/other.py').write_text('class Other:\n\tpass\n', encoding='utf-8')
			p1 = ReviewStore.prepare_package(repo, CONV_A, kind='code_diff', spec_text=SPEC_TEXT, repo=repo, files=['src/mod.py'], issue_url=ISSUE_A)
			self.assertTrue(ReviewStore.mark_package_dispatched(repo, p1['package'], parent_id=CONV_A)['allowed'])
			cmd_uncached = f'python scripts/harness.py arch-prepare "{repo}" --parent {CONV_A} --kind code_diff --repo "{repo}" --file src/mod.py --issue {ISSUE_A}'
			with patch.object(subprocess, 'run', wraps=subprocess.run) as spy:
				dec_deny = reg.run('run_command', {'CommandLine': cmd_uncached}, {'cwd': str(repo), 'conversationId': CONV_A})
				dec_echo = reg.run('run_command', {'CommandLine': 'echo "harness.py arch-prepare"'}, {'cwd': str(repo), 'conversationId': CONV_A})
				self.assertEqual(0, spy.call_count)
			self.assertEqual('deny', dec_deny['decision'])
			self.assertIn('ARCH-THRASH-GATE', dec_deny['reason'])
			self.assertEqual('allow', dec_echo['decision'])
			_record_verdict(repo, p1, CONV_A, result='approved')
			p_nc1 = ReviewStore.prepare_package(repo, CONV_A, kind='code_diff', spec_text=SPEC_TEXT + 'R1.\n', repo=repo, files=['src/other.py'], issue_url=ISSUE_A)
			_record_verdict(repo, p_nc1, CONV_A, result='needs_changes', fid='F-C1', target='src/other.py')
			p_nc2 = ReviewStore.prepare_package(repo, CONV_A, kind='code_diff', spec_text=SPEC_TEXT + 'R2.\n', repo=repo, files=['src/other.py'], issue_url=ISSUE_A)
			_record_verdict(repo, p_nc2, CONV_A, result='needs_changes', fid='F-C2', target='src/other.py')
			cmd_other = f'python scripts/harness.py arch-prepare "{repo}" --parent {CONV_A} --kind code_diff --repo "{repo}" --file src/other.py --issue {ISSUE_A}'
			self.assertEqual('deny', reg.run('run_command', {'CommandLine': cmd_other}, {'cwd': str(repo), 'conversationId': CONV_A})['decision'])
			self.assertEqual('allow', reg.run('run_command', {'CommandLine': cmd_uncached}, {'cwd': str(repo), 'conversationId': CONV_A})['decision'])
			p_resp = ReviewStore.prepare_package(repo, CONV_A, kind='response', response_text=RESP_TEXT)
			_record_verdict(repo, p_resp, CONV_A, result='approved')
			rf_ok = repo / 'resp_ok.md'
			rf_ok.write_bytes(RESP_TEXT.replace('Initial note.', 'Tweaked note.').encode('utf-8'))
			rf_new = repo / 'resp_new.md'
			rf_new.write_bytes(RESP_TEXT.replace('ThrashCircuitState', 'OtherCircuitState').encode('utf-8'))
			p_r1 = ReviewStore.prepare_package(repo, CONV_A, kind='response', response_text=RESP_TEXT.replace('ThrashCircuitState', 'PendingCircuitState'))
			self.assertTrue(ReviewStore.mark_package_dispatched(repo, p_r1['package'], parent_id=CONV_A)['allowed'])
			cmd_r_ok = f'python scripts/harness.py arch-prepare "{repo}" --parent {CONV_A} --kind response --response-file "{rf_ok}"'
			cmd_r_bad = f'python scripts/harness.py arch-prepare "{repo}" --parent {CONV_A} --kind response --response-file "{rf_new}"'
			self.assertEqual('allow', reg.run('run_command', {'CommandLine': cmd_r_ok}, {'cwd': str(repo), 'conversationId': CONV_A})['decision'])
			self.assertEqual('deny', reg.run('run_command', {'CommandLine': cmd_r_bad}, {'cwd': str(repo), 'conversationId': CONV_A})['decision'])
	# @used-by :mod:`unittest`
	def test_arch_thrash_gate_invoke_subagent_dispatch_blocking_and_non_arch_ignore(self) -> None:
		from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		reg = PreToolRegistry()
		with tempfile.TemporaryDirectory() as td:
			repo = _seed_governed_repo(Path(td).resolve())
			wt = repo / '\ua616/data/worktrees/wt-520'
			wt.mkdir(parents=True)
			p1 = ReviewStore.prepare_package(repo, CONV_A, kind='design', spec_text=SPEC_TEXT, issue_url=ISSUE_A)
			p2 = ReviewStore.prepare_package(repo, CONV_A, kind='design', spec_text=SPEC_TEXT + 'Alt.\n', issue_url=ISSUE_A)
			with patch.object(subprocess, 'run', wraps=subprocess.run) as spy:
				for other_type in ('self', 'research'):
					self.assertEqual('allow', reg.run('invoke_subagent', {'TypeName': other_type, 'Prompt': f"Inspect {p1['package']}"}, {'cwd': str(repo), 'conversationId': CONV_A})['decision'])
				dec_ok = reg.run('invoke_subagent', {'TypeName': 'arch-auditor', 'Prompt': f"Audit {p1['package']} strictly."}, {'cwd': str(wt), 'conversationId': CONV_A})
				self.assertEqual(0, spy.call_count)
			self.assertEqual('allow', dec_ok['decision'])
			idx1 = json.loads(_idx_path(repo).read_text(encoding='utf-8'))
			self.assertEqual(ReviewPackageState.DISPATCHED, idx1['packages'][p1['package_sha256']]['state'])
			dec_dup = reg.run('invoke_subagent', {'TypeName': 'arch-auditor', 'Prompt': f"Audit {p2['package']} strictly."}, {'cwd': str(repo), 'conversationId': CONV_A})
			self.assertEqual('deny', dec_dup['decision'])
			self.assertIn('ARCH-THRASH-GATE', dec_dup['reason'])
			self.assertEqual('allow', reg.run('invoke_subagent', {'TypeName': 'arch-auditor', 'Prompt': f"Retry package_sha256={p1['package_sha256']}"}, {'cwd': str(repo), 'conversationId': CONV_A})['decision'])
			_record_verdict(repo, p1, CONV_A, result='needs_changes', fid='F-D1')
			self.assertEqual('allow', reg.run('invoke_subagent', {'TypeName': 'arch-auditor', 'Prompt': f"Audit {p2['package']}"}, {'cwd': str(repo), 'conversationId': CONV_A})['decision'])
			_record_verdict(repo, p2, CONV_A, result='needs_changes', fid='F-D2')
			idx2 = json.loads(_idx_path(repo).read_text(encoding='utf-8'))
			idx2['packages']['f' * 64] = {'package': '\ua616/data/arch-reviews/packages/design-third.json', 'parent_id': CONV_A, 'issue_url': ISSUE_A, 'subject_kind': 'design', 'state': ReviewPackageState.FROZEN, 'scope_key': ReviewPackageState.scope_key(CONV_A, ISSUE_A, 'design'), 'module_hashes': {}}
			_idx_path(repo).write_text(json.dumps(idx2, ensure_ascii=False, indent='\t'), encoding='utf-8')
			dec_trip = reg.run('invoke_subagent', {'TypeName': 'arch-auditor', 'Prompt': 'Audit \ua616/data/arch-reviews/packages/design-third.json'}, {'cwd': str(repo), 'conversationId': CONV_A})
			self.assertEqual('deny', dec_trip['decision'])
			self.assertIn('TRIPPED_LOCKED', dec_trip['reason'])
	# @used-by :mod:`unittest`
	def test_arch_thrash_gate_write_and_edit_escape_churn_codec_exemption_and_tripped_lock(self) -> None:
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Gate.ArchThrashGate import ArchThrashGate
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		gate = ArchThrashGate()
		self.assertEqual('ARCH-THRASH-GATE', ArchThrashGate.NAME)
		self.assertEqual(135, ArchThrashGate.PRIORITY)
		self.assertEqual(ArchThrashGate.TOOLS, PreToolRegistry.BUILTIN_TOOLS_MANIFEST.get('arch_thrash'))
		with tempfile.TemporaryDirectory() as td:
			repo = _seed_governed_repo(Path(td).resolve())
			parser_f = repo / 'src/parser.py'
			parser_f.parent.mkdir(parents=True)
			parser_f.write_text('VAL = 1\n', encoding='utf-8')
			pay_a = {'cwd': str(repo), 'conversationId': CONV_A}
			with patch.object(subprocess, 'run', wraps=subprocess.run) as spy:
				self.assertIsNone(gate.check('edit_file', {'Path': str(parser_f), 'Target': 'VAL = 1', 'Replacement': 'VAL = re.sub(r"x", "", s)'}, pay_a))
				self.assertIsNone(gate.check('edit_file', {'Path': str(parser_f), 'Target': 'VAL = 1', 'Replacement': 'VAL = s.replace("\\\\", "/")'}, pay_a))
				self.assertIsNone(gate.check('edit_file', {'Path': str(parser_f), 'Target': 'VAL = 1', 'Replacement': 'VAL = 2'}, pay_a))
				parser_f.write_text('VAL = 2\n', encoding='utf-8')
				self.assertIsNone(gate.check('edit_file', {'Path': str(parser_f), 'Target': 'VAL = 2', 'Replacement': 'VAL = re.compile(r"a")'}, pay_a))
				self.assertIsNone(gate.check('edit_file', {'Path': str(parser_f), 'Target': 'VAL = 2', 'Replacement': 'VAL = shlex.split(s)'}, pay_a))
				tripped_err = gate.check('write_file', {'Path': str(parser_f), 'Content': 'VAL = s.replace("\\\'", "")\n'}, pay_a)
				for codec_rel in ('scripts/Df/Core/Codec/Escaper.py', 'scripts/Df/Harness/Codec/Escaper.py', 'tests/test_parser.py', 'docs/notes.md'):
					cf = repo / codec_rel
					for step in range(4):
						self.assertIsNone(gate.check('edit_file', {'Path': str(cf), 'Target': f'v = {step}', 'Replacement': f'v = re.sub(r"\\\\", "", s{step})'}, pay_a))
				self.assertEqual(0, spy.call_count)
			self.assertIsNotNone(tripped_err)
			self.assertIn('ARCH-THRASH-GATE', tripped_err or '')
			locked_f = repo / 'src/locked.py'
			locked_f.write_text('X = 1\n', encoding='utf-8')
			p1 = ReviewStore.prepare_package(repo, CONV_A, kind='code_diff', spec_text=SPEC_TEXT, repo=repo, files=['src/locked.py'], issue_url=ISSUE_A)
			_record_verdict(repo, p1, CONV_A, result='needs_changes', fid='F-L1', target='src/locked.py')
			p2 = ReviewStore.prepare_package(repo, CONV_A, kind='code_diff', spec_text=SPEC_TEXT + 'R2.\n', repo=repo, files=['src/locked.py'], issue_url=ISSUE_A)
			_record_verdict(repo, p2, CONV_A, result='needs_changes', fid='F-L2', target='src/locked.py')
			lock_err = gate.check('edit_file', {'Path': str(locked_f), 'Target': 'X = 1', 'Replacement': 'X = 2'}, pay_a)
			self.assertIsNotNone(lock_err)
			self.assertIn('TRIPPED_LOCKED', lock_err or '')
			self.assertIsNone(gate.check('edit_file', {'Path': str(locked_f), 'Target': 'X = 1', 'Replacement': 'X = 2'}, {'cwd': str(repo), 'conversationId': CONV_B}))
	# @used-by :mod:`unittest`
	def test_r1_remediation_escape_extraction_worktree_store_and_idempotent_replay(self) -> None:
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Arch.ThrashCircuitState import ThrashCircuitState
		from Df.Harness.Gate.ArchThrashGate import ArchThrashGate
		self.assertFalse(ThrashCircuitState.is_escape_churn_edit('VAL = re.sub(r"x", "", s)\n', 'VAL = Codec.clean(s)\n'))
		with tempfile.TemporaryDirectory() as td:
			proj = _seed_governed_repo(Path(td).resolve())
			wt = proj / '\ua616/data/worktrees/wt-520'
			(wt / 'src').mkdir(parents=True)
			subprocess.run(['git', '--no-optional-locks', '-C', str(wt), 'init', '-b', 'main'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
			target_f = wt / 'src/parse.py'
			target_f.write_text('X = 1\nVAL = re.sub(r"x", "", s)\n', encoding='utf-8')
			gate = ArchThrashGate()
			pay = {'cwd': str(wt), 'conversationId': CONV_A}
			self.assertIsNone(gate.check('edit_file', {'Path': str(target_f), 'Target': 'NO_SUCH_TEXT', 'Replacement': 'VAL = re.compile(r"a")'}, pay))
			self.assertFalse((wt / '\ua616/data/arch-reviews/index.json').exists())
			self.assertFalse(_idx_path(proj).exists())
			for pat in ('re.compile(r"a")', 're.search(r"b", s)', 'shlex.split(s)'):
				res = gate.check('edit_file', {'Path': str(target_f), 'Target': 'VAL = re.sub(r"x", "", s)', 'Replacement': f'VAL = {pat}'}, pay)
			self.assertIsNotNone(res)
			self.assertFalse((wt / '\ua616/data/arch-reviews/index.json').exists())
			self.assertTrue(_idx_path(proj).is_file())
			self.assertIsNotNone(gate.check('edit_file', {'Path': str(target_f), 'Target': 'X = 1', 'Replacement': 'X = 2'}, pay))
			self.assertIsNone(gate.check('edit_file', {'Path': str(target_f), 'Target': 'VAL = re.sub(r"x", "", s)', 'Replacement': 'VAL = Codec.clean(s)'}, pay))
			p1 = ReviewStore.prepare_package(proj, CONV_A, kind='design', spec_text=SPEC_TEXT, issue_url=ISSUE_A)
			_record_verdict(proj, p1, CONV_A, result='needs_changes', fid='F-R1')
			_record_verdict(proj, p1, CONV_A, result='needs_changes', fid='F-R1')
			st = ReviewStore.inspect_thrash_state(proj, parent_id=CONV_A)
			self.assertEqual([], st['tripped_circuits'])
			self.assertEqual(1, st['thrash_circuits'][f'{CONV_A}::{ISSUE_A}']['consecutive_rejections'])
			idx_loaded = json.loads(_idx_path(proj).read_text(encoding='utf-8'))
			self.assertIsNone(ThrashCircuitState.tripped_scope_for_file(idx_loaded, None, 'src/parse.py'))
	# @used-by :mod:`unittest`
	def test_r1_remediation_spec_file_cache_idempotent_prepare_chained_cmd_and_multi_pkg_prompt(self) -> None:
		from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		reg = PreToolRegistry()
		with tempfile.TemporaryDirectory() as td:
			repo = _seed_governed_repo(Path(td).resolve())
			spec_ok = repo / 'spec_ok.md'
			spec_ok.write_bytes(SPEC_TEXT.encode('utf-8'))
			spec_new = repo / 'spec_new.md'
			spec_new.write_bytes((SPEC_TEXT + 'New.\n').encode('utf-8'))
			p_ok = ReviewStore.prepare_package(repo, CONV_A, kind='design', spec_text=SPEC_TEXT, issue_url=ISSUE_A)
			_record_verdict(repo, p_ok, CONV_A, result='approved')
			p_cd = ReviewStore.prepare_package(repo, CONV_A, kind='code_diff', spec_text=SPEC_TEXT, repo=repo, issue_url=ISSUE_A)
			_record_verdict(repo, p_cd, CONV_A, result='approved')
			p_disp = ReviewStore.prepare_package(repo, CONV_A, kind='design', spec_text=SPEC_TEXT + 'New.\n', issue_url=ISSUE_A)
			prompt_multi = f"Prior: {p_ok['package']} and bare arch-reviews/packages/{Path(p_disp['package']).name}"
			self.assertEqual('allow', reg.run('invoke_subagent', {'TypeName': 'arch-auditor', 'Prompt': prompt_multi}, {'cwd': str(repo), 'conversationId': CONV_A})['decision'])
			idx1 = json.loads(_idx_path(repo).read_text(encoding='utf-8'))
			self.assertEqual(ReviewPackageState.DISPATCHED, idx1['packages'][p_disp['package_sha256']]['state'])
			cmd_cached_design = f'python scripts/harness.py arch-prepare "{repo}" --parent {CONV_A} --kind design --spec-file "{spec_ok}" --issue {ISSUE_A}'
			cmd_cached_cd = f'python scripts/harness.py arch-prepare "{repo}" --parent {CONV_A} --kind code_diff --repo "{repo}" --spec-file "{spec_ok}" --issue {ISSUE_A}'
			cmd_idem = f'python scripts/harness.py arch-prepare "{repo}" --parent {CONV_A} --kind design --spec-file "{spec_new}" --issue {ISSUE_A}'
			cmd_decoy = f'echo harness.py arch-prepare && python scripts/harness.py arch-prepare "{repo}" --parent {CONV_A} --kind design --issue {ISSUE_A}; echo ok'
			pay = {'cwd': str(repo), 'conversationId': CONV_A}
			self.assertEqual('allow', reg.run('run_command', {'CommandLine': cmd_cached_design}, pay)['decision'])
			self.assertEqual('allow', reg.run('run_command', {'CommandLine': cmd_cached_cd}, pay)['decision'])
			self.assertEqual('allow', reg.run('run_command', {'CommandLine': cmd_idem}, pay)['decision'])
			self.assertEqual('deny', reg.run('run_command', {'CommandLine': cmd_decoy}, pay)['decision'])
	# @used-by :mod:`unittest`
	def test_r2_f1_f4_atomic_multi_ref_dispatch_nested_v2_and_backtick_sha(self) -> None:
		from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		reg = PreToolRegistry()
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo = _seed_governed_repo(base)
			pay = {'cwd': str(repo), 'conversationId': CONV_A}
			p1 = ReviewStore.prepare_package(repo, CONV_A, kind='design', spec_text=SPEC_TEXT + 'V1.\n', issue_url=ISSUE_A)
			_record_verdict(repo, p1, CONV_A, result='needs_changes', fid='F-M1')
			p2 = ReviewStore.prepare_package(repo, CONV_A, kind='design', spec_text=SPEC_TEXT + 'V2.\n', issue_url=ISSUE_A)
			p3 = ReviewStore.prepare_package(repo, CONV_A, kind='design', spec_text=SPEC_TEXT + 'V3.\n', issue_url=ISSUE_A)
			self.assertEqual('deny', reg.run('invoke_subagent', {'TypeName': 'arch-auditor', 'Prompt': f"Audit {p2['package']} and {p3['package']}"}, pay)['decision'])
			idx0 = json.loads(_idx_path(repo).read_text(encoding='utf-8'))
			self.assertEqual(ReviewPackageState.FROZEN, idx0['packages'][p2['package_sha256']]['state'])
			self.assertEqual(ReviewPackageState.FROZEN, idx0['packages'][p3['package_sha256']]['state'])
			self.assertEqual('allow', reg.run('invoke_subagent', {'TypeName': 'arch-auditor', 'Prompt': f"Audit {p2['package']} and verify prior {p1['package']}"}, pay)['decision'])
			self.assertEqual('allow', reg.run('invoke_subagent', {'TypeName': 'arch-auditor', 'Prompt': f"Retry {p2['package']} with {p1['package']}"}, pay)['decision'])
			self.assertEqual('allow', reg.run('invoke_subagent', {'TypeName': 'arch-auditor', 'Prompt': f"Prior {p1['package']} then retry {p2['package']}"}, pay)['decision'])
			v2 = base / 'v2proj'
			(v2 / '_/\ua616/data').mkdir(parents=True)
			(v2 / '_/\ua616/data/project.json').write_text(json.dumps({'fs_version': 2}), encoding='utf-8')
			pv1 = ReviewStore.prepare_package(v2, CONV_A, kind='design', spec_text=SPEC_TEXT, issue_url=ISSUE_A)
			pv2 = ReviewStore.prepare_package(v2, CONV_A, kind='design', spec_text=SPEC_TEXT + 'B.\n', issue_url=ISSUE_A)
			self.assertEqual('allow', reg.run('invoke_subagent', {'TypeName': 'arch-auditor', 'Prompt': f"Audit `{v2.as_posix()}/{pv1['package']}` now."}, {'cwd': str(v2), 'conversationId': CONV_A})['decision'])
			self.assertEqual('deny', reg.run('invoke_subagent', {'TypeName': 'arch-auditor', 'Prompt': f"Audit package_sha256: `{pv2['package_sha256']}` now."}, {'cwd': str(v2), 'conversationId': CONV_A})['decision'])
	# @used-by :mod:`unittest`
	def test_r2_f2_crlf_probe_global_cli_flags_and_py_flags(self) -> None:
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		reg = PreToolRegistry()
		with tempfile.TemporaryDirectory() as td:
			ws = _seed_governed_repo(Path(td).resolve())
			spec_crlf = ws / 'spec_crlf.md'
			spec_crlf.write_bytes((SPEC_TEXT + 'CRLF.\n').replace('\n', '\r\n').encode('utf-8'))
			p_crlf = ReviewStore.prepare_package(ws, CONV_A, kind='design', spec_text=spec_crlf.read_bytes().decode('utf-8'), issue_url=ISSUE_A)
			self.assertTrue(ReviewStore.mark_package_dispatched(ws, p_crlf['package'], parent_id=CONV_A)['allowed'])
			pay_ws = {'cwd': str(ws), 'conversationId': CONV_A}
			cmd_idem = f'python scripts/harness.py arch-prepare "{ws}" --parent {CONV_A} --kind design --spec-file "{spec_crlf}" --issue {ISSUE_A}'
			self.assertEqual('allow', reg.run('run_command', {'CommandLine': cmd_idem}, pay_ws)['decision'])
			for bad_cmd in (f'python scripts/harness.py arch-prepare --platform antigravity "{ws}" --parent {CONV_A} --kind design --issue {ISSUE_A}', f'python scripts/harness.py arch-prepare --codex-profile c1 --instance A0 "{ws}" --parent {CONV_A} --kind design --issue {ISSUE_A}', f'python -X utf8 -W ignore scripts/harness.py arch-prepare "{ws}" --parent {CONV_A} --kind design --issue {ISSUE_A}'):
				self.assertEqual('deny', reg.run('run_command', {'CommandLine': bad_cmd}, pay_ws)['decision'], bad_cmd)
	# @used-by :mod:`unittest`
	def test_r2_f3_stale_worktree_and_cross_repo_write_lock(self) -> None:
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Gate.ArchThrashGate import ArchThrashGate
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			ws = _seed_governed_repo(base)
			pay_ws = {'cwd': str(ws), 'conversationId': CONV_A}
			wt = ws / '\ua616/data/worktrees/wt-stale'
			(wt / 'src').mkdir(parents=True)
			subprocess.run(['git', '--no-optional-locks', '-C', str(wt), 'init', '-b', 'main'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
			stale_idx = _idx_path(wt)
			stale_idx.parent.mkdir(parents=True, exist_ok=True)
			stale_raw = '{"schema_version": 1, "packages": {}, "reviews": []}'
			stale_idx.write_text(stale_raw, encoding='utf-8')
			wt_f = wt / 'src/p.py'
			wt_f.write_text('X = 1\n', encoding='utf-8')
			self.assertIsNone(ArchThrashGate().check('edit_file', {'Path': str(wt_f), 'Target': 'X = 1', 'Replacement': 'X = re.compile(r"a")'}, {'cwd': str(wt), 'conversationId': CONV_A}))
			self.assertEqual(stale_raw, stale_idx.read_text(encoding='utf-8'))
			ext = base / 'ext_repo'
			(ext / 'src').mkdir(parents=True)
			(ext / 'src/app.py').write_text('A = 1\n', encoding='utf-8')
			subprocess.run(['git', '--no-optional-locks', '-C', str(ext), 'init', '-b', 'main'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
			subprocess.run(['git', '--no-optional-locks', '-C', str(ext), 'remote', 'add', 'origin', 'https://github.com/dmitry-ai/ext-repo.git'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
			ext_iss = 'https://github.com/dmitry-ai/ext-repo/issues/7'
			ep1 = ReviewStore.prepare_package(ws, CONV_A, kind='code_diff', spec_text=SPEC_TEXT + 'E1.\n', repo=ext, files=['src/app.py'], issue_url=ext_iss)
			_record_verdict(ws, ep1, CONV_A, result='needs_changes', fid='FE1', target='src/app.py')
			ep2 = ReviewStore.prepare_package(ws, CONV_A, kind='code_diff', spec_text=SPEC_TEXT + 'E2.\n', repo=ext, files=['src/app.py'], issue_url=ext_iss)
			_record_verdict(ws, ep2, CONV_A, result='needs_changes', fid='FE2', target='src/app.py')
			ext_err = ArchThrashGate().check('edit_file', {'Path': str(ext / 'src/app.py'), 'Target': 'A = 1', 'Replacement': 'A = 2'}, pay_ws)
			self.assertIsNotNone(ext_err)
			self.assertIn('TRIPPED_LOCKED', ext_err or '')
			self.assertFalse(_idx_path(ext).exists())
			clean = base / 'clean_repo'
			(clean / 'src').mkdir(parents=True)
			(clean / 'src/app.py').write_text('A = 1\n', encoding='utf-8')
			subprocess.run(['git', '--no-optional-locks', '-C', str(clean), 'init', '-b', 'main'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
			subprocess.run(['git', '--no-optional-locks', '-C', str(clean), 'remote', 'add', 'origin', 'https://github.com/dmitry-ai/clean-repo.git'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
			self.assertIsNone(ArchThrashGate().check('edit_file', {'Path': str(clean / 'src/app.py'), 'Target': 'A = 1', 'Replacement': 'A = 2'}, pay_ws))
	# @used-by :mod:`unittest`
	def test_r3_f1_reverse_cross_repo_and_stale_worktree_write_isolation(self) -> None:
		from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Arch.ThrashCircuitState import ThrashCircuitState
		from Df.Harness.Gate.ArchThrashGate import ArchThrashGate
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			ws = _seed_governed_repo(base)
			subprocess.run(['git', '--no-optional-locks', '-C', str(ws), 'remote', 'add', 'origin', 'https://github.com/dmitry-ai/harness.git'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
			(ws / 'src').mkdir(exist_ok=True)
			(ws / 'src/app.py').write_text('A = 1\n', encoding='utf-8')
			wt = _init_git_repo(ws / '\ua616/data/worktrees/wt-r3', 'https://github.com/dmitry-ai/harness.git')
			(wt / 'src/app.py').write_text('A = 1\n', encoding='utf-8')
			ext = _init_git_repo(base / 'ext_repo', 'https://github.com/dmitry-ai/ext-repo.git')
			(ext / 'src/app.py').write_text('A = 1\n', encoding='utf-8')
			ext_iss = 'https://github.com/dmitry-ai/ext-repo/issues/7'
			ep1 = ReviewStore.prepare_package(ws, CONV_A, kind='code_diff', spec_text=SPEC_TEXT + 'E1.\n', repo=ext, files=['src/app.py'], issue_url=ext_iss)
			_record_verdict(ws, ep1, CONV_A, result='needs_changes', fid='FE1', target='src/app.py')
			ep2 = ReviewStore.prepare_package(ws, CONV_A, kind='code_diff', spec_text=SPEC_TEXT + 'E2.\n', repo=ext, files=['src/app.py'], issue_url=ext_iss)
			_record_verdict(ws, ep2, CONV_A, result='needs_changes', fid='FE2', target='src/app.py')
			sk_stale = ReviewPackageState.scope_key(CONV_A, ISSUE_A, 'code_diff')
			stale_idx = _idx_path(wt)
			stale_idx.parent.mkdir(parents=True, exist_ok=True)
			stale_idx.write_text(json.dumps({'schema_version': 1, 'packages': {'e' * 64: {'parent_id': CONV_A, 'issue_url': ISSUE_A, 'subject_kind': 'code_diff', 'scope_key': sk_stale, 'target_repo': str(wt), 'module_hashes': {'src/app.py': 'x'}}}, 'thrash_circuits': {sk_stale: {'scope_key': sk_stale, 'state': ThrashCircuitState.TRIPPED_LOCKED, 'consecutive_rejections': 2}}}), encoding='utf-8')
			gate = ArchThrashGate()
			pay_ws = {'cwd': str(ws), 'conversationId': CONV_A}
			self.assertIn('TRIPPED_LOCKED', gate.check('edit_file', {'Path': str(ext / 'src/app.py'), 'Target': 'A = 1', 'Replacement': 'A = 2'}, pay_ws) or '')
			self.assertIsNone(gate.check('edit_file', {'Path': str(ws / 'src/app.py'), 'Target': 'A = 1', 'Replacement': 'A = 2'}, pay_ws))
			self.assertIsNone(gate.check('edit_file', {'Path': str(wt / 'src/app.py'), 'Target': 'A = 1', 'Replacement': 'A = 2'}, {'cwd': str(wt), 'conversationId': CONV_A}))
			self.assertIsNone(ReviewStore.check_write_thrash(ws, CONV_A, 'src/app.py', 'A = 1\n', 'A = 2\n', repo_root=ws, repo_slug='dmitry-ai/harness'))
			self.assertIn('TRIPPED_LOCKED', ReviewStore.check_write_thrash(ws, CONV_A, 'src/app.py', 'A = 1\n', 'A = 2\n', repo_root=ext, repo_slug='dmitry-ai/ext-repo') or '')
			ws2 = _seed_governed_repo(base / 'noremote')
			(ws2 / 'src').mkdir(exist_ok=True)
			(ws2 / 'src/app.py').write_text('A = 1\n', encoding='utf-8')
			ep3 = ReviewStore.prepare_package(ws2, CONV_A, kind='code_diff', spec_text=SPEC_TEXT + 'E3.\n', repo=ext, files=['src/app.py'], issue_url=ext_iss)
			_record_verdict(ws2, ep3, CONV_A, result='needs_changes', fid='FE3', target='src/app.py')
			ep4 = ReviewStore.prepare_package(ws2, CONV_A, kind='code_diff', spec_text=SPEC_TEXT + 'E4.\n', repo=ext, files=['src/app.py'], issue_url=ext_iss)
			_record_verdict(ws2, ep4, CONV_A, result='needs_changes', fid='FE4', target='src/app.py')
			self.assertIsNone(gate.check('edit_file', {'Path': str(ws2 / 'src/app.py'), 'Target': 'A = 1', 'Replacement': 'A = 2'}, {'cwd': str(ws2), 'conversationId': CONV_A}))
	# @used-by :mod:`unittest`
	def test_r3_f2_external_repo_escape_churn_no_untracked_index_and_counter_isolation(self) -> None:
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Arch.ThrashCircuitState import ThrashCircuitState
		from Df.Harness.Gate.ArchThrashGate import ArchThrashGate
		self.assertNotEqual(ThrashCircuitState.escape_key(CONV_A, 'src/app.py', repo_scope='dmitry-ai/clean-repo'), ThrashCircuitState.escape_key(CONV_A, 'src/app.py', repo_scope='dmitry-ai/harness'))
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			ws = _seed_governed_repo(base)
			subprocess.run(['git', '--no-optional-locks', '-C', str(ws), 'remote', 'add', 'origin', 'https://github.com/dmitry-ai/harness.git'], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
			(ws / 'src').mkdir(exist_ok=True)
			(ws / 'src/app.py').write_text('X = 1\n', encoding='utf-8')
			ReviewStore.prepare_package(ws, CONV_A, kind='design', spec_text=SPEC_TEXT, issue_url=ISSUE_A)
			clean = _init_git_repo(base / 'clean_repo', 'https://github.com/dmitry-ai/clean-repo.git')
			self.assertEqual('dmitry-ai/clean-repo', ThrashCircuitState.repo_scope_id(clean))
			(clean / 'src/app.py').write_text('X = 1\n', encoding='utf-8')
			gate, pay_ws = (ArchThrashGate(), {'cwd': str(ws), 'conversationId': CONV_A})
			for pat in ('re.compile(r"a")', 're.search(r"b", s)'):
				self.assertIsNone(gate.check('edit_file', {'Path': str(clean / 'src/app.py'), 'Target': 'X = 1', 'Replacement': f'X = {pat}'}, pay_ws))
			self.assertFalse(_idx_path(clean).exists())
			self.assertFalse((clean / '\ua616').exists())
			for pat in ('re.compile(r"c")', 'shlex.split(s)'):
				self.assertIsNone(gate.check('edit_file', {'Path': str(ws / 'src/app.py'), 'Target': 'X = 1', 'Replacement': f'X = {pat}'}, pay_ws))
			trip_clean = gate.check('edit_file', {'Path': str(clean / 'src/app.py'), 'Target': 'X = 1', 'Replacement': 'X = re.sub(r"z", "", s)'}, pay_ws)
			self.assertIn('ARCH-THRASH-GATE', trip_clean or '')
			self.assertFalse((clean / '\ua616').exists())
			self.assertIsNone(gate.check('edit_file', {'Path': str(ws / 'src/app.py'), 'Target': 'X = 1', 'Replacement': 'X = 2'}, pay_ws))
			churn = ReviewStore.inspect_thrash_state(ws, parent_id=CONV_A)['escape_churn']
			k_clean = ThrashCircuitState.escape_key(CONV_A, 'src/app.py', repo_scope='dmitry-ai/clean-repo')
			k_ws = ThrashCircuitState.escape_key(CONV_A, 'src/app.py', repo_scope='dmitry-ai/harness')
			self.assertEqual(ThrashCircuitState.TRIPPED_LOCKED, churn[k_clean]['state'])
			self.assertEqual((ThrashCircuitState.OPEN, 0), (churn[k_ws]['state'], churn[k_ws]['consecutive_escape_edits']))
	# @used-by :mod:`unittest`
	def test_r3_f3_v2_nested_prefix_root_and_write_index_context(self) -> None:
		from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Gate.ArchThrashGate import ArchThrashGate
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			v2 = _init_git_repo(base / 'v2proj', 'https://github.com/dmitry-ai/v2-proj.git')
			(v2 / '_/\ua616/data').mkdir(parents=True)
			(v2 / '_/\ua616/data/project.json').write_text(json.dumps({'fs_version': 2}), encoding='utf-8')
			(v2 / 'src/mod.py').write_text('V = 1\n', encoding='utf-8')
			pv1 = ReviewStore.prepare_package(v2, CONV_A, kind='design', spec_text=SPEC_TEXT, issue_url='https://github.com/dmitry-ai/v2-proj/issues/1')
			v2_idx = v2 / '_/\ua616/data/arch-reviews/index.json'
			self.assertTrue(v2_idx.is_file())
			self.assertFalse(_idx_path(v2).exists())
			abs_pv1 = f"{v2.as_posix()}/{pv1['package']}"
			# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
			from Df.Harness.Gate.ArchThrashCommandParser import ArchThrashCommandParser
			self.assertEqual(v2.resolve(), ArchThrashCommandParser.prefix_root_for_pkg_path(abs_pv1))
			other = _seed_governed_repo(base / 'other_ws')
			ReviewStore.prepare_package(other, CONV_A, kind='design', spec_text=SPEC_TEXT, issue_url=ISSUE_A)
			dec = PreToolRegistry().run('invoke_subagent', {'TypeName': 'arch-auditor', 'Prompt': f'Audit `{abs_pv1}` strictly.'}, {'cwd': str(other), 'conversationId': CONV_A})
			self.assertEqual('allow', dec['decision'])
			self.assertEqual(ReviewPackageState.DISPATCHED, json.loads(v2_idx.read_text(encoding='utf-8'))['packages'][pv1['package_sha256']]['state'])
			store_root, _, _ = ArchThrashGate._ArchThrashGate__write_index_context(v2, other)
			self.assertEqual(v2.resolve(), store_root)
			self.assertIsNone(ArchThrashGate().check('edit_file', {'Path': str(v2 / 'src/mod.py'), 'Target': 'V = 1', 'Replacement': 'V = re.compile(r"a")'}, {'cwd': str(other), 'conversationId': CONV_A}))
			self.assertFalse(_idx_path(v2).exists())
			self.assertTrue(bool(json.loads(v2_idx.read_text(encoding='utf-8')).get('escape_churn')))
	# @used-by :mod:`unittest`
	def test_review_store_blocks_uncached_prepare_on_dispatched_or_tripped_and_allows_cached(self) -> None:
		from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Arch.ThrashCircuitState import ThrashCircuitState
		with tempfile.TemporaryDirectory() as td:
			repo = _seed_governed_repo(Path(td).resolve())
			(repo / 'src').mkdir()
			(repo / 'src/mod.py').write_text('class Mod:\n\tpass\n', encoding='utf-8')
			p_ok = ReviewStore.prepare_package(repo, CONV_B, kind='code_diff', spec_text=SPEC_TEXT, repo=repo, files=['src/mod.py'], issue_url=ISSUE_B)
			_record_verdict(repo, p_ok, CONV_B, result='approved')
			p1 = ReviewStore.prepare_package(repo, CONV_A, kind='design', spec_text=SPEC_TEXT, issue_url=ISSUE_A)
			self.assertTrue(ReviewStore.mark_package_dispatched(repo, p1['package'], parent_id=CONV_A)['allowed'])
			pkg_count_before = len(list((repo / '\ua616/data/arch-reviews/packages').glob('*.json')))
			with self.assertRaisesRegex(ValueError, 'ARCH-THRASH-GATE.*arch-record-review'):
				ReviewStore.prepare_package(repo, CONV_A, kind='design', spec_text=SPEC_TEXT + 'New.\n', issue_url=ISSUE_A)
			self.assertEqual(pkg_count_before, len(list((repo / '\ua616/data/arch-reviews/packages').glob('*.json'))))
			self.assertTrue(ReviewStore.prepare_package(repo, CONV_A, kind='design', spec_text=SPEC_TEXT, issue_url=ISSUE_B)['valid'])
			p_cached_disp = ReviewStore.prepare_package(repo, CONV_A, kind='code_diff', spec_text=SPEC_TEXT, repo=repo, files=['src/mod.py'], issue_url=ISSUE_A)
			self.assertTrue(p_cached_disp['cached_approval'])
			_record_verdict(repo, p1, CONV_A, result='needs_changes', fid='F-1')
			p2 = ReviewStore.prepare_package(repo, CONV_A, kind='design', spec_text=SPEC_TEXT + 'R2.\n', issue_url=ISSUE_A)
			_record_verdict(repo, p2, CONV_A, result='needs_changes', fid='F-2')
			status = ReviewStore.inspect_status(repo, parent_id=CONV_A)
			self.assertEqual(1, len(status['tripped_circuits']))
			self.assertEqual(1, len(ReviewStore.inspect_thrash_state(repo, parent_id=CONV_A)['tripped_circuits']))
			with self.assertRaisesRegex(ValueError, 'ARCH-THRASH-GATE.*TRIPPED_LOCKED'):
				ReviewStore.prepare_package(repo, CONV_A, kind='design', spec_text=SPEC_TEXT + 'R3.\n', issue_url=ISSUE_A)
			p_cached_trip = ReviewStore.prepare_package(repo, CONV_A, kind='code_diff', spec_text=SPEC_TEXT + 'Cached.\n', repo=repo, files=['src/mod.py'], issue_url=ISSUE_A)
			self.assertTrue(p_cached_trip['cached_approval'])
			idx = json.loads(_idx_path(repo).read_text(encoding='utf-8'))
			ThrashCircuitState.reset_scope(idx, ReviewPackageState.scope_key(CONV_A, ISSUE_A, 'design'), reason='redesigned')
			_idx_path(repo).write_text(json.dumps(idx, ensure_ascii=False, indent='\t'), encoding='utf-8')
			p3 = ReviewStore.prepare_package(repo, CONV_A, kind='design', spec_text=SPEC_TEXT + 'R3.\n', issue_url=ISSUE_A)
			self.assertTrue(p3['valid'])
			_record_verdict(repo, p3, CONV_A, result='approved')
			self.assertEqual([], ReviewStore.inspect_status(repo, parent_id=CONV_A)['tripped_circuits'])
	# @used-by :mod:`unittest`
	def test_thrash_circuit_state_transitions_scope_isolation_and_escape_detection(self) -> None:
		from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
		from Df.Harness.Arch.ThrashCircuitState import ThrashCircuitState
		# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
		self.assertEqual(frozenset({'HALF_OPEN', 'OPEN', 'TRIPPED_LOCKED', 'WARN_1'}), ThrashCircuitState.VALID_STATES)
		self.assertEqual(2, ThrashCircuitState.MAX_CONSECUTIVE_REJECTIONS)
		self.assertEqual(3, ThrashCircuitState.MAX_CONSECUTIVE_ESCAPE_EDITS)
		idx: dict = {'packages': {}}
		sk_a = ReviewPackageState.scope_key(CONV_A, ISSUE_A, 'design')
		sk_b = ReviewPackageState.scope_key(CONV_A, ISSUE_B, 'design')
		sk_r = ReviewPackageState.scope_key(CONV_A, None, 'response')
		self.assertEqual(ThrashCircuitState.OPEN, ThrashCircuitState.get_circuit(idx, sk_a)['state'])
		self.assertFalse(ThrashCircuitState.is_tripped(idx, sk_a))
		c1 = ThrashCircuitState.record_verdict(idx, sk_a, 'needs_changes', review_id='r1', package_sha256='a' * 64)
		self.assertEqual((ThrashCircuitState.WARN_1, 1), (c1['state'], c1['consecutive_rejections']))
		c2 = ThrashCircuitState.record_verdict(idx, sk_a, 'needs_changes', review_id='r2', package_sha256='b' * 64)
		self.assertEqual((ThrashCircuitState.TRIPPED_LOCKED, 2, 'consecutive_needs_changes'), (c2['state'], c2['consecutive_rejections'], c2.get('tripped_reason')))
		self.assertTrue(ThrashCircuitState.is_tripped(idx, sk_a))
		self.assertFalse(ThrashCircuitState.is_tripped(idx, sk_b))
		self.assertFalse(ThrashCircuitState.is_tripped(idx, sk_r))
		self.assertEqual([sk_a], [t['scope_key'] for t in ThrashCircuitState.tripped_scopes(idx, parent_id=CONV_A)])
		self.assertEqual([], ThrashCircuitState.tripped_scopes(idx, parent_id=CONV_B))
		c_ok = ThrashCircuitState.record_verdict(idx, sk_a, 'approved', review_id='r3', package_sha256='c' * 64)
		self.assertEqual((ThrashCircuitState.OPEN, 0, None), (c_ok['state'], c_ok['consecutive_rejections'], c_ok.get('tripped_reason')))
		self.assertTrue(ThrashCircuitState.is_codec_path('scripts/Df/Core/Codec/Json.py'))
		self.assertTrue(ThrashCircuitState.is_codec_path('scripts\\Df\\Harness\\Codec\\Text.py'))
		self.assertFalse(ThrashCircuitState.is_codec_path('scripts/Df/Harness/Arch/ReviewStore.py'))
		for esc_line in ('x = s.replace("\\\\", "/")', 'p = re.compile(r"a")', 'y = re.sub(r"a", "", s)', 'm = re.search(r"a", s)', 'f = re.findall(r"a", s)', 'z = re.match(r"a", s)', 't = shlex.split(cmd)', 'q = "\\""', "q = '\\''"):
			self.assertTrue(ThrashCircuitState.is_escape_churn_edit('a = 1\n', f'a = 1\n{esc_line}\n'), esc_line)
		self.assertFalse(ThrashCircuitState.is_escape_churn_edit('p = re.compile(r"a")\nx = 1\n', 'p = re.compile(r"a")\nx = 2\n'))
		self.assertFalse(ThrashCircuitState.is_escape_churn_edit('s = "hi\\n"\n', 's = "bye\\t"\n'))
		self.assertEqual(1, ThrashCircuitState.record_file_edit(idx, CONV_A, 'src/a.py', True)['consecutive_escape_edits'])
		self.assertEqual(2, ThrashCircuitState.record_file_edit(idx, CONV_A, 'src/a.py', True)['consecutive_escape_edits'])
		self.assertEqual(ThrashCircuitState.TRIPPED_LOCKED, ThrashCircuitState.record_file_edit(idx, CONV_A, 'src/a.py', True)['state'])
		self.assertEqual(ThrashCircuitState.TRIPPED_LOCKED, ThrashCircuitState.record_file_edit(idx, CONV_A, 'src/a.py', False)['state'])
		self.assertEqual((ThrashCircuitState.OPEN, 0), (ThrashCircuitState.record_file_edit(idx, CONV_A, 'src/a.py', False, reset_tripped=True)['state'], ThrashCircuitState.record_file_edit(idx, CONV_A, 'src/a.py', False, reset_tripped=True)['consecutive_escape_edits']))
	# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
	# @used-by :mod:`unittest`
	def test_progress_aware_circuit_allows_monotonic_convergence_and_resets_on_approval(self) -> None:
		from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Arch.ThrashCircuitState import ThrashCircuitState
		self.assertEqual(4, ThrashCircuitState.MAX_PROGRESSING_REJECTIONS)
		with tempfile.TemporaryDirectory() as td:
			repo = _seed_governed_repo(Path(td).resolve())
			sk = ReviewPackageState.scope_key(CONV_A, ISSUE_A, 'design')
			p1 = ReviewStore.prepare_package(repo, CONV_A, kind='design', spec_text=SPEC_TEXT + 'P1.\n', issue_url=ISSUE_A)
			_record_verdict_specs(repo, p1, CONV_A, result='needs_changes', finding_specs=[('Participants', 'pattern_washing', 'significant'), ('scripts/a.py', 'missing_pattern', 'significant')], grounded_count=0)
			p2 = ReviewStore.prepare_package(repo, CONV_A, kind='design', spec_text=SPEC_TEXT + 'P2.\n', issue_url=ISSUE_A)
			_record_verdict_specs(repo, p2, CONV_A, result='needs_changes', finding_specs=[('scripts/b.py', 'other', 'significant')], grounded_count=2)
			st2 = ReviewStore.inspect_thrash_state(repo, parent_id=CONV_A)
			self.assertEqual([], st2['tripped_circuits'])
			self.assertEqual((ThrashCircuitState.WARN_1, 2, 1), (st2['thrash_circuits'][sk]['state'], st2['thrash_circuits'][sk]['consecutive_rejections'], st2['thrash_circuits'][sk]['progress_streak']))
			p3 = ReviewStore.prepare_package(repo, CONV_A, kind='design', spec_text=SPEC_TEXT + 'P3.\n', issue_url=ISSUE_A)
			_record_verdict_specs(repo, p3, CONV_A, result='approved', finding_specs=[], grounded_count=2)
			c_done = ReviewStore.inspect_thrash_state(repo, parent_id=CONV_A)['thrash_circuits'][sk]
			self.assertEqual((ThrashCircuitState.OPEN, 0), (c_done['state'], c_done['consecutive_rejections']))
			self.assertNotIn('last_signatures', c_done)
			p4 = ReviewStore.prepare_package(repo, CONV_A, kind='design', spec_text=SPEC_TEXT + 'S1.\n', issue_url=ISSUE_B)
			_record_verdict_specs(repo, p4, CONV_A, result='needs_changes', finding_specs=[('scripts/x.py', 'other', 'significant'), ('scripts/y.py', 'other', 'significant')], grounded_count=2)
			p5 = ReviewStore.prepare_package(repo, CONV_A, kind='design', spec_text=SPEC_TEXT + 'S2.\n', issue_url=ISSUE_B)
			_record_verdict_specs(repo, p5, CONV_A, result='needs_changes', finding_specs=[('scripts/x.py', 'other', 'significant')], grounded_count=2)
			sk_b = ReviewPackageState.scope_key(CONV_A, ISSUE_B, 'design')
			self.assertEqual(ThrashCircuitState.WARN_1, ReviewStore.inspect_thrash_state(repo, parent_id=CONV_A)['thrash_circuits'][sk_b]['state'])
	# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
	# @used-by :mod:`unittest`
	def test_progress_aware_circuit_trips_on_stall_oscillation_regression_half_open_and_ceiling(self) -> None:
		from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Arch.ThrashCircuitState import ThrashCircuitState
		from Df.Harness.Arch.VerdictProgressTracker import VerdictProgressTracker
		with tempfile.TemporaryDirectory() as td:
			repo = _seed_governed_repo(Path(td).resolve())
			sk_osc = ReviewPackageState.scope_key(CONV_A, ISSUE_A, 'design')
			for tag, target in (('O1', 'scripts/a.py'), ('O2', 'scripts/b.py'), ('O3', 'scripts/a.py')):
				pkg = ReviewStore.prepare_package(repo, CONV_A, kind='design', spec_text=SPEC_TEXT + f'{tag}.\n', issue_url=ISSUE_A)
				_record_verdict_specs(repo, pkg, CONV_A, result='needs_changes', finding_specs=[(target, 'other', 'significant')], grounded_count=1)
			self.assertEqual(ThrashCircuitState.TRIPPED_LOCKED, ReviewStore.inspect_thrash_state(repo, parent_id=CONV_A)['thrash_circuits'][sk_osc]['state'])
			sk_reg = ReviewPackageState.scope_key(CONV_B, ISSUE_A, 'design')
			pr1 = ReviewStore.prepare_package(repo, CONV_B, kind='design', spec_text=SPEC_TEXT + 'G1.\n', issue_url=ISSUE_A)
			_record_verdict_specs(repo, pr1, CONV_B, result='needs_changes', finding_specs=[('scripts/a.py', 'other', 'significant')], grounded_count=2)
			pr2 = ReviewStore.prepare_package(repo, CONV_B, kind='design', spec_text=SPEC_TEXT + 'G2.\n', issue_url=ISSUE_A)
			_record_verdict_specs(repo, pr2, CONV_B, result='needs_changes', finding_specs=[('scripts/b.py', 'other', 'significant')], grounded_count=0)
			self.assertEqual(ThrashCircuitState.TRIPPED_LOCKED, ReviewStore.inspect_thrash_state(repo, parent_id=CONV_B)['thrash_circuits'][sk_reg]['state'])
			sk_ceil = ReviewPackageState.scope_key(CONV_A, ISSUE_B, 'design')
			for step in range(1, 5):
				pc = ReviewStore.prepare_package(repo, CONV_A, kind='design', spec_text=SPEC_TEXT + f'C{step}.\n', issue_url=ISSUE_B)
				_record_verdict_specs(repo, pc, CONV_A, result='needs_changes', finding_specs=[(f'scripts/m{step}.py', 'other', 'significant')], grounded_count=2)
			c_ceil = ReviewStore.inspect_thrash_state(repo, parent_id=CONV_A)['thrash_circuits'][sk_ceil]
			self.assertEqual((ThrashCircuitState.TRIPPED_LOCKED, 4, 'max_progressing_rejections'), (c_ceil['state'], c_ceil['consecutive_rejections'], c_ceil.get('tripped_reason')))
			idx_ho = {'thrash_circuits': {sk_ceil: {'state': ThrashCircuitState.HALF_OPEN, 'consecutive_rejections': 0, 'last_signatures': ['scripts/a.py|other|significant'], 'seen_signatures': ['scripts/a.py|other|significant'], 'last_grounded_count': 0}}}
			snap_ok = VerdictProgressTracker.snapshot({'findings': [{'target': 'scripts/z.py', 'violation_class': 'other', 'severity': 'significant', 'status': 'open'}], 'pattern_checks': [{'outcome': 'grounded', 'participants_verified': True}]})
			self.assertEqual(ThrashCircuitState.TRIPPED_LOCKED, ThrashCircuitState.record_verdict(idx_ho, sk_ceil, 'needs_changes', review_id='r-ho', package_sha256='d' * 64, verdict_snapshot=snap_ok)['state'])
	# 2026-12-05 "Allow continuation blocked reports and progress-aware ThrashCircuitState": https://github.com/dmitry-ai/harness/issues/548
	# @used-by :mod:`unittest`
	def test_progress_aware_circuit_rejects_escalation_tier_regression_high_risk_and_ungrounded_growth(self) -> None:
		from Df.Harness.Arch.VerdictProgressTracker import VerdictProgressTracker
		mk_f = lambda t, c, s: {'target': t, 'violation_class': c, 'severity': s, 'status': 'open'}
		mk_c = lambda ok, risk='low': {'outcome': 'grounded' if ok else 'missing_pattern', 'participants_verified': ok, 'overengineering_risk': risk}
		prev_sig = VerdictProgressTracker.state_extra({}, VerdictProgressTracker.snapshot({'findings': [mk_f('scripts/a.py', 'pattern_washing', 'significant')], 'pattern_checks': [mk_c(True)]}))
		snap_esc = VerdictProgressTracker.snapshot({'findings': [mk_f('scripts/a.py', 'pattern_washing', 'critical')], 'pattern_checks': [mk_c(True)]})
		self.assertFalse(VerdictProgressTracker.has_monotonic_progress(prev_sig, snap_esc))
		prev_min = VerdictProgressTracker.state_extra({}, VerdictProgressTracker.snapshot({'findings': [mk_f('scripts/a.py', 'other', 'minor'), mk_f('scripts/b.py', 'other', 'minor')], 'pattern_checks': [mk_c(True)]}))
		snap_crit = VerdictProgressTracker.snapshot({'findings': [mk_f('scripts/c.py', 'other', 'critical')], 'pattern_checks': [mk_c(True)]})
		self.assertFalse(VerdictProgressTracker.has_monotonic_progress(prev_min, snap_crit))
		snap_high = VerdictProgressTracker.snapshot({'findings': [mk_f('scripts/b.py', 'other', 'significant')], 'pattern_checks': [mk_c(True, 'high')]})
		self.assertEqual((0, 1), (snap_high['grounded_count'], snap_high['ungrounded_count']))
		self.assertFalse(VerdictProgressTracker.has_monotonic_progress(prev_sig, snap_high))
		snap_ung = VerdictProgressTracker.snapshot({'findings': [mk_f('scripts/b.py', 'other', 'significant')], 'pattern_checks': [mk_c(True), mk_c(False), mk_c(False)]})
		self.assertFalse(VerdictProgressTracker.has_monotonic_progress(prev_sig, snap_ung))
		prev_one = VerdictProgressTracker.state_extra({}, VerdictProgressTracker.snapshot({'findings': [mk_f('scripts/a.py', 'missing_pattern', 'significant')], 'pattern_checks': [mk_c(False), mk_c(False)]}))
		snap_boom = VerdictProgressTracker.snapshot({'findings': [mk_f('scripts/b.py', 'other', 'significant'), mk_f('scripts/c.py', 'other', 'significant'), mk_f('scripts/d.py', 'other', 'significant')], 'pattern_checks': [mk_c(True), mk_c(True)]})
		self.assertFalse(VerdictProgressTracker.has_monotonic_progress(prev_one, snap_boom))
if '__main__' == __name__:
	unittest.main()
