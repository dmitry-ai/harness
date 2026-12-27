# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
from Df.Harness.lib.snapshot_canary_ops import DEFAULT_FALLBACK_SPIKE_THRESHOLD, LARGE_CANARY_MAX_MEDIAN_SECONDS, LARGE_CANARY_RUNS, LARGE_TRANSCRIPT_BYTES, NO_WINDOW as _NO_WINDOW, _parse_iso_ts, dfh_check_fallback_before_promote as check_fallback_before_promote, dfh_finalize_snapshot_promotion as finalize_snapshot_promotion, dfh_inspect_fallback_timeout_spike as inspect_fallback_timeout_spike, dfh_run_large_transcript_latency_canary as run_large_transcript_latency_canary
__all__ = ['DEFAULT_FALLBACK_SPIKE_THRESHOLD', 'LARGE_CANARY_MAX_MEDIAN_SECONDS', 'LARGE_CANARY_RUNS', 'LARGE_TRANSCRIPT_BYTES', 'check_fallback_before_promote', 'finalize_snapshot_promotion', 'inspect_fallback_timeout_spike', 'run_large_transcript_latency_canary']
