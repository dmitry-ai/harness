# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Route StagedGates per-file checks through GateEngine GIT_STAGED pipeline": https://github.com/dmitry-ai/harness/issues/890
from __future__ import annotations
from pathlib import Path
from unittest import mock
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :meth:`StagedGatesAspectEngineTests.test_02_staged_gates_reads_index_once_per_file_and_enforces_code4_sleep_and_all_staged_guards()`
# @used-by :meth:`StagedGatesAspectEngineTests.test_04_r1_fixes_dotfile_surface_prefix_normalization_and_non_target_zero_git_show()`
def _git(repo: Path, *args: str) -> str:
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True)
	return (proc.stdout or '').strip()
# @used-by :mod:`unittest`
class StagedGatesAspectEngineTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_aspect_catalog_registers_git_staged_hard_invariants_lazily(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.Polarity import Polarity
		from Df.Harness.Aspect.Stage import Stage
		expected_hard = frozenset({'staged.ast_guards', 'staged.gate_policy_invariant', 'staged.hook_specs', 'staged.issue_comment', 'staged.subprocess_hygiene'})
		self.assertEqual(expected_hard, AspectCatalog.STAGED_HARD_ASPECT_IDS)
		self.assertEqual(AspectCatalog.PYTHON_CODE_STYLE_ASPECT_IDS | AspectCatalog.NON_PY_CODE_STYLE_ASPECT_IDS | expected_hard, AspectCatalog.GIT_STAGED_ASPECT_IDS)
		lazy_mods = ('Df.Harness.Aspect.Checks.StagedAstGuardsCheck', 'Df.Harness.Aspect.Checks.StagedGatePolicyCheck', 'Df.Harness.Aspect.Checks.StagedHookSpecsCheck', 'Df.Harness.Aspect.Checks.StagedIssueCommentCheck', 'Df.Harness.Aspect.Checks.StagedSubprocessHygieneCheck')
		for mod in lazy_mods:
			sys.modules.pop(mod, None)
		reg = AspectCatalog.build_registry()
		for mod in lazy_mods:
			self.assertNotIn(mod, sys.modules)
		waivable_ids = {s.id for s in reg.waivable_specs()}
		for aid in expected_hard:
			spec = reg.get(aid)
			self.assertIsNotNone(spec)
			assert None is not spec
			self.assertEqual(Polarity.HARD_INVARIANT, spec.polarity)
			self.assertFalse(spec.waivable)
			self.assertEqual(frozenset({Stage.GIT_STAGED}), spec.stages)
			self.assertIn('any', spec.allowed_surfaces)
			self.assertNotIn(aid, waivable_ids)
	# @used-by :mod:`unittest`
	def test_02_staged_gates_reads_index_once_per_file_and_enforces_code4_sleep_and_all_staged_guards(self) -> None:
		from Df.Harness.Gate.StagedGates import StagedGates
		from Df.Harness.Tdd.Enforcement import Enforcement
		bad_py = '# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nimport subprocess\nimport time\n# @used-by :mod:`unittest`\ndef test_bad(x):\n\tif x == None:\n\t\ttime.sleep(1.5)\n\t\tsubprocess.run(["echo"])\n\treturn 1\n'
		clean_py = '# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# @used-by :mod:`unittest`\ndef test_bad(x):\n\treturn 1 if None is x else 2\n'
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			_git(repo, 'init', '-b', 'main')
			_git(repo, 'config', 'user.email', 't@e.com')
			_git(repo, 'config', 'user.name', 'T')
			(repo / 'tests').mkdir()
			tp = repo / 'tests/test_staged_bad.py'
			tp.write_text(bad_py, encoding='utf-8')
			_git(repo, 'add', 'tests/test_staged_bad.py')
			tp.write_text(clean_py, encoding='utf-8')
			reads = {'n': 0}
			orig_idx = Enforcement.git_index_text
			# @used-by :meth:`StagedGatesAspectEngineTests.test_02_staged_gates_reads_index_once_per_file_and_enforces_code4_sleep_and_all_staged_guards()`
			def _spy_idx(r_path, rel):
				if 'tests/test_staged_bad.py' == rel:
					reads['n'] += 1
				return orig_idx(r_path, rel)
			with mock.patch.object(Enforcement, 'git_index_text', side_effect=_spy_idx):
				per_file_errs = StagedGates(repo, ['tests/test_staged_bad.py'], use_index=True).verify_per_file()
			self.assertEqual(1, reads['n'])
			self.assertTrue(any((e.startswith('CODE-4 (') for e in per_file_errs)))
			self.assertTrue(any(('SUBPROCESS-HYGIENE' in e for e in per_file_errs)))
			self.assertTrue(any(('Non-Yoda' in e for e in per_file_errs)))
			self.assertEqual([], StagedGates(repo, ['tests/test_staged_bad.py'], use_index=False).verify_per_file())
	# @used-by :mod:`unittest`
	def test_03_staged_checks_enforce_hook_specs_ast_guards_and_gate_policy_invariants(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		eng = GateEngine(AspectCatalog.sub_registry(AspectCatalog.STAGED_HARD_ASPECT_IDS))
		dup_hooks = json.dumps({'hooks': {'PreToolUse': [{'matcher': 'write_file', 'hooks': [{'command': 'python check_rules_and_server_gate.py'}]}, {'matcher': 'write_file', 'hooks': [{'command': 'python check_rules_and_server_gate.py'}]}]}})
		t1, c1 = StageAdapter.for_git_staged('platforms/antigravity/hooks.json', dup_hooks)
		r1 = eng.evaluate(Stage.GIT_STAGED, t1, c1)
		self.assertEqual('deny', r1['decision'])
		self.assertIn('staged.hook_specs', {v.aspect_id for v in r1['violations']})
		t2, c2 = StageAdapter.for_git_staged('scripts/Df/Harness/Gate/BadGate.py', 'import shlex\nMAX_TOOL_STEPS = 10\n')
		r2 = eng.evaluate(Stage.GIT_STAGED, t2, c2)
		self.assertEqual('deny', r2['decision'])
		self.assertTrue({'staged.ast_guards', 'staged.gate_policy_invariant'} <= {v.aspect_id for v in r2['violations']})
		dup_auth = '# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nx = 1\n'
		t3, c3 = StageAdapter.for_git_staged('scripts/Df/Harness/Gate/BadAuthor.py', dup_auth)
		r3 = eng.evaluate(Stage.GIT_STAGED, t3, c3)
		self.assertEqual('deny', r3['decision'])
		self.assertIn('staged.issue_comment', {v.aspect_id for v in r3['violations']})
		from Df.Harness.Gate.CommandRegexBanSpecification import CommandRegexBanSpecification
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / 'scripts/Df/Harness/Gate').mkdir(parents=True)
			(repo / 'scripts/Df/Harness/Gate/BadGate.py').write_text('import shlex\n', encoding='utf-8')
			self.assertTrue(CommandRegexBanSpecification.verify_staged(repo, ['scripts/Df/Harness/Gate/BadGate.py'], use_index=False))
	# @used-by :mod:`unittest`
	def test_04_r1_fixes_dotfile_surface_prefix_normalization_and_non_target_zero_git_show(self) -> None:
		from Df.Harness.Gate.StagedGates import StagedGates
		from Df.Harness.Tdd.Enforcement import Enforcement
		self.assertEqual('.github/scripts/a.py', StagedGates.norm_rel('./.github/scripts/a.py'))
		self.assertEqual('.git/config', StagedGates.norm_rel('.git/config'))
		self.assertEqual('.eslintrc.js', StagedGates.norm_rel('/.eslintrc.js'))
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			_git(repo, 'init', '-b', 'main')
			_git(repo, 'config', 'user.email', 't@e.com')
			_git(repo, 'config', 'user.name', 'T')
			(repo / 'scripts/Df/Core/lib/fs').mkdir(parents=True)
			dot_py = repo / 'scripts/Df/Core/lib/fs/.py'
			dot_py.write_text('# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk\ndef f(x):\n\n    return "hi"\n', encoding='utf-8')
			(repo / '.github/scripts').mkdir(parents=True)
			gh_py = repo / '.github/scripts/a.py'
			gh_py.write_text('# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk\ndef g(x):\n\tif x == None:\n\t\treturn 1\n\treturn 2\n', encoding='utf-8')
			(repo / 'README.md').write_text('# Hello\n', encoding='utf-8')
			_git(repo, 'add', 'scripts/Df/Core/lib/fs/.py', '.github/scripts/a.py', 'README.md')
			errs_dot = StagedGates(repo, ['scripts/Df/Core/lib/fs/.py', '.github/scripts/a.py', '.git/config'], use_index=True).verify_per_file()
			self.assertTrue(any(('Blank line' in e and 'fs/.py' in e for e in errs_dot)))
			self.assertTrue(any(('Non-Yoda' in e and '.github/scripts/a.py' in e for e in errs_dot)))
			idx_calls = {'n': 0}
			orig_idx = Enforcement.git_index_text
			# @used-by :meth:`StagedGatesAspectEngineTests.test_04_r1_fixes_dotfile_surface_prefix_normalization_and_non_target_zero_git_show()`
			def _spy_idx(r_path, rel):
				idx_calls['n'] += 1
				return orig_idx(r_path, rel)
			with mock.patch.object(Enforcement, 'git_index_text', side_effect=_spy_idx):
				self.assertEqual([], StagedGates(repo, ['README.md', 'logo.png', 'notes.txt'], use_index=True).verify_per_file())
			self.assertEqual(0, idx_calls['n'])
if '__main__' == __name__:
	unittest.main()