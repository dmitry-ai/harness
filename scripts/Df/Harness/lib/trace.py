# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
# 2026-12-28
# "Migrate transcript and rollout JSONL readers to JsonlLineCodec":
# https://github.com/dmitry-ai/harness/issues/1141
from Df.Harness.Codec.JsonlLineCodec import JsonlLineCodec
import json
# 2026-11-26 "Create Df/Harness library for shared Harness helpers": https://github.com/dmitry-ai/harness/issues/379
# @used-by :func:`dfh_cmd_from_call()`
def _parse_call_args(raw_args: Any) -> dict[str, Any]:
	parsed = raw_args
	if isinstance(raw_args, str):
		try:
			parsed = json.loads(raw_args)
		except ValueError:
			parsed = {}
	return parsed if isinstance(parsed, dict) else {}
# @used-by :func:`Df.Harness.lib.hook_verif_ops._inspect_shadow_call()`
# @used-by :func:`agent_tools.cli_command_grounding._cmd_from_tool_call()`
# @used-by :func:`agent_tools.doc5_context._cmd_from_call()`
# @used-by :func:`agent_tools.verification_observability._cmd_from_call()`
# @used-by :meth:`Df.Harness.Grounding.CliCommandAuditor.CliCommandAuditor.__record_call_outcome()`
# @used-by :meth:`Df.Harness.Grounding.CommandHygieneAuditSpecification.CommandHygieneAuditSpecification.__inspect_call()`
# @used-by :meth:`Df.Harness.Grounding.Doc5RequirementChecker.Doc5RequirementChecker.__inspect_call_failure()`
# @used-by :meth:`Df.Harness.Perf.CommandIncidentClassifier.CommandIncidentClassifier.__inspect_row_call()`
# @used-by :meth:`Df.Harness.Perf.LandTimeoutIncidentDetector.LandTimeoutIncidentDetector.__scan_row_land_success()`
def dfh_cmd_from_call(call: dict[str, Any]) -> str:
	name = str(call.get('name') or '')
	r = ''
	if 'exec' == name or name.endswith(('run_command', 'exec_command')):
		args = _parse_call_args(call.get('args', call.get('arguments', {})))
		r = str(args.get('CommandLine') or args.get('cmd') or args.get('command') or '')
	return r
# @used-by :func:`agent_tools.meta.transcripts._extract_ag_transcript_info()`
# @used-by :func:`agent_tools.meta.transcripts._read_ag_rows()`
# @used-by :meth:`Df.Harness.Meta.TranscriptReader.TranscriptReader.read_ag_rows()`
# @used-by tests/81–100/99.py::T99::t12
def dfh_read_ag_rows(path: Path) -> list[dict[str, Any]]:
	# 2026-12-28
	# "Migrate transcript and rollout JSONL readers to JsonlLineCodec":
	# https://github.com/dmitry-ai/harness/issues/1141
	return JsonlLineCodec.read_file_dicts(path)
# @used-by :func:`Df.Harness.lib.hook_verif_ops.dfh_detect_shadow_replay_runs()`
# @used-by :func:`agent_tools.cli_command_grounding._collect_row_outputs()`
# @used-by :func:`agent_tools.doc5_context._row_outputs()`
# @used-by :func:`agent_tools.verification_observability._row_outputs()`
# @used-by :meth:`Df.Harness.Grounding.CliCommandAuditor.CliCommandAuditor.__collect_passing_commands()`
# @used-by :meth:`Df.Harness.Grounding.CommandHygieneAuditSpecification.CommandHygieneAuditSpecification.__collect_trace_failures()`
# @used-by :meth:`Df.Harness.Grounding.Doc5RequirementChecker.Doc5RequirementChecker.__earliest_cli_failure_step()`
# @used-by :meth:`Df.Harness.Perf.CommandIncidentClassifier.CommandIncidentClassifier.__collect_trace_promo_hits()`
# @used-by :meth:`Df.Harness.Perf.LandTimeoutIncidentDetector.LandTimeoutIncidentDetector.collect_land_success_steps()`
def dfh_row_outputs(rows: list[dict[str, Any]], pos: int) -> list[str]:
	r: list[str] = []
	for cand in rows[pos + 1:]:
		if cand.get('type') in ('PLANNER_RESPONSE', 'USER_INPUT', 'CHECKPOINT'):
			break
		if 'GENERIC' == cand.get('type') and cand.get('content'):
			r.append(str(cand.get('content')))
	return r
