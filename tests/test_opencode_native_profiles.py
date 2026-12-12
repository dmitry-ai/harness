# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from pathlib import Path
from unittest import mock
import json
import unittest
from test_agent_tools import TemporaryCase
from Df.Harness.Arch.NativeRole import NativeRole
from Df.Harness.Upwork.DoctorAuditor import DoctorAuditor
from Df.Harness.lib.runtime_launcher_templates import HOOK_RUNNER_HEADER
from agent_tools import native_profiles
# 2026-12-12 "Generate OpenCode native profile agents and global hook runner installation": https://github.com/dmitry-ai/harness/issues/693
class OpenCodeNativeProfilesTests(TemporaryCase):
	# @used-by :meth:`OpenCodeNativeProfilesTests.test_01_native_role_populate_opencode_emits_v2_frontmatter()`
	# @used-by :meth:`OpenCodeNativeProfilesTests.test_02_build_native_and_install_global_deploy_opencode_runner_and_agents()`
	# @used-by :meth:`OpenCodeNativeProfilesTests.test_03_doctor_auditor_opencode_validates_v2_read_only_permissions()`
	# @used-by :meth:`OpenCodeNativeProfilesTests.test_04_doctor_auditor_opencode_alias_scoped_bypasses_globs_and_unclosed_fm()`
	# @used-by :meth:`OpenCodeNativeProfilesTests.test_05_opencode_override_isolation_case_rename_and_shared_retirement()`
	def _seed_opencode_primary(self, name: str) -> tuple[Path, Path, Path]:
		primary = (self.root / name / '\u2c0f/\u227b/\u2655/\u26ef').resolve()
		for sub in ('rules', 'skills/upwork-init', 'agents', 'scripts', 'platforms/opencode/agents'):
			(primary / sub).mkdir(parents=True, exist_ok=True)
		(primary / 'rules/00-scope.md').write_text('---\ntrigger: always_on\ndescription: "scope"\n---\n# Scope\n', encoding='utf-8')
		(primary / 'skills/upwork-init/SKILL.md').write_text('---\nname: upwork-init\ndescription: "init"\n---\n# Skill\n', encoding='utf-8')
		(primary / 'agents/arch-protocol.md').write_text('# Arch Protocol\n', encoding='utf-8')
		(primary / 'agents/worker.md').write_text('# Worker\n', encoding='utf-8')
		(primary / 'scripts/harness.py').write_text('# stub\n', encoding='utf-8')
		cfg0 = (self.root / name / 'cfg-a0/opencode').resolve()
		cfg6 = (self.root / name / 'cfg-a6/opencode').resolve()
		for cfg in (cfg0, cfg6):
			cfg.mkdir(parents=True, exist_ok=True)
			(cfg / 'opencode.jsonc').write_text('{"$schema":"https://opencode.ai/config.json"}\n', encoding='utf-8')
		runtime_doc = {'default_platform': 'opencode', 'platforms': {'opencode': {'adapter': 'opencode', 'delegation': {'complex_agent': 'upwork-aa', 'simple_agent': 'af-worker', 'tool': 'subagent'}, 'enabled': True, 'instances': {'A0.O': {'enabled': True, 'primary': True, 'system_paths': {'config_dir': str(cfg0)}}, 'A6.O': {'enabled': True, 'system_paths': {'config_dir': str(cfg6)}}}, 'roles': {'AA': {'agent': 'upwork-aa', 'selection': 'parent'}, 'AF': {'agent': 'af-worker', 'selection': 'parent'}, 'ARCH': {'agent': 'arch-auditor', 'selection': 'parent'}}, 'subagents': {'fallback': 'inherit', 'selection': 'parent'}, 'surface': 'opencode-ui'}}, 'version': 2, 'workspace_root': str(self.root)}
		(primary / 'runtime.json').write_text(json.dumps(runtime_doc, indent=2) + '\n', encoding='utf-8')
		return (primary, cfg0, cfg6)
	# @used-by :mod:`unittest`
	def test_01_native_role_populate_opencode_emits_v2_frontmatter(self):
		primary, _, _ = self._seed_opencode_primary('p1')
		oc_cfg = json.loads((primary / 'runtime.json').read_text(encoding='utf-8'))['platforms']['opencode']
		outputs: dict[Path, str] = {}
		NativeRole().populate_opencode(outputs, primary, primary, oc_cfg)
		arch_p = primary / 'platforms/opencode/agents/arch-auditor.md'
		af_p = primary / 'platforms/opencode/agents/af-worker.md'
		aa_p = primary / 'platforms/opencode/agents/upwork-aa.md'
		self.assertEqual(set(outputs), {arch_p, af_p, aa_p})
		arch_txt = outputs[arch_p]
		self.assertIn('mode: subagent', arch_txt)
		self.assertIn('action: edit', arch_txt)
		self.assertIn('effect: deny', arch_txt)
		self.assertIn('action: shell', arch_txt)
		self.assertIn('action: read', arch_txt)
		aa_txt = outputs[aa_p]
		self.assertIn('action: edit\n    resource: "*"\n    effect: deny', aa_txt)
		self.assertIn('action: subagent\n    resource: "*"\n    effect: deny', aa_txt)
		for legacy in ('\ntools:', '\npermission:', '\nmaxSteps:', '\nmodel:'):
			self.assertNotIn(legacy, arch_txt)
			self.assertNotIn(legacy, aa_txt)
		dup_cfg = json.loads(json.dumps(oc_cfg))
		dup_cfg['roles']['AF']['agent'] = 'Arch-Auditor'
		with self.assertRaises(ValueError):
			NativeRole.populate_opencode({}, primary, primary, dup_cfg)
	# @used-by :mod:`unittest`
	def test_02_build_native_and_install_global_deploy_opencode_runner_and_agents(self):
		primary, cfg0, cfg6 = self._seed_opencode_primary('p2')
		built = native_profiles.build_shared_native(primary)
		self.assertTrue(built['valid'], built)
		self.assertTrue((primary / 'platforms/opencode/agents/arch-auditor.md').is_file())
		self.assertTrue(native_profiles.build_shared_native(primary, check=True)['valid'])
		inst = native_profiles.install_native_profiles(primary=primary, opencode_dirs={'A0.O': cfg0, 'A6.O': cfg6}, git_ignore_path=self.root / 'p2/global.ignore')
		self.assertTrue(inst['valid'], inst)
		for cfg in (cfg0, cfg6):
			runner = cfg / 'harness_hook_runner.py'
			self.assertTrue(runner.is_file())
			self.assertTrue(runner.read_text(encoding='utf-8').startswith(HOOK_RUNNER_HEADER))
			for ag in ('arch-auditor.md', 'af-worker.md', 'upwork-aa.md'):
				self.assertTrue((cfg / 'agents' / ag).is_file())
			self.assertEqual((cfg / 'opencode.jsonc').read_text(encoding='utf-8'), '{"$schema":"https://opencode.ai/config.json"}\n')
		self.assertTrue(native_profiles.install_native_profiles(primary=primary, check=True, opencode_dirs={'A0.O': cfg0, 'A6.O': cfg6}, git_ignore_path=self.root / 'p2/global.ignore')['valid'])
		(cfg0 / 'agents/arch-auditor.md').write_text('# custom user edit\n', encoding='utf-8')
		preserved = native_profiles.install_native_profiles(primary=primary, opencode_dirs={'A0.O': cfg0, 'A6.O': cfg6}, git_ignore_path=self.root / 'p2/global.ignore')
		self.assertFalse(preserved['valid'])
		self.assertEqual((cfg0 / 'agents/arch-auditor.md').read_text(encoding='utf-8'), '# custom user edit\n')
	# @used-by :mod:`unittest`
	def test_03_doctor_auditor_opencode_validates_v2_read_only_permissions(self):
		primary, _, _ = self._seed_opencode_primary('p3')
		native_profiles.build_shared_native(primary)
		fake_cfg = json.loads((primary / 'runtime.json').read_text(encoding='utf-8'))
		# @used-by :meth:`OpenCodeNativeProfilesTests.test_03_doctor_auditor_opencode_validates_v2_read_only_permissions()`
		def _run_doctor() -> dict:
			with mock.patch('agent_tools.rules_manifest.validate_shared_rules_for_doctor', return_value=([], {}, {})), mock.patch('agent_tools.path_registry.paths_report', return_value={'discovered_overlays': [], 'issues': [], 'registry_file': 'paths.json', 'valid': True}), mock.patch('agent_tools.path_registry.load_registry', return_value={}):
				return DoctorAuditor(primary, settings_fn=lambda *a: fake_cfg, platform_settings_fn=lambda *a: fake_cfg['platforms']['opencode'], check_global_fn=lambda **k: {'git_ignore': {}, 'valid': True}).audit()
		ok_rep = _run_doctor()
		self.assertTrue(ok_rep['arch_auditor']['checked'])
		self.assertTrue(ok_rep['arch_auditor']['valid'], ok_rep['arch_auditor'])
		arch_p = primary / 'platforms/opencode/agents/arch-auditor.md'
		arch_p.write_text('---\nname: arch-auditor\nmode: subagent\npermissions:\n  - action: edit\n    resource: "*"\n    effect: deny\n  - action: edit\n    resource: "*"\n    effect: allow\n  - action: shell\n    resource: "*"\n    effect: allow\n  - action: read\n    resource: "*"\n    effect: allow\n---\nBody\n', encoding='utf-8')
		bad_edit = _run_doctor()
		self.assertFalse(bad_edit['arch_auditor']['valid'])
		arch_p.write_text('---\nname: arch-auditor\nmode: subagent\ntools: [read, shell]\n---\nBody\n', encoding='utf-8')
		bad_v1 = _run_doctor()
		self.assertFalse(bad_v1['arch_auditor']['valid'])
	# @used-by :mod:`unittest`
	def test_04_doctor_auditor_opencode_alias_scoped_bypasses_globs_and_unclosed_fm(self):
		primary, _, _ = self._seed_opencode_primary('p4')
		native_profiles.build_shared_native(primary)
		fake_cfg = json.loads((primary / 'runtime.json').read_text(encoding='utf-8'))
		fake_cfg['default_platform'] = 'oc_alias'
		fake_cfg['platforms']['oc_alias'] = fake_cfg['platforms'].pop('opencode')
		(primary / 'runtime.json').write_text(json.dumps(fake_cfg, indent=2) + '\n', encoding='utf-8')
		# @used-by :meth:`OpenCodeNativeProfilesTests.test_04_doctor_auditor_opencode_alias_scoped_bypasses_globs_and_unclosed_fm()`
		def _run_alias() -> dict:
			with mock.patch('agent_tools.runtime.settings', return_value=fake_cfg), mock.patch('agent_tools.rules_manifest.validate_shared_rules_for_doctor', return_value=([], {}, {})), mock.patch('agent_tools.path_registry.paths_report', return_value={'discovered_overlays': [], 'issues': [], 'registry_file': 'paths.json', 'valid': True}), mock.patch('agent_tools.path_registry.load_registry', return_value={}):
				return DoctorAuditor(primary, settings_fn=lambda *a: fake_cfg, platform_settings_fn=lambda *a: fake_cfg['platforms']['oc_alias'], check_global_fn=lambda **k: {'git_ignore': {}, 'valid': True}).audit()
		ok = _run_alias()
		self.assertTrue(ok['arch_auditor']['checked'])
		self.assertTrue(ok['arch_auditor']['valid'], ok['arch_auditor'])
		arch_p = primary / 'platforms/opencode/agents/arch-auditor.md'
		bad_cases = [
			'---\nmode: subagent\npermissions:\n  - action: edit\n    resource: "*"\n    effect: deny\n  - action: edit\n    resource: "src/**"\n    effect: allow\n  - action: subagent\n    resource: "*"\n    effect: deny\n  - action: shell\n    resource: "*"\n    effect: allow\n  - action: read\n    resource: "*"\n    effect: allow\n---\n',
			'---\nmode: subagent\npermissions:\n  - action: edit\n    resource: "*"\n    effect: deny\n  - action: "ed*"\n    resource: "*"\n    effect: allow\n  - action: subagent\n    resource: "*"\n    effect: deny\n  - action: shell\n    resource: "*"\n    effect: allow\n  - action: read\n    resource: "*"\n    effect: allow\n---\n',
			'---\nmode: subagent\npermissions:\n  - action: edit\n    resource: ""\n    effect: deny\n  - action: subagent\n    resource: "*"\n    effect: deny\n  - action: shell\n    resource: "*"\n    effect: allow\n  - action: read\n    resource: "*"\n    effect: allow\n---\n',
			'---\nmode: subagent\nnotes:\n  - action: edit\n    resource: "*"\n    effect: deny\n  - action: subagent\n    resource: "*"\n    effect: deny\n  - action: shell\n    resource: "*"\n    effect: allow\n  - action: read\n    resource: "*"\n    effect: allow\n---\n',
			'---\nmode: subagent\npermissions:\n  - action: edit\n    resource: "*"\n    effect: deny\n  - action: subagent\n    resource: "*"\n    effect: deny\n  - action: shell\n    resource: "*"\n    effect: allow\n  - action: read\n    resource: "*"\n    effect: allow\n',
		]
		for payload in bad_cases:
			arch_p.write_text(payload, encoding='utf-8')
			self.assertFalse(_run_alias()['arch_auditor']['valid'], payload)
	# @used-by :mod:`unittest`
	def test_05_opencode_override_isolation_case_rename_and_shared_retirement(self):
		primary, cfg0, _ = self._seed_opencode_primary('p5')
		cfg = json.loads((primary / 'runtime.json').read_text(encoding='utf-8'))
		unreached_ag = self.root / 'p5/should-not-touch-ag'
		cfg['platforms']['antigravity'] = {'adapter': 'antigravity', 'enabled': True, 'instances': {'A0': {'enabled': True, 'primary': True, 'system_paths': {'config_dir': str(unreached_ag)}}}, 'roles': {}}
		(primary / 'runtime.json').write_text(json.dumps(cfg, indent=2) + '\n', encoding='utf-8')
		res1 = native_profiles.install_native_profiles(primary=primary, opencode_dirs={'A0.O': cfg0}, git_ignore_path=self.root / 'p5/global.ignore')
		self.assertTrue(res1['valid'], res1)
		self.assertEqual(set(res1['profiles']), {'A0.O'})
		self.assertFalse(unreached_ag.exists())
		cfg['platforms']['opencode']['roles']['AF']['agent'] = 'af-worker-v2'
		cfg['platforms']['opencode']['roles']['ARCH']['agent'] = 'Arch-Auditor'
		(primary / 'runtime.json').write_text(json.dumps(cfg, indent=2) + '\n', encoding='utf-8')
		res2 = native_profiles.install_native_profiles(primary=primary, opencode_dirs={'A0.O': cfg0}, git_ignore_path=self.root / 'p5/global.ignore')
		self.assertTrue(res2['valid'], res2)
		self.assertFalse((primary / 'platforms/opencode/agents/af-worker.md').exists())
		self.assertFalse((cfg0 / 'agents/af-worker.md').exists())
		self.assertTrue((primary / 'platforms/opencode/agents/af-worker-v2.md').is_file())
		self.assertTrue((cfg0 / 'agents/af-worker-v2.md').is_file())
		self.assertTrue((cfg0 / 'agents/Arch-Auditor.md').is_file())
if '__main__' == __name__:
	unittest.main()
