# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections import Counter
from pathlib import Path
from agent_tools.platforms.trace_common import parse_tool_args, summarize_token_records
import hashlib
import json
import os
import re
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class MetricsSummarizer:
	__ERROR_RES_RE = re.compile(r'Encountered error in step execution|failed to read file|cannot find the file', re.I)
	# @used-by :func:`agent_tools.metrics.summarize()`
	# @used-by :meth:`MetricsSummarizer.summarize_instance()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_meta_classes_render_headers_identity_transcripts_and_metrics()`
	# @used-by :meth:`test_df_harness_s11_wave2b_meta.DfHarnessS11Wave2bMetaTests.test_meta_classes_render_headers_identity_transcripts_and_metrics()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_04_metrics_summarizer_opencode_sqlite_mixed_rejection_and_instance_scoping()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_07_r2_slice_timestamps_effort_single_conn_and_sqlite_guard()`
	def __init__(self, paths, bindings=None, *, session_ids=None) -> None:
		self.__paths = list(paths)
		self.__bindings = bindings
		self.__session_ids = session_ids
	# 2026-12-12 "Integrate OpenCode into Harness metadata and agent context resolution": https://github.com/dmitry-ai/harness/issues/691
	# @used-by :func:`agent_tools.metrics.summarize()`
	# @used-by :meth:`MetricsSummarizer.summarize_instance()`
	# @used-by :meth:`test_df_harness_s11_wave2b.DfHarnessS11Wave2bTests.test_meta_classes_render_headers_identity_transcripts_and_metrics()`
	# @used-by :meth:`test_df_harness_s11_wave2b_meta.DfHarnessS11Wave2bMetaTests.test_meta_classes_render_headers_identity_transcripts_and_metrics()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_04_metrics_summarizer_opencode_sqlite_mixed_rejection_and_instance_scoping()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_07_r2_slice_timestamps_effort_single_conn_and_sqlite_guard()`
	def summarize(self) -> dict:
		formats = MetricsSummarizer.__detect_trace_formats(self.__paths)
		kinds = set(formats)
		if 1 < len(kinds):
			raise ValueError('Summarize native Codex, Antigravity, and OpenCode traces separately; their accounting formats differ')
		if {'opencode'} == kinds:
			from agent_tools.platforms.opencode import summarize as summarize_opencode
			r = summarize_opencode(self.__paths, self.__bindings, session_ids=self.__session_ids)
		elif {'codex'} == kinds:
			from agent_tools.platforms.codex import summarize as summarize_codex
			r = summarize_codex(self.__paths, self.__bindings)
		else:
			r = MetricsSummarizer.__summarize_ag_paths(self.__paths, self.__bindings)
		return r
	# @used-by :meth:`MetricsSummarizer.__save_executor_metadata()`
	@staticmethod
	def __append_executor_receipt(index_file: Path, receipt: dict, sha: str) -> None:
		from agent_tools.research import json_data
		from agent_tools.storage import locked, replace_bytes
		with locked(index_file.with_suffix('.lock')):
			index = json.loads(index_file.read_text(encoding='utf-8')) if index_file.exists() else {'schema_version': 1, 'snapshots': []}
			if 1 != index.get('schema_version') or not isinstance(index.get('snapshots'), list):
				raise ValueError('Unknown executor registry format; preserve and inspect')
			if not any((item.get('sha256') == sha for item in index['snapshots'])):
				index['snapshots'].append(receipt)
				replace_bytes(index_file, json_data(index))
	# @used-by :meth:`MetricsSummarizer.project_metrics()`
	@staticmethod
	def __collect_project_executors(root: Path, registry: Path) -> tuple[list[dict], list[str]]:
		from agent_tools.research import inside
		executors, issues = ([], [])
		if registry.exists():
			try:
				index = json.loads(registry.read_text(encoding='utf-8'))
				for receipt in index.get('snapshots', []):
					proof = inside(root, receipt['proof'])
					if hashlib.sha256(proof.read_bytes()).hexdigest() != receipt['sha256']:
						raise ValueError('Executor metadata proof changed')
					native = json.loads(proof.read_text(encoding='utf-8'))
					executors.append({key: native.get(key) for key in ('conversation_id', 'parent_id', 'role', 'surface', 'requested', 'observed', 'verification')})
			except (OSError, ValueError, KeyError, TypeError):
				issues.append('Executor registry/snapshot is missing, invalid or changed; preserve and inspect')
		return (executors, issues)
	# @used-by :meth:`MetricsSummarizer.project_metrics()`
	@staticmethod
	def __collect_project_reviews(root: Path, state: dict) -> list[dict]:
		from agent_tools.research import inside
		reviews = []
		for review in state['reviews']:
			report = json.loads(inside(root, review['report']).read_text(encoding='utf-8'))
			reviews.append({'reviewer_id': review['reviewer_id'], 'independent': review.get('independent', True), 'risk': review['risk'], 'result': report.get('result'), 'findings': dict(Counter((f.get('status', 'unknown') for f in report.get('findings', []))))})
		return reviews
	# 2026-12-12 "Integrate OpenCode into Harness metadata and agent context resolution": https://github.com/dmitry-ai/harness/issues/691
	# @used-by :meth:`MetricsSummarizer.summarize()`
	@staticmethod
	def __detect_trace_formats(paths: list) -> list[str]:
		formats: list[str] = []
		for path in paths:
			p = Path(path)
			with p.open('rb') as bstream:
				head = bstream.read(16)
			if head.startswith(b'SQLite format 3\x00'):
				MetricsSummarizer.__verify_opencode_sqlite(p)
				formats.append('opencode')
			else:
				with p.open(encoding='utf-8') as stream:
					first = next((json.loads(line) for line in stream if line.strip()), {})
				formats.append('codex' if 'session_meta' == first.get('type') else 'antigravity')
		return formats
	# 2026-12-12 "Integrate OpenCode into Harness metadata and agent context resolution": https://github.com/dmitry-ai/harness/issues/691
	# @used-by :meth:`MetricsSummarizer.__detect_trace_formats()`
	@staticmethod
	def __verify_opencode_sqlite(db_path: Path) -> None:
		from Df.Harness.lib.trace_common import dfh_open_readonly_sqlite
		import sqlite3
		try:
			with dfh_open_readonly_sqlite(db_path) as conn:
				tables = {str(r[0]) for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('session_v2', 'session_message')").fetchall()}
		except (OSError, sqlite3.Error) as exc:
			raise ValueError(f'Failed to inspect SQLite trace {db_path}: {exc}') from exc
		if {'session_v2', 'session_message'} != tables:
			raise ValueError(f'SQLite database {db_path} is not an OpenCode session trace (missing session_v2/session_message tables)')
	# @used-by :meth:`MetricsSummarizer.__scan_ag_file()`
	@staticmethod
	def __record_ag_tool_calls(record: dict, tools: Counter, urls: Counter, queries: Counter) -> None:
		for call in record.get('tool_calls', []):
			tools[call['name']] += 1
			args = parse_tool_args(call.get('args', {}))
			if 'read_url_content' == call['name']:
				target = args.get('Url') or args.get('URL') or args.get('url')
				if isinstance(target, str):
					urls[target] += 1
			elif 'search_web' == call['name']:
				query = args.get('query') or args.get('Query') or args.get('SearchQuery')
				if isinstance(query, str):
					queries[' '.join(query.casefold().split())] += 1
	# @used-by :meth:`MetricsSummarizer.summarize_instance()`
	@staticmethod
	def __resolve_instance_match(conversation_id, instance, platform) -> dict:
		from agent_tools.runtime import find_conversation_instance, instance_entry
		if instance:
			entry = instance_entry(instance, platform=platform, include_disabled=True)
			matches = find_conversation_instance(conversation_id, platform=entry['platform'], include_disabled=True)
			found = next((m for m in matches if m['id'] == entry['id']), None)
			if not found:
				raise ValueError(f"Conversation {conversation_id} was not found in instance {entry['id']}")
		else:
			matches = find_conversation_instance(conversation_id, platform=platform, include_disabled=True)
			if not matches:
				raise ValueError(f'Conversation {conversation_id} was not found in any runtime.json instance')
			if 1 < len(matches):
				ids = ', '.join((f"{m['platform']}:{m['id']}" for m in matches))
				raise ValueError(f'Conversation {conversation_id} found in multiple instances ({ids}); pass --instance')
			found = matches[0]
		return found
	# @used-by :meth:`MetricsSummarizer.native_executor_metadata()`
	@staticmethod
	def __save_executor_metadata(root, result: dict) -> dict:
		from agent_tools.path_registry import project_paths
		from agent_tools.research import json_data
		from agent_tools.storage import write_immutable_bytes
		pp = project_paths(root, exact_root=True)
		root = pp.root
		payload = json_data(result)
		sha = hashlib.sha256(payload).hexdigest()
		target = write_immutable_bytes(pp.evidence_dir / 'Executors' / f"{result['conversation_id']}-{sha}.json", payload, diff_error='Immutable executor metadata changed')
		receipt = {'proof': target.relative_to(root).as_posix() if target.is_relative_to(root) else target.as_posix(), 'sha256': sha, 'conversation_id': result['conversation_id'], 'role': result['role'], 'surface': result['surface'], 'verification': result['verification']}
		MetricsSummarizer.__append_executor_receipt(pp.executors_json, receipt, sha)
		return {**result, **receipt}
	# @used-by :meth:`MetricsSummarizer.__summarize_ag_paths()`
	@staticmethod
	def __scan_ag_file(raw_path, seen: set, events: list, tools: Counter, urls: Counter, queries: Counter) -> int:
		path = Path(raw_path)
		cid = path.parent.parent.parent.name if 'logs' == path.parent.name and '.system_generated' == path.parent.parent.name else (path.parents[2].parent.name if path.name.startswith('transcript') else path.stem)
		err_cnt = 0
		for line in path.read_text(encoding='utf-8').splitlines():
			if not line.strip():
				continue
			record = json.loads(line)
			key = (cid, record.get('step_index'))
			if key in seen:
				events.append(('duplicate',))
				continue
			seen.add(key)
			if 'GENERIC' == record.get('type') and MetricsSummarizer.__ERROR_RES_RE.search(record.get('content', '')):
				err_cnt += 1
			MetricsSummarizer.__record_ag_tool_calls(record, tools, urls, queries)
			if 'PLANNER_RESPONSE' == record.get('type'):
				events.append(('generation', cid, record['step_index'], record))
		return err_cnt
	# @used-by :meth:`MetricsSummarizer.summarize()`
	@staticmethod
	def __summarize_ag_paths(paths: list, bindings) -> dict:
		events, seen, error_results = ([], set(), 0)
		tools, urls, queries = (Counter(), Counter(), Counter())
		for raw_path in paths:
			error_results += MetricsSummarizer.__scan_ag_file(raw_path, seen, events, tools, urls, queries)
		extra = {'observed_error_results': error_results, 'repeated_read_url_calls': sum((n - 1 for n in urls.values())), 'repeated_exact_search_queries': sum((n - 1 for n in queries.values())), 'interpretation': 'Observed native log counters; not quota percentage, currency or proof of content quality'}
		return summarize_token_records(events, bindings, tools=tools, extra=extra)
	# @used-by :func:`agent_tools.metrics.native_executor_metadata()`
	# @used-by :meth:`MetricsSummarizer.record_executor_metadata()`
	# @used-by :meth:`test_df_harness_s11_wave2b_meta_cov.DfHarnessS11Wave2bMetaCovTests.test_metrics_summarizer_covers_adapters_executors_reviews_and_instances()`
	# @used-by :meth:`test_opencode_review_and_title.OpenCodeReviewAndTitleTests.test_01_executor_metadata_primary_and_child_inherit_or_explicit()`
	# @used-by :meth:`test_opencode_review_and_title.OpenCodeReviewAndTitleTests.test_06_tool_trace_tokens_and_title_fail_closed()`
	@staticmethod
	def native_executor_metadata(root, conversation_id, *, role='primary', parent_id=None, platform=None, backend=None, instance=None, write=False):
		from agent_tools.platforms import adapter
		if role not in ('primary', 'AA', 'AF', 'ARCH'):
			raise ValueError('Executor role must be primary, AA, AF or ARCH')
		platform, backend, resolved_instance = MetricsSummarizer.resolve_target(platform, backend, instance, conversation_id=conversation_id)
		kw = {'role': role, 'parent_id': parent_id, 'backend': backend}
		if None is not resolved_instance:
			kw['instance'] = resolved_instance
		result = adapter(platform).native_executor_metadata(root, conversation_id, **kw)
		return MetricsSummarizer.__save_executor_metadata(root, result) if write else result
	# @used-by :func:`agent_tools.metrics.native_requests()`
	# @used-by :meth:`test_df_harness_s11_wave2b_meta_cov.DfHarnessS11Wave2bMetaCovTests.test_metrics_summarizer_covers_adapters_executors_reviews_and_instances()`
	# @used-by :meth:`test_opencode_turn_scanner.OpenCodeTurnScannerTests.test_01_adapter_native_requests_and_require_current_binding()`
	@staticmethod
	def native_requests(root, conversation_id, *, backend=None, platform=None, instance=None):
		from agent_tools.platforms import adapter
		platform, backend, resolved_instance = MetricsSummarizer.resolve_target(platform, backend, instance, conversation_id=conversation_id)
		kw = {'backend': backend}
		if None is not resolved_instance:
			kw['instance'] = resolved_instance
		return adapter(platform).native_requests(root, conversation_id, **kw)
	# 2026-12-14 "Forward storage_root through MetricsSummarizer and platform adapter facades": https://github.com/dmitry-ai/harness/issues/719
	# 2026-12-22 "Implement round-sliced review proofs and expected_package_sha256 binding": https://github.com/dmitry-ai/harness/issues/817
	# @used-by :func:`agent_tools.metrics.native_review_proof()`
	# @used-by :meth:`Df.Harness.Policy.SubagentPolicyVerifierAdapter.SubagentPolicyVerifierAdapter.__obtain_native_proof()`
	# @used-by :meth:`test_arch_m92_wt3_round_proof_slice.ArchM92Wt3RoundProofSliceTests.test_03_metrics_summarizer_forwards_slice_kwargs_under_upwork_platform_env()`
	# @used-by :meth:`test_df_harness_s11_wave2b_meta_cov.DfHarnessS11Wave2bMetaCovTests.test_metrics_summarizer_covers_adapters_executors_reviews_and_instances()`
	# @used-by :meth:`test_metrics_storage_root_forwarding.MetricsStorageRootForwardingTests.test_02_platform_adapter_facades_forward_storage_root_and_omit_blank()`
	# @used-by :meth:`test_opencode_review_and_title.OpenCodeReviewAndTitleTests.test_02_review_prover_and_proof_verifier_roundtrip_and_isolation()`
	# @used-by :meth:`test_opencode_review_and_title.OpenCodeReviewAndTitleTests.test_05_review_prover_digest_invariance_and_completion_hardening()`
	# @used-by :meth:`test_opencode_review_and_title.OpenCodeReviewAndTitleTests.test_05b_review_prover_errored_write_and_nonzero_review_input_fail_closed()`
	# @used-by :meth:`test_opencode_review_and_title.OpenCodeReviewAndTitleTests.test_07_review_prover_recovers_truncated_shell_receipt_file_and_header_fallback()`
	# @used-by :meth:`test_opencode_review_and_title.OpenCodeReviewAndTitleTests.test_08_review_prover_truncated_midline_prefixed_and_correspondence_guards()`
	# @used-by :meth:`test_opencode_review_and_title.OpenCodeReviewAndTitleTests.test_09_review_prover_rejects_junction_ancestors_and_dotdot_in_saved_shell_out()`
	@staticmethod
	def native_review_proof(root, parent_id, reviewer_id, *, backend=None, write=True, platform=None, instance=None, wait_timeout=0.0, role='AA', storage_root=None, round_start_step=None, expected_final_step=None, expected_package_sha256=None):
		from agent_tools.platforms import adapter
		platform, backend, resolved_instance = MetricsSummarizer.resolve_target(platform, backend, instance, conversation_id=reviewer_id or parent_id)
		kw = {'backend': backend, 'write': write, **({'instance': resolved_instance} if None is not resolved_instance else {}), **({'wait_timeout': float(wait_timeout)} if 0.0 < float(wait_timeout or 0.0) else {}), **({'role': role} if 'AA' != role else {}), **({'storage_root': storage_root} if None is not storage_root and str(storage_root).strip() else {}), **({k: v for k, v in (('round_start_step', round_start_step), ('expected_final_step', expected_final_step), ('expected_package_sha256', expected_package_sha256)) if None is not v})}
		return adapter(platform).native_review_proof(root, parent_id, reviewer_id, **kw)
	# @used-by :func:`agent_tools.metrics.native_tool_trace()`
	# @used-by :meth:`test_df_harness_s11_wave2b_meta_cov.DfHarnessS11Wave2bMetaCovTests.test_metrics_summarizer_covers_adapters_executors_reviews_and_instances()`
	# @used-by :meth:`test_opencode_review_and_title.OpenCodeReviewAndTitleTests.test_03_tool_trace_reader_and_token_summarizer()`
	# @used-by :meth:`test_opencode_review_and_title.OpenCodeReviewAndTitleTests.test_06_tool_trace_tokens_and_title_fail_closed()`
	@staticmethod
	def native_tool_trace(root, request):
		from agent_tools.platforms import adapter
		if not isinstance(request, dict) or not request.get('surface') or 'events' in request:
			raise ValueError('Native trace needs a surface/session/selection; supplied events are not evidence')
		if set(request) - {'surface', 'conversation_id', 'call_ids', 'step_indices', 'native_profile_home', 'instance'}:
			raise ValueError('Native trace accepts only exact native source selectors')
		return adapter(surface=request['surface']).native_tool_trace(root, request)
	# @used-by :func:`agent_tools.metrics.project_metrics()`
	# @used-by :meth:`test_df_harness_s11_wave2b_meta_cov.DfHarnessS11Wave2bMetaCovTests.test_metrics_summarizer_covers_adapters_executors_reviews_and_instances()`
	@staticmethod
	def project_metrics(root) -> dict:
		from agent_tools.path_registry import project_paths
		from agent_tools.research import bounded_metrics
		from agent_tools.workflow import load, stage_statuses
		pp = project_paths(root, exact_root=True)
		root = pp.root
		state = load(root)
		uses = json.loads(pp.metrics_json.read_text(encoding='utf-8')) if pp.metrics_json.exists() else None
		collector = None if None is uses else {**bounded_metrics(uses)['totals'], 'scope': 'Only recorded collector operations since instrumentation; earlier requests unknown'}
		questions = [{'id': q['id'], 'status': q['status'], 'searches': len(q.get('searches', [])), 'unsuccessful_searches': sum((not s['useful'] for s in q.get('searches', []))), 'method_changes': sum((bool(s.get('method_change')) for s in q.get('searches', []))), 'gap': q.get('gap')} for q in state['questions'].values()]
		reviews = MetricsSummarizer.__collect_project_reviews(root, state)
		executors, executor_issues = MetricsSummarizer.__collect_project_executors(root, pp.executors_json)
		return {'collector': collector, 'questions': questions, 'reviews': reviews, 'executors': executors, 'executor_issues': executor_issues, 'stages': stage_statuses(root, state), 'semantic_quality_verified': False, 'unrecorded_activity': 'unknown'}
	# @used-by :meth:`test_df_harness_s11_wave2b_meta_cov.DfHarnessS11Wave2bMetaCovTests.test_metrics_summarizer_covers_adapters_executors_reviews_and_instances()`
	@staticmethod
	def record_executor_metadata(root, conversation_id, *, role='primary', parent_id=None, platform=None, backend=None, instance=None):
		return MetricsSummarizer.native_executor_metadata(root, conversation_id, role=role, parent_id=parent_id, platform=platform, backend=backend, instance=instance, write=True)
	# @used-by :meth:`test_df_harness_s11_wave2b_meta_cov.DfHarnessS11Wave2bMetaCovTests.test_metrics_summarizer_covers_adapters_executors_reviews_and_instances()`
	@staticmethod
	def resolve_platform_and_backend(platform, backend, instance, conversation_id=None):
		return MetricsSummarizer.resolve_target(platform, backend, instance, conversation_id=conversation_id)[:2]
	# @used-by :func:`agent_tools.metrics._resolve_target()`
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__verify_crashed_fallback()`
	# @used-by :meth:`MetricsSummarizer.native_executor_metadata()`
	# @used-by :meth:`MetricsSummarizer.native_requests()`
	# @used-by :meth:`MetricsSummarizer.native_review_proof()`
	# @used-by :meth:`MetricsSummarizer.resolve_platform_and_backend()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_07_r2_slice_timestamps_effort_single_conn_and_sqlite_guard()`
	@staticmethod
	def resolve_target(platform, backend, instance, conversation_id=None):
		from agent_tools.runtime import _platform, find_conversation_instance, instance_entry
		resolved_instance = instance
		if instance and (None is platform or None is backend):
			entry = instance_entry(instance, platform=platform, include_disabled=True)
			platform = platform or entry['platform']
			if None is backend:
				sp = entry['system_paths']
				backend = sp.get('backend_dir') or sp.get('data_dir') or sp.get('home')
		elif None is platform and None is backend and None is instance and conversation_id and not _platform.get() and not os.environ.get('UPWORK_PLATFORM'):
			matches = find_conversation_instance(conversation_id, include_disabled=True)
			if 1 == len(matches):
				platform, backend, resolved_instance = (matches[0]['platform'], matches[0]['backend_dir'], matches[0]['id'])
			elif 1 < len(matches):
				ids = ', '.join((f"{m['platform']}:{m['id']}" for m in matches))
				raise ValueError(f'Conversation UUID {conversation_id} exists in multiple instances ({ids}); pass --instance')
		return (platform, backend, resolved_instance)
	# 2026-12-12 "Integrate OpenCode into Harness metadata and agent context resolution": https://github.com/dmitry-ai/harness/issues/691
	# @used-by :meth:`MetricsSummarizer.__resolve_opencode_ci_match()`
	@staticmethod
	def __opencode_entry_db(entry: dict) -> Path | None:
		sp = entry.get('system_paths') or {}
		raw = sp.get('db_path') or (str(Path(sp['data_dir']) / 'opencode.db') if sp.get('data_dir') else '')
		return Path(raw).resolve() if raw else None
	# 2026-12-12 "Integrate OpenCode into Harness metadata and agent context resolution": https://github.com/dmitry-ai/harness/issues/691
	# @used-by :meth:`MetricsSummarizer.summarize_instance()`
	@staticmethod
	def __resolve_opencode_ci_match(conversation_id: str, instance: Any, platform: Any) -> dict | None:
		from Df.Harness.lib.oc_db import dfh_oc_resolve_session_db, dfh_oc_session_exists_ci
		from Df.Harness.lib.runtime_conversations import OPENCODE_SESSION_RE
		from agent_tools.runtime import instance_entry
		r: dict | None = None
		if OPENCODE_SESSION_RE.fullmatch(str(conversation_id or '').strip()):
			if instance:
				entry = instance_entry(instance, platform=platform, include_disabled=True)
				db_p = MetricsSummarizer.__opencode_entry_db(entry)
				if None is not db_p and None is not dfh_oc_session_exists_ci(db_p, conversation_id):
					r = {'backend_dir': str(db_p.parent), 'enabled': entry['enabled'], 'id': entry['id'], 'platform': entry['platform'], 'system_paths': entry['system_paths'], 'trace_file': str(db_p)}
			else:
				db_p, inst_id, _ = dfh_oc_resolve_session_db(conversation_id)
				if None is not db_p and inst_id:
					entry = instance_entry(inst_id, platform=platform, include_disabled=True)
					r = {'backend_dir': str(db_p.parent), 'enabled': entry['enabled'], 'id': entry['id'], 'platform': entry['platform'], 'system_paths': entry['system_paths'], 'trace_file': str(db_p)}
		return r
	# @used-by :func:`agent_tools.metrics.summarize_instance()`
	# @used-by :meth:`test_df_harness_s11_wave2b_meta_cov.DfHarnessS11Wave2bMetaCovTests.test_metrics_summarizer_covers_adapters_executors_reviews_and_instances()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_04_metrics_summarizer_opencode_sqlite_mixed_rejection_and_instance_scoping()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_06_r2_cross_instance_and_empty_platform_resolution()`
	# @used-by :meth:`test_opencode_metadata_and_arch.OpenCodeMetadataAndArchTests.test_08_r3_explicit_instance_scoping_and_none_hint()`
	@staticmethod
	def summarize_instance(conversation_id, *, instance=None, platform=None, bindings=None) -> dict:
		from Df.Harness.lib.oc_db import dfh_oc_session_exists_ci
		from agent_tools.runtime import platform_adapter_name
		try:
			found = MetricsSummarizer.__resolve_instance_match(conversation_id, instance, platform)
		except ValueError:
			found = MetricsSummarizer.__resolve_opencode_ci_match(conversation_id, instance, platform)
			if None is found:
				raise
		trace_file = found.get('trace_file')
		if not trace_file or (not Path(trace_file).is_file()):
			raise ValueError(f"Native trace file unavailable for {found['id']} / {conversation_id}: {found['system_paths']}")
		is_oc = 'opencode' == platform_adapter_name(found['platform'])
		canon_cid = (dfh_oc_session_exists_ci(Path(trace_file), conversation_id) or conversation_id) if is_oc else conversation_id
		r = MetricsSummarizer([Path(trace_file)], bindings, session_ids=(canon_cid,) if is_oc else None).summarize()
		r['instance'] = {'id': found['id'], 'platform': found['platform'], 'enabled': found['enabled'], 'backend_dir': found['backend_dir'], 'trace_file': trace_file, 'system_paths': found['system_paths']}
		return r
	# 2026-12-14 "Forward storage_root through MetricsSummarizer and platform adapter facades": https://github.com/dmitry-ai/harness/issues/719
	# @used-by :func:`agent_tools.metrics.verify_native_proof()`
	# @used-by :meth:`test_df_harness_s11_wave2b_meta_cov.DfHarnessS11Wave2bMetaCovTests.test_metrics_summarizer_covers_adapters_executors_reviews_and_instances()`
	# @used-by :meth:`test_metrics_storage_root_forwarding.MetricsStorageRootForwardingTests.test_02_platform_adapter_facades_forward_storage_root_and_omit_blank()`
	# @used-by :meth:`test_opencode_review_and_title.OpenCodeReviewAndTitleTests.test_02_review_prover_and_proof_verifier_roundtrip_and_isolation()`
	# @used-by :meth:`test_opencode_review_and_title.OpenCodeReviewAndTitleTests.test_05_review_prover_digest_invariance_and_completion_hardening()`
	@staticmethod
	def verify_native_proof(root, native, package=None, *, storage_root=None):
		from agent_tools.platforms import adapter
		if not isinstance(native, dict) or not native.get('surface'):
			raise ValueError('Native review proof must declare its actual surface')
		kw = {'storage_root': storage_root} if None is not storage_root and str(storage_root).strip() else {}
		return adapter(surface=native.get('surface')).verify_native_proof(root, native, package=package, **kw)
	# @used-by :func:`agent_tools.metrics.wire_fields()`
	# @used-by :meth:`test_df_harness_s11_wave2b_meta_cov.DfHarnessS11Wave2bMetaCovTests.test_metrics_summarizer_covers_adapters_executors_reviews_and_instances()`
	@staticmethod
	def wire_fields(data):
		from agent_tools.platforms.antigravity import wire_fields as decode
		return decode(data)
