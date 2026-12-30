# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.App.AppWriteContentProjector import AppWriteContentProjector
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.HarnessGateSpecs import HarnessGateSpecs
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.RepoTouchLedger import RepoTouchLedger
from Df.Harness.Gate.UnresolvedActionLedger import UnresolvedActionLedger
from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
from Df.Harness.Hook.TranscriptSpanReader import TranscriptSpanReader
from Df.Harness.Issue.IssueFirstPreToolReceipt import IssueFirstPreToolReceipt
from Df.Harness.Model.CognitiveProfile import CognitiveProfile
from Df.Harness.Model.ControlPlaneGateway import ControlPlaneGateway
from Df.Harness.Platform.Antigravity.DaemonPolicyAdapter import DaemonPolicyAdapter
from Df.Harness.Platform.OpenCode.PreToolSnapshotCache import PreToolSnapshotCache
from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
from Df.Harness.Policy.DenialPolicyRefresher import DenialPolicyRefresher
from Df.Harness.Policy.JournalReferenceAttachmentReader import JournalReferenceAttachmentReader
from Df.Harness.Policy.PolicyCircuitBreaker import PolicyCircuitBreaker
from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
from Df.Harness.Policy.PolicyPromptBuilder import PolicyPromptBuilder
from Df.Harness.Policy.PolicyReportValidator import PolicyReportValidator
from Df.Harness.Policy.PriorAssistantContextReader import PriorAssistantContextReader
from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
from Df.Harness.Tdd.WriteClassificationReceipt import WriteClassificationReceipt
import atexit
import json
import tempfile
import unittest
_TD = tempfile.TemporaryDirectory()
atexit.register(_TD.cleanup)
_T3_BASE, _T3_CID, _T3_TK = (Path(_TD.name).resolve() / 't3', '12121212-1212-4121-8121-121212121212', 'a' * 40)
(_T3_TDIR := _T3_BASE / 'ꘖ/data/turns').mkdir(parents=True)
(_T3_JP := _T3_BASE / 'ꙮ/≺/1–20/10.md').parent.mkdir(parents=True)
_T3_JP.write_text('# 1\nSkip TDD.\n', encoding='utf-8')
_WARM_REG = (ActivePolicyProjection, AppRegistry, AppWriteContentProjector, AspectCatalog.default_registry(), CognitiveProfile.control_plane_config(), ControlPlaneGateway, DaemonPolicyAdapter, EmergencyOverrideStore, ExecutionReceiptRepository, HarnessGateSpecs, HeadingTreeParser, IssueFirstPreToolReceipt, JournalReferenceAttachmentReader, PolicyCircuitBreaker, PolicyCompilerService, PolicyPromptBuilder, PolicyReportValidator, PreToolSnapshotCache, PriorAssistantContextReader, RepoTouchLedger, TranscriptSpanReader, TurnPolicyRepository, UnresolvedActionLedger, WriteClassificationReceipt)
# 2026-12-29
# "Wire bounded DenialPolicyRefresher proxy into PreToolRegistry":
# https://github.com/dmitry-ai/harness/issues/1285
class T152(unittest.TestCase):
	# 2026-12-29
	# "Wire bounded DenialPolicyRefresher proxy into PreToolRegistry":
	# https://github.com/dmitry-ai/harness/issues/1285
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual(9.0, DenialPolicyRefresher.REFRESH_TIMEOUT_S)
		self.assertEqual(9.0, DenialPolicyRefresher.default_timeout_seconds({'control_plane': {}}))
		self.assertEqual(6.5, DenialPolicyRefresher.default_timeout_seconds({'control_plane': {'denial_refresh_timeout_s': 6.5}}))
		self.assertEqual(9.0, DenialPolicyRefresher.default_timeout_seconds({'control_plane': {'denial_refresh_timeout_s': True}}))
	# 2026-12-29
	# "Wire bounded DenialPolicyRefresher proxy into PreToolRegistry":
	# https://github.com/dmitry-ai/harness/issues/1285
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with patch.object(DenialPolicyRefresher, 'recompile_for_pre_tool') as m_rec:
			self.assertIsNone(StageAdapter.refresh_on_pre_tool_denial({'cwd': '.'}, 'app_aspects', ('code_file',), 'deny'))
			for immune in sorted(GateEnforcementPolicy.EMERGENCY_IMMUNE_PRE_TOOL_MODULES):
				self.assertIsNone(StageAdapter.refresh_on_pre_tool_denial({'cwd': '.'}, immune, ('any',), 'deny'))
			self.assertEqual(0, m_rec.call_count)
			grant = TurnAspectPolicy(grants={'gate.tdd': frozenset({'any'})}, policy_sha256='sha-tdd')
			m_rec.return_value = grant
			out = StageAdapter.refresh_on_pre_tool_denial({'cwd': '.', 'toolCall': {'args': {'Path': 'a.py'}, 'name': 'edit_file'}}, 'tdd', ('code_file',), 'RED required')
		self.assertIs(grant, out)
		self.assertEqual(1, m_rec.call_count)
		self.assertEqual(['gate.tdd'], m_rec.call_args.args[1]['aspect_ids'])
	# 2026-12-29
	# "Wire bounded DenialPolicyRefresher proxy into PreToolRegistry":
	# https://github.com/dmitry-ai/harness/issues/1285
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		base, cid, tk, tdir = (_T3_BASE, _T3_CID, _T3_TK, _T3_TDIR)
		st_p = tdir / f'{tk}.json'
		st_p.write_text(json.dumps({'conversation_id': cid, 'instance': 'A7', 'key': tk, 'native_start_step': 1, 'platform': 'antigravity', 'project_root': str(base), 'requests': [{'native_step': 1, 'text': 'do ꙮ.10.1'}], 'status': 'open'}), encoding='utf-8')
		st_stat = st_p.stat()
		ActiveTurnPointer.write(tdir, cid, {'canon_root': str(base), 'conversation_id': cid, 'native_start_step': 1, 'role': 'primary', 'state_sig': [st_stat.st_mtime_ns, st_stat.st_size], 'turn_key': tk, 'turns_dir': str(tdir)})
		calls: list[int] = []
		ext = self._grant_extractor('gate.tdd', calls)
		gate = {'check': lambda _n, _a, _p: 'TDD Red-First required', 'module': 'agent_tools.gates.tdd', 'name': 'EXEC-2-TDD-GATE', 'priority': 10, 'tools': frozenset({'edit_file'})}
		pay = {'conversationId': cid, 'cwd': str(base)}
		with patch.object(PreToolRegistry, 'discover', return_value=[gate]), patch('Df.Harness.Platform.Antigravity.DaemonPolicyAdapter.DaemonPolicyAdapter', return_value=ext), patch('Df.Harness.Hook.WorkspaceContextFacade.WorkspaceContextFacade.resolve_hook_context', return_value=None):
			res = PreToolRegistry().run('edit_file', {'Path': str(base / 'a.py')}, pay, record_stall=False)
		self.assertEqual('allow', res['decision'])
		self.assertEqual(1, len(calls))
	# 2026-12-29
	# "Wire bounded DenialPolicyRefresher proxy into PreToolRegistry":
	# https://github.com/dmitry-ai/harness/issues/1285
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		app_gate = {'check': lambda _n, _a, _p: 'App gate denied', 'module': 'agent_tools.gates.app_aspects', 'name': 'APP-ASPECTS-GATE', 'priority': 135, 'tools': frozenset({'edit_file'})}
		with patch.object(PreToolRegistry, 'discover', return_value=[app_gate]), patch.object(StageAdapter, 'refresh_on_pre_tool_denial') as m_ref:
			res = PreToolRegistry().run('edit_file', {'Path': 'a.py'}, {'cwd': '.'}, record_stall=False)
		self.assertEqual('deny', res['decision'])
		self.assertEqual(0, m_ref.call_count)
	# 2026-12-29
	# "Wire bounded DenialPolicyRefresher proxy into PreToolRegistry":
	# https://github.com/dmitry-ai/harness/issues/1285
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		self.assertEqual(CognitiveProfile.DEFAULT_DENIAL_REFRESH_TIMEOUT_S, DenialPolicyRefresher.REFRESH_TIMEOUT_S)
		for bad in (float('inf'), float('nan'), 99.0, 0.01):
			self.assertEqual(9.0, DenialPolicyRefresher.default_timeout_seconds({'control_plane': {'denial_refresh_timeout_s': bad}}))
		seen_pay: list[dict] = []
		checks = [0]
		# @used-by :meth:`T152.t5()`
		def _g1(_n, _a, _p):
			checks[0] += 1
			return None if 1 < checks[0] else 'Granular perimeter violation'
		g1 = {'check': _g1, 'module': 'agent_tools.gates.journal_write', 'name': 'JOURNAL-WRITE-GATE', 'priority': 10, 'tools': frozenset({'edit_file'})}
		g2 = {'check': lambda _n, _a, _p: 'Still denied', 'module': 'agent_tools.gates.code_style', 'name': 'CODE-STYLE-GATE', 'priority': 20, 'tools': frozenset({'edit_file'})}
		gran = TurnAspectPolicy(grants={'file3.turn_state_perimeter': frozenset({'any'})}, policy_sha256='sha-gran')
		with patch.object(PreToolRegistry, 'discover', return_value=[g1, g2]), patch.object(StageAdapter, 'refresh_on_pre_tool_denial', side_effect=lambda p, *_a: (seen_pay.append(dict(p)) or gran)) as m_ref:
			res = PreToolRegistry().run('edit_file', {'filePath': 'sub/x.py'}, {'cwd': str(_T3_BASE)}, record_stall=False)
		self.assertTrue('deny' == res['decision'] and 2 == checks[0] and 1 == m_ref.call_count and 'edit_file' == seen_pay[0]['toolCall']['name'] and seen_pay[0]['toolCall']['args']['Path'].endswith('x.py'))
	# 2026-12-30
	# "Short-circuit redundant policy refreshes in DenialPolicyRefresher when referenced specs are already
	# compiled":
	# https://github.com/dmitry-ai/harness/issues/1359
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		base, cid, tk, tdir = (_T3_BASE, '34343434-3434-4343-8343-343434343434', 'b' * 40, _T3_TDIR)
		_, ref_sha = JournalReferenceAttachmentReader.load_for_turn(base, [{'native_step': 1, 'text': 'do ꙮ.10.1'}])
		fresh = {'circuit_key': 'ck-1', 'compiled_clarifications_count': 0, 'compiled_ref_sha': ref_sha, 'compiled_user_step': 1, 'pending_retry': False, 'policy_verification_required': False}
		st_p, calls = (tdir / f'{tk}.json', [])
		ext = self._grant_extractor('gate.tdd', calls)
		den = {'aspect_ids': ['gate.tdd'], 'reason': 'blocked'}
		st_p.write_text(json.dumps({'aspect_policy': fresh, 'conversation_id': cid, 'key': tk, 'native_start_step': 1, 'platform': 'antigravity', 'project_root': str(base), 'requests': [{'native_step': 1, 'text': 'do ꙮ.10.1'}], 'status': 'open'}), encoding='utf-8')
		self.assertIsNone(DenialPolicyRefresher.maybe_recompile(tdir, tk, den, {'conversation_id': cid, 'extractor': ext}))
		self.assertEqual(0, len(calls))
		for stale in ({**fresh, 'compiled_ref_sha': 'old'}, {**fresh, 'pending_retry': True}, {**fresh, 'last_error': 'err'}, {**fresh, 'policy_verification_required': True}):
			st_p.write_text(json.dumps({'aspect_policy': stale, 'conversation_id': cid, 'key': tk, 'native_start_step': 1, 'platform': 'antigravity', 'project_root': str(base), 'requests': [{'native_step': 1, 'text': 'do ꙮ.10.1'}], 'status': 'open'}), encoding='utf-8')
			self.assertIsNotNone(DenialPolicyRefresher.maybe_recompile(tdir, tk, den, {'conversation_id': cid, 'extractor': ext}))
		self.assertEqual(4, len(calls))
	# 2026-12-30
	# "Enforce analytical mutation fallthrough on refreshed PreToolUse policies in DenialPolicyRefresher":
	# https://github.com/dmitry-ai/harness/issues/1360
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		base, cid, tk, tdir = (_T3_BASE, '56565656-5656-4565-8565-565656565656', 'c' * 40, _T3_TDIR)
		st_p = tdir / f'{tk}.json'
		ActiveTurnPointer.write(tdir, cid, {'canon_root': str(base), 'conversation_id': cid, 'role': 'primary', 'turn_key': tk, 'turns_dir': str(tdir)})
		ext = SimpleNamespace(extract=lambda p, timeout=12.0, profile='semantic_compiler': {'latency_ms': 1, 'model': 'stub', 'platform': 'antigravity', 'raw_text': json.dumps({'deltas': [], 'package_sha256': next((ln.split(':', 1)[1].strip() for ln in p.splitlines() if ln.startswith('package_sha256:')), ''), 'presets': ['analytical'], 'schema_version': 1})})
		st_doc = {'conversation_id': cid, 'key': tk, 'native_start_step': 1, 'platform': 'antigravity', 'project_root': str(base), 'requests': [{'native_step': 1, 'text': 'do ꙮ.10.1'}], 'status': 'open'}
		st_p.write_text(json.dumps(st_doc), encoding='utf-8')
		pol_mut = DenialPolicyRefresher.recompile_for_pre_tool({'conversationId': cid, 'cwd': str(base), 'toolCall': {'args': {'Path': str(base / 'app.py')}, 'name': 'edit_file'}}, {'aspect_ids': ['gate.tdd'], 'reason': 'blocked'}, opts={'extractor': ext})
		self.assertTrue(None is not pol_mut and (not pol_mut.is_analytical()))
		st_p.write_text(json.dumps(st_doc), encoding='utf-8')
		pol_ok = DenialPolicyRefresher.recompile_for_pre_tool({'conversationId': cid, 'cwd': str(base), 'toolCall': {'args': {'Path': str(base / 'ꘖ/data/scratch/note.md')}, 'name': 'write_file'}}, {'aspect_ids': ['gate.tdd'], 'reason': 'blocked'}, opts={'extractor': ext})
		self.assertTrue(None is not pol_ok and pol_ok.is_analytical())
	# 2026-12-29
	# "Wire bounded DenialPolicyRefresher proxy into PreToolRegistry":
	# https://github.com/dmitry-ai/harness/issues/1285
	# @used-by :meth:`T152.t3()`
	# @used-by :meth:`T152.t6()`
	@staticmethod
	def _grant_extractor(aspect_id: str, calls: list[int]):
		# @used-by :meth:`T152._grant_extractor()`
		def _extract(prompt: str, timeout: float=12.0, profile: str='semantic_compiler') -> dict:
			calls.append(1)
			sha = next((ln.split(':', 1)[1].strip() for ln in prompt.splitlines() if ln.startswith('package_sha256:')), '')
			return {'latency_ms': 1, 'model': 'stub-model', 'platform': 'antigravity', 'raw_text': json.dumps({'deltas': [{'action': 'GRANT', 'aspect_id': aspect_id, 'lifetime': 'turn', 'native_step': 1, 'quote': 'do ꙮ.10.1', 'source_kind': 'user_input', 'surfaces': ['any']}], 'package_sha256': sha, 'presets': [], 'schema_version': 1})}
		return SimpleNamespace(extract=_extract)
if '__main__' == __name__:
	unittest.main()