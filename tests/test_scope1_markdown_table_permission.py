# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Honor explicit SCOPE-1 Markdown table permission across DOC-4 gates": https://github.com/dmitry-ai/harness/issues/831
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
import importlib.util
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_SAMPLE_TABLE_MD = '# 1. Report\n\nSummary line.  \n\n| ColA | ColB |\n| --- | --- |\n| 1 | 2 |\n'
_SAMPLE_TABLE_WITH_SLOP = '# 1. Report\n\nThis is the first sentence. This is the second sentence on the same line.\n\n| ColA | ColB |\n| --- | --- |\n| 1 | 2 |\n'
_GRANT_CHAT = {'effective': {'grants': {'doc4.markdown_table': ['chat_reply']}, 'restrictions': {}}, 'policy_sha256': 'sha-chat', 'schema_version': 1}
_GRANT_BOTH = {'effective': {'grants': {'doc4.markdown_table': ['chat_reply', 'markdown_file']}, 'restrictions': {}}, 'policy_sha256': 'sha-both', 'schema_version': 1}
_EMPTY_POL = {'effective': {'grants': {}, 'restrictions': {}}, 'policy_sha256': 'sha-empty', 'schema_version': 1}
# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
# @used-by :mod:`unittest`
class Scope1MarkdownTablePermissionTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_legacy_regex_table_permission_module_is_retired(self) -> None:
		self.assertFalse((SCRIPTS / 'Df/Harness/Grounding/MarkdownTablePermissionSpecification.py').exists())
		self.assertIsNone(importlib.util.find_spec('Df.Harness.Grounding.MarkdownTablePermissionSpecification'))
	# @used-by :mod:`unittest`
	def test_02_doc4_scanners_and_grounding_validators_use_turn_aspect_policy_not_regex_prose(self) -> None:
		from Df.Harness.Grounding.CliCommandAuditor import CliCommandAuditor
		from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
		from Df.Harness.lib.hook_markdown_ops import dfh_markdown_slop_issues
		self.assertTrue(any(('Markdown table' in m for m in dfh_markdown_slop_issues(_SAMPLE_TABLE_MD))))
		self.assertEqual([], dfh_markdown_slop_issues(_SAMPLE_TABLE_MD, allow_markdown_tables=True))
		slop_errs = dfh_markdown_slop_issues(_SAMPLE_TABLE_WITH_SLOP, allow_markdown_tables=True)
		self.assertTrue(any(('multiple sentences' in m for m in slop_errs)))
		self.assertFalse(any(('Markdown table' in m for m in slop_errs)))
		prose_req = [{'text': 'Тебе разрешено использовать таблицу Markdown!'}]
		with tempfile.TemporaryDirectory() as td:
			self.assertTrue(any(('Markdown table' in m for m in CliCommandAuditor.response_turn_gate_issues(Path(td), _SAMPLE_TABLE_MD, requests=prose_req))))
			self.assertEqual([], CliCommandAuditor.response_turn_gate_issues(Path(td), _SAMPLE_TABLE_MD, requests=prose_req, turn_state={'aspect_policy': _GRANT_CHAT}))
		self.assertTrue(any(('Markdown table' in m for m in DfAnalysisValidator.analysis_gate_issues(_SAMPLE_TABLE_MD, requests=prose_req))))
		self.assertEqual([], DfAnalysisValidator.analysis_gate_issues(_SAMPLE_TABLE_MD, requests=prose_req, turn_context={'turn_state': {'aspect_policy': _GRANT_CHAT}}))
	# @used-by :mod:`unittest`
	def test_03_markdown_slop_gate_uses_compiled_aspect_policy_and_enforces_rule_file_hard_ban(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
		from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir, sdir = (root / '\ua616/data/turns', root / '\ua616/data/scratch')
			tdir.mkdir(parents=True)
			sdir.mkdir(parents=True)
			tk = 'abc123def456'
			ans = sdir / f'answer-{tk}.md'
			(tdir / f'{tk}.json').write_text(json.dumps({'aspect_policy': _GRANT_CHAT, 'conversation_id': 'cid-1', 'key': tk, 'status': 'open'}), encoding='utf-8')
			self.assertEqual('allow', MarkdownSlopGate({'toolCall': {'args': {'Content': _SAMPLE_TABLE_MD, 'Path': str(ans)}, 'name': 'write_file'}}).run()['decision'])
			(tdir / f'{tk}.json').write_text(json.dumps({'aspect_policy': _EMPTY_POL, 'conversation_id': 'cid-1', 'key': tk, 'requests': [{'text': 'Разрешено использовать таблицу Markdown!'}], 'status': 'open'}), encoding='utf-8')
			self.assertEqual('deny', MarkdownSlopGate({'toolCall': {'args': {'Content': _SAMPLE_TABLE_MD, 'Path': str(ans)}, 'name': 'write_file'}}).run()['decision'])
			cid = '11111111-1111-1111-1111-111111111111'
			(tdir / 'tk-p.json').write_text(json.dumps({'conversation_id': cid, 'key': 'tk-p', 'status': 'open'}), encoding='utf-8')
			ActiveTurnPointer.write(tdir, cid, {'canon_root': str(root), 'conversation_id': cid, 'native_start_step': 0, 'role': 'primary', 'turn_key': 'tk-p', 'turns_dir': str(tdir)})
			TurnPolicyRepository.write_policy(tdir, 'tk-p', _GRANT_BOTH, conversation_id=cid)
			self.assertEqual('allow', MarkdownSlopGate({'conversationId': cid, 'cwd': str(root), 'toolCall': {'args': {'Content': _SAMPLE_TABLE_MD, 'Path': str(root / 'report.md')}, 'name': 'write_file'}}).run()['decision'])
			self.assertEqual('deny', MarkdownSlopGate({'conversationId': cid, 'cwd': str(root), 'toolCall': {'args': {'Content': _SAMPLE_TABLE_MD, 'Path': str(root / '\ua616/KB/note.md')}, 'name': 'write_file'}}).run()['decision'])
			self.assertEqual('deny', MarkdownSlopGate({'conversationId': cid, 'cwd': str(root), 'toolCall': {'args': {'Content': _SAMPLE_TABLE_MD, 'Path': str(root / 'rules/04.md')}, 'name': 'write_file'}}).run()['decision'])
	# @used-by :mod:`unittest`
	def test_04_plan_deliverable_backfill_and_hook_transitive_budgets_use_aspect_policy(self) -> None:
		from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
		from Df.Harness.Journal.ArtifactBackfillReconciler import ArtifactBackfillReconciler
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		self.assertTrue(any(('Markdown table' in m for m in PlanDeliverableSpecification.markdown_slop_issues(_SAMPLE_TABLE_MD))))
		self.assertEqual([], PlanDeliverableSpecification.markdown_slop_issues(_SAMPLE_TABLE_MD, allow_markdown_tables=True))
		failures: list[tuple[str, str]] = []
		runner = SimpleNamespace(_fail_gate=lambda g, d: failures.append((g, d)), blocked_report=False, embedded_artifacts=[{'artifact_id': 'art-1'}], raw_chat_response='# 1. Chat\n\nOk.  \n', response='<!-- HARNESS-ARTIFACT-BEGIN {"artifact_id":"art-1"} -->\n' + _SAMPLE_TABLE_MD + '<!-- HARNESS-ARTIFACT-END -->\n', turn={'requests': [{'text': 'Neutral'}]}, value={'aspect_policy': _GRANT_CHAT})
		PlanDeliverableSpecification.check_runner(runner)
		self.assertEqual([], failures)
		with tempfile.TemporaryDirectory() as td:
			rec = ArtifactBackfillReconciler(td, dry_run=True)
			errs_allow, _ = rec._ArtifactBackfillReconciler__audit_composite(_SAMPLE_TABLE_MD, {'conversation_id': 'cid-1', 'res_file': Path(td) / '1.md', 'state': {'aspect_policy': _GRANT_CHAT, 'requests': []}})
			self.assertFalse(any(('Markdown table' in m for m in errs_allow)))
			errs_deny, _ = rec._ArtifactBackfillReconciler__audit_composite(_SAMPLE_TABLE_MD, {'conversation_id': 'cid-1', 'res_file': Path(td) / '1.md', 'state': {'aspect_policy': _EMPTY_POL, 'requests': [{'text': 'Разрешено использовать таблицу Markdown!'}]}})
			self.assertTrue(any(('Markdown table' in m for m in errs_deny)))
		targets = ('scripts/Df/Harness/Aspect/StageAdapter.py', 'scripts/Df/Harness/Hook/MarkdownSlopGate.py', 'scripts/Df/Harness/lib/hook_markdown_ops.py')
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, targets))
	# @used-by :mod:`unittest`
	def test_05_multi_turn_aspect_policy_propagates_across_all_six_consumers_without_cross_chat_leak(self) -> None:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
		from Df.Harness.Grounding.CliCommandAuditor import CliCommandAuditor
		from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
		from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
		from Df.Harness.Journal.ArtifactBackfillReconciler import ArtifactBackfillReconciler
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir, sdir = (root / '\ua616/data/turns', root / '\ua616/data/scratch')
			tdir.mkdir(parents=True)
			sdir.mkdir(parents=True)
			turn2 = {'aspect_policy': _GRANT_BOTH, 'conversation_id': 'cid-conv', 'key': 'turn2', 'native_start_step': 98, 'requests': [{'text': 'Continue'}], 'status': 'open'}
			(tdir / 'turn2.json').write_text(json.dumps(turn2), encoding='utf-8')
			self.assertTrue(StageAdapter.allows_aspect_for_turn('doc4.markdown_table', 'chat_reply', root=root, turn_state=turn2))
			self.assertEqual('allow', MarkdownSlopGate({'conversationId': 'cid-conv', 'cwd': str(root), 'toolCall': {'args': {'Content': _SAMPLE_TABLE_MD, 'Path': str(sdir / 'answer-turn2.md')}, 'name': 'write_file'}}).run()['decision'])
			self.assertEqual('deny', MarkdownSlopGate({'conversationId': 'cid-other', 'cwd': str(root), 'toolCall': {'args': {'Content': _SAMPLE_TABLE_MD, 'Path': str(root / 'other.md')}, 'name': 'write_file'}}).run()['decision'])
			self.assertEqual([], CliCommandAuditor.response_turn_gate_issues(root, _SAMPLE_TABLE_MD, requests=turn2['requests'], turn=turn2, turn_state=turn2))
			self.assertEqual([], DfAnalysisValidator.analysis_gate_issues(_SAMPLE_TABLE_MD, requests=turn2['requests'], turn_context={'root': root, 'turn': turn2, 'turn_state': turn2}))
			failures: list[tuple[str, str]] = []
			runner = SimpleNamespace(_fail_gate=lambda g, d: failures.append((g, d)), blocked_report=False, embedded_artifacts=[{'artifact_id': 'art-1'}], native=None, raw_chat_response='# 1. Chat\n\nOk.  \n', response='<!-- HARNESS-ARTIFACT-BEGIN {"artifact_id":"art-1"} -->\n' + _SAMPLE_TABLE_MD + '<!-- HARNESS-ARTIFACT-END -->\n', root=root, turn=turn2, value=turn2)
			PlanDeliverableSpecification.check_runner(runner)
			self.assertEqual([], failures)
			rec = ArtifactBackfillReconciler(root, dry_run=True)
			errs_allow, _ = rec._ArtifactBackfillReconciler__audit_composite(_SAMPLE_TABLE_MD, {'conversation_id': 'cid-conv', 'res_file': root / '2.md', 'state': turn2})
			self.assertFalse(any(('Markdown table' in m for m in errs_allow)))
			turn3_rev = {'aspect_policy': _EMPTY_POL, 'conversation_id': 'cid-conv', 'key': 'turn3', 'native_start_step': 150, 'requests': [{'text': 'Revoked'}], 'status': 'open'}
			self.assertFalse(StageAdapter.allows_aspect_for_turn('doc4.markdown_table', 'chat_reply', root=root, turn_state=turn3_rev))
	# @used-by :mod:`unittest`
	def test_06_r1_fixes_scratch_ownership_stale_pointer_historical_isolation_and_custom_overlay(self) -> None:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
		from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository
		from unittest.mock import patch
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			tdir, sdir = (root / '\ua616/data/turns', root / '\ua616/data/scratch')
			tdir.mkdir(parents=True)
			sdir.mkdir(parents=True)
			(tdir / 'tk-a.json').write_text(json.dumps({'aspect_policy': _GRANT_CHAT, 'conversation_id': 'cid-a', 'key': 'tk-a', 'status': 'open'}), encoding='utf-8')
			ans_a = sdir / 'answer-tk-a.md'
			self.assertEqual('deny', MarkdownSlopGate({'conversationId': 'cid-b', 'cwd': str(root), 'toolCall': {'args': {'Content': _SAMPLE_TABLE_MD, 'Path': str(ans_a)}, 'name': 'write_file'}}).run()['decision'])
			ActiveTurnPointer.write(tdir, 'cid-a', {'canon_root': str(root), 'conversation_id': 'cid-a', 'role': 'child', 'turn_key': 'tk-a', 'turns_dir': str(tdir)})
			self.assertEqual('deny', MarkdownSlopGate({'conversationId': 'cid-a', 'cwd': str(root), 'toolCall': {'args': {'Content': _SAMPLE_TABLE_MD, 'Path': str(ans_a)}, 'name': 'write_file'}}).run()['decision'])
			cid_live = '44444444-4444-4444-8444-444444444444'
			(tdir / 'tk-deliv.json').write_text(json.dumps({'aspect_policy': _GRANT_BOTH, 'conversation_id': cid_live, 'key': 'tk-deliv', 'status': 'delivered'}), encoding='utf-8')
			ActiveTurnPointer.write(tdir, cid_live, {'canon_root': str(root), 'conversation_id': cid_live, 'role': 'primary', 'turn_key': 'tk-deliv', 'turns_dir': str(tdir)})
			self.assertEqual('deny', MarkdownSlopGate({'conversationId': cid_live, 'cwd': str(root), 'toolCall': {'args': {'Content': _SAMPLE_TABLE_MD, 'Path': str(root / 'r.md')}, 'name': 'write_file'}}).run()['decision'])
			(tdir / 'tk-open.json').write_text(json.dumps({'conversation_id': cid_live, 'key': 'tk-open', 'status': 'open'}), encoding='utf-8')
			ActiveTurnPointer.write(tdir, cid_live, {'canon_root': str(root), 'conversation_id': cid_live, 'role': 'primary', 'turn_key': 'tk-open', 'turns_dir': str(tdir)})
			TurnPolicyRepository.write_policy(tdir, 'tk-open', _GRANT_BOTH, conversation_id=cid_live)
			self.assertFalse(StageAdapter.allows_aspect_for_turn('doc4.markdown_table', 'chat_reply', root=root, conversation_id=cid_live))
			launcher = Path(td).resolve() / 'launcher'
			(launcher / '\ua616/data/turns').mkdir(parents=True)
			ActiveTurnPointer.write(launcher / '\ua616/data/turns', cid_live, {'canon_root': str(launcher), 'conversation_id': cid_live, 'handoff_target_root': str(root), 'role': 'primary', 'turn_key': 'tk-deliv', 'turns_dir': str(launcher / '\ua616/data/turns')})
			ActiveTurnPointer.clear_if_turn_key(tdir, cid_live, 'tk-open')
			self.assertEqual('deny', MarkdownSlopGate({'conversationId': cid_live, 'cwd': str(launcher), 'toolCall': {'args': {'Content': _SAMPLE_TABLE_MD, 'Path': str(root / 'r2.md')}, 'name': 'write_file'}}).run()['decision'])
			custom_root = Path(td).resolve() / 'custom-ov'
			c_turns = custom_root / 'custom_meta/turns'
			c_turns.mkdir(parents=True)
			(custom_root / '\ua616').mkdir(parents=True)
			(custom_root / '\ua616/paths.json').write_text(json.dumps({'paths': {'turns_dir': 'custom_meta/turns'}}), encoding='utf-8')
			(c_turns / 'tk-ov.json').write_text(json.dumps({'conversation_id': cid_live, 'key': 'tk-ov', 'status': 'open'}), encoding='utf-8')
			ActiveTurnPointer.write(c_turns, cid_live, {'canon_root': str(custom_root), 'conversation_id': cid_live, 'role': 'primary', 'turn_key': 'tk-ov', 'turns_dir': str(c_turns)})
			TurnPolicyRepository.write_policy(c_turns, 'tk-ov', _GRANT_BOTH, conversation_id=cid_live)
			self.assertEqual('allow', MarkdownSlopGate({'conversationId': cid_live, 'cwd': str(custom_root), 'toolCall': {'args': {'Content': _SAMPLE_TABLE_MD, 'Path': str(custom_root / 'ov.md')}, 'name': 'write_file'}}).run()['decision'])
			# 2026-12-23 "Route MarkdownSlopGate through GateEngine and shared DOC-4 scan context": https://github.com/dmitry-ai/harness/issues/858
			with patch.object(StageAdapter, 'resolve_policy', side_effect=AssertionError('must not resolve disk policy on stateless markdown')):
				self.assertEqual('allow', MarkdownSlopGate({'toolCall': {'args': {'Content': '# 1. Plain\n\nOne sentence.  \n', 'Path': str(root / 'plain.md')}, 'name': 'write_file'}}).run()['decision'])
if '__main__' == __name__:
	unittest.main()
