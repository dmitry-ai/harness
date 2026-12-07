# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add Tier-0 static preflight and transitive impact manifest to arch-prepare": https://github.com/dmitry-ai/harness/issues/571
from __future__ import annotations
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_ISSUE = 'https://github.com/dmitry-ai/harness/issues/571'
_PARENT = '4557acdd-b085-4a82-a7d4-4ae0a00c1844'
_SPEC = '- **Pattern:** Strategy  \n- **Category:** Behavioral  \n- **Intent:** Swap engine rules cleanly.  \n- **Participants:** `scripts/Df/Harness/Arch/AlphaMod.py` (`AlphaMod`)  \n- **Collaboration:** AlphaMod executes rules.  \n- **Consequences:** Single-class isolation.  \n'
# @used-by :func:`_seed_git_repo()`
def _git(repo: Path, *args: str) -> None:
	subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
# @used-by :meth:`PrePrepareStaticGateTests.test_02_syntax_and_single_class_module_violations_fail_tier0()`
# @used-by :meth:`PrePrepareStaticGateTests.test_03_breaking_symbol_removal_blocks_omitted_consumer_and_passes_when_covered()`
# @used-by :meth:`PrePrepareStaticGateTests.test_04_transitive_consumers_used_by_and_cycles_in_impact_manifest()`
def _seed_git_repo(repo: Path, files: dict[str, str]) -> Path:
	for rel, content in files.items():
		p = repo / rel
		p.parent.mkdir(parents=True, exist_ok=True)
		p.write_text(content, encoding='utf-8', newline='\n')
	_git(repo, 'init', '-b', 'main')
	_git(repo, 'config', 'user.email', 'test@example.com')
	_git(repo, 'config', 'user.name', 'Test')
	_git(repo, 'add', '.')
	_git(repo, 'commit', '--no-verify', '-m', 'init')
	return repo
class PrePrepareStaticGateTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_incomplete_design_spec_fails_tier0_without_package_or_index_mutation(self) -> None:
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			bad_spec = '- **Pattern:** Strategy  \n- **Category:** Behavioral  \n- **Intent:** Missing participants and consequences.  \n'
			with self.assertRaisesRegex(ValueError, 'PRE-PREPARE-STATIC-GATE.*SPEC_FIELDS_INCOMPLETE'):
				ReviewStore.prepare_package(proj, _PARENT, kind='design', spec_text=bad_spec, issue_url=_ISSUE)
			self.assertFalse((proj / '\ua616/data/arch-reviews/index.json').exists())
			pkgs_dir = proj / '\ua616/data/arch-reviews/packages'
			self.assertEqual([], list(pkgs_dir.glob('*.json')) if pkgs_dir.is_dir() else [])
	# @used-by :mod:`unittest`
	def test_02_syntax_and_single_class_module_violations_fail_tier0(self) -> None:
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			repo = _seed_git_repo(base / 'repo', {
				'scripts/Df/Harness/Arch/BadMulti.py': 'class BadMulti:\n\tpass\nclass ExtraHelper:\n\tpass\n',
				'scripts/Df/Harness/Arch/BrokenSyntax.py': 'class BrokenSyntax(\n',
				'scripts/Df/Harness/Arch/GoodMod.py': 'class GoodMod:\n\tdef run(self) -> int:\n\t\treturn 1\n',
				'scripts/Df/Harness/Arch/WrongStem.py': 'class DifferentName:\n\tpass\n',
				'scripts/Df/Harness/lib/util_helpers.py': 'class One:\n\tpass\nclass Two:\n\tpass\n',
			})
			with self.assertRaisesRegex(ValueError, 'PRE-PREPARE-STATIC-GATE.*SINGLE_CLASS_MODULE_VIOLATION'):
				ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_SPEC, repo=repo, files=['scripts/Df/Harness/Arch/BadMulti.py'], issue_url=_ISSUE)
			with self.assertRaisesRegex(ValueError, 'PRE-PREPARE-STATIC-GATE.*SINGLE_CLASS_MODULE_VIOLATION'):
				ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_SPEC, repo=repo, files=['scripts/Df/Harness/Arch/WrongStem.py'], issue_url=_ISSUE)
			with self.assertRaisesRegex(ValueError, 'PRE-PREPARE-STATIC-GATE.*AST_SYNTAX_ERROR'):
				ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_SPEC, repo=repo, files=['scripts/Df/Harness/Arch/BrokenSyntax.py'], issue_url=_ISSUE)
			self.assertFalse((proj / '\ua616/data/arch-reviews/index.json').exists())
			ok_lib = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_SPEC, repo=repo, files=['scripts/Df/Harness/lib/util_helpers.py'], issue_url=_ISSUE)
			self.assertTrue(ok_lib['valid'])
			ok_good = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_SPEC, repo=repo, files=['scripts/Df/Harness/Arch/GoodMod.py'], issue_url=_ISSUE)
			self.assertTrue(ok_good['valid'])
	# @used-by :mod:`unittest`
	def test_03_breaking_symbol_removal_blocks_omitted_consumer_and_passes_when_covered(self) -> None:
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			repo = _seed_git_repo(base / 'repo', {
				'scripts/Df/Harness/Git/CdpAudit.py': '_CDP_PROTOCOL_RE = "re"\nclass CdpAudit:\n\tdef detect(self) -> bool:\n\t\treturn True\n',
				'scripts/Df/Harness/Gate/BrowserGate.py': 'from Df.Harness.Git.CdpAudit import _CDP_PROTOCOL_RE, CdpAudit\nclass BrowserGate:\n\tdef check(self) -> str:\n\t\treturn _CDP_PROTOCOL_RE\n',
			})
			(repo / 'scripts/Df/Harness/Git/CdpAudit.py').write_text('class CdpAudit:\n\tdef detect(self) -> bool:\n\t\treturn True\n', encoding='utf-8', newline='\n')
			narrow_spec = '- **Pattern:** Facade  \n- **Category:** Structural  \n- **Intent:** Clean up CdpAudit.  \n- **Participants:** `scripts/Df/Harness/Git/CdpAudit.py` (`CdpAudit`)  \n- **Collaboration:** CdpAudit runs detection.  \n- **Consequences:** Simplified module.  \n'
			with self.assertRaisesRegex(ValueError, 'PRE-PREPARE-STATIC-GATE.*OMITTED_BREAKING_CONSUMER.*BrowserGate'):
				ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=narrow_spec, repo=repo, files=['scripts/Df/Harness/Git/CdpAudit.py'], issue_url=_ISSUE)
			self.assertFalse((proj / '\ua616/data/arch-reviews/index.json').exists())
			covered_spec = narrow_spec.replace('(`CdpAudit`)', '(`CdpAudit`), `scripts/Df/Harness/Gate/BrowserGate.py` (`BrowserGate`)')
			prep_ok = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=covered_spec, repo=repo, files=['scripts/Df/Harness/Git/CdpAudit.py'], issue_url=_ISSUE)
			self.assertTrue(prep_ok['valid'])
			manifest = prep_ok['impact_manifest']
			self.assertIn('scripts/Df/Harness/Gate/BrowserGate.py', manifest['direct_consumers'])
			self.assertEqual([], manifest['omitted_breaking_consumers'])
			self.assertTrue(any(('_CDP_PROTOCOL_RE' == c['symbol'] for c in manifest['breaking_symbol_changes'])))
	# @used-by :mod:`unittest`
	def test_04_transitive_consumers_used_by_and_cycles_in_impact_manifest(self) -> None:
		from Df.Harness.Arch.ImpactManifestBuilder import ImpactManifestBuilder
		from Df.Harness.Arch.ReviewStore import ReviewStore
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj = base / 'proj'
			repo = _seed_git_repo(base / 'repo', {
				'scripts/Df/Harness/Arch/CoreMod.py': '# @used-by :meth:`Df.Harness.Arch.UsedByConsumer.UsedByConsumer.run()`\nclass CoreMod:\n\tdef __priv(self) -> int:\n\t\treturn 1\n\tdef run(self) -> int:\n\t\treturn self.__priv()\n',
				'scripts/Df/Harness/Arch/MidMod.py': 'from Df.Harness.Arch.CoreMod import CoreMod\nclass MidMod:\n\tdef call(self) -> int:\n\t\treturn CoreMod().run()\n',
				'scripts/Df/Harness/Arch/TopMod.py': 'from Df.Harness.Arch.MidMod import MidMod\nclass TopMod:\n\tdef call(self) -> int:\n\t\treturn MidMod().call()\n',
				'scripts/Df/Harness/Arch/UsedByConsumer.py': 'class UsedByConsumer:\n\tdef run(self) -> int:\n\t\treturn 1\n',
				'scripts/Df/Harness/Arch/CycleA.py': 'from Df.Harness.Arch.CycleB import CycleB\nclass CycleA:\n\tpass\n',
				'scripts/Df/Harness/Arch/CycleB.py': 'from Df.Harness.Arch.CycleA import CycleA\nclass CycleB:\n\tpass\n',
				'tests/test_core_mod.py': 'from Df.Harness.Arch.CoreMod import CoreMod\n',
			})
			(repo / 'scripts/Df/Harness/Arch/CoreMod.py').write_text('# @used-by :meth:`Df.Harness.Arch.UsedByConsumer.UsedByConsumer.run()`\nclass CoreMod:\n\tdef __priv(self) -> int:\n\t\treturn 2\n\tdef run(self) -> int:\n\t\treturn self.__priv()\n', encoding='utf-8', newline='\n')
			prep = ReviewStore.prepare_package(proj, _PARENT, kind='code_diff', spec_text=_SPEC, repo=repo, files=['scripts/Df/Harness/Arch/CoreMod.py'], issue_url=_ISSUE)
			self.assertTrue(prep['valid'])
			man = prep['impact_manifest']
			self.assertEqual(['scripts/Df/Harness/Arch/MidMod.py', 'scripts/Df/Harness/Arch/UsedByConsumer.py'], man['direct_consumers'])
			self.assertEqual(['scripts/Df/Harness/Arch/MidMod.py', 'scripts/Df/Harness/Arch/TopMod.py', 'scripts/Df/Harness/Arch/UsedByConsumer.py'], man['transitive_consumers'])
			self.assertNotIn('tests/test_core_mod.py', man['transitive_consumers'])
			self.assertLess(man['dependency_order'].index('scripts/Df/Harness/Arch/CoreMod.py'), man['dependency_order'].index('scripts/Df/Harness/Arch/MidMod.py'))
			self.assertLess(man['dependency_order'].index('scripts/Df/Harness/Arch/MidMod.py'), man['dependency_order'].index('scripts/Df/Harness/Arch/TopMod.py'))
			pkg = json.loads((proj / prep['package']).read_text(encoding='utf-8'))
			self.assertEqual(man, pkg['impact_manifest'])
			cyc = ImpactManifestBuilder(repo).build(['scripts/Df/Harness/Arch/CycleA.py'])
			self.assertEqual(['scripts/Df/Harness/Arch/CycleA.py', 'scripts/Df/Harness/Arch/CycleB.py'], cyc['cycle_nodes'])
if '__main__' == __name__:
	unittest.main()
