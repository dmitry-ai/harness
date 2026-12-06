# 2026-11-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from copy import deepcopy
from typing import override
import hashlib
import json
from pathlib import Path
import tomllib
from unittest.mock import patch
from test_agent_tools import TemporaryCase
from agent_tools import configuration, native_profiles as native, runtime
from agent_tools.storage import data_dir_for
# 2026-11-02
# "Replace per-profile Harness projections with shared native connections":
# https://github.com/dmitry-ai/harness/issues/35
class NativeProfileTests(TemporaryCase):
	# 2026-11-26
	# "Apply cross-reference annotations across Harness Python and JavaScript":
	# https://github.com/dmitry-ai/harness/issues/305
	# @used-by :mod:`unittest`
	# @see :meth:`test_agent_tools.TemporaryCase.setUp()`
	@override
	def setUp(self):
		super().setUp()
		self.primary = self.root / 'harness/code'
		self.primary.mkdir(parents=True)
		(self.root / 'harness/_').mkdir()
		self.config = deepcopy(runtime.settings())
		self.config['workspace_root'] = str(self.root / 'workspace')
		self.gravity = {name: self.root / f'profiles/{name}/.gemini/config' for name in ('A0', 'A6')}
		self.homes = {name: self.root / f'profiles/{name}' for name in ('C1', 'C2')}
		# 2026-11-18
		# "Externalize agent environments and per-instance system paths into runtime.json":
		# https://github.com/dmitry-ai/harness/issues/86
		self.config['platforms']['antigravity']['instances'] = {name: {'enabled': True, 'home': str(path.parent.parent)} for name, path in self.gravity.items()}
		self.config['platforms']['codex']['instances'] = {name: {'enabled': True, 'home': str(path)} for name, path in self.homes.items()}
		self.write(self.primary / 'runtime.json', json.dumps(self.config))
		self.write(self.primary / 'rules/00-scope.md', '---\ntrigger: always_on\n---\n# Scope\nUse canonical sources.  \n')
		self.write(self.primary / 'platforms/codex.md', '# Codex\nPreserve profile settings.  \n')
		self.write(self.primary / 'agents/worker.md', '# Worker\nRead current evidence.  \n')
		for name in ('upwork-init', 'df-article'):
			self.write(self.primary / f'skills/{name}/SKILL.md', f'---\nname: {name}\ndescription: {name} canonical instructions.\n---\nOriginal {name} workflow.\n')
	# @used-by :meth:`NativeProfileTests.former_role_config()`
	# @used-by :meth:`NativeProfileTests.legacy_codex()`
	# @used-by :meth:`NativeProfileTests.rename_af()`
	# @used-by :meth:`NativeProfileTests.setUp()`
	# @used-by :meth:`NativeProfileTests.test_antigravity_inherits_and_preserves_unrelated_fields_and_hooks()`
	# @used-by :meth:`NativeProfileTests.test_build_native_publishes_shared_hooks_and_upgrades_stop_only_final_turn_gate()`
	# @used-by :meth:`NativeProfileTests.test_changed_created_link_does_not_stop_other_guarded_rollback()`
	# @used-by :meth:`NativeProfileTests.test_concurrent_personal_edit_does_not_stop_other_guarded_rollback()`
	# @used-by :meth:`NativeProfileTests.test_concurrent_preimage_change_is_preserved_before_application()`
	# @used-by :meth:`NativeProfileTests.test_concurrent_replacement_during_skill_rollback_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_conflicting_hook_blocks_the_whole_selected_plan()`
	# @used-by :meth:`NativeProfileTests.test_custom_same_name_role_and_personal_loader_edit_are_preserved()`
	# @used-by :meth:`NativeProfileTests.test_edited_obsolete_role_link_blocks_rename_without_orphaning_ownership()`
	# @used-by :meth:`NativeProfileTests.test_edited_obsolete_shared_role_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_edited_owned_config_role_block_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_edited_project_projection_blocks_all_retirements()`
	# @used-by :meth:`NativeProfileTests.test_edited_wrapper_is_not_retired_or_replaced()`
	# @used-by :meth:`NativeProfileTests.test_existing_compact_loader_manual_edit_is_not_overwritten()`
	# @used-by :meth:`NativeProfileTests.test_filtered_legacy_reference_is_preserved_without_duplicate_inheritance()`
	# @used-by :meth:`NativeProfileTests.test_former_config_role_block_without_receipt_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_install_global_recovers_dangling_relocated_codex_links_when_receipt_already_points_to_primary()`
	# @used-by :meth:`NativeProfileTests.test_m4_and_m5_scrub_antigravity_cdp_grant_mcp_hooks_and_codex_chrome_plugin()`
	# @used-by :meth:`NativeProfileTests.test_manually_replaced_obsolete_skill_directory_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_owned_config_role_block_is_retired_preserving_other_edits()`
	# @used-by :meth:`NativeProfileTests.test_pilot_changes_only_selected_profiles_and_links_original_content()`
	# @used-by :meth:`NativeProfileTests.test_project_retirement_requires_exact_ownership_and_keeps_unrelated_files()`
	# @used-by :meth:`NativeProfileTests.test_removed_role_retires_its_owned_link_and_definition()`
	# @used-by :meth:`NativeProfileTests.test_role_parent_link_injected_immediately_before_creation_cannot_escape()`
	# @used-by :meth:`NativeProfileTests.test_role_rename_retires_only_owned_links_and_shared_definition()`
	# @used-by :meth:`NativeProfileTests.test_shared_manual_edit_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_skill_parent_link_injected_during_backup_is_preserved_without_escape()`
	# @used-by :meth:`NativeProfileTests.test_skill_parent_link_injected_immediately_before_creation_cannot_escape()`
	# @used-by :meth:`NativeProfileTests.test_unified_managed_link_and_manifest_helpers()`
	# @used-by :meth:`NativeProfileTests.test_unknown_prior_link_record_is_preserved_during_skill_rename()`
	# @used-by :meth:`NativeProfileTests.test_v2_unicode_primary_generates_ascii_hook_runner_upgrades_legacy_hooks_and_runs_via_cmd_exe()`
	# @used-by :meth:`NativeProfileTests.test_wrong_role_file_link_is_preserved()`
	def write(self, path, text):
		path.parent.mkdir(parents=True, exist_ok=True)
		path.write_bytes(text.encode('utf-8'))
		return path
	# @used-by :meth:`NativeProfileTests.former_role_config()`
	# @used-by :meth:`NativeProfileTests.test_apply_and_check_are_idempotent_including_central_receipt()`
	# @used-by :meth:`NativeProfileTests.test_concurrent_preimage_change_is_preserved_before_application()`
	# @used-by :meth:`NativeProfileTests.test_custom_same_name_role_and_personal_loader_edit_are_preserved()`
	# @used-by :meth:`NativeProfileTests.test_edited_wrapper_is_not_retired_or_replaced()`
	# @used-by :meth:`NativeProfileTests.test_new_link_failure_rolls_back_existing_profile_files()`
	# @used-by :meth:`NativeProfileTests.test_pilot_changes_only_selected_profiles_and_links_original_content()`
	# @used-by :meth:`NativeProfileTests.test_role_link_failure_restores_retired_roles_and_config()`
	def legacy_codex(self, name='C2'):
		home = self.homes[name]
		personal = '# Personal preferences\r\nKeep my exact prefix.\r\n\r\n'
		old = f'# Codex: Upwork\n\n<!-- Generated from {self.primary.as_posix()}; run upwork_project.py build-native to update. -->\n\n' + configuration._loader(self.primary).replace('/scripts/harness.py', '/scripts/upwork_project.py').replace('via harness.py git-read', 'via upwork_project.py git-read') + '\n'
		self.write(home / 'AGENTS.md', personal + old)
		self.write(home / 'config.toml', '# Keep this comment\nmodel = "mine"\n[features]\ncustom = true\n[agents.mine]\ndescription = "My agent"\nconfig_file = "mine.toml"\n')
		for skill in ('upwork-init', 'df-article'):
			self.write(home / f'skills/{skill}/SKILL.md', native._legacy_skill(skill, self.primary))
		for role, agent, purpose, _ in native._role_values(self.primary):
			self.write(home / f'agents/{agent}.toml', native._legacy_role(self.primary, role, agent, purpose).replace('/scripts/harness.py', '/scripts/upwork_project.py').replace('via harness.py git-read', 'via upwork_project.py git-read'))
		return personal.encode('utf-8')
	# @used-by :meth:`NativeProfileTests.check_skill_rename_rollback()`
	# @used-by :meth:`NativeProfileTests.former_role_config()`
	# @used-by :meth:`NativeProfileTests.test_antigravity_inherits_and_preserves_unrelated_fields_and_hooks()`
	# @used-by :meth:`NativeProfileTests.test_apply_and_check_are_idempotent_including_central_receipt()`
	# @used-by :meth:`NativeProfileTests.test_build_native_publishes_shared_hooks_and_upgrades_stop_only_final_turn_gate()`
	# @used-by :meth:`NativeProfileTests.test_changed_created_link_does_not_stop_other_guarded_rollback()`
	# @used-by :meth:`NativeProfileTests.test_check_creates_no_lock_receipt_or_profile_files()`
	# @used-by :meth:`NativeProfileTests.test_concurrent_personal_edit_does_not_stop_other_guarded_rollback()`
	# @used-by :meth:`NativeProfileTests.test_concurrent_preimage_change_is_preserved_before_application()`
	# @used-by :meth:`NativeProfileTests.test_concurrent_replacement_during_skill_rollback_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_conflicting_hook_blocks_the_whole_selected_plan()`
	# @used-by :meth:`NativeProfileTests.test_custom_same_name_role_and_personal_loader_edit_are_preserved()`
	# @used-by :meth:`NativeProfileTests.test_dangling_directory_symlink_skill_is_retired()`
	# @used-by :meth:`NativeProfileTests.test_edited_obsolete_role_link_blocks_rename_without_orphaning_ownership()`
	# @used-by :meth:`NativeProfileTests.test_edited_obsolete_shared_role_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_edited_owned_config_role_block_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_edited_wrapper_is_not_retired_or_replaced()`
	# @used-by :meth:`NativeProfileTests.test_existing_compact_loader_manual_edit_is_not_overwritten()`
	# @used-by :meth:`NativeProfileTests.test_filtered_legacy_reference_is_preserved_without_duplicate_inheritance()`
	# @used-by :meth:`NativeProfileTests.test_former_config_role_block_without_receipt_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_m4_and_m5_scrub_antigravity_cdp_grant_mcp_hooks_and_codex_chrome_plugin()`
	# @used-by :meth:`NativeProfileTests.test_manually_replaced_obsolete_skill_directory_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_new_link_failure_rolls_back_existing_profile_files()`
	# @used-by :meth:`NativeProfileTests.test_obsolete_skill_changed_during_backup_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_obsolete_skill_under_linked_parent_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_owned_config_role_block_is_retired_preserving_other_edits()`
	# @used-by :meth:`NativeProfileTests.test_pilot_changes_only_selected_profiles_and_links_original_content()`
	# @used-by :meth:`NativeProfileTests.test_removed_role_retires_its_owned_link_and_definition()`
	# @used-by :meth:`NativeProfileTests.test_removed_skill_retires_alias_without_deleting_canonical_directory()`
	# @used-by :meth:`NativeProfileTests.test_role_link_failure_restores_retired_roles_and_config()`
	# @used-by :meth:`NativeProfileTests.test_role_parent_link_injected_immediately_before_creation_cannot_escape()`
	# @used-by :meth:`NativeProfileTests.test_role_rename_failure_restores_retired_link_definition_and_receipt()`
	# @used-by :meth:`NativeProfileTests.test_role_rename_keeps_unselected_profile_and_shared_target_owned()`
	# @used-by :meth:`NativeProfileTests.test_role_rename_retires_only_owned_links_and_shared_definition()`
	# @used-by :meth:`NativeProfileTests.test_shared_manual_edit_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_skill_parent_link_injected_during_backup_is_preserved_without_escape()`
	# @used-by :meth:`NativeProfileTests.test_skill_parent_link_injected_immediately_before_creation_cannot_escape()`
	# @used-by :meth:`NativeProfileTests.test_skill_rename_does_not_touch_unselected_profile_or_forget_ownership()`
	# @used-by :meth:`NativeProfileTests.test_skill_rename_retires_owned_dangling_link_with_identity_backup()`
	# @used-by :meth:`NativeProfileTests.test_unknown_prior_link_record_is_preserved_during_skill_rename()`
	# @used-by :meth:`NativeProfileTests.test_wrong_role_file_link_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_wrong_skill_link_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_wrong_target_obsolete_skill_link_is_preserved()`
	def install(self, names=('A6', 'C2'), **kwargs):
		return native.install_native_profiles(names, primary=self.primary, **kwargs)
	# @used-by :meth:`NativeProfileTests.test_apply_and_check_are_idempotent_including_central_receipt()`
	# @used-by :meth:`NativeProfileTests.test_check_creates_no_lock_receipt_or_profile_files()`
	# @used-by :meth:`NativeProfileTests.test_edited_obsolete_role_link_blocks_rename_without_orphaning_ownership()`
	# @used-by :meth:`NativeProfileTests.test_edited_obsolete_shared_role_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_edited_owned_config_role_block_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_edited_wrapper_is_not_retired_or_replaced()`
	# @used-by :meth:`NativeProfileTests.test_former_config_role_block_without_receipt_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_manually_replaced_obsolete_skill_directory_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_role_rename_retires_only_owned_links_and_shared_definition()`
	# @used-by :meth:`NativeProfileTests.test_skill_rename_retires_owned_dangling_link_with_identity_backup()`
	# @used-by :meth:`NativeProfileTests.test_wrong_target_obsolete_skill_link_is_preserved()`
	def snapshot(self):
		return {str(path.relative_to(self.root)): path.read_bytes() for path in self.root.rglob('*') if path.is_file()}
	# @used-by :mod:`unittest`
	def test_pilot_changes_only_selected_profiles_and_links_original_content(self):
		personal = self.legacy_codex()
		self.write(self.homes['C2'] / 'skills/personal/SKILL.md', 'My own workflow.\n')
		result = self.install()
		self.assertTrue(result['valid'], result)
		self.assertEqual(set(result['profiles']), {'A6', 'C2'})
		self.assertFalse(self.gravity['A0'].exists())
		self.assertFalse(self.homes['C1'].exists())
		self.assertTrue((self.homes['C2'] / 'AGENTS.md').read_bytes().startswith(personal))
		self.assertIn('platforms/codex/AGENTS.md', (self.homes['C2'] / 'AGENTS.md').read_text(encoding='utf-8'))
		config = tomllib.loads((self.homes['C2'] / 'config.toml').read_text(encoding='utf-8'))
		self.assertEqual(config['model'], 'mine')
		self.assertTrue(config['features']['custom'])
		self.assertEqual(config['agents']['mine']['description'], 'My agent')
		self.assertIn('# Keep this comment', (self.homes['C2'] / 'config.toml').read_text(encoding='utf-8'))
		self.assertNotIn('upwork-aa', config['agents'])
		role = self.homes['C2'] / 'agents/upwork-aa.toml'
		shared = self.primary / 'platforms/codex/agents/upwork-aa.toml'
		self.assertTrue(role.is_symlink())
		self.assertTrue(role.samefile(shared))
		self.assertEqual(role.read_bytes(), shared.read_bytes())
		self.write(shared, '# Updated shared role.\n')
		self.assertEqual(role.read_bytes(), shared.read_bytes())
		alias = self.homes['C2'] / 'skills/df-article'
		self.assertTrue(native._linked(alias))
		self.assertEqual(alias.resolve(), (self.primary / 'skills/df-article').resolve())
		self.assertEqual((alias / 'SKILL.md').read_bytes(), (self.primary / 'skills/df-article/SKILL.md').read_bytes())
		self.write(self.primary / 'skills/df-article/SKILL.md', 'Changed original workflow.\n')
		self.assertEqual((alias / 'SKILL.md').read_text(encoding='utf-8'), 'Changed original workflow.\n')
		self.assertEqual((self.homes['C2'] / 'skills/personal/SKILL.md').read_text(encoding='utf-8'), 'My own workflow.\n')
		self.assertTrue(result['profiles']['C2']['valid'])
		self.assertEqual(result['verification'], 'filesystem-only')
	# @used-by :mod:`unittest`
	def test_apply_and_check_are_idempotent_including_central_receipt(self):
		self.legacy_codex()
		self.assertTrue(self.install()['valid'])
		before = self.snapshot()
		again = self.install()
		self.assertTrue(again['valid'], again)
		self.assertEqual(again['written'], [])
		self.assertEqual(again['removed'], [])
		self.assertEqual(again['linked'], [])
		self.assertEqual(self.snapshot(), before)
		self.assertTrue(self.install(check=True)['valid'])
		self.assertEqual(self.snapshot(), before)
	# @used-by :meth:`NativeProfileTests.test_edited_owned_config_role_block_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_former_config_role_block_without_receipt_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_owned_config_role_block_is_retired_preserving_other_edits()`
	def former_role_config(self):
		self.legacy_codex()
		self.assertTrue(self.install(('C2',))['valid'])
		path = self.homes['C2'] / 'config.toml'
		original = path.read_text(encoding='utf-8')
		definitions = {name: {'description': purpose, 'config_file': (self.primary / f'platforms/codex/agents/{name}.toml').as_posix()} for _, name, purpose, _ in native._role_values(self.primary)}
		former = native._legacy_role_config(original, definitions)
		state = native._load_state(self.primary)
		native._backup(self.primary, state, path, original.encode('utf-8'))
		state['profiles']['C2']['files'][str(path)] = hashlib.sha256(former.encode('utf-8')).hexdigest()
		self.write(native._state_path(self.primary), json.dumps(state))
		self.write(path, former)
		return path, original
	# @used-by :mod:`unittest`
	def test_owned_config_role_block_is_retired_preserving_other_edits(self):
		path, original = self.former_role_config()
		changed = path.read_text(encoding='utf-8').replace('model = "mine"', 'model = "new-choice"') + '\n# Later personal setting\n[agents.other]\ndescription = "Keep me"\n'
		self.write(path, changed)
		result = self.install(('C2',))
		self.assertTrue(result['valid'], result)
		actual = path.read_text(encoding='utf-8')
		self.assertEqual(actual, original.replace('model = "mine"', 'model = "new-choice"') + '\n\n# Later personal setting\n[agents.other]\ndescription = "Keep me"\n')
		self.assertTrue(self.install(('C2',), check=True)['valid'])
	# @used-by :mod:`unittest`
	def test_edited_owned_config_role_block_is_preserved(self):
		path, _ = self.former_role_config()
		self.write(path, path.read_text(encoding='utf-8').replace('Independent substantive review', 'My own review'))
		before = self.snapshot()
		result = self.install(('C2',))
		self.assertFalse(result['valid'])
		self.assertIn('differs from its exact owned generated block', str(result['issues']))
		self.assertEqual(self.snapshot(), before)
	# @used-by :mod:`unittest`
	def test_former_config_role_block_without_receipt_is_preserved(self):
		path, _ = self.former_role_config()
		state = native._load_state(self.primary)
		state['profiles']['C2']['files'].pop(str(path))
		self.write(native._state_path(self.primary), json.dumps(state))
		before = self.snapshot()
		result = self.install(('C2',))
		self.assertFalse(result['valid'])
		self.assertIn('no ownership proof', str(result['issues']))
		self.assertEqual(self.snapshot(), before)
	# @used-by :mod:`unittest`
	def test_wrong_role_file_link_is_preserved(self):
		self.assertTrue(self.install(('C2',))['valid'])
		path = self.homes['C2'] / 'agents/upwork-aa.toml'
		path.unlink()
		other = self.write(self.root / 'personal-role.toml', '# Personal role\n')
		path.symlink_to(other)
		result = self.install(('C2',))
		self.assertFalse(result['valid'])
		self.assertTrue(path.samefile(other))
		self.assertIn('different or missing file', str(result['issues']))
	# @used-by :mod:`unittest`
	def test_role_link_failure_restores_retired_roles_and_config(self):
		self.legacy_codex()
		before = {path: path.read_bytes() for path in self.homes['C2'].rglob('*') if path.is_file()}
		actual = native._file_link
		calls = 0
		# @used-by :meth:`NativeProfileTests.test_role_link_failure_restores_retired_roles_and_config()`
		def failing(target, path, primary):
			nonlocal calls
			calls += 1
			if calls == 2:
				raise OSError('Simulated second role link failure')
			actual(target, path, primary)
		with patch.object(native, '_file_link', side_effect=failing):
			result = self.install(('C2',))
		self.assertFalse(result['valid'])
		self.assertEqual({path: path.read_bytes() for path in self.homes['C2'].rglob('*') if path.is_file()}, before)
		self.assertFalse((self.homes['C2'] / 'agents/upwork-aa.toml').is_symlink())
		self.assertFalse(native._state_path(self.primary).exists())
	# @used-by :mod:`unittest`
	def test_check_creates_no_lock_receipt_or_profile_files(self):
		before = self.snapshot()
		result = self.install(check=True)
		self.assertFalse(result['valid'])
		self.assertFalse(result['profiles']['A6']['valid'])
		self.assertFalse(result['profiles']['C2']['valid'])
		self.assertEqual(self.snapshot(), before)
		self.assertFalse((data_dir_for(self.primary) / 'native-profiles').exists())
	# @used-by :mod:`unittest`
	def test_antigravity_inherits_and_preserves_unrelated_fields_and_hooks(self):
		path = self.gravity['A6'] / 'skills.json'
		original = {'entries': [{'path': (self.primary / 'skills').as_posix()}, {'path': 'mine', 'include_only': ['my-skill']}], 'inherits': [{'path': '/other/skills.json'}], 'exclude': ['hidden']}
		self.write(path, json.dumps(original))
		self.write(self.gravity['A6'] / 'hooks.json', json.dumps({'mine': {'Stop': [{'command': 'my-command'}]}}))
		result = self.install(('A6',))
		self.assertTrue(result['valid'], result)
		actual = json.loads(path.read_text(encoding='utf-8'))
		self.assertEqual(actual['entries'], [original['entries'][1]])
		self.assertEqual(actual['exclude'], ['hidden'])
		self.assertIn(original['inherits'][0], actual['inherits'])
		self.assertIn({'path': (self.primary / 'platforms/antigravity/skills.json').as_posix()}, actual['inherits'])
		self.assertEqual(json.loads((self.gravity['A6'] / 'hooks.json').read_text(encoding='utf-8'))['mine'], {'Stop': [{'command': 'my-command'}]})
	# @used-by :mod:`unittest`
	def test_conflicting_hook_blocks_the_whole_selected_plan(self):
		path = self.write(self.gravity['A6'] / 'hooks.json', json.dumps({'final-turn-gate': {'Stop': [{'command': 'my-custom-hook'}]}}))
		before = path.read_bytes()
		result = self.install()
		self.assertFalse(result['valid'])
		self.assertIn('Existing hook final-turn-gate', str(result['issues']))
		self.assertEqual(path.read_bytes(), before)
		self.assertFalse((self.homes['C2'] / 'AGENTS.md').exists())
		self.assertFalse((self.primary / 'platforms/codex/AGENTS.md').exists())
	# @used-by :mod:`unittest`
	def test_filtered_legacy_reference_is_preserved_without_duplicate_inheritance(self):
		path = self.write(self.gravity['A6'] / 'rules.json', json.dumps({'entries': [{'path': (self.primary / 'rules').as_posix(), 'include_only': ['00-scope']}]}))
		before = path.read_bytes()
		result = self.install(('A6',))
		self.assertFalse(result['valid'])
		self.assertIn('Filtered legacy', str(result['issues']))
		self.assertEqual(path.read_bytes(), before)
	# @used-by :mod:`unittest`
	def test_edited_wrapper_is_not_retired_or_replaced(self):
		self.legacy_codex()
		path = self.homes['C2'] / 'skills/df-article/SKILL.md'
		self.write(path, path.read_text(encoding='utf-8') + 'My additional rule.\n')
		before = self.snapshot()
		result = self.install()
		self.assertFalse(result['valid'])
		self.assertIn('not an exact generated wrapper', str(result['issues']))
		self.assertEqual(path.read_bytes(), before[str(path.relative_to(self.root))])
		self.assertFalse(native._linked(path.parent))
		self.assertFalse((self.gravity['A6'] / 'rules.json').exists())
	# @used-by :mod:`unittest`
	def test_wrong_skill_link_is_preserved(self):
		other = self.root / 'other-skill'
		other.mkdir()
		path = self.homes['C2'] / 'skills/df-article'
		native._directory_link(other, path, self.primary)
		result = self.install(('C2',))
		self.assertFalse(result['valid'])
		self.assertEqual(path.resolve(), other.resolve())
		self.assertIn('different or missing directory', str(result['issues']))
	# @used-by :mod:`unittest`
	def test_custom_same_name_role_and_personal_loader_edit_are_preserved(self):
		self.legacy_codex()
		path = self.homes['C2'] / 'config.toml'
		self.write(path, path.read_text(encoding='utf-8') + '[agents.upwork-aa]\ndescription = "My reviewer"\nconfig_file = "my-reviewer.toml"\n')
		before = path.read_bytes()
		result = self.install(('C2',))
		self.assertFalse(result['valid'])
		self.assertEqual(path.read_bytes(), before)
		self.assertTrue((self.homes['C2'] / 'agents/upwork-aa.toml').exists())
		self.assertFalse(native._linked(self.homes['C2'] / 'skills/df-article'))
	# @used-by :mod:`unittest`
	def test_existing_compact_loader_manual_edit_is_not_overwritten(self):
		self.assertTrue(self.install(('C2',))['valid'])
		path = self.homes['C2'] / 'AGENTS.md'
		self.write(path, path.read_text(encoding='utf-8').replace('before doing any work', 'only when I ask'))
		before = path.read_bytes()
		result = self.install(('C2',))
		self.assertFalse(result['valid'])
		self.assertEqual(path.read_bytes(), before)
	# @used-by :mod:`unittest`
	def test_new_link_failure_rolls_back_existing_profile_files(self):
		self.legacy_codex()
		before = {path: path.read_bytes() for path in self.homes['C2'].rglob('*') if path.is_file()}
		actual = native._directory_link
		calls = 0
		# @used-by :meth:`NativeProfileTests.test_new_link_failure_rolls_back_existing_profile_files()`
		def failing(target, path, primary):
			nonlocal calls
			calls += 1
			if calls == 2:
				raise OSError('Simulated second link failure')
			actual(target, path, primary)
		with patch.object(native, '_directory_link', side_effect=failing):
			result = self.install(('C2',))
		self.assertFalse(result['valid'])
		self.assertEqual({path: path.read_bytes() for path in self.homes['C2'].rglob('*') if path.is_file()}, before)
		self.assertFalse(native._linked(self.homes['C2'] / 'skills/df-article'))
		self.assertFalse((self.primary / 'platforms/codex/AGENTS.md').exists())
		self.assertFalse(native._state_path(self.primary).exists())
	# @used-by :mod:`unittest`
	def test_concurrent_preimage_change_is_preserved_before_application(self):
		self.legacy_codex()
		path = self.homes['C2'] / 'AGENTS.md'
		backup = native._backup
		changed = False
		# @used-by :meth:`NativeProfileTests.test_concurrent_preimage_change_is_preserved_before_application()`
		def changing(primary, state, target, payload):
			nonlocal changed
			result = backup(primary, state, target, payload)
			if not changed:
				self.write(path, 'Concurrent personal instructions.\n')
				changed = True
			return result
		with patch.object(native, '_backup', side_effect=changing):
			result = self.install(('C2',))
		self.assertFalse(result['valid'])
		self.assertEqual(path.read_text(encoding='utf-8'), 'Concurrent personal instructions.\n')
		self.assertFalse((self.primary / 'platforms/codex/AGENTS.md').exists())
	# @used-by :mod:`unittest`
	def test_shared_manual_edit_is_preserved(self):
		self.assertTrue(native.build_shared_native(self.primary)['valid'])
		path = self.primary / 'platforms/codex/AGENTS.md'
		self.write(path, path.read_text(encoding='utf-8') + '\nMy custom bootstrap rule.\n')
		before = path.read_bytes()
		result = self.install(('A6',))
		self.assertFalse(result['valid'])
		self.assertEqual(path.read_bytes(), before)
		self.assertFalse((self.gravity['A6'] / 'rules.json').exists())
	# @used-by :mod:`unittest`
	def test_project_retirement_requires_exact_ownership_and_keeps_unrelated_files(self):
		project = self.root / 'workspace'
		paths = native.legacy_project_projection_paths(project, self.primary)
		previous = {}
		originals = {}
		for index, path in enumerate(paths):
			self.write(path, f'Owned projection {index}.\n')
			previous[str(path.resolve())] = hashlib.sha256(path.read_bytes()).hexdigest()
			originals[str(path)] = path.read_bytes()
		unrelated = self.write(project / 'AGENTS.md', 'Keep my own project guidance.\n')
		previous[str(unrelated)] = hashlib.sha256(unrelated.read_bytes()).hexdigest()
		receipt = self.write(data_dir_for(project) / 'native-config.json', json.dumps(previous))
		self.assertFalse(native.retire_owned_project_projections(project, primary=self.primary, check=True)['valid'])
		result = native.retire_owned_project_projections(project, primary=self.primary)
		self.assertTrue(result['valid'], result)
		self.assertTrue(all(not path.exists() for path in paths))
		self.assertTrue(unrelated.exists())
		self.assertEqual(json.loads(receipt.read_text(encoding='utf-8')), {str(unrelated): previous[str(unrelated)]})
		self.assertFalse((project / '.agents').exists())
		state = native._load_state(self.primary)
		for path, content in originals.items():
			key = path + ':' + hashlib.sha256(content).hexdigest()
			self.assertEqual(Path(state['backups'][key]).read_bytes(), content)
		self.assertTrue(native.retire_owned_project_projections(project, primary=self.primary, check=True)['valid'])
	# @used-by :mod:`unittest`
	def test_edited_project_projection_blocks_all_retirements(self):
		project = self.root / 'workspace'
		paths = native.legacy_project_projection_paths(project, self.primary)
		previous = {}
		for index, path in enumerate(paths):
			self.write(path, f'Owned projection {index}.\n')
			previous[str(path.resolve())] = hashlib.sha256(path.read_bytes()).hexdigest()
		self.write(data_dir_for(project) / 'native-config.json', json.dumps(previous))
		self.write(paths[0], 'Manual edited projection.\n')
		result = native.retire_owned_project_projections(project, primary=self.primary)
		self.assertFalse(result['valid'])
		self.assertTrue(all(path.exists() for path in paths))
	# @used-by :mod:`unittest`
	def test_project_retirement_skips_a_linked_source_directory(self):
		project = self.root / 'workspace'
		alias = project / '.agents/skills/df-article'
		native._directory_link(self.primary / 'skills/df-article', alias, self.primary)
		original = (self.primary / 'skills/df-article/SKILL.md').read_bytes()
		result = native.retire_owned_project_projections(project, primary=self.primary)
		self.assertTrue(result['valid'], result)
		self.assertTrue(native._linked(alias))
		self.assertEqual((alias / 'SKILL.md').read_bytes(), original)
	# @used-by :meth:`NativeProfileTests.test_edited_obsolete_role_link_blocks_rename_without_orphaning_ownership()`
	# @used-by :meth:`NativeProfileTests.test_edited_obsolete_shared_role_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_role_rename_failure_restores_retired_link_definition_and_receipt()`
	# @used-by :meth:`NativeProfileTests.test_role_rename_keeps_unselected_profile_and_shared_target_owned()`
	# @used-by :meth:`NativeProfileTests.test_role_rename_retires_only_owned_links_and_shared_definition()`
	def rename_af(self):
		self.config['platforms']['codex']['roles']['AF']['agent'] = 'evidence-worker'
		self.write(self.primary / 'runtime.json', json.dumps(self.config))
	# @used-by :mod:`unittest`
	def test_role_rename_retires_only_owned_links_and_shared_definition(self):
		self.assertTrue(self.install(('C2',))['valid'])
		old = self.homes['C2'] / 'agents/upwork-af.toml'
		shared = self.primary / 'platforms/codex/agents/upwork-af.toml'
		original = shared.read_bytes()
		personal = self.write(self.homes['C2'] / 'agents/personal.toml', '# My personal role\n')
		unowned = self.write(self.primary / 'platforms/codex/agents/unowned.toml', '# Unowned definition\n')
		self.rename_af()
		self.assertFalse(self.install(('C2',), check=True)['valid'])
		result = self.install(('C2',))
		self.assertTrue(result['valid'], result)
		self.assertFalse(old.is_symlink())
		self.assertFalse(shared.exists())
		self.assertTrue((self.homes['C2'] / 'agents/evidence-worker.toml').samefile(self.primary / 'platforms/codex/agents/evidence-worker.toml'))
		self.assertEqual(personal.read_text(encoding='utf-8'), '# My personal role\n')
		self.assertEqual(unowned.read_text(encoding='utf-8'), '# Unowned definition\n')
		state = native._load_state(self.primary)
		self.assertNotIn(str(shared), state['shared'])
		self.assertNotIn(str(old), state['profiles']['C2']['role_targets'])
		self.assertIn(str(old), state['profiles']['C2']['retired'])
		backup = state['backups'][str(shared) + ':' + hashlib.sha256(original).hexdigest()]
		self.assertEqual(Path(backup).read_bytes(), original)
		before = self.snapshot()
		self.assertTrue(self.install(('C2',), check=True)['valid'])
		again = self.install(('C2',))
		self.assertEqual((again['written'], again['removed'], again['linked']), ([], [], []))
		self.assertEqual(before, self.snapshot())
	# @used-by :mod:`unittest`
	def test_role_rename_keeps_unselected_profile_and_shared_target_owned(self):
		self.assertTrue(self.install(('C1', 'C2'))['valid'])
		shared = self.primary / 'platforms/codex/agents/upwork-af.toml'
		old_c1 = self.homes['C1'] / 'agents/upwork-af.toml'
		self.rename_af()
		self.assertTrue(self.install(('C2',))['valid'])
		self.assertTrue(old_c1.samefile(shared))
		state = native._load_state(self.primary)
		self.assertEqual(state['profiles']['C1']['role_targets'][str(old_c1)], str(shared))
		self.assertIn(str(shared), state['shared'])
		self.assertTrue(self.install(('C1',))['valid'])
		self.assertFalse(old_c1.is_symlink())
		self.assertFalse(shared.exists())
		self.assertTrue(self.install(('C1', 'C2'), check=True)['valid'])
	# @used-by :mod:`unittest`
	def test_removed_role_retires_its_owned_link_and_definition(self):
		self.assertTrue(self.install(('C2',))['valid'])
		self.config['platforms']['codex']['roles'].pop('AF')
		self.write(self.primary / 'runtime.json', json.dumps(self.config))
		result = self.install(('C2',))
		self.assertTrue(result['valid'], result)
		self.assertFalse((self.homes['C2'] / 'agents/upwork-af.toml').is_symlink())
		self.assertFalse((self.primary / 'platforms/codex/agents/upwork-af.toml').exists())
		self.assertTrue((self.homes['C2'] / 'agents/upwork-aa.toml').is_symlink())
		self.assertTrue(self.install(('C2',), check=True)['valid'])
	# @used-by :mod:`unittest`
	def test_edited_obsolete_role_link_blocks_rename_without_orphaning_ownership(self):
		self.assertTrue(self.install(('C2',))['valid'])
		old = self.homes['C2'] / 'agents/upwork-af.toml'
		old.unlink()
		personal = self.write(self.root / 'my-role.toml', '# My changed role\n')
		old.symlink_to(personal)
		self.rename_af()
		before = self.snapshot()
		result = self.install(('C2',))
		self.assertFalse(result['valid'])
		self.assertIn('Obsolete managed role link changed', str(result['issues']))
		self.assertEqual(self.snapshot(), before)
		self.assertIn(str(old), native._load_state(self.primary)['profiles']['C2']['role_targets'])
	# @used-by :mod:`unittest`
	def test_edited_obsolete_shared_role_is_preserved(self):
		self.assertTrue(self.install(('C2',))['valid'])
		shared = self.primary / 'platforms/codex/agents/upwork-af.toml'
		self.write(shared, shared.read_text(encoding='utf-8') + '# Personal modification\n')
		self.rename_af()
		before = self.snapshot()
		result = self.install(('C2',))
		self.assertFalse(result['valid'])
		self.assertIn('Obsolete shared role definition changed', str(result['issues']))
		self.assertEqual(self.snapshot(), before)
	# @used-by :mod:`unittest`
	def test_role_rename_failure_restores_retired_link_definition_and_receipt(self):
		self.assertTrue(self.install(('C2',))['valid'])
		old = self.homes['C2'] / 'agents/upwork-af.toml'
		shared = self.primary / 'platforms/codex/agents/upwork-af.toml'
		before = shared.read_bytes()
		receipt = native._state_path(self.primary).read_bytes()
		self.rename_af()
		actual = native._file_link
		# @used-by :meth:`NativeProfileTests.test_role_rename_failure_restores_retired_link_definition_and_receipt()`
		def failing(target, path, primary):
			if path.name == 'evidence-worker.toml':
				raise OSError('New renamed role link failed')
			actual(target, path, primary)
		with patch.object(native, '_file_link', side_effect=failing):
			result = self.install(('C2',))
		self.assertFalse(result['valid'])
		self.assertEqual(result['rollback']['status'], 'complete')
		self.assertTrue(old.samefile(shared))
		self.assertEqual(shared.read_bytes(), before)
		self.assertEqual(native._state_path(self.primary).read_bytes(), receipt)
		self.assertFalse((self.primary / 'platforms/codex/agents/evidence-worker.toml').exists())
	# @used-by :mod:`unittest`
	def test_concurrent_personal_edit_does_not_stop_other_guarded_rollback(self):
		self.assertTrue(native.build_shared_native(self.primary)['valid'])
		bootstrap = self.primary / 'platforms/codex/AGENTS.md'
		before = bootstrap.read_bytes()
		receipt = native._state_path(self.primary).read_bytes()
		personal = self.write(self.homes['C2'] / 'AGENTS.md', '# My preferences\n')
		self.write(self.primary / 'rules/11-new.md', '---\ntrigger: always_on\n---\n# New\nNew instruction.\n')
		# @used-by :meth:`NativeProfileTests.test_concurrent_personal_edit_does_not_stop_other_guarded_rollback()`
		def failing(target, path, primary):
			self.write(personal, '# Concurrent personal edit\n')
			raise OSError('Role creation failed after concurrent edit')
		with patch.object(native, '_file_link', side_effect=failing):
			result = self.install(('C2',))
		self.assertFalse(result['valid'])
		self.assertEqual(result['rollback']['status'], 'partial')
		self.assertEqual(personal.read_text(encoding='utf-8'), '# Concurrent personal edit\n')
		self.assertEqual(bootstrap.read_bytes(), before)
		self.assertEqual(native._state_path(self.primary).read_bytes(), receipt)
		self.assertFalse(native._linked(self.homes['C2'] / 'skills/df-article'))
		self.assertTrue(Path(result['recovery_receipt']).is_file())
		recovery = json.loads(Path(result['recovery_receipt']).read_text(encoding='utf-8'))
		self.assertEqual(recovery['rollback']['status'], 'partial')
		self.assertTrue(recovery['backups'])
	# @used-by :mod:`unittest`
	def test_changed_created_link_does_not_stop_other_guarded_rollback(self):
		personal = self.write(self.homes['C2'] / 'AGENTS.md', '# Original preferences\n')
		external = self.write(self.root / 'personal-role.toml', '# Personal role\n')
		actual = native._file_link
		changed = self.homes['C2'] / 'agents/upwork-aa.toml'
		# @used-by :meth:`NativeProfileTests.test_changed_created_link_does_not_stop_other_guarded_rollback()`
		def failing(target, path, primary):
			if path.name == 'upwork-af.toml':
				changed.unlink()
				changed.symlink_to(external)
				raise OSError('Later role creation failed')
			actual(target, path, primary)
		with patch.object(native, '_file_link', side_effect=failing):
			result = self.install(('C2',))
		self.assertFalse(result['valid'])
		self.assertEqual(result['rollback']['status'], 'partial')
		self.assertTrue(changed.samefile(external))
		self.assertEqual(personal.read_text(encoding='utf-8'), '# Original preferences\n')
		self.assertFalse((self.primary / 'platforms/codex/AGENTS.md').exists())
		self.assertFalse(native._linked(self.homes['C2'] / 'skills/upwork-init'))
	# @used-by :mod:`unittest`
	def test_skill_parent_link_injected_during_backup_is_preserved_without_escape(self):
		personal = self.write(self.homes['C2'] / 'AGENTS.md', '# Original preferences\n')
		external = self.root / 'external-user-skills'
		external.mkdir()
		sentinel = self.write(external / 'personal.txt', 'Preserve me\n')
		parent = self.homes['C2'] / 'skills'
		actual = native._backup
		# @used-by :meth:`NativeProfileTests.test_skill_parent_link_injected_during_backup_is_preserved_without_escape()`
		def changing(primary, state, target, payload):
			value = actual(primary, state, target, payload)
			if not native._linked(parent):
				native._directory_link(external, parent, self.primary)
			return value
		with patch.object(native, '_backup', side_effect=changing):
			result = self.install(('C2',))
		self.assertFalse(result['valid'])
		self.assertIn('Linked skill parent directory', str(result['issues']))
		self.assertTrue(parent.samefile(external))
		self.assertEqual(list(external.iterdir()), [sentinel])
		self.assertEqual(personal.read_text(encoding='utf-8'), '# Original preferences\n')
		self.assertFalse((self.primary / 'platforms/codex/AGENTS.md').exists())
	# @used-by :mod:`unittest`
	def test_skill_parent_link_injected_immediately_before_creation_cannot_escape(self):
		personal = self.write(self.homes['C2'] / 'AGENTS.md', '# Original preferences\n')
		external = self.root / 'external-user-skills'
		external.mkdir()
		parent = self.homes['C2'] / 'skills'
		actual = native._directory_link
		# @used-by :meth:`NativeProfileTests.test_skill_parent_link_injected_immediately_before_creation_cannot_escape()`
		def changing(target, path, primary):
			if not native._linked(parent):
				actual(external, parent, primary)
			actual(target, path, primary)
		with patch.object(native, '_directory_link', side_effect=changing):
			result = self.install(('C2',))
		self.assertFalse(result['valid'])
		self.assertTrue(parent.samefile(external))
		self.assertEqual(list(external.iterdir()), [])
		self.assertEqual(personal.read_text(encoding='utf-8'), '# Original preferences\n')
		self.assertFalse((self.primary / 'platforms/codex/AGENTS.md').exists())
	# @used-by :mod:`unittest`
	def test_role_parent_link_injected_immediately_before_creation_cannot_escape(self):
		personal = self.write(self.homes['C2'] / 'AGENTS.md', '# Original preferences\n')
		external = self.root / 'external-user-roles'
		external.mkdir()
		parent = self.homes['C2'] / 'agents'
		actual = native._file_link
		# @used-by :meth:`NativeProfileTests.test_role_parent_link_injected_immediately_before_creation_cannot_escape()`
		def changing(target, path, primary):
			if not native._linked(parent):
				native._directory_link(external, parent, primary)
			actual(target, path, primary)
		with patch.object(native, '_file_link', side_effect=changing):
			result = self.install(('C2',))
		self.assertFalse(result['valid'])
		self.assertTrue(parent.samefile(external))
		self.assertEqual(list(external.iterdir()), [])
		self.assertEqual(personal.read_text(encoding='utf-8'), '# Original preferences\n')
		self.assertFalse((self.primary / 'platforms/codex/AGENTS.md').exists())
	# @used-by :meth:`NativeProfileTests.check_skill_rename_rollback()`
	# @used-by :meth:`NativeProfileTests.test_concurrent_replacement_during_skill_rollback_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_dangling_directory_symlink_skill_is_retired()`
	# @used-by :meth:`NativeProfileTests.test_manually_replaced_obsolete_skill_directory_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_obsolete_skill_changed_during_backup_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_obsolete_skill_under_linked_parent_is_preserved()`
	# @used-by :meth:`NativeProfileTests.test_skill_rename_does_not_touch_unselected_profile_or_forget_ownership()`
	# @used-by :meth:`NativeProfileTests.test_skill_rename_retires_owned_dangling_link_with_identity_backup()`
	# @used-by :meth:`NativeProfileTests.test_unknown_prior_link_record_is_preserved_during_skill_rename()`
	# @used-by :meth:`NativeProfileTests.test_wrong_target_obsolete_skill_link_is_preserved()`
	def renamed_article(self):
		source = self.primary / 'skills/df-article'
		renamed = self.primary / 'skills/article-renamed'
		source.rename(renamed)
		return source, renamed
	# @used-by :mod:`unittest`
	def test_skill_rename_retires_owned_dangling_link_with_identity_backup(self):
		self.assertTrue(self.install(('C2',))['valid'])
		old = self.homes['C2'] / 'skills/df-article'
		identity = native._directory_link_identity(old)
		source, renamed = self.renamed_article()
		original = (renamed / 'SKILL.md').read_bytes()
		personal = self.root / 'personal-skill'
		personal.mkdir()
		unknown = self.homes['C2'] / 'skills/personal'
		native._directory_link(personal, unknown, self.primary)
		self.assertFalse(old.exists())
		self.assertTrue(native._linked(old))
		self.assertFalse(self.install(('C2',), check=True)['valid'])
		result = self.install(('C2',))
		self.assertTrue(result['valid'], result)
		self.assertFalse(native._exists(old))
		self.assertFalse(native._linked(old))
		self.assertTrue((self.homes['C2'] / 'skills/article-renamed').samefile(renamed))
		self.assertEqual((renamed / 'SKILL.md').read_bytes(), original)
		self.assertTrue(unknown.samefile(personal))
		state = native._load_state(self.primary)
		self.assertNotIn(str(old), state['profiles']['C2']['links'])
		self.assertIn(str(old), state['profiles']['C2']['retired'])
		payload = native._json(identity)
		backup = state['backups'][str(old) + ':' + hashlib.sha256(payload).hexdigest()]
		self.assertEqual(Path(backup).read_bytes(), payload)
		before = self.snapshot()
		self.assertTrue(self.install(('C2',), check=True)['valid'])
		again = self.install(('C2',))
		self.assertEqual((again['written'], again['removed'], again['linked']), ([], [], []))
		self.assertEqual(self.snapshot(), before)
	# @used-by :mod:`unittest`
	def test_removed_skill_retires_alias_without_deleting_canonical_directory(self):
		self.assertTrue(self.install(('C2',))['valid'])
		source = self.primary / 'skills/df-article'
		original = (source / 'SKILL.md').read_bytes()
		(source / 'SKILL.md').rename(source / 'ARCHIVED.md')
		result = self.install(('C2',))
		self.assertTrue(result['valid'], result)
		self.assertFalse(native._exists(self.homes['C2'] / 'skills/df-article'))
		self.assertTrue(source.is_dir())
		self.assertEqual((source / 'ARCHIVED.md').read_bytes(), original)
		self.assertTrue(self.install(('C2',), check=True)['valid'])
	# @used-by :mod:`unittest`
	def test_dangling_directory_symlink_skill_is_retired(self):
		self.assertTrue(self.install(('C2',))['valid'])
		old = self.homes['C2'] / 'skills/df-article'
		source = self.primary / 'skills/df-article'
		native._remove_link(old, source)
		old.symlink_to(source, target_is_directory=True)
		self.renamed_article()
		self.assertTrue(old.is_symlink())
		self.assertFalse(old.exists())
		result = self.install(('C2',))
		self.assertTrue(result['valid'], result)
		self.assertFalse(old.is_symlink())
	# @used-by :mod:`unittest`
	def test_skill_rename_does_not_touch_unselected_profile_or_forget_ownership(self):
		self.assertTrue(self.install(('C1', 'C2'))['valid'])
		source, renamed = self.renamed_article()
		old_c1 = self.homes['C1'] / 'skills/df-article'
		self.assertTrue(self.install(('C2',))['valid'])
		self.assertTrue(native._linked(old_c1))
		self.assertEqual(native._load_state(self.primary)['profiles']['C1']['links'][str(old_c1)], str(source))
		self.assertTrue(self.install(('C1',))['valid'])
		self.assertFalse(native._exists(old_c1))
		self.assertTrue((self.homes['C1'] / 'skills/article-renamed').samefile(renamed))
		self.assertTrue(self.install(('C1', 'C2'), check=True)['valid'])
	# @used-by :mod:`unittest`
	def test_manually_replaced_obsolete_skill_directory_is_preserved(self):
		self.assertTrue(self.install(('C2',))['valid'])
		source, renamed = self.renamed_article()
		old = self.homes['C2'] / 'skills/df-article'
		native._remove_link(old, source)
		sentinel = self.write(old / 'personal.txt', 'My content\n')
		before = self.snapshot()
		result = self.install(('C2',))
		self.assertFalse(result['valid'])
		self.assertIn('Obsolete managed skill link changed', str(result['issues']))
		self.assertEqual(self.snapshot(), before)
		self.assertEqual(sentinel.read_text(encoding='utf-8'), 'My content\n')
		self.assertTrue((renamed / 'SKILL.md').is_file())
	# @used-by :mod:`unittest`
	def test_wrong_target_obsolete_skill_link_is_preserved(self):
		self.assertTrue(self.install(('C2',))['valid'])
		source, _ = self.renamed_article()
		old = self.homes['C2'] / 'skills/df-article'
		native._remove_link(old, source)
		personal = self.root / 'personal-skill'
		personal.mkdir()
		native._directory_link(personal, old, self.primary)
		before = self.snapshot()
		result = self.install(('C2',))
		self.assertFalse(result['valid'])
		self.assertTrue(old.samefile(personal))
		self.assertEqual(self.snapshot(), before)
	# @used-by :mod:`unittest`
	def test_obsolete_skill_under_linked_parent_is_preserved(self):
		self.assertTrue(self.install(('C2',))['valid'])
		self.renamed_article()
		parent = self.homes['C2'] / 'skills'
		external = self.root / 'external-user-skills'
		parent.rename(external)
		native._directory_link(external, parent, self.primary)
		before = {p.name: native._directory_link_identity(p) for p in external.iterdir()}
		result = self.install(('C2',))
		self.assertFalse(result['valid'])
		self.assertIn('Linked obsolete skill parent directory', str(result['issues']))
		self.assertTrue(parent.samefile(external))
		self.assertEqual({p.name: native._directory_link_identity(p) for p in external.iterdir()}, before)
	# @used-by :meth:`NativeProfileTests.test_failed_skill_rename_restores_dangling_directory_junction_identity()`
	# @used-by :meth:`NativeProfileTests.test_failed_skill_rename_restores_dangling_directory_symlink_identity()`
	def check_skill_rename_rollback(self, directory_symlink=False):
		self.assertTrue(self.install(('C2',))['valid'])
		old = self.homes['C2'] / 'skills/df-article'
		source = self.primary / 'skills/df-article'
		if directory_symlink:
			native._remove_link(old, source)
			old.symlink_to(source, target_is_directory=True)
		identity = native._directory_link_identity(old)
		_, renamed = self.renamed_article()
		original = (renamed / 'SKILL.md').read_bytes()
		receipt = native._state_path(self.primary).read_bytes()
		actual = native._directory_link
		# @used-by :meth:`NativeProfileTests.check_skill_rename_rollback()`
		def failing(target, path, primary):
			if path.name == 'article-renamed':
				raise OSError('Renamed skill creation failed')
			actual(target, path, primary)
		with patch.object(native, '_directory_link', side_effect=failing):
			result = self.install(('C2',))
		self.assertFalse(result['valid'])
		self.assertEqual(result['rollback']['status'], 'complete', result)
		self.assertEqual(native._directory_link_identity(old), identity)
		self.assertFalse(old.exists())
		self.assertEqual((renamed / 'SKILL.md').read_bytes(), original)
		self.assertEqual(native._state_path(self.primary).read_bytes(), receipt)
		self.assertFalse(native._exists(self.homes['C2'] / 'skills/article-renamed'))
	# @used-by :mod:`unittest`
	def test_failed_skill_rename_restores_dangling_directory_junction_identity(self):
		self.check_skill_rename_rollback()
	# @used-by :mod:`unittest`
	def test_failed_skill_rename_restores_dangling_directory_symlink_identity(self):
		self.check_skill_rename_rollback(directory_symlink=True)
	# @used-by :mod:`unittest`
	def test_obsolete_skill_changed_during_backup_is_preserved(self):
		self.assertTrue(self.install(('C2',))['valid'])
		source, _ = self.renamed_article()
		old = self.homes['C2'] / 'skills/df-article'
		personal = self.root / 'personal-skill'
		personal.mkdir()
		receipt = native._state_path(self.primary).read_bytes()
		actual = native._backup
		# @used-by :meth:`NativeProfileTests.test_obsolete_skill_changed_during_backup_is_preserved()`
		def changing(primary, state, path, payload):
			value = actual(primary, state, path, payload)
			if path == old:
				native._remove_link(old, source)
				native._directory_link(personal, old, self.primary)
			return value
		with patch.object(native, '_backup', side_effect=changing):
			result = self.install(('C2',))
		self.assertFalse(result['valid'])
		self.assertIn('Obsolete skill link changed during migration', str(result['issues']))
		self.assertTrue(old.samefile(personal))
		self.assertEqual(native._state_path(self.primary).read_bytes(), receipt)
	# @used-by :mod:`unittest`
	def test_concurrent_replacement_during_skill_rollback_is_preserved(self):
		self.assertTrue(self.install(('C2',))['valid'])
		self.renamed_article()
		old = self.homes['C2'] / 'skills/df-article'
		receipt = native._state_path(self.primary).read_bytes()
		# @used-by :meth:`NativeProfileTests.test_concurrent_replacement_during_skill_rollback_is_preserved()`
		def failing(target, path, primary):
			self.write(old / 'personal.txt', 'Concurrent replacement\n')
			raise OSError('Renamed skill creation failed')
		with patch.object(native, '_directory_link', side_effect=failing):
			result = self.install(('C2',))
		self.assertFalse(result['valid'])
		self.assertEqual(result['rollback']['status'], 'partial')
		self.assertFalse(native._linked(old))
		self.assertEqual((old / 'personal.txt').read_text(encoding='utf-8'), 'Concurrent replacement\n')
		self.assertEqual(native._state_path(self.primary).read_bytes(), receipt)
		self.assertTrue(Path(result['recovery_receipt']).is_file())
	# 2026-11-14
	# "Unify projection publishing, _ManagedLink link lifecycle, and .agents/*.json manifest helpers across native_profiles.py, configuration.py, upwork_project.py, and text_diagnostics.py":
	# https://github.com/dmitry-ai/harness/issues/71
	# @used-by :mod:`unittest`
	def test_unified_managed_link_and_manifest_helpers(self):
		target_file = self.write(self.root / 'shared-role.toml', 'name = "aa"\n')
		role_link_path = self.root / 'links/aa.toml'
		role_link = native._ManagedLink(role_link_path, target_file, 'file-symlink', label='role')
		self.assertIn('Shared role file link is missing', role_link.readonly_issue()['message'])
		self.assertEqual('Obsolete owned role file link needs retirement', role_link.readonly_issue(retired=True)['message'])
		role_link.create(self.primary)
		role_link.verify_created()
		self.assertEqual('file-symlink', role_link.identity_dict()['kind'])
		role_link.remove_created()
		self.assertFalse(native._exists(role_link_path))
		manifest_path = self.write(self.root / 'manifest/rules.json', json.dumps({'entries': [{'path': '../rules'}]}))
		loaded = configuration.load_discovery_manifest(manifest_path)
		resolved, has_extra = configuration.resolve_manifest_entry(manifest_path.parent, loaded['entries'][0])
		self.assertEqual((self.root / 'rules').resolve(), resolved)
		self.assertFalse(has_extra)
		self.assertEqual(2, len(configuration.project_discovery_entries(self.primary, 'rules', require_dir=True)))
		block = f'{configuration.START}\nmanaged\n{configuration.END}'
		merged = configuration.replace_managed_block('prefix', block)
		self.assertEqual(block, configuration.extract_managed_block(merged))
		backup, digest = configuration.store_content_backup(self.root / 'backups', target_file, b'payload')
		self.assertEqual(b'payload', backup.read_bytes())
		self.assertEqual(digest, configuration.receipt_sha256({'sha256': digest}))
	# @used-by :mod:`unittest`
	def test_unknown_prior_link_record_is_preserved_during_skill_rename(self):
		self.assertTrue(self.install(('C2',))['valid'])
		unknown = self.homes['C2'] / 'custom/personal-skill'
		personal = self.root / 'personal-skill'
		personal.mkdir()
		native._directory_link(personal, unknown, self.primary)
		state = native._load_state(self.primary)
		state['profiles']['C2']['links'][str(unknown)] = str(personal)
		self.write(native._state_path(self.primary), json.dumps(state))
		self.renamed_article()
		self.assertTrue(self.install(('C2',))['valid'])
		self.assertTrue(unknown.samefile(personal))
		self.assertEqual(native._load_state(self.primary)['profiles']['C2']['links'][str(unknown)], str(personal))
	# 2026-11-16
	# "Isolate public DOM captures in chrome-headless-shell, enforce fail-closed primary Chrome profile verification, and block loopback CDP bypasses":
	# https://github.com/dmitry-ai/harness/issues/80
	# @used-by :mod:`unittest`
	def test_m4_and_m5_scrub_antigravity_cdp_grant_mcp_hooks_and_codex_chrome_plugin(self):
		self.write(self.gravity['A6'] / 'config.json', json.dumps({'userSettings': {'globalPermissionGrants': {'allow': ['command(curl.exe -s http://127.0.0.1:9222/json)', 'read_url(*)']}}}))
		fake_hs = self.write(self.root / 'tools/chrome-headless-shell.exe', 'binary')
		cfg_with_hs = deepcopy(self.config)
		cfg_with_hs['text'] = {'browser': {'headless_shell': {'executable': str(fake_hs)}}}
		self.write(self.primary / 'runtime.json', json.dumps(cfg_with_hs))
		self.write(self.gravity['A6'] / 'mcp_config.json', json.dumps({'mcpServers': {'chrome-devtools': {'command': 'npx', 'args': ['-y', 'chrome-devtools-mcp', '--autoConnect', '--browser-url=http://127.0.0.1:9222']}}}))
		self.write(self.homes['C2'] / 'config.toml', 'model = "mine"\n\n[plugins."chrome@openai-bundled"]\nenabled = true\n\n[plugins."browser@openai-bundled"]\nenabled = true\n')
		result = self.install(('A6', 'C2'))
		self.assertTrue(result['valid'], result)
		hooks = json.loads((self.gravity['A6'] / 'hooks.json').read_text(encoding='utf-8'))
		self.assertIn('mcp_.*|invoke_subagent', hooks['rules-and-server-gate']['PreToolUse'][0]['matcher'])
		ag_cfg = json.loads((self.gravity['A6'] / 'config.json').read_text(encoding='utf-8'))
		self.assertEqual(ag_cfg['userSettings']['globalPermissionGrants']['allow'], ['read_url(*)'])
		mcp_cfg = json.loads((self.gravity['A6'] / 'mcp_config.json').read_text(encoding='utf-8'))
		mcp_args = mcp_cfg['mcpServers']['chrome-devtools']['args']
		self.assertIn('--headless', mcp_args)
		self.assertIn('--isolated', mcp_args)
		self.assertFalse(any((a.startswith(('--autoConnect', '--browser-url')) for a in mcp_args)))
		codex_cfg = tomllib.loads((self.homes['C2'] / 'config.toml').read_text(encoding='utf-8'))
		self.assertFalse(codex_cfg['plugins']['chrome@openai-bundled']['enabled'])
		self.assertTrue(codex_cfg['plugins']['browser@openai-bundled']['enabled'])
		self.assertTrue(self.install(('A6', 'C2'), check=True)['valid'])
	# 2026-11-20
	# "Replace V2 verbal directory names with Ⰿ/♕/♙ symbols and add Antigravity hook runner":
	# https://github.com/dmitry-ai/harness/issues/103
	# @used-by :mod:`unittest`
	def test_v2_unicode_primary_generates_ascii_hook_runner_upgrades_legacy_hooks_and_runs_via_cmd_exe(self):
		import shutil
		import subprocess
		from agent_tools import upwork_project as up
		v2_primary = self.root / 'v2_harness/\u2c0f/\u227b/\u2655/\u26ef'
		shutil.copytree(self.primary, v2_primary)
		# 2026-11-26 "Extract general duplicated helpers into Df/Core and Df/Qa": https://github.com/dmitry-ai/harness/issues/378
		# 2026-12-06 "Consolidate doc4-anti-slop-gate into RulesServerGate and skip scratch root scan": https://github.com/dmitry-ai/harness/issues/557
		shutil.copytree(runtime.PRIMARY / 'scripts/Df', v2_primary / 'scripts/Df', ignore=shutil.ignore_patterns('__pycache__'), dirs_exist_ok=True)
		shutil.copytree(runtime.PRIMARY / 'scripts/agent_tools', v2_primary / 'scripts/agent_tools', ignore=shutil.ignore_patterns('__pycache__'), dirs_exist_ok=True)
		for rel in ('scripts/check_markdown_slop.py', 'scripts/check_rules_and_server_gate.py', 'paths.json'):
			src = runtime.PRIMARY / rel
			dst = v2_primary / rel
			dst.parent.mkdir(parents=True, exist_ok=True)
			shutil.copyfile(src, dst)
		old_primary = self.root / 'v2_harness/Artifacts/\u227b/Deliverables/\u26ef'
		self.write(self.gravity['A6'] / 'hooks.json', json.dumps(up.legacy_direct_global_hooks(old_primary)))
		res = native.install_native_profiles(('A6',), primary=v2_primary)
		self.assertTrue(res['valid'], res)
		runner_file = self.gravity['A6'] / 'harness_hook_runner.py'
		self.assertTrue(runner_file.is_file())
		self.assertTrue(runner_file.read_text(encoding='utf-8').isascii())
		hooks = json.loads((self.gravity['A6'] / 'hooks.json').read_text(encoding='utf-8'))
		self.assertNotIn('doc4-anti-slop-gate', hooks)
		slop_cmd = hooks['rules-and-server-gate']['PreToolUse'][0]['hooks'][0]['command']
		self.assertTrue(slop_cmd.isascii(), slop_cmd)
		self.assertNotIn('\u2c0f', slop_cmd)
		payload = json.dumps({'toolCall': {'name': 'write_file', 'args': {'Path': str(self.root / 'sample.md'), 'Content': 'First short sentence. Second sentence on same line.\n'}}})
		proc = subprocess.run(['cmd', '/c', slop_cmd], cwd=str(self.gravity['A6']), input=payload, text=True, encoding='utf-8', capture_output=True, check=False)
		self.assertEqual(proc.returncode, 0, proc.stderr)
		decision = json.loads(proc.stdout)
		self.assertEqual(decision['decision'], 'deny')
		self.assertIn('multiple sentences', decision['reason'])
	# 2026-11-20
	# "Canonicalize native profile manifests and Codex links across compatibility junctions in install-global":
	# https://github.com/dmitry-ai/harness/issues/106
	# @used-by :mod:`unittest`
	def test_install_global_rewrites_manifests_and_codex_links_even_when_compatibility_junction_exists(self):
		import shutil
		old_primary = self.root / 'v2_mig/Artifacts/\u227b/Deliverables/\u26ef'
		shutil.copytree(self.primary, old_primary)
		self.assertTrue(native.install_native_profiles(('A6', 'C2'), primary=old_primary)['valid'])
		new_primary = self.root / 'v2_mig/\u2c0f/\u227b/\u2655/\u26ef'
		new_primary.parent.mkdir(parents=True, exist_ok=True)
		shutil.move(str(old_primary), str(new_primary))
		native._directory_link(new_primary, old_primary, new_primary)
		self.assertFalse(native.install_native_profiles(('A6', 'C2'), primary=new_primary, check=True)['valid'])
		res = native.install_native_profiles(('A6', 'C2'), primary=new_primary)
		self.assertTrue(res['valid'], res)
		for kind in ('rules', 'skills', 'agents'):
			data = json.loads((self.gravity['A6'] / f'{kind}.json').read_text(encoding='utf-8'))
			self.assertEqual([{'path': (new_primary / f'platforms/antigravity/{kind}.json').as_posix()}], data['inherits'])
			self.assertNotIn('Artifacts', json.dumps(data))
		skill_link = self.homes['C2'] / 'skills/df-article'
		role_link = self.homes['C2'] / 'agents/upwork-aa.toml'
		self.assertEqual(str(native._link_target_path(skill_link)), str(native._absolute(new_primary / 'skills/df-article')))
		self.assertEqual(str(native._link_target_path(role_link)), str(native._absolute(new_primary / 'platforms/codex/agents/upwork-aa.toml')))
		old_primary.rmdir()
		self.assertTrue(native.install_native_profiles(('A6', 'C2'), primary=new_primary, check=True)['valid'])
		self.assertEqual((skill_link / 'SKILL.md').read_text(encoding='utf-8'), (new_primary / 'skills/df-article/SKILL.md').read_text(encoding='utf-8'))
		self.assertEqual(role_link.read_bytes(), (new_primary / 'platforms/codex/agents/upwork-aa.toml').read_bytes())
	# 2026-11-20
	# "Canonicalize native profile manifests and Codex links across compatibility junctions in install-global":
	# https://github.com/dmitry-ai/harness/issues/106
	# @used-by :mod:`unittest`
	def test_install_global_recovers_dangling_relocated_codex_links_when_receipt_already_points_to_primary(self):
		import shutil
		old_primary = self.root / 'v2_rec/Artifacts/\u227b/Deliverables/\u26ef'
		shutil.copytree(self.primary, old_primary)
		self.assertTrue(native.install_native_profiles(('C2',), primary=old_primary)['valid'])
		new_primary = self.root / 'v2_rec/\u2c0f/\u227b/\u2655/\u26ef'
		new_primary.parent.mkdir(parents=True, exist_ok=True)
		shutil.move(str(old_primary), str(new_primary))
		state_path = native._state_path(new_primary)
		state = json.loads(state_path.read_text(encoding='utf-8'))
		state['profiles']['C2']['links'] = {k: v.replace('Artifacts\\\u227b\\Deliverables\\\u26ef', '\u2c0f\\\u227b\\\u2655\\\u26ef').replace('Artifacts/\u227b/Deliverables/\u26ef', '\u2c0f/\u227b/\u2655/\u26ef') for k, v in state['profiles']['C2']['links'].items()}
		state['profiles']['C2']['role_targets'] = {k: v.replace('Artifacts\\\u227b\\Deliverables\\\u26ef', '\u2c0f\\\u227b\\\u2655\\\u26ef').replace('Artifacts/\u227b/Deliverables/\u26ef', '\u2c0f/\u227b/\u2655/\u26ef') for k, v in state['profiles']['C2']['role_targets'].items()}
		self.write(state_path, json.dumps(state))
		personal_target = self.root / 'personal-skill'
		(personal_target / 'SKILL.md').parent.mkdir(parents=True, exist_ok=True)
		self.write(personal_target / 'SKILL.md', 'Keep my personal linked skill.\n')
		personal_link = self.homes['C2'] / 'skills/personal'
		native._directory_link(personal_target, personal_link, new_primary)
		res = native.install_native_profiles(('C2',), primary=new_primary)
		self.assertTrue(res['valid'], res)
		skill_link = self.homes['C2'] / 'skills/df-article'
		role_link = self.homes['C2'] / 'agents/upwork-aa.toml'
		self.assertEqual(str(native._link_target_path(skill_link)), str(native._absolute(new_primary / 'skills/df-article')))
		self.assertEqual(str(native._link_target_path(role_link)), str(native._absolute(new_primary / 'platforms/codex/agents/upwork-aa.toml')))
		self.assertEqual((skill_link / 'SKILL.md').read_text(encoding='utf-8'), (new_primary / 'skills/df-article/SKILL.md').read_text(encoding='utf-8'))
		self.assertEqual(role_link.read_bytes(), (new_primary / 'platforms/codex/agents/upwork-aa.toml').read_bytes())
		self.assertEqual(str(native._link_target_path(personal_link)), str(native._absolute(personal_target)))
		self.assertTrue(native.install_native_profiles(('C2',), primary=new_primary, check=True)['valid'])
	# 2026-11-21
	# "Add idempotent Antigravity PreInvocation turn-begin hook and dry-run flag":
	# https://github.com/dmitry-ai/harness/issues/116
	# @used-by :mod:`unittest`
	def test_build_native_publishes_shared_hooks_and_upgrades_stop_only_final_turn_gate(self):
		from agent_tools.upwork_project import canonical_global_hooks, legacy_runner_global_hooks
		legacy_hooks = legacy_runner_global_hooks(self.primary)
		legacy_hooks['my-custom-hook'] = {'PostToolUse': [{'matcher': 'run_command', 'hooks': [{'type': 'command', 'command': 'echo ok'}]}]}
		self.write(self.gravity['A6'] / 'hooks.json', json.dumps(legacy_hooks))
		built = native.build_shared_native(self.primary)
		self.assertTrue(built['valid'], built)
		shared_hooks_path = self.primary / 'platforms/antigravity/hooks.json'
		self.assertTrue(shared_hooks_path.is_file())
		shared_hooks = json.loads(shared_hooks_path.read_text(encoding='utf-8'))
		self.assertEqual(shared_hooks, canonical_global_hooks(self.primary))
		self.assertIn('PreInvocation', shared_hooks['final-turn-gate'])
		self.assertIn('Stop', shared_hooks['final-turn-gate'])
		res = self.install(('A6',))
		self.assertTrue(res['valid'], res)
		installed_hooks = json.loads((self.gravity['A6'] / 'hooks.json').read_text(encoding='utf-8'))
		self.assertEqual(installed_hooks['final-turn-gate'], canonical_global_hooks(self.primary)['final-turn-gate'])
		self.assertEqual(installed_hooks['my-custom-hook'], legacy_hooks['my-custom-hook'])
		self.assertTrue(self.install(('A6',), check=True)['valid'])
