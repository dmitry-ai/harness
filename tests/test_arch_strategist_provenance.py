# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Implement StrategistTracePolicy and cross-platform arch-pivot-input provenance": https://github.com/dmitry-ai/harness/issues/824
from __future__ import annotations
from pathlib import Path
import hashlib
import json
import sys
import tempfile
import unittest
from unittest import mock
SCRIPTS_DIR = Path(__file__).resolve().parents[1] / 'scripts'
if str(SCRIPTS_DIR) not in sys.path:
	sys.path.insert(0, str(SCRIPTS_DIR))
from Df.Harness.Arch.PivotPromptEnvelopeSpecification import PivotPromptEnvelopeSpecification
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
from Df.Harness.Gate.ReviewerIsolationPreToolGate import ReviewerIsolationPreToolGate
from Df.Harness.Platform.Antigravity.ProofVerifier import ProofVerifier as AgProofVerifier
from Df.Harness.Platform.Antigravity.ReviewProver import ReviewProver as AgReviewProver
from Df.Harness.Platform.Codex.ExecutorMetadataReader import ExecutorMetadataReader as CodexExecReader
from Df.Harness.Platform.Codex.ProofVerifier import ProofVerifier as CodexProofVerifier
from Df.Harness.Platform.Codex.ReviewProver import ReviewProver as CodexReviewProver
from Df.Harness.Platform.OpenCode.ExecutorMetadataReader import ExecutorMetadataReader as OcExecReader
from Df.Harness.Platform.OpenCode.ProofVerifier import ProofVerifier as OcProofVerifier
from Df.Harness.Platform.OpenCode.ReviewProver import ReviewProver as OcReviewProver
from Df.Harness.lib.ag_review_wait import dfh_ag_review_inputs
from Df.Harness.lib.codex_metadata import dfh_codex_review_inputs
from Df.Harness.lib.request_binding import dfh_review_project_id
from Df.Harness.lib.trace_review import dfh_build_native_review_proof, dfh_review_trace_defects
class ArchStrategistProvenanceTests(unittest.TestCase):
	# @used-by :meth:`ArchStrategistProvenanceTests.test_02_trace_review_enforces_envelope_and_grants_pivot_target_repo_access()`
	# @used-by :meth:`ArchStrategistProvenanceTests.test_03_antigravity_codex_and_opencode_extract_arch_pivot_input_receipts_and_truncated_headers()`
	# @used-by :meth:`ArchStrategistProvenanceTests.test_05_antigravity_codex_and_opencode_provers_require_and_attach_strategist_pivot_inputs()`
	# @used-by :meth:`ArchStrategistProvenanceTests.test_06_antigravity_system_message_unwrap_and_live_pretool_isolation_parity()`
	@staticmethod
	def __make_git_dir(path: Path) -> Path:
		path.mkdir(parents=True, exist_ok=True)
		(path / '.git').mkdir(exist_ok=True)
		return path
	# @used-by :meth:`ArchStrategistProvenanceTests.test_02_trace_review_enforces_envelope_and_grants_pivot_target_repo_access()`
	# @used-by :meth:`ArchStrategistProvenanceTests.test_03_antigravity_codex_and_opencode_extract_arch_pivot_input_receipts_and_truncated_headers()`
	# @used-by :meth:`ArchStrategistProvenanceTests.test_05_antigravity_codex_and_opencode_provers_require_and_attach_strategist_pivot_inputs()`
	# @used-by :meth:`ArchStrategistProvenanceTests.test_06_antigravity_system_message_unwrap_and_live_pretool_isolation_parity()`
	@staticmethod
	def __make_pivot_package(root: Path, target_repo: Path) -> tuple[str, str]:
		arch_dir = root / '\ua616' / 'data' / 'arch-reviews'
		pkgs_dir = arch_dir / 'packages'
		pkgs_dir.mkdir(parents=True, exist_ok=True)
		raw = json.dumps({'schema_version': 1, 'subject_kind': 'pivot', 'target_repo': target_repo.as_posix()}, sort_keys=True).encode('utf-8')
		sha = hashlib.sha256(raw).hexdigest()
		rel = f'\ua616/data/arch-reviews/packages/pivot-{sha[:12]}.json'
		(root / rel).write_bytes(raw)
		idx = {'packages': {'0' * 64: {'state': ReviewPackageState.RECORDED}, sha: {'package': rel, 'state': ReviewPackageState.FROZEN, 'subject_kind': 'pivot', 'target_repo': target_repo.as_posix()}}}
		(arch_dir / 'index.json').write_text(json.dumps(idx), encoding='utf-8')
		return (rel, sha)
	# @used-by :meth:`ArchStrategistProvenanceTests.test_04_proof_verifiers_and_executor_metadata_readers_support_strategist_role()`
	@staticmethod
	def __sample_proof(root: Path) -> dict:
		return {'agent_name': 'arch-strategist', 'parent_id': 'p1', 'reviewer_id': 'r1', 'native_log': (root / 'log.jsonl').as_posix(), 'native_db_path': (root / 'oc.db').as_posix(), 'native_profile_home': root.as_posix(), 'native_log_sha256': 's', 'final_response_sha256': 'f', 'final_step': 2, 'round_start_step': None, 'expected_package_sha256': 'p', 'review_inputs': [{'package': '\ua616/data/arch-reviews/packages/pivot-123456789abc.json', 'package_sha256': 'p'}], 'job_id': None, 'session_root': None, 'storage_root': None, 'assignment_sha256': 'a', 'assignment_source': 'src', 'observed_model': {'model': 'm'}, 'model_selection': {'model': 'm'}, 'project_id': 'text-1', 'project_kind': 'code_workspace', 'authored_response': 'missing.txt'}
	# @used-by :mod:`unittest`
	def test_01_strategist_trace_policy_contracts_and_bare_workspace_binding(self) -> None:
		from Df.Harness.Arch.StrategistTracePolicy import StrategistTracePolicy
		self.assertEqual('arch_pivot_input', StrategistTracePolicy.receipt_key('STRATEGIST'))
		self.assertEqual('arch_review_input', StrategistTracePolicy.receipt_key('ARCH'))
		self.assertEqual('upwork_review_input', StrategistTracePolicy.receipt_key('AA'))
		self.assertTrue(StrategistTracePolicy.is_strategist('STRATEGIST'))
		self.assertFalse(StrategistTracePolicy.is_strategist('ARCH'))
		self.assertTrue(StrategistTracePolicy.allows_target_repo_roots('STRATEGIST'))
		self.assertTrue(StrategistTracePolicy.allows_target_repo_roots('ARCH'))
		self.assertFalse(StrategistTracePolicy.allows_target_repo_roots('AA'))
		self.assertTrue(StrategistTracePolicy.is_input_command('python harness.py arch-pivot-input C:/p --package pivot.json', 'STRATEGIST'))
		self.assertFalse(StrategistTracePolicy.is_input_command('python harness.py arch-review-input C:/p --package p.json', 'STRATEGIST'))
		self.assertTrue(StrategistTracePolicy.is_input_command('python harness.py arch-review-input C:/p --package p.json', 'ARCH'))
		self.assertEqual('STRATEGIST', StrategistTracePolicy.infer_role({'agent_name': 'arch-strategist'}))
		self.assertEqual('STRATEGIST', StrategistTracePolicy.infer_role({'agent_name': '/root/arch-strategist', 'executor_metadata': {}}))
		self.assertEqual('STRATEGIST', StrategistTracePolicy.infer_role({'executor_metadata': {'role': 'STRATEGIST'}}))
		self.assertEqual('ARCH', StrategistTracePolicy.infer_role({'agent_name': 'arch-auditor'}))
		self.assertEqual('AA', StrategistTracePolicy.infer_role({'agent_name': 'upwork-aa'}))
		sha = 'a' * 64
		self.assertTrue(StrategistTracePolicy.package_stem_matches_sha(f'pivot-{sha[:12]}', sha))
		self.assertTrue(StrategistTracePolicy.package_stem_matches_sha(f'code_diff-1234-{sha[:16]}', sha))
		self.assertFalse(StrategistTracePolicy.package_stem_matches_sha(f'code_diff-{sha[:12]}', sha))
		trunc = '{"arch_pivot_input": 1, "verified": true, "package": "pivot.json", "content": {"huge": "x'
		hdrs = StrategistTracePolicy.extract_anchored_receipt_headers(trunc, 'STRATEGIST')
		self.assertEqual(1, len(hdrs))
		self.assertEqual(1, json.loads(hdrs[0])['arch_pivot_input'])
		with tempfile.TemporaryDirectory() as tmp:
			bare = Path(tmp) / 'bare-code-workspace'
			bare.mkdir()
			self.assertTrue(dfh_review_project_id(bare, role='STRATEGIST').startswith('text-'))
	# @used-by :mod:`unittest`
	def test_02_trace_review_enforces_envelope_and_grants_pivot_target_repo_access(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp) / 'daily'
			proj = base / 'proj'
			other = base / 'sibling-proj'
			target_repo = self.__make_git_dir(base / 'target-repo')
			proj.mkdir(parents=True)
			other.mkdir(parents=True)
			pkg_rel, _ = self.__make_pivot_package(proj, target_repo)
			valid_prompt = PivotPromptEnvelopeSpecification.build_prompt(proj.as_posix(), pkg_rel)
			read_target = [{'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'read_file', 'args': {'Path': (target_repo / 'mod.py').as_posix()}}]}]
			bias, iso = dfh_review_trace_defects(proj, [valid_prompt, pkg_rel], read_target, role='STRATEGIST')
			self.assertEqual([], bias)
			self.assertEqual([], iso)
			bias_bare, _ = dfh_review_trace_defects(proj, [pkg_rel], read_target, role='STRATEGIST')
			self.assertTrue(bias_bare)
			bias_nar, _ = dfh_review_trace_defects(proj, [valid_prompt + ' Keep my old parser!', pkg_rel], read_target, role='STRATEGIST')
			self.assertTrue(bias_nar)
			bias_enc, _ = dfh_review_trace_defects(proj, ['gAAAAABnCiphertextToken', pkg_rel], read_target, role='STRATEGIST')
			self.assertEqual([], bias_enc)
			read_sib = [{'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'read_file', 'args': {'Path': (other / 'secret.py').as_posix()}}]}]
			_, iso_sib = dfh_review_trace_defects(proj, [valid_prompt, pkg_rel], read_sib, role='STRATEGIST')
			self.assertTrue(any(('sibling project' in m for m in iso_sib)))
			with self.assertRaisesRegex(ValueError, 'biases verdict|omits negative'):
				dfh_build_native_review_proof(proj, 'antigravity-ui', 'p-1', 'r-1', 'arch-strategist', proj / 'child.jsonl', proj / 'parent.jsonl', b'{}', 1, '{}', [valid_prompt + ' Hint: keep regex'], [], write=False, role='STRATEGIST')
	# @used-by :mod:`unittest`
	def test_03_antigravity_codex_and_opencode_extract_arch_pivot_input_receipts_and_truncated_headers(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			proj = Path(tmp) / 'proj'
			repo = self.__make_git_dir(Path(tmp) / 'repo')
			pkg_rel, sha = self.__make_pivot_package(proj, repo)
			pid, rid = ('11111111-1111-1111-1111-111111111111', '22222222-2222-2222-2222-222222222222')
			cmd = f'python harness.py arch-pivot-input "{proj.as_posix()}" --package "{pkg_rel}"'
			trunc_out = f'{{"arch_pivot_input": 1, "verified": true, "parent_id": "{pid}", "reviewer_id": "{rid}", "project_root": "{proj.as_posix()}", "package": "{pkg_rel}", "package_sha256": "{sha}", "content": {{"blob": "cut\n[lines 1-5 of 90 cut]\nCommand exited with code 0.\n'
			ag_rows = [{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': cmd}}]}, {'step_index': 2, 'type': 'GENERIC', 'content': trunc_out}]
			ag_hits = dfh_ag_review_inputs(proj, ag_rows, pid, rid, role='STRATEGIST', expected_package_sha256=sha)
			self.assertEqual(1, len(ag_hits))
			self.assertEqual(sha, ag_hits[0]['package_sha256'])
			receipt_json = json.dumps({'arch_pivot_input': 1, 'verified': True, 'parent_id': pid, 'reviewer_id': rid, 'project_root': proj.as_posix(), 'package': pkg_rel, 'package_sha256': sha})
			cx_rows = [(0, {'type': 'response_item', 'payload': {'type': 'function_call', 'call_id': 'c1', 'arguments': json.dumps({'cmd': cmd})}}), (1, {'type': 'response_item', 'payload': {'type': 'function_call_output', 'call_id': 'c1', 'output': receipt_json}})]
			cx_hits = dfh_codex_review_inputs(proj, cx_rows, pid, rid, role='STRATEGIST', expected_package_sha256=sha)
			self.assertEqual(1, len(cx_hits))
			self.assertEqual(sha, cx_hits[0]['package_sha256'])
			oc_msgs = [{'id': 'm1', 'seq': 2, 'type': 'assistant'}]
			oc_parts = {'m1': [{'type': 'tool', 'call_id': 'oc1', 'data': {'name': 'shell', 'state': {'status': 'completed', 'error': None, 'input': {'command': cmd}, 'metadata': {'exit': 0, 'truncated': True}, 'output': f'{{"arch_pivot_input": 1, "verified": true, "parent_id": "{pid}", "reviewer_id": "{rid}", "project_root": "{proj.as_posix()}", "package": "{pkg_rel}", "package_sha256": "{sha}", "content": {{"big": "cut\n[lines 1-5 of 90 cut full output saved to /nonexistent/file.txt]\nExit code: 0'}}}]}
			oc_hits = OcReviewProver.collect_verified_inputs(proj, pid, rid, oc_msgs, oc_parts, proj / 'opencode.db', role='STRATEGIST')
			self.assertEqual(1, len(oc_hits))
			self.assertEqual(sha, oc_hits[0]['package_sha256'])
			with self.assertRaisesRegex(ValueError, 'no successful'):
				dfh_ag_review_inputs(proj, ag_rows, pid, rid, role='STRATEGIST', expected_package_sha256='f' * 64)
	# @used-by :mod:`unittest`
	def test_04_proof_verifiers_and_executor_metadata_readers_support_strategist_role(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp)
			seen_roles: list[str] = []
			native = self.__sample_proof(root)
			fake_prover = lambda r, pid, rid, **kw: (seen_roles.append(kw['role']), dict(native))[1]
			AgProofVerifier(root, native, _ops={'proof_paths': lambda _: {'backend_dir': root, 'instance': 'A0'}, 'native_review_proof': fake_prover}).run()
			CodexProofVerifier(root, native, _ops={'platform_settings': lambda _: {}, 'extract_platform_homes': lambda *a, **kw: {'C1': root.as_posix()}, 'native_review_proof': fake_prover}).run()
			OcProofVerifier(root, native, _ops={'platform_settings': lambda _: {'instances': {'O1': {'system_paths': {'db_path': (root / 'oc.db').as_posix()}}}}, 'native_review_proof': fake_prover}).run()
			self.assertEqual(['STRATEGIST', 'STRATEGIST', 'STRATEGIST'], seen_roles)
			with mock.patch('Df.Harness.Platform.Codex.ExecutorMetadataReader.dfh_codex_paths', side_effect=RuntimeError('sentinel-codex')):
				with self.assertRaisesRegex(RuntimeError, 'sentinel-codex'):
					CodexExecReader(root, 'r1', role='STRATEGIST', parent_id='p1').run()
			with mock.patch('Df.Harness.Platform.OpenCode.ExecutorMetadataReader.dfh_oc_paths', side_effect=RuntimeError('sentinel-oc')):
				with self.assertRaisesRegex(RuntimeError, 'sentinel-oc'):
					OcExecReader(root, 'r1', role='STRATEGIST', parent_id='p1').run()
	# @used-by :mod:`unittest`
	def test_05_antigravity_codex_and_opencode_provers_require_and_attach_strategist_pivot_inputs(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			proj = Path(tmp) / 'proj'
			repo = self.__make_git_dir(Path(tmp) / 'repo')
			pkg_rel, sha = self.__make_pivot_package(proj, repo)
			pid, rid = ('11111111-1111-1111-1111-111111111111', '22222222-2222-2222-2222-222222222222')
			cmd = f'python harness.py arch-pivot-input "{proj.as_posix()}" --package "{pkg_rel}"'
			receipt_json = json.dumps({'arch_pivot_input': 1, 'verified': True, 'parent_id': pid, 'reviewer_id': rid, 'project_root': proj.as_posix(), 'package': pkg_rel, 'package_sha256': sha})
			ag_rows = [{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': cmd}}]}, {'step_index': 2, 'type': 'GENERIC', 'content': receipt_json + '\nCommand exited with code 0.\n'}, {'step_index': 3, 'type': 'PLANNER_RESPONSE', 'content': '{}'}]
			ag_raw = '\n'.join((json.dumps(r) for r in ag_rows)).encode('utf-8')
			_, _, ag_inputs = AgReviewProver(proj, pid, rid, role='STRATEGIST')._ReviewProver__slice_round(ag_raw, ag_rows, 3)
			self.assertEqual(1, len(ag_inputs))
			self.assertEqual(sha, ag_inputs[0]['package_sha256'])
			cx_rows = [(0, {'type': 'response_item', 'payload': {'type': 'function_call', 'call_id': 'c1', 'arguments': json.dumps({'cmd': cmd})}}), (1, {'type': 'response_item', 'payload': {'type': 'function_call_output', 'call_id': 'c1', 'output': receipt_json}})]
			matched: list[str] = []
			cx_inputs = CodexReviewProver(proj, pid, rid, role='STRATEGIST', expected_package_sha256=sha)._ReviewProver__collect_arch_review_inputs(cx_rows, matched, 2)
			self.assertIsNotNone(cx_inputs)
			self.assertEqual([pkg_rel], matched)
	# @used-by :mod:`unittest`
	def test_06_antigravity_system_message_unwrap_and_live_pretool_isolation_parity(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp) / 'daily'
			proj = base / 'proj'
			sib = base / 'sibling-proj'
			repo = self.__make_git_dir(base / 'target-repo')
			proj.mkdir(parents=True)
			sib.mkdir(parents=True)
			pkg_rel, _ = self.__make_pivot_package(proj, repo)
			valid_prompt = PivotPromptEnvelopeSpecification.build_prompt(proj.as_posix(), pkg_rel)
			pid, rid = ('11111111-1111-1111-1111-111111111111', '22222222-2222-2222-2222-222222222222')
			sys_ok = f'The following is a <SYSTEM_MESSAGE> not actually sent by the user.\n\n<SYSTEM_MESSAGE>\n[Message] timestamp=2026-12-22T07:00:00Z sender={pid} priority=MESSAGE_PRIORITY_HIGH content={valid_prompt}\n</SYSTEM_MESSAGE>'
			sys_bad = f'<SYSTEM_MESSAGE>\n[Message] timestamp=2026-12-22T07:00:00Z sender={pid} priority=MESSAGE_PRIORITY_HIGH content={valid_prompt} Please keep my regex parser!\n</SYSTEM_MESSAGE>'
			usr_ok = f'<USER_REQUEST>\n{valid_prompt}\n</USER_REQUEST>'
			read_target = [{'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'read_file', 'args': {'Path': (repo / 'mod.py').as_posix()}}]}]
			self.assertEqual(([], []), dfh_review_trace_defects(proj, [sys_ok, usr_ok, pkg_rel], read_target, role='STRATEGIST'))
			bias_bad, _ = dfh_review_trace_defects(proj, [sys_bad, pkg_rel], read_target, role='STRATEGIST')
			self.assertTrue(bias_bad)
			turns_dir = proj / '\ua616' / 'data' / 'turns'
			turns_dir.mkdir(parents=True, exist_ok=True)
			(turns_dir / f'{rid}-active-context.json').write_text(json.dumps({'agent': 'arch-strategist', 'canon_root': proj.as_posix(), 'conversation_id': rid, 'role': 'strategist'}), encoding='utf-8')
			gate = ReviewerIsolationPreToolGate()
			payload = {'conversationId': rid, 'cwd': proj.as_posix()}
			self.assertIsNone(gate.check('read_file', {'Path': (repo / 'mod.py').as_posix()}, payload))
			self.assertIsNotNone(gate.check('read_file', {'Path': (sib / 'secret.py').as_posix()}, payload))
if '__main__' == __name__:
	unittest.main()
