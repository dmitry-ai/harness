# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from dataclasses import asdict
from pathlib import Path
from typing import Any
from Df.Harness.Model.CognitiveProfile import CognitiveProfile
from Df.Harness.Model.ControlPlaneCanaryCorpus import ControlPlaneCanaryCorpus
from Df.Harness.Model.ModelQuarantineStore import ModelQuarantineStore
from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
# 2026-12-29
# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
# https://github.com/dmitry-ai/harness/issues/1291
class ControlPlaneHealthAuditor:
	MAX_TELEMETRY_SCAN = 50
	# 2026-12-29
	# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
	# https://github.com/dmitry-ai/harness/issues/1291
	# @used-by :meth:`ControlPlaneHealthAuditor.audit()`
	@classmethod
	def __audit_profiles(cls, cfg: Mapping[str, Any] | None) -> tuple[dict[str, dict[str, Any]], float, float]:
		cp = CognitiveProfile.control_plane_config(cfg)
		raw_p = cp.get('profiles') if isinstance(cp.get('profiles'), Mapping) else {}
		names = sorted(set(raw_p) | {CognitiveProfile.FAST_CLASSIFIER, CognitiveProfile.SEMANTIC_COMPILER})
		profiles = {n: asdict(CognitiveProfile.for_name(n, config=cfg)) for n in names}
		d_tout = cls.__pos_float(cp.get('denial_refresh_timeout_s'), CognitiveProfile.DEFAULT_DENIAL_REFRESH_TIMEOUT_S)
		q_ttl = cls.__pos_float(cp.get('quarantine_ttl_seconds'), CognitiveProfile.DEFAULT_QUARANTINE_TTL_S)
		return (profiles, d_tout, q_ttl)
	# 2026-12-29
	# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
	# https://github.com/dmitry-ai/harness/issues/1291
	# @used-by :meth:`ControlPlaneHealthAuditor.audit()`
	@staticmethod
	def __audit_quarantine(opts: Mapping[str, Any]) -> dict[str, Any]:
		store = opts.get('quarantine') if isinstance(opts.get('quarantine'), ModelQuarantineStore) else ModelQuarantineStore(opts.get('store_path'))
		snap = store.snapshot(now=opts.get('now'))
		count = sum((len(slot) for slot in snap['active_quarantine'].values() if isinstance(slot, Mapping)))
		return {**snap, 'active_quarantine_count': count}
	# 2026-12-29
	# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
	# https://github.com/dmitry-ai/harness/issues/1291
	# @used-by :meth:`ControlPlaneHealthAuditor.audit()`
	@classmethod
	def __audit_telemetry(cls, project: Path | str | None) -> dict[str, Any]:
		scanned, unpriced = (0, set())
		if None is not project and str(project).strip():
			try:
				rows = TelemetryDigestWriter.read_metrics(TelemetryDigestWriter.telemetry_dir(project))[-cls.MAX_TELEMETRY_SCAN:]
				scanned = len(rows)
				for row in rows:
					for m in (row.get('unpriced_models') or ()):
						if str(m).strip():
							unpriced.add(str(m).strip())
			except (OSError, ValueError):
				pass
		out = sorted(unpriced)
		return {'scanned_turns': scanned, 'unpriced_models': out, 'unpriced_models_detected': bool(out)}
	# 2026-12-29
	# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
	# https://github.com/dmitry-ai/harness/issues/1291
	# @used-by :meth:`ControlPlaneHealthAuditor.__run_canary()`
	@staticmethod
	def __default_extractor(opts: Mapping[str, Any]) -> Any:
		if None is not opts.get('extractor'):
			r = opts['extractor']
		else:
			adapter_ops: dict[str, Any] = {'expect_json': True}
			if isinstance(opts.get('quarantine'), ModelQuarantineStore):
				adapter_ops['quarantine_store'] = opts['quarantine']
			if isinstance(opts.get('config'), Mapping):
				cfg_copy = dict(opts['config'])
				adapter_ops['settings'] = lambda: cfg_copy
			if 'opencode' == str(opts.get('platform') or '').strip().lower():
				from Df.Harness.Platform.OpenCode.DaemonPolicyAdapter import DaemonPolicyAdapter
				r = DaemonPolicyAdapter(_ops=adapter_ops)
			else:
				from Df.Harness.Platform.Antigravity.DaemonPolicyAdapter import DaemonPolicyAdapter
				r = DaemonPolicyAdapter(_ops=adapter_ops)
		return r
	# 2026-12-29
	# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
	# https://github.com/dmitry-ai/harness/issues/1291
	# @used-by :meth:`ControlPlaneHealthAuditor.__audit_profiles()`
	# @used-by :meth:`ControlPlaneHealthAuditor.__run_canary()`
	@staticmethod
	def __pos_float(raw: Any, default: float) -> float:
		return max(0.1, float(raw)) if isinstance(raw, (int, float)) and (not isinstance(raw, bool)) and 0.0 < float(raw) else default
	# 2026-12-29
	# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
	# https://github.com/dmitry-ai/harness/issues/1291
	# @used-by :meth:`ControlPlaneHealthAuditor.audit()`
	@classmethod
	def __run_canary(cls, opts: Mapping[str, Any]) -> dict[str, Any]:
		timeout = cls.__pos_float(opts.get('canary_timeout'), 12.0)
		try:
			r = ControlPlaneCanaryCorpus.run_suite(cls.__default_extractor(opts), registry=opts.get('registry'), timeout=timeout)
		except (OSError, RuntimeError, TimeoutError, ValueError) as exc:
			total = len(ControlPlaneCanaryCorpus.cases())
			r = {'accuracy': 0.0, 'error': str(exc), 'failed': total, 'passed': 0, 'ran': True, 'results': [], 'total': total, 'valid': False}
		return r
	# 2026-12-29
	# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
	# https://github.com/dmitry-ai/harness/issues/1291
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_control_plane_status()`
	# @used-by tests/141–160/149.py::T149::t2
	# @used-by tests/141–160/149.py::T149::t3
	# @used-by tests/141–160/149.py::T149::t5
	@classmethod
	def audit(cls, *, project: Path | str | None=None, run_canary: bool=False, opts: Mapping[str, Any] | None=None) -> dict[str, Any]:
		eff = opts if isinstance(opts, Mapping) else {}
		profiles, d_tout, q_ttl = cls.__audit_profiles(eff.get('config') if isinstance(eff.get('config'), Mapping) else None)
		canary = cls.__run_canary(eff) if run_canary else None
		quar = cls.__audit_quarantine(eff)
		drift = cls.__audit_telemetry(project)
		warnings: list[str] = []
		if 0 < quar['active_quarantine_count']:
			warnings.append(f"Active model quarantine entries: {quar['active_quarantine_count']}")
		if drift['unpriced_models_detected']:
			warnings.append(f"Unpriced telemetry models detected: {', '.join(drift['unpriced_models'])}")
		valid = bool(profiles) and (True if None is canary else bool(canary.get('valid')))
		return {'canary': canary, 'denial_refresh_timeout_s': d_tout, 'profiles': profiles, 'quarantine': quar, 'quarantine_ttl_seconds': q_ttl, 'telemetry_drift': drift, 'valid': valid, 'warnings': warnings}
	# 2026-12-29
	# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
	# https://github.com/dmitry-ai/harness/issues/1291
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_format_control_plane_status()`
	# @used-by tests/141–160/149.py::T149::t3
	@staticmethod
	def format_text(report: Mapping[str, Any]) -> str:
		lines = [f"Control Plane Status: {'OK' if report.get('valid') else 'FAIL'}", f"Profiles ({len(report.get('profiles') or {})}): {', '.join(sorted((report.get('profiles') or {}).keys()))}"]
		quar = report.get('quarantine') if isinstance(report.get('quarantine'), Mapping) else {}
		lines.append(f"Quarantine: active={int(quar.get('active_quarantine_count') or 0)} cached_keys={len(quar.get('cached_keys') or ())}")
		drift = report.get('telemetry_drift') if isinstance(report.get('telemetry_drift'), Mapping) else {}
		unp = ', '.join(drift.get('unpriced_models') or ()) or 'none'
		lines.append(f"Telemetry Drift: scanned={int(drift.get('scanned_turns') or 0)} unpriced={unp}")
		canary = report.get('canary')
		if isinstance(canary, Mapping):
			lines.append(f"Canary: {canary.get('passed', 0)}/{canary.get('total', 0)} accuracy={canary.get('accuracy', 0.0):.2%}")
		for w in (report.get('warnings') or ()):
			lines.append(f'Warning: {w}')
		return '\n'.join(lines) + '\n'