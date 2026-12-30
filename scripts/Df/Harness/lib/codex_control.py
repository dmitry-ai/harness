# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Runtime.SettingsLoader import SettingsLoader
from Df.Harness.lib.runtime_context import dfh_platform_settings
import json
import subprocess
# 2026-12-30
# "Extract codex_control inline Node.js blob into codex_shared_control.mjs":
# https://github.com/dmitry-ai/harness/issues/1376
_SCRIPT = (Path(__file__).resolve().parents[1] / 'Platform/Codex/codex_shared_control.mjs').resolve()
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# @used-by :func:`agent_tools.platforms.codex.shared_control()`
# @used-by :meth:`Df.Harness.Cleanup.Scanner.Scanner.__init_stores()`
# @used-by :meth:`Df.Harness.Platform.Codex.ProjectRegistrar.ProjectRegistrar.run()`
# @used-by tests/161–180/176.py::T176::t5
def dfh_shared_control(request: dict, *, platform_settings_fn=None, run_fn=None) -> dict:
	ps_fn = platform_settings_fn if None is not platform_settings_fn else (lambda name: dfh_platform_settings(name, settings_fn=lambda: SettingsLoader().run()))
	exec_run = run_fn if None is not run_fn else subprocess.run
	config = ps_fn('codex')
	# 2026-12-30
	# "Extract codex_control inline Node.js blob into codex_shared_control.mjs":
	# https://github.com/dmitry-ai/harness/issues/1376
	try:
		result = exec_run([config['node'], str(_SCRIPT), Path(config['ui_manage']).as_uri()], input=json.dumps(request), text=True, capture_output=True, timeout=55, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
	except subprocess.TimeoutExpired as exc:
		raise RuntimeError('Shared-Projects timed out; the request may have been accepted. Repeat the same idempotent command to recover.') from exc
	if result.returncode:
		raise RuntimeError('Shared-Projects request failed: ' + (result.stderr.strip() or result.stdout.strip()))
	return json.loads(result.stdout)
