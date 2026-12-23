# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Route MarkdownSlopGate through GateEngine and shared DOC-4 scan context":
# https://github.com/dmitry-ai/harness/issues/858
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_CID = '44444444-4444-4444-8444-444444444444'
_MULTI_SENT_MD = '# 1. Draft\n\nFirst sentence here. Second sentence here.  \n'
_RUNON_MD = '# 1. Draft\n\nFirst line without break.\nSecond line continuing.\n'
_TABLE_MD = '# 1. Draft\n\nSummary line.  \n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n'
# @used-by :meth:`MarkdownSlopGateEngineTests.test_02_markdown_slop_gate_enforces_per_aspect_surface_waivers_via_gate_engine()`
# @used-by :meth:`MarkdownSlopGateEngineTests.test_05_r1_fixes_transcript_path_session_id_link6_regex_and_doc4_ratchet_parity()`
def _seed_turn_policy(root: Path, tk: str, grants: dict[str, list[str]]) -> Path:
	from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
	from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository
	turns = root / '\ua616/data/turns'
	(root / '\ua616/data/scratch').mkdir(parents=True, exist_ok=True)
	turns.mkdir(parents=True, exist_ok=True)
	(turns / f'{tk}.json').write_text(json.dumps({'conversation_id': _CID, 'key': tk, 'status': 'open'}), encoding='utf-8')
	ActiveTurnPointer.write(turns, _CID, {'canon_root': str(root), 'conversation_id': _CID, 'native_start_step': 0, 'role': 'primary', 'turn_key': tk, 'turns_dir': str(turns)})
	TurnPolicyRepository.write_policy(turns, tk, {'effective': {'grants': grants, 'restrictions': {}}, 'policy_sha256': f'sha-{tk}', 'schema_version': 1}, conversation_id=_CID)
	return root / f'\ua616/data/scratch/answer-{tk}.md'
# @used-by :mod:`unittest`
class MarkdownSlopGateEngineTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_aspect_catalog_sub_registry_and_stage_context_memoized_doc4_scan(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.Checks.Doc4HardBreakCheck import Doc4HardBreakCheck
		from Df.Harness.Aspect.Checks.Doc4SingleSentenceCheck import Doc4SingleSentenceCheck
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.lib import hook_runtime_ops
		sub = AspectCatalog.sub_registry(AspectCatalog.MARKDOWN_ASPECT_IDS)
		self.assertEqual(AspectCatalog.MARKDOWN_ASPECT_IDS, frozenset((s.id for s in sub.all_specs())))
		self.assertIsNone(sub.get('file3.turn_state_perimeter'))
		self.assertIs(sub, AspectCatalog.sub_registry(AspectCatalog.MARKDOWN_ASPECT_IDS))
		orig_scan = hook_runtime_ops.dfh_scan_doc4_sentence_issues
		calls: list[dict] = []
		# @used-by :meth:`MarkdownSlopGateEngineTests.test_01_aspect_catalog_sub_registry_and_stage_context_memoized_doc4_scan()`
		def _spy(text: str, **kw):
			calls.append(dict(kw))
			return orig_scan(text, **kw)
		text = 'First sentence here. Second sentence here.\nNext line without break.\n'
		_, ctx = StageAdapter.for_answer_prepare(text, surface='chat_reply')
		with patch.object(hook_runtime_ops, 'dfh_scan_doc4_sentence_issues', side_effect=_spy):
			s_viols = Doc4SingleSentenceCheck().evaluate(ctx)
			h_viols = Doc4HardBreakCheck().evaluate(ctx)
		self.assertEqual(1, len(calls))
		self.assertEqual(1, len(s_viols))
		self.assertEqual(1, len(h_viols))
	# @used-by :mod:`unittest`
	def test_02_markdown_slop_gate_enforces_per_aspect_surface_waivers_via_gate_engine(self) -> None:
		from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'docs').mkdir(parents=True)
			(root / 'docs/source.md').write_text('Revenue was 100 USD.\n', encoding='utf-8')
			ans = _seed_turn_policy(root, 'tk3a1', {'doc4.markdown_table': ['chat_reply'], 'doc4.single_sentence': ['markdown_file'], 'verify1.local_numbers': ['markdown_file']})
			doc = root / 'docs/guide.md'
			self.assertEqual('allow', MarkdownSlopGate({'conversationId': _CID, 'cwd': str(root), 'toolCall': {'args': {'Content': _MULTI_SENT_MD, 'Path': str(doc)}, 'name': 'write_file'}}).run()['decision'])
			self.assertEqual('deny', MarkdownSlopGate({'conversationId': _CID, 'cwd': str(root), 'toolCall': {'args': {'Content': _RUNON_MD, 'Path': str(doc)}, 'name': 'write_file'}}).run()['decision'])
			self.assertEqual('deny', MarkdownSlopGate({'conversationId': _CID, 'cwd': str(root), 'toolCall': {'args': {'Content': _TABLE_MD, 'Path': str(doc)}, 'name': 'write_file'}}).run()['decision'])
			self.assertEqual('allow', MarkdownSlopGate({'conversationId': _CID, 'cwd': str(root), 'toolCall': {'args': {'Content': 'Revenue hit 987654 USD.  \n', 'Path': str(doc)}, 'name': 'write_file'}}).run()['decision'])
			self.assertEqual('allow', MarkdownSlopGate({'conversationId': _CID, 'cwd': str(root), 'toolCall': {'args': {'Content': _TABLE_MD, 'Path': str(ans)}, 'name': 'write_file'}}).run()['decision'])
			self.assertEqual('deny', MarkdownSlopGate({'conversationId': _CID, 'cwd': str(root), 'toolCall': {'args': {'Content': _MULTI_SENT_MD, 'Path': str(ans)}, 'name': 'write_file'}}).run()['decision'])
			self.assertEqual('deny', MarkdownSlopGate({'conversationId': _CID, 'cwd': str(root), 'toolCall': {'args': {'Content': _TABLE_MD, 'Path': str(root / 'rules/04.md')}, 'name': 'write_file'}}).run()['decision'])
	# @used-by :mod:`unittest`
	def test_03_scratch_drafts_skip_root_scan_and_stateless_payloads_skip_policy_disk_io(self) -> None:
		from Df.Harness.Aspect.Checks.Link6RepoBlobCheck import Link6RepoBlobCheck
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
		from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository
		from Df.Harness.lib import hook_markdown_ops
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			scr = root / '\ua616/data/scratch/answer-deadbeef.md'
			plain = root / 'plain.md'
			_, ctx_s = StageAdapter.for_pre_tool({'toolCall': {'args': {'Content': 'Clean sentence.  \n', 'Path': str(scr)}, 'name': 'write_file'}})
			with patch.object(hook_markdown_ops, 'dfh_infer_project_root', side_effect=AssertionError('must not scan root on scratch')):
				self.assertEqual((), Link6RepoBlobCheck().evaluate(ctx_s))
				self.assertEqual('allow', MarkdownSlopGate({'toolCall': {'args': {'Content': 'Clean sentence.  \n', 'Path': str(scr)}, 'name': 'write_file'}}).run()['decision'])
			with patch.object(TurnPolicyRepository, 'read_policy', side_effect=AssertionError('stateless must not read policy')), patch.object(ActiveTurnPointer, 'read', side_effect=AssertionError('stateless must not read pointer')):
				self.assertEqual('allow', MarkdownSlopGate({'toolCall': {'args': {'Content': '# 1. Plain\n\nOne sentence.  \n', 'Path': str(plain)}, 'name': 'write_file'}}).run()['decision'])
			(root / '\ua616/data/turns').mkdir(parents=True, exist_ok=True)
			with patch.object(StageAdapter, '_StageAdapter__resolve_policy_inputs', side_effect=AssertionError('missing turn json must short-circuit before HookWorkspaceLocator')):
				self.assertEqual('allow', MarkdownSlopGate({'toolCall': {'args': {'Content': '4879 x 3589 = 17510731.  \n', 'Path': str(scr)}, 'name': 'write_file'}}).run()['decision'])
	# @used-by :mod:`unittest`
	def test_04_hot_hook_budgets_remain_clean_for_stage3a1_targets(self) -> None:
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		targets = (
			'scripts/Df/Harness/Aspect/AspectCatalog.py',
			'scripts/Df/Harness/Aspect/Checks/Doc4HardBreakCheck.py',
			'scripts/Df/Harness/Aspect/Checks/Doc4SingleSentenceCheck.py',
			'scripts/Df/Harness/Aspect/Checks/Link6RepoBlobCheck.py',
			'scripts/Df/Harness/Aspect/StageAdapter.py',
			'scripts/Df/Harness/Aspect/StageContext.py',
			'scripts/Df/Harness/Aspect/ViolationRatchet.py',
			'scripts/Df/Harness/Hook/MarkdownSlopGate.py',
		)
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, targets))
	# @used-by :mod:`unittest`
	def test_05_r1_fixes_transcript_path_session_id_link6_regex_and_doc4_ratchet_parity(self) -> None:
		from Df.Harness.Aspect.Checks.Link6RepoBlobCheck import Link6RepoBlobCheck
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			_seed_turn_policy(root, 'tkr1', {'doc4.markdown_table': ['markdown_file']})
			doc = root / 'guide.md'
			tx_p = root / f'brain/{_CID}/.system_generated/logs/transcript.jsonl'
			self.assertEqual('allow', MarkdownSlopGate({'cwd': str(root), 'toolCall': {'args': {'Content': _TABLE_MD, 'Path': str(doc)}, 'name': 'write_file'}, 'transcriptPath': str(tx_p)}).run()['decision'])
			self.assertEqual('allow', MarkdownSlopGate({'cwd': str(root), 'session_id': _CID, 'toolCall': {'args': {'Content': _TABLE_MD, 'Path': str(doc)}, 'name': 'write_file'}}).run()['decision'])
			legacy = 'Old line without break.\nSecond old line.\n\n| ColA | ColB |\n| --- | --- |\n| 1 | 2 |\n'
			doc.write_text(legacy, encoding='utf-8')
			self.assertEqual('allow', MarkdownSlopGate({'toolCall': {'args': {'Content': legacy.replace('| ColA | ColB |', '| ColX | ColY |'), 'Path': str(doc)}, 'name': 'write_file'}}).run()['decision'])
			prepended = 'Brand new runon line.\nContinues fresh.\n\n' + legacy
			dec_pre = MarkdownSlopGate({'toolCall': {'args': {'Content': prepended, 'Path': str(doc)}, 'name': 'write_file'}}).run()
			self.assertEqual('deny', dec_pre['decision'])
			self.assertIn('Brand new runon line.', dec_pre['reason'])
			bad_link = f'See [readme](file:///{WT_ROOT.as_posix()}/README.md).  \n'
			_, ctx1 = StageAdapter.for_answer_prepare(bad_link, surface='chat_reply', extra={'project_root': WT_ROOT})
			_, ctx2 = StageAdapter.for_answer_prepare('Intro.  \n\n' + bad_link, surface='chat_reply', extra={'project_root': WT_ROOT})
			v1, v2 = (Link6RepoBlobCheck().evaluate(ctx1), Link6RepoBlobCheck().evaluate(ctx2))
			self.assertEqual(v1[0].fingerprint, v2[0].fingerprint)
if '__main__' == __name__:
	unittest.main()