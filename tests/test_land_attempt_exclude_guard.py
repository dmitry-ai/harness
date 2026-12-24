# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Prevent LandAttemptLedger from writing /ꘖ/data/ into .git/info/exclude": https://github.com/dmitry-ai/harness/issues/896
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
# @used-by :func:`_init_v2_meta_and_code()`
# @used-by :meth:`LandAttemptExcludeGuardTests.test_01_land_attempt_ledger_uses_isolated_subdir_and_preserves_telemetry_visibility()`
# @used-by :meth:`LandAttemptExcludeGuardTests.test_02_worktree_exclude_manager_rejects_protected_container_roots()`
def _git_proc(repo: Path, *args: str, check: bool=True) -> subprocess.CompletedProcess:
	return subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=check)
# @used-by :meth:`LandAttemptExcludeGuardTests.test_01_land_attempt_ledger_uses_isolated_subdir_and_preserves_telemetry_visibility()`
def _init_v2_meta_and_code(base: Path) -> tuple[Path, Path]:
	meta = base / 'proj'
	code = meta / '\u2c0f' / '\u227b' / '\u2655' / '\u26ef'
	(meta / '\ua616').mkdir(parents=True, exist_ok=True)
	code.mkdir(parents=True, exist_ok=True)
	(meta / '\ua616' / 'paths.json').write_text(json.dumps({'fs_version': 2, 'profile': 'v2_software', 'version': 1}), encoding='utf-8')
	(meta / '.gitignore').write_text('/\u2c0f/\u227b/\u2655/\u26ef/\n', encoding='utf-8')
	_git_proc(meta, 'init', '-b', 'main')
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	_git_proc(meta, 'config', 'core.excludesFile', (base / 'empty.ignore').as_posix())
	_git_proc(code, 'init', '-b', 'main')
	return (meta, code)
# @used-by :mod:`unittest`
class LandAttemptExcludeGuardTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_land_attempt_ledger_uses_isolated_subdir_and_preserves_telemetry_visibility(self) -> None:
		from Df.Harness.Git.LandAttemptLedger import LandAttemptLedger
		with tempfile.TemporaryDirectory() as td:
			meta, code = _init_v2_meta_and_code(Path(td).resolve())
			dp = LandAttemptLedger.default_path(code)
			self.assertEqual(('\ua616', 'data', 'land-attempts', 'land-attempts.jsonl'), dp.parts[-4:])
			LandAttemptLedger.record(code, worktree=code, candidate_tree_sha='abc', main_head_sha='def', workers=4, res={'landed': True, 'valid': True}, turn_key='tk-1')
			exclude_lines = (meta / '.git/info/exclude').read_text(encoding='utf-8').splitlines()
			self.assertIn('/\ua616/data/land-attempts/', exclude_lines)
			self.assertNotIn('/\ua616/data/', exclude_lines)
			tel_check = _git_proc(meta, 'check-ignore', '-q', '\ua616/data/telemetry/turn-metrics.jsonl', check=False)
			self.assertEqual(1, tel_check.returncode)
			led_check = _git_proc(meta, 'check-ignore', '-q', '\ua616/data/land-attempts/land-attempts.jsonl', check=False)
			self.assertEqual(0, led_check.returncode)
	# @used-by :mod:`unittest`
	def test_02_worktree_exclude_manager_rejects_protected_container_roots(self) -> None:
		from Df.Harness.Git.WorktreeExcludeManager import WorktreeExcludeManager
		with tempfile.TemporaryDirectory() as td:
			meta = Path(td).resolve() / 'meta'
			meta.mkdir(parents=True, exist_ok=True)
			_git_proc(meta, 'init', '-b', 'main')
			# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
			_git_proc(meta, 'config', 'core.excludesFile', (Path(td).resolve() / 'empty.ignore').as_posix())
			for rel in ('\ua616', '\ua616/data', '\ua66e', '\U0001f56e'):
				with self.assertRaises(ValueError):
					WorktreeExcludeManager(meta / rel).ensure()
			exclude_txt = (meta / '.git/info/exclude').read_text(encoding='utf-8')
			for rel in ('\ua616', '\ua616/data', '\ua66e', '\U0001f56e'):
				self.assertNotIn(f'/{rel}/', exclude_txt.splitlines())
			res = WorktreeExcludeManager(meta / '\ua616/data/land-attempts').ensure()
			self.assertTrue(res['excluded'])
			self.assertEqual('/\ua616/data/land-attempts/', res['pattern'])
if '__main__' == __name__:
	unittest.main()