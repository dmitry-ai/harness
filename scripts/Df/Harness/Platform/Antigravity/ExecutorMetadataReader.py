# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
# 2026-12-21 "Support dual-model Orchestrator in ag_wire and move model tiers to runtime.json": https://github.com/dmitry-ai/harness/issues/807
from Df.Harness.lib.ag_inputs import dfh_antigravity_model_tiers, dfh_antigravity_paths, dfh_fail_closed_tier_roles
from Df.Harness.lib.ag_metadata import dfh_apply_requested_config, dfh_model_metadata, dfh_native_invocation, dfh_observed_matches_executor
from Df.Harness.lib.ag_wire import dfh_configuration
from Df.Harness.lib.trace_review import dfh_finalize_executor_checks
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
class ExecutorMetadataReader:
	# @used-by :func:`agent_tools.platforms.antigravity.native_executor_metadata()`
	# @used-by :meth:`Df.Harness.Platform.Antigravity.ReviewProver.ReviewProver.__build_extra_fields()`
	# @used-by :meth:`test_ag_orchestrator_executor_metadata.AgOrchestratorExecutorMetadataTests.test_05_orchestrator_multimodel_history_verifies_cleanly_and_catches_rogue_step()`
	# @used-by :meth:`test_ag_orchestrator_executor_metadata.AgOrchestratorExecutorMetadataTests.test_06_fail_closed_tier_roles_reject_tiers_while_browser_flash_remains_allowed()`
	# @used-by :meth:`test_ag_orchestrator_executor_metadata.AgOrchestratorExecutorMetadataTests.test_07_review_prover_orchestrator_inherit_dotted_gemini_versions_and_rogue_step_without_executor_meta()`
	def __init__(self, root, conversation_id: str, *, role: str='primary', parent_id: str | None=None, backend=None, instance=None, _ops: dict[str, Any] | None=None) -> None:
		self.__root = root
		self.__conversation_id = conversation_id
		self.__role = role
		self.__parent_id = parent_id
		self.__backend = backend
		self.__instance = instance
		self.__ops = _ops or {}
	# 2026-12-21 "Support dual-model Orchestrator in ag_wire and move model tiers to runtime.json": https://github.com/dmitry-ai/harness/issues/807
	# @used-by :meth:`ExecutorMetadataReader.run()`
	def __has_mismatch(self, requested: dict, observed: dict, generations: list[str]) -> bool:
		inh_exec = 'inherit' == requested.get('selection') and bool(requested.get('executor_model') and observed.get('executor_model') and requested['executor_model'] != observed['executor_model'])
		inh_gen = 'inherit' == requested.get('selection') and bool(requested.get('executor_model') and (generations or observed.get('model')) and (not dfh_observed_matches_executor(observed, requested.get('executor_model'), generations=generations)))
		obs_bad = bool(observed['configuration'] and (generations or observed['model']) and (not dfh_observed_matches_executor(observed, dfh_configuration(observed['configuration'])['model'], generations=generations)))
		return bool(requested.get('tier_fail_closed')) or inh_exec or inh_gen or obs_bad
	# 2026-12-21 "Support dual-model Orchestrator in ag_wire and move model tiers to runtime.json": https://github.com/dmitry-ai/harness/issues/807
	# @used-by :meth:`ExecutorMetadataReader.run()`
	def __resolve_child_requested(self, backend: Path, paths: dict, observed: dict, requested: dict, generations: list[str]) -> None:
		if not self.__parent_id or self.__parent_id == self.__conversation_id:
			raise ValueError('Exact parent required for AA/AF metadata')
		settings_fn = self.__ops.get('settings')
		invocation, source = dfh_native_invocation(backend, self.__parent_id, self.__conversation_id, self.__role, paths=paths, platform_settings_fn=self.__ops.get('platform_settings'), settings_fn=settings_fn)
		raw_model = invocation.get('Model')
		selection = raw_model.strip() if isinstance(raw_model, str) and raw_model.strip() else 'inherit'
		sel_low = selection.lower()
		if 'inherit' == sel_low:
			self.__resolve_inherit(backend, paths, observed, requested, source, generations)
		elif sel_low in dfh_antigravity_model_tiers(settings_fn=settings_fn):
			if self.__role.upper() in dfh_fail_closed_tier_roles(settings_fn=settings_fn):
				requested.update(model=sel_low, tier=sel_low, tier_fail_closed=True, selection='explicit-parent-invocation', source=source)
			else:
				requested.update(tier=sel_low, selection='explicit-parent-invocation', source=source)
		else:
			dfh_apply_requested_config(requested, observed, selection, 'explicit-parent-invocation', source, generations=generations)
	# 2026-12-21 "Support dual-model Orchestrator in ag_wire and move model tiers to runtime.json": https://github.com/dmitry-ai/harness/issues/807
	# @used-by :meth:`ExecutorMetadataReader.__resolve_child_requested()`
	def __resolve_inherit(self, backend: Path, paths: dict, observed: dict, requested: dict, source: dict, generations: list[str]) -> None:
		parent_obs, parent_hist, _ = dfh_model_metadata(backend, self.__parent_id, paths=paths)
		single_cfg = 1 == len({item['value'] for item in parent_hist['configurations']})
		if parent_obs.get('dual_model') and single_cfg:
			dfh_apply_requested_config(requested, observed, parent_obs['configuration'], 'inherit', source, generations=generations)
		else:
			if 1 == len({item['value'] for item in parent_hist['generations']}):
				requested['model'], requested['generation_model'] = (parent_obs['model'], parent_obs['generation_model'])
			if single_cfg:
				requested['effort'], requested['executor_model'] = (parent_obs['effort'], parent_obs['executor_model'])
			requested.update(selection='inherit', source=source)
	# 2026-12-21 "Support dual-model Orchestrator in ag_wire and move model tiers to runtime.json": https://github.com/dmitry-ai/harness/issues/807
	# @used-by :func:`agent_tools.platforms.antigravity.native_executor_metadata()`
	# @used-by :meth:`Df.Harness.Platform.Antigravity.ReviewProver.ReviewProver.__build_extra_fields()`
	# @used-by :meth:`test_ag_orchestrator_executor_metadata.AgOrchestratorExecutorMetadataTests.test_05_orchestrator_multimodel_history_verifies_cleanly_and_catches_rogue_step()`
	# @used-by :meth:`test_ag_orchestrator_executor_metadata.AgOrchestratorExecutorMetadataTests.test_06_fail_closed_tier_roles_reject_tiers_while_browser_flash_remains_allowed()`
	# @used-by :meth:`test_ag_orchestrator_executor_metadata.AgOrchestratorExecutorMetadataTests.test_07_review_prover_orchestrator_inherit_dotted_gemini_versions_and_rogue_step_without_executor_meta()`
	def run(self) -> dict[str, Any]:
		# 2026-12-23 "Remove POLICY subagent role from pre-tool gates and provenance provers": https://github.com/dmitry-ai/harness/issues/856
		if self.__role not in ('primary', 'AA', 'AF', 'ARCH', 'STRATEGIST', 'browser'):
			raise ValueError('Unknown executor role')
		paths = dfh_antigravity_paths(backend=self.__backend, instance=self.__instance, conversation_id=self.__conversation_id, settings_fn=self.__ops.get('settings'))
		backend = Path(paths['backend_dir'])
		observed, history, sources = dfh_model_metadata(backend, self.__conversation_id, paths=paths)
		gens = [item['value'] for item in history['generations']]
		requested: dict[str, Any] = {'model': None, 'generation_model': None, 'executor_model': None, 'effort': None, 'selection': 'unavailable', 'source': None}
		if 'primary' == self.__role and observed['configuration']:
			dfh_apply_requested_config(requested, observed, observed['configuration'], 'native-executor-configuration', next((item for item in reversed(sources) if 'executor_metadata' == item.get('table')), None), generations=gens)
		elif 'primary' != self.__role:
			self.__resolve_child_requested(backend, paths, observed, requested, gens)
		return dfh_finalize_executor_checks('antigravity-ui', self.__role, self.__conversation_id, self.__parent_id, requested, observed, history, sources, 'Native generation model and executor configuration fields; exact API execution internals and missing modes are not inferred from runtime', force_model_mismatch=self.__has_mismatch(requested, observed, gens))
