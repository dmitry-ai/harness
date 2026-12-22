# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Implement parent-child DesignProxyEvaluator for commits and completion reports": https://github.com/dmitry-ai/harness/issues/576
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from Df.Harness.Arch.Enforcement import Enforcement
from Df.Harness.Arch.Evaluator import Evaluator
from Df.Harness.Arch.ResponseUnitDigestSpecification import ResponseUnitDigestSpecification
from Df.Harness.Arch.ReviewStore import ReviewStore
_CID = '22222222-2222-2222-2222-222222222222'
_REV = '33333333-3333-3333-3333-333333333333'
_PARENT_URL = 'https://github.com/dmitry-ai/harness/issues/574'
_CHILD_URL = 'https://github.com/dmitry-ai/harness/issues/576'
_OTHER_URL = 'https://github.com/dmitry-ai/harness/issues/580'
class ArchDesignProxyTests(unittest.TestCase):
	# @used-by :meth:`ArchDesignProxyTests.__seed_repo_with_issues()`
	# @used-by :meth:`ArchDesignProxyTests.test_01_child_issue_proxy_approves_compliant_commit_and_blocks_undeclared_edges_and_cross_issue_leaks()`
	# @used-by :meth:`ArchDesignProxyTests.test_04_comment_only_xref_updates_do_not_trigger_design_proxy_mismatch()`
	# @used-by :meth:`ArchDesignProxyTests.test_06_declared_functional_lib_module_passes_while_class_pattern_washing_stays_blocked()`
	@staticmethod
	def __git(repo: Path, *args: str) -> None:
		subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
	# @used-by :meth:`ArchDesignProxyTests.test_01_child_issue_proxy_approves_compliant_commit_and_blocks_undeclared_edges_and_cross_issue_leaks()`
	# @used-by :meth:`ArchDesignProxyTests.test_02_pre_tool_strict_diff_precedence_and_zero_subprocess_guard()`
	# @used-by :meth:`ArchDesignProxyTests.test_03_response_proxy_approves_completed_work_only_and_never_short_circuits_explicit_prepare()`
	# @used-by :meth:`ArchDesignProxyTests.test_04_comment_only_xref_updates_do_not_trigger_design_proxy_mismatch()`
	# @used-by :meth:`ArchDesignProxyTests.test_05_legacy_package_fallback_avoids_full_repo_manifest_build()`
	# @used-by :meth:`ArchDesignProxyTests.test_06_declared_functional_lib_module_passes_while_class_pattern_washing_stays_blocked()`
	@staticmethod
	def __record_approved(root: Path, prep: dict, *, patterns: list[str] | None=None) -> None:
		pats = patterns or ['Proxy']
		verdict = {'schema_version': 1, 'review_mode': 'falsifier', 'package': prep['package'], 'package_sha256': prep['package_sha256'], 'result': 'approved', 'summary': 'Approved.', 'pattern_checks': [{'pattern': p, 'category': 'Structural', 'participants_verified': True, 'overengineering_risk': 'low', 'outcome': 'grounded', 'evidence': 'Verified.'} for p in pats], 'findings': []}
		raw = json.dumps(verdict, ensure_ascii=False).encode('utf-8')
		auth = lambda *_a, **_k: {'verified': True, 'final_response_sha256': hashlib.sha256(raw).hexdigest()}
		ReviewStore(root, auth_fn=auth).record_review(raw, parent_id=_CID, reviewer_id=_REV)
	# @used-by :meth:`ArchDesignProxyTests.test_01_child_issue_proxy_approves_compliant_commit_and_blocks_undeclared_edges_and_cross_issue_leaks()`
	# @used-by :meth:`ArchDesignProxyTests.test_02_pre_tool_strict_diff_precedence_and_zero_subprocess_guard()`
	# @used-by :meth:`ArchDesignProxyTests.test_03_response_proxy_approves_completed_work_only_and_never_short_circuits_explicit_prepare()`
	# @used-by :meth:`ArchDesignProxyTests.test_04_comment_only_xref_updates_do_not_trigger_design_proxy_mismatch()`
	# @used-by :meth:`ArchDesignProxyTests.test_05_legacy_package_fallback_avoids_full_repo_manifest_build()`
	# @used-by :meth:`ArchDesignProxyTests.test_06_declared_functional_lib_module_passes_while_class_pattern_washing_stays_blocked()`
	@staticmethod
	def __seed_repo_with_issues(base: Path) -> tuple[Path, Path]:
		root = base / 'ws'
		repo = root / '\u2c0f/\u227b/\u2655/\u26ef'
		(repo / 'rules').mkdir(parents=True)
		(repo / 'rules/12-architecture.md').write_text('# Arch\n', encoding='utf-8')
		(repo / 'scripts/Df/Harness/Arch').mkdir(parents=True)
		(repo / 'scripts/Df/Harness/Arch/AllowedDep.py').write_text('class AllowedDep:\n\tpass\n', encoding='utf-8')
		(repo / 'scripts/Df/Harness/Git').mkdir(parents=True)
		(repo / 'scripts/Df/Harness/Git/ForbiddenDep.py').write_text('class ForbiddenDep:\n\tpass\n', encoding='utf-8')
		(repo / 'scripts/Df/Harness/Arch/TargetMod.py').write_text('# 2026-12-01 "Old": https://github.com/dmitry-ai/harness/issues/574\nclass TargetMod:\n\tdef run(self) -> int:\n\t\treturn 1\n', encoding='utf-8')
		for args in (('init', '-b', 'main'), ('config', 'user.email', 't@example.com'), ('config', 'user.name', 'Test'), ('remote', 'add', 'origin', 'https://github.com/dmitry-ai/harness.git'), ('add', '.'), ('commit', '--no-verify', '-m', 'init')):
			ArchDesignProxyTests.__git(repo, *args)
		ev_dir = root / '\ua616/KB/Evidence/GitHub/dmitry-ai__harness'
		ev_dir.mkdir(parents=True, exist_ok=True)
		(ev_dir / 'issue-574.json').write_text(json.dumps({'number': 574, 'state': 'open', 'html_url': _PARENT_URL, 'body': 'Parent design'}), encoding='utf-8')
		(ev_dir / 'issue-576.json').write_text(json.dumps({'number': 576, 'state': 'open', 'html_url': _CHILD_URL, 'parent_number': 574, 'parent_url': _PARENT_URL, 'body': f'Parent issue: {_PARENT_URL}'}), encoding='utf-8')
		(ev_dir / 'issue-580.json').write_text(json.dumps({'number': 580, 'state': 'open', 'html_url': _OTHER_URL, 'body': 'Unrelated issue'}), encoding='utf-8')
		return (root, repo)
	# @used-by :mod:`unittest`
	def test_01_child_issue_proxy_approves_compliant_commit_and_blocks_undeclared_edges_and_cross_issue_leaks(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, repo = self.__seed_repo_with_issues(Path(td).resolve())
			spec = '## Architecture (Software Design Patterns)\n- **Pattern:** Proxy\n- **Category:** Structural\n- **Intent:** Scope design verification.\n- **Participants:** `scripts/Df/Harness/Arch/TargetMod.py` (`TargetMod`), `scripts/Df/Harness/Arch/AllowedDep.py` (`AllowedDep`), `scripts/Df/Harness/Arch/NewProxy.py` (`NewProxy`, new single-class module)\n- **Collaboration:** `TargetMod` delegates to `NewProxy` and `AllowedDep`.\n- **Consequences:** Deterministic staged verification.\n'
			prep = ReviewStore.prepare_package(root, _CID, kind='design', spec_text=spec, repo=repo, issue_url=_PARENT_URL)
			self.__record_approved(root, prep)
			new_p = repo / 'scripts/Df/Harness/Arch/NewProxy.py'
			good_code = f'# 2026-12-07 "Child": {_CHILD_URL}\nfrom Df.Harness.Arch.AllowedDep import AllowedDep\nclass NewProxy:\n\tdef run(self) -> AllowedDep:\n\t\treturn AllowedDep()\n'
			new_p.write_text(good_code, encoding='utf-8')
			self.__git(repo, 'add', 'scripts/Df/Harness/Arch/NewProxy.py')
			self.assertEqual([], Enforcement().verify_staged(repo, ['scripts/Df/Harness/Arch/NewProxy.py'], use_index=True))
			self.assertEqual([], Enforcement().verify_staged(repo, ['scripts/Df/Harness/Arch/NewProxy.py'], use_index=False))
			bad_edge = f'# 2026-12-07 "Child": {_CHILD_URL}\nfrom Df.Harness.Git.ForbiddenDep import ForbiddenDep\nclass NewProxy:\n\tdef run(self) -> ForbiddenDep:\n\t\treturn ForbiddenDep()\n'
			new_p.write_text(bad_edge, encoding='utf-8')
			self.assertTrue(any(('ForbiddenDep' in v for v in Enforcement().verify_staged(repo, ['scripts/Df/Harness/Arch/NewProxy.py'], use_index=False))))
			self.__git(repo, 'add', 'scripts/Df/Harness/Arch/NewProxy.py')
			self.assertTrue(any(('ForbiddenDep' in v for v in Enforcement().verify_staged(repo, ['scripts/Df/Harness/Arch/NewProxy.py'], use_index=True))))
			other_issue_code = f'# 2026-12-07 "Other": {_OTHER_URL}\nfrom Df.Harness.Arch.AllowedDep import AllowedDep\nclass NewProxy:\n\tdef run(self) -> AllowedDep:\n\t\treturn AllowedDep()\n'
			new_p.write_text(other_issue_code, encoding='utf-8')
			self.__git(repo, 'add', 'scripts/Df/Harness/Arch/NewProxy.py')
			v_leak = Enforcement().verify_staged(repo, ['scripts/Df/Harness/Arch/NewProxy.py'], use_index=True)
			self.assertTrue(bool(v_leak), f'Expected cross-issue leak rejection for {_OTHER_URL}')
			self.assertTrue(bool(Enforcement().verify_staged(repo, ['scripts/Df/Harness/Arch/NewProxy.py'], use_index=False)))
	# @used-by :mod:`unittest`
	def test_02_pre_tool_strict_diff_precedence_and_zero_subprocess_guard(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, repo = self.__seed_repo_with_issues(Path(td).resolve())
			spec = '## Architecture (Software Design Patterns)\n- **Pattern:** Proxy\n- **Category:** Structural\n- **Intent:** Scope pre-tool edits.\n- **Participants:** `scripts/Df/Harness/Arch/TargetMod.py` (`TargetMod`), `scripts/Df/Harness/Arch/NewProxy.py` (`NewProxy`, new single-class module)\n- **Collaboration:** `TargetMod` uses `NewProxy`.\n- **Consequences:** Scoped edits.\n'
			prep = ReviewStore.prepare_package(root, _CID, kind='design', spec_text=spec, repo=repo, issue_url=_PARENT_URL)
			self.__record_approved(root, prep)
			turns_dir = root / '\ua616/data/turns'
			turns_dir.mkdir(parents=True, exist_ok=True)
			(turns_dir / 'tk1.json').write_text(json.dumps({'conversation_id': _CID, 'status': 'open', 'github_issues': [{'url': _PARENT_URL}, {'url': _OTHER_URL}]}), encoding='utf-8')
			new_other = f'# 2026-12-07 "Other": {_OTHER_URL}\nclass NewProxy:\n\tdef run(self) -> int:\n\t\treturn 2\n'
			denied_other = Enforcement.evaluate_pre_tool_use('write_file', {'Path': str(repo / 'scripts/Df/Harness/Arch/NewProxy.py'), 'Content': new_other}, {'cwd': str(repo), 'conversationId': _CID})
			self.assertIsNotNone(denied_other, 'Diff citing unaudited #580 must not inherit approved #574 from turn')
			new_child = f'# 2026-12-07 "Child": {_CHILD_URL}\nclass NewProxy:\n\tdef run(self) -> int:\n\t\treturn 2\n'
			self.assertIsNone(Enforcement.evaluate_pre_tool_use('write_file', {'Path': str(repo / 'scripts/Df/Harness/Arch/NewProxy.py'), 'Content': new_child}, {'cwd': str(repo), 'conversationId': _CID}))
			no_url_code = 'class NewProxy:\n\tdef run(self) -> int:\n\t\treturn 3\n'
			with patch.object(subprocess, 'run', wraps=subprocess.run) as spy:
				self.assertIsNone(Enforcement.evaluate_pre_tool_use('write_file', {'Path': str(repo / 'scripts/Df/Harness/Arch/NewProxy.py'), 'Content': no_url_code}, {'cwd': str(repo), 'conversationId': _CID}))
				self.assertEqual(0, spy.call_count)
	# @used-by :mod:`unittest`
	def test_03_response_proxy_approves_completed_work_only_and_never_short_circuits_explicit_prepare(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, repo = self.__seed_repo_with_issues(Path(td).resolve())
			spec = '## Architecture (Software Design Patterns)\n- **Pattern:** Proxy\n- **Category:** Structural\n- **Intent:** Scope design verification.\n- **Participants:** `scripts/Df/Harness/Arch/TargetMod.py` (`TargetMod`), `scripts/Df/Harness/Arch/NewProxy.py` (`NewProxy`, new single-class module)\n- **Collaboration:** `TargetMod` delegates to `NewProxy`.\n- **Consequences:** Reporting-only response proxy.\n'
			prep = ReviewStore.prepare_package(root, _CID, kind='design', spec_text=spec, repo=repo, issue_url=_PARENT_URL)
			self.__record_approved(root, prep, patterns=['Proxy'])
			completed_resp = f'# \U0001d678. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\n\n## Architecture Summary\nImplemented a new subsystem component with `Proxy` across `scripts/Df/Harness/Arch/NewProxy.py` and `scripts/Df/Harness/Arch/TargetMod.py` for [Issue #576]({_CHILD_URL}).  \n- **Pattern:** Proxy  \n- **Category:** Structural  \n- **Intent:** Scope design verification.  \n- **Participants:** `scripts/Df/Harness/Arch/TargetMod.py`, `scripts/Df/Harness/Arch/NewProxy.py`  \n- **Collaboration:** `TargetMod` delegates to `NewProxy`.  \n- **Consequences:** Done.  \n'
			ev_ok = Evaluator().evaluate_response(root, {'conversation_id': _CID}, completed_resp, conversation_id=_CID)
			self.assertTrue(ev_ok['significant'], ev_ok)
			self.assertTrue(ev_ok['verified'], ev_ok)
			prep_explicit = ReviewStore.prepare_package(root, _CID, kind='response', response_text=completed_resp, issue_url=_PARENT_URL)
			self.assertFalse(prep_explicit['cached_approval'], 'Explicit arch-prepare --kind response must not short-circuit via design proxy')
			standalone_redesign = f'## Target Architecture\nPropose a new subsystem refactoring `scripts/Df/Harness/Arch/TargetMod.py` and `scripts/Df/Harness/Arch/NewProxy.py` to redesign the pipeline under [Issue #576]({_CHILD_URL}).  \n- **Pattern:** Proxy  \n- **Category:** Structural  \n- **Intent:** Redesign.  \n- **Participants:** `scripts/Df/Harness/Arch/TargetMod.py`  \n- **Collaboration:** New redesign.  \n- **Consequences:** Must be audited.  \n'
			ev_redesign = Evaluator().evaluate_response(root, {'conversation_id': _CID}, standalone_redesign, conversation_id=_CID)
			self.assertTrue(ev_redesign['significant'], ev_redesign)
			self.assertFalse(ev_redesign['verified'], 'Standalone ## Target Architecture redesign must not auto-approve via design proxy')
			new_problem_resp = f'# \U0001d678. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\nDone.  \n\n# \U0001d678\U0001d678. \u041d\u043e\u0432\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n\n## 1. Defect\n### 1.5 Solutions\n#### Architecture Summary for {_CHILD_URL}\nPropose a new subsystem refactoring `scripts/Df/Harness/Arch/TargetMod.py` and `scripts/Df/Harness/Arch/NewProxy.py`.  \n- **Pattern:** Proxy  \n- **Category:** Structural  \n- **Intent:** New solution.  \n- **Participants:** `scripts/Df/Harness/Arch/TargetMod.py`  \n- **Collaboration:** New fix.  \n- **Consequences:** Must be audited.  \n'
			ev_prob = Evaluator().evaluate_response(root, {'conversation_id': _CID}, new_problem_resp, conversation_id=_CID)
			self.assertTrue(ev_prob['significant'], ev_prob)
			self.assertFalse(ev_prob['verified'], '# II M-1 proposal must never auto-approve via design proxy')
	# 2026-12-07 "Skip comment-only staged files in Enforcement.__build_staged_entry": https://github.com/dmitry-ai/harness/issues/578
	# @used-by :mod:`unittest`
	def test_04_comment_only_xref_updates_do_not_trigger_design_proxy_mismatch(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, repo = self.__seed_repo_with_issues(Path(td).resolve())
			spec = '## Architecture (Software Design Patterns)\n- **Pattern:** Proxy\n- **Category:** Structural\n- **Intent:** Scope design verification.\n- **Participants:** `scripts/Df/Harness/Arch/TargetMod.py` (`TargetMod`), `scripts/Df/Harness/Arch/AllowedDep.py` (`AllowedDep`), `scripts/Df/Harness/Arch/NewProxy.py` (`NewProxy`, new single-class module)\n- **Collaboration:** `TargetMod` delegates to `NewProxy`.\n- **Consequences:** Comment-only xref updates do not trigger pattern-washing.\n'
			prep = ReviewStore.prepare_package(root, _CID, kind='design', spec_text=spec, repo=repo, issue_url=_PARENT_URL)
			self.__record_approved(root, prep)
			new_p = repo / 'scripts/Df/Harness/Arch/NewProxy.py'
			new_p.write_text(f'# 2026-12-07 "Child": {_CHILD_URL}\nclass NewProxy:\n\tdef run(self) -> int:\n\t\treturn 1\n', encoding='utf-8')
			forb = repo / 'scripts/Df/Harness/Git/ForbiddenDep.py'
			forb.write_text('# @used-by :meth:`NewProxy.run()`\nclass ForbiddenDep:\n\tpass\n', encoding='utf-8')
			self.__git(repo, 'add', 'scripts/Df/Harness/Arch/NewProxy.py', 'scripts/Df/Harness/Git/ForbiddenDep.py')
			self.assertEqual([], Enforcement().verify_staged(repo, ['scripts/Df/Harness/Arch/NewProxy.py', 'scripts/Df/Harness/Git/ForbiddenDep.py'], use_index=True))
			self.assertEqual([], Enforcement().verify_staged(repo, ['scripts/Df/Harness/Arch/NewProxy.py', 'scripts/Df/Harness/Git/ForbiddenDep.py'], use_index=False))
	# 2026-12-07 "Use lightweight derive_allowed_cross_imports in DesignProxyEvaluator fallback": https://github.com/dmitry-ai/harness/issues/580
	# @used-by :mod:`unittest`
	def test_05_legacy_package_fallback_avoids_full_repo_manifest_build(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, repo = self.__seed_repo_with_issues(Path(td).resolve())
			spec = '## Architecture (Software Design Patterns)\n- **Pattern:** Proxy\n- **Category:** Structural\n- **Intent:** Scope design verification.\n- **Participants:** `scripts/Df/Harness/Arch/TargetMod.py` (`TargetMod`), `scripts/Df/Harness/Arch/AllowedDep.py` (`AllowedDep`), `scripts/Df/Harness/Arch/NewProxy.py` (`NewProxy`, new single-class module)\n- **Collaboration:** `TargetMod` delegates to `NewProxy`.\n- **Consequences:** Legacy packages without allowed_cross_imports avoid full repo build.\n'
			prep = ReviewStore.prepare_package(root, _CID, kind='design', spec_text=spec, repo=repo, issue_url=_PARENT_URL)
			pkg_path = root / prep['package']
			pkg_data = json.loads(pkg_path.read_text(encoding='utf-8'))
			pkg_data.pop('allowed_cross_imports', None)
			raw_pkg = (json.dumps(pkg_data, ensure_ascii=False, indent='\t') + '\n').encode('utf-8')
			pkg_path.write_bytes(raw_pkg)
			prep['package_sha256'] = hashlib.sha256(raw_pkg).hexdigest()
			self.__record_approved(root, prep)
			new_p = repo / 'scripts/Df/Harness/Arch/NewProxy.py'
			ok_src = f'# 2026-12-07 "Child": {_CHILD_URL}\nfrom Df.Harness.Arch.AllowedDep import AllowedDep\nclass NewProxy:\n\tdef run(self) -> int:\n\t\treturn 1\n'
			with patch('Df.Harness.Arch.ImpactManifestBuilder.ImpactManifestBuilder.build', side_effect=AssertionError('full repo build forbidden')):
				err = Enforcement.evaluate_pre_tool_use('write_file', {'Path': str(new_p), 'Content': ok_src}, {'cwd': str(root), 'conversationId': _CID, 'enforce_arch_audit': True})
			self.assertIsNone(err)
	# 2026-12-22 "Allow explicitly declared functional lib modules in DesignProxyEvaluator": https://github.com/dmitry-ai/harness/issues/825
	# @used-by :mod:`unittest`
	def test_06_declared_functional_lib_module_passes_while_class_pattern_washing_stays_blocked(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, repo = self.__seed_repo_with_issues(Path(td).resolve())
			(repo / 'scripts/Df/Harness/lib').mkdir(parents=True, exist_ok=True)
			lib_p = repo / 'scripts/Df/Harness/lib/helper_ops.py'
			lib_p.write_text('def dfh_helper() -> int:\n\treturn 1\n', encoding='utf-8')
			self.__git(repo, 'add', 'scripts/Df/Harness/lib/helper_ops.py')
			self.__git(repo, 'commit', '--no-verify', '-m', 'add lib')
			spec = '## Architecture (Software Design Patterns)\n- **Pattern:** Proxy\n- **Category:** Structural\n- **Intent:** Scope mixed class and lib modules.\n- **Participants:** `scripts/Df/Harness/Arch/AllowedDep.py` (`AllowedDep`), `scripts/Df/Harness/Arch/NewProxy.py` (`NewProxy`), `scripts/Df/Harness/lib/helper_ops.py`\n- **Collaboration:** `NewProxy` delegates to `helper_ops` and `AllowedDep`.\n- **Consequences:** Functional lib modules remain editable.\n'
			prep = ReviewStore.prepare_package(root, _CID, kind='design', spec_text=spec, repo=repo, issue_url=_PARENT_URL)
			self.__record_approved(root, prep)
			lib_src = f'# 2026-12-22 "Child": {_CHILD_URL}\nfrom Df.Harness.Arch.AllowedDep import AllowedDep\ndef dfh_helper() -> int:\n\treturn 2\n'
			self.assertIsNone(Enforcement.evaluate_pre_tool_use('write_file', {'Path': str(lib_p), 'Content': lib_src}, {'cwd': str(root), 'conversationId': _CID, 'enforce_arch_audit': True}))
			washed_cls = f'# 2026-12-22 "Child": {_CHILD_URL}\nclass WrongName:\n\tdef run(self) -> int:\n\t\treturn 1\n'
			err_cls = Enforcement.evaluate_pre_tool_use('write_file', {'Path': str(repo / 'scripts/Df/Harness/Arch/NewProxy.py'), 'Content': washed_cls}, {'cwd': str(root), 'conversationId': _CID, 'enforce_arch_audit': True})
			self.assertIsNotNone(err_cls)
			self.assertIn('Pattern-washing detected', err_cls or '')
if '__main__' == __name__:
	unittest.main()