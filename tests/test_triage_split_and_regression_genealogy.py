# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
from __future__ import annotations
from pathlib import Path
from unittest import mock
import argparse
import json
import subprocess
import sys
import tempfile
import unittest
_REPO_ROOT = Path(__file__).resolve().parents[1]
_SCRIPTS_DIR = _REPO_ROOT / 'scripts'
if str(_SCRIPTS_DIR) not in sys.path:
	sys.path.insert(0, str(_SCRIPTS_DIR))
from Df.Harness.Arch.Enforcement import Enforcement
from Df.Harness.Arch.Evaluator import Evaluator
from Df.Harness.Arch.MarkdownArchProposalSpecification import MarkdownArchProposalSpecification
from Df.Harness.Arch.ResponseUnitDigestSpecification import ResponseUnitDigestSpecification
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
from Df.Harness.Git.IssueWorkflowVerifier import IssueWorkflowVerifier
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Issue.IssueFetcher import IssueFetcher
from Df.Harness.Issue.IssueFirstEvaluator import IssueFirstEvaluator
from Df.Harness.Issue.IssueFirstInheritor import IssueFirstInheritor
from Df.Harness.Issue.IssueLintRunner import IssueLintRunner
from Df.Harness.Issue.Linter import Linter
from Df.Harness.Issue.Service import Service
from Df.Harness.Meta.Builders import Builders
_CID = '11111111-2222-4333-8444-555555555555'
_SUB_CID = 'aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee'
_TURN_KEY = 'deadbeefcafebabe'
# @used-by :func:`_seed_workspace()`
def _init_git_repo(repo_dir: Path, slug: str='acme/demo') -> Path:
	repo_dir.mkdir(parents=True, exist_ok=True)
	for cmd in (['git', 'init', '-b', 'main'], ['git', 'config', 'user.email', 'test@example.com'], ['git', 'config', 'user.name', 'Test'], ['git', 'remote', 'add', 'origin', f'https://github.com/{slug}.git']):
		subprocess.run(cmd, cwd=repo_dir, check=True, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
	(repo_dir / 'README.md').write_text('# Demo\n', encoding='utf-8')
	subprocess.run(['git', 'add', 'README.md'], cwd=repo_dir, check=True, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
	subprocess.run(['git', 'commit', '-m', 'init'], cwd=repo_dir, check=True, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
	return repo_dir
# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
# @used-by :meth:`TriageSplitAndRegressionGenealogyTests.test_02a_mixed_turn_and_builders_enforce_fatigue_and_skip_arch_receipts()`
def _mixed_triage_markdown(issue_url: str, *, include_solutions: bool=False) -> str:
	extra = '\n### 1.5. Способы устранения\n\n#### M-1. Refactor PreToolUse Enforcement pipeline\n\nImplement new class `PatchGate` in `scripts/Df/Harness/Arch/Enforcement.py`.\nАргументы за: fixes issue.\nАргументы против: invasive.\nОценка: 80%.\n\n#### M-2. Delegate Enforcement hook\n\nAdd wrapper in `scripts/Df/Harness/Arch/Enforcement.py`.\nАргументы за: small.\nАргументы против: brittle.\nОценка: 40%.\n\n### 1.6. Рекомендуемый план устранения\n\nExecute M-1 in a dedicated follow-up issue and verify via unit tests.\n' if include_solutions else ''
	return f'# \U0001d678. Что сделано\n\nCompleted primary task cleanly.\n\n# \U0001d678\U0001d678. Новые проблемы\n\n## 1. Collateral PreToolUse Enforcement pipeline defect\n\n### 1.1. Метаданные\n\n```json\n{{\n\t"Time": "2026-12-07T15:00:00+03:00",\n\t"Issue": "{issue_url}",\n\t"Mode": "triage_only",\n\t"Project": {{"Name": "demo"}}\n}}\n```\n\n### 1.2. Описание проблемы\n\nVerbatim output: `ARCH-AUDIT-GATE: PreToolUse Enforcement pipeline class Foo failed in scripts/Df/Harness/Arch/Enforcement.py`.\n\n### 1.3. Причины\n\n- **H-1** (https://github.com/acme/demo/issues/901): Race condition in `Enforcement`.\n  Статус: hypothesis.\n  Доводы за: reproduced in log.\n  Доводы против: single trace observed.\n  Проверка для верификации: replay concurrent hook calls under lock logging.\n  Оценка: 70%.\n- **H-2** (https://github.com/acme/demo/issues/901): Stale cache entry.\n  Статус: unverified_check.\n  Доводы за: cache file existed.\n  Доводы против: hash matched.\n  Проверка для верификации: compare cache hash before and after write.\n  Оценка: 25%.\n\n### 1.4. Виновник\n\nIntroduced in prior commit; escaped unit tests because mixed turn was fatigued; Journal intact.\n{extra}'
# @used-by :meth:`TriageSplitAndRegressionGenealogyTests.test_03a_triage_locks_issue_first_seeding_child_and_inheritance_while_preserving_fetch()`
# @used-by :meth:`TriageSplitAndRegressionGenealogyTests.test_03b_triage_locks_direct_and_child_commits_until_parent_upgraded()`
def _seed_triage_and_child(ws: Path, *, upgraded: bool=False) -> tuple[Path, dict, dict]:
	rec901 = _triage_issue_record(901, upgraded=upgraded)
	ev_p = _write_json(ws / '\ua616/KB/Evidence/GitHub/acme__demo/issue-901.json', rec901)
	child_rec = {'url': 'https://github.com/acme/demo/issues/902', 'html_url': 'https://github.com/acme/demo/issues/902', 'repo': 'acme/demo', 'kind': 'issue', 'number': 902, 'issue_number': 902, 'id': 1902, 'title': 'Child fix', 'state': 'open', 'parent_number': 901, 'body': f"Parent: {rec901['html_url']}\n\nFix child.\n"}
	_write_json(ws / '\ua616/KB/Evidence/GitHub/acme__demo/issue-902.json', child_rec)
	return (ev_p, rec901, child_rec)
# @used-by :meth:`TriageSplitAndRegressionGenealogyTests.test_01_triage_policy_canonical_markers_upgrade_and_live_sidecar_fatigue()`
# @used-by :meth:`TriageSplitAndRegressionGenealogyTests.test_02a_mixed_turn_and_builders_enforce_fatigue_and_skip_arch_receipts()`
# @used-by :meth:`TriageSplitAndRegressionGenealogyTests.test_02b_linter_lint_runner_and_service_readback_admit_triage_only_when_fatigued()`
# @used-by :meth:`TriageSplitAndRegressionGenealogyTests.test_03a_triage_locks_issue_first_seeding_child_and_inheritance_while_preserving_fetch()`
# @used-by :meth:`TriageSplitAndRegressionGenealogyTests.test_03b_triage_locks_direct_and_child_commits_until_parent_upgraded()`
# @used-by :meth:`TriageSplitAndRegressionGenealogyTests.test_04_labels_defect_only_genealogy_and_zero_subprocess_sibling_clustering()`
def _seed_workspace(tmp: Path, *, fatigued: str='none') -> tuple[Path, Path, dict]:
	ws = tmp / 'ws'
	repo = _init_git_repo(ws / '\u2c0f/\u227b/\u2655/\u26ef')
	tdir = ws / '\ua616/data/turns'
	turn_state = {'key': _TURN_KEY, 'status': 'open', 'role': 'primary', 'platform': 'antigravity', 'conversation_id': _CID, 'requests': [{'text': 'Implement feature'}], 'compaction_check': {'occurred': False, 'checkpoint_steps': []}, 'delegation_check': {'tool_step_count': 12}}
	_write_json(tdir / f'{_TURN_KEY}.json', turn_state)
	if 'budget' == fatigued:
		_write_json(tdir / f'{_TURN_KEY}-budget.json', {'conversation_id': _CID, 'turn_key': _TURN_KEY, 'tool_step_count': 80})
	elif 'checkpoint' == fatigued:
		_write_json(tdir / f'{_TURN_KEY}-checkpoint-recovery.json', {'turn_key': _TURN_KEY, 'covered_checkpoint_step': 154, 'checkpoint_steps': [154]})
	return (ws, repo, turn_state)
# @used-by :func:`_seed_triage_and_child()`
# @used-by :meth:`TriageSplitAndRegressionGenealogyTests.test_01_triage_policy_canonical_markers_upgrade_and_live_sidecar_fatigue()`
# @used-by :meth:`TriageSplitAndRegressionGenealogyTests.test_02a_mixed_turn_and_builders_enforce_fatigue_and_skip_arch_receipts()`
# @used-by :meth:`TriageSplitAndRegressionGenealogyTests.test_02b_linter_lint_runner_and_service_readback_admit_triage_only_when_fatigued()`
# @used-by :meth:`TriageSplitAndRegressionGenealogyTests.test_03a_triage_locks_issue_first_seeding_child_and_inheritance_while_preserving_fetch()`
# @used-by :meth:`TriageSplitAndRegressionGenealogyTests.test_03b_triage_locks_direct_and_child_commits_until_parent_upgraded()`
# @used-by :meth:`TriageSplitAndRegressionGenealogyTests.test_04_labels_defect_only_genealogy_and_zero_subprocess_sibling_clustering()`
def _triage_issue_record(num: int, *, repo: str='acme/demo', upgraded: bool=False, labels: list[str] | None=None, title: str='Fix collateral PreToolUse Enforcement pipeline bug') -> dict:
	arch_block = '\n\n## Architecture (Software Design Patterns)\n\n- **Pattern:** Proxy  \n- **Category:** Structural  \n- **Intent:** Encapsulate boundary checks.  \n- **Participants:** `scripts/Df/Harness/Arch/Enforcement.py` (`Enforcement`).  \n- **Collaboration:** Delegates checks cleanly.  \n- **Consequences:** Isolates policy changes.  \n' if upgraded else ''
	status_line = '' if upgraded else 'Status: triage_only\n\n'
	body = f'```json\n{{\n\t"Trace": {{"Conversation": "{_CID}"}}\n}}\n```\n\n{status_line}## Problem\n\nObserved `PreToolUse` `Enforcement` failure in `scripts/Df/Harness/Arch/Enforcement.py` pipeline.{arch_block}\n'
	rec = {'url': f'https://github.com/{repo}/issues/{num}', 'html_url': f'https://github.com/{repo}/issues/{num}', 'repo': repo, 'kind': 'issue', 'number': num, 'issue_number': num, 'id': 1000 + num, 'title': title, 'state': 'open', 'body': body}
	if labels:
		rec['labels'] = list(labels)
	return rec
# @used-by :func:`_seed_triage_and_child()`
# @used-by :func:`_seed_workspace()`
# @used-by :meth:`TriageSplitAndRegressionGenealogyTests.test_02a_mixed_turn_and_builders_enforce_fatigue_and_skip_arch_receipts()`
# @used-by :meth:`TriageSplitAndRegressionGenealogyTests.test_03a_triage_locks_issue_first_seeding_child_and_inheritance_while_preserving_fetch()`
# @used-by :meth:`TriageSplitAndRegressionGenealogyTests.test_03b_triage_locks_direct_and_child_commits_until_parent_upgraded()`
# @used-by :meth:`TriageSplitAndRegressionGenealogyTests.test_04_labels_defect_only_genealogy_and_zero_subprocess_sibling_clustering()`
def _write_json(path: Path, payload: dict) -> Path:
	path.parent.mkdir(parents=True, exist_ok=True)
	path.write_text(json.dumps(payload, ensure_ascii=False, indent='\t') + '\n', encoding='utf-8')
	return path
class TriageSplitAndRegressionGenealogyTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_triage_policy_canonical_markers_upgrade_and_live_sidecar_fatigue(self) -> None:
		from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
		self.assertTrue(TriageIssuePolicy.is_triage_only_text('Status: triage_only\n\n## Problem\n\nFailure.'))
		self.assertTrue(TriageIssuePolicy.is_triage_only_text('```json\n{\n\t"Mode": "triage_only"\n}\n```\n\n## Problem\n'))
		self.assertFalse(TriageIssuePolicy.is_triage_only_text('Status: triage_only\n\n## Architecture (Software Design Patterns)\n\n- **Pattern:** Proxy\n'))
		self.assertTrue(TriageIssuePolicy.is_triage_only_record(_triage_issue_record(901, upgraded=False)))
		self.assertFalse(TriageIssuePolicy.is_triage_only_record(_triage_issue_record(901, upgraded=True)))
		with tempfile.TemporaryDirectory() as td:
			ws_fresh, _, st_fresh = _seed_workspace(Path(td) / 'fresh', fatigued='none')
			ws_bud, _, st_bud = _seed_workspace(Path(td) / 'bud', fatigued='budget')
			ws_cp, _, st_cp = _seed_workspace(Path(td) / 'cp', fatigued='checkpoint')
			self.assertFalse(TriageIssuePolicy.is_fatigued_turn(ws_fresh, st_fresh))
			self.assertFalse(TriageIssuePolicy.is_fatigued_for_workspace(ws_fresh, conversation_id=_CID))
			self.assertTrue(TriageIssuePolicy.is_fatigued_turn(ws_bud, st_bud))
			self.assertTrue(TriageIssuePolicy.is_fatigued_for_workspace(ws_bud, conversation_id=_CID))
			self.assertTrue(TriageIssuePolicy.is_fatigued_turn(ws_cp, st_cp))
			self.assertTrue(TriageIssuePolicy.is_fatigued_for_workspace(ws_cp, conversation_id=_CID))
	# @used-by :mod:`unittest`
	def test_02a_mixed_turn_and_builders_enforce_fatigue_and_skip_arch_receipts(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			ws_fresh, _, st_fresh = _seed_workspace(Path(td) / 'fresh', fatigued='none')
			ws_fat, _, st_fat = _seed_workspace(Path(td) / 'fat', fatigued='budget')
			rec = _triage_issue_record(901, upgraded=False)
			url = rec['html_url']
			for ws in (ws_fresh, ws_fat):
				_write_json(ws / '\ua616/KB/Evidence/GitHub/acme__demo/issue-901.json', rec)
			st_fresh['github_issues'] = {url: {'repo': 'acme/demo', 'number': 901, 'url': url, 'state': 'open', 'last_action': 'create', 'actions': ['create']}}
			st_fat['github_issues'] = dict(st_fresh['github_issues'])
			md = _mixed_triage_markdown(url, include_solutions=False)
			fresh_errs = DfAnalysisValidator(md, mode='auto', turn_context={'root': ws_fresh, 'turn_state': st_fresh}).validate(include_scatter_banner=False)
			self.assertTrue(any(('TRIAGE_ONLY_NOT_FATIGUED' in e for e in fresh_errs)), fresh_errs)
			self.assertEqual([], DfAnalysisValidator(md, mode='auto', turn_context={'root': ws_fat, 'turn_state': st_fat}).validate(include_scatter_banner=False))
			env = {'ANTIGRAVITY_CONVERSATION_ID': _CID}
			with self.assertRaises(ValueError):
				Builders.build_problem(issue_url=url, project_root=ws_fresh, env=env, mode='triage_only')
			self.assertEqual('triage_only', Builders.build_problem(issue_url=url, project_root=ws_fat, env=env, mode='triage_only').get('Mode'))
			self.assertFalse(TriggerClassifier.classify_markdown(md, is_issue=False, is_parent_issue=False, workspace_root=ws_fat)['triggered'])
			self.assertTrue(Evaluator().evaluate_response(ws_fat, None, md, conversation_id=_CID)['verified'])
			self.assertEqual([], ResponseUnitDigestSpecification.extract_units(md, workspace_root=ws_fat)['unit_details'])
			self.assertTrue(TriggerClassifier.classify_markdown(_mixed_triage_markdown(url, include_solutions=True), is_issue=False, is_parent_issue=False, workspace_root=ws_fat)['triggered'])
	# @used-by :mod:`unittest`
	def test_02b_linter_lint_runner_and_service_readback_admit_triage_only_when_fatigued(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			ws_fresh, _, _ = _seed_workspace(Path(td) / 'fresh', fatigued='none')
			ws_fat, _, _ = _seed_workspace(Path(td) / 'fat', fatigued='checkpoint')
			rec = _triage_issue_record(901, upgraded=False)
			triage_body, url = (rec['body'], rec['html_url'])
			body_f = Path(td) / 'triage.md'
			body_f.write_text(triage_body, encoding='utf-8')
			self.assertTrue(any(('TRIAGE_ONLY_NOT_FATIGUED' == e['code'] for e in Linter().lint(triage_body, workspace_root=ws_fresh, allow_triage_only=False))))
			self.assertEqual([], [e for e in Linter().lint(triage_body, workspace_root=ws_fat, allow_triage_only=True) if 'TRIAGE' in e['code'] or 'MISSING_PATTERN' in e['code']])
			with mock.patch('Df.Harness.Issue.IssueLintRunner.dump_json'):
				rc_fresh = IssueLintRunner(Linter(), argparse.Namespace(title='Fix Enforcement bug', title_file=None, body_file=str(body_f), repo='acme/demo', parent=None, target_locale='en-US', project_root=str(ws_fresh), conversation=_CID)).run()
				rc_fat = IssueLintRunner(Linter(), argparse.Namespace(title='Fix Enforcement bug', title_file=None, body_file=str(body_f), repo='acme/demo', parent=None, target_locale='en-US', project_root=str(ws_fat), conversation=_CID)).run()
			self.assertEqual((2, 0), (rc_fresh, rc_fat))
			dumped: list[dict] = []
			fetched_obj = {'number': 901, 'id': 1901, 'title': 'Fix Enforcement bug', 'body': triage_body, 'state': 'open', 'html_url': url}
			svc_fat = Service(api_fn=lambda ep, method='GET', payload=None, paginate=False: fetched_obj, conversation_id=_CID)
			# 2026-12-22 "Supersede deleted-worktree code_diff findings on same-issue approved receipts": https://github.com/dmitry-ai/harness/issues/829
			prev_v, prev_d = (Service._Service__verify_fn, Service._Service__dump_fn)
			Service.bind_runtime_hooks(verify_fn=prev_v, dump_fn=dumped.append)
			try:
				rc_mut = svc_fat.run_verified_mutation(action='create', repo='acme/demo', consumable=[], target_locale='en-US', container_text=None, expected_title='Fix Enforcement bug', expected_body=triage_body, write_fn=lambda: 901, read_fn=lambda _n: fetched_obj, kind='issue', id_key='number', consume_input=False, project_root=ws_fat, parent_number=None)
			finally:
				Service.bind_runtime_hooks(verify_fn=prev_v, dump_fn=prev_d)
			self.assertEqual(0, rc_mut, dumped)
	# @used-by :mod:`unittest`
	def test_03a_triage_locks_issue_first_seeding_child_and_inheritance_while_preserving_fetch(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			ws, repo, st = _seed_workspace(Path(td) / 'ws', fatigued='budget')
			ev_p, rec901, child_rec = _seed_triage_and_child(ws, upgraded=False)
			url901 = rec901['html_url']
			svc = Service(api_fn=lambda ep, method='GET', payload=None, paginate=False: child_rec if ep.endswith('/902') else rec901, conversation_id=_CID)
			with mock.patch('Df.Harness.Issue.IssueFetcher.dump_json'):
				self.assertEqual(0, IssueFetcher(svc, argparse.Namespace(repo='acme/demo', issue=902, project_root=str(ws), conversation=_CID)).fetch())
			with self.assertRaises(ValueError) as ctx_parent:
				svc.verify_and_persist_parent_issue([], 'acme/demo', 901, project_root=ws, require_open=True, require_design_ready=True)
			self.assertIn('TRIAGE_ONLY_LOCK', str(ctx_parent.exception))
			ev_create = [{'kind': 'issue_action', 'step': 1, 'action': 'create', 'repo': 'acme/demo', 'number': 901, 'url': url901, 'state': 'open'}]
			ev_write = {'kind': 'code_write', 'step': 2, 'path': str(repo / 'scripts/app.py'), 'rel_path': 'scripts/app.py', 'repo_root': str(repo), 'repo_slug': 'acme/demo', 'classification': 'production'}
			self.assertTrue(IssueFirstEvaluator(ev_create, project_root=ws).evaluate()['verified'])
			self.assertFalse(IssueFirstEvaluator([*ev_create, ev_write], project_root=ws).evaluate()['verified'])
			self.assertFalse(IssueFirstEvaluator([ev_write], requests=[{'text': f'Work on {url901}'}], project_root=ws).evaluate()['verified'])
			self.assertFalse(IssueFirstEvaluator([{'kind': 'issue_action', 'step': 1, 'action': 'create', 'repo': 'acme/demo', 'number': 902, 'parent_number': 901, 'url': child_rec['html_url'], 'state': 'open'}], project_root=ws).evaluate()['verified'])
			st['github_issues'] = {url901: {'repo': 'acme/demo', 'number': 901, 'url': url901, 'state': 'open', 'last_action': 'create', 'actions': ['create']}}
			_write_json(ws / f'\ua616/data/turns/{_TURN_KEY}.json', st)
			inh = IssueFirstInheritor({'conversationId': _SUB_CID, 'parentConversationId': _CID, 'isSubagent': True}, {'repo_root': str(repo), 'repo_slug': 'acme/demo', 'rel_path': 'scripts/app.py'}, ws, None)
			self.assertFalse(inh.has_inherited_open_parent())
			_write_json(ev_p, _triage_issue_record(901, upgraded=True))
			self.assertTrue(IssueFirstEvaluator([*ev_create, ev_write], project_root=ws).evaluate()['verified'])
			self.assertTrue(inh.has_inherited_open_parent())
	# @used-by :mod:`unittest`
	def test_03b_triage_locks_direct_and_child_commits_until_parent_upgraded(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			ws, repo, _ = _seed_workspace(Path(td) / 'ws', fatigued='budget')
			ev_p, rec901, child_rec = _seed_triage_and_child(ws, upgraded=False)
			url901, url902 = (rec901['html_url'], child_rec['html_url'])
			f_mod = repo / 'scripts/mod.py'
			f_mod.parent.mkdir(parents=True, exist_ok=True)
			f_mod.write_text(f'# 2026-12-07 "Fix": {url901}\nx = 1\n', encoding='utf-8')
			gate = RepoGate(repo)
			with self.assertRaises(ValueError) as ctx_c1:
				IssueWorkflowVerifier(gate).verify(['scripts/mod.py'], message=url901)
			self.assertIn('triage_only', str(ctx_c1.exception).lower())
			f_mod.write_text(f'# 2026-12-07 "Child": {url902}\nx = 2\n', encoding='utf-8')
			with self.assertRaises(ValueError) as ctx_c2:
				IssueWorkflowVerifier(gate).verify(['scripts/mod.py'], message=url902)
			self.assertIn('triage_only', str(ctx_c2.exception).lower())
			_write_json(ev_p, _triage_issue_record(901, upgraded=True))
			IssueWorkflowVerifier(gate).verify(['scripts/mod.py'], message=url902)
	# @used-by :mod:`unittest`
	def test_04_labels_defect_only_genealogy_and_zero_subprocess_sibling_clustering(self) -> None:
		from Df.Harness.Arch.RegressionGenealogySpecification import RegressionGenealogySpecification
		self.assertEqual('feature', RegressionGenealogySpecification.classify_issue_kind('Move repository and grounding subsystems into single-class modules'))
		self.assertEqual('feature', RegressionGenealogySpecification.classify_issue_kind('Reorganize Harness scripts into Mage2Pro modules', labels=['refactor']))
		self.assertEqual('defect', RegressionGenealogySpecification.classify_issue_kind('Fix regex false positive on Windows PowerShell flags'))
		self.assertEqual('defect', RegressionGenealogySpecification.classify_issue_kind('Adjust hook policy', labels=['bug']))
		with tempfile.TemporaryDirectory() as td:
			ws, repo, _ = _seed_workspace(Path(td) / 'ws', fatigued='none')
			saved_path = EvidenceWorkspace().persist_issue_evidence([], 'acme/demo', {'number': 701, 'id': 1701, 'html_url': 'https://github.com/acme/demo/issues/701', 'title': 'Adjust parser behavior', 'state': 'open', 'body': 'Touched scripts/Df/Harness/Arch/Foo.py with regex powershell quoting.', 'labels': [{'name': 'Bug'}, {'name': 'Regression'}]}, kind='issue', action='create', project_root=ws, conversation_id=_CID)
			self.assertEqual(['bug', 'regression'], json.loads(Path(saved_path).read_text(encoding='utf-8')).get('labels'))
			feat_src = '# 2026-11-26 "Move subsystems": https://github.com/acme/demo/issues/10\n# 2026-11-27 "Reorganize scripts": https://github.com/acme/demo/issues/11\n# 2026-11-28 "Implement caching": https://github.com/acme/demo/issues/12\nclass CleanFeature:\n\tdef run(self):\n\t\treturn 1\n'
			self.assertFalse(RegressionGenealogySpecification.evaluate_code_change('scripts/Df/Harness/Clean/CleanFeature.py', feat_src, feat_src + '\t\t# noop\n', repo_root=repo, workspace_root=ws)['escalated'])
			def_src = '# 2026-11-26 "Fix regex bypass": https://github.com/acme/demo/issues/20\n# 2026-11-27 "Prevent quoting deadlock": https://github.com/acme/demo/issues/21\nclass RepeatDefect:\n\tdef run(self):\n\t\treturn 1\n'
			def_file = repo / 'scripts/Df/Harness/Parser/RepeatDefect.py'
			def_file.parent.mkdir(parents=True, exist_ok=True)
			def_file.write_text(def_src, encoding='utf-8')
			self.assertTrue(RegressionGenealogySpecification.evaluate_code_change('scripts/Df/Harness/Parser/RepeatDefect.py', def_src, def_src.replace('return 1', 'return 2'), repo_root=repo, workspace_root=ws)['escalated'])
			with mock.patch('subprocess.run', side_effect=AssertionError('zero subprocesses allowed')):
				self.assertTrue(TriggerClassifier().classify_code_change('scripts/Df/Harness/Parser/RepeatDefect.py', def_src, def_src.replace('return 1', 'return 2'), repo_root=repo, workspace_root=ws)['triggered'])
			_write_json(ws / '\ua616/KB/Evidence/GitHub/acme__demo/issue-702.json', _triage_issue_record(702, title='Fix second regex powershell quoting bug in scripts/Df/Harness/Arch/Bar.py'))
			with mock.patch('subprocess.run', side_effect=AssertionError('zero subprocesses allowed')):
				self.assertTrue(RegressionGenealogySpecification.find_sibling_clusters(ws, target_paths=('scripts/Df/Harness/Arch/Baz.py',), text='Patch regex powershell quoting in scripts/Df/Harness/Arch/Baz.py')['escalated'])
			idiom_issue = '## Problem\n\nPatch `scripts/Df/Harness/Parser/RepeatDefect.py` again.\n\n## Architecture (Software Design Patterns)\n\n- **idiom_exception:** Interpreter\n- **Native Construct:** Python regex function\n- **Rationale:** Small regex helper avoids GoF class boilerplate for parsing.\n- **Participants:** `scripts/Df/Harness/Parser/RepeatDefect.py`\n'
			self.assertTrue(any(('REGRESSION_IDIOM_BYPASS_FORBIDDEN' == e['code'] for e in Linter().lint(idiom_issue, workspace_root=ws))))
			self.assertEqual((True, True), MarkdownArchProposalSpecification.evaluate_sections(['#### M-1\n\nPatch regex in `scripts/Df/Harness/Parser/RepeatDefect.py`.\n'], lambda _s: ['code_file'], is_issue=False, regression_escalated=True))
			pre_err = Enforcement.evaluate_pre_tool_use('edit_file', {'Path': str(def_file), 'Target': 'return 1', 'Replacement': 'return 2'}, {'cwd': str(ws), 'enforce_arch_audit': True, 'conversationId': _CID})
			self.assertIn('ARCH-AUDIT-GATE', pre_err or '')
if '__main__' == __name__:
	unittest.main()
