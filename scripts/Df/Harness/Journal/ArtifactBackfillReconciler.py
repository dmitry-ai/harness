# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Implement transactional ArtifactBackfillReconciler and journal-backfill-artifacts CLI": https://github.com/dmitry-ai/harness/issues/792
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Core.Codec.FileUriCodec import FileUriCodec
from Df.Harness.Artifact.DeliverableEnvelopeCodec import DeliverableEnvelopeCodec
from Df.Harness.Artifact.TurnArtifactDescriptor import TurnArtifactDescriptor
from Df.Harness.Gate.EphemeralArtifactLinkSpecification import EphemeralArtifactLinkSpecification
from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
from Df.Harness.Grounding.HeadingNumberingEvaluator import HeadingNumberingEvaluator
from Df.Harness.Grounding.ResponseAuditor import ResponseAuditor
from Df.Harness.Grounding.ScatterBannerAuditor import ScatterBannerAuditor
from Df.Harness.Journal.Publisher import Publisher
from Df.Harness.Meta.Blocks import Blocks
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
from Df.Harness.Platform.Antigravity.TurnArtifactAdapter import TurnArtifactAdapter as AgTurnArtifactAdapter
from Df.Harness.lib.admission_ops import dfh_admission_binding, dfh_capture_admission, dfh_verify_admission
from Df.Harness.lib.artifact_envelope_ops import dfh_has_artifact_envelope
from Df.Harness.lib.completion_core import dfh_hash, dfh_journal_dir, dfh_native_scan, dfh_turn_lock, dfh_turns_folder
from Df.Harness.lib.completion_links import dfh_response_link_issues
from Df.Harness.lib.journal_core import dfh_digest, dfh_journal_pair_dirs, dfh_state_dir, dfh_step_file
from Df.Harness.lib.path_resolve import dfh_load_registry
from Df.Harness.lib.path_schema import dfh_canonicalize_root_dir
from Df.Harness.lib.storage import dfh_data_dir_for, dfh_locked, dfh_replace_bytes
from Df.Harness.lib.trace_common import dfh_read_jsonl_objects
import json
import re
_BRAIN_SEG_RE = re.compile(r'^(.*?/brain)/([a-f0-9-]{36})/(.+)$', re.IGNORECASE)
_HEADER_KEY_ORDER = ('Time', 'Issue', 'Issues', 'Lite Override', 'Project', 'Journal', 'Agent', 'Clarifications', 'Artifacts', 'Trace')
_OPENCODE_SEG_RE = re.compile(r'^.*?/\.opencode/(?:(?:plans|artifacts)/)?(.+)$', re.IGNORECASE)
class ArtifactBackfillReconciler:
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_journal_backfill_artifacts()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_01_dry_run_and_live_backfill_prepared_turn_then_journal_sync_delivers()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_02_backfill_delivered_turn_and_unrecoverable_legacy_step()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_04_idempotence_rollback_on_failure_and_cli_handler()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_05_rollback_prunes_new_admission_toctou_and_already_inline_idempotence()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_06_multistep_backfill_preserves_canonical_first_step_response_file()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_07_backend_override_all_plan_scan_codex_opencode_and_masked_metadata_fallback()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_08_codex_end_step_and_backend_guard_and_opencode_empty_db_no_disk_fallback()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_09_codex_task_started_positive_recovery_with_blank_line_and_backend_precedence()`
	# @used-by :meth:`test_artifact_backfill_trace_loader.ArtifactBackfillTraceLoaderTests.test_load_ag_rows_delegates_to_dfh_load_disk_index()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_04_plan_deliverable_backfill_and_hook_transitive_budgets_use_aspect_policy()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_05_multi_turn_aspect_policy_propagates_across_all_six_consumers_without_cross_chat_leak()`
	# @used-by :meth:`test_table_permission_o1_lazy_consumers.TablePermissionO1LazyConsumersTests.test_03_all_five_completion_and_grounding_consumers_skip_policy_lookup_on_table_free_text()`
	def __init__(self, project_root: str | Path, *, step: int | None=None, conversation: str | None=None, all_steps: bool=False, dry_run: bool=False, platform: str | None=None, backend: Any=None, journal_directory: Any=None) -> None:
		self.__root, self.__step, self.__all_steps, self.__dry_run = (dfh_canonicalize_root_dir(project_root, dfh_load_registry()), step, bool(all_steps), bool(dry_run))
		self.__conversation = str(conversation).strip() if conversation else None
		self.__platform = str(platform).strip().lower() if platform else None
		self.__backend, self.__journal_directory = (Path(backend) if None is not backend else None, journal_directory)
	# @used-by :meth:`ArtifactBackfillReconciler.__commit_locked()`
	def __apply_backfill_writes(self, ctx: dict[str, Any], full_text: str, created: list[Path]) -> tuple[dict[str, Any] | None, Path | None]:
		jdir, group_file, state_file = (ctx['jdir'], ctx['group_file'], ctx['state_file'])
		group, state = (self.__read_json_dict(group_file), self.__read_json_dict(state_file))
		old_adm = (group or {}).get('admission') or ((state or {}).get('prepared') or {}).get('admission')
		old_adm_file = Path(old_adm['file']) if isinstance(old_adm, dict) and isinstance(old_adm.get('file'), str) else None
		new_adm = self.__publish_group_backfill(jdir, group, full_text, old_adm, ctx['turn_key'], created) if None is not group_file and isinstance(group, dict) else (dfh_replace_bytes(ctx['res_file'], full_text.encode('utf-8')) and None)
		if None is not state_file and isinstance(state, dict):
			g_steps = (group or {}).get('steps') or ()
			canon_res = dfh_step_file(dfh_journal_pair_dirs(jdir)[1], g_steps[0], directory=jdir) if g_steps else ctx['res_file']
			self.__update_turn_state(state_file, state, canon_res, full_text, group_file, new_adm)
		return (new_adm, old_adm_file)
	# 2026-12-22 "Honor explicit SCOPE-1 Markdown table permission across DOC-4 gates": https://github.com/dmitry-ai/harness/issues/831
	# 2026-12-22 "Preserve SCOPE-1 Markdown table permission across multi-turn follow-ups in the same conversation": https://github.com/dmitry-ai/harness/issues/832
	# 2026-12-23 "Migrate DOC-4 consumers to TurnAspectPolicy and retire MarkdownTablePermissionSpecification": https://github.com/dmitry-ai/harness/issues/855
	# @used-by :meth:`ArtifactBackfillReconciler.__finalize_built_step()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_04_plan_deliverable_backfill_and_hook_transitive_budgets_use_aspect_policy()`
	# @used-by :meth:`test_scope1_markdown_table_permission.Scope1MarkdownTablePermissionTests.test_05_multi_turn_aspect_policy_propagates_across_all_six_consumers_without_cross_chat_leak()`
	# @used-by :meth:`test_table_permission_o1_lazy_consumers.TablePermissionO1LazyConsumersTests.test_03_all_five_completion_and_grounding_consumers_skip_policy_lookup_on_table_free_text()`
	def __audit_composite(self, composite_text: str, ctx: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.lib.grounding_md import dfh_find_markdown_table_lines
		from agent_tools.arch.evaluator import evaluate_response_architecture
		h_chk, state = (HeadingNumberingEvaluator(composite_text).evaluate(), ctx.get('state') if isinstance(ctx.get('state'), dict) else None)
		reqs = list((state or {}).get('requests') or ())
		eff_turn = {**({'conversation_id': ctx.get('conversation_id'), 'start_step': ctx.get('start_step'), 'status': 'delivered', 'requests': reqs} if None is state else state), **({'status': 'delivered'} if not (state or {}).get('status') else {}), **({'start_step': ctx['start_step']} if None is not ctx.get('start_step') and None is (state or {}).get('start_step') and None is (state or {}).get('native_start_step') else {})}
		native_ctx = {'conversation_id': ctx.get('conversation_id'), 'platform': ctx.get('platform'), 'source_file': str(ctx['transcript_path']) if ctx.get('transcript_path') else ''}
		allow_tables = bool(dfh_find_markdown_table_lines(composite_text)) and StageAdapter.allows_aspect_for_turn('doc4.markdown_table', 'chat_reply', root=self.__root, conversation_id=ctx.get('conversation_id'), turn_key=ctx.get('turn_key'), turn_state=state)
		errs = [*PlanDeliverableSpecification.markdown_slop_issues(composite_text, allow_markdown_tables=allow_tables), *(list(h_chk.get('violations') or ()) if not h_chk.get('verified', True) else ()), *dfh_response_link_issues(self.__root, composite_text, response_path=ctx['res_file']), *EphemeralArtifactLinkSpecification.violations(composite_text), *ScatterBannerAuditor(composite_text).audit(), *ResponseAuditor(self.__root, composite_text, reqs, turn=eff_turn, native=native_ctx, turn_state=state, skip_df_analysis=True).validate()]
		return (list(dict.fromkeys(errs)), evaluate_response_architecture(self.__root, None, composite_text, blocked_report=False, conversation_id=ctx['conversation_id'], turn_state=state))
	# @used-by :meth:`ArtifactBackfillReconciler.__finalize_built_step()`
	@staticmethod
	def __build_header(header: dict[str, Any] | None, artifacts_meta: list[dict[str, Any]]) -> dict[str, Any] | None:
		art_block = Blocks.build_artifacts(None, artifacts=artifacts_meta)
		merged = {**header, 'Artifacts': art_block} if isinstance(header, dict) and art_block else None
		return {k: merged[k] for k in (*_HEADER_KEY_ORDER, *merged) if k in merged} if None is not merged else header
	# @used-by :meth:`ArtifactBackfillReconciler.__reconstruct_non_ag()`
	def __codex_jsonl_artifacts(self, ctx: dict[str, Any], cid: str | None) -> list[dict[str, Any]]:
		from Df.Harness.Platform.Codex.TurnArtifactAdapter import TurnArtifactAdapter as CodexTurnArtifactAdapter
		be_tx = self.__backend if None is not self.__backend and self.__backend.is_file() else (next(self.__backend.rglob(f'*{cid}*.jsonl'), None) if None is not self.__backend and self.__backend.is_dir() and cid else None)
		tx_p = be_tx if None is not be_tx and be_tx.is_file() else (Path(ctx['transcript_path']) if ctx['transcript_path'] else None)
		c_rows = self.__read_indexed_jsonl(tx_p) if None is not tx_p and tx_p.is_file() else None
		return CodexTurnArtifactAdapter.extract_turn_artifacts(ctx['raw_chat'], chat_body=ctx['raw_chat'], conversation_id=cid or '', end_step=self.__resolve_codex_end_step(c_rows, ctx['start_step'], ctx['state']), rows=c_rows, start_step=ctx['start_step'])
	# @used-by :meth:`ArtifactBackfillReconciler.__commit_step()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_05_rollback_prunes_new_admission_toctou_and_already_inline_idempotence()`
	def __commit_locked(self, ctx: dict[str, Any], full_text: str) -> dict[str, Any] | None:
		if not ctx['res_file'].is_file() or ctx['res_file'].read_bytes() != ctx['orig_res_bytes']:
			raise RuntimeError('Journal step file changed concurrently during backfill')
		res_dir, live_grp = (dfh_journal_pair_dirs(ctx['jdir'])[1], self.__read_json_dict(ctx['group_file']))
		step_files = [dfh_step_file(res_dir, st, directory=ctx['jdir']) for st in ((live_grp or {}).get('steps') or ())]
		snaps = {p: p.read_bytes() if p.exists() else None for p in dict.fromkeys([p for p in (ctx['res_file'], *step_files, ctx['group_file'], ctx['state_file']) if None is not p])}
		created: list[Path] = []
		try:
			new_adm, old_adm_file = self.__apply_backfill_writes(ctx, full_text, created)
		except Exception:
			self.__restore_snapshots(snaps, created)
			raise
		new_adm_file = Path(new_adm['file']) if isinstance(new_adm, dict) and isinstance(new_adm.get('file'), str) else None
		if None is not old_adm_file and old_adm_file.is_file() and (None is new_adm_file or old_adm_file.resolve() != new_adm_file.resolve()):
			old_adm_file.unlink(missing_ok=True)
		return new_adm
	# @used-by :meth:`ArtifactBackfillReconciler.__finalize_built_step()`
	def __commit_step(self, ctx: dict[str, Any], full_text: str) -> dict[str, Any] | None:
		lock_path = dfh_turn_lock(self.__root, ctx['turn_key'] or f"backfill-step-{ctx['step']}") if None is not ctx['group_file'] else dfh_state_dir(ctx['jdir']) / 'writer.lock'
		with dfh_locked(lock_path):
			r = self.__commit_locked(ctx, full_text)
		return r
	# @used-by :meth:`ArtifactBackfillReconciler.__reconstruct_artifacts()`
	# @used-by :meth:`ArtifactBackfillReconciler.__reconstruct_non_ag()`
	@classmethod
	def __fallback_disk_artifacts(cls, raw_chat: str, cid: str | None, platform: str) -> list[dict[str, Any]]:
		out, seen = ([], set())
		for raw_uri in EphemeralArtifactLinkSpecification.extract_ephemeral_uris(raw_chat or ''):
			uri = raw_uri.split('#', 1)[0].split('?', 1)[0]
			raw_path = FileUriCodec.decode_file_uri(uri).replace('\\', '/')
			seg = _OPENCODE_SEG_RE.match(raw_path) if 'opencode' == platform else _BRAIN_SEG_RE.match(raw_path)
			if None is seg or ('opencode' != platform and cid and seg.group(2).lower() != cid.lower()):
				continue
			cand, key, sidecar = (Path(raw_path), raw_path.lower(), cls.__read_json_dict(Path(f'{raw_path}.metadata.json')))
			if key not in seen and cand.is_file() and (None is sidecar or False is not sidecar.get('userFacing')):
				seen.add(key)
				out.append(TurnArtifactDescriptor(artifact_id=seg.group(1) if 'opencode' == platform else seg.group(3), backfilled=True, content=cand.read_text(encoding='utf-8', errors='replace'), platform=platform, source_path=raw_path, source_uri=uri).to_dict())
		return out
	# @used-by :meth:`ArtifactBackfillReconciler.__process_step()`
	def __finalize_built_step(self, step: int, ctx: dict[str, Any], built: dict[str, Any]) -> dict[str, Any]:
		meta = list(built['artifacts_meta'])
		new_hdr = self.__build_header(ctx['header'], meta)
		full_text = HeaderRenderer(new_hdr).render() + built['composite_text'] if isinstance(new_hdr, dict) else built['composite_text']
		struct_errs, arch_tel = self.__audit_composite(built['composite_text'], ctx)
		if struct_errs:
			r: dict[str, Any] = {'arch_telemetry': arch_tel, 'artifacts': meta, 'step': step, 'status': 'structural_error', 'structural_issues': struct_errs, 'valid': False}
		else:
			adm = None if self.__dry_run else self.__commit_step(ctx, full_text)
			r = {'admission': adm, 'anchors': [m.get('anchor') for m in meta], 'arch_telemetry': arch_tel, 'artifacts': meta, 'rewritten_uris': [u for m in meta for u in (m.get('rewritten_uris') or ())], 'step': step, 'status': 'dry_run_ready' if self.__dry_run else 'backfilled', 'structural_issues': [], 'valid': True}
		return r
	# @used-by :meth:`ArtifactBackfillReconciler.__resolve_step_context()`
	@classmethod
	def __find_matching_json(cls, folder: Path, direct_name: str | None, predicate) -> tuple[Path | None, dict[str, Any] | None]:
		cand = folder / direct_name if direct_name else None
		direct = cls.__read_json_dict(cand)
		r: tuple[Path | None, dict[str, Any] | None] = (cand, direct) if None is not direct else (None, None)
		if None is direct and folder.is_dir():
			r = next(((fp, obj) for fp in sorted(folder.glob('*.json')) if None is not (obj := cls.__read_json_dict(fp)) and predicate(fp, obj)), (None, None))
		return r
	# @used-by :meth:`ArtifactBackfillReconciler.__reconstruct_artifacts()`
	def __infer_brain_dir(self, transcript_path: str | None, raw_chat: str, cid: str | None) -> Path | None:
		r: Path | None = None
		if None is not self.__backend:
			r = self.__backend if 'brain' == self.__backend.name.lower() else (self.__backend / 'brain' if (self.__backend / 'brain').is_dir() else self.__backend)
		elif transcript_path:
			parts = Path(transcript_path).resolve().parts
			low = [p.lower() for p in parts]
			r = Path(*parts[:low.index('brain') + 1]) if 'brain' in low else None
		if None is r:
			segs = (_BRAIN_SEG_RE.match(FileUriCodec.decode_file_uri(u.split('#', 1)[0]).replace('\\', '/')) for u in EphemeralArtifactLinkSpecification.extract_ephemeral_uris(raw_chat or ''))
			r = next((Path(s.group(1)) for s in segs if None is not s and ((not cid) or s.group(2).lower() == cid.lower())), None)
		return r
	# 2026-12-22 "Delegate ArtifactBackfillReconciler trace-index loading to dfh_load_disk_index": https://github.com/dmitry-ai/harness/issues/836
	# @used-by :meth:`ArtifactBackfillReconciler.__reconstruct_artifacts()`
	# @used-by :meth:`test_artifact_backfill_trace_loader.ArtifactBackfillTraceLoaderTests.test_load_ag_rows_delegates_to_dfh_load_disk_index()`
	def __load_ag_rows(self, cid: str | None, transcript_path: str | None, brain_dir: Path | None) -> list[dict[str, Any]]:
		from Df.Harness.lib.hook_trace_cache import dfh_load_disk_index
		data = dfh_load_disk_index(dfh_turns_folder(self.__root) / f'{cid}-trace-index.json') if cid else None
		rows = [item for item in (data or {}).get('rows') or () if isinstance(item, dict)]
		if not rows:
			cands = ([Path(transcript_path)] if transcript_path else []) + ([brain_dir / cid / '.system_generated/logs/transcript_full.jsonl'] if None is not brain_dir and cid else [])
			tx_p = next((p for p in cands if p.is_file()), None)
			rows = list(dfh_read_jsonl_objects(tx_p)) if None is not tx_p else []
		return rows
	# @used-by :meth:`ArtifactBackfillReconciler.run()`
	def __process_step(self, jdir: Path, step: int) -> dict[str, Any]:
		ctx = self.__resolve_step_context(jdir, step)
		if 'ready' != ctx['status']:
			r: dict[str, Any] = {'step': step, 'status': ctx['status'], 'valid': 'already_backfilled' == ctx['status']}
		else:
			arts = self.__reconstruct_artifacts(ctx)
			built = DeliverableEnvelopeCodec.build(ctx['raw_chat'], arts, backfilled=True) if arts else None
			if not arts:
				r = {'step': step, 'status': 'unrecoverable_ephemeral_artifact', 'valid': False}
			elif not (built or {}).get('artifacts_meta'):
				r = {'step': step, 'status': 'already_inline', 'valid': True}
			else:
				r = self.__finalize_built_step(step, ctx, built)
		return r
	# @used-by :meth:`ArtifactBackfillReconciler.__apply_backfill_writes()`
	def __publish_group_backfill(self, jdir: Path, group: dict[str, Any], full_text: str, old_adm: Any, tk: str | None, created: list[Path]) -> dict[str, Any]:
		reqs, req_ids, token = (list(group['requests']), group.get('request_ids'), str(group['turn']))
		ident = dfh_admission_binding(jdir, reqs, full_text, token, req_ids)
		old_sha = old_adm.get('sha256') if isinstance(old_adm, dict) and isinstance(old_adm.get('sha256'), str) else None
		adm_dir = dfh_data_dir_for(jdir) / 'publication-admissions'
		pre_adm = {p.resolve() for p in adm_dir.glob('*.json')} if adm_dir.is_dir() else set()
		cap = dfh_capture_admission([self.__root, jdir], reqs, full_text, ident, extra_fields={'historical_artifact_backfill': True, **({'previous_admission_sha256': old_sha} if old_sha else {})})
		new_p = Path(cap.reference['file']).resolve()
		if new_p not in pre_adm:
			created.append(new_p)
		dfh_verify_admission(cap.reference, ident)
		Publisher(jdir, reqs, full_text, token, req_ids, admission=cap, allow_backfill=True, reserved_turn_key=tk).run()
		return dict(cap.reference)
	# @used-by :meth:`ArtifactBackfillReconciler.__codex_jsonl_artifacts()`
	@staticmethod
	def __read_indexed_jsonl(path: Path) -> list[tuple[int, dict[str, Any]]]:
		r: list[tuple[int, dict[str, Any]]] = []
		for idx, line in enumerate(path.read_text(encoding='utf-8', errors='replace').splitlines()):
			try:
				obj = json.loads(line) if line.strip() else None
			except ValueError:
				obj = None
			if isinstance(obj, dict):
				r.append((idx, obj))
		return r
	# @used-by :meth:`ArtifactBackfillReconciler.__apply_backfill_writes()`
	# @used-by :meth:`ArtifactBackfillReconciler.__commit_locked()`
	# @used-by :meth:`ArtifactBackfillReconciler.__fallback_disk_artifacts()`
	# @used-by :meth:`ArtifactBackfillReconciler.__find_matching_json()`
	@staticmethod
	def __read_json_dict(path: Path | None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if None is not path and path.is_file():
			try:
				obj = json.loads(path.read_text(encoding='utf-8'))
				r = obj if isinstance(obj, dict) else None
			except (OSError, ValueError):
				pass
		return r
	# @used-by :meth:`ArtifactBackfillReconciler.__process_step()`
	def __reconstruct_artifacts(self, ctx: dict[str, Any]) -> list[dict[str, Any]]:
		cid, plat = (ctx['conversation_id'], ctx['platform'])
		if 'antigravity' != plat:
			r = self.__reconstruct_non_ag(ctx, cid, plat)
		else:
			brain_dir = self.__infer_brain_dir(ctx['transcript_path'], ctx['raw_chat'], cid)
			rows = self.__load_ag_rows(cid, ctx['transcript_path'], brain_dir)
			r = AgTurnArtifactAdapter.extract_turn_artifacts(rows, brain_dir=brain_dir, chat_body=ctx['raw_chat'], conversation_id=cid, end_step=self.__resolve_ag_end_step(rows, ctx['start_step'], ctx['state']), start_step=ctx['start_step']) if rows and cid else (self.__fallback_disk_artifacts(ctx['raw_chat'], cid, plat) if not rows else [])
		return r
	# @used-by :meth:`ArtifactBackfillReconciler.__reconstruct_artifacts()`
	def __reconstruct_non_ag(self, ctx: dict[str, Any], cid: str | None, plat: str) -> list[dict[str, Any]]:
		r: list[dict[str, Any]] = []
		if 'codex' == plat:
			scanned, cdx_arts = self.__scan_native_artifacts(cid, ctx['start_step'], 'codex')
			r = cdx_arts if scanned else self.__codex_jsonl_artifacts(ctx, cid)
		elif 'opencode' == plat:
			scanned, oc_arts = self.__scan_native_artifacts(cid, ctx['start_step'], 'opencode')
			r = oc_arts if scanned else self.__fallback_disk_artifacts(ctx['raw_chat'], cid, 'opencode')
		return r
	# @used-by :meth:`ArtifactBackfillReconciler.__reconstruct_artifacts()`
	@staticmethod
	def __resolve_ag_end_step(rows: list[dict[str, Any]], start_step: int, state: dict[str, Any] | None) -> int | None:
		cand = ((state or {}).get('delivery') or {}).get('final_step') if isinstance(state, dict) else None
		nxt = () if isinstance(cand, int) else sorted((int(row['step_index']) for row in rows if 'USER_INPUT' == row.get('type') and isinstance(row.get('step_index'), int) and row['step_index'] > start_step))
		return cand if isinstance(cand, int) else (nxt[0] - 1 if nxt else None)
	# @used-by :meth:`ArtifactBackfillReconciler.__codex_jsonl_artifacts()`
	@staticmethod
	def __resolve_codex_end_step(rows: list[tuple[int, dict[str, Any]]] | None, start_step: int, state: dict[str, Any] | None) -> int | None:
		cand = ((state or {}).get('delivery') or {}).get('final_step') if isinstance(state, dict) else None
		if isinstance(cand, int):
			r: int | None = cand
		else:
			ev_types = ('task_started', 'task_complete', 'turn_aborted')
			framed = any(('event_msg' == obj.get('type') and (obj.get('payload') or {}).get('type') in ev_types for _, obj in (rows or ())))
			bounds = [idx if (obj.get('payload') or {}).get('type') in ('task_complete', 'turn_aborted') else idx - 1 for idx, obj in (rows or ()) if idx > start_step and 'event_msg' == obj.get('type') and (obj.get('payload') or {}).get('type') in ev_types] if framed else [idx - 1 for idx, obj in (rows or ()) if idx > start_step and (('response_item' == obj.get('type') and 'user' == (obj.get('payload') or {}).get('role')) or ('event_msg' == obj.get('type') and 'user_message' == (obj.get('payload') or {}).get('type')))]
			r = min(bounds) if bounds else None
		return r
	# @used-by :meth:`ArtifactBackfillReconciler.__process_step()`
	def __resolve_step_context(self, jdir: Path, step: int) -> dict[str, Any]:
		res_file = dfh_step_file(dfh_journal_pair_dirs(jdir)[1], step, directory=jdir)
		if 1 > step or (not res_file.is_file()):
			r: dict[str, Any] = {'status': 'not_found'}
		else:
			orig_bytes = res_file.read_bytes()
			header, raw_chat = HeaderRenderer.extract_leading(orig_bytes.decode('utf-8'))
			if dfh_has_artifact_envelope(raw_chat):
				r = {'status': 'already_backfilled'}
			else:
				trace = (header or {}).get('Trace') or {}
				turn_h = trace.get('Turn') or {}
				tk_h = str(turn_h.get('Key') or '').strip() or None
				state_file, state = self.__find_matching_json(dfh_turns_folder(self.__root), f'{tk_h}.json' if tk_h else None, lambda fp, o: bool(re.fullmatch('[0-9a-f]{40}', fp.stem)) and step in ((o.get('prepared') or {}).get('journal_steps') or ()))
				tk = tk_h or str((state or {}).get('key') or '').strip() or None
				group_file, group = self.__find_matching_json(dfh_state_dir(jdir) / 'answer-groups', f'native-{tk}.json' if tk else None, lambda _fp, o: step in (o.get('steps') or ()))
				g_turn = str((group or {}).get('turn') or '')
				r = {'conversation_id': str(trace.get('Conversation ID') or (state or {}).get('conversation_id') or '').strip() or None, 'group': group, 'group_file': group_file, 'header': header, 'jdir': jdir, 'orig_res_bytes': orig_bytes, 'platform': self.__platform or str((state or {}).get('platform') or ((header or {}).get('Agent') or {}).get('System') or 'antigravity').strip().lower(), 'raw_chat': raw_chat, 'res_file': res_file, 'start_step': int(turn_h.get('Start Step', (state or {}).get('native_start_step') or 0)), 'state': state, 'state_file': state_file, 'status': 'ready', 'step': step, 'transcript_path': str(trace.get('Transcript') or '').strip() or None, 'turn_key': tk or (g_turn[7:] if g_turn.startswith('native-') else None)}
		return r
	# @used-by :meth:`ArtifactBackfillReconciler.run()`
	def __resolve_target_steps(self, jdir: Path) -> list[int]:
		if None is not self.__step:
			r = [int(self.__step)]
		else:
			req_dir, res_dir = dfh_journal_pair_dirs(jdir)
			steps: list[int] = []
			for fp in sorted(res_dir.glob('**/*.md') if res_dir.is_dir() else ()):
				if not fp.stem.isdigit():
					continue
				st_num = int(fp.stem)
				header, raw_chat = HeaderRenderer.extract_leading(fp.read_text(encoding='utf-8', errors='replace'))
				cid = str(((header or {}).get('Trace') or {}).get('Conversation ID') or '').strip()
				if (self.__conversation and cid == self.__conversation) or (self.__all_steps and self.__step_matches_all(jdir, req_dir, st_num, raw_chat)):
					steps.append(st_num)
			r = sorted(set(steps))
		return r
	# @used-by :meth:`ArtifactBackfillReconciler.__commit_locked()`
	@staticmethod
	def __restore_snapshots(snaps: dict[Path, bytes | None], created: list[Path]) -> None:
		for path, raw in snaps.items():
			path.unlink(missing_ok=True) if None is raw else dfh_replace_bytes(path, raw)
		for path in created:
			path.unlink(missing_ok=True)
	# @used-by :meth:`ArtifactBackfillReconciler.__reconstruct_non_ag()`
	def __scan_native_artifacts(self, cid: str | None, start_step: int, plat: str) -> tuple[bool, list[dict[str, Any]]]:
		r: tuple[bool, list[dict[str, Any]]] = (False, [])
		if cid:
			try:
				nat = dfh_native_scan(self.__root, cid, backend=self.__backend, platform=plat)
				t_match = next((t for t in (nat.get('turns') or ()) if t.get('start_step') == start_step), None)
				r = (True, list((t_match or {}).get('turn_artifacts') or ()))
			except (OSError, RuntimeError, ValueError):
				pass
		return r
	# @used-by :meth:`ArtifactBackfillReconciler.__resolve_target_steps()`
	@staticmethod
	def __step_matches_all(jdir: Path, req_dir: Path, st_num: int, raw_chat: str) -> bool:
		if dfh_has_artifact_envelope(raw_chat):
			r = False
		elif EphemeralArtifactLinkSpecification.extract_ephemeral_uris(raw_chat):
			r = True
		else:
			req_f = dfh_step_file(req_dir, st_num, directory=jdir)
			req_txt = req_f.read_text(encoding='utf-8', errors='replace') if req_f.is_file() else ''
			r = bool(req_txt) and (not PlanDeliverableSpecification.evaluate({'requests': [{'text': req_txt}]}, raw_chat)['verified'])
		return r
	# @used-by :meth:`ArtifactBackfillReconciler.__apply_backfill_writes()`
	@staticmethod
	def __update_turn_state(state_file: Path, state: dict[str, Any], canon_res: Path, full_text: str, group_file: Path | None, new_adm: dict[str, Any] | None) -> None:
		new_sha = dfh_digest(full_text.encode('utf-8'))
		grp_sha = dfh_hash(group_file.read_bytes()) if None is not group_file and group_file.is_file() else None
		for rec in (state.get(k) for k in ('prepared', 'delivery', 'journal_record') if isinstance(state.get(k), dict)):
			rec.update({'response_file': str(canon_res), 'response_sha256': new_sha, **({'group_sha256': grp_sha} if None is not grp_sha else {}), **({'admission': dict(new_adm)} if None is not new_adm else {})})
		dfh_replace_bytes(state_file, json.dumps(state, ensure_ascii=False, indent=2).encode('utf-8'))
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_journal_backfill_artifacts()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_01_dry_run_and_live_backfill_prepared_turn_then_journal_sync_delivers()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_02_backfill_delivered_turn_and_unrecoverable_legacy_step()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_04_idempotence_rollback_on_failure_and_cli_handler()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_05_rollback_prunes_new_admission_toctou_and_already_inline_idempotence()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_06_multistep_backfill_preserves_canonical_first_step_response_file()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_07_backend_override_all_plan_scan_codex_opencode_and_masked_metadata_fallback()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_08_codex_end_step_and_backend_guard_and_opencode_empty_db_no_disk_fallback()`
	# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_09_codex_task_started_positive_recovery_with_blank_line_and_backend_precedence()`
	def run(self) -> dict[str, Any]:
		jdir = dfh_journal_dir(self.__root, self.__journal_directory)
		targets = self.__resolve_target_steps(jdir)
		results = [self.__process_step(jdir, st) for st in targets]
		return {'dry_run': self.__dry_run, 'journal': str(jdir), 'project_root': str(self.__root), 'results': results, 'targets': targets, 'valid': all((item.get('valid', False) for item in results)) if results else True}
