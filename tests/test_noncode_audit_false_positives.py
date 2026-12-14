# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Scope TriggerClassifier and TurnAuditor to workspace repos and guard RepoLinkResolver OSError": https://github.com/dmitry-ai/harness/issues/443
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.Arch.Evaluator import Evaluator
from Df.Harness.Arch.ResponseUnitDigestSpecification import ResponseUnitDigestSpecification
from Df.Harness.Arch.ReviewStore import ReviewStore
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
from Df.Harness.Gate.RepoLinkResolver import RepoLinkResolver
from Df.Harness.Issue.DiagnosticRepoScopeSpecification import DiagnosticRepoScopeSpecification
from Df.Harness.Issue.ProblemBlockTargetResolver import ProblemBlockTargetResolver
from Df.Harness.Issue.Linter import Linter
from Df.Harness.Issue.Service import Service
from Df.Harness.Issue.TurnAuditor import TurnAuditor
from agent_tools import github_issue
from agent_tools.arch.triggers import classify_markdown_arch_trigger
from agent_tools.issues.linter import _check_arch_policy
# @used-by :func:`_seed_workspace()`
# @used-by :meth:`NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_isolates_shared_leaf_names_and_non_meta_json()`
# @used-by :meth:`NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_matches_subdir_worktree_and_v2_root_source_paths()`
# @used-by :meth:`NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_reuses_canonical_doc5_ast_and_fences()`
# @used-by :meth:`NonCodeAuditFalsePositivesTests.test_turn_auditor_scopes_doc5_problem_filing_to_implicated_repos_in_multirepo_workspace()`
def _git(repo: Path, *args: str) -> None:
	subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
# @used-by :meth:`NonCodeAuditFalsePositivesTests.test_host_os_audit_does_not_trigger_arch_or_turn_auditor_while_real_repo_defects_still_do()`
def _host_os_audit_markdown() -> str:
	return (
		'# Host Python Audit\n'
		'## 1. Standalone Installs\n'
		'Hooks in [hooks.json](https://github.com/acme/demo/blob/2026-11-28/platforms/antigravity/hooks.json#L9) call `python`.  \n'
		'Notepad++ plugin uses [SetFontSize.py](file:///C:/Users/tester/AppData/Roaming/Notepad++/plugins/config/PythonScript/scripts/SetFontSize.py).  \n'
		'Windows registry (`реестр`) lists Python 3.13 and Python 3.11.  \n'
		'## 2. Hypotheses\n'
		'### H-1: Side-by-side Chocolatey installs left stale runtimes in PATH\n'
		'Registry entries and WindowsApps aliases conflict with `python3`.  \n'
		'### H-2: Old scripts still invoke Python 3.11 via PATH\n'
		'No package in `C:\\tools\\python\\3.11` is actively imported.  \n'
		'## 3. Rationalization Methods\n'
		'### M-1: Consolidate host PATH on C:\\Python313\n'
		'Remove stale registry (`реестр`) entries, leave `Notepad++/plugins/PythonScript/scripts/SetFontSize.py` untouched, and verify `harness.py run-tests` and Antigravity `хуки` pass.  \n'
		'### M-2: Remove only Python 3.11 from host PATH\n'
		'Keep `C:\\Python312` on disk outside `PATH` for legacy virtualenvs.  \n'
	)
# @used-by :meth:`NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_handles_plain_abs_and_backslash_paths()`
# @used-by :meth:`NonCodeAuditFalsePositivesTests.test_diagnostic_repo_scope_handles_workspace_relative_and_v2_prefixes()`
# @used-by :meth:`NonCodeAuditFalsePositivesTests.test_host_os_audit_does_not_trigger_arch_or_turn_auditor_while_real_repo_defects_still_do()`
# @used-by :meth:`NonCodeAuditFalsePositivesTests.test_issue_linter_service_turn_auditor_and_cli_thread_workspace_root()`
# @used-by :meth:`NonCodeAuditFalsePositivesTests.test_repo_link_resolver_survives_winerror_1920_on_reparse_point()`
# @used-by :meth:`NonCodeAuditFalsePositivesTests.test_response_unit_digest_ignores_external_host_os_section_with_workspace_root()`
# @used-by :meth:`NonCodeAuditFalsePositivesTests.test_trigger_classifier_code_file_prefix_and_uri_matrix()`
def _seed_workspace(base: Path, *, repo_rel: str='code') -> tuple[Path, Path]:
	ws = base / 'ws'
	code = ws / repo_rel
	(ws / '.agents').mkdir(parents=True, exist_ok=True)
	(code / 'scripts/agent_tools').mkdir(parents=True, exist_ok=True)
	(code / 'scripts/agent_tools/router.py').write_text('class Router:\n\tpass\n', encoding='utf-8')
	_git(code, 'init', '-b', 'main')
	_git(code, 'config', 'user.email', 'test@example.com')
	_git(code, 'config', 'user.name', 'Test')
	_git(code, 'remote', 'add', 'origin', 'https://github.com/acme/demo.git')
	_git(code, 'add', '.')
	_git(code, 'commit', '-m', 'init')
	return (ws, code)
class NonCodeAuditFalsePositivesTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_diagnostic_repo_scope_handles_plain_abs_and_backslash_paths(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			ws, code = _seed_workspace(Path(td).resolve())
			spec = DiagnosticRepoScopeSpecification(code, 'acme/demo')
			fake_turn = {'touched_files': [], 'issue_actions': [], 'exec5_violations': []}
			abs_fwd = (code / 'scripts/agent_tools/router.py').as_posix()
			abs_win = abs_fwd.replace('/', '\\')
			for label, ref in (('abs_fwd', abs_fwd), ('abs_win', abs_win), ('rel_win', 'scripts\\agent_tools\\router.py')):
				md = f'# Audit\n1. `H-1` — defect in `{ref}`.\n1. `M-1` — patch scope check.\n'
				self.assertTrue(spec.is_satisfied_by(md), (label, ref))
				lc = TurnAuditor(ws, fake_turn, turn_state={}, response=md).audit()
				self.assertFalse(lc['verified'], (label, lc))
			for ext_ref in ('C:/Users/tester/AppData/Roaming/Notepad++/plugins/PythonScript/scripts/SetFontSize.py', 'C:\\Users\\tester\\AppData\\Roaming\\Notepad++\\plugins\\PythonScript\\scripts\\SetFontSize.py'):
				md_ext = f'# Audit\n1. `H-1` — defect in `{ext_ref}`.\n1. `M-1` — adjust host config.\n'
				self.assertFalse(spec.is_satisfied_by(md_ext), ext_ref)
				lc_ext = TurnAuditor(ws, fake_turn, turn_state={}, response=md_ext).audit()
				self.assertTrue(lc_ext['verified'], lc_ext['violations'])
	# @used-by :mod:`unittest`
	def test_diagnostic_repo_scope_handles_workspace_relative_and_v2_prefixes(self) -> None:
		fake_turn = {'touched_files': [], 'issue_actions': [], 'exec5_violations': []}
		with tempfile.TemporaryDirectory() as td:
			ws, code = _seed_workspace(Path(td).resolve(), repo_rel='code')
			spec = DiagnosticRepoScopeSpecification(code, 'acme/demo', ws_root=ws)
			for ref in ('code/scripts/agent_tools/router.py', 'code\\scripts\\agent_tools\\router.py'):
				md = f'# Audit\n1. `H-1` — defect in `{ref}`.\n1. `M-1` — patch router.\n'
				self.assertTrue(spec.is_satisfied_by(md), ref)
				self.assertFalse(TurnAuditor(ws, fake_turn, turn_state={}, response=md).audit()['verified'], ref)
			for ext_ref in ('Notepad++/plugins/PythonScript/scripts/SetFontSize.py', 'foo/code/scripts/SetFontSize.py', '../scripts/SetFontSize.py'):
				md_ext = f'# Audit\n1. `H-1` — defect in `{ext_ref}`.\n1. `M-1` — adjust host.\n'
				self.assertFalse(spec.is_satisfied_by(md_ext), ext_ref)
				self.assertTrue(TurnAuditor(ws, fake_turn, turn_state={}, response=md_ext).audit()['verified'], ext_ref)
		for v2_rel in ('\u2c0f/\u227b/\u2655/\u26ef', 'Artifacts/\u227b/Deliverables/\u26ef'):
			with tempfile.TemporaryDirectory() as td2:
				ws2, code2 = _seed_workspace(Path(td2).resolve(), repo_rel=v2_rel)
				spec2 = DiagnosticRepoScopeSpecification(code2, 'acme/demo', ws_root=ws2)
				v2_win = v2_rel.replace('/', '\\')
				for ref in (f'{v2_rel}/scripts/agent_tools/router.py', f'{v2_win}\\scripts\\agent_tools\\router.py'):
					md2 = f'# Audit\n1. `H-1` — defect in `{ref}`.\n1. `M-1` — patch router.\n'
					self.assertTrue(spec2.is_satisfied_by(md2), ref)
					self.assertFalse(TurnAuditor(ws2, fake_turn, turn_state={}, response=md2).audit()['verified'], ref)
	# @used-by :mod:`unittest`
	def test_host_os_audit_does_not_trigger_arch_or_turn_auditor_while_real_repo_defects_still_do(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			ws, code = _seed_workspace(Path(td).resolve())
			audit_md = _host_os_audit_markdown()
			trig = TriggerClassifier.classify_markdown(audit_md, workspace_root=ws)
			self.assertFalse(trig['triggered'], trig)
			self.assertFalse(trig['significant'], trig)
			self.assertFalse(classify_markdown_arch_trigger(audit_md, workspace_root=ws)['triggered'])
			ev = Evaluator().evaluate_response(ws, {}, audit_md)
			self.assertTrue(ev['verified'], ev)
			fake_turn = {'touched_files': [], 'issue_actions': [], 'exec5_violations': []}
			lc_host = TurnAuditor(ws, fake_turn, turn_state={}, response=audit_md).audit()
			self.assertTrue(lc_host['verified'], lc_host['violations'])
			real_arch = '## M-1. Add router pipeline\nCreate `scripts/agent_tools/router.py` with `class TaskRouter` wired into `PreToolUse` in `gates/__init__.py`.  \n'
			trig_real = TriggerClassifier.classify_markdown(real_arch, workspace_root=ws)
			self.assertTrue(trig_real['triggered'], trig_real)
			self.assertTrue(trig_real['significant'], trig_real)
			real_diag = '# Audit\n1. `H-1` — defect in `scripts/agent_tools/router.py` causes false block.  \n1. `M-1` — update `scripts/agent_tools/router.py` to fix scope check.  \n'
			lc_real = TurnAuditor(ws, fake_turn, turn_state={}, response=real_diag).audit()
			self.assertFalse(lc_real['verified'], lc_real)
			self.assertTrue(any(('acme/demo' in v for v in lc_real['violations'])), lc_real['violations'])
			bare_repo_diag = '# Audit\n1. `H-1` — defect in `router.py` causes false block.  \n1. `M-1` — update `router.py` to fix scope check.  \n'
			lc_bare_repo = TurnAuditor(ws, fake_turn, turn_state={}, response=bare_repo_diag).audit()
			self.assertFalse(lc_bare_repo['verified'], lc_bare_repo)
			self.assertTrue(any(('acme/demo' in v for v in lc_bare_repo['violations'])), lc_bare_repo['violations'])
			bare_ext_diag = '# Audit\n1. `H-1` — defect in `external_plugin.py` breaks host hotkey.  \n1. `M-1` — update `external_plugin.py` outside workspace.  \n'
			lc_bare_ext = TurnAuditor(ws, fake_turn, turn_state={}, response=bare_ext_diag).audit()
			self.assertTrue(lc_bare_ext['verified'], lc_bare_ext['violations'])
			router_uri = (code / 'scripts/agent_tools/router.py').as_posix()
			uri_repo_diag = f'# Audit\n1. `H-1` — defect in [router.py](file:///{router_uri}).  \n1. `M-1` — patch router.  \n'
			lc_uri_repo = TurnAuditor(ws, fake_turn, turn_state={}, response=uri_repo_diag).audit()
			self.assertFalse(lc_uri_repo['verified'], lc_uri_repo)
	# @used-by :mod:`unittest`
	def test_issue_linter_service_turn_auditor_and_cli_thread_workspace_root(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			ws, code = _seed_workspace(Path(td).resolve())
			body = '## Problem\nExternal script `file:///C:/Users/tester/AppData/Roaming/Notepad++/plugins/config/PythonScript/scripts/SetFontSize.py` failed.  \n## Methods\n### M-1: Clean host PATH\nUpdate external `file:///C:/ProgramData/OtherApp/hooks.json` and host `router` entry.  \n'
			no_root_errs = Linter().lint(body, is_title=False, parent_number=None, workspace_root=None)
			self.assertIn('MISSING_ARCH_PATTERN_SPEC', {e['code'] for e in no_root_errs}, no_root_errs)
			ws_uri = (code / 'scripts/agent_tools/router.py').as_posix()
			ws_body = f'## Problem\nWorkspace defect.  \n## Methods\n### M-1: Refactor router\nUpdate `file:///{ws_uri}` and `router` dispatch.  \n'
			ws_errs = Linter().lint(ws_body, is_title=False, parent_number=None, workspace_root=ws)
			self.assertIn('MISSING_ARCH_PATTERN_SPEC', {e['code'] for e in ws_errs}, ws_errs)
			errs = Linter().lint(body, is_title=False, parent_number=None, workspace_root=ws)
			self.assertEqual([], [e for e in errs if 'ARCH' in e['code']], errs)
			self.assertEqual([], [e for e in github_issue.lint_issue_markdown(body, is_title=False, parent_number=None, workspace_root=ws) if 'ARCH' in e['code']])
			direct_out: list[dict] = []
			_check_arch_policy(body, direct_out, workspace_root=ws)
			self.assertEqual([], direct_out)
			body_file = ws / 'issue.md'
			body_file.write_text(body, encoding='utf-8')
			parser = github_issue.build_parser()
			self.assertEqual(2, Service().cmd_lint(parser.parse_args(['lint', '--body-file', str(body_file)])))
			parsed = parser.parse_args(['lint', '--body-file', str(body_file), '--project-root', str(ws)])
			self.assertEqual(str(ws), parsed.project_root)
			self.assertEqual(0, Service().cmd_lint(parsed))
			svc = Service(api_fn=lambda *a, **kw: {'number': 9, 'id': 90, 'html_url': 'https://github.com/acme/demo/issues/9', 'title': 'Clean host PATH', 'body': body, 'state': 'open'})
			rc = svc.run_verified_mutation(action='create', repo='acme/demo', consumable=[], target_locale='en-US', container_text=None, expected_title='Clean host PATH', expected_body=body, write_fn=lambda: 9, read_fn=lambda _n: {'number': 9, 'id': 90, 'html_url': 'https://github.com/acme/demo/issues/9', 'title': 'Clean host PATH', 'body': body, 'state': 'open'}, kind='issue', id_key='number', consume_input=False, project_root=ws)
			self.assertEqual(0, rc)
			ev_dir = ws / '\ua616/KB/Evidence/GitHub/acme__demo'
			ev_dir.mkdir(parents=True, exist_ok=True)
			(ev_dir / 'issue-9.json').write_text(json.dumps({'url': 'https://github.com/acme/demo/issues/9', 'html_url': 'https://github.com/acme/demo/issues/9', 'repo': 'acme/demo', 'number': 9, 'title': 'Clean host PATH', 'body': body, 'state': 'open'}), encoding='utf-8')
			fake_turn = {'touched_files': [], 'issue_actions': [{'url': 'https://github.com/acme/demo/issues/9', 'repo': 'acme/demo', 'number': 9, 'action': 'create', 'state': 'open'}], 'exec5_violations': []}
			lc = TurnAuditor(ws, fake_turn, turn_state={}, response='Filed https://github.com/acme/demo/issues/9.  \n').audit()
			self.assertEqual([], [v for v in lc['violations'] if 'ARCH' in v], lc['violations'])
	# @used-by :mod:`unittest`
	def test_repo_link_resolver_survives_winerror_1920_on_reparse_point(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			alias = base / 'WindowsApps/python.exe'
			alias.parent.mkdir(parents=True, exist_ok=True)
			alias.write_bytes(b'')
			orig_exists, orig_is_dir = (Path.exists, Path.is_dir)
			hits = {'exists': 0, 'is_dir': 0}
			# @used-by :meth:`NonCodeAuditFalsePositivesTests.test_repo_link_resolver_survives_winerror_1920_on_reparse_point()`
			def _boom_exists(self_p: Path) -> bool:
				if self_p in (alias / '.git', alias.parent / '.git'):
					hits['exists'] += 1
					err = OSError('The file cannot be accessed by the system')
					err.winerror = 1920
					raise err
				return orig_exists(self_p)
			# @used-by :meth:`NonCodeAuditFalsePositivesTests.test_repo_link_resolver_survives_winerror_1920_on_reparse_point()`
			def _boom_is_dir(self_p: Path) -> bool:
				if self_p == alias:
					hits['is_dir'] += 1
					err = OSError('The file cannot be accessed by the system')
					err.winerror = 1920
					raise err
				return orig_is_dir(self_p)
			with patch.object(Path, 'is_dir', _boom_is_dir), patch.object(Path, 'exists', _boom_exists):
				self.assertEqual((None, None), RepoLinkResolver.enclosing_github_repo(alias))
			self.assertGreaterEqual(hits['is_dir'], 1)
			self.assertGreaterEqual(hits['exists'], 1)
			ws, code = _seed_workspace(base)
			self.assertEqual((code.resolve(), 'acme/demo'), RepoLinkResolver.enclosing_github_repo(code / 'scripts/agent_tools/router.py'))
			self.assertIsNotNone(ws)
	# @used-by :mod:`unittest`
	def test_response_unit_digest_ignores_external_host_os_section_with_workspace_root(self) -> None:
		conv = 'aaaaaaaa-1111-4111-8111-111111111111'
		reviewer = 'bbbbbbbb-2222-4222-8222-222222222222'
		with tempfile.TemporaryDirectory() as td:
			ws, _ = _seed_workspace(Path(td).resolve())
			(ws / 'rules').mkdir(parents=True, exist_ok=True)
			(ws / 'rules/12-architecture.md').write_text('# Architecture\n', encoding='utf-8')
			arch_sec = '## Target Architecture\nImplement `scripts/agent_tools/router.py` with `class TaskRouter` in `PreToolUse` registry.  \n- **Pattern:** Strategy  \n- **Category:** Behavioral  \n- **Intent:** Dispatch rules cleanly.  \n- **Participants:** `TaskRouter`  \n- **Collaboration:** Delegates rule dispatch.  \n- **Consequences:** Open for extension.  \n'
			host_v1 = '## M-1. Clean host PATH\nInspect external `file:///C:/ProgramData/OtherApp/hooks.json` and host `router` entry v1.  \n'
			host_v2 = '## M-1. Clean host PATH\nInspect external `file:///C:/ProgramData/OtherApp/hooks.json` and host `router` entry v2.  \n'
			resp_v1 = f'{arch_sec}\n{host_v1}'
			resp_v2 = f'{arch_sec}\n{host_v2}'
			units_scoped = ResponseUnitDigestSpecification.extract_units(resp_v1, workspace_root=ws)['leaf_units']
			self.assertEqual(1, len(units_scoped), units_scoped)
			prep = ReviewStore.prepare_package(ws, conv, kind='response', response_text=resp_v1)
			raw = json.dumps({'schema_version': 1, 'review_mode': 'falsifier', 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'result': 'approved', 'summary': 'Approved.', 'pattern_checks': [{'pattern': 'Strategy', 'category': 'Behavioral', 'participants_verified': True, 'overengineering_risk': 'low', 'outcome': 'grounded', 'evidence': 'Checked.'}], 'findings': []}).encode('utf-8')
			ReviewStore(ws, auth_fn=lambda *a, **kw: {'final_response_sha256': hashlib.sha256(raw).hexdigest(), 'proof': 'ok'}).record_review(raw, parent_id=conv, reviewer_id=reviewer)
			ev = Evaluator().evaluate_response(ws, {'conversation_id': conv}, resp_v2)
			self.assertTrue(ev['verified'], ev)
			self.assertTrue(ReviewStore.prepare_package(ws, conv, kind='response', response_text=resp_v2)['cached_approval'])
	# @used-by :mod:`unittest`
	def test_trigger_classifier_code_file_prefix_and_uri_matrix(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			ws, code = _seed_workspace(Path(td).resolve())
			ws_uri = f"file:///{(code / 'scripts/agent_tools/router.py').as_posix()}"
			art_rel = 'Artifacts/\u227b/Deliverables/\u26ef/scripts/foo.py'
			art_uri = f"file:///{(ws / art_rel).as_posix()}"
			wt_rel = '\ua616/data/worktrees/task-443/scripts/agent_tools/router.py'
			wt_uri = f"file:///{(ws / wt_rel).as_posix()}"
			positives = (
				('ws_file_uri', ws_uri, ws),
				('ws_artifacts_uri', art_uri, ws),
				('ws_worktree_uri', wt_uri, ws),
				('ws_worktree_rel', wt_rel, ws),
				('github_blob', 'https://github.com/dmitry-ai/harness/blob/2026-12-02--5/scripts/foo.py', ws),
				('github_blob_monorepo', 'https://github.com/owner/repo/blob/2026-12-02/packages/api/src/router.ts', ws),
				('github_blob_artifacts', f'https://github.com/owner/repo/blob/2026-12-02/{art_rel}', ws),
				('dot_slash', './scripts/foo.py', ws),
				('code_prefix', 'code/scripts/foo.py', ws),
				('harness_prefix', '\u2c0f/\u227b/\u2655/\u26ef/scripts/foo.py', ws),
				('artifacts_prefix', art_rel, ws),
			)
			for label, ref, root in positives:
				md = f'## M-1. Refactor\nUpdate `{ref}` in `router`.\n'
				trig = TriggerClassifier.classify_markdown(md, workspace_root=root)
				self.assertIn('code_file', trig['signals'], (label, trig))
				self.assertTrue(trig['triggered'], (label, trig))
			negatives = (
				'Notepad++/plugins/PythonScript/scripts/SetFontSize.py',
				'<file:///C:/Program Files/Notepad++/plugins/PythonScript/scripts/SetFontSize.py>',
				'../scripts/SetFontSize.py',
				'foo/code/scripts/SetFontSize.py',
				f'foo/{art_rel}',
				f'foo/{wt_rel}',
			)
			for ref in negatives:
				md = f'## M-1. Clean host\nSkip `{ref}` in host `router`.\n'
				for root in (ws, None):
					trig = TriggerClassifier.classify_markdown(md, workspace_root=root)
					self.assertNotIn('code_file', trig['signals'], (ref, root, trig))
					self.assertFalse(trig['triggered'], (ref, root, trig))
	# @used-by :mod:`unittest`
	def test_trigger_classifier_preserves_signals_for_headingless_slices_and_non_m_subsections(self) -> None:
		sl = TriggerClassifier.classify_markdown('Compare options for `arch-auditor`:')
		self.assertFalse(sl['triggered'])
		self.assertIn('subagent_role', sl['signals'])
		sub = TriggerClassifier.classify_markdown('#### Rogue Subsystem\nAdd `scripts/Df/Harness/Arch/Rogue.py` with `class Rogue` and `PreToolUse`.\n')
		self.assertFalse(sub['triggered'])
		self.assertTrue({'code_file', 'class_decl', 'hook_registry', 'subsystem_noun'}.issubset(set(sub['signals'])), sub)
	# 2026-12-13 "Scope TurnAuditor DOC-5 diagnostic filing to implicated workspace repositories": https://github.com/dmitry-ai/harness/issues/704
	# @used-by :mod:`unittest`
	def test_turn_auditor_scopes_doc5_problem_filing_to_implicated_repos_in_multirepo_workspace(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			ws = Path(td).resolve() / 'ws'
			repo_a = ws / 'repos/repo_a'
			repo_b = ws / 'repos/repo_b'
			for repo, slug in ((repo_a, 'acme/repo-a'), (repo_b, 'acme/repo-b')):
				(repo / 'scripts').mkdir(parents=True, exist_ok=True)
				(repo / 'scripts/worker.py').write_text('def run():\n\treturn 1\n', encoding='utf-8')
				_git(repo, 'init', '-b', 'main')
				_git(repo, 'config', 'user.email', 'test@example.com')
				_git(repo, 'config', 'user.name', 'Test')
				_git(repo, 'remote', 'add', 'origin', f'https://github.com/{slug}.git')
				_git(repo, 'add', '.')
				_git(repo, 'commit', '-m', 'init')
			(ws / '\ua616').mkdir(parents=True, exist_ok=True)
			(ws / '\ua616/paths.json').write_text(json.dumps({'version': 1, 'fs_version': 2, 'code_repos': [str(repo_a), str(repo_b)]}), encoding='utf-8')
			ev_dir = ws / '\ua616/KB/Evidence/GitHub/acme__repo-a'
			ev_dir.mkdir(parents=True, exist_ok=True)
			(ev_dir / 'issue-1.json').write_text(json.dumps({'url': 'https://github.com/acme/repo-a/issues/1', 'html_url': 'https://github.com/acme/repo-a/issues/1', 'repo': 'acme/repo-a', 'number': 1, 'title': 'Repo A failure', 'body': 'Problem in repo A.', 'state': 'open', 'parent_number': None}), encoding='utf-8')
			fake_turn = {'touched_files': [], 'issue_actions': [{'url': 'https://github.com/acme/repo-a/issues/1', 'repo': 'acme/repo-a', 'number': 1, 'action': 'create', 'state': 'open'}], 'exec5_violations': []}
			meta_a = json.dumps({'Issue': 'https://github.com/acme/repo-a/issues/1', 'Source Project': {'Name': 'repo-a', 'Path': str(repo_a)}}, indent='\t')
			doc5_a = (
				'# \u2160. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\n\n## 1. \u041f\u0440\u043e\u0432\u0435\u0440\u043a\u0430\n\u0421\u043e\u0437\u0434\u0430\u043d https://github.com/acme/repo-a/issues/1.  \n\n'
				'# \u2160\u2160. \u041d\u043e\u0432\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n\n## 1. \u0421\u0431\u043e\u0439 repo-a\n### 1.1. \u041c\u0435\u0442\u0430\u0434\u0430\u043d\u043d\u044b\u0435\n```json\n' + meta_a + '\n```\n'
				'### 1.2. \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435\n\u041e\u0448\u0438\u0431\u043a\u0430.  \n'
				'### 1.3. \u041f\u0440\u0438\u0447\u0438\u043d\u044b\n#### 1.3.1. H-1-1: \u041f\u0440\u0438\u0447\u0438\u043d\u0430 1\n\u0421\u0443\u0442\u044c.  \n#### 1.3.2. H-1-2: \u041f\u0440\u0438\u0447\u0438\u043d\u0430 2\n\u0421\u0443\u0442\u044c.  \n'
				'### 1.4. \u0412\u0438\u043d\u043e\u0432\u043d\u0438\u043a\n\u0418\u0441\u0442\u043e\u0447\u043d\u0438\u043a `acme/repo-a`.  \n'
				'### 1.5. \u0421\u043f\u043e\u0441\u043e\u0431\u044b \u0443\u0441\u0442\u0440\u0430\u043d\u0435\u043d\u0438\u044f\n#### 1.5.1. M-1-1: \u0420\u0435\u0448\u0435\u043d\u0438\u0435 1\n\u0421\u0443\u0442\u044c.  \n#### 1.5.2. M-1-2: \u0420\u0435\u0448\u0435\u043d\u0438\u0435 2\n\u0421\u0443\u0442\u044c.  \n'
				'### 1.6. \u0420\u0435\u043a\u043e\u043c\u0435\u043d\u0434\u0443\u0435\u043c\u044b\u0439 \u043f\u043b\u0430\u043d \u0443\u0441\u0442\u0440\u0430\u043d\u0435\u043d\u0438\u044f\n\u041f\u043b\u0430\u043d.  \n'
			)
			aud_ok = TurnAuditor(ws, fake_turn, turn_state={}, response=doc5_a).audit()
			self.assertTrue(aud_ok['verified'], aud_ok['violations'])
			# 2026-12-14 "Implement single-pass ProblemBlockTargetResolver with section-scoped AST subtraction": https://github.com/dmitry-ai/harness/issues/721
			doc5_scoped = doc5_a.replace('#### 1.3.1. H-1-1: \u041f\u0440\u0438\u0447\u0438\u043d\u0430 1\n\u0421\u0443\u0442\u044c.  \n', '#### 1.3.1. H-1-1: \u041f\u0440\u0438\u0447\u0438\u043d\u0430 1\n\u0421\u0443\u0442\u044c \u0432 `worker.py`.  \n')
			aud_scoped = TurnAuditor(ws, fake_turn, turn_state={}, response=doc5_scoped).audit()
			self.assertTrue(aud_scoped['verified'], aud_scoped['violations'])
			doc5_both = doc5_a.replace('## 1. \u041f\u0440\u043e\u0432\u0435\u0440\u043a\u0430\n\u0421\u043e\u0437\u0434\u0430\u043d https://github.com/acme/repo-a/issues/1.  \n', '## 1. \u041f\u0440\u043e\u0432\u0435\u0440\u043a\u0430\n\u0421\u043e\u0437\u0434\u0430\u043d https://github.com/acme/repo-a/issues/1.  \n### 1.1. H-2: \u0421\u0431\u043e\u0439 \u0432 `repos/repo_b/scripts/worker.py`\n\u041f\u0440\u0438\u0447\u0438\u043d\u0430.  \n### 1.2. M-2: \u041f\u0430\u0442\u0447 `repos/repo_b/scripts/worker.py`\n\u041c\u0435\u0442\u043e\u0434.  \n')
			aud_b = TurnAuditor(ws, fake_turn, turn_state={}, response=doc5_both).audit()
			self.assertFalse(aud_b['verified'], aud_b)
			self.assertTrue(any(('acme/repo-b' in v for v in aud_b['violations'])), aud_b['violations'])
	# 2026-12-13 "Scope TurnAuditor DOC-5 diagnostic filing to implicated workspace repositories": https://github.com/dmitry-ai/harness/issues/704
	# @used-by :mod:`unittest`
	def test_diagnostic_repo_scope_isolates_shared_leaf_names_and_non_meta_json(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			ws = Path(td).resolve() / 'ws'
			leaf_a = ws / 'grp_a/shared'
			leaf_b = ws / 'grp_b/shared'
			for repo in (leaf_a, leaf_b):
				repo.mkdir(parents=True, exist_ok=True)
				_git(repo, 'init', '-b', 'main')
			meta_a = json.dumps({'Issue': 'https://github.com/org-a/shared/issues/1', 'Source Project': {'Name': 'shared', 'Path': str(leaf_a)}}, indent='\t')
			quoted_b = json.dumps({'Issue': 'https://github.com/org-b/shared/issues/9', 'Source Project': {'Name': 'shared', 'Path': str(leaf_b)}}, indent='\t')
			resp = f'# \u2160\u2160. \u041d\u043e\u0432\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n\n## 1. \u0421\u0431\u043e\u0439\n### 1.1. \u041c\u0435\u0442\u0430\u0434\u0430\u043d\u043d\u044b\u0435\n```json\n{meta_a}\n```\n### 1.2. \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435\n```json\n{quoted_b}\n```\n'
			self.assertTrue(ProblemBlockTargetResolver(resp, {leaf_a: 'org-a/shared', leaf_b: 'org-b/shared'}, ws_root=ws).matches_structured_metadata(leaf_a))
			self.assertFalse(ProblemBlockTargetResolver(resp, {leaf_a: 'org-a/shared', leaf_b: 'org-b/shared'}, ws_root=ws).matches_structured_metadata(leaf_b))
			# 2026-12-14 "Implement single-pass ProblemBlockTargetResolver with section-scoped AST subtraction": https://github.com/dmitry-ai/harness/issues/721
			meta_only_name = '# \u2160\u2160. \u041d\u043e\u0432\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n\n## 1. \u0421\u0431\u043e\u0439\n### 1.1. \u041c\u0435\u0442\u0430\u0434\u0430\u043d\u043d\u044b\u0435\n```json\n{"Source Project": {"Name": "shared"}}\n```\n'
			self.assertFalse(ProblemBlockTargetResolver(meta_only_name, {leaf_a: 'org-a/shared', leaf_b: 'org-b/shared'}, ws_root=ws).matches_structured_metadata(leaf_b))
			meta_exact_slug = '# \u2160\u2160. \u041d\u043e\u0432\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n\n## 1. \u0421\u0431\u043e\u0439\n### 1.1. \u041c\u0435\u0442\u0430\u0434\u0430\u043d\u043d\u044b\u0435\n```json\n{"Source Project": {"Name": "org-b/shared"}}\n```\n'
			self.assertTrue(ProblemBlockTargetResolver(meta_exact_slug, {leaf_a: 'org-a/shared', leaf_b: 'org-b/shared'}, ws_root=ws).matches_structured_metadata(leaf_b))
	# 2026-12-13 "Scope TurnAuditor DOC-5 diagnostic filing to implicated workspace repositories": https://github.com/dmitry-ai/harness/issues/704
	# @used-by :mod:`unittest`
	def test_diagnostic_repo_scope_matches_subdir_worktree_and_v2_root_source_paths(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			ws_v2 = base / 'v2_ws'
			v2_code = ws_v2 / '\u2c0f/\u227b/\u2655/\u26ef'
			sub_dir = v2_code / 'scripts/sub'
			sub_dir.mkdir(parents=True, exist_ok=True)
			_git(v2_code, 'init', '-b', 'main')
			_git(v2_code, 'config', 'user.email', 'test@example.com')
			_git(v2_code, 'config', 'user.name', 'Test')
			_git(v2_code, 'remote', 'add', 'origin', 'https://github.com/org-a/v2repo.git')
			(sub_dir / 'm.py').write_text('x = 1\n', encoding='utf-8')
			_git(v2_code, 'add', '.')
			_git(v2_code, 'commit', '-m', 'init')
			wt_dir = ws_v2 / '\ua616/data/worktrees/wt1'
			_git(v2_code, 'worktree', 'add', '-b', 'task/wt1', str(wt_dir))
			sib = base / 'other/v2repo'
			sib.mkdir(parents=True, exist_ok=True)
			_git(sib, 'init', '-b', 'main')
			_git(sib, 'remote', 'add', 'origin', 'https://github.com/org-b/v2repo.git')
			for sp in (sub_dir, wt_dir, ws_v2):
				meta = json.dumps({'Issue': None, 'Source Project': {'Name': 'v2repo', 'Path': str(sp)}}, indent='\t')
				resp = f'# \u2160\u2160. \u041d\u043e\u0432\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n\n## 1. \u0421\u0431\u043e\u0439\n### 1.1. \u041c\u0435\u0442\u0430\u0434\u0430\u043d\u043d\u044b\u0435\n```json\n{meta}\n```\n'
				self.assertTrue(ProblemBlockTargetResolver(resp, {v2_code: 'org-a/v2repo'}, ws_root=ws_v2).matches_structured_metadata(v2_code), sp)
				self.assertFalse(ProblemBlockTargetResolver(resp, {sib: 'org-b/v2repo'}, ws_root=base).matches_structured_metadata(sib), sp)
	# 2026-12-13 "Scope TurnAuditor DOC-5 diagnostic filing to implicated workspace repositories": https://github.com/dmitry-ai/harness/issues/704
	# @used-by :mod:`unittest`
	def test_diagnostic_repo_scope_reuses_canonical_doc5_ast_and_fences(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			ws = Path(td).resolve() / 'ws'
			repo_a, repo_b = (ws / 'a', ws / 'b')
			for repo, slug in ((repo_a, 'org-a/ra'), (repo_b, 'org-b/rb')):
				repo.mkdir(parents=True, exist_ok=True)
				_git(repo, 'init', '-b', 'main')
				_git(repo, 'remote', 'add', 'origin', f'https://github.com/{slug}.git')
			meta_a = json.dumps({'Issue': 'https://github.com/org-a/ra/issues/1', 'Source Project': {'Name': 'ra', 'Path': str(repo_a)}}, indent='\t')
			quoted_b = json.dumps({'Issue': 'https://github.com/org-b/rb/issues/2', 'Source Project': {'Name': 'rb', 'Path': str(repo_b)}}, indent='\t')
			standalone = f'# 1. \u041f\u0440\u043e\u0431\u043b\u0435\u043c\u0430\n## 1.0. \u041c\u0435\u0442\u0430\u0434\u0430\u043d\u043d\u044b\u0435\n```json\n{meta_a}\n```\n## 1.1. \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435\n```json\n{quoted_b}\n```\n'
			self.assertTrue(ProblemBlockTargetResolver(standalone, {repo_a: 'org-a/ra', repo_b: 'org-b/rb'}, ws_root=ws).matches_structured_metadata(repo_a))
			self.assertFalse(ProblemBlockTargetResolver(standalone, {repo_a: 'org-a/ra', repo_b: 'org-b/rb'}, ws_root=ws).matches_structured_metadata(repo_b))
			mixed = (
				f'# \u2160. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\n## 1. \u041e\u0442\u0447\u0451\u0442\n### 1.1. \u041f\u0440\u0438\u043c\u0435\u0440\n```json\n{quoted_b}\n```\n'
				f'# \u2160\u2160. \u041d\u043e\u0432\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n## 2.1. \u0421\u0431\u043e\u0439\n### 2.1.1. \u041c\u0435\u0442\u0430\u0434\u0430\u043d\u043d\u044b\u0435\n~~~json\n{meta_a}\n~~~\n'
			)
			self.assertTrue(ProblemBlockTargetResolver(mixed, {repo_a: 'org-a/ra', repo_b: 'org-b/rb'}, ws_root=ws).matches_structured_metadata(repo_a))
			self.assertFalse(ProblemBlockTargetResolver(mixed, {repo_a: 'org-a/ra', repo_b: 'org-b/rb'}, ws_root=ws).matches_structured_metadata(repo_b))
			unnumbered = f'# \u2160\u2160. \u041d\u043e\u0432\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n## 1. Failure\n### Metadata\n````json\n{meta_a}\n````\n'
			self.assertTrue(ProblemBlockTargetResolver(unnumbered, {repo_a: 'org-a/ra', repo_b: 'org-b/rb'}, ws_root=ws).matches_structured_metadata(repo_a))
if '__main__' == __name__:
	unittest.main()
