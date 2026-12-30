# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import ExitStack, nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Arch.NativeRole import NativeRole
from Df.Harness.Config.NativeBuilder import NativeBuilder
from Df.Harness.Gate.RulesAuditChecker import RulesAuditChecker
from Df.Harness.Gate.RulesAuditor import RulesAuditor
from Df.Harness.Gate.RulesManifest import RulesManifest
# 2026-12-30
# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
# https://github.com/dmitry-ai/harness/issues/1327
import atexit
import importlib
import json
import tempfile
import unittest
# 2026-12-27 "Align cross-platform model_decision and app rule projections": https://github.com/dmitry-ai/harness/issues/1023
class T58(unittest.TestCase):
	# 2026-12-28
	# "Hermetize tests/41–60/58.py with per-test fixtures":
	# https://github.com/dmitry-ai/harness/issues/1161
	_WARM = (tuple((importlib.import_module(m) for m in ('Df.Harness.App.AppManifestCatalog', 'Df.Harness.App.AppRegistry', 'Df.Harness.Config.NativeProfile.Applier', 'Df.Harness.Config.NativeProfile.ManagedLink', 'Df.Harness.Config.NativeProfile.Plan', 'Df.Harness.Config.ProjectionPublisher', 'Df.Harness.Config.WorkspaceManifestSyncer', 'Df.Harness.Gate.RepoLinkGate', 'Df.Harness.Gate.RulesBudgetPolicy', 'Df.Harness.Path.CacheStore', 'Df.Harness.Path.ProjectPaths', 'Df.Harness.Path.Registry', 'Df.Harness.Runtime.LauncherRenderer', 'Df.Harness.Runtime.SettingsLoader', 'Df.Harness.lib.config_blocks', 'Df.Harness.lib.config_codex', 'Df.Harness.lib.native_ag_plan', 'Df.Harness.lib.native_codex_plan', 'Df.Harness.lib.native_codex_roles', 'Df.Harness.lib.native_links', 'Df.Harness.lib.native_opencode_plan', 'Df.Harness.lib.path_resolve', 'Df.Harness.lib.runtime_context', 'Df.Harness.lib.runtime_instances', 'Df.Harness.lib.runtime_launcher_templates', 'Df.Harness.lib.storage', 'agent_tools.arch.native_role', 'agent_tools.links', 'agent_tools.path_registry', 'agent_tools.repo_link_gate', 'agent_tools.rules_manifest', 'markdown_it', 'tomllib'))), importlib.import_module('agent_tools.links').validate_content('# Warm\n', local_anchors=True, readable_links=True))
	# 2026-12-30
	# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
	# https://github.com/dmitry-ai/harness/issues/1327
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-27 "Align cross-platform model_decision and app rule projections": https://github.com/dmitry-ai/harness/issues/1023
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		# 2026-12-28
		# "Hermetize tests/41–60/58.py with per-test fixtures":
		# https://github.com/dmitry-ai/harness/issues/1161
		# 2026-12-30
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
		# https://github.com/dmitry-ai/harness/issues/1327
		base, prim, proj = self._seed_rules(self._tmp_root('t1'), with_local=True)
		canon, app_r = (base / 'canon', prim / 'apps/magento/rules/20-magento-boundaries.md')
		loc_a, loc_m, missing = (proj / '.agents/rules/90-project.md', proj / '.agents/rules/91-frontend.md', base / 'nonexistent.md')
		ws_desc = proj / '.agents/rules/92-blank-desc.md'
		ws_desc.write_text('---\ntrigger: model_decision\ndescription: "   "\n---\n# Blank\n', encoding='utf-8', newline='\n')
		text = RulesManifest.render_codex_loader(prim, [app_r, loc_a, loc_m, ws_desc, missing, app_r], display_root=canon)
		head, sep, tail = text.partition('On-demand ')
		self.assertTrue(sep)
		self.assertIn((canon / 'rules/00-scope.md').as_posix(), head)
		self.assertIn(loc_a.as_posix(), head)
		self.assertIn(missing.as_posix(), head)
		self.assertNotIn('20-magento-boundaries.md', head)
		self.assertNotIn('91-frontend.md', head)
		self.assertIn(f"- {(canon / 'rules/11-code-formatting.md').as_posix()} — Code style", tail)
		self.assertIn(f"- {(canon / 'apps/magento/rules/20-magento-boundaries.md').as_posix()} — Magento bounds", tail)
		self.assertIn(f'- {loc_m.as_posix()} — Frontend rules', tail)
		self.assertIn(f'- {ws_desc.as_posix()} — Read when relevant', tail)
		self.assertEqual(1, tail.count('20-magento-boundaries.md'))
	# 2026-12-27 "Align cross-platform model_decision and app rule projections": https://github.com/dmitry-ai/harness/issues/1023
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		# 2026-12-28
		# "Hermetize tests/41–60/58.py with per-test fixtures":
		# https://github.com/dmitry-ai/harness/issues/1161
		# 2026-12-30
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
		# https://github.com/dmitry-ai/harness/issues/1327
		base, prim, proj = self._seed_rules(self._tmp_root('t2'), with_local=True)
		canon = base / 'canon'
		(prim / 'rules/12-blank.md').write_text('---\ntrigger: model_decision\ndescription: "   "\n---\n# Blank\n', encoding='utf-8', newline='\n')
		app_r, loc_m = (prim / 'apps/magento/rules/20-magento-boundaries.md', proj / '.agents/rules/91-frontend.md')
		lines = RulesManifest.render_on_demand_catalog(prim, canon, local=(app_r, loc_m))
		joined = '\n'.join(lines)
		self.assertIn('model_decision', lines[0])
		self.assertIn(f"- {(canon / 'rules/11-code-formatting.md').as_posix()} — Code style", joined)
		self.assertIn(f"- {(canon / 'rules/12-blank.md').as_posix()} — Read when relevant", joined)
		self.assertIn(f"- {(canon / 'apps/magento/rules/20-magento-boundaries.md').as_posix()} — Magento bounds", joined)
		self.assertIn(f'- {loc_m.as_posix()} — Frontend rules', joined)
		self.assertNotIn('00-scope.md', joined)
		empty_prim = base / 'empty_prim'
		empty_prim.mkdir(parents=True)
		self.assertEqual([], RulesManifest.render_on_demand_catalog(empty_prim, canon))
	# 2026-12-27 "Align cross-platform model_decision and app rule projections": https://github.com/dmitry-ai/harness/issues/1023
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# 2026-12-28
		# "Hermetize tests/41–60/58.py with per-test fixtures":
		# https://github.com/dmitry-ai/harness/issues/1161
		# 2026-12-30
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
		# https://github.com/dmitry-ai/harness/issues/1327
		base, prim, _ = self._seed_rules(self._tmp_root('t3'))
		canon = base / 'canon'
		oc_cfg = {'roles': {'AA': {'agent': 'upwork-aa'}, 'AF': {'agent': 'af-worker'}, 'ARCH': {'agent': 'arch-auditor'}, 'BUILDER': {'agent': 'code-worker'}, 'STRATEGIST': {'agent': 'arch-strategist'}}, 'subagents': {'selection': 'parent'}}
		out: dict[Path, str] = {}
		NativeRole.populate_opencode(out, prim, canon, oc_cfg)
		# 2026-12-30
		# "Project isolated read-only ORACLE and upwork-aa manifests across platforms":
		# https://github.com/dmitry-ai/harness/issues/1350
		for agent in ('code-worker', 'af-worker'):
			body = out[prim / f'platforms/opencode/agents/{agent}.md']
			self.assertIn(f"- {(canon / 'rules/11-code-formatting.md').as_posix()} — Code style", body)
			self.assertIn('apps/<app>/rules/*.md', body)
		for ro_agent in ('arch-auditor', 'arch-strategist', 'upwork-aa'):
			ro_body = out[prim / f'platforms/opencode/agents/{ro_agent}.md']
			self.assertNotIn('11-code-formatting.md', ro_body)
			self.assertIn('effect: deny', ro_body)
	# 2026-12-27 "Align cross-platform model_decision and app rule projections": https://github.com/dmitry-ai/harness/issues/1023
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		# 2026-12-27 "Eliminate sub-100ms test duration spikes in T14/T58/T59": https://github.com/dmitry-ai/harness/issues/1030
		# 2026-12-28
		# "Hermetize tests/41–60/58.py with per-test fixtures":
		# https://github.com/dmitry-ai/harness/issues/1161
		# 2026-12-30
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
		# https://github.com/dmitry-ai/harness/issues/1327
		_, prim, proj = self._SEEDS['t4']
		res_w = self._run_builder(prim, proj, check=False)
		self.assertTrue(res_w['valid'], res_w)
		agents_md = (proj / 'AGENTS.md').read_text(encoding='utf-8')
		head, _, tail = agents_md.partition('On-demand ')
		self.assertNotIn('20-magento-boundaries.md', head)
		self.assertIn('20-magento-boundaries.md', tail)
		self.assertIn('11-code-formatting.md', (prim / 'platforms/opencode/agents/code-worker.md').read_text(encoding='utf-8'))
		worker_md = (prim / 'platforms/opencode/agents/code-worker.md').read_text(encoding='utf-8')
		self.assertIn('rules/11-code-formatting.md', worker_md)
		self.assertIn('apps/<app>/rules/*.md', worker_md)
	# 2026-12-27 "Eliminate sub-100ms test duration spikes in T14/T58/T59": https://github.com/dmitry-ai/harness/issues/1030
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		# 2026-12-28
		# "Hermetize tests/41–60/58.py with per-test fixtures":
		# https://github.com/dmitry-ai/harness/issues/1161
		# 2026-12-30
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
		# https://github.com/dmitry-ai/harness/issues/1327
		_, prim, proj = self._SEEDS['t5']
		res_c = self._run_builder(prim, proj, check=True, seed_first=True)
		self.assertTrue(res_c['valid'], res_c)
	# 2026-12-27
	# "Mandate git --no-optional-locks in read-only architecture subagent protocols and manifests":
	# https://github.com/dmitry-ai/harness/issues/1072
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		# 2026-12-28
		# "Hermetize tests/41–60/58.py with per-test fixtures":
		# https://github.com/dmitry-ai/harness/issues/1161
		# 2026-12-30
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
		# https://github.com/dmitry-ai/harness/issues/1327
		base, prim, _ = self._seed_rules(self._tmp_root('t6'))
		canon = base / 'canon'
		ag_cfg = {'roles': {'ARCH': {'agent': 'arch-auditor'}, 'STRATEGIST': {'agent': 'arch-strategist'}}, 'subagents': {'selection': 'parent'}}
		oc_cfg = {'roles': {'ARCH': {'agent': 'arch-auditor'}, 'STRATEGIST': {'agent': 'arch-strategist'}}, 'subagents': {'selection': 'parent'}}
		ag_out: dict[Path, str] = {}
		oc_out: dict[Path, str] = {}
		NativeRole().populate_antigravity(ag_out, prim, canon, ag_cfg)
		NativeRole.populate_opencode(oc_out, prim, canon, oc_cfg)
		for rel, out_map in (('agents/arch-auditor.md', ag_out), ('agents/arch-strategist.md', ag_out), ('platforms/opencode/agents/arch-auditor.md', oc_out), ('platforms/opencode/agents/arch-strategist.md', oc_out)):
			self.assertIn('--no-optional-locks', out_map[prim / rel], rel)
	# 2026-12-28
	# "Project Codex-free OpenCode workspace AGENTS.md adapter in NativeBuilder":
	# https://github.com/dmitry-ai/harness/issues/1157
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		# 2026-12-30
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
		# https://github.com/dmitry-ai/harness/issues/1327
		prim, proj, empty = self._SEEDS['t7']
		rt_oc = {'platforms': {'opencode': {'roles': {'BUILDER': {'agent': 'code-worker'}}, 'subagents': {'selection': 'parent'}}}, 'version': 2, 'workspace_root': str(proj)}
		with self._opencode_ctx():
			self.assertTrue(NativeBuilder(proj, prim, check=False, settings_fn=lambda _p=None: rt_oc).run()['valid'] and NativeBuilder(proj, prim, check=True, settings_fn=lambda _p=None: rt_oc).run()['valid'])
			self.assertTrue(NativeBuilder(empty, prim, check=False, settings_fn=lambda _p=None: {'platforms': {}, 'version': 2, 'workspace_root': str(empty)}).run()['valid'] and (not (empty / 'AGENTS.md').exists()))
		agents_md = (proj / 'AGENTS.md').read_text(encoding='utf-8')
		head, sep, tail = agents_md.partition('On-demand ')
		self.assertTrue(sep and agents_md.startswith('# Harness: OpenCode\n') and 'platforms/opencode.md' in head and '20-magento-boundaries.md' in tail and ('20-magento-boundaries.md' not in head) and ('--platform codex' not in agents_md) and ('CODEX_THREAD_ID' not in agents_md))
		self.assertTrue(RulesManifest.is_generated_workspace_adapter('AGENTS.md', agents_md) and RulesAuditChecker.is_generated_codex_adapter('AGENTS.md', agents_md) and (not RulesManifest.is_generated_workspace_adapter('GEMINI.md', agents_md)))
		self.assertFalse(RulesManifest.is_generated_workspace_adapter('AGENTS.md', agents_md + '--platform codex\n'))
		self.assertFalse(RulesManifest.is_generated_workspace_adapter('AGENTS.md', agents_md + '# Codex\n'))
		self.assertTrue(any(('CROSS_PLATFORM_CODEX_LEAK' == i['code'] for i in RulesAuditChecker.check_cross_platform_leaks([], [{'label': 'AGENTS.md', 'text': agents_md + '# Codex\n'}]))))
		self.assertIn((prim.parent / 'canon/platforms/opencode.md').as_posix(), RulesManifest.render_opencode_loader(prim, display_root=prim.parent / 'canon'))
		rep = RulesAuditor(prim, workspace=proj).audit()
		self.assertTrue(rep['valid'] and 0 == rep['workspace_auto_bytes'] and [] == rep['issues'], rep)
	# 2026-12-28
	# "Project Codex-free OpenCode workspace AGENTS.md adapter in NativeBuilder":
	# https://github.com/dmitry-ai/harness/issues/1157
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		# 2026-12-30
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
		# https://github.com/dmitry-ai/harness/issues/1327
		prim, proj, empty = self._SEEDS['t8']
		rt_off_c = {'platforms': {'codex': {'enabled': False, 'roles': {}}, 'opencode': {'enabled': True, 'roles': {'BUILDER': {'agent': 'code-worker'}}, 'subagents': {'selection': 'parent'}}}, 'version': 2, 'workspace_root': str(proj)}
		rt_off_o = {'platforms': {'opencode': {'enabled': False, 'roles': {'BUILDER': {'agent': 'code-worker'}}}}, 'version': 2, 'workspace_root': str(empty)}
		with self._opencode_ctx():
			self.assertTrue(NativeBuilder(proj, prim, check=False, settings_fn=lambda _p=None: rt_off_c).run()['valid'])
			self.assertTrue(NativeBuilder(empty, prim, check=False, settings_fn=lambda _p=None: rt_off_o).run()['valid'])
		self.assertTrue((proj / 'AGENTS.md').read_text(encoding='utf-8').startswith('# Harness: OpenCode\n'))
		self.assertFalse((proj / '.codex/config.toml').exists() or (empty / 'AGENTS.md').exists())
	# 2026-12-28
	# "Inject on-demand rule catalog into Antigravity af-worker manifest in NativeRole":
	# https://github.com/dmitry-ai/harness/issues/1160
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		# 2026-12-30
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
		# https://github.com/dmitry-ai/harness/issues/1327
		base, prim, _ = self._seed_rules(self._tmp_root('t9'))
		canon = base / 'canon'
		ag_cfg = {'roles': {'AF': {'agent': 'af-worker'}, 'ARCH': {'agent': 'arch-auditor'}, 'STRATEGIST': {'agent': 'arch-strategist'}}, 'subagents': {'selection': 'parent'}}
		out: dict[Path, str] = {}
		NativeRole().populate_antigravity(out, prim, canon, ag_cfg)
		af_body = out[prim / 'agents/af-worker.md']
		self.assertIn(f"- {(canon / 'rules/11-code-formatting.md').as_posix()} — Code style", af_body)
		self.assertIn((canon / 'apps/<app>/rules/*.md').as_posix(), af_body)
		self.assertNotIn('00-scope.md', af_body)
		self.assertLess(af_body.index('apps/<app>/rules/*.md'), af_body.index('<!-- https://github.com/dmitry-ai/harness/issues/217 -->'))
		for rel in ('agents/arch-auditor.md', 'agents/arch-strategist.md'):
			ro_body = out[prim / rel]
			self.assertTrue('--no-optional-locks' in ro_body and ('11-code-formatting.md' not in ro_body) and ('apps/<app>/rules/*.md' not in ro_body), rel)
	# 2026-12-27 "Align cross-platform model_decision and app rule projections": https://github.com/dmitry-ai/harness/issues/1023
	# @used-by :meth:`T58._opencode_ctx()`
	# @used-by :meth:`T58._run_builder()`
	@staticmethod
	def _fast_write(path: Path, data: bytes) -> None:
		path.parent.mkdir(parents=True, exist_ok=True)
		path.write_bytes(data)
	# 2026-12-30
	# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
	# https://github.com/dmitry-ai/harness/issues/1327
	# @used-by :meth:`T58.t7()`
	# @used-by :meth:`T58.t8()`
	@classmethod
	def _opencode_ctx(cls) -> ExitStack:
		ok_sh, pp_fn, dd_fn = ({'issues': [], 'removed': [], 'valid': True, 'written': []}, lambda r, **_k: SimpleNamespace(agents_config_dir=Path(r) / '.agents', codex_config_toml=Path(r) / '.codex/config.toml'), lambda r: Path(r) / '\ua616/data')
		st = ExitStack()
		for tgt, val in (('Df.Harness.lib.native_codex_plan.dfh_build_shared_native', ok_sh), ('Df.Harness.lib.native_ag_plan.dfh_shared_native_outputs', {}), ('Df.Harness.lib.native_ag_plan.dfh_legacy_project_projection_paths', []), ('Df.Harness.Config.NativeBuilder.dfh_is_linked_path', False), ('Df.Harness.Config.WorkspaceManifestSyncer.dfh_is_linked_path', False), ('Df.Harness.Config.WorkspaceManifestSyncer.dfh_relocated_harness_code_dirs', []), ('Df.Harness.lib.config_codex.dfh_relocated_harness_code_dirs', []), ('Df.Harness.Config.ProjectionPublisher.dfh_has_linked_ancestor', None), ('Df.Harness.Config.WorkspaceManifestSyncer.dfh_has_linked_ancestor', None)):
			st.enter_context(patch(tgt, return_value=val))
		for tgt, fn in (('Df.Harness.Config.NativeBuilder.dfh_project_paths', pp_fn), ('Df.Harness.lib.config_codex.dfh_project_paths', pp_fn), ('Df.Harness.Config.ProjectionPublisher.dfh_project_paths', pp_fn), ('Df.Harness.lib.config_blocks.dfh_data_dir_for', dd_fn), ('Df.Harness.Config.ProjectionPublisher.dfh_data_dir_for', dd_fn), ('Df.Harness.Config.ProjectionPublisher.dfh_locked', lambda _p: nullcontext()), ('Df.Harness.Config.ProjectionPublisher.dfh_replace_bytes', cls._fast_write), ('Df.Harness.Config.WorkspaceManifestSyncer.dfh_replace_bytes', cls._fast_write)):
			st.enter_context(patch(tgt, side_effect=fn))
		return st
	# 2026-12-27 "Eliminate sub-100ms test duration spikes in T14/T58/T59": https://github.com/dmitry-ai/harness/issues/1030
	# 2026-12-28
	# "Hermetize tests/41–60/58.py with per-test fixtures":
	# https://github.com/dmitry-ai/harness/issues/1161
	# @used-by :meth:`T58.t4()`
	# @used-by :meth:`T58.t5()`
	@classmethod
	def _run_builder(cls, prim: Path, proj: Path, *, check: bool, seed_first: bool=False) -> dict:
		rt, pp, dd = (json.loads((prim / 'runtime.json').read_text(encoding='utf-8')), SimpleNamespace(agents_config_dir=proj / '.agents', codex_config_toml=proj / '.codex/config.toml'), proj / '\ua616/data')
		specs = (('Df.Harness.Config.NativeBuilder.dfh_project_paths', pp), ('Df.Harness.lib.config_codex.dfh_project_paths', pp), ('Df.Harness.Config.ProjectionPublisher.dfh_project_paths', pp), ('Df.Harness.lib.config_blocks.dfh_is_linked_path', False), ('Df.Harness.Config.NativeBuilder.dfh_is_linked_path', False), ('Df.Harness.Config.WorkspaceManifestSyncer.dfh_is_linked_path', False), ('Df.Harness.Config.NativeProfile.Applier.dfh_is_linked_path', False), ('Df.Harness.Config.WorkspaceManifestSyncer.dfh_has_linked_ancestor', None), ('Df.Harness.Config.WorkspaceManifestSyncer.dfh_relocated_harness_code_dirs', []), ('Df.Harness.lib.config_codex.dfh_relocated_harness_code_dirs', []), ('Df.Harness.lib.config_codex.dfh_var_value', str(prim)), ('Df.Harness.Config.ProjectionPublisher.dfh_has_linked_ancestor', False), ('Df.Harness.Config.NativeProfile.Applier.dfh_has_linked_ancestor', False), ('Df.Harness.lib.native_ag_plan.dfh_has_linked_ancestor', False), ('Df.Harness.lib.native_ag_plan.dfh_legacy_project_projection_paths', []), ('Df.Harness.lib.native_opencode_plan.dfh_has_linked_ancestor', False), ('Df.Harness.lib.native_ag_plan.dfh_relocated_primaries', ()), ('Df.Harness.lib.native_opencode_plan.dfh_relocated_primaries', ()), ('Df.Harness.lib.native_codex_roles.dfh_relocated_primaries', ()), ('Df.Harness.lib.config_blocks.dfh_data_dir_for', dd), ('Df.Harness.Config.ProjectionPublisher.dfh_data_dir_for', dd), ('Df.Harness.lib.native_codex_plan.dfh_data_dir_for', dd), ('Df.Harness.lib.native_links.dfh_data_dir_for', dd), ('Df.Harness.Config.NativeProfile.Applier.dfh_data_dir_for', dd))
		with ExitStack() as st:
			for tgt, val in specs:
				st.enter_context(patch(tgt, return_value=val))
			for tgt, fn in (('Df.Harness.Config.ProjectionPublisher.dfh_locked', lambda _p: nullcontext()), ('Df.Harness.lib.native_codex_plan.dfh_locked', lambda _p: nullcontext()), ('Df.Harness.Config.ProjectionPublisher.dfh_replace_bytes', cls._fast_write), ('Df.Harness.Config.WorkspaceManifestSyncer.dfh_replace_bytes', cls._fast_write), ('Df.Harness.Config.NativeProfile.Applier.dfh_replace_bytes', cls._fast_write)):
				st.enter_context(patch(tgt, fn))
			st.enter_context(patch('Df.Harness.lib.native_ag_plan.CacheStore')).return_value.run.return_value = prim
			if seed_first:
				st.enter_context(patch('Df.Harness.lib.native_codex_plan.dfh_build_shared_native', return_value={'issues': [], 'removed': [], 'valid': True, 'written': []}))
				st.enter_context(patch('Df.Harness.lib.native_ag_plan.dfh_shared_native_outputs', return_value={}))
				NativeBuilder(proj, prim, check=False, settings_fn=lambda _p=None: rt).run()
			return NativeBuilder(proj, prim, check=check, settings_fn=lambda _p=None: rt).run()
	# 2026-12-27 "Align cross-platform model_decision and app rule projections": https://github.com/dmitry-ai/harness/issues/1023
	# 2026-12-28
	# "Hermetize tests/41–60/58.py with per-test fixtures":
	# https://github.com/dmitry-ai/harness/issues/1161
	# @used-by tests/41–60/58.py
	@classmethod
	def _seed_fixture(cls, base: Path) -> tuple[Path, Path, Path]:
		_, prim, proj = cls._seed_rules(base, with_local=True, include_fe=False)
		for d in (prim / 'platforms', prim / 'skills', proj / '\ua616/data'):
			d.mkdir(parents=True, exist_ok=True)
		(prim / 'apps/magento/app.json').write_text(json.dumps({'aspects': [], 'entrypoints': {}, 'id': 'magento', 'rules_dir': 'rules', 'schema_version': 1, 'skills_dir': 'skills'}), encoding='utf-8')
		(proj / '\ua616/project.json').write_text(json.dumps({'apps': ['magento']}), encoding='utf-8')
		(prim / 'platforms/codex.md').write_text('# Codex\n', encoding='utf-8', newline='\n')
		(prim / 'platforms/opencode.md').write_text('# OpenCode\n', encoding='utf-8', newline='\n')
		roles = {'BUILDER': {'agent': 'code-worker'}}
		rt = {'platforms': {'codex': {'roles': roles, 'subagents': {'selection': 'parent'}}, 'opencode': {'roles': roles, 'subagents': {'selection': 'parent'}}}, 'version': 2, 'workspace_root': str(proj)}
		(prim / 'runtime.json').write_text(json.dumps(rt), encoding='utf-8')
		return (base, prim, proj)
	# 2026-12-28
	# "Project Codex-free OpenCode workspace AGENTS.md adapter in NativeBuilder":
	# https://github.com/dmitry-ai/harness/issues/1157
	# @used-by tests/41–60/58.py
	@classmethod
	def _seed_opencode_only(cls, base: Path) -> tuple[Path, Path, Path]:
		_, prim, proj = cls._seed_rules(base, with_local=True, include_fe=False)
		empty = base / 'empty'
		for d in (prim / 'platforms', prim / 'skills', proj / '\ua616/data', empty / '\ua616/data'):
			d.mkdir(parents=True, exist_ok=True)
		(prim / 'apps/magento/app.json').write_text(json.dumps({'aspects': [], 'entrypoints': {}, 'id': 'magento', 'rules_dir': 'rules', 'schema_version': 1, 'skills_dir': 'skills'}), encoding='utf-8')
		(prim / 'platforms/opencode.md').write_text('# OpenCode\n', encoding='utf-8', newline='\n')
		(prim / 'runtime.json').write_text('{}\n', encoding='utf-8')
		(proj / '\ua616/project.json').write_text(json.dumps({'apps': ['magento']}), encoding='utf-8')
		return (prim, proj, empty)
	# 2026-12-28
	# "Hermetize tests/41–60/58.py with per-test fixtures":
	# https://github.com/dmitry-ai/harness/issues/1161
	# @used-by :meth:`T58._seed_fixture()`
	# @used-by :meth:`T58._seed_opencode_only()`
	# @used-by :meth:`T58.t1()`
	# @used-by :meth:`T58.t2()`
	# @used-by :meth:`T58.t3()`
	# @used-by :meth:`T58.t6()`
	# @used-by :meth:`T58.t9()`
	@staticmethod
	def _seed_rules(base: Path, *, with_local: bool=False, include_fe: bool=True) -> tuple[Path, Path, Path]:
		prim, proj = (base / 'prim', base / 'proj')
		(prim / 'rules').mkdir(parents=True, exist_ok=True)
		(prim / 'rules/00-scope.md').write_text('---\ntrigger: always_on\ndescription: "Scope"\n---\n# Scope\n', encoding='utf-8', newline='\n')
		(prim / 'rules/11-code-formatting.md').write_text('---\ntrigger: model_decision\ndescription: "Code style"\n---\n# Code\n', encoding='utf-8', newline='\n')
		if with_local:
			(prim / 'apps/magento/rules').mkdir(parents=True, exist_ok=True)
			(proj / '.agents/rules').mkdir(parents=True, exist_ok=True)
			(prim / 'apps/magento/rules/20-magento-boundaries.md').write_text('---\ntrigger: model_decision\ndescription: "Magento bounds"\n---\n# Magento\n', encoding='utf-8', newline='\n')
			(proj / '.agents/rules/90-project.md').write_text('---\ntrigger: always_on\ndescription: "Local map"\n---\n# Local\n', encoding='utf-8', newline='\n')
			if include_fe:
				(proj / '.agents/rules/91-frontend.md').write_text('---\ntrigger: model_decision\ndescription: "Frontend rules"\n---\n# FE\n', encoding='utf-8', newline='\n')
		return (base, prim, proj)
	# 2026-12-30
	# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
	# https://github.com/dmitry-ai/harness/issues/1327
	# @used-by :meth:`T58.t1()`
	# @used-by :meth:`T58.t2()`
	# @used-by :meth:`T58.t3()`
	# @used-by :meth:`T58.t6()`
	# @used-by :meth:`T58.t9()`
	# @used-by tests/41–60/58.py
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		root.mkdir(parents=True, exist_ok=True)
		return root
# 2026-12-30
# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
# https://github.com/dmitry-ai/harness/issues/1327
T58._SEEDS = {'t4': T58._seed_fixture(T58._tmp_root('t4')), 't5': T58._seed_fixture(T58._tmp_root('t5')), 't7': T58._seed_opencode_only(T58._tmp_root('t7')), 't8': T58._seed_opencode_only(T58._tmp_root('t8'))}