# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Use O(U) indexed TraceEventCache and lazy table-permission checks across DOC-4 consumers":
# https://github.com/dmitry-ai/harness/issues/839
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import builtins
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_SAMPLE_TABLE_MD = '# 1. Report\n\nSummary line.  \n\n| ColA | ColB |\n| --- | --- |\n| 1 | 2 |\n'
_SAMPLE_PLAIN_MD = '# 1. Report\n\nSummary line.  \n'
_GRANT_CHAT = {'effective': {'grants': {'doc4.markdown_table': ['chat_reply']}, 'restrictions': {}}, 'policy_sha256': 'sha-o1', 'schema_version': 1}
# @used-by :meth:`TablePermissionO1LazyConsumersTests.test_01_rules_server_gate_table_free_md_opens_transcript_zero_times()`
# @used-by :meth:`TablePermissionO1LazyConsumersTests.test_02_rules_server_gate_tabled_md_reads_o1_policy_with_zero_transcript_opens()`
def _build_large_transcript(root: Path, *, target_bytes: int=200_000) -> Path:
	tx = root / 'transcript_full.jsonl'
	blob = ('tool output ballast ' + ('x' * 110) + '\n') * 64
	lines = [json.dumps({'content': 'Разрешено использовать таблицу Markdown!', 'step_index': 0, 'type': 'USER_INPUT'}) + '\n']
	total = len(lines[0].encode('utf-8'))
	step = 1
	while total < target_bytes:
		g_ln = json.dumps({'content': blob, 'step_index': step, 'type': 'GENERIC'}) + '\n'
		lines.append(g_ln)
		total += len(g_ln.encode('utf-8'))
		step += 1
	tx.write_text(''.join(lines), encoding='utf-8')
	return tx
# @used-by :meth:`TablePermissionO1LazyConsumersTests.test_01_rules_server_gate_table_free_md_opens_transcript_zero_times()`
# @used-by :meth:`TablePermissionO1LazyConsumersTests.test_02_rules_server_gate_tabled_md_reads_o1_policy_with_zero_transcript_opens()`
def _count_path_opens(target: Path, fn) -> tuple[int, object]:
	orig_open = builtins.open
	norm_target = str(target.resolve()).casefold()
	opens = [0]
	# @used-by :func:`_count_path_opens()`
	def _wrapped(file, *a, **kw):
		if isinstance(file, (str, Path)):
			try:
				if str(Path(file).resolve()).casefold() == norm_target:
					opens[0] += 1
			except OSError:
				pass
		return orig_open(file, *a, **kw)
	with patch('builtins.open', side_effect=_wrapped), patch('io.open', side_effect=_wrapped):
		res = fn()
	return (opens[0], res)
# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
# @used-by :mod:`unittest`
class TablePermissionO1LazyConsumersTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_rules_server_gate_table_free_md_opens_transcript_zero_times(self) -> None:
		from Df.Harness.Hook.RulesServerGate import RulesServerGate
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '\ua616/data/turns').mkdir(parents=True)
			(root / '\ua616/data/scratch').mkdir(parents=True)
			tx = _build_large_transcript(root, target_bytes=200_000)
			pay = {'cwd': str(root), 'toolCall': {'args': {'Content': _SAMPLE_PLAIN_MD, 'Path': str(root / '\ua616/data/scratch/answer-canary.md')}, 'name': 'write_file'}, 'transcriptPath': str(tx)}
			opens, dec = _count_path_opens(tx, lambda: RulesServerGate(pay).run())
			self.assertEqual('allow', dec['decision'], dec)
			self.assertEqual(0, opens)
	# @used-by :mod:`unittest`
	def test_02_rules_server_gate_tabled_md_reads_o1_policy_with_zero_transcript_opens(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Hook.RulesServerGate import RulesServerGate
		from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository
		from Df.Harness.lib import hook_runtime_ops
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			turns = root / '\ua616/data/turns'
			(root / '\ua616/data/scratch').mkdir(parents=True)
			turns.mkdir(parents=True)
			cid, tk = ('33333333-3333-4333-8333-333333333333', 'tablekey1')
			(turns / f'{tk}.json').write_text(json.dumps({'conversation_id': cid, 'key': tk, 'status': 'open'}), encoding='utf-8')
			ActiveTurnPointer.write(turns, cid, {'canon_root': str(root), 'conversation_id': cid, 'native_start_step': 0, 'role': 'primary', 'turn_key': tk, 'turns_dir': str(turns)})
			TurnPolicyRepository.write_policy(turns, tk, _GRANT_CHAT, conversation_id=cid)
			tx = _build_large_transcript(root, target_bytes=200_000)
			pay = {'conversationId': cid, 'cwd': str(root), 'toolCall': {'args': {'Content': _SAMPLE_TABLE_MD, 'Path': str(root / f'\ua616/data/scratch/answer-{tk}.md')}, 'name': 'write_file'}, 'transcriptPath': str(tx)}
			orig_scan = hook_runtime_ops.dfh_scan_doc4_sentence_issues
			scan_cnt = [0]
			# @used-by :meth:`TablePermissionO1LazyConsumersTests.test_02_rules_server_gate_tabled_md_reads_o1_policy_with_zero_transcript_opens()`
			def _spy_scan(*a, **kw):
				scan_cnt[0] += 1
				return orig_scan(*a, **kw)
			with patch.object(hook_runtime_ops, 'dfh_scan_doc4_sentence_issues', side_effect=_spy_scan):
				opens, dec = _count_path_opens(tx, lambda: RulesServerGate(pay).run())
			self.assertEqual('allow', dec['decision'], dec)
			self.assertEqual(0, opens)
			self.assertEqual(1, scan_cnt[0])
	# @used-by :mod:`unittest`
	def test_03_all_five_completion_and_grounding_consumers_skip_policy_lookup_on_table_free_text(self) -> None:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
		from Df.Harness.Grounding.CliCommandAuditor import CliCommandAuditor
		from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
		from Df.Harness.Journal.ArtifactBackfillReconciler import ArtifactBackfillReconciler
		from agent_tools import completion
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '\ua616/data/turns').mkdir(parents=True)
			(root / '\ua66e').mkdir(parents=True)
			tx = root / 'transcript_full.jsonl'
			tx.write_text(json.dumps({'content': 'Обычный запрос.', 'step_index': 0, 'type': 'USER_INPUT'}) + '\n', encoding='utf-8')
			cid = '22222222-2222-4222-8222-222222222222'
			turn = {'aborted': False, 'compaction': {}, 'completed': False, 'delegation': {}, 'exec5_violations': [], 'http_fetch_violations': [], 'issue_actions': [], 'issue_first_events': [], 'owned': True, 'requests': [{'id': f'{cid}-0', 'text': 'Обычный запрос.'}], 'start_step': 0, 'tdd_events': [], 'touched_files': [], 'turn_id': f'ag-{cid}-0'}
			native = {'active_turn_id': turn['turn_id'], 'conversation_id': cid, 'native_backend': str(root), 'platform': 'antigravity', 'primary': True, 'source_file': str(tx), 'turns': [turn]}
			with patch.object(StageAdapter, 'allows_aspect_for_turn', side_effect=AssertionError('must not be called on table-free text')):
				self.assertEqual([], CliCommandAuditor.response_turn_gate_issues(root, _SAMPLE_PLAIN_MD, requests=turn['requests'], turn=turn, native=native))
				self.assertEqual([], DfAnalysisValidator.analysis_gate_issues(_SAMPLE_PLAIN_MD, requests=turn['requests'], turn_context={'native': native, 'root': root, 'turn': turn}))
				failures: list[tuple[str, str]] = []
				runner = SimpleNamespace(_fail_gate=lambda g, d: failures.append((g, d)), blocked_report=False, embedded_artifacts=[{'artifact_id': 'art-1'}], native=native, raw_chat_response=_SAMPLE_PLAIN_MD, response='<!-- HARNESS-ARTIFACT-BEGIN {"artifact_id":"art-1"} -->\n' + _SAMPLE_PLAIN_MD + '<!-- HARNESS-ARTIFACT-END -->\n', root=root, turn=turn, value={})
				PlanDeliverableSpecification.check_runner(runner)
				self.assertEqual([], failures)
				rec = ArtifactBackfillReconciler(root, dry_run=True)
				rec._ArtifactBackfillReconciler__audit_composite(_SAMPLE_PLAIN_MD, {'conversation_id': cid, 'platform': 'antigravity', 'res_file': root / '1.md', 'start_step': 0, 'state': turn, 'transcript_path': tx})
				with patch.object(completion, '_native', return_value=native):
					chk = completion.check_answer(root, _SAMPLE_PLAIN_MD, conversation=cid, platform='antigravity')
				self.assertTrue(chk['checks']['doc4'], chk)
	# @used-by :mod:`unittest`
	def test_04_hot_hook_transitive_budgets_remain_clean(self) -> None:
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		targets = ('scripts/Df/Harness/Aspect/StageAdapter.py', 'scripts/Df/Harness/Hook/MarkdownSlopGate.py', 'scripts/Df/Harness/lib/hook_markdown_ops.py')
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, targets))
if '__main__' == __name__:
	unittest.main()
