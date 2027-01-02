# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
from Df.Harness.lib.runtime_launcher_templates import GIT_HOOK_LAUNCHER_HEADER, GIT_MAIN, HOOK_DISCOVERY, HOOK_MAIN, HOOK_RUNNER_HEADER, HOOK_TIMING, RUNNER_COMMON
# 2027-01-02
# "Route runtime-snapshots and hook timings to dfh_local_dir_for with legacy current.json bridge (Slice S7)":
# https://github.com/dmitry-ai/harness/issues/1692
from Df.Harness.lib.storage import dfh_local_dir_for
import json
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
class LauncherRenderer:
	# @used-by :func:`Df.Harness.lib.native_ag_plan._plan_ag_runner()`
	# @used-by :func:`Df.Harness.lib.native_opencode_plan.dfh_opencode_plan()`
	# @used-by :func:`Df.Harness.lib.runtime_snapshot_ops.dfh_deploy_git_hooks()`
	# @used-by :func:`agent_tools.runtime_launchers.git_hook_launcher_source()`
	# @used-by :func:`agent_tools.runtime_launchers.harness_hook_runner_source()`
	# @used-by tests/161–180/179.py
	# @used-by tests/161–180/179.py::T179::t1
	# @used-by tests/241–260/260.py::T260::t11
	def __init__(self, primary: str | Path, *, store_dir: str | Path | None=None, kind: str='hook_runner') -> None:
		self.__primary = Path(primary).resolve()
		self.__store_dir = store_dir
		self.__kind = kind
	# @used-by :meth:`LauncherRenderer.run()`
	def __resolve_store(self) -> Path:
		# 2027-01-02
		# "Route runtime-snapshots and hook timings to dfh_local_dir_for with legacy current.json bridge (Slice S7)":
		# https://github.com/dmitry-ai/harness/issues/1692
		return Path(self.__store_dir).resolve() if None is not self.__store_dir else dfh_local_dir_for(self.__primary) / 'runtime-snapshots'
	# @used-by :func:`Df.Harness.lib.native_ag_plan._plan_ag_runner()`
	# @used-by :func:`Df.Harness.lib.native_opencode_plan.dfh_opencode_plan()`
	# @used-by :func:`Df.Harness.lib.runtime_snapshot_ops.dfh_deploy_git_hooks()`
	# @used-by :func:`agent_tools.runtime_launchers.git_hook_launcher_source()`
	# @used-by :func:`agent_tools.runtime_launchers.harness_hook_runner_source()`
	# @used-by tests/161–180/179.py
	# @used-by tests/161–180/179.py::T179::t1
	# @used-by tests/241–260/260.py::T260::t11
	def run(self) -> str:
		fb_lit = json.dumps(self.__primary.as_posix(), ensure_ascii=False)
		st_lit = json.dumps(self.__resolve_store().as_posix(), ensure_ascii=False)
		consts = f'FALLBACK_PRIMARY = {fb_lit}\nRUNTIME_STORE = {st_lit}\n'
		if 'git_hook' == self.__kind:
			r = GIT_HOOK_LAUNCHER_HEADER + RUNNER_COMMON + consts + GIT_MAIN
		else:
			# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
			log_lit = json.dumps(HookTimingLogRepository.LOG_FILENAME, ensure_ascii=True)
			bak_lit = json.dumps(HookTimingLogRepository.BACKUP_FILENAME, ensure_ascii=True)
			fields_lit = repr(tuple(HookTimingLogRepository.SCHEMA_FIELDS))
			# 2026-12-08 "Add conditional diagnostic fields to HookTimingLogRepository and hook runner telemetry": https://github.com/dmitry-ai/harness/issues/597
			opt_lit = repr(tuple(HookTimingLogRepository.OPTIONAL_DIAGNOSTIC_FIELDS))
			dec_lit = repr(tuple(HookTimingLogRepository.DIAGNOSTIC_DECISIONS))
			t_consts = f'TIMING_LOG_FILENAME = {log_lit}\nTIMING_BACKUP_FILENAME = {bak_lit}\nTIMING_MAX_BYTES = {int(HookTimingLogRepository.MAX_BYTES)}\nTIMING_SCHEMA_FIELDS = {fields_lit}\nTIMING_OPTIONAL_DIAGNOSTIC_FIELDS = {opt_lit}\nTIMING_DIAGNOSTIC_DECISIONS = {dec_lit}\nTIMING_MAX_DIAGNOSTIC_CHARS = {int(HookTimingLogRepository.MAX_DIAGNOSTIC_CHARS)}\n'
			r = HOOK_RUNNER_HEADER + RUNNER_COMMON + consts + t_consts + HOOK_DISCOVERY + HOOK_TIMING + HOOK_MAIN
		return r
