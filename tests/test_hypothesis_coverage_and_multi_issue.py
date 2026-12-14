# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_DIR = WT_ROOT / 'scripts'
TESTS_DIR = WT_ROOT / 'tests'
for _p in (SCRIPT_DIR, TESTS_DIR):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
from Df.Harness.Grounding.Doc5ReplayAuditor import Doc5ReplayAuditor
from Df.Harness.Grounding.HypothesisCoverageSpecification import HypothesisCoverageSpecification
from Df.Harness.Grounding.ProblemIssueSpecification import ProblemIssueSpecification
from Df.Harness.Issue.ProblemBlockTargetResolver import ProblemBlockTargetResolver
from Df.Harness.lib.blocked_report_ops import _extract_doc5_issue_urls, _section_issue_url, _section_issue_urls
from agent_tools import metadata
from agent_tools.env_isolation_contracts import isolated_subprocess_env
from problem_report_fixtures import ProblemReportFixtureBuilder
# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
# @used-by :meth:`HypothesisCoverageAndMultiIssueTests.test_01_unidentified_and_uncovered_leading_hypotheses()`
# @used-by :meth:`HypothesisCoverageAndMultiIssueTests.test_02_issue_hypothesis_divergence_292_track3_and_header_stripping()`
# @used-by :meth:`HypothesisCoverageAndMultiIssueTests.test_03_liveness_verified_clean_triage_only_and_cross_language_union()`
# @used-by :meth:`HypothesisCoverageAndMultiIssueTests.test_06_pure_cyrillic_and_essence_anchor_divergence()`
# @used-by :meth:`HypothesisCoverageAndMultiIssueTests.test_07_r2_mode_consistency_numeric_tier2_multirepo_and_null_guard()`
# @used-by :meth:`HypothesisCoverageAndMultiIssueTests.test_08_code_r1_f1_to_f4_bold_cyrillic_url_norm_unverified_pair_and_acyclic_lib()`
def _mixed_doc(root: Path, issue_url: str | None, hyps_md: str, mets_md: str, *, extra_issues: list[str] | None=None) -> str:
	meta = {'Time': '2026-12-14 07:00:00 UTC+3', 'Issue': issue_url, **({'Additional Issues': extra_issues} if extra_issues else {}), 'Project': {'Name': 'Harness', 'Path': root.as_posix()}}
	hdr = json.dumps(meta, ensure_ascii=False, indent='\t')
	return '\n'.join([
		'# 1. Completed Work', '', 'Completed requested step with verification.  ', '',
		'# 2. New Problems', '', '## 2.1. Verification Divergence', '',
		'### 2.1.1. Metadata', '', '```json', hdr, '```', '',
		'### 2.1.2. Description', '', 'Verbatim failure output: `Ran 1757 tests OK while Goodhart exemptions hid omissions`.  ', '',
		'### 2.1.3. Causes', '', hyps_md, '',
		'### 2.1.4. Culprit', '', 'Owning repository is `dmitry-ai/harness`.  ', '',
		'### 2.1.5. Solutions', '', mets_md, '',
		'### 2.1.6. Plan', '', 'Execute verified remediation and run full regression suite.  ', '',
	])
# @used-by :meth:`HypothesisCoverageAndMultiIssueTests.test_02_issue_hypothesis_divergence_292_track3_and_header_stripping()`
def _run_analysis_cli(root: Path, md_path: Path) -> tuple[int, dict]:
	cmd = [sys.executable, str(SCRIPT_DIR / 'harness.py'), 'analysis-check', str(root), '--response-file', str(md_path), '--mode', 'problem']
	proc = subprocess.run(cmd, env=isolated_subprocess_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', check=False, timeout=30)
	return (proc.returncode, json.loads(proc.stdout))
# @used-by :meth:`HypothesisCoverageAndMultiIssueTests.test_03_liveness_verified_clean_triage_only_and_cross_language_union()`
# @used-by :meth:`HypothesisCoverageAndMultiIssueTests.test_07_r2_mode_consistency_numeric_tier2_multirepo_and_null_guard()`
def _standalone_four_track(root: Path, primary_issue: str | None, extra_issues: list[str] | None=None, *, t1_hyps: str='- Status: verified_clean  \nNo active defect established.  ', t1_mets: str='- Mode: no_remediation_required  \nNo remediation required.  ') -> str:
	tracks = (
		('1', 'Primary Problem', primary_issue, extra_issues, t1_hyps, t1_mets),
		('2', 'Culprit and Provenance', None, None, '- Status: verified_clean  \nNo active defect established.  ', '- Mode: no_remediation_required  \nNo remediation required.  '),
		('3', 'Test and Verification Escape', None, None, '- Status: verified_clean  \nNo active defect established.  ', '- Mode: no_remediation_required  \nNo remediation required.  '),
		('4', 'Journal and Reporting Integrity', None, None, '- Status: verified_clean  \nNo active defect established.  ', '- Mode: no_remediation_required  \nNo remediation required.  '),
	)
	parts: list[str] = []
	for num, title, iss, extras, h_md, m_md in tracks:
		meta = {'Time': '2026-12-14 07:00:00 UTC+3', 'Issue': iss, **({'Additional Issues': extras} if extras else {}), 'Project': {'Name': 'Harness', 'Path': root.as_posix()}}
		parts.extend([
			f'# {num}. {title}', '', f'## {num}.0. Metadata', '', '```json', json.dumps(meta, ensure_ascii=False, indent='\t'), '```', '',
			f'## {num}.1. Description', '', 'Verbatim output: `verified clean companion track`.  ', '',
			f'## {num}.2. Root Cause Analysis', '', h_md, '',
			f'## {num}.3. Source Project Attribution', '', 'Owning repository is `dmitry-ai/harness`.  ', '',
			f'## {num}.4. Systemic Solutions', '', m_md, '',
		])
	return '\n'.join(parts)
# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
class HypothesisCoverageAndMultiIssueTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_unidentified_and_uncovered_leading_hypotheses(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			unid_h = '\n'.join(['#### 2.1.3.1. Hypothesis 1: Missing cache invalidation', '- Status: verified  ', '- Essence: Cache misses in [source](https://example.com/a#s1).  ', '- Arguments for: Reproduced verbatim `stale cache hit`.  ', '- Arguments against: Secondary load variance is minor.  ', '- Proof: Direct inspection confirmed stale key reuse in local trace.  ', '- Expert plausibility: 90% from direct reproduction.  '])
			ok_m = '\n'.join(['#### 2.1.5.1. M-1. Invalidate cache on write', '- Status: selected  ', '- Mode: single_canonical_fix  ', '- Why No Fork: Single deterministic cache clear removes stale keys.  ', '- Essence: Evict cache key on every write operation.  ', '- Arguments for: Eliminates stale reads permanently.  ', '- Arguments against: Adds one lookup per write.  ', '- Score: 92% on correctness.  '])
			errs_unid = DfAnalysisValidator(_mixed_doc(root, None, unid_h, ok_m), mode='problem', turn_context={'root': root, 'turn': {'delegation': {'primary_inspection_step_count': 1}}}).validate()
			self.assertTrue(any(('UNIDENTIFIED_HYPOTHESIS' in e for e in errs_unid)), errs_unid)
			two_h = '\n'.join([
				'#### 2.1.3.1. H-3-1: Agents authored post-hoc Goodhart tests with loophole exemptions', '- Status: hypothesis  ', '- Essence: Tests bypassed checks in [source](https://example.com/a#s1).  ', '- Arguments for: `test_df_harness_s11_final_338.py` exempted `Df/Harness/lib/`.  ', '- Arguments against: External parity needs a manifest.  ', '- Discriminating Check: Run strict AST audit without path exemptions.  ', '- Expert plausibility: 90% from direct inspection.  ', '',
				'#### 2.1.3.2. H-3-2: Missing `StagedGates` architectural rules', '- Status: hypothesis  ', '- Essence: Rules absent in [source](https://example.com/a#s2).  ', '- Arguments for: Pre-commit did not check `Df/` layout.  ', '- Arguments against: Rules were introduced later.  ', '- Discriminating Check: Enable strict layout rule in staged hook.  ', '- Expert plausibility: 78% from gate audit.  ',
			])
			m_only_h2 = '\n'.join(['#### 2.1.5.1. M-3-1. Add StagedGates layout predicate', '- Status: selected  ', '- Mode: single_canonical_fix  ', '- Target Cause: H-3-2  ', '- Why No Fork: Single deterministic predicate enforces Df layout.  ', '- Essence: Add `DfClassLayoutSpec` to staged gates.  ', '- Arguments for: Blocks layout regressions before commit.  ', '- Arguments against: Requires baseline cleanup.  ', '- Score: 93% on coverage.  '])
			errs_uncov = DfAnalysisValidator(_mixed_doc(root, None, two_h, m_only_h2), mode='problem', turn_context={'root': root}).validate()
			self.assertTrue(any(('UNCOVERED_HYPOTHESIS' in e and 'H-3-1' in e for e in errs_uncov)), errs_uncov)
			m_both = m_only_h2.replace('Target Cause: H-3-2', 'Target Cause: H-3-1, H-3-2')
			self.assertEqual([], DfAnalysisValidator(_mixed_doc(root, None, two_h, m_both), mode='problem', turn_context={'root': root}).validate())
	# @used-by :mod:`unittest`
	def test_02_issue_hypothesis_divergence_292_track3_and_header_stripping(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			b = ProblemReportFixtureBuilder(Path(td)).with_git_repo().add_issue(401, title='Close automated verification blind spots for upstream parity and section 11 invariants', body='Verified blind spots in `tests/test_df_harness_s11_final_338.py` and `PythonIntegrity.py` covering `Df/Harness/lib/` and `mage2pro/core` parity.')
			ctx = b.build_workspace()
			u401 = 'https://github.com/dmitry-ai/harness/issues/401'
			h31 = '\n'.join(['#### 2.1.3.1. H-3-1: Сами агенты писали Goodhart-тесты постфактум с лазейками', '- Status: verified  ', '- Essence: Тесты обошли инварианты в [источнике](https://example.com/a#s1).  ', '- Arguments for: Строка 194 в `test_df_harness_s11_final_338.py` исключила `Df/Harness/lib/`.  ', '- Arguments against: Паритет требует отдельного манифеста.  ', '- Proof: Прямое чтение `test_df_harness_s11_final_338.py` подтвердило встроенные исключения.  ', '- Expert plausibility: 90% по прямому чтению кода.  '])
			m31_bad = '\n'.join(['#### 2.1.5.1. M-3-1. Жесткие AST-спецификации', '- Status: selected  ', '- Mode: single_canonical_fix  ', '- Why No Fork: Один строгий предикат закрывает слепую зону без развилки.  ', '- Essence: Добавить проверку `DfClassLayoutSpec` в `StagedGates`.  ', '- Arguments for: Блокирует обход до коммита.  ', '- Arguments against: Требует очистки долга.  ', '- Score: 93% по полноте.  '])
			md_path = ctx['root'] / 'track3.md'
			md_path.write_text(_mixed_doc(ctx['root'], u401, h31, m31_bad), encoding='utf-8')
			rc, payload = _run_analysis_cli(ctx['root'], md_path)
			self.assertEqual(2, rc)
			self.assertIn('analysis_quality', payload)
			self.assertEqual(1, payload['analysis_quality']['hypothesis_count'])
			self.assertTrue(any(('UNCOVERED_HYPOTHESIS' in e and 'H-3-1' in e for e in payload['issues'])), payload['issues'])
			self.assertTrue(any(('ISSUE_HYPOTHESIS_DIVERGENCE' in e and '401' in e for e in payload['issues'])), payload['issues'])
			hdr_only_h = h31.replace('Goodhart-тесты', '`tk-active-01`-тесты')
			m31_ok = m31_bad.replace('- Why No Fork:', '- Target Cause: H-3-1  \n- Why No Fork:')
			errs_hdr = DfAnalysisValidator(_mixed_doc(ctx['root'], u401, hdr_only_h, m31_ok), mode='problem', turn_context={'root': ctx['root'], 'turn': ctx['turn'], 'turn_state': ctx['turn_state']}).validate()
			self.assertTrue(any(('ISSUE_HYPOTHESIS_DIVERGENCE' in e for e in errs_hdr)), errs_hdr)
			ev_file = ctx['root'] / '\ua616/KB/Evidence/GitHub/dmitry-ai__harness/issue-401.json'
			rec = json.loads(ev_file.read_text(encoding='utf-8'))
			rec['body'] += '\nCovers H-3-1 Goodhart invariant test loopholes.\n'
			ev_file.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding='utf-8')
			md_path.write_text(_mixed_doc(ctx['root'], u401, h31, m31_ok), encoding='utf-8')
			rc2, payload2 = _run_analysis_cli(ctx['root'], md_path)
			self.assertEqual(0, rc2, payload2)
			self.assertTrue(payload2['valid'])
	# @used-by :mod:`unittest`
	def test_03_liveness_verified_clean_triage_only_and_cross_language_union(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			b = ProblemReportFixtureBuilder(Path(td)).with_git_repo().add_issue(501, title='Fix CacheEvictor stale entry bug', body='CacheEvictor retains expired records.').add_issue(502, title='Fix RetryScheduler backoff reset', body='RetryScheduler resets counter on timeout.')
			ctx = b.build_workspace()
			u1, u2 = ('https://github.com/dmitry-ai/harness/issues/501', 'https://github.com/dmitry-ai/harness/issues/502')
			two_h = '\n'.join([
				'#### 2.1.3.1. H-1: `CacheEvictor` leaks expired entries', '- Status: hypothesis  ', '- Essence: Eviction misses TTL in [source](https://example.com/a#s1).  ', '- Arguments for: Direct trace shows stale key.  ', '- Arguments against: Low-traffic paths mask it.  ', '- Discriminating Check: Assert TTL purge after expiry.  ', '- Expert plausibility: 80% from trace.  ', '',
				'#### 2.1.3.2. H-2: `RetryScheduler` drops backoff state', '- Status: hypothesis  ', '- Essence: Counter resets in [source](https://example.com/a#s2).  ', '- Arguments for: Timeout log shows attempt=1 twice.  ', '- Arguments against: Transient jitter may overlap.  ', '- Discriminating Check: Inspect retry counter after timeout.  ', '- Expert plausibility: 65% from log.  ',
			])
			two_m = '\n'.join([
				'#### 2.1.5.1. M-1. Enforce TTL purge in `CacheEvictor`', '- Status: selected  ', '- Mode: single_canonical_fix  ', '- Target Cause: H-1  ', '- Why No Fork: Single atomic expiry check removes stale entries.  ', '- Essence: Check TTL before read in `CacheEvictor`.  ', '- Arguments for: Fixes stale reads cleanly.  ', '- Arguments against: Adds timestamp read.  ', '- Score: 92% on correctness.  ', '',
				'#### 2.1.5.2. M-2. Persist attempt counter in `RetryScheduler`', '- Status: selected  ', '- Mode: single_canonical_fix  ', '- Target Cause: H-2  ', '- Why No Fork: Single persisted attempt counter preserves backoff.  ', '- Essence: Store attempt index across timeout retries.  ', '- Arguments for: Restores exponential backoff.  ', '- Arguments against: Minor state change.  ', '- Score: 90% on reliability.  ',
			])
			tctx = {'root': ctx['root'], 'turn': ctx['turn'], 'turn_state': ctx['turn_state']}
			clean_doc = _standalone_four_track(ctx['root'], u1, extra_issues=[u2], t1_hyps=two_h.replace('#### 2.1.3.', '### 1.2.'), t1_mets=two_m.replace('#### 2.1.5.', '### 1.4.'))
			self.assertEqual([], DfAnalysisValidator(clean_doc, mode='problem', turn_context=tctx).validate())
			self.assertEqual([], DfAnalysisValidator(_mixed_doc(ctx['root'], u1, two_h, two_m, extra_issues=[u2]), mode='problem', turn_context=tctx).validate())
			missing_u2 = DfAnalysisValidator(_mixed_doc(ctx['root'], u1, two_h, two_m), mode='problem', turn_context=tctx).validate()
			self.assertTrue(any(('ISSUE_HYPOTHESIS_DIVERGENCE' in e and 'H-2' in e for e in missing_u2)), missing_u2)
			self.assertEqual([], DfAnalysisValidator(b.mixed_problem_markdown([{'issue': u1}, {'issue': u2}]), mode='problem', turn_context=tctx).validate())
	# @used-by :mod:`unittest`
	def test_04_repeatable_problem_metadata_cli_and_blocked_report_roundtrip(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			b = ProblemReportFixtureBuilder(Path(td)).with_git_repo().add_issue(501).add_issue(502).add_issue(503, state='closed').add_issue(504, parent_number=501)
			ctx = b.build_workspace()
			u1, u2 = ('https://github.com/dmitry-ai/harness/issues/501', 'https://github.com/dmitry-ai/harness/issues/502')
			cli = str(SCRIPT_DIR / 'harness.py')
			env = isolated_subprocess_env(ANTIGRAVITY_CONVERSATION_ID=ctx['cid'])
			p_one = subprocess.run([sys.executable, cli, 'problem-metadata', str(ctx['root']), '--issue', u1, '--format', 'json'], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', check=False, timeout=30)
			self.assertEqual(0, p_one.returncode, p_one.stderr or p_one.stdout)
			m_one = json.loads(p_one.stdout)['metadata']
			self.assertEqual(u1, m_one['Issue'])
			self.assertNotIn('Additional Issues', m_one)
			p_two = subprocess.run([sys.executable, cli, 'problem-metadata', str(ctx['root']), '--issue', u1, '--issue', u2, '--format', 'json'], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', check=False, timeout=30)
			self.assertEqual(0, p_two.returncode, p_two.stderr or p_two.stdout)
			d_two = json.loads(p_two.stdout)
			self.assertIsInstance(d_two['metadata']['Issue'], str)
			self.assertEqual(u1, d_two['metadata']['Issue'])
			self.assertEqual([u2], d_two['metadata']['Additional Issues'])
			self.assertEqual(u1, _section_issue_url(d_two['markdown']))
			self.assertEqual([u1, u2], _section_issue_urls(d_two['markdown']))
			for bad_args in (['--issue', u1, '--issue', u1], ['--issue', u1, '--issue', 'not-a-url'], ['--issue', u1, '--no-issue'], ['--issue', u1, '--issue', 'https://github.com/dmitry-ai/harness/issues/503'], ['--issue', u1, '--issue', 'https://github.com/dmitry-ai/harness/issues/504']):
				bad = subprocess.run([sys.executable, cli, 'problem-metadata', str(ctx['root']), *bad_args], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', check=False, timeout=30)
				self.assertNotEqual(0, bad.returncode, bad_args)
			with patch('agent_tools.metadata._resolve_ag_paths_safe', return_value=None):
				with self.assertRaisesRegex(ValueError, 'INJECTED_SECOND'):
					metadata.build_problem_metadata(issue_url=[u1, u2], project_root=ctx['root'], env={'ANTIGRAVITY_CONVERSATION_ID': ctx['cid']}, issue_spec=lambda u, _r: ['INJECTED_SECOND'] if u == u2 else [])
	# @used-by :mod:`unittest`
	def test_05_problem_issue_spec_validates_additional_issues_and_omission_disclosure(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			b = ProblemReportFixtureBuilder(Path(td)).with_git_repo().add_issue(501).add_issue(502).add_issue(503, state='closed')
			ctx = b.build_workspace()
			u1, u2, u3 = ('https://github.com/dmitry-ai/harness/issues/501', 'https://github.com/dmitry-ai/harness/issues/502', 'https://github.com/dmitry-ai/harness/issues/503')
			ok_errs = ProblemIssueSpecification([{'issue': u1, 'additional_issues': [u2]}], root=ctx['root'], turn=ctx['turn'], turn_state=ctx['turn_state'], check_completeness=True).validate()
			self.assertEqual([], ok_errs)
			bad_cases = (
				([{'issue': None, 'additional_issues': [u2]}], 'Additional Issues'),
				([{'issue': u1, 'additional_issues': []}], 'Additional Issues'),
				([{'issue': u1, 'additional_issues': [u1]}], 'DUPLICATE_PROBLEM_ISSUE'),
				([{'issue': u1, 'additional_issues': [u3]}], 'CLOSED_PROBLEM_ISSUE'),
				([{'issue': u1, 'additional_issues': [u2]}, {'issue': u2}], 'DUPLICATE_PROBLEM_ISSUE'),
			)
			for entries, token in bad_cases:
				errs = ProblemIssueSpecification(entries, root=ctx['root'], turn=ctx['turn'], turn_state=ctx['turn_state']).validate()
				self.assertTrue(any((token in e for e in errs)), (entries, errs))
			self.assertIn('scripts/Df/Harness/Grounding/HypothesisCoverageSpecification.py', Doc5ReplayAuditor.ANSWER_GATE_PATHS)
			self.assertIn('scripts/Df/Harness/lib/problem_issue_urls.py', Doc5ReplayAuditor.ANSWER_GATE_PATHS)
	# @used-by :mod:`unittest`
	def test_06_pure_cyrillic_and_essence_anchor_divergence(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			b = ProblemReportFixtureBuilder(Path(td)).with_git_repo().add_issue(601, title='Fix AuthTokenParser expiry check', body='AuthTokenParser fails on missing exp claim.').add_issue(602, title='Поломка парсера ссылок', body='Валидатор ссылок отклоняет корректные якоря.').add_issue(603, title='Database migration timeout', body='Schema migration exceeds lock timeout.')
			ctx = b.build_workspace()
			tctx = {'root': ctx['root'], 'turn': ctx['turn'], 'turn_state': ctx['turn_state']}
			m_ok = '\n'.join(['#### 2.1.5.1. M-1. Системное исправление', '- Status: selected  ', '- Mode: single_canonical_fix  ', '- Target Cause: H-1  ', '- Why No Fork: Один системный инвариант закрывает первопричину полностью.  ', '- Essence: Исправить логику проверки в целевом модуле.  ', '- Arguments for: Устраняет дефект навсегда.  ', '- Arguments against: Нужны новые тесты.  ', '- Score: 92% по надёжности.  '])
			h_ess = '\n'.join(['#### 2.1.3.1. H-1: Пропуск очистки устаревших записей', '- Status: verified  ', '- Essence: В `BrokenCacheManager` нет проверки TTL ([лог](https://example.com/a#s1)).  ', '- Arguments for: Воспроизведено дословно: `stale cache hit`.  ', '- Arguments against: Нагрузка минимальна.  ', '- Proof: Прямое чтение `BrokenCacheManager` подтвердило пропуск проверки TTL.  ', '- Expert plausibility: 90% по прямому воспроизведению.  '])
			errs_ess = DfAnalysisValidator(_mixed_doc(ctx['root'], 'https://github.com/dmitry-ai/harness/issues/601', h_ess, m_ok), mode='problem', turn_context=tctx).validate()
			self.assertTrue(any(('ISSUE_HYPOTHESIS_DIVERGENCE' in e for e in errs_ess)), errs_ess)
			h_ru = '\n'.join(['#### 2.1.3.1. H-1: Зависание резерваций журнала после квоты', '- Status: verified  ', '- Essence: Резервации не освобождаются ([лог](https://example.com/a#s1)).  ', '- Arguments for: Воспроизведено дословно: `orphaned reservation`.  ', '- Arguments against: Затронуты только обрывы квоты.  ', '- Proof: Прямая проверка файла резерваций подтвердила зависшую запись.  ', '- Expert plausibility: 90% по прямому чтению файла.  '])
			errs_ru = DfAnalysisValidator(_mixed_doc(ctx['root'], 'https://github.com/dmitry-ai/harness/issues/602', h_ru, m_ok), mode='problem', turn_context=tctx).validate()
			self.assertTrue(any(('ISSUE_HYPOTHESIS_DIVERGENCE' in e for e in errs_ru)), errs_ru)
			h_en = '\n'.join(['#### 2.1.3.1. H-1: Stale eviction during worker queue retry', '- Status: verified  ', '- Essence: Queue drops expired entries ([log](https://example.com/a#s1)).  ', '- Arguments for: Reproduced verbatim `queue retry drop`.  ', '- Arguments against: Transient jitter is minor.  ', '- Proof: Local trace directly confirmed stale eviction during worker retry.  ', '- Expert plausibility: 90% from direct trace.  '])
			errs_en = DfAnalysisValidator(_mixed_doc(ctx['root'], 'https://github.com/dmitry-ai/harness/issues/603', h_en, m_ok), mode='problem', turn_context=tctx).validate()
			self.assertTrue(any(('ISSUE_HYPOTHESIS_DIVERGENCE' in e for e in errs_en)), errs_en)
	# @used-by :mod:`unittest`
	def test_07_r2_mode_consistency_numeric_tier2_multirepo_and_null_guard(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			b = ProblemReportFixtureBuilder(base).with_git_repo().add_issue(701, title='Fix credentials.php and Df/Harness/lib parity', body='Covers `credentials.php` and `Df/Harness/lib/` modules.').add_issue(702, title='Design draft issue', body='Status: design_draft\nDraft body.').add_issue(703, title='Triage issue', body='Status: triage_only\nTriage body.')
			ctx = b.build_workspace()
			u701, u702, u703 = ('https://github.com/dmitry-ai/harness/issues/701', 'https://github.com/dmitry-ai/harness/issues/702', 'https://github.com/dmitry-ai/harness/issues/703')
			h_num = '\n'.join(['#### 2.1.3.1. H-1-2: Смешанные строки `229` и `648` в обход паритета', '- Status: verified  ', '- Essence: Модули `credentials.php` и `Df/Harness/lib/` различаются ([лог](https://example.com/a#s1)).  ', '- Arguments for: Прямое сравнение файлов.  ', '- Arguments against: Часть расхождений историческая.  ', '- Proof: Проверены файлы `credentials.php` и `Df/Harness/lib/`.  ', '- Expert plausibility: 90% по сравнению файлов.  '])
			m_num = '\n'.join(['#### 2.1.5.1. M-1. Синхронизировать модули', '- Status: selected  ', '- Mode: single_canonical_fix  ', '- Target Cause: H-1-2  ', '- Why No Fork: Единая синхронизация устраняет расхождение.  ', '- Essence: Выровнять `credentials.php` и `Df/Harness/lib/`.  ', '- Arguments for: Закрывает дрейф.  ', '- Arguments against: Нужен регрессионный тест.  ', '- Score: 91% по полноте.  '])
			tctx = {'root': ctx['root'], 'turn': ctx['turn'], 'turn_state': ctx['turn_state']}
			self.assertEqual([], DfAnalysisValidator(_mixed_doc(ctx['root'], u701, h_num, m_num), mode='problem', turn_context={'root': ctx['root']}).validate())
			self.assertEqual([], HypothesisCoverageSpecification.validate([{'id': 'H-1', 'label': 'H-1: Missing `Goodhart`', 'score_pct': 90.0, 'essence': ''}], issue_urls=[u701], root=None))
			self.assertEqual([], HypothesisCoverageSpecification.validate([{'id': 'H-1', 'label': 'H-1: Missing `Goodhart`', 'score_pct': 90.0, 'essence': ''}], issue_urls=[u701], root=base / '__df_contrast_isolated_ws__'))
			with patch('agent_tools.metadata._resolve_ag_paths_safe', return_value=None):
				with self.assertRaisesRegex(ValueError, 'INCONSISTENT_PROBLEM_MODE'):
					metadata.build_problem_metadata(issue_url=[u702, u703], project_root=ctx['root'], env={'ANTIGRAVITY_CONVERSATION_ID': ctx['cid']}, mode='design_draft')
			mode_errs = ProblemIssueSpecification([{'issue': u702, 'additional_issues': [u703], 'mode': 'design_draft'}], root=ctx['root'], turn=ctx['turn'], turn_state=ctx['turn_state'], allow_design_draft=True, allow_triage_only=True).validate()
			self.assertTrue(any(('INCONSISTENT_PROBLEM_MODE' in e for e in mode_errs)), mode_errs)
			null_extra_doc = _mixed_doc(ctx['root'], None, '- Status: verified_clean  \nNo active defect.', '- Mode: no_remediation_required  \nNo action.', extra_issues=[u701])
			null_extra_errs = DfAnalysisValidator(null_extra_doc, mode='problem', turn_context=tctx).validate()
			self.assertTrue(any(('Additional Issues' in e for e in null_extra_errs)), null_extra_errs)
			self.assertEqual([u701, u702], _extract_doc5_issue_urls(_standalone_four_track(ctx['root'], u701, extra_issues=[u702])))
			repo_a, repo_b = (base / 'repo_a', base / 'repo_b')
			res_multi = ProblemBlockTargetResolver(_mixed_doc(ctx['root'], 'https://github.com/org/repo-a/issues/1', h_num, m_num, extra_issues=['https://github.com/org/repo-b/issues/2']), {repo_a: 'org/repo-a', repo_b: 'org/repo-b'}).resolve()
			self.assertEqual({repo_a.resolve(), repo_b.resolve()}, res_multi['explicit_workspace_repos'])
			self.assertEqual([repo_a.resolve(), repo_b.resolve()], res_multi['blocks'][0]['repos'])
	# @used-by :mod:`unittest`
	def test_08_code_r1_f1_to_f4_bold_cyrillic_url_norm_unverified_pair_and_acyclic_lib(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			b = ProblemReportFixtureBuilder(base).with_git_repo().add_issue(801, title='Fix credentials.php parity', body='Covers `credentials.php` and Г-9-1 root cause.').add_issue(802, title='Draft issue', body='Status: design_draft\nDraft body.').add_issue(803, title='Fix ttl and git ssh expiry bug', body='Fixes `git` and `ttl` expiry bug.')
			ctx = b.build_workspace()
			u801, u802, u803, u899 = ('https://github.com/dmitry-ai/harness/issues/801', 'https://github.com/dmitry-ai/harness/issues/802', 'https://github.com/dmitry-ai/harness/issues/803', 'https://github.com/dmitry-ai/harness/issues/899')
			for lbl in ('2.1.3.1. **H-3-1:** Пропуск очистки', '`H-3-1`: Пропуск очистки', 'Гипотеза H-3-1: Пропуск очистки', '- **Г-3-1:** Пропуск очистки', '1) **H-3-1:** Пропуск очистки', '2.1.3.1. Пропуск очистки (H-3-1)'):
				self.assertEqual([], HypothesisCoverageSpecification.validate([{'id': 'H-3-1', 'label': lbl, 'score_pct': 90.0, 'essence': 'Модуль `credentials.php` пропускает проверку.'}], issue_urls=[u801], root=ctx['root']))
			for lbl in ('2.1.3.1. H-1: `git` breaks `ssh` auth', '2.1.3.1. H-1: `ttl` eviction misses expired keys'):
				self.assertEqual([], HypothesisCoverageSpecification.validate([{'id': 'H-1', 'label': lbl, 'score_pct': 90.0, 'essence': ''}], issue_urls=[u803], root=ctx['root']))
			self.assertTrue(bool(HypothesisCoverageSpecification.validate([{'id': 'H-1', 'label': '2.1.3.1. H-1: `git` breaks `ssh` auth', 'score_pct': 90.0, 'essence': ''}], issue_urls=[u801], root=ctx['root'])))
			self.assertEqual([], HypothesisCoverageSpecification.validate([{'id': 'H-9-1', 'label': 'Г-9-1: Совсем другой заголовок `UnrelatedToken`', 'score_pct': 90.0, 'essence': ''}], issue_urls=[u801], root=ctx['root']))
			repo_a, repo_b = (base / 'repo_a', base / 'repo_b')
			res_norm = ProblemBlockTargetResolver(_mixed_doc(ctx['root'], 'HTTPS://GITHUB.COM/org/repo-a/issues/1/', '#### 2.1.3.1. H-1: x', '#### 2.1.5.1. M-1. y', extra_issues=['https://github.com/org/repo-b/issues/2/']), {repo_a: 'org/repo-a', repo_b: 'org/repo-b'}).resolve()
			self.assertEqual({repo_a.resolve(), repo_b.resolve()}, res_norm['explicit_workspace_repos'])
			with patch('agent_tools.metadata._resolve_ag_paths_safe', return_value=None):
				with self.assertRaisesRegex(ValueError, 'UNVERIFIED_PROBLEM_ISSUE'):
					metadata.build_problem_metadata(issue_url=[u802, u899], project_root=ctx['root'], env={'ANTIGRAVITY_CONVERSATION_ID': ctx['cid']})
			probe = subprocess.run([sys.executable, '-c', f'import json, sys; sys.path.insert(0, {str(SCRIPT_DIR)!r}); import Df.Harness.lib.problem_issue_urls; print(json.dumps([m for m in sys.modules if m.startswith("Df.Harness.Grounding")]))'], stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True, timeout=30)
			self.assertEqual([], json.loads(probe.stdout))
if '__main__' == __name__:
	unittest.main()
