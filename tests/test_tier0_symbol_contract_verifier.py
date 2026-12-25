# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
from __future__ import annotations
from pathlib import Path
# 2026-12-25 "Remove XREF_METHOD_COLLISION from Tier-0 and route self-hosted Xref worktree gates": https://github.com/dmitry-ai/harness/issues/916
from unittest.mock import patch
import ast
import json
import subprocess
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
from Df.Harness.Arch.ImpactManifestBuilder import ImpactManifestBuilder
from Df.Harness.Arch.PrePrepareStaticGate import PrePrepareStaticGate
from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
from Df.Harness.Arch.ReviewStore import ReviewStore
from Df.Harness.Arch.SpecValidator import SpecValidator
from Df.Harness.Gate.ArchPrepareCommandParser import ArchPrepareCommandParser
from Df.Harness.Gate.EpistemicConvergenceGate import EpistemicConvergenceGate
_CID = '11111111-1111-1111-1111-111111111111'
class Tier0SymbolContractVerifierTests(unittest.TestCase):
	# 2026-12-25 "Remove XREF_METHOD_COLLISION from Tier-0 and route self-hosted Xref worktree gates": https://github.com/dmitry-ai/harness/issues/916
	# @used-by :meth:`Tier0SymbolContractVerifierTests.__seed_self_hosted_repo()`
	# @used-by :meth:`Tier0SymbolContractVerifierTests.test_06_self_hosted_xref_gates_route_engine_edits_and_clean_rollout_commits()`
	@staticmethod
	def __git(repo: Path, *args: str) -> None:
		subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True, timeout=20)
	# 2026-12-25 "Remove XREF_METHOD_COLLISION from Tier-0 and route self-hosted Xref worktree gates": https://github.com/dmitry-ai/harness/issues/916
	# @used-by :meth:`Tier0SymbolContractVerifierTests.test_06_self_hosted_xref_gates_route_engine_edits_and_clean_rollout_commits()`
	def __seed_self_hosted_repo(self, repo: Path) -> tuple[str, str]:
		eng_v1 = 'from pathlib import Path\nclass Engine:\n\t# @used-by unused\n\tdef __init__(self, repo_root) -> None:\n\t\tself.__root = Path(repo_root)\n\t# @used-by unused\n\tdef check(self, *, lang="all", files=None, overrides_map=None) -> dict:\n\t\treturn {"file_count": 1, "issue_count": 0, "issues": [], "lang": lang, "repo": self.__root.as_posix(), "valid": True}\n'
		eng_v2 = 'from pathlib import Path\nclass Engine:\n\t# @used-by unused\n\tdef __init__(self, repo_root) -> None:\n\t\tself.__root = Path(repo_root)\n\t# @used-by unused\n\tdef check(self, *, lang="all", files=None, overrides_map=None) -> dict:\n\t\tdef_files = ["scripts/app.py"] if "python" == lang else (["web/ui.js"] if "js" == lang else [])\n\t\ttargets = list(files) if None is not files else def_files\n\t\tissues = []\n\t\tfor rel in targets:\n\t\t\tif (self.__root / rel).is_file() or rel in (overrides_map or {}):\n\t\t\t\ttxt = (overrides_map or {}).get(rel) or (self.__root / rel).read_text(encoding="utf-8")\n\t\t\t\tif "Df/Harness/Xref/" not in rel and "SELF_HOST_V2_OK" not in txt:\n\t\t\t\t\tissues.append(f"XREF: {rel}:1 missing SELF_HOST_V2_OK")\n\t\treturn {"file_count": len(targets), "issue_count": len(issues), "issues": issues, "lang": lang, "repo": self.__root.as_posix(), "valid": not issues}\n'
		self.__write_py(repo, 'scripts/Df/Harness/Xref/Engine.py', eng_v1)
		self.__write_py(repo, 'scripts/app.py', '# @used-by unused\ndef f() -> int:\n\treturn 1\n')
		self.__write_py(repo, 'web/ui.js', '/** @used-by unused */\nexport function render() { return 1; }\n')
		for args in (('init', '-b', 'main'), ('config', 'user.email', 't@e.com'), ('config', 'user.name', 'T'), ('add', '.'), ('commit', '--no-verify', '-m', 'init')):
			self.__git(repo, *args)
		return (eng_v1, eng_v2)
	# @used-by :meth:`Tier0SymbolContractVerifierTests.__seed_self_hosted_repo()`
	# @used-by :meth:`Tier0SymbolContractVerifierTests.test_01_spec_validator_and_preprepare_extract_link6_blob_paths()`
	# @used-by :meth:`Tier0SymbolContractVerifierTests.test_02_symbol_contract_verifier_catches_missing_readonly_member_and_planned_multiclass()`
	# @used-by :meth:`Tier0SymbolContractVerifierTests.test_03_symbol_contract_verifier_allows_canonical_oop_method_names()`
	# @used-by :meth:`Tier0SymbolContractVerifierTests.test_04_impact_manifest_builder_derives_deterministic_allowed_cross_imports()`
	# @used-by :meth:`Tier0SymbolContractVerifierTests.test_05_resolve_default_repo_acyclic_kind_scoping_and_convergence_key_roundtrip()`
	# @used-by :meth:`Tier0SymbolContractVerifierTests.test_06_self_hosted_xref_gates_route_engine_edits_and_clean_rollout_commits()`
	@staticmethod
	def __write_py(repo: Path, rel: str, content: str) -> None:
		p = repo / rel
		p.parent.mkdir(parents=True, exist_ok=True)
		p.write_text(content, encoding='utf-8')
	# @used-by :mod:`unittest`
	def test_01_spec_validator_and_preprepare_extract_link6_blob_paths(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td) / 'repo'
			for idx in range(9):
				name = f'Mod{idx}'
				self.__write_py(repo, f'scripts/Df/Harness/Arch/{name}.py', f'class {name}:\n\tdef run(self) -> int:\n\t\treturn {idx}\n')
			links = ', '.join((f'[Mod{i}.py](https://github.com/dmitry-ai/harness/blob/2026-12-07--9/scripts/Df/Harness/Arch/Mod{i}.py#L1-L3)' for i in range(9)))
			spec = f'## Architecture (Software Design Patterns)\n- **Pattern:** Pipes and Filters\n- **Category:** Architectural\n- **Intent:** Compose nine existing pipeline filters.\n- **Participants:** {links}\n- **Collaboration:** `Mod0` calls `Mod1` through `Mod8`.\n- **Consequences:** All targets are extracted from LINK-6 URLs.\n'
			res = SpecValidator().validate(spec, require_full_fields=True)
			self.assertTrue(res['valid'])
			self.assertIn('scripts/Df/Harness/Arch/Mod0.py', res['participants'])
			self.assertIn('scripts/Df/Harness/Arch/Mod8.py', res['participants'])
			chk = PrePrepareStaticGate.check('design', spec_text=spec, repo=repo, spec_validation=res)
			self.assertTrue(chk['valid'], chk)
			self.assertEqual(9, len(chk['impact_manifest']['targets']))
			root = Path(td) / 'proj'
			root.mkdir()
			prep = ReviewStore.prepare_package(root, _CID, kind='design', spec_text=spec, repo=repo, issue_url='https://github.com/dmitry-ai/harness/issues/575')
			self.assertGreater(len(prep['audit_clusters']), 1)
	# @used-by :mod:`unittest`
	def test_02_symbol_contract_verifier_catches_missing_readonly_member_and_planned_multiclass(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td) / 'repo'
			self.__write_py(repo, 'scripts/Df/Harness/Git/WorktreeScope.py', 'class WorktreeScope:\n\t@staticmethod\n\tdef list_worktrees() -> list[str]:\n\t\treturn []\n')
			self.__write_py(repo, 'scripts/Df/Harness/Arch/TargetGate.py', 'class TargetGate:\n\t@staticmethod\n\tdef check() -> bool:\n\t\treturn True\n')
			bad_member_spec = '## Architecture (Software Design Patterns)\n- **Pattern:** Specification\n- **Category:** Behavioral\n- **Intent:** Validate worktrees via existing helper.\n- **Participants:** `scripts/Df/Harness/Arch/TargetGate.py` (`TargetGate`), `scripts/Df/Harness/Git/WorktreeScope.py` (`WorktreeScope`, read-only dependency)\n- **Collaboration:** `TargetGate.new_check` invokes `WorktreeScope.extract_git_worktree_dirs`.\n- **Consequences:** Rejects nonexistent symbols on read-only dependencies.\n'
			chk_missing = PrePrepareStaticGate.check('design', spec_text=bad_member_spec, repo=repo)
			self.assertFalse(chk_missing['valid'])
			self.assertTrue(any(('MISSING_SYMBOL_CONTRACT' in v and 'WorktreeScope.extract_git_worktree_dirs' in v for v in chk_missing['violations'])), chk_missing)
			bad_multiclass_spec = '## Architecture (Software Design Patterns)\n- **Pattern:** Interpreter\n- **Category:** Behavioral\n- **Intent:** Tokenize shell commands.\n- **Participants:** `scripts/Df/Harness/Command/ShellToken.py` (`ShellToken`, `AnchorSpan`, new single-class module), `scripts/Df/Harness/Arch/TargetGate.py` (`TargetGate`)\n- **Collaboration:** `TargetGate.check` builds `ShellToken`.\n- **Consequences:** Rejects planned multi-class module.\n'
			chk_multi = PrePrepareStaticGate.check('design', spec_text=bad_multiclass_spec, repo=repo)
			self.assertFalse(chk_multi['valid'])
			self.assertTrue(any(('PLANNED_SINGLE_CLASS_VIOLATION' in v and 'ShellToken.py' in v for v in chk_multi['violations'])), chk_multi)
			good_spec = '## Architecture (Software Design Patterns)\n- **Pattern:** Specification\n- **Category:** Behavioral\n- **Intent:** Validate worktrees cleanly.\n- **Participants:** `scripts/Df/Harness/Arch/TargetGate.py` (`TargetGate`), `scripts/Df/Harness/Arch/NewRule.py` (`NewRule`, new single-class module), `scripts/Df/Harness/Git/WorktreeScope.py` (`WorktreeScope`, read-only dependency)\n- **Collaboration:** `TargetGate.new_check` calls `NewRule.evaluate` and `WorktreeScope.list_worktrees`.\n- **Consequences:** Clean design passes Tier-0.\n'
			chk_ok = PrePrepareStaticGate.check('design', spec_text=good_spec, repo=repo)
			self.assertTrue(chk_ok['valid'], chk_ok)
	# 2026-12-25 "Remove XREF_METHOD_COLLISION from Tier-0 and route self-hosted Xref worktree gates": https://github.com/dmitry-ai/harness/issues/916
	# @used-by :mod:`unittest`
	def test_03_symbol_contract_verifier_allows_canonical_oop_method_names(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td) / 'repo'
			for idx in range(6):
				self.__write_py(repo, f'scripts/Df/Harness/Mod/Caller{idx}.py', f'class Caller{idx}:\n\tdef run(self, items: list[int], store: dict[str, int]) -> list[int]:\n\t\tstore.clear()\n\t\titems.append({idx})\n\t\treturn items\n')
			oop_spec = '## Architecture (Software Design Patterns)\n- **Pattern:** Memento\n- **Category:** Behavioral\n- **Intent:** Persist hook timing entries with canonical OOP names.\n- **Participants:** `scripts/Df/Harness/Hook/HookTimingLogRepository.py` (`HookTimingLogRepository`, new single-class module)\n- **Collaboration:** Callers invoke `HookTimingLogRepository.append`, `HookTimingLogRepository.clear`, and `HookTimingLogRepository.span`.\n- **Consequences:** Canonical OOP method names are never censored by XREF_METHOD_COLLISION.\n'
			chk = PrePrepareStaticGate.check('design', spec_text=oop_spec, repo=repo)
			self.assertTrue(chk['valid'], chk)
			self.assertFalse(any(('XREF_METHOD_COLLISION' in v for v in chk['violations'])), chk)
	# @used-by :mod:`unittest`
	def test_04_impact_manifest_builder_derives_deterministic_allowed_cross_imports(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td) / 'repo'
			self.__write_py(repo, 'scripts/Df/Harness/lib/storage.py', 'def save_blob() -> None:\n\tpass\n')
			self.__write_py(repo, 'scripts/Df/Harness/Arch/Bar.py', 'class Bar:\n\tpass\n')
			self.__write_py(repo, 'scripts/Df/Harness/Arch/Foo.py', 'from Df.Harness.Arch.Bar import Bar\nfrom Df.Harness.lib.storage import save_blob\nclass Foo:\n\tdef run(self) -> None:\n\t\tBar()\n\t\tsave_blob()\n')
			spec = '## Architecture (Software Design Patterns)\n- **Pattern:** Proxy\n- **Category:** Structural\n- **Intent:** Delegate work to a new collaborator.\n- **Participants:** `scripts/Df/Harness/Arch/Foo.py` (`Foo`), `scripts/Df/Harness/Arch/NewComp.py` (`NewComp`, new single-class module)\n- **Collaboration:** `Foo.run` calls `NewComp.execute`.\n- **Allowed Cross-Imports:** `Df.Harness.Issue.EvidenceWorkspace`\n- **Consequences:** Deterministic import boundary.\n'
			res = SpecValidator().validate(spec, require_full_fields=True)
			manifest = ImpactManifestBuilder(repo).build(['scripts/Df/Harness/Arch/Foo.py'], spec_text=spec, declared_participants=res['participants'])
			allowed = set(manifest['allowed_cross_imports'])
			self.assertIn('Df.Harness.Arch.Bar', allowed)
			self.assertIn('Df.Harness.Arch.NewComp', allowed)
			self.assertIn('Df.Harness.lib', allowed)
			self.assertIn('Df.Harness.Issue.EvidenceWorkspace', allowed)
			root = Path(td) / 'proj'
			root.mkdir()
			prep = ReviewStore.prepare_package(root, _CID, kind='design', spec_text=spec, repo=repo, issue_url='https://github.com/dmitry-ai/harness/issues/575')
			pkg = json.loads((root / prep['package']).read_text(encoding='utf-8'))
			self.assertIn('Df.Harness.Arch.NewComp', pkg.get('allowed_cross_imports') or ())
	# @used-by :mod:`unittest`
	def test_05_resolve_default_repo_acyclic_kind_scoping_and_convergence_key_roundtrip(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td) / 'ws'
			code_repo = root / '\u2c0f/\u227b/\u2655/\u26ef'
			(code_repo / '.git').mkdir(parents=True)
			self.assertEqual(code_repo.resolve(), RepoReceiptSpecification.resolve_default_repo(root, None, kind='design'))
			self.assertEqual(code_repo.resolve(), RepoReceiptSpecification.resolve_default_repo(root, None, kind='code_diff'))
			self.assertIsNone(RepoReceiptSpecification.resolve_default_repo(root, None, kind='response'))
			self.__write_py(code_repo, 'scripts/Df/Harness/Arch/Sample.py', 'class Sample:\n\tpass\n')
			spec = '## Architecture (Software Design Patterns)\n- **Pattern:** Strategy\n- **Category:** Behavioral\n- **Intent:** Verify auto-resolved repo convergence key.\n- **Participants:** `scripts/Df/Harness/Arch/Sample.py` (`Sample`)\n- **Collaboration:** `Sample` executes.\n- **Consequences:** Single artifact key across PreToolUse and CLI.\n'
			prep = ReviewStore.prepare_package(root, _CID, kind='design', spec_text=spec, repo=None, issue_url=None)
			pkg = json.loads((root / prep['package']).read_text(encoding='utf-8'))
			self.assertEqual(code_repo.resolve().as_posix(), pkg['target_repo'])
			idx_path = root / '\ua616/data/arch-reviews/index.json'
			idx = json.loads(idx_path.read_text(encoding='utf-8'))
			key = ConvergenceLedger.artifact_key(None, 'design', target_repo=code_repo.resolve().as_posix())
			# 2026-12-14 "Remove HARD_BLOCKED and USER_ADR_REQUIRED round-cap locks from convergence gates": https://github.com/dmitry-ai/harness/issues/726
			idx.setdefault('convergence_ledgers', {})[key] = {'state': 'HARD_BLOCKED', 'thrash_reasons': ['cyclic_artifact_hash']}
			idx_path.write_text(json.dumps(idx), encoding='utf-8')
			cmd = f'python harness.py arch-prepare "{root.as_posix()}" --parent {_CID} --kind design --spec-file spec.md'
			parsed = ArchPrepareCommandParser.parse_prepare_commands(cmd, cwd=root)
			self.assertEqual(1, len(parsed))
			self.assertIsNone(EpistemicConvergenceGate.check('run_command', {'CommandLine': cmd}, {'cwd': root.as_posix(), 'conversationId': _CID}))
			ReviewStore.mark_package_dispatched(root, prep['package'], parent_id=_CID)
			blocked = EpistemicConvergenceGate.check('run_command', {'CommandLine': cmd}, {'cwd': root.as_posix(), 'conversationId': _CID})
			self.assertIsNotNone(blocked)
			self.assertIn('DISPATCHED', blocked or '')
			arch_dir = Path(__file__).resolve().parents[1] / 'scripts/Df/Harness/Arch'
			for pyf in arch_dir.glob('*.py'):
				tree = ast.parse(pyf.read_text(encoding='utf-8'))
				for node in ast.walk(tree):
					if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith('Df.Harness.Gate'):
						self.fail(f'Arch->Gate layer inversion in {pyf.name}: imports {node.module}')
	# 2026-12-25 "Remove XREF_METHOD_COLLISION from Tier-0 and route self-hosted Xref worktree gates": https://github.com/dmitry-ai/harness/issues/916
	# @used-by :mod:`unittest`
	def test_06_self_hosted_xref_gates_route_engine_edits_and_clean_rollout_commits(self) -> None:
		from Df.Harness.Gate.XrefChecker import XrefChecker
		from Df.Harness.Gate.XrefStagedGate import XrefStagedGate
		from Df.Harness.Gate.XrefWorktreeGate import XrefWorktreeGate
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve() / 'repo'
			eng_v1, eng_v2 = self.__seed_self_hosted_repo(repo)
			with patch('Df.Harness.Gate.XrefChecker.df_git_read_text', side_effect=AssertionError('HEAD == main must not spawn git diff')):
				self.assertFalse(XrefChecker.has_worktree_xref_diff(repo, 'main'))
			self.__git(repo, 'checkout', '-b', 'task/unrelated')
			self.__write_py(repo, 'scripts/other.py', '# @used-by unused\ndef g() -> int:\n\treturn 2\n')
			for args in (('add', 'scripts/other.py'), ('commit', '--no-verify', '-m', 'other'), ('checkout', 'main')):
				self.__git(repo, *args)
			self.__write_py(repo, 'scripts/Df/Harness/Xref/Engine.py', eng_v2)
			for args in (('add', 'scripts/Df/Harness/Xref/Engine.py'), ('commit', '--no-verify', '-m', 'main xref'), ('checkout', 'task/unrelated')):
				self.__git(repo, *args)
			self.assertFalse(XrefChecker.has_worktree_xref_diff(repo, 'main'))
			for args in (('checkout', 'main'), ('reset', '--hard', 'HEAD~1'), ('checkout', '-b', 'task/xref-up')):
				self.__git(repo, *args)
			self.__write_py(repo, 'scripts/Df/Harness/Xref/Engine.py', eng_v2)
			self.__git(repo, 'add', 'scripts/Df/Harness/Xref/Engine.py')
			self.__write_py(repo, 'scripts/Df/Harness/Xref/Engine.py', eng_v1)
			self.assertEqual([], XrefStagedGate(repo, ['scripts/Df/Harness/Xref/Engine.py'], use_index=True, strict=True).verify())
			js_stg = XrefStagedGate(repo, ['scripts/Df/Harness/Xref/Engine.py', 'web/ui.js'], use_index=True, strict=True).verify()
			self.assertTrue(any(('web/ui.js:1 missing SELF_HOST_V2_OK' in e for e in js_stg)), js_stg)
			self.__write_py(repo, 'scripts/Df/Harness/Xref/Engine.py', eng_v2)
			self.__git(repo, 'commit', '--no-verify', '-m', 'upgrade engine')
			wt_errs = XrefWorktreeGate(repo, 'main', strict=True).verify()
			self.assertTrue(any(('scripts/app.py:1 missing SELF_HOST_V2_OK' in e for e in wt_errs)), wt_errs)
			self.assertTrue(any(('web/ui.js:1 missing SELF_HOST_V2_OK' in e for e in wt_errs)), wt_errs)
			self.__write_py(repo, 'scripts/app.py', '# @used-by SELF_HOST_V2_OK\ndef f() -> int:\n\treturn 1\n')
			self.__write_py(repo, 'web/ui.js', '/** @used-by SELF_HOST_V2_OK */\nexport function render() { return 1; }\n')
			self.__git(repo, 'add', 'scripts/app.py', 'web/ui.js')
			self.assertEqual([], XrefStagedGate(repo, ['scripts/app.py', 'web/ui.js'], use_index=True, strict=True).verify())
			self.__git(repo, 'commit', '--no-verify', '-m', 'sync comments')
			self.assertEqual([], XrefWorktreeGate(repo, 'main', strict=True).verify())
if '__main__' == __name__:
	unittest.main()