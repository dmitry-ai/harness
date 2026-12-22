# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Honor explicit SCOPE-1 Markdown table permission across DOC-4 gates": https://github.com/dmitry-ai/harness/issues/831
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
import json
import tempfile
import unittest
_SAMPLE_TABLE_MD = '# 1. Report\n\nSummary line.\n\n| ColA | ColB |\n| --- | --- |\n| 1 | 2 |\n'
_SAMPLE_TABLE_WITH_SLOP = '# 1. Report\n\nThis is the first sentence. This is the second sentence on the same line.\n\n| ColA | ColB |\n| --- | --- |\n| 1 | 2 |\n'
class Scope1MarkdownTablePermissionTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_01_specification_grants_explicit_ru_and_en_permissions_and_rejects_negations_and_fences(self) -> None:
		from Df.Harness.Grounding.MarkdownTablePermissionSpecification import MarkdownTablePermissionSpecification
		spec = MarkdownTablePermissionSpecification
		self.assertTrue(spec.requests_allow_markdown_tables([{'text': 'Это — тот редкий случай, когда тебе разрешено использовать таблицу Markdown!'}]))
		self.assertTrue(spec.requests_allow_markdown_tables([{'text': 'Оформи данные в виде таблицы Markdown'}]))
		self.assertTrue(spec.requests_allow_markdown_tables([{'text': 'Please render the timesheet as a Markdown table.'}]))
		self.assertTrue(spec.requests_allow_markdown_tables([{'text': 'Markdown tables are allowed in this response.'}]))
		self.assertFalse(spec.requests_allow_markdown_tables([{'text': 'Составь детальный timesheet расхода квоты.'}]))
		self.assertFalse(spec.requests_allow_markdown_tables([]))
		self.assertFalse(spec.requests_allow_markdown_tables([{'text': 'Запрещено использовать таблицу Markdown.'}]))
		self.assertFalse(spec.requests_allow_markdown_tables([{'text': 'Не используй таблицы, напиши списком.'}]))
		self.assertFalse(spec.requests_allow_markdown_tables([{'text': 'Do not use Markdown tables here.'}]))
		self.assertFalse(spec.requests_allow_markdown_tables([{'text': "Don't allow Markdown tables"}]))
		self.assertFalse(spec.requests_allow_markdown_tables([{'text': 'Do not render a Markdown table'}]))
		self.assertFalse(spec.requests_allow_markdown_tables([{'text': 'Markdown tables are not permitted here.'}]))
		self.assertFalse(spec.requests_allow_markdown_tables([{'text': 'Не выводи в виде таблицы Markdown.'}]))
		self.assertFalse(spec.requests_allow_markdown_tables([{'text': '```text\nразрешено использовать таблицу Markdown\n```'}]))
		self.assertFalse(spec.requests_allow_markdown_tables([{'text': 'В коде написано `разрешено использовать таблицу Markdown`.'}]))
		self.assertFalse(spec.requests_allow_markdown_tables([{'text': 'Почини баг: у нас таблица Markdown ломается при парсинге.'}]))
		self.assertFalse(spec.requests_allow_markdown_tables([{'text': 'Покажи таблицу users в MySQL.'}]))
		self.assertFalse(spec.requests_allow_markdown_tables([{'text': 'В базе данных разрешено использовать таблицу users.'}]))
		self.assertFalse(spec.requests_allow_markdown_tables([{'text': 'Можно ли использовать таблицу Markdown?'}]))
		self.assertFalse(spec.requests_allow_markdown_tables([{'text': 'Можно использовать таблицу Markdown? Или лучше списком.'}]))
		self.assertFalse(spec.requests_allow_markdown_tables([{'text': 'Can I use a Markdown table?'}]))
		self.assertFalse(spec.requests_allow_markdown_tables([{'text': 'Should I use a Markdown table? Tell me.'}]))
		self.assertTrue(spec.requests_allow_markdown_tables([{'text': 'Правило DOC-4 запрещает таблицы, но в этот раз тебе разрешено использовать таблицу Markdown!'}]))
		self.assertTrue(spec.requests_allow_markdown_tables([{'text': 'DOC-4 forbids Markdown tables, but here you are allowed to use a Markdown table.'}]))
		self.assertTrue(spec.requests_allow_markdown_tables([{'text': 'Без лишней воды, оформи в виде таблицы Markdown.'}]))
		self.assertTrue(spec.requests_allow_markdown_tables([{'text': 'No fluff, please use a Markdown table.'}]))
		self.assertTrue(spec.requests_allow_markdown_tables([{'text': 'Тебе разрешено использовать таблицу Markdown!'}, {'text': 'Сам устраняй проблемы!'}]))
		self.assertFalse(spec.requests_allow_markdown_tables([{'text': 'Тебе разрешено использовать таблицу Markdown!'}, {'text': 'Нет, без таблиц, запрещено использовать таблицу Markdown.'}]))
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_02_doc4_scanners_and_grounding_validators_respect_scope1_permission_and_stay_fail_closed(self) -> None:
		from Df.Harness.Grounding.CliCommandAuditor import CliCommandAuditor
		from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
		from Df.Harness.lib.hook_markdown_ops import dfh_markdown_slop_issues
		self.assertTrue(any(('Markdown table' in m for m in dfh_markdown_slop_issues(_SAMPLE_TABLE_MD))))
		self.assertEqual([], dfh_markdown_slop_issues(_SAMPLE_TABLE_MD, allow_markdown_tables=True))
		slop_errs = dfh_markdown_slop_issues(_SAMPLE_TABLE_WITH_SLOP, allow_markdown_tables=True)
		self.assertTrue(any(('multiple sentences' in m for m in slop_errs)))
		self.assertFalse(any(('Markdown table' in m for m in slop_errs)))
		allow_req = [{'text': 'Тебе разрешено использовать таблицу Markdown!'}]
		neutral_req = [{'text': 'Сделай отчёт.'}]
		with tempfile.TemporaryDirectory() as td:
			self.assertTrue(any(('Markdown table' in m for m in CliCommandAuditor.response_turn_gate_issues(Path(td), _SAMPLE_TABLE_MD, requests=neutral_req))))
			self.assertEqual([], CliCommandAuditor.response_turn_gate_issues(Path(td), _SAMPLE_TABLE_MD, requests=allow_req))
		self.assertTrue(any(('Markdown table' in m for m in DfAnalysisValidator.analysis_gate_issues(_SAMPLE_TABLE_MD, requests=neutral_req))))
		self.assertEqual([], DfAnalysisValidator.analysis_gate_issues(_SAMPLE_TABLE_MD, requests=allow_req))
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_03_markdown_slop_gate_allows_tables_when_turn_state_or_transcript_grants_permission(self) -> None:
		from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			tdir = root / '\ua616' / 'data' / 'turns'
			sdir = root / '\ua616' / 'data' / 'scratch'
			tdir.mkdir(parents=True)
			sdir.mkdir(parents=True)
			tk = 'abc123def456'
			ans = sdir / f'answer-{tk}.md'
			(tdir / f'{tk}.json').write_text(json.dumps({'key': tk, 'requests': [{'text': 'Разрешено использовать таблицу Markdown!'}]}), encoding='utf-8')
			res_allow = MarkdownSlopGate({'toolCall': {'name': 'write_file', 'args': {'Path': str(ans), 'Content': _SAMPLE_TABLE_MD}}}).run()
			self.assertEqual('allow', res_allow['decision'])
			(tdir / f'{tk}.json').write_text(json.dumps({'key': tk, 'requests': [{'text': 'Обычный запрос.'}]}), encoding='utf-8')
			res_deny = MarkdownSlopGate({'toolCall': {'name': 'write_file', 'args': {'Path': str(ans), 'Content': _SAMPLE_TABLE_MD}}}).run()
			self.assertEqual('deny', res_deny['decision'])
			tr = root / 'transcript_full.jsonl'
			tr.write_text(json.dumps({'type': 'USER_INPUT', 'content': 'Use a Markdown table please'}) + '\n', encoding='utf-8')
			res_tr = MarkdownSlopGate({'transcriptPath': str(tr), 'toolCall': {'name': 'write_file', 'args': {'Path': str(sdir / 'other.md'), 'Content': _SAMPLE_TABLE_MD}}}).run()
			self.assertEqual('allow', res_tr['decision'])
			tr_multi = root / 'multi' / 'transcript.jsonl'
			tr_multi.parent.mkdir(parents=True)
			tr_multi.write_text(json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'Use a Markdown table'}) + '\n', encoding='utf-8')
			(tr_multi.parent / 'transcript_full.jsonl').write_text('\n'.join((json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'Use a Markdown table'}), json.dumps({'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': 'Done'}), json.dumps({'step_index': 2, 'type': 'USER_INPUT', 'content': 'Follow-up correction.'}))) + '\n', encoding='utf-8')
			self.assertEqual('allow', MarkdownSlopGate({'transcriptPath': str(tr_multi), 'toolCall': {'name': 'write_file', 'args': {'Path': str(sdir / 'turn2.md'), 'Content': _SAMPLE_TABLE_MD}}}).run()['decision'])
			(tr_multi.parent / 'transcript_full.jsonl').write_text('\n'.join((json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'Use a Markdown table'}), json.dumps({'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': 'Done'}), json.dumps({'step_index': 2, 'type': 'USER_INPUT', 'content': 'Now do not use Markdown tables.'}))) + '\n', encoding='utf-8')
			self.assertEqual('deny', MarkdownSlopGate({'transcriptPath': str(tr_multi), 'toolCall': {'name': 'write_file', 'args': {'Path': str(sdir / 'turn2.md'), 'Content': _SAMPLE_TABLE_MD}}}).run()['decision'])
			(tdir / f'{tk}.json').write_text(json.dumps({'key': tk, 'start_step': 2, 'requests': [{'text': 'Обычный запрос.'}]}), encoding='utf-8')
			(tr_multi.parent / 'transcript_full.jsonl').write_text('\n'.join((json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'Old turn'}), json.dumps({'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': 'Done'}), json.dumps({'step_index': 2, 'type': 'USER_INPUT', 'content': 'Обычный запрос.'}), json.dumps({'step_index': 3, 'type': 'USER_INPUT', 'content': 'Разрешено использовать таблицу Markdown!'}))) + '\n', encoding='utf-8')
			self.assertEqual('allow', MarkdownSlopGate({'transcript_path': str(tr_multi), 'toolCall': {'name': 'write_file', 'args': {'Path': str(ans), 'Content': _SAMPLE_TABLE_MD}}}).run()['decision'])
			(tdir / f'{tk}.json').write_text(json.dumps({'key': tk, 'conversation_id': 'CID-1', 'status': 'prepared', 'start_step': 0, 'requests': [{'text': 'Разрешено использовать таблицу Markdown!'}]}), encoding='utf-8')
			self.assertEqual('allow', MarkdownSlopGate({'conversationId': 'cid-1', 'cwd': str(root), 'toolCall': {'name': 'write_file', 'args': {'Path': str(root / 'report.md'), 'Content': _SAMPLE_TABLE_MD}}}).run()['decision'])
			self.assertEqual('deny', MarkdownSlopGate({'conversationId': 'cid-1', 'cwd': str(root), 'toolCall': {'name': 'write_file', 'args': {'Path': str(root / '\ua616' / 'KB' / 'note.md'), 'Content': _SAMPLE_TABLE_MD}}}).run()['decision'])
			self.assertEqual('deny', MarkdownSlopGate({'transcriptPath': str(tr_multi), 'toolCall': {'name': 'write_file', 'args': {'Path': str(root / 'rules' / '04.md'), 'Content': _SAMPLE_TABLE_MD}}}).run()['decision'])
			self.__assert_opencode_live_db_parity(root, sdir, ans)
	# @used-by :meth:`Scope1MarkdownTablePermissionTests.test_03_markdown_slop_gate_allows_tables_when_turn_state_or_transcript_grants_permission()`
	def __assert_opencode_live_db_parity(self, root: Path, sdir: Path, ans: Path) -> None:
		import sqlite3
		from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
		oc_db = root / 'opencode.db'
		conn = sqlite3.connect(str(oc_db))
		conn.execute('CREATE TABLE session_message (id TEXT, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, data TEXT)')
		conn.executemany('INSERT INTO session_message VALUES (?,?,?,?,?,?)', [('m1', 'ses_1', 'user', 1, 1, json.dumps({'text': 'Use a Markdown table.'})), ('m2', 'ses_1', 'idle', 2, 2, '{}'), ('m3', 'ses_1', 'user', 3, 3, json.dumps({'text': 'Neutral turn 2.'})), ('m0', 'ses_2', 'user', 1, 1, json.dumps({'text': 'Other chat.'}))])
		conn.commit()
		conn.close()
		self.assertEqual('allow', MarkdownSlopGate({'dbPath': str(oc_db), 'sessionId': 'ses_1', 'toolCall': {'name': 'write_file', 'args': {'Path': str(sdir / 'oc.md'), 'Content': _SAMPLE_TABLE_MD}}}).run()['decision'])
		self.assertEqual('deny', MarkdownSlopGate({'dbPath': str(oc_db), 'sessionId': 'ses_2', 'toolCall': {'name': 'write_file', 'args': {'Path': str(sdir / 'oc2.md'), 'Content': _SAMPLE_TABLE_MD}}}).run()['decision'])
		conn = sqlite3.connect(str(oc_db))
		conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?)', ('m4', 'ses_1', 'user', 4, 4, json.dumps({'text': 'Stop, do not use Markdown tables now.'})))
		conn.commit()
		conn.close()
		self.assertEqual('deny', MarkdownSlopGate({'dbPath': str(oc_db), 'sessionId': 'ses_1', 'toolCall': {'name': 'write_file', 'args': {'Path': str(ans), 'Content': _SAMPLE_TABLE_MD}}}).run()['decision'])
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_04_plan_deliverable_backfill_and_hook_transitive_budgets_remain_clean(self) -> None:
		from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
		from Df.Harness.Journal.ArtifactBackfillReconciler import ArtifactBackfillReconciler
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		self.assertTrue(any(('Markdown table' in m for m in PlanDeliverableSpecification.markdown_slop_issues(_SAMPLE_TABLE_MD))))
		self.assertEqual([], PlanDeliverableSpecification.markdown_slop_issues(_SAMPLE_TABLE_MD, allow_markdown_tables=True))
		failures: list[tuple[str, str]] = []
		runner = SimpleNamespace(blocked_report=False, embedded_artifacts=[{'artifact_id': 'art-1'}], raw_chat_response='# 1. Chat\n\nOk.\n', response='<!-- HARNESS-ARTIFACT-BEGIN {"artifact_id":"art-1"} -->\n' + _SAMPLE_TABLE_MD + '<!-- HARNESS-ARTIFACT-END -->\n', turn={'requests': [{'text': 'Разрешено использовать таблицу Markdown!'}]}, value={}, _fail_gate=lambda g, d: failures.append((g, d)))
		PlanDeliverableSpecification.check_runner(runner)
		self.assertEqual([], failures)
		with tempfile.TemporaryDirectory() as td:
			rec = ArtifactBackfillReconciler(td, dry_run=True)
			ctx_allow = {'conversation_id': 'cid-1', 'res_file': Path(td) / '1.md', 'state': {'requests': [{'text': 'Разрешено использовать таблицу Markdown!'}]}}
			errs_allow, _ = rec._ArtifactBackfillReconciler__audit_composite(_SAMPLE_TABLE_MD, ctx_allow)
			self.assertFalse(any(('Markdown table' in m for m in errs_allow)))
			ctx_deny = {'conversation_id': 'cid-1', 'res_file': Path(td) / '1.md', 'state': {'requests': [{'text': 'Обычный запрос.'}]}}
			errs_deny, _ = rec._ArtifactBackfillReconciler__audit_composite(_SAMPLE_TABLE_MD, ctx_deny)
			self.assertTrue(any(('Markdown table' in m for m in errs_deny)))
		repo_root = Path(__file__).resolve().parents[1]
		targets = ('scripts/Df/Harness/Grounding/MarkdownTablePermissionSpecification.py', 'scripts/Df/Harness/Hook/MarkdownSlopGate.py', 'scripts/Df/Harness/lib/hook_markdown_ops.py')
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(repo_root, targets))
	# 2026-12-22 "Preserve SCOPE-1 Markdown table permission across multi-turn follow-ups in the same conversation": https://github.com/dmitry-ai/harness/issues/832
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_05_multi_turn_conversation_permission_propagates_across_consumers_without_future_or_cross_chat_leak(self) -> None:
		from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
		from Df.Harness.Grounding.CliCommandAuditor import CliCommandAuditor
		from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
		from Df.Harness.Grounding.MarkdownTablePermissionSpecification import MarkdownTablePermissionSpecification
		from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
		from Df.Harness.Journal.ArtifactBackfillReconciler import ArtifactBackfillReconciler
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			tdir, sdir = (root / '\ua616' / 'data' / 'turns', root / '\ua616' / 'data' / 'scratch')
			tdir.mkdir(parents=True)
			sdir.mkdir(parents=True)
			(tdir / 'turn1.json').write_text(json.dumps({'key': 'turn1', 'conversation_id': 'cid-conv', 'native_start_step': 0, 'created_at': '2026-12-22T10:00:00Z', 'status': 'delivered', 'requests': [{'text': 'Разрешено использовать таблицу Markdown!'}]}), encoding='utf-8')
			turn2 = {'key': 'turn2', 'conversation_id': 'cid-conv', 'native_start_step': 98, 'created_at': '2026-12-22T10:15:00Z', 'status': 'open', 'requests': [{'text': 'Сам устраняй проблемы!'}]}
			(tdir / 'turn2.json').write_text(json.dumps(turn2), encoding='utf-8')
			neutral = turn2['requests']
			self.assertTrue(MarkdownTablePermissionSpecification.conversation_allows_markdown_tables(neutral, root=root, turn=turn2, turn_state=turn2))
			self.assertEqual('allow', MarkdownSlopGate({'conversationId': 'cid-conv', 'cwd': str(root), 'toolCall': {'name': 'write_file', 'args': {'Path': str(sdir / 'answer-turn2.md'), 'Content': _SAMPLE_TABLE_MD}}}).run()['decision'])
			self.assertEqual('deny', MarkdownSlopGate({'conversationId': 'cid-other', 'cwd': str(root), 'toolCall': {'name': 'write_file', 'args': {'Path': str(root / 'other.md'), 'Content': _SAMPLE_TABLE_MD}}}).run()['decision'])
			self.assertEqual([], CliCommandAuditor.response_turn_gate_issues(root, _SAMPLE_TABLE_MD, requests=neutral, turn=turn2, turn_state=turn2))
			self.assertEqual([], DfAnalysisValidator.analysis_gate_issues(_SAMPLE_TABLE_MD, requests=neutral, turn_context={'root': root, 'turn': turn2, 'turn_state': turn2}))
			failures: list[tuple[str, str]] = []
			runner = SimpleNamespace(root=root, native=None, value=turn2, blocked_report=False, embedded_artifacts=[{'artifact_id': 'art-1'}], raw_chat_response='# 1. Chat\n\nOk.\n', response='<!-- HARNESS-ARTIFACT-BEGIN {"artifact_id":"art-1"} -->\n' + _SAMPLE_TABLE_MD + '<!-- HARNESS-ARTIFACT-END -->\n', turn=turn2, _fail_gate=lambda g, d: failures.append((g, d)))
			PlanDeliverableSpecification.check_runner(runner)
			self.assertEqual([], failures)
			rec = ArtifactBackfillReconciler(root, dry_run=True)
			errs_allow, _ = rec._ArtifactBackfillReconciler__audit_composite(_SAMPLE_TABLE_MD, {'conversation_id': 'cid-conv', 'res_file': root / '2.md', 'state': turn2})
			self.assertFalse(any(('Markdown table' in m for m in errs_allow)))
			turn0 = {'key': 'turn0', 'conversation_id': 'cid-hist', 'native_start_step': 0, 'created_at': '2026-12-22T09:00:00Z', 'status': 'delivered', 'requests': [{'text': 'Обычный запрос.'}]}
			(tdir / 'turn0.json').write_text(json.dumps(turn0), encoding='utf-8')
			(tdir / 'turn9.json').write_text(json.dumps({'key': 'turn9', 'conversation_id': 'cid-hist', 'native_start_step': 20, 'created_at': '2026-12-22T09:30:00Z', 'status': 'delivered', 'requests': [{'text': 'Разрешено использовать таблицу Markdown!'}]}), encoding='utf-8')
			errs_hist, _ = rec._ArtifactBackfillReconciler__audit_composite(_SAMPLE_TABLE_MD, {'conversation_id': 'cid-hist', 'res_file': root / '1.md', 'state': turn0})
			self.assertTrue(any(('Markdown table' in m for m in errs_hist)))
			turn3_rev = {'key': 'turn3', 'conversation_id': 'cid-conv', 'native_start_step': 150, 'created_at': '2026-12-22T10:30:00Z', 'status': 'open', 'requests': [{'text': 'Теперь без таблиц Markdown.'}]}
			self.assertFalse(MarkdownTablePermissionSpecification.conversation_allows_markdown_tables(turn3_rev['requests'], root=root, turn=turn3_rev, turn_state=turn3_rev))
			self.__assert_opencode_codex_prepared_and_legacy_backfill(root, tdir, rec)
	# @used-by :meth:`Scope1MarkdownTablePermissionTests.test_05_multi_turn_conversation_permission_propagates_across_consumers_without_future_or_cross_chat_leak()`
	def __assert_opencode_codex_prepared_and_legacy_backfill(self, root: Path, tdir: Path, rec) -> None:
		import sqlite3
		from Df.Harness.Grounding.MarkdownTablePermissionSpecification import MarkdownTablePermissionSpecification as Spec
		oc_dir = root / 'oc_data'
		oc_dir.mkdir(parents=True)
		oc_db = oc_dir / 'opencode.db'
		conn = sqlite3.connect(str(oc_db))
		conn.execute('CREATE TABLE session_message (id TEXT, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, data TEXT)')
		conn.executemany('INSERT INTO session_message VALUES (?,?,?,?,?,?)', [('m1', 'ses_oc', 'user', 1, 1, json.dumps({'text': 'Use a Markdown table.'})), ('m2', 'ses_oc', 'idle', 2, 2, '{}'), ('m3', 'ses_oc', 'user', 3, 3, json.dumps({'text': 'Fix formatting.'}))])
		conn.commit()
		conn.close()
		self.assertTrue(Spec.conversation_allows_markdown_tables([{'text': 'Fix formatting.'}], root=root, turn={'conversation_id': 'ses_oc', 'start_step': 3}, native={'conversation_id': 'ses_oc', 'source_file': str(oc_db), 'native_backend': str(oc_dir)}))
		self.assertTrue(Spec.conversation_allows_markdown_tables([{'text': 'Fix formatting.'}], root=root, turn={'conversation_id': 'ses_oc', 'start_step': 3}, turn_state={'conversation_id': 'ses_oc', 'native_backend': str(oc_dir), 'status': 'open'}))
		cdx_native = {'conversation_id': 'cdx-1', 'platform': 'codex', 'turns': [{'start_step': 0, 'requests': [{'native_step': 0, 'text': 'Use a Markdown table.'}]}, {'start_step': 10, 'requests': [{'native_step': 10, 'text': 'Follow up.'}]}]}
		self.assertTrue(Spec.conversation_allows_markdown_tables([{'native_step': 10, 'text': 'Follow up.'}], root=root, turn={'conversation_id': 'cdx-1', 'start_step': 10}, native=cdx_native))
		t_prep = {'key': 'tprep', 'conversation_id': 'cid-prep', 'native_start_step': 0, 'created_at': '2026-12-22T08:00:00Z', 'status': 'prepared', 'requests': [{'native_step': 0, 'text': 'Обычный запрос.'}]}
		(tdir / 'tprep.json').write_text(json.dumps(t_prep), encoding='utf-8')
		(tdir / 'tprep2.json').write_text(json.dumps({'key': 'tprep2', 'conversation_id': 'cid-prep', 'native_start_step': 20, 'created_at': '2026-12-22T08:10:00Z', 'status': 'open', 'requests': [{'native_step': 20, 'text': 'Разрешено использовать таблицу Markdown!'}]}), encoding='utf-8')
		self.assertFalse(Spec.conversation_allows_markdown_tables(t_prep['requests'], root=root, turn=t_prep, turn_state=t_prep))
		(tdir / 'tord1.json').write_text(json.dumps({'key': 'tord1', 'conversation_id': 'cid-ord', 'native_start_step': 0, 'created_at': '2026-12-22T08:00:00Z', 'status': 'open', 'requests': [{'native_step': 0, 'text': 'Use a Markdown table.'}]}), encoding='utf-8')
		(tdir / 'tord2.json').write_text(json.dumps({'key': 'tord2', 'conversation_id': 'cid-ord', 'native_start_step': 20, 'created_at': '2026-12-22T08:10:00Z', 'status': 'open', 'requests': [{'native_step': 20, 'text': 'Do not use Markdown tables.'}]}), encoding='utf-8')
		self.assertFalse(Spec.conversation_allows_markdown_tables([{'native_step': 0, 'text': 'Use a Markdown table.'}], root=root, turn={'key': 'tord1', 'conversation_id': 'cid-ord', 'native_start_step': 0, 'status': 'open'}, turn_state={'key': 'tord1', 'conversation_id': 'cid-ord', 'native_start_step': 0, 'status': 'open'}))
		tr_leg = root / 'legacy' / 'transcript_full.jsonl'
		tr_leg.parent.mkdir(parents=True)
		tr_leg.write_text('\n'.join((json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'Разрешено использовать таблицу Markdown!'}), json.dumps({'step_index': 5, 'type': 'USER_INPUT', 'content': 'Исправь.'}))) + '\n', encoding='utf-8')
		errs_leg, _ = rec._ArtifactBackfillReconciler__audit_composite(_SAMPLE_TABLE_MD, {'conversation_id': 'cid-leg', 'platform': 'antigravity', 'transcript_path': tr_leg, 'start_step': 5, 'res_file': root / 'leg.md', 'state': None})
		self.assertFalse(any(('Markdown table' in m for m in errs_leg)))
if '__main__' == __name__:
	unittest.main()
