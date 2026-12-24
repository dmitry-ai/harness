# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from pathlib import Path
from unittest.mock import patch
import json
import os
import sqlite3
import unittest
from test_agent_tools import TemporaryCase
from agent_tools import path_registry as pr, runtime
# 2026-12-12 "Register OpenCode platform layout and A0.O/A6.O profile resolution in runtime and paths": https://github.com/dmitry-ai/harness/issues/687
class OpenCodeRuntimeConfigTests(TemporaryCase):
	# @used-by :meth:`OpenCodeRuntimeConfigTests.test_03_find_conversation_and_env_precedence()`
	# @used-by :meth:`OpenCodeRuntimeConfigTests.test_04_explicit_backend_isolation_and_multi_instance_collision()`
	@staticmethod
	def _seed_oc_db(db_path: Path, session_id: str, directory: str) -> None:
		db_path.parent.mkdir(parents=True, exist_ok=True)
		conn = sqlite3.connect(db_path)
		try:
			conn.execute('CREATE TABLE IF NOT EXISTS session_v2 (id TEXT PRIMARY KEY, parent_id TEXT, directory TEXT)')
			conn.execute('INSERT OR REPLACE INTO session_v2 VALUES (?,?,?)', (session_id, None, directory))
			conn.commit()
		finally:
			conn.close()
	# @used-by :meth:`OpenCodeRuntimeConfigTests.test_02_addons_adapter_projects_opencode_null_userdata_and_keeps_ag_strict()`
	# @used-by :meth:`OpenCodeRuntimeConfigTests.test_03_find_conversation_and_env_precedence()`
	# @used-by :meth:`OpenCodeRuntimeConfigTests.test_04_explicit_backend_isolation_and_multi_instance_collision()`
	# @used-by :meth:`OpenCodeRuntimeConfigTests.test_05_opencode_db_missing_corrupt_schema_and_non_session_ids()`
	def _write_oc_fixture(self, profiles_payload: dict, *, platform_key: str='opencode', adapter_kind: str='opencode') -> tuple[Path, Path, Path]:
		roaming = (self.root / 'Users/alice/AppData/Roaming').resolve()
		user_home = (self.root / 'Users/alice').resolve()
		prof_file = (self.root / f'{platform_key}-addons/Multi-Account/profiles.json').resolve()
		prof_file.parent.mkdir(parents=True, exist_ok=True)
		prof_file.write_text(json.dumps(profiles_payload), encoding='utf-8')
		wt_paths = json.loads((Path(__file__).resolve().parents[1] / 'paths.json').read_text(encoding='utf-8-sig'))
		reg_file = self.root / f'{platform_key}-paths.json'
		reg_file.write_text(json.dumps({
			'version': 1,
			'variables': {'APPDATA': roaming.as_posix(), 'ADDONS_CODE': (self.root / f'{platform_key}-addons').resolve().as_posix(), 'OS_USER_HOME': user_home.as_posix(), 'USER_HOME': '${OS_USER_HOME}'},
			'tools': {},
			'harness_stores': {},
			'project_profiles': {'default': {'paths': {}}},
			'platform_layouts': {adapter_kind: wt_paths['platform_layouts'][adapter_kind]},
		}), encoding='utf-8')
		rt_file = self.root / f'{platform_key}-runtime.json'
		rt_file.write_text(json.dumps({
			'version': 2,
			'paths_registry': reg_file.name,
			'workspace_root': self.root.as_posix(),
			'platforms': {
				platform_key: {
					'enabled': True,
					'label': f'{platform_key} test',
					'surface': f'{adapter_kind}-ui',
					'adapter': adapter_kind,
					'instances_source': 'addons_profiles_json',
					'addons_profiles_json': '${ADDONS_CODE}/Multi-Account/profiles.json',
					'roles': {'AA': {'selection': 'parent', 'agent': 'upwork-aa'}, 'AF': {'selection': 'parent', 'agent': 'af-worker'}, 'ARCH': {'selection': 'parent', 'agent': 'arch-auditor'}},
				}
			},
		}), encoding='utf-8')
		return (rt_file, user_home, roaming)
	# @used-by :mod:`unittest`
	def test_01_live_runtime_and_paths_register_opencode_a0o_a6o_without_ag_collision(self):
		wt_root = Path(__file__).resolve().parents[1]
		pr.clear_registry_cache()
		live = runtime.settings(wt_root / 'runtime.json')
		self.assertIn('opencode', live['platforms'])
		oc_insts = runtime.platform_instances('opencode', config=live, include_disabled=False)
		# 2026-12-24 "Read live OpenCode addons_profiles_json dynamically in test_opencode_runtime_config": https://github.com/dmitry-ai/harness/issues/902
		oc_profiles = json.loads(Path(live['platforms']['opencode']['addons_profiles_json']).read_text(encoding='utf-8'))['profiles']
		self.assertEqual([p['shortcutName'] for p in oc_profiles], list(oc_insts))
		self.assertIn('A0.O', oc_insts)
		self.assertIn('A6.O', oc_insts)
		self.assertEqual('OpenCode A0.O (Default)', oc_insts['A0.O']['label'])
		self.assertEqual('OpenCode A6.O', oc_insts['A6.O']['label'])
		a0_sp, a6_sp = (runtime.instance_paths('A0.O', config=live), runtime.instance_paths('A6.O', config=live))
		self.assertTrue(a0_sp['db_path'].endswith('/.local/share/opencode/opencode.db'))
		self.assertTrue(a0_sp['service_json'].endswith('/.local/state/opencode/service.json'))
		self.assertTrue(a0_sp['config_dir'].endswith('/.config/opencode'))
		self.assertTrue(a0_sp['user_data_dir'].endswith('/ai.opencode.desktop'))
		self.assertTrue(a6_sp['db_path'].endswith('/OpenCode-A6/data/opencode/opencode.db'))
		self.assertTrue(a6_sp['service_json'].endswith('/OpenCode-A6/home/.local/state/opencode/service.json'))
		self.assertTrue(a6_sp['config_dir'].endswith('/OpenCode-A6/config/opencode'))
		self.assertTrue(a6_sp['user_data_dir'].endswith('/OpenCode-A6/desktop'))
		self.assertTrue(runtime.instance_paths('A6', config=live)['backend_dir'].endswith('/Antigravity-A6/home/.gemini/antigravity'))
		paths_raw = json.loads((wt_root / 'paths.json').read_text(encoding='utf-8-sig'))
		self.assertIn('opencode', paths_raw['platform_layouts'])
		self.assertEqual('${INSTANCE_DATA_DIR}/opencode.db', paths_raw['platform_layouts']['opencode']['system_paths']['db_path'])
	# @used-by :mod:`unittest`
	def test_02_addons_adapter_projects_opencode_null_userdata_and_keeps_ag_strict(self):
		rt_ok, user_home, roaming = self._write_oc_fixture({'schemaVersion': 1, 'profiles': [{'id': 'A0', 'shortcutName': 'A0.O', 'userData': None}, {'id': 'A6', 'shortcutName': 'A6.O', 'userData': 'OpenCode-A6', 'email': 'admin6@mage2.pro', 'chromeShortcut': '6', 'servicePort': 28906}]})
		cfg = runtime.settings(rt_ok)
		insts = cfg['platforms']['opencode']['instances']
		self.assertEqual(['A0.O', 'A6.O'], list(insts))
		self.assertTrue(insts['A0.O']['primary'])
		self.assertEqual('A0', insts['A0.O']['profile_id'])
		self.assertEqual(user_home.as_posix(), insts['A0.O']['home'])
		self.assertEqual((roaming / 'ai.opencode.desktop').as_posix(), insts['A0.O']['user_data_dir'])
		self.assertFalse(insts['A6.O']['primary'])
		self.assertEqual(28906, insts['A6.O']['service_port'])
		self.assertEqual((roaming / 'OpenCode-A6/home').as_posix(), insts['A6.O']['home'])
		rt_bad_oc, _, _ = self._write_oc_fixture({'schemaVersion': 1, 'profiles': [{'id': 'A0', 'shortcutName': 'A0.O', 'userData': None}, {'id': 'A6', 'shortcutName': 'A6.O', 'userData': None}]})
		with self.assertRaisesRegex(ValueError, 'userData'):
			runtime.settings(rt_bad_oc)
		rt_bad_ag, _, _ = self._write_oc_fixture({'schemaVersion': 1, 'profiles': [{'id': 'A0', 'userData': None}]}, platform_key='antigravity', adapter_kind='antigravity')
		with self.assertRaisesRegex(ValueError, 'userData'):
			runtime.settings(rt_bad_ag)
		for bad_payload, err_pat in (
			({'schemaVersion': 1, 'profiles': [{'id': 'A0', 'shortcutName': '..', 'userData': None}]}, 'shortcutName'),
			({'schemaVersion': 1, 'profiles': [{'id': 'A0', 'shortcutName': '.bad', 'userData': None}]}, 'shortcutName'),
			({'schemaVersion': 1, 'profiles': [{'id': 'A0', 'shortcutName': 'A0', 'userData': None}]}, 'shortcutName'),
			({'schemaVersion': 1, 'profiles': [{'id': '..', 'userData': 'Antigravity'}]}, 'profile id'),
			({'schemaVersion': 1, 'profiles': [{'id': 'A0', 'shortcutName': 'A0.O', 'userData': None, 'servicePort': 0}]}, 'servicePort'),
			({'schemaVersion': 1, 'profiles': [{'id': 'A0', 'shortcutName': 'A0.O', 'userData': None, 'servicePort': True}]}, 'servicePort'),
			({'schemaVersion': 1, 'profiles': [{'id': 'A0', 'shortcutName': 'A0.O', 'userData': None, 'servicePort': 70000}]}, 'servicePort'),
		):
			rt_inv, _, _ = self._write_oc_fixture(bad_payload)
			with self.assertRaisesRegex(ValueError, err_pat):
				runtime.settings(rt_inv)
	# @used-by :mod:`unittest`
	def test_03_find_conversation_and_env_precedence(self):
		rt_file, _, roaming = self._write_oc_fixture({'schemaVersion': 1, 'profiles': [{'id': 'A0', 'shortcutName': 'A0.O', 'userData': None}, {'id': 'A6', 'shortcutName': 'A6.O', 'userData': 'OpenCode-A6', 'servicePort': 28906}]})
		cfg = runtime.settings(rt_file)
		a0_db = Path(runtime.instance_paths('A0.O', config=cfg)['db_path'])
		a6_db = Path(runtime.instance_paths('A6.O', config=cfg)['db_path'])
		self._seed_oc_db(a0_db, 'ses_a0test123', self.root.as_posix())
		self._seed_oc_db(a6_db, 'ses_a6test456', self.root.as_posix())
		clean_env = {'OPENCODE_ACCOUNT': '', 'OPENCODE_DESKTOP_TEST_ROOT': '', 'OPENCODE_INSTANCE': '', 'UPWORK_INSTANCE': ''}
		with patch.dict(os.environ, clean_env, clear=False):
			found_a6 = runtime.find_conversation_instance('ses_a6test456', platform='opencode', config=cfg)
			self.assertEqual(1, len(found_a6))
			self.assertEqual('A6.O', found_a6[0]['id'])
			self.assertEqual(a6_db.resolve(), Path(found_a6[0]['trace_file']).resolve())
			res_conv = runtime.resolve_opencode_paths(conversation_id='ses_a6test456', config=cfg)
			self.assertEqual('A6.O', res_conv['instance'])
			self.assertEqual(a6_db.resolve(), res_conv['db_path'].resolve())
			self.assertEqual('A6.O', runtime.resolve_opencode_paths(instance='a6', config=cfg)['instance'])
		with patch.dict(os.environ, {**clean_env, 'OPENCODE_ACCOUNT': 'A6'}, clear=False):
			self.assertEqual('A6.O', runtime.resolve_opencode_paths(config=cfg)['instance'])
		with patch.dict(os.environ, {**clean_env, 'OPENCODE_DESKTOP_TEST_ROOT': str(a6_db.parents[2])}, clear=False):
			self.assertEqual('A6.O', runtime.resolve_opencode_paths(config=cfg)['instance'])
		with patch.dict(os.environ, {**clean_env, 'OPENCODE_ACCOUNT': 'A6', 'OPENCODE_DESKTOP_TEST_ROOT': str(a6_db.parents[2]), 'OPENCODE_INSTANCE': 'A0.O'}, clear=False):
			self.assertEqual('A0.O', runtime.resolve_opencode_paths(config=cfg)['instance'])
		with patch.dict(os.environ, {**clean_env, 'OPENCODE_ACCOUNT': 'A6', 'OPENCODE_DESKTOP_TEST_ROOT': str(roaming)}, clear=False):
			self.assertEqual('A0.O', runtime.resolve_opencode_paths(config=cfg)['instance'])
		with patch.dict(os.environ, {**clean_env, 'OPENCODE_ACCOUNT': 'A6', 'OPENCODE_DESKTOP_TEST_ROOT': str(self.root / 'sandbox-only')}, clear=False):
			self.assertEqual('A0.O', runtime.resolve_opencode_paths(config=cfg)['instance'])
	# @used-by :mod:`unittest`
	def test_04_explicit_backend_isolation_and_multi_instance_collision(self):
		rt_file, user_home, _ = self._write_oc_fixture({'schemaVersion': 1, 'profiles': [{'id': 'A0', 'shortcutName': 'A0.O', 'userData': None}, {'id': 'A6', 'shortcutName': 'A6.O', 'userData': 'OpenCode-A6', 'servicePort': 28906}]})
		cfg = runtime.settings(rt_file)
		a0_db = Path(runtime.instance_paths('A0.O', config=cfg)['db_path'])
		a6_db = Path(runtime.instance_paths('A6.O', config=cfg)['db_path'])
		self._seed_oc_db(a0_db, 'ses_dup_99', self.root.as_posix())
		self._seed_oc_db(a6_db, 'ses_dup_99', self.root.as_posix())
		clean_env = {'OPENCODE_ACCOUNT': '', 'OPENCODE_DESKTOP_TEST_ROOT': '', 'OPENCODE_INSTANCE': '', 'UPWORK_INSTANCE': ''}
		with patch.dict(os.environ, clean_env, clear=False):
			res_be_mismatch = runtime.resolve_opencode_paths(backend=a0_db, instance='A6.O', config=cfg)
			self.assertEqual('A0.O', res_be_mismatch['instance'])
			self.assertEqual(a0_db.resolve(), res_be_mismatch['db_path'].resolve())
			standalone_db = (self.root / 'standalone/custom.sqlite').resolve()
			self._seed_oc_db(standalone_db, 'ses_solo_1', self.root.as_posix())
			res_solo = runtime.resolve_opencode_paths(backend=standalone_db, instance='A6.O', config=cfg)
			self.assertIsNone(res_solo['instance'])
			self.assertEqual(standalone_db, res_solo['db_path'])
			self.assertEqual(standalone_db.parent, res_solo['home'])
			self.assertEqual('A6.O', runtime.resolve_opencode_paths(backend=a6_db.parents[2], config=cfg)['instance'])
			a6_home = a6_db.parents[2] / 'home'
			(a6_home / '.local/share/opencode').mkdir(parents=True, exist_ok=True)
			self.assertEqual('A6.O', runtime.resolve_opencode_paths(backend=a6_home, config=cfg)['instance'])
			self.assertEqual('A0.O', runtime.resolve_opencode_paths(backend=user_home, config=cfg)['instance'])
			cfg_dir = user_home / '.config/opencode'
			cfg_dir.mkdir(parents=True, exist_ok=True)
			self.assertIsNone(runtime.resolve_opencode_paths(backend=cfg_dir, config=cfg)['instance'])
			with self.assertRaisesRegex(ValueError, 'multiple OpenCode instances'):
				runtime.resolve_opencode_paths(conversation_id='ses_dup_99', config=cfg)
		with patch.dict(os.environ, {**clean_env, 'OPENCODE_INSTANCE': 'A6.O'}, clear=False):
			self.assertEqual('A6.O', runtime.resolve_opencode_paths(conversation_id='ses_dup_99', config=cfg)['instance'])
	# @used-by :mod:`unittest`
	def test_05_opencode_db_missing_corrupt_schema_and_non_session_ids(self):
		rt_file, _, _ = self._write_oc_fixture({'schemaVersion': 1, 'profiles': [{'id': 'A0', 'shortcutName': 'A0.O', 'userData': None}, {'id': 'A6', 'shortcutName': 'A6.O', 'userData': 'OpenCode-A6', 'servicePort': 28906}]})
		cfg = runtime.settings(rt_file)
		a0_db = Path(runtime.instance_paths('A0.O', config=cfg)['db_path'])
		a6_db = Path(runtime.instance_paths('A6.O', config=cfg)['db_path'])
		self.assertEqual([], runtime.find_conversation_instance('ses_missing_1', platform='opencode', config=cfg))
		self.assertEqual([], runtime.find_conversation_instance('12345678-1234-1234-1234-1234567890ab', platform='opencode', config=cfg))
		a0_db.parent.mkdir(parents=True, exist_ok=True)
		a0_db.write_bytes(b'not a valid sqlite database')
		a6_db.parent.mkdir(parents=True, exist_ok=True)
		conn = sqlite3.connect(a6_db)
		try:
			conn.execute('CREATE TABLE other_table (id TEXT PRIMARY KEY)')
			conn.commit()
		finally:
			conn.close()
		self.assertEqual([], runtime.find_conversation_instance('ses_missing_1', platform='opencode', config=cfg))
		custom_db = (self.root / 'db-only/opencode.db').resolve()
		cfg_db_only = {'platforms': {'opencode': {'enabled': True, 'adapter': 'opencode', 'instances': {'A0.O': {'enabled': True, 'primary': True, 'system_paths': {'db_path': custom_db.as_posix()}}}}}}
		res = runtime.resolve_opencode_paths(instance='A0.O', config=cfg_db_only)
		self.assertEqual(custom_db.parent, res['data_dir'])
		self.assertEqual(custom_db, res['db_path'])
if '__main__' == __name__:
	unittest.main()
