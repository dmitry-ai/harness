# 2026-12-05 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-05 "Allow child subagent parent binding in Antigravity ReviewProver": https://github.com/dmitry-ai/harness/issues/549
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.lib.ag_inputs import dfh_antigravity_paths, dfh_native_inputs, dfh_require_current_binding, dfh_transcript_path, dfh_workspace_context
from Df.Harness.lib.ag_review_wait import dfh_is_incoming_assignment_row, dfh_resolve_parent_binding_inputs
from Df.Harness.lib.ag_wire import dfh_extract_transcript_user_input
from Df.Harness.lib.request_binding import dfh_same_root
from Df.Harness.lib.runtime_context import CONTEXT_INSTANCE, CONTEXT_PLATFORM
from Df.Harness.lib.runtime_instances import dfh_instance_entry, dfh_platform_adapter_name
from Df.Harness.lib.trace_common import dfh_open_readonly_sqlite, dfh_read_jsonl_objects
import os
import re
import sqlite3
class ParentBindingSpecification:
	__MAX_ANCESTOR_DEPTH = 8
	__UUID_RE = re.compile(r'[a-f0-9-]{36}')
	# @used-by :meth:`Df.Harness.Platform.Antigravity.ReviewProver.ReviewProver.__build_extra_fields()`
	# @used-by :meth:`ParentBindingSpecification.validate_if_present()`
	def __init__(self, root: Path, parent_id: str, *, backend: Path, paths: dict[str, Any], instance: str | None=None, role: str='AA', settings_fn=None) -> None:
		self.__root = Path(root).resolve()
		self.__parent_id = parent_id
		self.__backend = Path(backend)
		self.__paths = paths
		self.__instance = instance
		self.__role = role
		self.__settings_fn = settings_fn
	# @used-by :meth:`ParentBindingSpecification.resolve_inputs()`
	def __ancestor_inputs(self, top_id: str, native_inputs_fn, extract_transcript_fn) -> list:
		top_log = dfh_transcript_path(self.__paths['brain_dir'], top_id)
		top_rows = dfh_read_jsonl_objects(top_log) if top_log.is_file() else []
		return dfh_resolve_parent_binding_inputs(self.__backend, top_id, top_rows, paths=self.__paths, native_inputs_fn=native_inputs_fn, extract_transcript_fn=extract_transcript_fn)
	# @used-by :meth:`ParentBindingSpecification.resolve_inputs()`
	@staticmethod
	def __first_assignment_input(parent_inputs: list, direct_parent_id: str) -> list:
		r: list = []
		for idx, item in enumerate(parent_inputs):
			if isinstance(item, dict) and dfh_is_incoming_assignment_row(idx, item, direct_parent_id):
				content = item.get('content')
				if isinstance(content, str) and content.strip():
					r = [(item.get('step_index', idx), content)]
					break
		return r
	# @used-by :meth:`ParentBindingSpecification.__top_level_ancestor()`
	def __hop_workspace_matches(self, cid: str) -> bool:
		ctxs = dfh_workspace_context(self.__backend, cid, paths=self.__paths, settings_fn=self.__settings_fn)
		return bool(ctxs) and all((dfh_same_root(path_val, self.__root) for _, path_val, _ in ctxs))
	# @used-by :meth:`ParentBindingSpecification.validate_if_present()`
	@staticmethod
	def __is_antigravity_active(platform: str | None, instance: str | None, backend: Path | None, settings_fn) -> tuple[bool, str | None]:
		eff_inst = instance or CONTEXT_INSTANCE.get() or os.environ.get('UPWORK_INSTANCE')
		if None is not backend:
			r: tuple[bool, str | None] = (True, eff_inst)
		else:
			raw_plat = platform or CONTEXT_PLATFORM.get() or os.environ.get('UPWORK_PLATFORM')
			if (not raw_plat) and eff_inst:
				try:
					raw_plat = dfh_instance_entry(eff_inst, include_disabled=True, settings_fn=settings_fn)['platform']
				except ValueError:
					raw_plat = None
			is_ag = bool(raw_plat) and 'antigravity' == dfh_platform_adapter_name(raw_plat, settings_fn=settings_fn)
			r = (is_ag, eff_inst)
		return r
	# @used-by :meth:`ParentBindingSpecification.__top_level_ancestor()`
	# @used-by :meth:`ParentBindingSpecification.validate_if_present()`
	@staticmethod
	def __parent_row(conv_db: Path, cid: str) -> tuple[bool, str]:
		r: tuple[bool, str] = (False, '')
		if conv_db.is_file():
			try:
				with dfh_open_readonly_sqlite(conv_db) as conn:
					row = conn.execute('SELECT parent_conversation_id FROM conversation_summaries WHERE conversation_id=?', (cid,)).fetchone()
				if None is not row:
					r = (True, str(row[0] or '').strip())
			except sqlite3.Error:
				r = (False, '')
		return r
	# @used-by :meth:`ParentBindingSpecification.resolve_inputs()`
	def __top_level_ancestor(self) -> tuple[str | None, str | None]:
		conv_db = Path(self.__paths['conversations_db'])
		exists, direct_pid = self.__parent_row(conv_db, self.__parent_id)
		r: tuple[str | None, str | None] = (None, None)
		if exists and direct_pid and self.__hop_workspace_matches(self.__parent_id):
			seen, cur = ({self.__parent_id}, direct_pid)
			for _ in range(self.__MAX_ANCESTOR_DEPTH):
				if cur in seen:
					break
				seen.add(cur)
				ok, nxt = self.__parent_row(conv_db, cur)
				if not ok:
					break
				if not nxt:
					r = (direct_pid, cur)
					break
				if not self.__hop_workspace_matches(cur):
					break
				cur = nxt
		return r
	# @used-by :meth:`ParentBindingSpecification.verify_parent_binding()`
	def resolve_inputs(self, parent_inputs: list, *, native_inputs_fn=dfh_native_inputs, extract_transcript_fn=dfh_extract_transcript_user_input) -> list:
		direct = dfh_resolve_parent_binding_inputs(self.__backend, self.__parent_id, parent_inputs, paths=self.__paths, native_inputs_fn=native_inputs_fn, extract_transcript_fn=extract_transcript_fn)
		if direct:
			r = direct
		else:
			direct_pid, top_id = self.__top_level_ancestor()
			if None is not top_id and None is not direct_pid:
				top_inputs = self.__ancestor_inputs(top_id, native_inputs_fn, extract_transcript_fn)
				dfh_require_current_binding(self.__root, top_id, backend=self.__backend, instance=self.__instance, inputs=top_inputs, role=self.__role, settings_fn=self.__settings_fn)
				r = self.__first_assignment_input(parent_inputs, direct_pid)
			else:
				r = []
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.__discover_active_session_root()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.resolve_prepare_roots()`
	@classmethod
	def validate_if_present(cls, root: Path, parent_id: str, *, platform: str | None=None, instance: str | None=None, backend: Path | None=None, role: str='ARCH', settings_fn=None) -> None:
		is_ag, eff_inst = cls.__is_antigravity_active(platform, instance, backend, settings_fn)
		if is_ag and isinstance(parent_id, str) and cls.__UUID_RE.fullmatch(parent_id):
			paths = dfh_antigravity_paths(backend=backend, instance=eff_inst, conversation_id=parent_id, settings_fn=settings_fn)
			exists, _ = cls.__parent_row(Path(paths['conversations_db']), parent_id)
			if exists:
				log_p = dfh_transcript_path(paths['brain_dir'], parent_id)
				p_rows = dfh_read_jsonl_objects(log_p) if log_p.is_file() else []
				cls(Path(root).resolve(), parent_id, backend=Path(paths['backend_dir']), paths=paths, instance=paths['instance'] or eff_inst, role=role, settings_fn=settings_fn).verify_parent_binding(p_rows)
	# @used-by :meth:`Df.Harness.Platform.Antigravity.ReviewProver.ReviewProver.__build_extra_fields()`
	# @used-by :meth:`ParentBindingSpecification.validate_if_present()`
	def verify_parent_binding(self, parent_inputs: list, *, until: int | None=None) -> dict:
		inputs = self.resolve_inputs(parent_inputs)
		return dfh_require_current_binding(self.__root, self.__parent_id, backend=self.__backend, instance=self.__instance, inputs=inputs, until=until, role=self.__role, settings_fn=self.__settings_fn)