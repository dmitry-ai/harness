# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Implement single-pass ProblemBlockTargetResolver with section-scoped AST subtraction": https://github.com/dmitry-ai/harness/issues/721
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# @used-by :func:`_init_workspace()`
# @used-by :meth:`ProblemBlockTargetResolverTests.test_07_r1_f2_f3_f4_worktree_touched_normalization_legacy_description_and_acyclic_spec()`
def _git(cwd: Path, *args: str) -> None:
	proc = subprocess.run(['git', '-C', str(cwd), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=False, creationflags=_NO_WINDOW)
	if 0 != proc.returncode:
		raise AssertionError(f'git {args} failed: {proc.stdout}\n{proc.stderr}')
# @used-by :meth:`ProblemBlockTargetResolverTests.test_01_case_a_single_repo_external_and_host_os_doc5_blocks()`
# @used-by :meth:`ProblemBlockTargetResolverTests.test_02_case_b_multirepo_bare_py_subtraction_and_hidden_part1_catch()`
# @used-by :meth:`ProblemBlockTargetResolverTests.test_03_gap5_benign_m1_in_part1_and_ambiguous_bare_py_collision()`
# @used-by :meth:`ProblemBlockTargetResolverTests.test_04_unresolved_legacy_retention_exact_owner_repo_and_single_ast_parse()`
# @used-by :meth:`ProblemBlockTargetResolverTests.test_05_standalone_nested_and_flat_doc5_ast_subtraction()`
# @used-by :meth:`ProblemBlockTargetResolverTests.test_06_r1_f1_multirepo_code_container_anti_hijack_and_path_to_name_fallthrough()`
# @used-by :meth:`ProblemBlockTargetResolverTests.test_07_r1_f2_f3_f4_worktree_touched_normalization_legacy_description_and_acyclic_spec()`
def _init_workspace(base: Path, specs: tuple[tuple[str, str, dict[str, str]], ...]) -> tuple[Path, list[Path]]:
	ws = base / 'ws'
	repos: list[Path] = []
	for rel, slug, files in specs:
		repo = ws / rel
		repo.mkdir(parents=True, exist_ok=True)
		for frel, content in files.items():
			fp = repo / frel
			fp.parent.mkdir(parents=True, exist_ok=True)
			fp.write_text(content, encoding='utf-8')
		_git(repo, 'init', '-b', 'main')
		_git(repo, 'config', 'user.email', 'test@example.com')
		_git(repo, 'config', 'user.name', 'Test User')
		_git(repo, 'remote', 'add', 'origin', f'https://github.com/{slug}.git')
		_git(repo, 'add', '.')
		_git(repo, 'commit', '-m', 'init')
		repos.append(repo.resolve())
	(ws / '\ua616').mkdir(parents=True, exist_ok=True)
	(ws / '\ua616/paths.json').write_text(json.dumps({'version': 1, 'fs_version': 2, 'code_repos': [str(r) for r in repos]}), encoding='utf-8')
	return (ws.resolve(), repos)
# @used-by :meth:`ProblemBlockTargetResolverTests.test_02_case_b_multirepo_bare_py_subtraction_and_hidden_part1_catch()`
# @used-by :meth:`ProblemBlockTargetResolverTests.test_03_gap5_benign_m1_in_part1_and_ambiguous_bare_py_collision()`
# @used-by :meth:`ProblemBlockTargetResolverTests.test_04_unresolved_legacy_retention_exact_owner_repo_and_single_ast_parse()`
def _seed_open_issue(ws: Path, slug: str, num: int) -> str:
	url = f'https://github.com/{slug}/issues/{num}'
	ev_dir = ws / '\ua616/KB/Evidence/GitHub' / slug.replace('/', '__')
	ev_dir.mkdir(parents=True, exist_ok=True)
	(ev_dir / f'issue-{num}.json').write_text(json.dumps({'url': url, 'html_url': url, 'repo': slug, 'number': num, 'title': f'Issue {num}', 'body': 'Details.', 'state': 'open', 'parent_number': None}), encoding='utf-8')
	return url
# @used-by :meth:`ProblemBlockTargetResolverTests.test_01_case_a_single_repo_external_and_host_os_doc5_blocks()`
# @used-by :meth:`ProblemBlockTargetResolverTests.test_02_case_b_multirepo_bare_py_subtraction_and_hidden_part1_catch()`
# @used-by :meth:`ProblemBlockTargetResolverTests.test_03_gap5_benign_m1_in_part1_and_ambiguous_bare_py_collision()`
# @used-by :meth:`ProblemBlockTargetResolverTests.test_04_unresolved_legacy_retention_exact_owner_repo_and_single_ast_parse()`
# @used-by :meth:`ProblemBlockTargetResolverTests.test_06_r1_f1_multirepo_code_container_anti_hijack_and_path_to_name_fallthrough()`
def _mixed_doc(part1_body: str, blocks: list[tuple[str, dict | None, str]]) -> str:
	parts = [f'# \u2160. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\n\n{part1_body}\n\n# \u2160\u2160. \u041d\u043e\u0432\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n']
	for idx, (title, meta, cause_body) in enumerate(blocks, 1):
		m_txt = f'```json\n{json.dumps(meta, indent=chr(9))}\n```\n' if None is not meta else 'No structured json metadata.\n'
		parts.append(f'## {idx}. {title}\n### {idx}.1. \u041c\u0435\u0442\u0430\u0434\u0430\u043d\u043d\u044b\u0435\n{m_txt}### {idx}.2. \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435\n\u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435.  \n### {idx}.3. \u041f\u0440\u0438\u0447\u0438\u043d\u044b\n#### {idx}.3.1. H-{idx}-1: \u041f\u0440\u0438\u0447\u0438\u043d\u0430\n{cause_body}  \n### {idx}.4. \u0412\u0438\u043d\u043e\u0432\u043d\u0438\u043a\n\u0412\u0438\u043d\u043e\u0432\u043d\u0438\u043a \u0443\u0441\u0442\u0430\u043d\u043e\u0432\u043b\u0435\u043d.  \n### {idx}.5. \u0421\u043f\u043e\u0441\u043e\u0431\u044b \u0443\u0441\u0442\u0440\u0430\u043d\u0435\u043d\u0438\u044f\n#### {idx}.5.1. M-{idx}-1: \u0420\u0435\u0448\u0435\u043d\u0438\u0435\n\u0420\u0435\u0448\u0435\u043d\u0438\u0435.  \n### {idx}.6. \u0420\u0435\u043a\u043e\u043c\u0435\u043d\u0434\u0443\u0435\u043c\u044b\u0439 \u043f\u043b\u0430\u043d\n\u041f\u043b\u0430\u043d \u0433\u043e\u0442\u043e\u0432.  \n')
	return '\n'.join(parts)
class ProblemBlockTargetResolverTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_case_a_single_repo_external_and_host_os_doc5_blocks(self) -> None:
		from Df.Harness.Issue.DiagnosticRepoScopeSpecification import DiagnosticRepoScopeSpecification
		from Df.Harness.Issue.ProblemBlockTargetResolver import ProblemBlockTargetResolver
		from Df.Harness.Issue.TurnAuditor import TurnAuditor
		with tempfile.TemporaryDirectory() as td:
			ws, [client_repo] = _init_workspace(Path(td).resolve(), (('code', 'acme/client', {'scripts/app.py': 'x = 1\n'}),))
			ext_doc = _mixed_doc('## 1. Done\nCompleted step.  ', [('Harness issue', {'Issue': 'https://github.com/dmitry-ai/harness/issues/703', 'Source Project': {'Name': 'Harness', 'Path': 'C:/work/harness'}}, 'Defect in `app.py` inside Harness.')])
			host_doc = _mixed_doc('## 1. Done\nCompleted step.  ', [('Host OS issue', {'Issue': None, 'Source Project': {'Name': 'Windows Host', 'Path': 'C:/Windows/System32'}}, 'Host lock error mentioning `app.py`.')])
			for resp in (ext_doc, host_doc):
				res = ProblemBlockTargetResolver(resp, {client_repo: 'acme/client'}, ws_root=ws).resolve()
				self.assertEqual(set(), res['explicit_workspace_repos'])
				self.assertEqual([ProblemBlockTargetResolver.EXTERNAL_OR_HOST], [b['status'] for b in res['blocks']])
				self.assertEqual([], ProblemBlockTargetResolver(resp, {client_repo: 'acme/client'}, ws_root=ws).audit_target_repos())
				aud = TurnAuditor(ws, {'touched_files': [], 'issue_actions': [], 'exec5_violations': []}, turn_state={}, response=resp).audit()
				self.assertTrue(aud['verified'], aud['violations'])
	# @used-by :mod:`unittest`
	def test_02_case_b_multirepo_bare_py_subtraction_and_hidden_part1_catch(self) -> None:
		from Df.Harness.Issue.ProblemBlockTargetResolver import ProblemBlockTargetResolver
		from Df.Harness.Issue.TurnAuditor import TurnAuditor
		with tempfile.TemporaryDirectory() as td:
			ws, [repo_a, repo_b] = _init_workspace(Path(td).resolve(), (('repos/repo_a', 'acme/repo-a', {'scripts/worker.py': 'a = 1\n', 'scripts/only_a.py': 'a = 2\n'}), ('repos/repo_b', 'acme/repo-b', {'scripts/worker.py': 'b = 1\n', 'scripts/only_b.py': 'b = 2\n'})))
			iss_a = _seed_open_issue(ws, 'acme/repo-a', 4)
			turn = {'touched_files': [], 'issue_actions': [{'url': iss_a, 'repo': 'acme/repo-a', 'number': 4, 'action': 'create', 'state': 'open'}], 'exec5_violations': []}
			meta_a = {'Issue': iss_a, 'Source Project': {'Name': 'acme/repo-a', 'Path': str(repo_a)}}
			doc_b_safe = _mixed_doc(f'## 1. Done\nFiled {iss_a}.  ', [('Repo A defect', meta_a, 'Cause inside `worker.py` in repo A.')])
			self.assertEqual([repo_a], ProblemBlockTargetResolver(doc_b_safe, {repo_a: 'acme/repo-a', repo_b: 'acme/repo-b'}, ws_root=ws).audit_target_repos())
			aud_safe = TurnAuditor(ws, turn, turn_state={}, response=doc_b_safe).audit()
			self.assertTrue(aud_safe['verified'], aud_safe['violations'])
			hidden_part1 = f'## 1. Done\nFiled {iss_a}.  \n### 1.1. H-1: Hidden defect in `repos/repo_b/scripts/worker.py`\nRoot cause found.  \n### 1.2. M-1: Patch `repos/repo_b/scripts/worker.py`\nFix plan.  '
			aud_hidden = TurnAuditor(ws, turn, turn_state={}, response=_mixed_doc(hidden_part1, [('Repo A defect', meta_a, 'Repo A only.')])).audit()
			self.assertFalse(aud_hidden['verified'])
			self.assertTrue(any(('acme/repo-b' in v for v in aud_hidden['violations'])), aud_hidden['violations'])
			unique_part1 = f'## 1. Done\nFiled {iss_a}.  \n### 1.1. H-1: Hidden defect in `only_b.py`\nCause.  \n### 1.2. M-1: Fix `only_b.py`\nPlan.  '
			aud_uniq = TurnAuditor(ws, turn, turn_state={}, response=_mixed_doc(unique_part1, [('Repo A defect', meta_a, 'Repo A only.')])).audit()
			self.assertFalse(aud_uniq['verified'])
			self.assertTrue(any(('acme/repo-b' in v for v in aud_uniq['violations'])), aud_uniq['violations'])
	# @used-by :mod:`unittest`
	def test_03_gap5_benign_m1_in_part1_and_ambiguous_bare_py_collision(self) -> None:
		from Df.Harness.Issue.TurnAuditor import TurnAuditor
		with tempfile.TemporaryDirectory() as td:
			ws, [repo_a, repo_b] = _init_workspace(Path(td).resolve(), (('repos/repo_a', 'acme/repo-a', {'scripts/worker.py': 'a = 1\n'}), ('repos/repo_b', 'acme/repo-b', {'scripts/worker.py': 'b = 1\n'})))
			iss_a = _seed_open_issue(ws, 'acme/repo-a', 5)
			turn = {'touched_files': [], 'issue_actions': [{'url': iss_a, 'repo': 'acme/repo-a', 'number': 5, 'action': 'create', 'state': 'open'}], 'exec5_violations': []}
			meta_a = {'Issue': iss_a, 'Source Project': {'Name': 'acme/repo-a', 'Path': str(repo_a)}}
			benign_m1 = f'## 1. Done\nImplemented M-1 touching `repos/repo_b/scripts/worker.py` and filed {iss_a}.  '
			aud_benign = TurnAuditor(ws, turn, turn_state={}, response=_mixed_doc(benign_m1, [('Repo A defect', meta_a, 'Repo A bug.')])).audit()
			self.assertTrue(aud_benign['verified'], aud_benign['violations'])
			ambig_part1 = f'## 1. Done\nFiled {iss_a}.  \n### 1.1. H-1: Shared `worker.py` issue\nCause.  \n### 1.2. M-1: Update `worker.py`\nPlan.  '
			aud_ambig = TurnAuditor(ws, turn, turn_state={}, response=_mixed_doc(ambig_part1, [('Repo A defect', meta_a, 'Repo A bug.')])).audit()
			self.assertTrue(aud_ambig['verified'], aud_ambig['violations'])
	# @used-by :mod:`unittest`
	def test_04_unresolved_legacy_retention_exact_owner_repo_and_single_ast_parse(self) -> None:
		from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
		from Df.Harness.Issue.ProblemBlockTargetResolver import ProblemBlockTargetResolver
		from Df.Harness.Issue.TurnAuditor import TurnAuditor
		with tempfile.TemporaryDirectory() as td:
			ws, [repo_a, repo_b] = _init_workspace(Path(td).resolve(), (('repos/repo_a', 'acme/shared', {'scripts/a_only.py': 'a = 1\n'}), ('repos/repo_b', 'beta/shared', {'scripts/b_only.py': 'b = 1\n'})))
			iss_a = _seed_open_issue(ws, 'acme/shared', 7)
			turn = {'touched_files': [], 'issue_actions': [{'url': iss_a, 'repo': 'acme/shared', 'number': 7, 'action': 'create', 'state': 'open'}], 'exec5_violations': []}
			legacy_doc = _mixed_doc(f'## 1. Done\nImplemented M-1 mentioning `a_only.py` and filed {iss_a}.  ', [('Resolved A', {'Issue': iss_a, 'Source Project': {'Name': 'acme/shared', 'Path': str(repo_a)}}, 'Only A.'), ('Legacy B', None, 'Unresolved block in `b_only.py`.')])
			res = ProblemBlockTargetResolver(legacy_doc, {repo_a: 'acme/shared', repo_b: 'beta/shared'}, ws_root=ws).resolve()
			self.assertEqual([ProblemBlockTargetResolver.WORKSPACE_REPO, ProblemBlockTargetResolver.UNRESOLVED_LEGACY], [b['status'] for b in res['blocks']])
			self.assertEqual({repo_a}, res['explicit_workspace_repos'])
			orig_parse = HeadingTreeParser.parse
			parse_calls = 0
			# @used-by :meth:`ProblemBlockTargetResolverTests.test_04_unresolved_legacy_retention_exact_owner_repo_and_single_ast_parse()`
			def _spy_parse(self_p):
				nonlocal parse_calls
				parse_calls += 1
				return orig_parse(self_p)
			with patch.object(HeadingTreeParser, 'parse', _spy_parse):
				aud = TurnAuditor(ws, turn, turn_state={}, response=legacy_doc).audit()
			self.assertEqual(1, parse_calls)
			self.assertFalse(aud['verified'])
			self.assertTrue(any(('beta/shared' in v for v in aud['violations'])), aud['violations'])
			bare_name_doc = _mixed_doc('## 1. Done\nSummary.  ', [('Bare leaf', {'Issue': None, 'Source Project': {'Name': 'shared'}}, 'Mentions `b_only.py`.')])
			res_bare = ProblemBlockTargetResolver(bare_name_doc, {repo_a: 'acme/shared', repo_b: 'beta/shared'}, ws_root=ws).resolve()
			self.assertEqual([ProblemBlockTargetResolver.UNRESOLVED_LEGACY], [b['status'] for b in res_bare['blocks']])
			exact_name_doc = _mixed_doc('## 1. Done\nSummary.  ', [('Exact slug', {'Issue': None, 'Source Project': {'Name': 'beta/shared'}}, 'Exact slug.')])
			res_exact = ProblemBlockTargetResolver(exact_name_doc, {repo_a: 'acme/shared', repo_b: 'beta/shared'}, ws_root=ws).resolve()
			self.assertEqual([ProblemBlockTargetResolver.WORKSPACE_REPO], [b['status'] for b in res_exact['blocks']])
			self.assertEqual({repo_b}, res_exact['explicit_workspace_repos'])
			ws_anc_doc = _mixed_doc('## 1. Done\nSummary.  ', [('Container path', {'Issue': None, 'Source Project': {'Name': 'Multi', 'Path': str(ws)}}, 'Bug in `b_only.py`.')])
			res_anc = ProblemBlockTargetResolver(ws_anc_doc, {repo_a: 'acme/shared', repo_b: 'beta/shared'}, ws_root=ws).resolve()
			self.assertEqual([ProblemBlockTargetResolver.UNRESOLVED_LEGACY], [b['status'] for b in res_anc['blocks']])
			aud_anc = TurnAuditor(ws, turn, turn_state={}, response=ws_anc_doc).audit()
			self.assertFalse(aud_anc['verified'])
			self.assertTrue(any(('beta/shared' in v for v in aud_anc['violations'])), aud_anc['violations'])
	# @used-by :mod:`unittest`
	def test_05_standalone_nested_and_flat_doc5_ast_subtraction(self) -> None:
		from Df.Harness.Issue.ProblemBlockTargetResolver import ProblemBlockTargetResolver
		with tempfile.TemporaryDirectory() as td:
			ws, [client_repo] = _init_workspace(Path(td).resolve(), (('code', 'acme/client', {'scripts/app.py': 'x = 1\n'}),))
			nested = (
				'# 1. External Track\n## 1.0. Metadata\n```json\n{"Issue": "https://github.com/dmitry-ai/harness/issues/703", "Source Project": {"Name": "Harness"}}\n```\n'
				'## 1.1. Description\nFailure in `app.py`.\n## 1.2. Causes\nH-1: Cause in `app.py`.\n## 1.3. Culprit\nHarness.\n## 1.4. Solutions\nM-1: Fix `app.py`.\n'
				'# 2. Unstructured Extra\nH-2: Local defect in `app.py`.\nM-2: Local fix.\n'
			)
			res = ProblemBlockTargetResolver(nested, {client_repo: 'acme/client'}, ws_root=ws).resolve()
			self.assertEqual([ProblemBlockTargetResolver.EXTERNAL_OR_HOST], [b['status'] for b in res['blocks']])
			self.assertNotIn('External Track', res['non_doc5_remainder'])
			self.assertIn('Unstructured Extra', res['non_doc5_remainder'])
			flat = (
				'# 0. Metadata\n```json\n{"Issue": "https://github.com/dmitry-ai/harness/issues/703"}\n```\n'
				'# 1. Description\nError in `app.py`.\n# 2. Causes\nH-1: Cause.\n# 3. Culprit\nHarness.\n# 4. Solutions\nM-1: Fix.\n'
			)
			res_flat = ProblemBlockTargetResolver(flat, {client_repo: 'acme/client'}, ws_root=ws).resolve()
			self.assertEqual([ProblemBlockTargetResolver.EXTERNAL_OR_HOST], [b['status'] for b in res_flat['blocks']])
			self.assertEqual('', res_flat['non_doc5_remainder'].strip())
	# @used-by :mod:`unittest`
	def test_06_r1_f1_multirepo_code_container_anti_hijack_and_path_to_name_fallthrough(self) -> None:
		from Df.Harness.Issue.ProblemBlockTargetResolver import ProblemBlockTargetResolver
		with tempfile.TemporaryDirectory() as td:
			ws, [code_repo, sib_repo] = _init_workspace(Path(td).resolve(), (('code', 'acme/main-code', {'scripts/a.py': 'a = 1\n'}), ('repos/repo_b', 'acme/repo-b', {'scripts/b.py': 'b = 1\n'})))
			ws_map = {code_repo: 'acme/main-code', sib_repo: 'acme/repo-b'}
			doc_bare = _mixed_doc('## 1. Done\nSummary.  ', [('Container bare', {'Issue': None, 'Source Project': {'Name': 'Multi', 'Path': str(ws)}}, 'Failure in `b.py`.')])
			res_bare = ProblemBlockTargetResolver(doc_bare, ws_map, ws_root=ws).resolve()
			self.assertEqual([ProblemBlockTargetResolver.UNRESOLVED_LEGACY], [b['status'] for b in res_bare['blocks']])
			self.assertEqual([sib_repo], ProblemBlockTargetResolver(doc_bare, ws_map, ws_root=ws).audit_target_repos())
			doc_exact = _mixed_doc('## 1. Done\nSummary.  ', [('Container fallthrough', {'Issue': None, 'Source Project': {'Name': 'acme/repo-b', 'Path': str(ws)}}, 'Summary.')])
			res_exact = ProblemBlockTargetResolver(doc_exact, ws_map, ws_root=ws).resolve()
			self.assertEqual([ProblemBlockTargetResolver.WORKSPACE_REPO], [b['status'] for b in res_exact['blocks']])
			self.assertEqual({sib_repo}, res_exact['explicit_workspace_repos'])
			doc_ext = _mixed_doc('## 1. Done\nSummary.  ', [('External fallthrough', {'Issue': None, 'Source Project': {'Name': 'dmitry-ai/harness', 'Path': str(ws)}}, 'Mentions `a.py`.')])
			res_ext = ProblemBlockTargetResolver(doc_ext, ws_map, ws_root=ws).resolve()
			self.assertEqual([ProblemBlockTargetResolver.EXTERNAL_OR_HOST], [b['status'] for b in res_ext['blocks']])
			self.assertEqual([], ProblemBlockTargetResolver(doc_ext, ws_map, ws_root=ws).audit_target_repos())
	# @used-by :mod:`unittest`
	def test_07_r1_f2_f3_f4_worktree_touched_normalization_legacy_description_and_acyclic_spec(self) -> None:
		from Df.Harness.Issue.DiagnosticRepoScopeSpecification import DiagnosticRepoScopeSpecification
		from Df.Harness.Issue.ProblemBlockTargetResolver import ProblemBlockTargetResolver
		from Df.Harness.Issue.TurnAuditor import TurnAuditor
		self.assertFalse(hasattr(DiagnosticRepoScopeSpecification, 'is_audit_target'))
		self.assertFalse(hasattr(DiagnosticRepoScopeSpecification, 'matches_structured_metadata'))
		with tempfile.TemporaryDirectory() as td:
			ws, [v2_code, repo_b] = _init_workspace(Path(td).resolve(), (('\u2c0f/\u227b/\u2655/\u26ef', 'acme/main', {'scripts/app.py': 'x = 1\n', 'scripts/shared.py': 's = 1\n'}), ('repos/repo_b', 'acme/repo-b', {'scripts/only_b.py': 'y = 1\n', 'scripts/shared.py': 's = 2\n'})))
			wt = ws / '\ua616/data/worktrees/task-wt'
			wt.parent.mkdir(parents=True, exist_ok=True)
			_git(v2_code, 'worktree', 'add', '-b', 'task/wt', str(wt))
			ws_map = {v2_code: 'acme/main', repo_b: 'acme/repo-b'}
			plain_done = 'Implemented `M-1` fixing `C-1` in `app.py` inside linked worktree.  \n'
			self.assertEqual([], ProblemBlockTargetResolver(plain_done, ws_map, ws_root=ws).audit_target_repos(touched_repos=(wt,)))
			legacy_touched = '# \u2160. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\nDone.  \n# \u2160\u2160. \u041d\u043e\u0432\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n## 1. Legacy bug\n### 1.1. \u041c\u0435\u0442\u0430\u0434\u0430\u043d\u043d\u044b\u0435\nNo json.\n### 1.2. \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435\nCrash in `app.py` and `only_b.py`.\n### 1.3. \u041f\u0440\u0438\u0447\u0438\u043d\u044b\nH-1: Cause without filename.\n### 1.4. \u0412\u0438\u043d\u043e\u0432\u043d\u0438\u043a\nCulprit details.\n'
			self.assertEqual(sorted([v2_code, repo_b], key=str), ProblemBlockTargetResolver(legacy_touched, ws_map, ws_root=ws).audit_target_repos(touched_repos=(wt,)))
			aud = TurnAuditor(ws, {'touched_files': [str(wt / 'scripts/app.py')], 'issue_actions': [], 'exec5_violations': []}, turn_state={}, response=legacy_touched).audit()
			self.assertTrue(any(('acme/main' in v for v in aud['violations'])), aud['violations'])
			self.assertTrue(any(('acme/repo-b' in v for v in aud['violations'])), aud['violations'])
if '__main__' == __name__:
	unittest.main()