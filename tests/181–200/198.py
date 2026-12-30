# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import json
import os
import tempfile
import unittest
# 2026-12-31
# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
# https://github.com/dmitry-ai/harness/issues/1446
class T198(unittest.TestCase):
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		from Df.Harness.lib.path_resolve import dfh_load_registry
		from Df.Harness.lib.path_state import dfh_clear_registry_cache
		with tempfile.TemporaryDirectory() as td:
			code, store, _ = T198._seed_primary(Path(td), 'paths.json', T198._min_paths_doc('X'))
			p_file = code / 'paths.json'
			pad_raw = (json.dumps(T198._min_paths_doc('X', 'A' * 22300)) + '\n').encode('utf-8')
			p_file.write_bytes(pad_raw)
			(store / 'releases/cur1/paths.json').write_bytes(pad_raw)
			st0 = os.lstat(p_file)
			with mock.patch.dict(os.environ, {'HARNESS_RUNTIME_STORE': str(store)}, clear=False):
				dfh_clear_registry_cache()
				reg0 = dfh_load_registry(p_file)
				p_file.write_bytes(b'\x00' * st0.st_size)
				os.utime(p_file, ns=(st0.st_atime_ns, st0.st_mtime_ns))
				reg1 = dfh_load_registry(p_file)
			self.assertEqual((st0.st_size, reg0.resolved_variables['HARNESS_ROOT'], pad_raw), (len(p_file.read_bytes()), reg1.resolved_variables['HARNESS_ROOT'], p_file.read_bytes()))
			self.assertNotIn(b'\x00', p_file.read_bytes())
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t2(self) -> None:
		from Df.Harness.Config.LkgConfigHealer import LkgConfigHealer
		with tempfile.TemporaryDirectory() as td:
			code, store, _ = T198._seed_primary(Path(td), 'paths.json', {'variables': {'SRC': 'cur'}})
			p_file = code / 'paths.json'
			(store / 'releases/cur1/paths.json').write_bytes(b'\x00' * 32)
			T198._write_rel(store, 'prev1', 'paths.json', '{"variables": {"SRC": "prev"}}\n')
			(store / 'current.json').write_text('{"current": "cur1", "previous": "prev1"}\n', encoding='utf-8')
			p_file.write_bytes(b'\x00' * 64)
			obj1, h1 = LkgConfigHealer.load_json_with_heal(p_file, store_dir=store)
			(store / 'current.json').write_bytes(b'\x00' * 16)
			(store / 'releases/prev1/paths.json').write_bytes(b'')
			T198._write_rel(store, 'newest', 'paths.json', '{"variables": {"SRC": "newest"}}\n')
			p_file.write_bytes(b'')
			obj2, h2 = LkgConfigHealer.load_json_with_heal(p_file, store_dir=store)
			(store / 'releases/newest/paths.json').write_bytes(b'\x00')
			p_file.write_bytes(b'\x00' * 10)
			with mock.patch('Df.Harness.Config.LkgConfigHealer.subprocess.run', return_value=SimpleNamespace(returncode=0, stdout=b'{"variables": {"SRC": "git"}}\n')):
				obj3, h3 = LkgConfigHealer.load_json_with_heal(p_file, store_dir=store)
			self.assertEqual(((True, 'prev'), (True, 'newest'), (True, 'git')), ((h1, obj1['variables']['SRC']), (h2, obj2['variables']['SRC']), (h3, obj3['variables']['SRC'])))
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t3(self) -> None:
		from Df.Harness.Config.LkgConfigHealer import LkgConfigHealer
		with tempfile.TemporaryDirectory() as td:
			code, store, _ = T198._seed_primary(Path(td), 'paths.json', {'variables': {'SRC': 'cur'}})
			p_file, broken = (code / 'paths.json', b'{"variables": {')
			p_file.write_bytes(broken)
			with self.assertRaises(ValueError):
				LkgConfigHealer.load_json_with_heal(p_file, store_dir=store)
			self.assertEqual(broken, p_file.read_bytes())
			p_file.write_bytes(b'\x00' * 16)
			with mock.patch.dict(os.environ, {'HARNESS_RUNTIME_STORE': ''}, clear=False), self.assertRaises(ValueError):
				LkgConfigHealer.load_json_with_heal(p_file)
			self.assertEqual(b'\x00' * 16, p_file.read_bytes())
			wt_p = T198._seed_worktree_cfg(Path(td), b'\x00' * 16)
			with self.assertRaises(ValueError):
				LkgConfigHealer.load_json_with_heal(wt_p, store_dir=store)
			self.assertEqual(b'\x00' * 16, wt_p.read_bytes())
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t4(self) -> None:
		from Df.Harness.lib.runtime_cache import dfh_clear_runtime_cache, dfh_load_cached_settings
		with tempfile.TemporaryDirectory() as td:
			rt_doc = {'platforms': {'antigravity': {'enabled': True, 'instances': {}}}, 'version': 2}
			code, store, _ = T198._seed_primary(Path(td), 'runtime.json', rt_doc)
			(code / 'paths.json').write_text(json.dumps(T198._min_paths_doc('X')) + '\n', encoding='utf-8')
			rt_file = code / 'runtime.json'
			st0 = os.lstat(rt_file)
			with mock.patch.dict(os.environ, {'HARNESS_RUNTIME_STORE': str(store)}, clear=False):
				dfh_clear_runtime_cache()
				cfg0 = dfh_load_cached_settings(rt_file, lambda _v: None)
				rt_file.write_bytes(b'\x00' * st0.st_size)
				os.utime(rt_file, ns=(st0.st_atime_ns, st0.st_mtime_ns))
				cfg1 = dfh_load_cached_settings(rt_file, lambda _v: None)
			self.assertEqual((cfg0['version'], 2), (cfg1['version'], json.loads(rt_file.read_text(encoding='utf-8'))['version']))
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t5(self) -> None:
		from Df.Harness.Config.LkgConfigHealer import LkgConfigHealer
		with tempfile.TemporaryDirectory() as td:
			_, store, _ = T198._seed_primary(Path(td), 'paths.json', {'variables': {'SRC': 'cur'}})
			snap = store / 'releases/cur1'
			(snap / 'scripts').mkdir(parents=True, exist_ok=True)
			(snap / 'scripts/check_rules_and_server_gate.py').write_text('# stub\n', encoding='utf-8')
			(snap / 'snapshot.json').write_text('{"release": "cur1"}\n', encoding='utf-8')
			(snap / 'paths.json').write_bytes(b'\x00' * 16)
			foreign = Path(td) / 'other_repo'
			(foreign / '.git').mkdir(parents=True, exist_ok=True)
			(foreign / 'paths.json').write_bytes(b'\x00' * 16)
			self.assertEqual((False, False), (LkgConfigHealer.is_healable_target(snap / 'paths.json', store_dir=store), LkgConfigHealer.is_healable_target(foreign / 'paths.json', store_dir=store)))
			for target in (snap / 'paths.json', foreign / 'paths.json'):
				with self.assertRaises(ValueError):
					LkgConfigHealer.load_json_with_heal(target, store_dir=store)
				self.assertEqual(b'\x00' * 16, target.read_bytes())
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t6(self) -> None:
		from Df.Harness.lib.path_resolve import dfh_load_registry
		from Df.Harness.lib.path_state import OVERLAY_TTL_STATE, PROJECT_PATHS_CACHE, dfh_clear_registry_cache
		from Df.Harness.lib.runtime_cache import _SETTINGS_CACHE, _file_stat_key, dfh_load_cached_settings
		with tempfile.TemporaryDirectory() as td:
			p_file, rt_file, store, p_raw = T198._seed_pair(Path(td))
			with mock.patch.dict(os.environ, {'HARNESS_RUNTIME_STORE': str(store)}, clear=False):
				dfh_clear_registry_cache()
				dfh_load_cached_settings(rt_file, lambda _v: None)
				PROJECT_PATHS_CACHE[('stale',)] = object()
				OVERLAY_TTL_STATE.update({'expires_at': 9e9, 'reg_path': p_file.resolve()})
				T198._corrupt_tail_same_stat(p_file)
				dfh_load_registry(p_file)
				evicted = (('stale',) not in PROJECT_PATHS_CACHE, None is OVERLAY_TTL_STATE['reg_path'], 0 == len(_SETTINGS_CACHE))
				T198._corrupt_tail_same_stat(rt_file)
				cfg = dfh_load_cached_settings(rt_file, lambda _v: None)
				cached_rt = next(iter(_SETTINGS_CACHE))[0]
			self.assertEqual(((True, True, True), p_raw, 2, _file_stat_key(rt_file)), (evicted, p_file.read_bytes(), cfg['version'], cached_rt))
	# 2026-12-31
	# "Detect and repair NUL-corrupted tracked files in doctor --repair":
	# https://github.com/dmitry-ai/harness/issues/1448
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t7(self) -> None:
		from Df.Harness.Config.LkgConfigHealer import LkgConfigHealer
		with tempfile.TemporaryDirectory() as td:
			code, _, _ = T198._seed_primary(Path(td), 'paths.json', {'version': 1})
			dot_p, gi_p, cfg_p, lnk_p = (code / 'sub' / '.py', code / '.gitignore', code / 'cfg.toml', code / 'link.toml')
			dot_p.parent.mkdir(parents=True, exist_ok=True)
			for p, raw in ((cfg_p, b'k = 1\x00\n'), (dot_p, b'x = 1\x00\n'), (gi_p, b'*\x00\n'), (code / 'empty.txt', b''), (code / 'logo.png', b'\x89PNG\x00'), (lnk_p, b'\x00' * 4)):
				p.write_bytes(raw)
			ls_out = b'paths.json\x00cfg.toml\x00sub/.py\x00.gitignore\x00empty.txt\x00logo.png\x00link.toml\x00'
			head_map = {'HEAD:.gitignore': b'*.tmp\n', 'HEAD:cfg.toml': b'k = 1\n', 'HEAD:sub/.py': b'x = 1\n'}
			with mock.patch('Df.Harness.Config.LkgConfigHealer.subprocess.run', side_effect=lambda cmd, **_k: SimpleNamespace(returncode=0, stdout=ls_out if 'ls-files' in cmd else head_map.get(cmd[-1], b''))), mock.patch.object(Path, 'is_symlink', new=lambda self_p: 'link.toml' == self_p.name):
				chk = LkgConfigHealer.repair_nul_tracked_files(code, repair=False)
				rep = LkgConfigHealer.repair_nul_tracked_files(code, repair=True)
			self.assertEqual((['.gitignore', 'cfg.toml', 'sub/.py'], False, ['.gitignore', 'cfg.toml', 'sub/.py'], True, b'k = 1\n', b'x = 1\n', b'*.tmp\n', b'\x00' * 4), (chk['corrupted'], chk['valid'], rep['repaired'], rep['valid'], cfg_p.read_bytes(), dot_p.read_bytes(), gi_p.read_bytes(), lnk_p.read_bytes()))
	# 2026-12-31
	# "Detect and repair NUL-corrupted tracked files in doctor --repair":
	# https://github.com/dmitry-ai/harness/issues/1448
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t8(self) -> None:
		from Df.Harness.Config.LkgConfigHealer import LkgConfigHealer
		with tempfile.TemporaryDirectory() as td:
			code, _, _ = T198._seed_primary(Path(td), 'paths.json', {'version': 1})
			target = code / 'cfg.toml'
			target.write_bytes(b'\x00' * 8)
			with mock.patch('Df.Harness.Config.LkgConfigHealer.subprocess.run', return_value=SimpleNamespace(returncode=128, stdout=b'')):
				ls_fail = LkgConfigHealer.repair_nul_tracked_files(code, repair=False)
			with mock.patch('Df.Harness.Config.LkgConfigHealer.subprocess.run', side_effect=lambda cmd, **_k: SimpleNamespace(returncode=0 if 'ls-files' in cmd else 1, stdout=b'cfg.toml\x00' if 'ls-files' in cmd else b'')):
				fail_rep = LkgConfigHealer.repair_nul_tracked_files(code, repair=True)
			self.assertEqual((False, ['<git ls-files>'], ['cfg.toml'], False, b'\x00' * 8), (ls_fail['valid'], ls_fail['failed'], fail_rep['failed'], fail_rep['valid'], target.read_bytes()))
	# 2026-12-31
	# "Detect and repair NUL-corrupted tracked files in doctor --repair":
	# https://github.com/dmitry-ai/harness/issues/1448
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t9(self) -> None:
		from Df.Harness.Upwork.CliRunner import CliRunner
		from Df.Harness.Upwork.DoctorAuditor import DoctorAuditor
		from agent_tools import upwork_project as up
		seen: list[object] = []
		args = SimpleNamespace(command='doctor', repair=True)
		cfg = {'daily_root': 'd', 'platforms': {'antigravity': {'adapter': 'antigravity', 'enabled': True, 'instances': {}}}, 'workspace_root': '.'}
		with mock.patch('agent_tools.cli_common.dump_json'):
			rc1 = CliRunner(args, doctor_fn=lambda repair=False: (seen.append(('di', repair)) or {'valid': True})).run()
			with mock.patch.object(DoctorAuditor, 'audit', side_effect=lambda repair=False: (seen.append(('aud', repair)) or {'valid': True})):
				rc2 = CliRunner(args, doctor_fn=up.doctor).run()
				rc3 = CliRunner.main(['doctor', '--repair'], settings_fn=lambda: cfg)
		self.assertEqual((0, 0, 0, [('di', True), ('aud', True), ('aud', True)]), (rc1, rc2, rc3, seen))
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :meth:`T198.t6()`
	@staticmethod
	def _corrupt_tail_same_stat(path: Path) -> None:
		st = os.lstat(path)
		path.write_bytes(b'{\n\t ' + b'\x00' * (st.st_size - 4))
		os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :meth:`T198._seed_pair()`
	# @used-by :meth:`T198.t1()`
	# @used-by :meth:`T198.t4()`
	@staticmethod
	def _min_paths_doc(root_val: str, pad: str='') -> dict:
		v = {'HARNESS_ROOT': root_val, **({'PAD': pad} if pad else {})}
		return {'harness_stores': {}, 'project_profiles': {'default': {'paths': {}}}, 'tools': {}, 'variables': v, 'version': 1}
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :meth:`T198.t6()`
	@staticmethod
	def _seed_pair(base: Path) -> tuple[Path, Path, Path, bytes]:
		code, store, _ = T198._seed_primary(base, 'runtime.json', {'platforms': {'antigravity': {'enabled': True, 'instances': {}}}, 'version': 2})
		p_raw = (json.dumps(T198._min_paths_doc('X')) + '\n').encode('utf-8')
		(code / 'paths.json').write_bytes(p_raw)
		(store / 'releases/cur1/paths.json').write_bytes(p_raw)
		return (code / 'paths.json', code / 'runtime.json', store, p_raw)
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :meth:`T198._seed_pair()`
	# @used-by :meth:`T198.t1()`
	# @used-by :meth:`T198.t2()`
	# @used-by :meth:`T198.t3()`
	# @used-by :meth:`T198.t4()`
	# @used-by :meth:`T198.t5()`
	# @used-by :meth:`T198.t7()`
	# @used-by :meth:`T198.t8()`
	@staticmethod
	def _seed_primary(base: Path, filename: str, doc: dict) -> tuple[Path, Path, bytes]:
		code = base / 'Ⰿ/≻/♕/⛯'
		store = base / 'ꘖ/data/runtime-snapshots'
		(code / '.git').mkdir(parents=True, exist_ok=True)
		(code / 'scripts').mkdir(parents=True, exist_ok=True)
		(code / 'scripts/check_rules_and_server_gate.py').write_text('# stub\n', encoding='utf-8')
		(store / 'releases/cur1').mkdir(parents=True, exist_ok=True)
		raw = (json.dumps(doc, ensure_ascii=False, indent='\t') + '\n').encode('utf-8')
		(code / filename).write_bytes(raw)
		(store / 'releases/cur1' / filename).write_bytes(raw)
		(store / 'current.json').write_text('{"current": "cur1", "previous": null}\n', encoding='utf-8')
		return (code, store, raw)
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :meth:`T198.t3()`
	@staticmethod
	def _seed_worktree_cfg(base: Path, payload: bytes) -> Path:
		wt = base / 'worktrees/wt1'
		wt.mkdir(parents=True, exist_ok=True)
		(wt / '.git').write_text('gitdir: ../.git/worktrees/wt1\n', encoding='utf-8')
		wt_p = wt / 'paths.json'
		wt_p.write_bytes(payload)
		return wt_p
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	# @used-by :meth:`T198.t2()`
	@staticmethod
	def _write_rel(store: Path, rel_name: str, filename: str, text: str) -> None:
		rel_dir = store / 'releases' / rel_name
		rel_dir.mkdir(parents=True, exist_ok=True)
		(rel_dir / filename).write_text(text, encoding='utf-8')
if '__main__' == __name__:
	unittest.main()