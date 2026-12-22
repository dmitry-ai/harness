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
# @used-by :meth:`TablePermissionO1LazyConsumersTests.test_01_rules_server_gate_table_free_md_opens_transcript_zero_times()`
# @used-by :meth:`TablePermissionO1LazyConsumersTests.test_02_rules_server_gate_tabled_md_uses_ou_span_reads_and_single_doc4_scan()`
def _build_large_transcript(root: Path, *, target_bytes: int=2_500_000) -> Path:
	tx = root / 'transcript_full.jsonl'
	blob = ('tool output ballast ' + ('x' * 110) + '\n') * 128
	lines = [
		json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'Разрешено использовать таблицу Markdown!'}) + '\n',
		json.dumps({'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'read_file', 'args': {'Path': 'a.py'}}]}) + '\n',
	]
	total = sum((len(x.encode('utf-8')) for x in lines))
	step = 2
	while total < target_bytes:
		p_ln = json.dumps({'step_index': step, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'read_file', 'args': {'Path': f'f_{step}.py'}}]}) + '\n'
		g_ln = json.dumps({'step_index': step + 1, 'type': 'GENERIC', 'content': blob}) + '\n'
		lines.extend((p_ln, g_ln))
		total += len(p_ln.encode('utf-8')) + len(g_ln.encode('utf-8'))
		step += 2
	lines.append(json.dumps({'step_index': step, 'type': 'USER_INPUT', 'content': 'Продолжай.'}) + '\n')
	tx.write_text(''.join(lines), encoding='utf-8')
	return tx
# @used-by :meth:`TablePermissionO1LazyConsumersTests.test_01_rules_server_gate_table_free_md_opens_transcript_zero_times()`
# @used-by :meth:`TablePermissionO1LazyConsumersTests.test_02_rules_server_gate_tabled_md_uses_ou_span_reads_and_single_doc4_scan()`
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
class TablePermissionO1LazyConsumersTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_rules_server_gate_table_free_md_opens_transcript_zero_times(self) -> None:
		from Df.Harness.Hook.RulesServerGate import RulesServerGate
		from Df.Harness.lib.hook_trace_cache import dfh_clear_in_process_trace_cache
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '\ua616/data/turns').mkdir(parents=True)
			(root / '\ua616/data/scratch').mkdir(parents=True)
			tx = _build_large_transcript(root, target_bytes=200_000)
			dfh_clear_in_process_trace_cache()
			pay = {'cwd': str(root), 'transcriptPath': str(tx), 'toolCall': {'name': 'write_file', 'args': {'Path': str(root / '\ua616/data/scratch/answer-canary.md'), 'Content': _SAMPLE_PLAIN_MD}}}
			opens, dec = _count_path_opens(tx, lambda: RulesServerGate(pay).run())
			self.assertEqual('allow', dec['decision'], dec)
			self.assertEqual(0, opens)
	# @used-by :mod:`unittest`
	def test_02_rules_server_gate_tabled_md_uses_ou_span_reads_and_single_doc4_scan(self) -> None:
		from Df.Harness.Hook.RulesServerGate import RulesServerGate
		from Df.Harness.Hook.TraceEventCache import TraceEventCache
		from Df.Harness.lib import hook_runtime_ops
		from Df.Harness.lib.hook_trace_cache import dfh_clear_in_process_trace_cache
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '\ua616/data/turns').mkdir(parents=True)
			(root / '\ua616/data/scratch').mkdir(parents=True)
			tx = _build_large_transcript(root, target_bytes=2_500_000)
			self.assertGreater(len(TraceEventCache(tx, cwd=root).run()), 100)
			dfh_clear_in_process_trace_cache()
			pay = {'cwd': str(root), 'transcriptPath': str(tx), 'toolCall': {'name': 'write_file', 'args': {'Path': str(root / '\ua616/data/scratch/answer-table.md'), 'Content': _SAMPLE_TABLE_MD}}}
			orig_loads = json.loads
			loads_cnt = [0]
			# @used-by :meth:`TablePermissionO1LazyConsumersTests.test_02_rules_server_gate_tabled_md_uses_ou_span_reads_and_single_doc4_scan()`
			def _spy_loads(raw, *a, **kw):
				loads_cnt[0] += 1
				return orig_loads(raw, *a, **kw)
			orig_scan = hook_runtime_ops.dfh_scan_doc4_sentence_issues
			scan_cnt = [0]
			# @used-by :meth:`TablePermissionO1LazyConsumersTests.test_02_rules_server_gate_tabled_md_uses_ou_span_reads_and_single_doc4_scan()`
			def _spy_scan(*a, **kw):
				scan_cnt[0] += 1
				return orig_scan(*a, **kw)
			with patch('json.loads', side_effect=_spy_loads), patch.object(hook_runtime_ops, 'dfh_scan_doc4_sentence_issues', side_effect=_spy_scan):
				opens, dec = _count_path_opens(tx, lambda: RulesServerGate(pay).run())
			self.assertEqual('allow', dec['decision'], dec)
			self.assertLessEqual(opens, 2)
			self.assertLessEqual(loads_cnt[0], 10)
			self.assertEqual(1, scan_cnt[0])
	# @used-by :mod:`unittest`
	def test_03_all_five_completion_and_grounding_consumers_skip_transcript_on_table_free_text(self) -> None:
		from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
		from Df.Harness.Grounding.CliCommandAuditor import CliCommandAuditor
		from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
		from Df.Harness.Grounding.MarkdownTablePermissionSpecification import MarkdownTablePermissionSpecification
		from Df.Harness.Journal.ArtifactBackfillReconciler import ArtifactBackfillReconciler
		from agent_tools import completion
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '\ua616/data/turns').mkdir(parents=True)
			(root / '\ua66e').mkdir(parents=True)
			tx = root / 'transcript_full.jsonl'
			tx.write_text(json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'Обычный запрос.'}) + '\n', encoding='utf-8')
			cid = '22222222-2222-4222-8222-222222222222'
			turn = {'turn_id': f'ag-{cid}-0', 'start_step': 0, 'requests': [{'id': f'{cid}-0', 'text': 'Обычный запрос.'}], 'owned': True, 'completed': False, 'aborted': False, 'touched_files': [], 'issue_actions': [], 'exec5_violations': [], 'http_fetch_violations': [], 'issue_first_events': [], 'tdd_events': [], 'compaction': {}, 'delegation': {}}
			native = {'platform': 'antigravity', 'conversation_id': cid, 'native_backend': str(root), 'source_file': str(tx), 'primary': True, 'turns': [turn], 'active_turn_id': turn['turn_id']}
			with patch.object(MarkdownTablePermissionSpecification, 'conversation_allows_markdown_tables', side_effect=AssertionError('must not be called on table-free text')):
				self.assertEqual([], CliCommandAuditor.response_turn_gate_issues(root, _SAMPLE_PLAIN_MD, requests=turn['requests'], turn=turn, native=native))
				self.assertEqual([], DfAnalysisValidator.analysis_gate_issues(_SAMPLE_PLAIN_MD, requests=turn['requests'], turn_context={'root': root, 'turn': turn, 'native': native}))
				failures: list[tuple[str, str]] = []
				runner = SimpleNamespace(root=root, native=native, value={}, blocked_report=False, embedded_artifacts=[{'artifact_id': 'art-1'}], raw_chat_response=_SAMPLE_PLAIN_MD, response='<!-- HARNESS-ARTIFACT-BEGIN {"artifact_id":"art-1"} -->\n' + _SAMPLE_PLAIN_MD + '<!-- HARNESS-ARTIFACT-END -->\n', turn=turn, _fail_gate=lambda g, d: failures.append((g, d)))
				PlanDeliverableSpecification.check_runner(runner)
				self.assertEqual([], failures)
				rec = ArtifactBackfillReconciler(root, dry_run=True)
				rec._ArtifactBackfillReconciler__audit_composite(_SAMPLE_PLAIN_MD, {'conversation_id': cid, 'platform': 'antigravity', 'transcript_path': tx, 'start_step': 0, 'res_file': root / '1.md', 'state': turn})
				with patch.object(completion, '_native', return_value=native):
					chk = completion.check_answer(root, _SAMPLE_PLAIN_MD, conversation=cid, platform='antigravity')
				self.assertTrue(chk['checks']['doc4'], chk)
	# @used-by :mod:`unittest`
	def test_04_hot_hook_transitive_budgets_remain_clean(self) -> None:
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		targets = ('scripts/Df/Harness/Grounding/MarkdownTablePermissionSpecification.py', 'scripts/Df/Harness/Hook/MarkdownSlopGate.py', 'scripts/Df/Harness/lib/hook_markdown_ops.py')
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, targets))
if '__main__' == __name__:
	unittest.main()
