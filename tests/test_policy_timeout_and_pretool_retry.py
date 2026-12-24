# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
from __future__ import annotations
from pathlib import Path
from typing import Any
from unittest.mock import patch
import inspect
import json
import re
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :meth:`PolicyTimeoutAndPretoolRetryTests.test_01_daemon_policy_adapters_compiler_and_ask_question_gate_allow_realistic_timeout()`
# @used-by :meth:`PolicyTimeoutAndPretoolRetryTests.test_02_pretool_resolve_policy_retries_once_on_pending_retry_and_allows_markdown_table()`
# @used-by :meth:`PolicyTimeoutAndPretoolRetryTests.test_03_pretool_retry_caps_at_single_attempt_and_keeps_hot_hook_budget_clean()`
class _CaptureExtractor:
	# @used-by :func:`_seed_pending_turn()`
	# @used-by :meth:`PolicyTimeoutAndPretoolRetryTests.test_01_daemon_policy_adapters_compiler_and_ask_question_gate_allow_realistic_timeout()`
	# @used-by :meth:`PolicyTimeoutAndPretoolRetryTests.test_02_pretool_resolve_policy_retries_once_on_pending_retry_and_allows_markdown_table()`
	# @used-by :meth:`PolicyTimeoutAndPretoolRetryTests.test_03_pretool_retry_caps_at_single_attempt_and_keeps_hot_hook_budget_clean()`
	# @used-by :meth:`PolicyTimeoutAndPretoolRetryTests.test_04_r1_fixes_shared_ask_question_deadline_fail_closed_retry_cas_and_port_default()`
	def __init__(self, outcomes: list[Any]) -> None:
		self.calls = 0
		self.outcomes = list(outcomes)
		self.timeouts: list[float] = []
	# @used-by unused
	def extract(self, prompt: str, *, timeout: float=12.0) -> dict[str, Any]:
		self.calls += 1
		self.timeouts.append(float(timeout))
		cur = self.outcomes.pop(0)
		if isinstance(cur, BaseException):
			raise cur
		m = re.search(r'package_sha256:\s*([0-9a-f]{64})', prompt)
		sha = m.group(1) if m else ''
		raw = json.dumps({'deltas': cur.get('deltas', []), 'package_sha256': sha, 'presets': cur.get('presets', []), 'schema_version': 1})
		return {'latency_ms': 42, 'model': 'MODEL_PLACEHOLDER_M558', 'platform': 'antigravity', 'raw_text': raw}
# @used-by :meth:`PolicyTimeoutAndPretoolRetryTests.test_02_pretool_resolve_policy_retries_once_on_pending_retry_and_allows_markdown_table()`
# @used-by :meth:`PolicyTimeoutAndPretoolRetryTests.test_03_pretool_retry_caps_at_single_attempt_and_keeps_hot_hook_budget_clean()`
# @used-by :meth:`PolicyTimeoutAndPretoolRetryTests.test_04_r1_fixes_shared_ask_question_deadline_fail_closed_retry_cas_and_port_default()`
def _seed_pending_turn(td: str, tk: str, cid: str, req_text: str) -> tuple[Path, Path, Path]:
	from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
	from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
	root = Path(td).resolve()
	turns = root / '\ua616/data/turns'
	scratch = root / '\ua616/data/scratch'
	turns.mkdir(parents=True)
	scratch.mkdir(parents=True)
	reqs = [{'native_step': 10, 'text': req_text}]
	st_p = turns / f'{tk}.json'
	st_p.write_text(json.dumps({'conversation_id': cid, 'key': tk, 'native_backend': str(root), 'native_start_step': 10, 'platform': 'antigravity', 'requests': reqs, 'status': 'open'}), encoding='utf-8')
	ActiveTurnPointer.write(turns, cid, {'canon_root': str(root), 'conversation_id': cid, 'native_start_step': 10, 'role': 'primary', 'turn_key': tk, 'turns_dir': str(turns)})
	PolicyCompilerService.compile_turn_policy(turns, tk, conversation_id=cid, platform='antigravity', requests=reqs, backend=str(root), extractor=_CaptureExtractor([TimeoutError('cold timeout')]))
	return (root, turns, scratch / f'answer-{tk}.md')
# @used-by :mod:`unittest`
class PolicyTimeoutAndPretoolRetryTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_daemon_policy_adapters_compiler_and_ask_question_gate_allow_realistic_timeout(self) -> None:
		from Df.Harness.Gate.AskQuestionGate import AskQuestionGate
		from Df.Harness.Platform.Antigravity.DaemonPolicyAdapter import DaemonPolicyAdapter as AgAdapter
		from Df.Harness.Platform.OpenCode.DaemonPolicyAdapter import DaemonPolicyAdapter as OcAdapter
		from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
		self.assertGreaterEqual(AgAdapter.MAX_TIMEOUT_S, 10.0)
		self.assertGreaterEqual(OcAdapter.MAX_TIMEOUT_S, 10.0)
		self.assertGreaterEqual(PolicyCompilerService.DEFAULT_TIMEOUT_S, 10.0)
		self.assertGreaterEqual(AskQuestionGate.SEMANTIC_TIMEOUT_S, 10.0)
		self.assertLessEqual(AgAdapter.MAX_TIMEOUT_S, 15.0)
		self.assertLessEqual(OcAdapter.MAX_TIMEOUT_S, 15.0)
		ext = _CaptureExtractor([{'deltas': [], 'presets': []}])
		with tempfile.TemporaryDirectory() as td:
			turns = Path(td) / '\ua616/data/turns'
			turns.mkdir(parents=True)
			(turns / 'tk-t.json').write_text(json.dumps({'conversation_id': 'cid-t', 'key': 'tk-t', 'status': 'open'}), encoding='utf-8')
			PolicyCompilerService.compile_turn_policy(turns, 'tk-t', conversation_id='cid-t', platform='antigravity', requests=[{'native_step': 1, 'text': 'Use a table'}], extractor=ext)
		self.assertEqual(1, ext.calls)
		self.assertGreaterEqual(ext.timeouts[0], 10.0)
	# @used-by :mod:`unittest`
	def test_02_pretool_resolve_policy_retries_once_on_pending_retry_and_allows_markdown_table(self) -> None:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
		from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
		from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
		grant = {'action': 'GRANT', 'aspect_id': 'doc4.markdown_table', 'lifetime': 'conversation', 'native_step': 10, 'quote': 'составь таблицу', 'source_kind': 'user_input', 'surfaces': ['chat_reply']}
		with tempfile.TemporaryDirectory() as td:
			root, turns, answer_p = _seed_pending_turn(td, 'tk-md', 'cid-md', 'Итак, составь теперь таблицу различий.')
			self.assertTrue(StageAdapter.resolve_policy(turns_dir=turns, conversation_id='cid-md', turn_key='tk-md').pending_retry)
			rec_ext = _CaptureExtractor([{'deltas': [grant], 'presets': []}])
			payload = {'conversation_id': 'cid-md', 'cwd': str(root), 'toolCall': {'args': {'Content': '# 1. Таблица\n\n| A | B |\n| :--- | :--- |\n| 1 | 2 |\n', 'Path': str(answer_p)}, 'name': 'write_file'}}
			with patch.object(PolicyCompilerService, '_PolicyCompilerService__resolve_extractor', return_value=rec_ext):
				dec = MarkdownSlopGate(payload).run()
			self.assertEqual('allow', dec['decision'])
			self.assertEqual(1, rec_ext.calls)
			dig = ActivePolicyProjection.read_digest(turns, 'cid-md', 'tk-md')
			self.assertIsNotNone(dig)
			self.assertFalse(dig['pending_retry'])
			self.assertEqual({'doc4.markdown_table': ['chat_reply']}, dig['active_grants'])
	# @used-by :mod:`unittest`
	def test_03_pretool_retry_caps_at_single_attempt_and_keeps_hot_hook_budget_clean(self) -> None:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
		from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		with tempfile.TemporaryDirectory() as td:
			root, turns, answer_p = _seed_pending_turn(td, 'tk-cap', 'cid-cap', 'Составь таблицу.')
			fail_ext = _CaptureExtractor([TimeoutError('still timed out'), RuntimeError('must not be called')])
			payload = {'conversation_id': 'cid-cap', 'cwd': str(root), 'toolCall': {'args': {'Content': '# 1. T\n', 'Path': str(answer_p)}, 'name': 'write_file'}}
			with patch.object(PolicyCompilerService, '_PolicyCompilerService__resolve_extractor', return_value=fail_ext):
				p1 = StageAdapter.resolve_policy_for_pre_tool(payload, target_path=str(answer_p))
				p2 = StageAdapter.resolve_policy_for_pre_tool(payload, target_path=str(answer_p))
			self.assertEqual(1, fail_ext.calls)
			self.assertFalse(p1.pending_retry)
			self.assertFalse(p2.pending_retry)
			self.assertFalse(ActivePolicyProjection.read_digest(turns, 'cid-cap', 'tk-cap')['pending_retry'])
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, ['scripts/Df/Harness/Aspect/StageAdapter.py', 'scripts/Df/Harness/Gate/AskQuestionGate.py', 'scripts/Df/Harness/Policy/PolicyCompilerService.py']))
	# @used-by :mod:`unittest`
	def test_04_r1_fixes_shared_ask_question_deadline_fail_closed_retry_cas_and_port_default(self) -> None:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Gate.AskQuestionGate import AskQuestionGate
		from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
		from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
		from Df.Harness.Policy.PolicyExtractorPort import PolicyExtractorPort
		from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository
		self.assertEqual(12.0, inspect.signature(PolicyExtractorPort.extract).parameters['timeout'].default)
		AskQuestionGate.clear_semantic_cache()
		ext_to = _CaptureExtractor([TimeoutError('hung'), RuntimeError('must not run')])
		gate = AskQuestionGate(extractor=ext_to)
		qs = [{'options': ['A', 'B'], 'question': 'Pick color?'}, {'options': ['C', 'D'], 'question': 'Pick size?'}, {'options': ['E', 'F'], 'question': 'Pick shape?'}]
		self.assertIsNone(gate.check('ask_question', {'questions': qs}))
		self.assertEqual(1, ext_to.calls)
		with tempfile.TemporaryDirectory() as td:
			root, turns, answer_p = _seed_pending_turn(td, 'tk-fc', 'cid-fc', 'Составь таблицу.')
			payload = {'conversation_id': 'cid-fc', 'cwd': str(root), 'toolCall': {'args': {'Content': '# 1. T\n\n| A | B |\n| :--- | :--- |\n| 1 | 2 |\n', 'Path': str(answer_p)}, 'name': 'write_file'}}
			with patch.object(PolicyCompilerService, 'maybe_retry_pending', side_effect=TimeoutError('lock busy')):
				dec = MarkdownSlopGate(payload).run()
			self.assertEqual('deny', dec['decision'])
			st_before = json.loads((turns / 'tk-fc.json').read_text(encoding='utf-8'))
			ck = st_before['aspect_policy']['failed_circuit_key']
			won = {'circuit_key': ck, 'effective': {'grants': {'doc4.markdown_table': ['chat_reply']}, 'restrictions': {}}, 'pending_retry': False, 'policy_sha256': 'win-sha', 'presets': [], 'retry_attempts': 0, 'schema_version': 1}
			TurnPolicyRepository.write_policy(turns, 'tk-fc', won, conversation_id='cid-fc')
			stale = {'circuit_key': ck, 'effective': {'grants': {}, 'restrictions': {}}, 'pending_retry': False, 'policy_sha256': 'stale-sha', 'presets': [], 'retry_attempts': 1, 'schema_version': 1}
			res = TurnPolicyRepository.write_policy(turns, 'tk-fc', stale, conversation_id='cid-fc', only_if_pending_circuit=ck)
			self.assertEqual('win-sha', res['policy_sha256'])
			newer = {'circuit_key': 'newer-k2', 'effective': {'grants': {'doc4.markdown_table': ['chat_reply']}, 'restrictions': {}}, 'pending_retry': False, 'policy_sha256': 'k2-sha', 'presets': [], 'retry_attempts': 0, 'schema_version': 1}
			TurnPolicyRepository.write_policy(turns, 'tk-fc', newer, conversation_id='cid-fc')
			res2 = TurnPolicyRepository.write_policy(turns, 'tk-fc', stale, conversation_id='cid-fc', only_if_pending_circuit=ck)
			self.assertEqual('k2-sha', res2['policy_sha256'])
			self.assertEqual(frozenset({'chat_reply'}), StageAdapter.resolve_policy(turns_dir=turns, conversation_id='cid-fc', turn_key='tk-fc').grants.get('doc4.markdown_table'))
			with patch.object(PolicyCompilerService, 'maybe_retry_pending', return_value=None):
				refreshed = StageAdapter._StageAdapter__retry_pending_policy(turns, 'tk-fc', 'cid-fc', StageAdapter.resolve_policy(policy_doc={'pending_retry': True}))
			self.assertEqual(frozenset({'chat_reply'}), refreshed.grants.get('doc4.markdown_table'))
if '__main__' == __name__:
	unittest.main()