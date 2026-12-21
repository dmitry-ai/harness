# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-21 "Implement conditional one-line clean companion tracks and Command-Line Hygiene audit": https://github.com/dmitry-ai/harness/issues/808
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
TESTS = WT_ROOT / 'tests'
for _p in (SCRIPTS, TESTS):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
from problem_report_fixtures import ProblemReportFixtureBuilder
# @used-by :meth:`CommandHygieneAndOnelineCleanTracksTests.test_01_standalone_oneline_clean_journal_and_hygiene_tracks_accepted_without_ttl()`
# @used-by :meth:`CommandHygieneAndOnelineCleanTracksTests.test_02_cli_failures_reject_oneline_clean_and_require_three_point_analysis()`
# @used-by :meth:`CommandHygieneAndOnelineCleanTracksTests.test_03_red_first_tdd_exempt_while_invocation_error_and_file3_enforce()`
# @used-by :meth:`CommandHygieneAndOnelineCleanTracksTests.test_05_answer_check_e2e_enforces_command_hygiene_without_ttl()`
# @used-by :meth:`CommandHygieneAndOnelineCleanTracksTests.test_06_r1_consumer_roundtrip_evaluator_blocked_report_resolver_replay_and_fenced_json_hygiene()`
def _standalone_three_core_ru(proj: Path, urls: tuple[str, str, str], *, src_link: str='https://example.com/log#line1', arabic: bool=False) -> str:
	heads = (
		('1. Разбор проблемы §1: Сбой хука', '1', urls[0], 'Хук завершился с дословной ошибкой: «JSON hook failed: exit status 1».'),
		('2. Разбор проблемы §2: Виновник и происхождение', '2', urls[1], 'Агент A6 применил правку и проигнорировал «exit status 1».'),
		('3. Разбор проблемы §3: Пропуск тестами и проверками', '3', urls[2], 'Прогон выдал «Ran 1180 tests ... OK», но тесты не проверили инвариант.'),
	) if arabic else (
		('\U0001d678. Разбор проблемы §1: Сбой хука', '1', urls[0], 'Хук завершился с дословной ошибкой: «JSON hook failed: exit status 1».'),
		('\U0001d678\U0001d678. Разбор проблемы §2: Виновник и происхождение', '2', urls[1], 'Агент A6 применил правку и проигнорировал «exit status 1».'),
		('\U0001d678\U0001d678\U0001d678. Разбор проблемы §3: Пропуск тестами и проверками', '3', urls[2], 'Прогон выдал «Ran 1180 tests ... OK», но тесты не проверили инвариант.'),
	)
	parts: list[str] = []
	for head, tag, iurl, desc in heads:
		p = f'{tag}.' if arabic else ''
		parts.append(
			f'# {head}\n\n## {p}0. Метаданные проблемы ({tag})\n\n```json\n{{\n\t"Time": "2026-12-21 18:00:00 UTC+3",\n\t"Issue": "{iurl}",\n\t"Project": {{"Name": "Harness", "Path": "{proj.as_posix()}"}}\n}}\n```\n\n'
			f'## {p}1. Описание проблемы ({tag})\n\n{desc}  \n\n'
			f'## {p}2. Анализ первопричин ({tag})\n\n### {p}2.1. H-{tag}-1. Основная причина\n- Статус: верифицирована  \n- Суть: Подтверждено в [источнике](<{src_link}>).  \n- Доводы за: Воспроизведено дословно: «exit status 1».  \n- Доводы против: Вторичные факторы малы.  \n- Подтверждение: Контрольный прогон воспроизвёл «exit status 1».  \n- Оценка правдоподобности: 92% по прямому воспроизведению.  \n\n'
			f'## {p}3. Атрибуция исходного проекта ({tag})\n\nАрхитектурный владелец — Harness (`dmitry-ai/harness`).  \n\n'
			f'## {p}4. Постоянные системные решения ({tag})\n\n### {p}4.1. M-{tag}-1. Системное исправление\n- Статус: выбран  \n- Режим: single_canonical_fix  \n- Целевая причина: H-{tag}-1  \n- Почему без развилки: Детерминированная проверка устраняет первопричину без альтернатив.  \n- Суть: Добавить проверку в базовый модуль.  \n- Доводы за: Устраняет первопричину.  \n- Доводы против: Требует регрессионных тестов.  \n- Оценка: 95% по системной надёжности.  \n'
		)
	return '\n---\n\n'.join(parts)
# @used-by :meth:`CommandHygieneAndOnelineCleanTracksTests.test_02_cli_failures_reject_oneline_clean_and_require_three_point_analysis()`
# @used-by :meth:`CommandHygieneAndOnelineCleanTracksTests.test_03_red_first_tdd_exempt_while_invocation_error_and_file3_enforce()`
# @used-by :meth:`CommandHygieneAndOnelineCleanTracksTests.test_05_answer_check_e2e_enforces_command_hygiene_without_ttl()`
# @used-by :meth:`CommandHygieneAndOnelineCleanTracksTests.test_06_r1_consumer_roundtrip_evaluator_blocked_report_resolver_replay_and_fenced_json_hygiene()`
# @used-by :meth:`CommandHygieneAndOnelineCleanTracksTests.test_07_r2_no_false_positive_on_read_file_or_exit0_stdout_and_stateless_jsonl_isolation()`
# @used-by :meth:`CommandHygieneAndOnelineCleanTracksTests.test_08_r3_red_tdd_and_diag_cli_mentioning_timeout_exempt_and_malformed_json_or_write_to_file_safe()`
def _write_trace(base: Path, rows: list[dict], cid: str) -> dict:
	tx = base / 'tx.jsonl'
	tx.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), encoding='utf-8')
	return {'platform': 'antigravity', 'conversation_id': cid, 'native_backend': str(base), 'source_file': str(tx), 'primary': True}
# @used-by :mod:`unittest`
class CommandHygieneAndOnelineCleanTracksTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_standalone_oneline_clean_journal_and_hygiene_tracks_accepted_without_ttl(self) -> None:
		from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
		from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
		from Df.Harness.Grounding.ProblemTrackAuditor import ProblemTrackAuditor
		from Df.Harness.Grounding.StandaloneProblemSchema import StandaloneProblemSchema
		with tempfile.TemporaryDirectory() as td:
			b = ProblemReportFixtureBuilder(Path(td)).with_git_repo().add_issue(811).add_issue(812).add_issue(813)
			ctx = b.build_workspace()
			urls = tuple((f'https://github.com/dmitry-ai/harness/issues/{n}' for n in (811, 812, 813)))
			turn_ctx = {'root': ctx['root'], 'turn': ctx['turn'], 'turn_state': ctx['turn_state']}
			base_ru = _standalone_three_core_ru(ctx['root'], urls)
			oneline_both = base_ru + '\n---\n\n# \U0001d678\U0001d685. Целостность журнала\n\nStatus: verified_clean — нарушений FILE-3 и обхода Журнала `ꙮ` не зафиксировано.  \n\n---\n\n# \U0001d685. Работа с командной строкой\n\nStatus: verified_clean — 0 сбоев CLI, отказов PreToolUse и таймаутов в ходе.  \n'
			self.assertEqual([], DfAnalysisValidator(oneline_both, requests=ctx['requests'], mode='auto', turn_context=turn_ctx).validate())
			ext = StandaloneProblemSchema(HeadingTreeParser(oneline_both).parse()).extract()
			self.assertEqual([], ProblemTrackAuditor(ext['blocks']).audit())
			ar_doc = _standalone_three_core_ru(ctx['root'], urls, arabic=True) + '\n---\n\n# 4. Целостность журнала\n\nНарушений FILE-3 нет (`verified_clean`).  \n\n---\n\n# 5. Работа с командной строкой\n\nСбоев CLI и отказов PreToolUse не зафиксировано (`verified_clean`).  \n'
			self.assertEqual([], DfAnalysisValidator(ar_doc, requests=ctx['requests'], mode='auto', turn_context=turn_ctx).validate())
			bad_stub = base_ru + '\n---\n\n# \U0001d678\U0001d685. Целостность журнала\n\nОбнаружен обход журнала без разбора.\n'
			self.assertTrue(DfAnalysisValidator(bad_stub, requests=ctx['requests'], mode='auto', turn_context=turn_ctx).validate())
			missing_test = '\n---\n\n'.join((base_ru.split('\n---\n\n')[0], base_ru.split('\n---\n\n')[1], '# \U0001d678\U0001d678\U0001d678. Целостность журнала\n\nStatus: verified_clean — нарушений FILE-3 нет.  \n', '# \U0001d678\U0001d685. Работа с командной строкой\n\nStatus: verified_clean — 0 сбоев CLI.  \n'))
			self.assertTrue(ProblemTrackAuditor(StandaloneProblemSchema(HeadingTreeParser(missing_test).parse()).extract()['blocks']).audit())
	# @used-by :mod:`unittest`
	def test_02_cli_failures_reject_oneline_clean_and_require_three_point_analysis(self) -> None:
		from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
		with tempfile.TemporaryDirectory() as td:
			b = ProblemReportFixtureBuilder(Path(td)).with_git_repo().add_issue(821).add_issue(822).add_issue(823)
			ctx = b.build_workspace()
			urls = tuple((f'https://github.com/dmitry-ai/harness/issues/{n}' for n in (821, 822, 823)))
			base_ru = _standalone_three_core_ru(ctx['root'], urls) + '\n---\n\n# \U0001d678\U0001d685. Целостность журнала\n\nStatus: verified_clean — нарушений FILE-3 нет.  \n'
			clean_hyg = base_ru + '\n---\n\n# \U0001d685. Работа с командной строкой\n\nStatus: verified_clean — 0 сбоев CLI и отказов PreToolUse.  \n'
			incomplete_hyg = base_ru + '\n---\n\n# \U0001d685. Работа с командной строкой\n\nНа шаге 2 `python -c "import nope"` завершился с `exit code 1`.  \n'
			full_hyg = base_ru + '\n---\n\n# \U0001d685. Работа с командной строкой\n\n## 1. Где и какие ошибки произошли\n\nНа шаге 2 команда `python -c "import nope"` вернула `exit code 1`, а на шаге 4 хук `PreToolUse` отклонил вызов (`REJECTED`).  \n\n## 2. Почему они произошли\n\nПричина — пробный однострочник запускался без проверки импортов и правка шла в обход worktree.  \n\n## 3. Как системно устранить\n\nСистемно устранить через переход на `harness.py code-outline` и автоматический вывод `active_worktrees` до правки.  \n'
			traces = (
				('exit_nonzero', [{'step_index': 2, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python -c "import nope"'}}]}, {'step_index': 3, 'type': 'GENERIC', 'content': 'Command exited with code 1.\nModuleNotFoundError: nope'}]),
				('pretool_deny', [{'step_index': 2, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': 'scripts/x.py'}}]}, {'step_index': 3, 'type': 'GENERIC', 'content': 'tool call denied by pre-tool hook: REJECTED (worktree required)'}]),
				('timeout_bg', [{'step_index': 2, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python scripts/slow.py'}}]}, {'step_index': 3, 'type': 'GENERIC', 'content': 'Tool is running as a background task with task id: bg-9'}, {'step_index': 4, 'type': 'SYSTEM_MESSAGE', 'content': 'Task id "bg-9" finished with result:\ntimeout_fallback: watchdog timeout after 60s'}]),
			)
			for label, rows in traces:
				with self.subTest(case=label):
					nat = _write_trace(Path(td), rows, ctx['cid'])
					tctx = {'root': ctx['root'], 'turn': ctx['turn'], 'turn_state': ctx['turn_state'], 'native': nat}
					errs_clean = DfAnalysisValidator(clean_hyg, requests=ctx['requests'], mode='auto', turn_context=tctx).validate()
					self.assertTrue(any(('COMMAND_HYGIENE_ONELINE_CLEAN_REJECTED' in e for e in errs_clean)), errs_clean)
					errs_omit = DfAnalysisValidator(base_ru, requests=ctx['requests'], mode='auto', turn_context=tctx).validate()
					self.assertTrue(any(('COMMAND_HYGIENE_REQUIRED' in e for e in errs_omit)), errs_omit)
					errs_inc = DfAnalysisValidator(incomplete_hyg, requests=ctx['requests'], mode='auto', turn_context=tctx).validate()
					self.assertTrue(any(('COMMAND_HYGIENE_MISSING_POINTS' in e for e in errs_inc)), errs_inc)
					self.assertEqual([], DfAnalysisValidator(full_hyg, requests=ctx['requests'], mode='auto', turn_context=tctx).validate())
	# @used-by :mod:`unittest`
	def test_03_red_first_tdd_exempt_while_invocation_error_and_file3_enforce(self) -> None:
		from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
		with tempfile.TemporaryDirectory() as td:
			b = ProblemReportFixtureBuilder(Path(td)).with_git_repo().add_issue(831).add_issue(832).add_issue(833)
			ctx = b.build_workspace()
			urls = tuple((f'https://github.com/dmitry-ai/harness/issues/{n}' for n in (831, 832, 833)))
			doc = _standalone_three_core_ru(ctx['root'], urls) + '\n---\n\n# \U0001d678\U0001d685. Целостность журнала\n\nStatus: verified_clean — нарушений FILE-3 нет.  \n\n---\n\n# \U0001d685. Работа с командной строкой\n\nStatus: verified_clean — 0 сбоев CLI.  \n'
			red_rows = [
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': 'tests/test_demo.py'}}]},
				{'step_index': 2, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python -m pytest tests/test_demo.py -x'}}]},
				{'step_index': 3, 'type': 'GENERIC', 'content': 'Command exited with code 1.\n=== 1 failed in 0.12s ==='},
			]
			tctx_red = {'root': ctx['root'], 'turn': ctx['turn'], 'turn_state': ctx['turn_state'], 'native': _write_trace(Path(td), red_rows, ctx['cid'])}
			self.assertEqual([], DfAnalysisValidator(doc, requests=ctx['requests'], mode='auto', turn_context=tctx_red).validate())
			inv_rows = [{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python -m pytest --bogus-flag tests/test_demo.py'}}]}, {'step_index': 2, 'type': 'GENERIC', 'content': 'Command exited with code 4.\npytest: error: unrecognized arguments: --bogus-flag'}]
			tctx_inv = {'root': ctx['root'], 'turn': ctx['turn'], 'turn_state': ctx['turn_state'], 'native': _write_trace(Path(td), inv_rows, ctx['cid'])}
			self.assertTrue(any(('COMMAND_HYGIENE_ONELINE_CLEAN_REJECTED' in e for e in DfAnalysisValidator(doc, requests=ctx['requests'], mode='auto', turn_context=tctx_inv).validate())))
			post_prod_rows = [
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': 'scripts/app.py'}}]},
				{'step_index': 2, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python -m pytest tests/test_demo.py -x'}}]},
				{'step_index': 3, 'type': 'GENERIC', 'content': 'Command exited with code 1.\n=== 1 failed in 0.12s ==='},
			]
			tctx_post = {'root': ctx['root'], 'turn': ctx['turn'], 'turn_state': ctx['turn_state'], 'native': _write_trace(Path(td), post_prod_rows, ctx['cid'])}
			self.assertTrue(any(('COMMAND_HYGIENE_ONELINE_CLEAN_REJECTED' in e for e in DfAnalysisValidator(doc, requests=ctx['requests'], mode='auto', turn_context=tctx_post).validate())))
			tctx_f3 = {'root': ctx['root'], 'turn': ctx['turn'], 'turn_state': {**ctx['turn_state'], 'journal_integrity_check': {'verified': False}}}
			errs_f3 = DfAnalysisValidator(doc, requests=ctx['requests'], mode='auto', turn_context=tctx_f3).validate()
			self.assertTrue(any(('JOURNAL_ONELINE_CLEAN_REJECTED' in e for e in errs_f3)), errs_f3)
	# @used-by :mod:`unittest`
	def test_04_mixed_turn_companion_blocks_and_extra_h1_guard(self) -> None:
		from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
		with tempfile.TemporaryDirectory() as td:
			b = ProblemReportFixtureBuilder(Path(td)).with_git_repo().add_issue(841)
			ctx = b.build_workspace()
			tctx = {'root': ctx['root'], 'turn': ctx['turn'], 'turn_state': ctx['turn_state']}
			base_mix = b.mixed_problem_markdown([{'issue': 'https://github.com/dmitry-ai/harness/issues/841'}])
			nested_comp = base_mix + '\n## 2. Целостность журнала\n\nStatus: verified_clean — нарушений FILE-3 нет.  \n\n## 3. Работа с командной строкой\n\nStatus: verified_clean — 0 сбоев CLI.  \n'
			self.assertEqual([], DfAnalysisValidator(nested_comp, requests=ctx['requests'], mode='auto', turn_context=tctx).validate())
			h1_comp = base_mix + '\n# \U0001d678\U0001d678\U0001d678. Целостность журнала\n\nStatus: verified_clean — нарушений FILE-3 нет.  \n\n# \U0001d678\U0001d685. Работа с командной строкой\n\nStatus: verified_clean — 0 сбоев CLI.  \n'
			self.assertEqual([], DfAnalysisValidator(h1_comp, requests=ctx['requests'], mode='auto', turn_context=tctx).validate())
			bad_h1 = base_mix + '\n# \U0001d678\U0001d678\U0001d678. Лишний раздел\n\nНеразрешённый верхний заголовок.  \n'
			self.assertTrue(any(('Extra top-level H1' in e for e in DfAnalysisValidator(bad_h1, requests=ctx['requests'], mode='auto', turn_context=tctx).validate())))
			bad_comp_h1 = base_mix + '\n# \U0001d678\U0001d678\U0001d678. Целостность журнала\n\nНечистый текст без структуры.\n'
			self.assertTrue(DfAnalysisValidator(bad_comp_h1, requests=ctx['requests'], mode='auto', turn_context=tctx).validate())
			inc_dir = ctx['root'] / '\ua616/data/telemetry'
			inc_dir.mkdir(parents=True, exist_ok=True)
			(inc_dir / 'turn-incidents.jsonl').write_text(json.dumps({'turn_key': ctx['turn_key'], 'kind': 'pretool_denial', 'detail': 'REJECTED edit_file'}) + '\n', encoding='utf-8')
			errs_inc = DfAnalysisValidator(h1_comp, requests=ctx['requests'], mode='auto', turn_context=tctx).validate()
			self.assertTrue(any(('COMMAND_HYGIENE_ONELINE_CLEAN_REJECTED' in e for e in errs_inc)), errs_inc)
	# @used-by :mod:`unittest`
	def test_05_answer_check_e2e_enforces_command_hygiene_without_ttl(self) -> None:
		from agent_tools import completion
		with tempfile.TemporaryDirectory() as td:
			b = ProblemReportFixtureBuilder(Path(td)).with_git_repo().add_issue(851).add_issue(852).add_issue(853)
			ctx = b.build_workspace()
			ev_file = ctx['root'] / 'log.txt'
			ev_file.write_text('exit status 1\n', encoding='utf-8')
			src_link = f'file:///{ev_file.as_posix()}'
			urls = tuple((f'https://github.com/dmitry-ai/harness/issues/{n}' for n in (851, 852, 853)))
			rows_err = [{'step_index': 2, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'git status --badflag'}}]}, {'step_index': 3, 'type': 'GENERIC', 'content': 'Command exited with code 129.\nerror: unknown option `badflag`'}]
			nat = {**_write_trace(Path(td), rows_err, ctx['cid']), 'turns': [ctx['turn']], 'active_turn_id': ctx['turn']['turn_id']}
			base = _standalone_three_core_ru(ctx['root'], urls, src_link=src_link) + '\n---\n\n# \U0001d678\U0001d685. Целостность журнала\n\nStatus: verified_clean — нарушений FILE-3 нет.  \n'
			bad_clean = base + '\n---\n\n# \U0001d685. Работа с командной строкой\n\nStatus: verified_clean — 0 сбоев CLI.  \n'
			good_3pt = base + '\n---\n\n# \U0001d685. Работа с командной строкой\n\n1. Где и какие ошибки: на шаге 2 `git status --badflag` вернул `exit code 129`.  \n2. Почему произошли: передан несуществующий флаг без предварительной проверки справки CLI.  \n3. Как системно устранить: использовать `harness.py git-read` и проверять флаги до запуска.  \n'
			with patch.object(completion, '_native', return_value=nat):
				chk_bad = completion.check_answer(ctx['root'], bad_clean, conversation=ctx['cid'], platform='antigravity')
				self.assertFalse(chk_bad['checks']['problem_report'], chk_bad['issues'])
				chk_good = completion.check_answer(ctx['root'], good_3pt, conversation=ctx['cid'], platform='antigravity')
				self.assertTrue(chk_good['checks']['problem_report'], chk_good['issues'])
			plain_hyg = '# 1. Итоги\n\nЗадача выполнена.  \n\n# 2. Работа с командной строкой\n\nStatus: verified_clean — 0 сбоев CLI.  \n'
			with patch.object(completion, '_native', return_value=nat):
				chk_plain = completion.check_answer(ctx['root'], plain_hyg, conversation=ctx['cid'], platform='antigravity')
				self.assertFalse(chk_plain['checks']['problem_report'], chk_plain['issues'])
	# @used-by :mod:`unittest`
	def test_06_r1_consumer_roundtrip_evaluator_blocked_report_resolver_replay_and_fenced_json_hygiene(self) -> None:
		from Df.Harness.Arch.Evaluator import Evaluator
		from Df.Harness.Grounding.CommandHygieneAuditSpecification import CommandHygieneAuditSpecification
		from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
		from Df.Harness.Grounding.Doc5ReplayAuditor import Doc5ReplayAuditor
		from Df.Harness.Issue.ProblemBlockTargetResolver import ProblemBlockTargetResolver
		from Df.Harness.lib.blocked_report_ops import _extract_doc5_issue_urls
		self.assertIn('scripts/Df/Harness/Grounding/CommandHygieneAuditSpecification.py', Doc5ReplayAuditor.ANSWER_GATE_PATHS)
		with tempfile.TemporaryDirectory() as td:
			b = ProblemReportFixtureBuilder(Path(td)).with_git_repo().add_issue(921).add_issue(922).add_issue(923)
			ctx = b.build_workspace()
			urls = [f'https://github.com/dmitry-ai/harness/issues/{n}' for n in (921, 922, 923)]
			src_link = '[note.md](file:///C:/work/note.md)'
			standalone = _standalone_three_core_ru(ctx['root'], tuple(urls), src_link=src_link) + '\n---\n\n# \U0001d678\U0001d685. Целостность журнала\n\nStatus: verified_clean — 0 нарушений FILE-3.  \n\n---\n\n# \U0001d685. Работа с командной строкой\n\n1. Где и какие ошибки: шаг 2 `git status --bad` (`exit code 129`).  \n2. Почему произошли: неверный флаг.  \n3. Как системно устранить: использовать `harness.py git-read`.  \n'
			extracted = _extract_doc5_issue_urls(standalone)
			self.assertEqual(urls, extracted)
			mixed_with_hygiene = (
				'# \U0001d678. Что сделано\n\n## 1. Обновление\n\nВыполнена задача в [note.md](file:///C:/work/note.md).  \n\n'
				'# \U0001d678\U0001d678. Новые проблемы\n\n'
				'## 1. Работа с командной строкой\n\n'
				'### 1.1. Где и какие ошибки\n\nКоманда вернула ошибку:\n\n```json\n{"exit_code": 2, "error": "bad flag"}\n```\n\n'
				'### 1.2. Почему произошли\n\nПричина в неверном флаге.  \n\n'
				'### 1.3. Как системно устранить\n\nИспользовать валидатор CLI и `harness.py git-read`.  \n\n'
				'# \U0001d678\U0001d678\U0001d678. Целостность журнала\n\nStatus: verified_clean — нарушений FILE-3 нет.  \n'
			)
			ev_res = Evaluator().evaluate_response(ctx['root'], ctx['turn'], mixed_with_hygiene)
			self.assertIsInstance(ev_res, dict)
			resolved = ProblemBlockTargetResolver(mixed_with_hygiene, {ctx['root']: 'dmitry-ai/harness'}, ws_root=ctx['root']).resolve()
			self.assertEqual([], resolved['blocks'])
			val_errs = DfAnalysisValidator(mixed_with_hygiene, mode='problem', turn_context={'cli_failures': [{'kind': 'exit_nonzero', 'detail': 'bad flag'}]}).validate()
			self.assertEqual([], val_errs)
			rows_diag = [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Check'},
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'c1', 'name': 'run_command', 'args': {'CommandLine': 'python harness.py arch-check C:/proj'}}]},
				{'step_index': 2, 'type': 'GENERIC', 'content': 'Command exited with code 2.\n'},
			]
			nat_diag = {**_write_trace(Path(td), rows_diag, ctx['cid']), 'turns': [ctx['turn']], 'active_turn_id': ctx['turn']['turn_id']}
			clean_hyg = _standalone_three_core_ru(ctx['root'], urls, src_link=src_link) + '\n---\n\n# \U0001d678\U0001d685. Целостность журнала\n\nStatus: verified_clean — 0 нарушений FILE-3.  \n\n---\n\n# \U0001d685. Работа с командной строкой\n\nStatus: verified_clean — 0 сбоев CLI.  \n'
			diag_errs = DfAnalysisValidator(clean_hyg, mode='problem', turn_context={'root': ctx['root'], 'turn': ctx['turn'], 'native': nat_diag}).validate()
			self.assertEqual([], diag_errs)
			self.assertEqual([], CommandHygieneAuditSpecification.detect_cli_failures({'root': ctx['root'], 'turn': ctx['turn'], 'native': nat_diag}))
	# @used-by :mod:`unittest`
	def test_07_r2_no_false_positive_on_read_file_or_exit0_stdout_and_stateless_jsonl_isolation(self) -> None:
		from Df.Harness.Grounding.CommandHygieneAuditSpecification import CommandHygieneAuditSpecification
		with tempfile.TemporaryDirectory() as td:
			b = ProblemReportFixtureBuilder(Path(td)).with_git_repo().add_issue(931)
			ctx = b.build_workspace()
			inc_p = ctx['root'] / '\ua616/data/telemetry/turn-incidents.jsonl'
			inc_p.parent.mkdir(parents=True, exist_ok=True)
			inc_p.write_text(json.dumps({'turn_key': 'old-turn-key', 'kind': 'pretool_denial', 'detail': 'old'}) + '\n' + json.dumps({'turn_key': 'old-turn-key', 'kind': 'file3_violation', 'detail': 'old'}) + '\n', encoding='utf-8')
			self.assertEqual([], CommandHygieneAuditSpecification.detect_cli_failures({'root': ctx['root']}))
			self.assertFalse(CommandHygieneAuditSpecification.has_file3_violations({'root': ctx['root']}))
			rows_clean = [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Inspect'},
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'c1', 'name': 'read_file', 'args': {'Path': 'skills/df-analysis/SKILL.md'}}]},
				{'step_index': 2, 'type': 'GENERIC', 'content': 'Showing lines 1-10 of 10\n1: timeout_fallback and tool call denied by pre-tool hook\n'},
				{'step_index': 3, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'c2', 'name': 'run_command', 'args': {'CommandLine': 'git diff'}}]},
				{'step_index': 4, 'type': 'GENERIC', 'content': 'Command exited with code 0.\n\nCommand output:\n+tool call denied by pre-tool hook\n+timeout_fallback\n'},
			]
			nat_clean = {**_write_trace(Path(td), rows_clean, ctx['cid']), 'turns': [ctx['turn']], 'active_turn_id': ctx['turn']['turn_id']}
			self.assertEqual([], CommandHygieneAuditSpecification.detect_cli_failures({'root': ctx['root'], 'turn': ctx['turn'], 'native': nat_clean}))
	# @used-by :mod:`unittest`
	def test_08_r3_red_tdd_and_diag_cli_mentioning_timeout_exempt_and_malformed_json_or_write_to_file_safe(self) -> None:
		from Df.Harness.Grounding.CommandHygieneAuditSpecification import CommandHygieneAuditSpecification
		with tempfile.TemporaryDirectory() as td:
			b = ProblemReportFixtureBuilder(Path(td)).with_git_repo().add_issue(941)
			ctx = b.build_workspace()
			rows_red_diag = [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Fix'},
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'c1', 'name': 'write_to_file', 'args': '{bad-json'}]},
				{'step_index': 2, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'c2', 'name': 'write_to_file', 'args': {'Path': 'tests/test_x.py'}}]},
				{'step_index': 3, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'c3', 'name': 'run_command', 'args': {'CommandLine': 'python -m pytest tests/test_x.py -x'}}]},
				{'step_index': 4, 'type': 'GENERIC', 'content': 'Command exited with code 1.\nAssertionError: timeout_fallback not in output'},
				{'step_index': 5, 'type': 'PLANNER_RESPONSE', 'content': '', 'tool_calls': [{'id': 'c4', 'name': 'run_command', 'args': {'CommandLine': 'python harness.py analysis-check C:/proj'}}]},
				{'step_index': 6, 'type': 'GENERIC', 'content': 'Command exited with code 1.\nCOMMAND_HYGIENE_ONELINE_CLEAN_REJECTED: timeout_fallback'},
			]
			nat = {**_write_trace(Path(td), rows_red_diag, ctx['cid']), 'turns': [ctx['turn']], 'active_turn_id': ctx['turn']['turn_id']}
			self.assertEqual([], CommandHygieneAuditSpecification.detect_cli_failures({'root': ctx['root'], 'turn': ctx['turn'], 'native': nat}))
	# @used-by :mod:`unittest`
	def test_09_lazy_imports_keep_cold_start_free_of_tdd_and_trace_modules(self) -> None:
		import subprocess
		probe = f"import json, sys; sys.path.insert(0, {str(SCRIPTS)!r}); from Df.Harness.Grounding.CommandHygieneAuditSpecification import CommandHygieneAuditSpecification; print(json.dumps(sorted(m for m in sys.modules if m.startswith(('Df.Harness.Tdd', 'Df.Harness.Command', 'Df.Harness.lib.hook_crash_ops', 'Df.Harness.lib.trace')))))"
		proc = subprocess.run([sys.executable, '-I', '-c', probe], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', check=False, timeout=20)
		self.assertEqual(0, proc.returncode, proc.stderr)
		self.assertEqual([], json.loads(proc.stdout))
if '__main__' == __name__:
	unittest.main()