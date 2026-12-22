# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Replace wall-clock canary thresholds with deterministic CanaryStructuralBudget":
# https://github.com/dmitry-ai/harness/issues/838
from __future__ import annotations
from collections.abc import Mapping
from typing import Any
import json
class CanaryStructuralBudget:
	COMMITTED_FILES = 20
	DEPRECATED_CANARY_MAX_SECONDS = 2.0
	DEPRECATED_LARGE_MAX_MEDIAN_SECONDS = 1.5
	IN_PROBE_HANG_WATCHDOG_SECONDS = 15.0
	LARGE_CANARY_RUNS = 3
	LARGE_TRANSCRIPT_BYTES = 2_500_000
	MAX_COLD_CODE_OPENS = 3
	MAX_COMPACTOR_RESCANS = 0
	MAX_INDEX_WRITE_BYTES = 16384
	MAX_SCRATCH_OPENS = 0
	MAX_SUBPROCESSES = 5
	SUBPROCESS_TIMEOUT_SECONDS = 45.0
	# @used-by :meth:`CanaryStructuralBudget.evaluate_large_metrics()`
	# @used-by :meth:`CanaryStructuralBudget.evaluate_small_metrics()`
	@classmethod
	def __evaluate_io_metrics(cls, metrics: Mapping[str, Any], *, max_scratch_opens: int, max_cold_code_opens: int, max_index_write_bytes: int, max_compactor_rescans: int) -> list[str]:
		errs: list[str] = []
		scratch_opens = int(metrics.get('scratch_opens', 0))
		if max_scratch_opens < scratch_opens:
			errs.append(f'PreToolUse canary exceeded scratch transcript open budget: {scratch_opens} > {max_scratch_opens}')
		cold_opens = int(metrics.get('cold_code_opens', 0))
		if max_cold_code_opens < cold_opens:
			errs.append(f'PreToolUse canary exceeded cold code transcript open budget: {cold_opens} > {max_cold_code_opens}')
		idx_bytes = int(metrics.get('index_bytes_written', 0))
		if max_index_write_bytes < idx_bytes:
			errs.append(f'PreToolUse canary exceeded index write byte budget: {idx_bytes} > {max_index_write_bytes}')
		rescans = int(metrics.get('compactor_rescans', 0))
		if max_compactor_rescans < rescans:
			errs.append(f'PreToolUse canary exceeded compactor rescan budget: {rescans} > {max_compactor_rescans}')
		return errs
	# @used-by :func:`Df.Harness.lib.snapshot_canary_ops.dfh_run_large_transcript_latency_canary()`
	# @used-by :meth:`Df.Harness.Runtime.CanaryProbe.CanaryProbe.__run_pre_tool_probe()`
	@classmethod
	def build_budget_dict(cls, *, max_subprocesses: int=MAX_SUBPROCESSES, max_scratch_opens: int=MAX_SCRATCH_OPENS, max_cold_code_opens: int=MAX_COLD_CODE_OPENS, max_index_write_bytes: int=MAX_INDEX_WRITE_BYTES, max_compactor_rescans: int=MAX_COMPACTOR_RESCANS, hang_timeout_seconds: float=IN_PROBE_HANG_WATCHDOG_SECONDS) -> dict[str, int | float]:
		return {
			'hang_timeout_seconds': float(hang_timeout_seconds),
			'max_cold_code_opens': int(max_cold_code_opens),
			'max_compactor_rescans': int(max_compactor_rescans),
			'max_index_write_bytes': int(max_index_write_bytes),
			'max_scratch_opens': int(max_scratch_opens),
			'max_subprocesses': int(max_subprocesses),
		}
	# @used-by :meth:`CanaryStructuralBudget.evaluate_probe_output()`
	# @used-by :meth:`test_canary_structural_budget.CanaryStructuralBudgetTests.test_01_budget_spec_constants_and_predicates_are_deterministic()`
	@classmethod
	def evaluate_large_metrics(cls, metrics: Mapping[str, Any], *, max_scratch_opens: int=MAX_SCRATCH_OPENS, max_cold_code_opens: int=MAX_COLD_CODE_OPENS, max_index_write_bytes: int=MAX_INDEX_WRITE_BYTES, max_compactor_rescans: int=MAX_COMPACTOR_RESCANS) -> list[str]:
		return cls.__evaluate_io_metrics(metrics, max_scratch_opens=max_scratch_opens, max_cold_code_opens=max_cold_code_opens, max_index_write_bytes=max_index_write_bytes, max_compactor_rescans=max_compactor_rescans)
	# @used-by :func:`Df.Harness.lib.snapshot_canary_ops.dfh_run_large_transcript_latency_canary()`
	# @used-by :meth:`Df.Harness.Runtime.CanaryProbe.CanaryProbe.__run_pre_tool_probe()`
	# @used-by :meth:`test_canary_structural_budget.CanaryStructuralBudgetTests.test_01_budget_spec_constants_and_predicates_are_deterministic()`
	@classmethod
	def evaluate_probe_output(cls, returncode: int, stdout: str, stderr: str, *, include_subprocesses: bool, max_subprocesses: int=MAX_SUBPROCESSES) -> tuple[bool, str]:
		raw_out, raw_err = ((stdout or '').strip(), (stderr or '').strip())
		if 0 != returncode:
			r = (False, raw_err or raw_out or f'PreToolUse canary exited with code {returncode}')
		elif not raw_out:
			r = (True, '')
		else:
			try:
				metrics = json.loads(raw_out)
			except ValueError as exc:
				r = (False, f'PreToolUse canary emitted invalid telemetry JSON: {exc}')
			else:
				if not isinstance(metrics, Mapping):
					r = (False, 'PreToolUse canary emitted non-object telemetry JSON')
				else:
					errs = cls.evaluate_small_metrics(metrics, max_subprocesses=max_subprocesses) if include_subprocesses else cls.evaluate_large_metrics(metrics)
					r = (False, '; '.join(errs)) if errs else (True, raw_out)
		return r
	# @used-by :meth:`CanaryStructuralBudget.evaluate_probe_output()`
	# @used-by :meth:`test_canary_structural_budget.CanaryStructuralBudgetTests.test_01_budget_spec_constants_and_predicates_are_deterministic()`
	@classmethod
	def evaluate_small_metrics(cls, metrics: Mapping[str, Any], *, max_subprocesses: int=MAX_SUBPROCESSES, max_scratch_opens: int=MAX_SCRATCH_OPENS, max_cold_code_opens: int=MAX_COLD_CODE_OPENS, max_index_write_bytes: int=MAX_INDEX_WRITE_BYTES, max_compactor_rescans: int=MAX_COMPACTOR_RESCANS) -> list[str]:
		errs = cls.__evaluate_io_metrics(metrics, max_scratch_opens=max_scratch_opens, max_cold_code_opens=max_cold_code_opens, max_index_write_bytes=max_index_write_bytes, max_compactor_rescans=max_compactor_rescans)
		subs = int(metrics.get('subprocesses', 0))
		if max_subprocesses < subs:
			errs.insert(0, f'PreToolUse canary exceeded subprocess budget: {subs} > {max_subprocesses}')
		return errs
