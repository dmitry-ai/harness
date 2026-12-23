# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import hashlib
import json
import sqlite3
import sys
import tempfile
import unittest
import uuid
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# 2026-12-23 "Implement POLICY provenance verification and circuit breaker": https://github.com/dmitry-ai/harness/issues/849
class PolicyProvenanceAndCircuitBreakerTests(unittest.TestCase):
	# @used-by :meth:`PolicyProvenanceAndCircuitBreakerTests.test_03_subagent_policy_verifier_adapter_enforces_waivable_schema_and_native_proof()`
	# @used-by :meth:`PolicyProvenanceAndCircuitBreakerTests.test_05_bare_workspace_policy_identity_role_guard_and_strict_types()`
	@staticmethod
	def _build_registry():
		from Df.Harness.Aspect.AspectRegistry import AspectRegistry
		from Df.Harness.Aspect.AspectSpec import AspectSpec
		from Df.Harness.Aspect.Polarity import Polarity
		from Df.Harness.Aspect.Stage import Stage
		reg = AspectRegistry()
		reg.register(AspectSpec(id='doc4.markdown_table', rule_ref='DOC-4', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL, Stage.ANSWER_PREPARE}), allowed_surfaces=frozenset({'chat_reply', 'plan_artifact'}), module_path='Df.Harness.Aspect.Checks.Dummy', class_name='Dummy'))
		reg.register(AspectSpec(id='turn.read_only', rule_ref='SCOPE-1', polarity=Polarity.OPT_IN_RESTRICTION, waivable=True, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset({'any'}), module_path='Df.Harness.Aspect.Checks.Dummy', class_name='Dummy'))
		reg.register(AspectSpec(id='file3.turn_state_perimeter', rule_ref='FILE-3', polarity=Polarity.HARD_INVARIANT, waivable=False, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset({'any'}), module_path='Df.Harness.Aspect.Checks.TurnStatePerimeterCheck', class_name='TurnStatePerimeterCheck'))
		return reg
	# @used-by :mod:`unittest`
	def test_01_strategist_trace_policy_supports_policy_role_receipts_and_envelope(self) -> None:
		from Df.Harness.Arch.StrategistTracePolicy import StrategistTracePolicy
		from Df.Harness.Policy.PolicyPromptEnvelopeSpecification import PolicyPromptEnvelopeSpecification
		self.assertEqual('POLICY', StrategistTracePolicy.ROLE_POLICY)
		self.assertTrue(StrategistTracePolicy.is_policy('policy'))
		self.assertFalse(StrategistTracePolicy.is_policy('STRATEGIST'))
		self.assertFalse(StrategistTracePolicy.allows_target_repo_roots('POLICY'))
		self.assertEqual('POLICY', StrategistTracePolicy.infer_role({'agent_name': 'policy-verifier'}))
		self.assertEqual('POLICY', StrategistTracePolicy.infer_role({'executor_metadata': {'role': 'POLICY'}}))
		self.assertTrue(StrategistTracePolicy.is_input_command('python harness.py policy-input . --package x.json', 'POLICY'))
		self.assertFalse(StrategistTracePolicy.is_input_command('python harness.py arch-pivot-input . --package x.json', 'POLICY'))
		self.assertEqual('policy_input', StrategistTracePolicy.receipt_key('POLICY'))
		self.assertTrue(StrategistTracePolicy.package_stem_matches_sha('policy-0123456789ab', '0123456789abcdef' * 4))
		raw = 'prefix\n{"policy_input": 1, "verified": true, "package": "p.json",\n"content": {"big": true}\n}\n'
		hdrs = StrategistTracePolicy.extract_anchored_receipt_headers(raw, 'POLICY')
		self.assertEqual(1, len(hdrs))
		self.assertEqual(1, json.loads(hdrs[0])['policy_input'])
		pkg = '\ua616/data/policy-packages/policy-0123456789ab.json'
		good = PolicyPromptEnvelopeSpecification.build_prompt('C:/work/proj', pkg)
		self.assertEqual([], StrategistTracePolicy.prompt_defects([good, pkg], role='POLICY'))
		self.assertEqual([], StrategistTracePolicy.prompt_defects([f'<USER_REQUEST>\n{good}\n</USER_REQUEST>'], role='POLICY'))
		self.assertEqual([], StrategistTracePolicy.prompt_defects(['gAAAAABnCiphertextOnly'], role='POLICY'))
		self.assertTrue(bool(StrategistTracePolicy.prompt_defects([good + ' Bias!'], role='POLICY')))
		self.assertTrue(bool(StrategistTracePolicy.prompt_defects([], role='POLICY')))
	# @used-by :mod:`unittest`
	def test_02_executor_metadata_readers_and_antigravity_prover_accept_policy_role(self) -> None:
		from Df.Harness.Platform.Antigravity.ExecutorMetadataReader import ExecutorMetadataReader as AgReader
		from Df.Harness.Platform.Antigravity.ReviewProver import ReviewProver as AgProver
		from Df.Harness.Platform.Codex.ExecutorMetadataReader import ExecutorMetadataReader as CxReader
		from Df.Harness.Platform.Codex.ReviewProver import ReviewProver as CxProver
		from Df.Harness.Platform.OpenCode.ExecutorMetadataReader import ExecutorMetadataReader as OcReader
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			for cls, kw in ((AgReader, {'backend': root / 'ag'}), (CxReader, {'backend': root / 'cx'}), (OcReader, {'backend': root / 'oc/opencode.db'})):
				try:
					cls(root, str(uuid.uuid4()), role='POLICY', parent_id=str(uuid.uuid4()), **kw).run()
				except ValueError as exc:
					self.assertNotIn('Unknown executor role', str(exc))
				except (FileNotFoundError, OSError, sqlite3.Error):
					pass
			pid, rid = (str(uuid.uuid4()), str(uuid.uuid4()))
			pkg_rel = '\ua616/data/policy-packages/policy-0123456789ab.json'
			pkg_path = root / pkg_rel
			pkg_path.parent.mkdir(parents=True, exist_ok=True)
			pkg_bytes = b'{"schema_version":1}'
			pkg_path.write_bytes(pkg_bytes)
			sha = hashlib.sha256(pkg_bytes).hexdigest()
			cmd = f'python harness.py policy-input "{root.as_posix()}" --package "{pkg_rel}"'
			receipt = json.dumps({'package': pkg_rel, 'package_sha256': sha, 'parent_id': pid, 'policy_input': 1, 'project_root': root.as_posix(), 'reviewer_id': rid, 'verified': True})
			empty_rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': 'x'}, {'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': '{}'}]
			with self.assertRaises(ValueError):
				AgProver(root, pid, rid, role='POLICY')._ReviewProver__slice_round(b'{}\n', empty_rows, 1)
			ag_rows = [{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': cmd}}]}, {'step_index': 2, 'type': 'GENERIC', 'content': receipt + '\nCommand exited with code 0.\n'}, {'step_index': 3, 'type': 'PLANNER_RESPONSE', 'content': '{}'}]
			_, _, ag_inputs = AgProver(root, pid, rid, role='POLICY')._ReviewProver__slice_round('\n'.join((json.dumps(r) for r in ag_rows)).encode('utf-8'), ag_rows, 3)
			self.assertEqual(1, len(ag_inputs))
			self.assertEqual(sha, ag_inputs[0]['package_sha256'])
			cx_rows = [(0, {'type': 'response_item', 'payload': {'type': 'function_call', 'call_id': 'c1', 'arguments': json.dumps({'cmd': cmd})}}), (1, {'type': 'response_item', 'payload': {'type': 'function_call_output', 'call_id': 'c1', 'output': receipt}})]
			matched: list[str] = []
			cx_inputs = CxProver(root, pid, rid, role='POLICY', expected_package_sha256=sha)._ReviewProver__collect_arch_review_inputs(cx_rows, matched, 2)
			self.assertIsNotNone(cx_inputs)
			self.assertEqual([pkg_rel], matched)
	# @used-by :mod:`unittest`
	def test_03_subagent_policy_verifier_adapter_enforces_waivable_schema_and_native_proof(self) -> None:
		from Df.Harness.Policy.PolicyVerifierPort import PolicyVerifierPort
		from Df.Harness.Policy.SubagentPolicyVerifierAdapter import SubagentPolicyVerifierAdapter
		reg = self._build_registry()
		pkg_sha = 'a' * 64
		valid_rep = {'deltas': [{'action': 'GRANT', 'aspect_id': 'doc4.markdown_table', 'lifetime': 'conversation', 'native_step': 2, 'quote': 'Use Markdown tables in replies', 'source_kind': 'user_input', 'surfaces': ['chat_reply']}, {'action': 'RESTRICT', 'aspect_id': 'turn.read_only', 'lifetime': 'turn', 'native_step': 2, 'quote': 'Do not edit files', 'source_kind': 'user_input', 'surfaces': ['any']}], 'package_sha256': pkg_sha, 'presets': [], 'schema_version': 1}
		proof_stub = {'agent_name': 'policy-verifier', 'executor_metadata': {'role': 'POLICY'}, 'final_response': json.dumps(valid_rep), 'reviewer_id': 'rev-1', 'verified': True}
		adapter = SubagentPolicyVerifierAdapter(reg, project_root=Path('.'), parent_id='par-1', reviewer_id='rev-1', proof_fn=lambda **_kw: proof_stub)
		self.assertIsInstance(adapter, PolicyVerifierPort)
		self.assertIsNone(PolicyVerifierPort.verify(adapter, Path('p.json'), {'package_sha256': pkg_sha}))
		res = adapter.verify(Path('p.json'), {'package_sha256': pkg_sha})
		self.assertEqual(2, len(res['report']['deltas']))
		self.assertEqual('rev-1', res['native_proof']['reviewer_id'])
		bad_cases = (
			{**valid_rep, 'package_sha256': 'b' * 64},
			{**valid_rep, 'deltas': [{'action': 'GRANT', 'aspect_id': 'file3.turn_state_perimeter', 'lifetime': 'turn', 'native_step': 1, 'quote': 'q', 'source_kind': 'user_input', 'surfaces': ['any']}]},
			{**valid_rep, 'deltas': [{'action': 'GRANT', 'aspect_id': 'unknown.aspect', 'lifetime': 'turn', 'native_step': 1, 'quote': 'q', 'source_kind': 'user_input', 'surfaces': ['any']}]},
			{**valid_rep, 'deltas': [{'action': 'RESTRICT', 'aspect_id': 'doc4.markdown_table', 'lifetime': 'turn', 'native_step': 1, 'quote': 'q', 'source_kind': 'user_input', 'surfaces': ['chat_reply']}]},
			{**valid_rep, 'deltas': [{'action': 'GRANT', 'aspect_id': 'turn.read_only', 'lifetime': 'turn', 'native_step': 1, 'quote': 'q', 'source_kind': 'user_input', 'surfaces': ['any']}]},
			{**valid_rep, 'deltas': [{'action': 'GRANT', 'aspect_id': 'doc4.markdown_table', 'lifetime': 'turn', 'native_step': 1, 'quote': 'q', 'source_kind': 'user_input', 'surfaces': ['rules_doc']}]},
			{**valid_rep, 'presets': ['unknown']},
		)
		for bad in bad_cases:
			with self.assertRaises(ValueError):
				SubagentPolicyVerifierAdapter.validate_report(bad, expected_package_sha256=pkg_sha, registry=reg)
		fenced_adapter = SubagentPolicyVerifierAdapter(reg, project_root=Path('.'), parent_id='par-1', reviewer_id='rev-1', proof_fn=lambda **_kw: {'agent_name': 'policy-verifier', 'executor_metadata': {'role': 'POLICY'}, 'final_response': '```json\n' + json.dumps(valid_rep) + '\n```'})
		with self.assertRaises(ValueError):
			fenced_adapter.verify(Path('p.json'), {'package_sha256': pkg_sha})
	# @used-by :mod:`unittest`
	def test_04_policy_circuit_breaker_blocks_unchanged_retries_and_opens_on_change(self) -> None:
		from Df.Harness.Policy.PolicyCircuitBreaker import PolicyCircuitBreaker
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		key1 = PolicyCircuitBreaker.compute_key('req-1', 'clar-1', 'reg-1')
		self.assertEqual(64, len(key1))
		first = PolicyCircuitBreaker.check(None, requests_sha256='req-1', clarifications_sha256='clar-1', registry_version='reg-1')
		self.assertTrue(first['allowed'])
		self.assertFalse(first['cached'])
		existing = {'circuit_key': key1, 'policy_sha256': 'pol-sha-1', 'policy_verification_required': False}
		dup = PolicyCircuitBreaker.check(existing, requests_sha256='req-1', clarifications_sha256='clar-1', registry_version='reg-1')
		self.assertFalse(dup['allowed'])
		self.assertTrue(dup['cached'])
		self.assertEqual('pol-sha-1', dup['policy_sha256'])
		pending = {**existing, 'policy_verification_required': True}
		self.assertTrue(PolicyCircuitBreaker.check(pending, requests_sha256='req-1', clarifications_sha256='clar-1', registry_version='reg-1')['allowed'])
		self.assertTrue(PolicyCircuitBreaker.check(existing, requests_sha256='req-2', clarifications_sha256='clar-1', registry_version='reg-1')['allowed'])
		self.assertTrue(PolicyCircuitBreaker.check(existing, requests_sha256='req-1', clarifications_sha256='clar-2', registry_version='reg-1')['allowed'])
		self.assertTrue(PolicyCircuitBreaker.check(existing, requests_sha256='req-1', clarifications_sha256='clar-1', registry_version='reg-2')['allowed'])
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, ['scripts/Df/Harness/Arch/StrategistTracePolicy.py', 'scripts/Df/Harness/Policy/PolicyVerifierPort.py', 'scripts/Df/Harness/Policy/SubagentPolicyVerifierAdapter.py', 'scripts/Df/Harness/Policy/PolicyCircuitBreaker.py']))
	# @used-by :mod:`unittest`
	def test_05_bare_workspace_policy_identity_role_guard_and_strict_types(self) -> None:
		from unittest import mock
		from Df.Harness.Policy.SubagentPolicyVerifierAdapter import SubagentPolicyVerifierAdapter
		from Df.Harness.lib.request_binding import dfh_review_project_id
		from Df.Harness.lib.trace_review import dfh_build_native_review_proof
		reg = self._build_registry()
		pkg_sha = 'a' * 64
		rep = {'deltas': [{'action': 'GRANT', 'aspect_id': 'doc4.markdown_table', 'lifetime': 'turn', 'native_step': 1, 'quote': 'q', 'source_kind': 'user_input', 'surfaces': ['chat_reply']}], 'package_sha256': pkg_sha, 'presets': [], 'schema_version': 1}
		with tempfile.TemporaryDirectory() as td:
			bare = Path(td).resolve() / 'bare-repo'
			(bare / '.git').mkdir(parents=True)
			self.assertTrue(dfh_review_project_id(bare, role='POLICY').startswith('text-'))
			pkg = '\ua616/data/policy-packages/policy-0123456789ab.json'
			prompt = f'Run policy-input on {bare.as_posix()} --package {pkg} and return bare JSON PolicyDeltaReport.'
			proof = dfh_build_native_review_proof(bare, 'antigravity-ui', 'p-1', 'r-1', 'policy-verifier', bare / 'c.jsonl', bare / 'p.jsonl', b'{}\n', 1, json.dumps(rep), [prompt, pkg], [], write=False, role='POLICY')
			self.assertEqual('policy-verifier', proof['agent_name'])
			self.assertTrue(proof['project_id'].startswith('text-'))
		spoof_adapter = SubagentPolicyVerifierAdapter(reg, project_root=Path('.'), parent_id='p-1', reviewer_id='r-1', proof_fn=lambda **_kw: {'agent_name': 'arch-auditor', 'final_response': json.dumps(rep), 'role': 'ARCH'})
		with self.assertRaises(ValueError):
			spoof_adapter.verify(Path('p.json'), {'package_sha256': pkg_sha})
		with self.assertRaises(ValueError):
			SubagentPolicyVerifierAdapter(reg, project_root=Path('.'), parent_id='p-1', reviewer_id='r-1', platform='bogus-ui')
		with mock.patch('Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.native_review_proof', return_value={'agent_name': 'policy-verifier', 'final_response': json.dumps(rep), 'role': 'POLICY'}) as m_proof:
			st_root = Path('.').resolve()
			res = SubagentPolicyVerifierAdapter(reg, project_root=st_root, parent_id='p-1', reviewer_id='r-1', platform='codex-ui', storage_root=st_root).verify(Path('p.json'), {'package_sha256': pkg_sha})
			self.assertEqual('policy-verifier', res['native_proof']['agent_name'])
			self.assertEqual('codex', m_proof.call_args.kwargs['platform'])
			self.assertEqual(st_root, m_proof.call_args.kwargs['storage_root'])
		for bad in ({**rep, 'deltas': [{'action': 'RESTRICT', 'aspect_id': 'turn.read_only', 'lifetime': 'turn', 'native_step': 1, 'quote': 'q', 'source_kind': 'user_input', 'surfaces': [123]}]}, {**rep, 'presets': [123]}):
			with self.assertRaises(ValueError):
				SubagentPolicyVerifierAdapter.validate_report(bad, expected_package_sha256=pkg_sha, registry=reg)
if '__main__' == __name__:
	unittest.main()