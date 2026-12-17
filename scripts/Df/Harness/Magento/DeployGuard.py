# 2026-12-17 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Add serialized Magento build and deploy CLI orchestrator":
# https://github.com/dmitry-ai/harness/issues/781
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Arch.ReadOnlyTurnSpecification import ReadOnlyTurnSpecification
from Df.Harness.Magento.DeployConfig import DeployConfig
from Df.Harness.Magento.DeployStateStore import DeployStateStore
from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES
from Df.Harness.lib.path_resolve import dfh_project_paths
import json
import os
class DeployGuard:
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.__init__()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_04_guard_enforces_readonly_turn_local_verify_local_lease_and_git_vendor_safety()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_10_remediation_f2_f3_f4_f5_holds_heartbeat_ambiguous_turns_and_toctou()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_12_r2_f1_guard_fail_closed_duplicate_cid_unmatched_cid_and_codex_unavailable()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_14_r3_f1_codex_live_rollout_scan_allows_writes_and_blocks_readonly()`
	def __init__(self, config: DeployConfig, store: DeployStateStore) -> None:
		self.__cfg = config
		self.__store = store
	# @used-by :meth:`DeployGuard.__turn_has_code_writes()`
	def __codex_rollout_has_edit(self, tdata: Mapping[str, Any], cid: str, env: Mapping[str, str]) -> bool:
		eff_cid = str(cid or tdata.get('conversation_id') or env.get('CODEX_THREAD_ID') or '').strip()
		live = self.__read_codex_live_turn(self.__cfg.project_root, eff_cid, env) if eff_cid else None
		tkey = str(tdata.get('key') or '').strip() or None
		return None is not live and ReadOnlyTurnSpecification.has_tracked_code_edit(self.__cfg.project_root, live, tdata, turn_key=tkey)
	# @used-by :meth:`DeployGuard.__readonly_turn_error()`
	def __open_turn_files(self) -> list[tuple[Path, str, str]]:
		try:
			tdir = dfh_project_paths(self.__cfg.project_root, exact_root=True).turns_dir
		except (OSError, ValueError):
			tdir = None
		out: list[tuple[Path, str, str]] = []
		if None is not tdir and tdir.is_dir():
			for tf in sorted(tdir.glob('*.json')):
				entry = self.__read_open_turn_entry(tf)
				if None is not entry:
					out.append(entry)
		return out
	# @used-by :meth:`DeployGuard.__codex_rollout_has_edit()`
	@staticmethod
	def __read_codex_live_turn(root: Path, cid: str, env: Mapping[str, str]) -> dict[str, Any] | None:
		from Df.Harness.Platform.Codex.TurnScanner import TurnScanner
		r: dict[str, Any] | None = None
		try:
			scanned = TurnScanner(root, cid, backend=env.get('CODEX_HOME') or None).scan()
			turns = scanned.get('turns') if isinstance(scanned, Mapping) else None
			if isinstance(turns, list) and turns and isinstance(turns[-1], Mapping):
				r = dict(turns[-1])
		except Exception:
			r = None
		return r
	# @used-by :meth:`DeployGuard.__read_open_turn_entry()`
	# @used-by :meth:`DeployGuard.__readonly_turn_error()`
	@staticmethod
	def __read_json_dict(path: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if path.is_file():
			try:
				loaded = json.loads(path.read_text(encoding='utf-8'))
				r = loaded if isinstance(loaded, dict) else None
			except (OSError, ValueError):
				r = None
		return r
	# @used-by :meth:`DeployGuard.__open_turn_files()`
	@classmethod
	def __read_open_turn_entry(cls, tf: Path) -> tuple[Path, str, str] | None:
		r: tuple[Path, str, str] | None = None
		if not tf.name.endswith(AUX_TURN_SUFFIXES):
			data = cls.__read_json_dict(tf)
			if None is not data and 'open' == data.get('status'):
				r = (tf, str(data.get('platform') or '').strip().lower(), str(data.get('conversation_id') or '').strip())
		return r
	# @used-by :meth:`DeployGuard.check_remote()`
	def __readonly_turn_error(self, conversation_id: str | None, env: Mapping[str, str]) -> str | None:
		open_files = self.__open_turn_files()
		if not open_files:
			r: str | None = None
		else:
			targets, eff_cid = self.__resolve_open_turns(open_files, conversation_id, env)
			if 1 != len(targets):
				r = f'READ_ONLY_TURN_AMBIGUOUS: expected 1 active turn in target project, matched {len(targets)} of {len(open_files)} open turn(s); pass the active --conversation or close stale open turns'
			else:
				tdata = self.__read_json_dict(targets[0])
				if None is tdata:
					r = 'READ_ONLY_TURN_AMBIGUOUS: matched open turn file is unreadable'
				elif not self.__turn_has_code_writes(tdata, str(tdata.get('key') or targets[0].stem).strip(), eff_cid, env):
					r = 'READ_ONLY_TURN: remote deploy is forbidden during a read-only analytical turn with zero verified code writes'
				else:
					r = None
		return r
	# @used-by :meth:`DeployGuard.__readonly_turn_error()`
	@staticmethod
	def __resolve_open_turns(open_files: list[tuple[Path, str, str]], conversation_id: str | None, env: Mapping[str, str]) -> tuple[list[Path], str]:
		from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
		from Df.Harness.Meta.Builders import Builders
		plat, env_cid, _ = Builders.detect_env_platform(env)
		raw_cid = DeployStateStore.active_conversation_id(conversation_id, env) or env_cid
		cid = TurnScopeResolver.resolve_primary_cid(plat or '', raw_cid, env=env) if raw_cid else ''
		eff_cid = cid or raw_cid
		targets, _, _ = TurnScopeResolver(open_files, plat or '', eff_cid, env=env).select()
		return (targets, eff_cid)
	# @used-by :meth:`DeployGuard.__readonly_turn_error()`
	def __turn_has_code_writes(self, tdata: Mapping[str, Any], tkey: str, cid: str, env: Mapping[str, str]) -> bool:
		if ReadOnlyTurnSpecification.has_tracked_code_edit(self.__cfg.project_root, None, tdata, turn_key=tkey):
			r = True
		else:
			plat = str(tdata.get('platform') or '').strip().lower()
			is_codex = 'codex' == plat or ((not plat) and bool(str(env.get('CODEX_THREAD_ID') or '').strip()))
			r = self.__codex_rollout_has_edit(tdata, cid, env) if is_codex else False
		return r
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.deploy()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_04_guard_enforces_readonly_turn_local_verify_local_lease_and_git_vendor_safety()`
	def check_local(self, *, composer_mode: str, modules: Sequence[tuple[str, str]], allow_replace_git_vendor: bool=False, hold_lease: bool=False, conversation_id: str | None=None, owner: str | None=None, env: Mapping[str, str] | None=None) -> dict[str, Any]:
		errors: list[str] = []
		if not self.__cfg.magento_root.is_dir():
			errors.append(f'MISSING_MAGENTO_ROOT: local Magento root does not exist: {self.__cfg.magento_root.as_posix()}')
		if hold_lease and (not (str(owner or '').strip() or DeployStateStore.active_conversation_id(conversation_id, env))):
			errors.append('HOLD_LEASE_IDENTITY_REQUIRED: --hold-lease requires an active conversation (--conversation) or explicit --owner so the held lease can be released cleanly')
		if 'reinstall' == composer_mode and (not allow_replace_git_vendor):
			for pkg, _ in modules:
				if (self.__cfg.magento_root / 'vendor' / pkg / '.git').exists():
					errors.append(f'LOCAL_GIT_VENDOR_PROTECTED: vendor/{pkg} is a live Git repository; pass --allow-replace-git-vendor only if you intentionally want composer remove to delete it')
		return {'valid': not errors, 'errors': errors}
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.__run_remote_locked()`
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.deploy()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_04_guard_enforces_readonly_turn_local_verify_local_lease_and_git_vendor_safety()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_10_remediation_f2_f3_f4_f5_holds_heartbeat_ambiguous_turns_and_toctou()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_12_r2_f1_guard_fail_closed_duplicate_cid_unmatched_cid_and_codex_unavailable()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_14_r3_f1_codex_live_rollout_scan_allows_writes_and_blocks_readonly()`
	def check_remote(self, *, conversation_id: str | None=None, env: Mapping[str, str] | None=None, module_filters: Sequence[str]=()) -> dict[str, Any]:
		eff_env = dict(os.environ) if None is env else dict(env)
		errors: list[str] = []
		if (not self.__cfg.remote_target) or (not self.__cfg.remote_dir):
			errors.append('MISSING_REMOTE_CONFIG: remote ssh_target and remote dir are required (configure \ua616/magento-deploy.json or pass --ssh-target and --remote-dir)')
		ro_err = self.__readonly_turn_error(conversation_id, eff_env)
		if None is not ro_err:
			errors.append(ro_err)
		loc_status = self.__store.lease_status('local')
		if not loc_status['free']:
			holder = (loc_status.get('holder') or {}).get('owner', 'unknown')
			errors.append(f'LOCAL_LEASE_BUSY: local Magento environment lease is still held by {holder}; finish localhost build and verification before starting remote deploy')
		git_state = self.__store.inspect_git_state(module_filters=module_filters)
		if not git_state['clean']:
			errors.append(f"DIRTY_WORKING_TREE: uncommitted changes exist in {', '.join(git_state['dirty_repos'])}; commit and verify localhost before remote deploy")
		matched, reason = self.__store.match_local_verify(git_state)
		if not matched:
			errors.append(f'MISSING_LOCAL_VERIFY: localhost verification receipt required for current commit ({reason}); run magento-deploy --env local --verify or magento-verify-local first')
		return {'valid': not errors, 'errors': errors, 'git_state': git_state, 'local_lease': loc_status, 'local_verify_matched': matched}
