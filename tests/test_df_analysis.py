# 2026-11-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_DIR = WT_ROOT / 'scripts'
if str(SCRIPT_DIR) not in sys.path:
	sys.path.insert(0, str(SCRIPT_DIR))
from agent_tools import completion, df_analysis, research
from agent_tools.issues.linter import IssueMarkdownLinter
from agent_tools.response_grounding import ResponseEvidenceAuditor
import check_markdown_slop
# 2026-11-25
# "Require separate companion /df-analysis tracks for every complex problem analysis":
# https://github.com/dmitry-ai/harness/issues/249
# 2026-11-26 "Ban file:/// links for GitHub repositories and ground tagged GitHub URLs": https://github.com/dmitry-ai/harness/issues/264
# 2026-11-28 "Implement hierarchical mixed-turn DOC-5 parser and problem-issue specification": https://github.com/dmitry-ai/harness/issues/428
# 2026-12-07 "Wire heading_numbering gate across Harness completion pipelines with fixture migration": https://github.com/dmitry-ai/harness/issues/586
_VALID_PROBLEM_RU = """# 𝙸. Разбор задачи §1: пропуск таблиц Markdown

## 0. Мета-данные проблемы

```json
{
	"Time": "2026-11-24 01:30:00 UTC+3",
	"Issue": "https://github.com/dmitry-ai/harness/issues/181",
	"Project": {
		"Name": "Harness",
		"Path": "C:/work/research/provision/code/AI/harness"
	}
}
```

## 1. Описание проблемы

При проверке ответа валидатор пропустил таблицу Markdown, хотя в логе вывода было зафиксировано: «exit code 0, issues: []».  

## 2. Причины проблемы

### 2.1. H-1. Пропуск строк с `|` в `scan_doc4_sentence_issues`

- Статус: hypothesis  
- Суть: обработчик [hook_runtime.py](https://example.com/harness/hook_runtime.py#L22) исключает строки, начинающиеся с `|`.  
- Доводы за: дословное условие `not stripped.startswith(('#', '|', '---', '===', '>'))` пропускает заголовки и разделители таблиц.  
- Доводы против: отдельные пайпы в обычной прозе не являются таблицами и требуют проверки строки-разделителя.  
- Проверка для верификации: выполнить прогон `scan_doc4_sentence_issues` на таблице GFM без дополнительных обёрток.  
- Оценка правдоподобности: 75%.  

### 2.2. H-2. Отсутствие проверки таблиц в `answer-prepare`

- Статус: hypothesis  
- Суть: исполнитель [completion.py](https://example.com/harness/completion.py#L321) не вызывает проверку таблиц `DOC-4`.  
- Доводы за: `AnswerPreparationRunner.run()` вызывает только `response_source_and_kb_issues`, а не `markdown_slop_issues`.  
- Доводы против: при правке `hook_runtime.py` `PreToolUse` уже ловит запись `.md`, но прямой вызов `answer-prepare` всё равно остаётся уязвим.  
- Проверка для верификации: запустить `answer-check` напрямую на файле с таблицей без прохождения `PreToolUse`.  
- Оценка правдоподобности: 65%.  

## 3. Источник проблемы

Источником проблемы является базовый проект более высокого уровня — Harness (`dmitry-ai/harness`), а не клиентский workspace, где проявился сбой.  

## 4. Устранение проблемы

### 4.1. M-1. Единый детектор GFM-таблиц в `df_analysis.py` и подключение ко всем шлюзам

- Статус: выбран  
- Режим: single_canonical_fix  
- Целевая причина: H-1, H-2  
- Почему без развилки: единый детектор таблиц одновременно закрывает обе причины без архитектурной альтернативы.  
- Суть: реализовать проверку пары «строка заголовка + разделитель `| --- |`» вне code fences и подключить её к `hook_runtime.py`, `issues/linter.py` и `response_grounding.py`.  
- Доводы за: единая точка правды без дублирования и нулевые ложные срабатывания на одиночных `|` в прозе.  
- Доводы против: требует обновления нескольких точек интеграции и отдельных тестов.  
- Оценка: 95%.  

---

# 𝙸𝙸. Разбор задачи §2: кто конкретно внёс дефект пропуска таблиц

## 0. Мета-данные проблемы (§2)

```json
{
	"Time": "2026-11-24 01:31:00 UTC+3",
	"Issue": "https://github.com/dmitry-ai/harness/issues/182",
	"Project": {
		"Name": "Harness",
		"Path": "C:/work/research/provision/code/AI/harness"
	}
}
```

## 1. Описание проблемы (§2)

Виновником пропуска таблиц стала правка в `hook_runtime.py`, добавившая пропуск строк с `|` («not stripped.startswith(('#', '|', '---', '===', '>'))») без проверки разделителя GFM.  

## 2. Причины проблемы (§2)

### 2.1. H-2-1. Упрощённый фильтр строк в коммите первичного автора

- Статус: верифицирована  
- Суть: автор коммита в [hook_runtime.py](https://example.com/harness/hook_runtime.py#L22) исключил строки с `|` целиком.  
- Доводы за: строка `not stripped.startswith(('#', '|', '---', '===', '>'))` присутствует напрямую в исходном файле.  
- Доводы против: могла преследоваться цель избежать ложных срабатываний на prose-пайпах.  
- Подтверждение: прямой просмотр `hook_runtime.py:22` показал буквальное условие пропуска `|` без проверки разделителя.  
- Оценка правдоподобности: 90%.  

## 3. Источник проблемы (§2)

Архитектурным источником является базовый проект Harness (`dmitry-ai/harness`).  

## 4. Устранение проблемы (§2)

### 4.1. M-2-1. Единый гейт проверки `DOC-4` при приземлении

- Статус: выбран  
- Режим: single_canonical_fix  
- Целевая причина: H-2-1  
- Почему без развилки: единый гейт на уровне общего валидатора полностью исключает регрессии всех авторов без компромиссов.  
- Суть: проверять инварианты `DOC-4` на уровне общего валидатора и pre-commit.  
- Доводы за: блокирует регрессию любого автора до слияния в `main`.  
- Доводы против: добавляет миллисекунды на проверку Markdown.  
- Оценка: 95%.  

---

# 𝙸𝙸𝙸. Разбор задачи §3: почему тесты не помешали виновнику §2

## 0. Мета-данные проблемы (§3)

```json
{
	"Time": "2026-11-24 01:32:00 UTC+3",
	"Issue": "https://github.com/dmitry-ai/harness/issues/183",
	"Project": {
		"Name": "Harness",
		"Path": "C:/work/research/provision/code/AI/harness"
	}
}
```

## 1. Описание проблемы (§3)

Тестовый набор прошёл со статусом «OK» и не поймал пропуск GFM-таблиц в `hook_runtime.py` и `answer-prepare`.  

## 2. Причины проблемы (§3)

### 2.1. H-3-1. Отсутствие негативной фикстуры с GFM-таблицей

- Статус: верифицирована  
- Суть: в тестах [hook_runtime.py](https://example.com/harness/hook_runtime.py#L22) отсутствовал кейс с парой заголовка и разделителя `| --- |`.  
- Доводы за: тесты проверяли только разрывы предложений (`Ran tests OK`), но не таблицы.  
- Доводы против: часть проверок покрывала лишь `check_markdown_slop.py`.  
- Подтверждение: ревизия тестового набора подтвердила отсутствие фикстуры с `| --- |` для всех шлюзов.  
- Оценка правдоподобности: 92%.  

## 3. Источник проблемы (§3)

Владельцем тестового контура является Harness (`dmitry-ai/harness`).  

## 4. Устранение проблемы (§3)

### 4.1. M-3-1. Сквозной регрессионный тест таблиц на всех шлюзах

- Статус: выбран  
- Режим: single_canonical_fix  
- Целевая причина: H-3-1  
- Почему без развилки: сквозной регрессионный тест детерминированно закрывает пробел на всех шлюзах без компромиссов.  
- Суть: добавить `test_df_analysis.py`, проверяющий блокировку таблиц в `hook_runtime`, `linter` и `answer-prepare`.  
- Доводы за: детерминированно ловит любую регрессию и защищён `Test Ratchet`.  
- Доводы против: требует поддержки фикстур.  
- Оценка: 95%.  

---

# 𝙸𝚅. Разбор задачи §4: аудит Журнала `ꙮ` и контура отчётности

## 0. Мета-данные проблемы (§4)

```json
{
	"Time": "2026-11-24 01:33:00 UTC+3",
	"Issue": null,
	"Project": {
		"Name": "Harness",
		"Path": "C:/work/research/provision/code/AI/harness"
	}
}
```

## 1. Описание проблемы (§4)

Проведён аудит контура Журнала `ꙮ` (`FILE-3`): обхода `answer-prepare` не зафиксировано («exit code 0, issues: []»), однако ответ с запрещённой таблицей мог быть записан в `ꙮ` без блокировки.  

## 2. Причины проблемы (§4)

- Статус: verified_clean  
Обхода контура Журнала `ꙮ` в данном инциденте не установлено.  

## 3. Источник проблемы (§4)

Владельцем контура Журнала `ꙮ` является Harness (`dmitry-ai/harness`).  

## 4. Устранение проблемы (§4)

- Режим: no_remediation_required  

### 4.1. M-4-1. Подключить `analysis_gate_issues` прямо в `ResponseEvidenceAuditor`

- Статус: preventive  
- Суть: запускать валидацию таблиц и `/df-analysis` до записи в `ꙮ` на каждом вызове `answer-check` и `answer-prepare`.  
- Доводы за: не пропускает невалидные отчёты ни в чат, ни в `ꙮ`.  
- Доводы против: требует поддержания актуальных фикстур в тестах.  
- Оценка: 96%.  
"""
# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
_VALID_GENERAL_EN = (
	'# 1. Analysis\n\n'
	'## 1.1. H-1. Cache staleness\n\n'
	'- Status: hypothesis  \n'
	'- Essence: stale entries persist in [cache.py](https://example.com/cache#ttl).  \n'
	'- Arguments for: TTL is never checked on read.  \n'
	'- Arguments against: cold starts still reproduce the delay.  \n'
	'- Discriminating Check: run read probe with cold cache and compare TTL timestamps.  \n'
	'- Plausibility: 70%.  \n\n'
	'## 1.2. H-2. Lock contention\n\n'
	'- Status: unverified_check  \n'
	'- Essence: concurrent writes serialize on [storage.py](https://example.com/storage#lock).  \n'
	'- Arguments for: observed lock wait spikes under parallel tests.  \n'
	'- Arguments against: single-threaded repro still lags by 200 ms.  \n'
	'- Discriminating Check: profile single-threaded write latency with lock instrumentation enabled.  \n'
	'- Plausibility: 65%.  \n\n'
	'## 1.3. M-1. Per-key sharded locks with TTL validation\n\n'
	'- Status: selected  \n'
	'- Target Cause: H-1, H-2  \n'
	'- Essence: shard locks by normalized entity key and validate cache TTL on read.  \n'
	'- Arguments for: removes cross-entity blocking and stale reads permanently.  \n'
	'- Arguments against: requires migrating existing lock directory cleanup.  \n'
	'- Winning Axis: maximum throughput and cache freshness under concurrent workloads.  \n'
	'- Switch Condition: choose M-1 when concurrent multi-key writes dominate build latency.  \n'
	'- Score: 90%.  \n\n'
	'## 1.4. M-2. Single-writer queue with read-through cache\n\n'
	'- Status: viable  \n'
	'- Target Cause: H-1, H-2  \n'
	'- Essence: serialize mutations through a dedicated writer queue with atomic cache invalidation.  \n'
	'- Arguments for: simpler lock lifecycle with deterministic invalidation order.  \n'
	'- Arguments against: caps peak write concurrency to one writer at a time.  \n'
	'- Winning Axis: minimal lock management complexity and strict ordering guarantees.  \n'
	'- Switch Condition: choose M-2 when write frequency is low and strict mutation order matters most.  \n'
	'- Score: 72%.  \n'
)
# 2026-11-28 "Implement hierarchical mixed-turn DOC-5 parser and problem-issue specification": https://github.com/dmitry-ai/harness/issues/428
# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
# @used-by :meth:`DfAnalysisGatesTests.test_analysis_check_cli_validates_problem_and_rejects_broken_input()`
def _seed_open_issues(root: Path, nums: tuple[int, ...]) -> None:
	ev_dir = root / '\ua616/KB/Evidence/GitHub/dmitry-ai__harness'
	ev_dir.mkdir(parents=True, exist_ok=True)
	bodies = {
		181: 'Observed table bypass in `scan_doc4_sentence_issues` (H-1) and missing table check in `answer-prepare` (H-2).',
		182: 'Root culprit in `hook_runtime.py` (H-2-1) skipping pipe-prefixed lines.',
		183: 'Missing negative GFM table test fixture for `hook_runtime.py` (H-3-1).',
	}
	for num in nums:
		url = f'https://github.com/dmitry-ai/harness/issues/{num}'
		(ev_dir / f'issue-{num}.json').write_text(json.dumps({'url': url, 'html_url': url, 'repo': 'dmitry-ai/harness', 'kind': 'issue', 'number': num, 'state': 'open', 'title': f'Open issue {num}', 'body': bodies.get(num, 'Observed details')}), encoding='utf-8')
# 2026-11-24
# "Enforce Markdown table ban and /df-analysis structural validation across response gates":
# https://github.com/dmitry-ai/harness/issues/181
class DfAnalysisGatesTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_analysis_check_cli_validates_problem_and_rejects_broken_input(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			_seed_open_issues(root, (181, 182, 183))
			good_file = root / 'good.md'
			bad_file = root / 'bad.md'
			good_file.write_text(_VALID_PROBLEM_RU, encoding='utf-8')
			bad_file.write_text('# 0. Мета-данные проблемы\n\n```json\n{"Time": "2026-11-24 01:00:00 UTC+3"}\n```\n\n# 1. Описание проблемы\nБез цитат.\n', encoding='utf-8')
			cli = str(SCRIPT_DIR / 'harness.py')
			ok_p = subprocess.run([sys.executable, cli, 'analysis-check', str(root), '--response-file', str(good_file), '--mode', 'problem'], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', check=False, timeout=30)
			self.assertEqual(0, ok_p.returncode, ok_p.stderr or ok_p.stdout)
			self.assertTrue(json.loads(ok_p.stdout)['valid'])
			bad_p = subprocess.run([sys.executable, cli, 'analysis-check', str(root), '--response-file', str(bad_file), '--mode', 'problem'], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', check=False, timeout=30)
			self.assertEqual(2, bad_p.returncode)
			self.assertFalse(json.loads(bad_p.stdout)['valid'])
	# @used-by :mod:`unittest`
	def test_documentation_link_requires_anchor_when_observation_has_anchors(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			proj = Path(tmp).resolve()
			doc_url = 'https://docs.python.org/3/library/pathlib.html'
			blog_url = 'https://example.com/news/release-notes'
			doc_html = b'<html><head><title>pathlib docs</title></head><body><h1 id="pathlib-object-oriented-filesystem-paths">pathlib</h1><h2 id="basic-use">Basic use</h2><p>Pure paths provide computational operations.</p></body></html>'
			blog_html = b'<html><head><title>Release Notes</title></head><body><h1 id="top">Release Notes</h1><p>Version 2 shipped.</p></body></html>'
			research.collect_http(proj, doc_url, fetcher=lambda u, h, t: research.Response(u, 200, 'text/html', doc_html), browser='never')
			research.collect_http(proj, blog_url, fetcher=lambda u, h, t: research.Response(u, 200, 'text/html', blog_html), browser='never')
			no_anchor = f'See [pathlib]({doc_url}).'
			errs_no_anchor = ResponseEvidenceAuditor(proj, no_anchor, []).validate()
			self.assertTrue(any('LINK-2' in e and '#anchor' in e for e in errs_no_anchor), errs_no_anchor)
			with_anchor = f'See [pathlib]({doc_url}#basic-use).'
			self.assertEqual([], ResponseEvidenceAuditor(proj, with_anchor, []).validate())
			with_exc = f'See [pathlib]({doc_url}) (`anchor_exception`: section Basic use).'
			self.assertEqual([], ResponseEvidenceAuditor(proj, with_exc, []).validate())
			non_doc = f'See [Release Notes]({blog_url}).'
			self.assertEqual([], ResponseEvidenceAuditor(proj, non_doc, []).validate())
	# @used-by :mod:`unittest`
	def test_general_df_analysis_requires_multiple_hypotheses_methods_and_template_fields(self) -> None:
		reqs = [{'text': '/df-analysis Analyze build latency'}]
		self.assertEqual([], df_analysis.validate_df_analysis(_VALID_GENERAL_EN, requests=reqs, mode='auto'))
		single_h = '## H-1. Only cause\n- Essence: see [a](https://example.com/a#s).\n- Arguments for: fast.\n- Arguments against: weak.\n- Plausibility: 80%.\n'
		errs_single = df_analysis.validate_df_analysis(single_h, requests=reqs, mode='auto')
		self.assertTrue(any('at least 2' in e for e in errs_single), errs_single)
		missing_fields = '## H-1. First\n- Essence: no link here.\n- Arguments for: yes.\n\n## H-2. Second\n- Essence: see [b](https://example.com/b#s).\n- Arguments for: yes.\n- Arguments against: no.\n- Plausibility: 40%.\n'
		errs_fields = df_analysis.validate_df_analysis(missing_fields, requests=reqs, mode='auto')
		self.assertTrue(any('link' in e.lower() for e in errs_fields), errs_fields)
		self.assertTrue(any('against' in e.lower() for e in errs_fields), errs_fields)
		self.assertTrue(any('%' in e for e in errs_fields), errs_fields)
		self.assertEqual([], df_analysis.validate_df_analysis('Задача выполнена успешно.  \n', requests=[{'text': 'Fix typo'}], mode='auto'))
	# @used-by :mod:`unittest`
	def test_markdown_table_blocked_across_doc4_hook_linter_and_grounding(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			proj = Path(tmp).resolve()
			table_doc = '# Summary\n\n| Col A | Col B |\n| --- | --- |\n| 1 | 2 |\n'
			fenced_table = '# Summary\n\n```markdown\n| Col A | Col B |\n| --- | --- |\n| 1 | 2 |\n```\n'
			prose_pipe = 'Options `auto|always|never` and plain text a | b stay allowed.  \n'
			hook_errs = check_markdown_slop.markdown_slop_issues(table_doc)
			self.assertTrue(any('Markdown table' in e for e in hook_errs), hook_errs)
			self.assertEqual([], check_markdown_slop.markdown_slop_issues(fenced_table))
			self.assertEqual([], check_markdown_slop.markdown_slop_issues(prose_pipe))
			lint_errs = IssueMarkdownLinter().lint(table_doc, is_title=False)
			self.assertTrue(any('MARKDOWN_TABLE_FORBIDDEN' == e['code'] for e in lint_errs), lint_errs)
			self.assertEqual([], IssueMarkdownLinter().lint(fenced_table, is_title=False))
			aud_errs = ResponseEvidenceAuditor(proj, table_doc, []).validate()
			self.assertTrue(any('Markdown table' in e for e in aud_errs), aud_errs)
			chk = completion.check_answer(proj, table_doc)
			self.assertFalse(chk['valid'])
	# @used-by :mod:`unittest`
	def test_problem_analysis_auto_triggers_and_enforces_all_five_sections(self) -> None:
		self.assertEqual([], df_analysis.validate_df_analysis(_VALID_PROBLEM_RU, mode='auto'))
		no_issue_key = _VALID_PROBLEM_RU.replace('\t"Issue": "https://github.com/dmitry-ai/harness/issues/181",\n', '')
		errs_no_issue = df_analysis.validate_df_analysis(no_issue_key, mode='auto')
		self.assertTrue(any('"Issue"' in e for e in errs_no_issue), errs_no_issue)
		dup_issue = _VALID_PROBLEM_RU.replace('issues/182', 'issues/181')
		errs_dup = df_analysis.validate_df_analysis(dup_issue, mode='auto')
		self.assertTrue(any('DUPLICATE_PROBLEM_ISSUE' in e for e in errs_dup), errs_dup)
		null_issue = _VALID_PROBLEM_RU.replace('"https://github.com/dmitry-ai/harness/issues/181"', 'null').replace('"https://github.com/dmitry-ai/harness/issues/182"', 'null').replace('"https://github.com/dmitry-ai/harness/issues/183"', 'null')
		self.assertEqual([], df_analysis.validate_df_analysis(null_issue, mode='auto'))
		no_verbatim = _VALID_PROBLEM_RU.replace('«exit code 0, issues: []»', 'все прошло тихо')
		errs_no_quote = df_analysis.validate_df_analysis(no_verbatim, mode='auto')
		self.assertTrue(any('verbatim' in e.lower() for e in errs_no_quote), errs_no_quote)
		missing_s3 = _VALID_PROBLEM_RU.replace('## 3. Источник проблемы\n\nИсточником проблемы является базовый проект более высокого уровня — Harness (`dmitry-ai/harness`), а не клиентский workspace, где проявился сбой.  \n\n', '')
		errs_s3 = df_analysis.validate_df_analysis(missing_s3, mode='auto')
		self.assertTrue(any('# 3' in e or '## 3' in e for e in errs_s3), errs_s3)
if '__main__' == __name__:
	unittest.main()
