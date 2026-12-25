# 2026-12-17 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Add serialized Magento build and deploy CLI orchestrator":
# https://github.com/dmitry-ai/harness/issues/781
from __future__ import annotations
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Core.lib.git import df_git_root
from Df.Core.lib.state import df_is_windows
from Df.Harness.Git.AgentContextDetector import AGENT_PROCESS_NAMES
from Df.Harness.Git.LandingLease import DEFAULT_POLL_SECONDS, DEFAULT_TTL_SECONDS, LandingLease
from Df.Harness.Git.MagentoComposerLocator import MagentoComposerLocator
from Df.Harness.Magento.DeployConfig import DeployConfig
from agent_tools.storage import locked, replace_bytes
import hashlib
import json
import os
import subprocess
_AGENT_NAME_SET = frozenset((n.lower() for n in AGENT_PROCESS_NAMES))
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
class DeployStateStore:
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.__init__()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_02_dual_fifo_leases_isolate_local_remote_prevent_self_race_and_support_hold_release()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_03_git_state_fingerprint_and_local_verify_receipt_roundtrip()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_04_guard_enforces_readonly_turn_local_verify_local_lease_and_git_vendor_safety()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_09_remediation_f1_f6_f7_quoting_setup_upgrade_and_nested_git_root()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_10_remediation_f2_f3_f4_f5_holds_heartbeat_ambiguous_turns_and_toctou()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_11_force_release_with_active_conversation_and_no_hold()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_12_r2_f1_guard_fail_closed_duplicate_cid_unmatched_cid_and_codex_unavailable()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_13_r2_f2_f3_f4_remote_self_hold_verify_release_errors_and_keyed_stale_holds()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_14_r3_f1_codex_live_rollout_scan_allows_writes_and_blocks_readonly()`
	def __init__(self, config: DeployConfig) -> None:
		self.__cfg = config
	# @used-by :meth:`DeployStateStore.release_lease()`
	def __clear_hold_file(self, env_name: str, *, expected_owner: str | None, clear_all: bool) -> None:
		hfile = self.__hold_file(env_name)
		if hfile.is_file():
			with locked(hfile.with_suffix('.lock')):
				hold = self.__read_json(hfile)
				if None is not hold and (clear_all or None is expected_owner or str(hold.get('owner') or '') == expected_owner):
					hfile.unlink(missing_ok=True)
	# @used-by :meth:`DeployStateStore.__inspect_repo()`
	@staticmethod
	def __git_read(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
		env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0', 'GIT_TERMINAL_PROMPT': '0'}
		return subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', env=env, check=False, timeout=20, creationflags=_NO_WINDOW)
	# @used-by :meth:`DeployStateStore.__clear_hold_file()`
	# @used-by :meth:`DeployStateStore.is_same_conversation_hold()`
	# @used-by :meth:`DeployStateStore.record_hold()`
	# @used-by :meth:`DeployStateStore.release_hold()`
	def __hold_file(self, env_name: str) -> Path:
		if 'local' == env_name:
			r = self.__cfg.leases_dir / 'local-active-hold.json'
		elif 'remote' == env_name:
			r = self.__cfg.leases_dir / f'remote-{self.__remote_target_digest()}-active-hold.json'
		else:
			raise ValueError(f'Unknown Magento deploy environment: {env_name!r}')
		return r
	# @used-by :meth:`DeployStateStore.inspect_git_state()`
	@classmethod
	def __inspect_repo(cls, repo: Path) -> tuple[str, bool]:
		git_root = df_git_root(repo) if repo.exists() else None
		if None is git_root:
			r = ('', True)
		else:
			head_p = cls.__git_read(git_root, 'rev-parse', 'HEAD')
			head = head_p.stdout.strip() if 0 == head_p.returncode else ''
			st_p = cls.__git_read(git_root, '-c', 'core.quotePath=false', 'status', '--porcelain')
			dirty = [ln[3:].strip() for ln in st_p.stdout.splitlines() if 3 <= len(ln) and not ln[3:].strip().startswith(('\ua616/', '\ua66e/', '\ua616', '\ua66e'))] if 0 == st_p.returncode else ['git-error']
			r = (head, 0 == st_p.returncode and (not dirty))
		return r
	# @used-by :meth:`DeployStateStore.acquire_lease()`
	# @used-by :meth:`DeployStateStore.lease_status()`
	# @used-by :meth:`DeployStateStore.release_hold()`
	# @used-by :meth:`DeployStateStore.release_lease()`
	def __lease_for(self, env_name: str, owner: str | None=None) -> LandingLease:
		if 'local' == env_name:
			r = LandingLease(self.__cfg.magento_root, owner, leases_dir=self.__cfg.leases_dir / 'local')
		elif 'remote' == env_name:
			r = LandingLease(self.__cfg.leases_dir / 'remote-targets' / self.__remote_target_digest(), owner, leases_dir=self.__cfg.leases_dir / 'remote')
		else:
			raise ValueError(f'Unknown Magento deploy environment: {env_name!r}')
		return r
	# @used-by :meth:`DeployStateStore.release_hold()`
	def __live_hold(self, env_name: str, hfile: Path) -> dict[str, Any] | None:
		hold = self.__read_json(hfile)
		r: dict[str, Any] | None = None
		if None is not hold:
			holder = self.lease_status(env_name).get('holder')
			if isinstance(holder, Mapping) and str(hold.get('owner') or '') == str(holder.get('owner') or ''):
				r = hold
			else:
				hfile.unlink(missing_ok=True)
		return r
	# @used-by :meth:`DeployStateStore.__clear_hold_file()`
	# @used-by :meth:`DeployStateStore.__live_hold()`
	# @used-by :meth:`DeployStateStore.is_same_conversation_hold()`
	# @used-by :meth:`DeployStateStore.load_local_verify_receipt()`
	@staticmethod
	def __read_json(path: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if path.is_file():
			try:
				loaded = json.loads(path.read_text(encoding='utf-8'))
				r = loaded if isinstance(loaded, dict) else None
			except (OSError, ValueError):
				r = None
		return r
	# @used-by :meth:`DeployStateStore.__win32_ancestor_agent_pid()`
	@staticmethod
	def __read_win32_table() -> dict[int, tuple[int, str]]:
		from ctypes import wintypes
		import ctypes
		entry_cls = type('_PROCESSENTRY32W', (ctypes.Structure,), {'_fields_': [('dwSize', wintypes.DWORD), ('cntUsage', wintypes.DWORD), ('th32ProcessID', wintypes.DWORD), ('th32DefaultHeapID', ctypes.c_size_t), ('th32ModuleID', wintypes.DWORD), ('cntThreads', wintypes.DWORD), ('th32ParentProcessID', wintypes.DWORD), ('pcPriClassBase', wintypes.LONG), ('dwFlags', wintypes.DWORD), ('szExeFile', ctypes.c_wchar * wintypes.MAX_PATH)]})
		kernel32, table = (ctypes.windll.kernel32, {})
		snap = kernel32.CreateToolhelp32Snapshot(2, 0)
		if None is not snap and snap != wintypes.HANDLE(-1).value:
			try:
				entry = entry_cls(dwSize=ctypes.sizeof(entry_cls))
				if kernel32.Process32FirstW(snap, ctypes.byref(entry)):
					while True:
						table[int(entry.th32ProcessID)] = (int(entry.th32ParentProcessID), str(entry.szExeFile).lower())
						if not kernel32.Process32NextW(snap, ctypes.byref(entry)):
							break
			finally:
				kernel32.CloseHandle(snap)
		return table
	# @used-by :meth:`DeployStateStore.__hold_file()`
	# @used-by :meth:`DeployStateStore.__lease_for()`
	def __remote_target_digest(self) -> str:
		r_key = f'{self.__cfg.remote_target.lower()}|{self.__cfg.remote_dir}' if self.__cfg.remote_target or self.__cfg.remote_dir else (self.__cfg.server_root.as_posix().lower() if None is not self.__cfg.server_root else self.__cfg.project_root.as_posix().lower())
		return hashlib.sha256(r_key.encode('utf-8')).hexdigest()[:16]
	# @used-by :meth:`DeployStateStore.resolve_hold_pid()`
	@classmethod
	def __win32_ancestor_agent_pid(cls) -> int | None:
		table = cls.__read_win32_table()
		curr, visited, r = (os.getpid(), set(), None)
		while curr and curr not in visited and curr in table:
			visited.add(curr)
			ppid, name = table[curr]
			if name in _AGENT_NAME_SET:
				r = curr
				break
			curr = ppid
		return r
	# @used-by :meth:`DeployStateStore.record_hold()`
	# @used-by :meth:`DeployStateStore.save_local_verify_receipt()`
	# @used-by :meth:`DeployStateStore.save_remote_deploy_receipt()`
	@staticmethod
	def __write_json(path: Path, payload: Mapping[str, Any]) -> None:
		path.parent.mkdir(parents=True, exist_ok=True)
		with locked(path.with_suffix('.lock')):
			replace_bytes(path, (json.dumps(payload, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.__execute_local_steps()`
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.__lease_acquire()`
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.__run_local_locked()`
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.__run_remote_locked()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_02_dual_fifo_leases_isolate_local_remote_prevent_self_race_and_support_hold_release()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_04_guard_enforces_readonly_turn_local_verify_local_lease_and_git_vendor_safety()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_10_remediation_f2_f3_f4_f5_holds_heartbeat_ambiguous_turns_and_toctou()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_11_force_release_with_active_conversation_and_no_hold()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_13_r2_f2_f3_f4_remote_self_hold_verify_release_errors_and_keyed_stale_holds()`
	def acquire_lease(self, env_name: str, *, owner: str | None=None, wait: bool=True, timeout: float=600.0, ttl: float=DEFAULT_TTL_SECONDS, poll_interval: float=DEFAULT_POLL_SECONDS, pid: int | None=None) -> dict[str, Any]:
		lease = self.__lease_for(env_name, owner)
		res = lease.acquire(wait=wait, timeout=timeout, ttl=ttl, poll_interval=poll_interval, pid=pid)
		if (not wait) and (not res['acquired']):
			lease.release()
		return res
	# @used-by :meth:`DeployStateStore.execution_owner()`
	# @used-by :meth:`Df.Harness.Magento.DeployGuard.DeployGuard.__resolve_open_turns()`
	# @used-by :meth:`Df.Harness.Magento.DeployGuard.DeployGuard.check_local()`
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.deploy()`
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.lease_action()`
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.verify_local()`
	@staticmethod
	def active_conversation_id(conversation_id: str | None=None, env: Mapping[str, str] | None=None) -> str:
		eff = os.environ if None is env else env
		return str(conversation_id or eff.get('ANTIGRAVITY_CONVERSATION_ID') or eff.get('CODEX_THREAD_ID') or eff.get('OPENCODE_SESSION_ID') or '').strip()
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.__lease_acquire()`
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.deploy()`
	@classmethod
	def execution_owner(cls, conversation_id: str | None=None, *, explicit_owner: str | None=None, env: Mapping[str, str] | None=None) -> str:
		if explicit_owner and str(explicit_owner).strip():
			r = str(explicit_owner).strip()
		else:
			cid = cls.active_conversation_id(conversation_id, env)
			r = f'run-{cid[:12]}-{os.getpid()}' if cid else f'run-pid-{os.getpid()}'
		return r
	# @used-by :meth:`Df.Harness.Magento.DeployGuard.DeployGuard.check_remote()`
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.status()`
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.verify_local()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_03_git_state_fingerprint_and_local_verify_receipt_roundtrip()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_04_guard_enforces_readonly_turn_local_verify_local_lease_and_git_vendor_safety()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_09_remediation_f1_f6_f7_quoting_setup_upgrade_and_nested_git_root()`
	def inspect_git_state(self, *, module_filters: Sequence[str]=()) -> dict[str, Any]:
		m_head, m_clean = self.__inspect_repo(self.__cfg.magento_root)
		dirty: list[str] = [] if m_clean else [self.__cfg.magento_root.as_posix()]
		mods = sorted({*MagentoComposerLocator.discover(self.__cfg.project_root, module_filters=module_filters), *MagentoComposerLocator.discover(self.__cfg.magento_root, module_filters=module_filters)}, key=lambda p: p.as_posix().lower())
		mod_heads: dict[str, str] = {}
		for mod in mods:
			manifest = MagentoComposerLocator.read_manifest(mod) or {}
			key = str(manifest.get('name') or mod.name).strip().lower()
			head, clean = self.__inspect_repo(mod)
			mod_heads[key] = head
			if not clean:
				dirty.append(mod.as_posix())
		fp_raw = json.dumps({'magento_head': m_head, 'module_heads': dict(sorted(mod_heads.items()))}, sort_keys=True, separators=(',', ':'))
		return {'clean': not dirty, 'dirty_repos': dirty, 'magento_head': m_head, 'module_heads': dict(sorted(mod_heads.items())), 'state_sha256': hashlib.sha256(fp_raw.encode('utf-8')).hexdigest()}
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.__lease_acquire()`
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.__run_local_locked()`
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.__run_remote_locked()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_13_r2_f2_f3_f4_remote_self_hold_verify_release_errors_and_keyed_stale_holds()`
	def is_same_conversation_hold(self, env_name: str, conversation_id: str) -> bool:
		norm = conversation_id.strip().lower()
		r = False
		if norm:
			hold = self.__read_json(self.__hold_file(env_name))
			st = self.lease_status(env_name)
			holder = st.get('holder') if isinstance(st.get('holder'), Mapping) else None
			r = None is not hold and None is not holder and norm == str(hold.get('conversation_id') or '').strip().lower() and str(hold.get('owner') or '') == str(holder.get('owner') or '')
		return r
	# @used-by :meth:`DeployStateStore.__live_hold()`
	# @used-by :meth:`DeployStateStore.is_same_conversation_hold()`
	# @used-by :meth:`Df.Harness.Magento.DeployGuard.DeployGuard.check_remote()`
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.__lease_release()`
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.deploy()`
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.status()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_02_dual_fifo_leases_isolate_local_remote_prevent_self_race_and_support_hold_release()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_10_remediation_f2_f3_f4_f5_holds_heartbeat_ambiguous_turns_and_toctou()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_11_force_release_with_active_conversation_and_no_hold()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_13_r2_f2_f3_f4_remote_self_hold_verify_release_errors_and_keyed_stale_holds()`
	def lease_status(self, env_name: str) -> dict[str, Any]:
		return self.__lease_for(env_name).status()
	# @used-by :meth:`DeployStateStore.match_local_verify()`
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.status()`
	def load_local_verify_receipt(self) -> dict[str, Any] | None:
		return self.__read_json(self.__cfg.receipts_dir / 'local-verify.json')
	# @used-by :meth:`Df.Harness.Magento.DeployGuard.DeployGuard.check_remote()`
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.status()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_03_git_state_fingerprint_and_local_verify_receipt_roundtrip()`
	def match_local_verify(self, git_state: Mapping[str, Any]) -> tuple[bool, str]:
		rec = self.load_local_verify_receipt()
		if None is rec:
			r = (False, 'no local-verify receipt found')
		elif True is not rec.get('valid'):
			r = (False, 'latest local-verify receipt is not valid')
		elif str(rec.get('state_sha256') or '') != str(git_state.get('state_sha256') or ''):
			r = (False, f"local-verify state_sha256 mismatch (verified={str(rec.get('state_sha256') or '')[:12]}, current={str(git_state.get('state_sha256') or '')[:12]})")
		elif rec.get('magento_head') != git_state.get('magento_head') or rec.get('module_heads') != git_state.get('module_heads'):
			r = (False, 'local-verify commit heads differ from current repository heads')
		else:
			r = (True, 'matched')
		return r
	# @used-by :meth:`DeployStateStore.record_local_hold()`
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.__lease_acquire()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_13_r2_f2_f3_f4_remote_self_hold_verify_release_errors_and_keyed_stale_holds()`
	def record_hold(self, env_name: str, conversation_id: str, owner: str) -> dict[str, Any]:
		doc = {'conversation_id': conversation_id.strip().lower(), 'env': env_name, 'owner': owner, 'recorded_at': datetime.now(timezone.utc).isoformat()}
		self.__write_json(self.__hold_file(env_name), doc)
		return doc
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.__finalize_local_run()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_02_dual_fifo_leases_isolate_local_remote_prevent_self_race_and_support_hold_release()`
	def record_local_hold(self, conversation_id: str, owner: str) -> dict[str, Any]:
		return self.record_hold('local', conversation_id, owner)
	# @used-by :meth:`DeployStateStore.release_local_hold()`
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.__lease_release()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_13_r2_f2_f3_f4_remote_self_hold_verify_release_errors_and_keyed_stale_holds()`
	def release_hold(self, env_name: str, conversation_id: str, *, force: bool=False) -> dict[str, Any]:
		hfile = self.__hold_file(env_name)
		hfile.parent.mkdir(parents=True, exist_ok=True)
		norm = conversation_id.strip().lower()
		with locked(hfile.with_suffix('.lock')):
			hold = self.__live_hold(env_name, hfile)
			if None is hold and (not force):
				r: dict[str, Any] = {'valid': True, 'released': False, 'reason': f'no active {env_name} hold recorded'}
			elif (not force) and None is not hold and norm != str(hold.get('conversation_id') or '').strip().lower():
				r = {'errors': [f'LEASE_OWNER_MISMATCH: {env_name} hold belongs to another conversation'], 'valid': False, 'released': False, 'reason': f'{env_name} hold belongs to another conversation'}
			else:
				h_owner = str(hold.get('owner') or '') if None is not hold else None
				rel = self.__lease_for(env_name, h_owner).release(force=force)
				hfile.unlink(missing_ok=True)
				r = {**rel, 'reason': 'released'}
		return r
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.__lease_release()`
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.__run_local_locked()`
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.__run_remote_locked()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_02_dual_fifo_leases_isolate_local_remote_prevent_self_race_and_support_hold_release()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_04_guard_enforces_readonly_turn_local_verify_local_lease_and_git_vendor_safety()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_10_remediation_f2_f3_f4_f5_holds_heartbeat_ambiguous_turns_and_toctou()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_13_r2_f2_f3_f4_remote_self_hold_verify_release_errors_and_keyed_stale_holds()`
	def release_lease(self, env_name: str, *, owner: str | None=None, force: bool=False) -> dict[str, Any]:
		rel = self.__lease_for(env_name, owner).release(force=force)
		if rel['released']:
			self.__clear_hold_file(env_name, expected_owner=owner, clear_all=force)
		return rel
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_02_dual_fifo_leases_isolate_local_remote_prevent_self_race_and_support_hold_release()`
	def release_local_hold(self, conversation_id: str, *, force: bool=False) -> dict[str, Any]:
		return self.release_hold('local', conversation_id, force=force)
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.__lease_acquire()`
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.__run_local_locked()`
	@classmethod
	def resolve_hold_pid(cls, explicit_pid: int | None=None) -> int:
		if None is not explicit_pid:
			r = int(explicit_pid)
		else:
			anc = cls.__win32_ancestor_agent_pid() if df_is_windows() else None
			r = anc if None is not anc else (os.getppid() or os.getpid())
		return r
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.verify_local()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_03_git_state_fingerprint_and_local_verify_receipt_roundtrip()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_04_guard_enforces_readonly_turn_local_verify_local_lease_and_git_vendor_safety()`
	def save_local_verify_receipt(self, git_state: Mapping[str, Any], *, local_url: str, checks: Sequence[Mapping[str, Any]], conversation_id: str | None=None, owner: str | None=None, evidence_paths: Sequence[str]=()) -> dict[str, Any]:
		valid = bool(git_state.get('clean')) and bool(checks) and all((bool(c.get('ok')) for c in checks))
		doc = {'checks': [dict(c) for c in checks], 'conversation_id': str(conversation_id or ''), 'evidence_paths': list(evidence_paths), 'local_url': local_url, 'magento_head': git_state.get('magento_head', ''), 'magento_root': self.__cfg.magento_root.as_posix(), 'module_heads': dict(git_state.get('module_heads') or {}), 'owner': str(owner or ''), 'project_root': self.__cfg.project_root.as_posix(), 'schema_version': 1, 'state_sha256': git_state.get('state_sha256', ''), 'valid': valid, 'verified_at': datetime.now(timezone.utc).isoformat()}
		self.__write_json(self.__cfg.receipts_dir / 'local-verify.json', doc)
		if valid and doc['state_sha256']:
			self.__write_json(self.__cfg.receipts_dir / f"local-verify-{doc['state_sha256'][:16]}.json", doc)
		return doc
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.__finish_remote_ssh()`
	def save_remote_deploy_receipt(self, git_state: Mapping[str, Any], *, mode: str, modules: Sequence[tuple[str, str]], composer_mode: str, exit_code: int, valid: bool, conversation_id: str | None=None, owner: str | None=None) -> dict[str, Any]:
		doc = {'composer_mode': composer_mode, 'conversation_id': str(conversation_id or ''), 'deployed_at': datetime.now(timezone.utc).isoformat(), 'exit_code': int(exit_code), 'magento_head': git_state.get('magento_head', ''), 'mode': mode, 'module_heads': dict(git_state.get('module_heads') or {}), 'modules': [f'{p}:{v}' for p, v in modules], 'owner': str(owner or ''), 'project_root': self.__cfg.project_root.as_posix(), 'remote_dir': self.__cfg.remote_dir, 'remote_target': self.__cfg.remote_target, 'schema_version': 1, 'state_sha256': git_state.get('state_sha256', ''), 'valid': bool(valid)}
		self.__write_json(self.__cfg.receipts_dir / 'remote-deploy.json', doc)
		return doc
