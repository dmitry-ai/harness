# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.lib.oc_db import dfh_oc_extract_subagent_session_ids, dfh_oc_format_model, dfh_oc_part_output_text, dfh_oc_paths, dfh_oc_session_messages_and_parts
from Df.Harness.lib.trace_review import dfh_finalize_executor_checks
from agent_tools.research import json_data
import hashlib
# 2026-12-12 "Implement OpenCode review provenance and platform adapter modules": https://github.com/dmitry-ai/harness/issues/689
class ExecutorMetadataReader:
	# @used-by :func:`agent_tools.platforms.opencode.native_executor_metadata()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.ReviewProver.ReviewProver.run()`
	# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_04_proof_verifiers_and_executor_metadata_readers_support_strategist_role()`
	def __init__(self, root, conversation_id: str, *, role: str='primary', parent_id: str | None=None, backend=None, instance=None, _ops: dict[str, Any] | None=None) -> None:
		self.__root = root
		self.__conversation_id = conversation_id
		self.__role = role
		self.__parent_id = parent_id
		self.__backend = backend
		self.__instance = instance
		self.__ops = _ops or {}
	# @used-by :meth:`ExecutorMetadataReader.run()`
	@staticmethod
	def __extract_history_and_sources(db_path: Path, session: dict[str, Any], messages: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
		history: list[dict[str, Any]] = []
		sources: list[dict[str, Any]] = []
		for msg in messages:
			if 'assistant' != msg.get('type'):
				continue
			data = msg.get('data') if isinstance(msg.get('data'), dict) else {}
			m_str, e_str = dfh_oc_format_model(data.get('model'))
			if m_str or e_str:
				seq = int(msg.get('seq') or 0)
				history.append({'effort': e_str, 'model': m_str, 'step': seq})
				sources.append({'kind': 'session_message', 'native_file': str(db_path), 'sha256': hashlib.sha256(json_data(data)).hexdigest(), 'step': seq})
		if not history:
			sm, se = dfh_oc_format_model(session.get('model'))
			if sm or se:
				history.append({'effort': se, 'model': sm, 'step': 0})
				sources.append({'kind': 'session_v2', 'native_file': str(db_path), 'sha256': hashlib.sha256(json_data(session)).hexdigest(), 'step': 0})
		return (history, sources)
	# @used-by :meth:`ExecutorMetadataReader.__resolve_child_requested()`
	@classmethod
	def __find_parent_spawn(cls, parent_msgs: list[dict[str, Any]], parent_parts: dict[str, list[dict[str, Any]]], child_id: str) -> tuple[int, str, dict[str, Any]]:
		matches = [(int(msg.get('seq') or 0), cid, inp) for msg in parent_msgs for part in parent_parts.get(str(msg['id']), ()) for cid, inp in (cls.__match_spawn_part(part, child_id),) if None is not inp]
		if not matches:
			raise ValueError('Native OpenCode parent subagent spawn call is not established')
		return matches[0]
	# @used-by :meth:`ExecutorMetadataReader.__find_parent_spawn()`
	@staticmethod
	def __match_spawn_part(part: dict[str, Any], child_id: str) -> tuple[str, dict[str, Any] | None]:
		pdata = part.get('data') if 'tool' == part.get('type') else None
		state = pdata.get('state') if isinstance(pdata, dict) and 'subagent' == pdata.get('name') else None
		r: tuple[str, dict[str, Any] | None] = ('', None)
		if isinstance(state, dict) and 'error' != state.get('status'):
			inp = state.get('input') if isinstance(state.get('input'), dict) else {}
			meta = state.get('metadata') if isinstance(state.get('metadata'), dict) else {}
			blob = '\n'.join((str(meta.get('sessionID') or ''), str(inp.get('sessionID') or ''), dfh_oc_part_output_text(pdata)))
			if child_id in dfh_oc_extract_subagent_session_ids(blob):
				r = (str(part.get('call_id') or ''), inp)
		return r
	# @used-by :meth:`ExecutorMetadataReader.__resolve_child_requested()`
	@staticmethod
	def __parent_model_before(parent_sess: dict[str, Any], parent_msgs: list[dict[str, Any]], before_seq: int) -> tuple[str | None, str | None]:
		m_val, e_val = (None, None)
		for msg in parent_msgs:
			if 'assistant' == msg.get('type') and int(msg.get('seq') or 0) <= before_seq:
				data = msg.get('data') if isinstance(msg.get('data'), dict) else {}
				pm, pe = dfh_oc_format_model(data.get('model'))
				if pm:
					m_val, e_val = (pm, pe)
		return (m_val, e_val) if None is not m_val else dfh_oc_format_model(parent_sess.get('model'))
	# @used-by :meth:`ExecutorMetadataReader.__resolve_child_requested()`
	@staticmethod
	def __parse_model_spec(raw: Any) -> tuple[str | None, str | None]:
		text = str(raw or '').strip()
		if not text:
			r: tuple[str | None, str | None] = (None, None)
		elif '#' not in text:
			r = (text, None)
		else:
			head, var = text.split('#', 1)
			r = (head.strip() or None, var.strip() or None)
		return r
	# @used-by :meth:`ExecutorMetadataReader.run()`
	def __resolve_child_requested(self, db_path: Path, session: dict[str, Any]) -> dict[str, Any]:
		if not self.__parent_id or session.get('parent_id') != self.__parent_id or self.__parent_id == self.__conversation_id:
			raise ValueError('Native OpenCode parent/child relationship required for AA/AF/ARCH metadata')
		p_sess, p_msgs, p_parts = dfh_oc_session_messages_and_parts(db_path, self.__parent_id)
		seq, call_id, inp = self.__find_parent_spawn(p_msgs, p_parts, self.__conversation_id)
		exp_model, exp_effort = self.__parse_model_spec(inp.get('model'))
		par_model, par_effort = self.__parent_model_before(p_sess, p_msgs, seq)
		model = exp_model or par_model
		effort = exp_effort if None is not exp_effort else (par_effort if model == par_model else None)
		sel = 'explicit-parent-spawn' if exp_model or exp_effort else 'inherit'
		return {'effort': effort, 'model': model, 'selection': sel, 'source': {'call_id': call_id, 'kind': 'subagent', 'native_file': str(db_path), 'step': seq}}
	# @used-by :meth:`ExecutorMetadataReader.run()`
	@staticmethod
	def __resolve_primary_requested(db_path: Path, session: dict[str, Any], messages: list[dict[str, Any]]) -> dict[str, Any]:
		r: dict[str, Any] = {'effort': None, 'model': None, 'selection': 'unavailable', 'source': None}
		for msg in reversed(messages):
			if 'user' != msg.get('type'):
				continue
			meta = (msg.get('data') or {}).get('metadata') if isinstance(msg.get('data'), dict) else None
			rm, re_val = dfh_oc_format_model((meta or {}).get('model') if isinstance(meta, dict) else None)
			if rm or re_val:
				r = {'effort': re_val, 'model': rm, 'selection': 'native-session-selection', 'source': {'kind': 'session_message', 'native_file': str(db_path), 'step': int(msg.get('seq') or 0)}}
				break
		if 'unavailable' == r['selection']:
			sm, se = dfh_oc_format_model(session.get('model'))
			if sm or se:
				r = {'effort': se, 'model': sm, 'selection': 'native-session-selection', 'source': {'kind': 'session_v2', 'native_file': str(db_path), 'step': 0}}
		return r
	# @used-by :func:`agent_tools.platforms.opencode.native_executor_metadata()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.ReviewProver.ReviewProver.run()`
	# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_04_proof_verifiers_and_executor_metadata_readers_support_strategist_role()`
	def run(self) -> dict[str, Any]:
		# 2026-12-22 "Implement StrategistTracePolicy and cross-platform arch-pivot-input provenance": https://github.com/dmitry-ai/harness/issues/824
		# 2026-12-23 "Remove POLICY subagent role from pre-tool gates and provenance provers": https://github.com/dmitry-ai/harness/issues/856
		if self.__role not in ('primary', 'AA', 'AF', 'ARCH', 'STRATEGIST'):
			raise ValueError('Unknown executor role')
		paths = dfh_oc_paths(self.__backend, instance=self.__instance, conversation_id=self.__conversation_id, settings_fn=self.__ops.get('settings'))
		db_path = Path(paths['db_path']).resolve()
		session, messages, _ = dfh_oc_session_messages_and_parts(db_path, self.__conversation_id)
		history, sources = self.__extract_history_and_sources(db_path, session, messages)
		observed = {key: history[-1].get(key) if history else None for key in ('model', 'effort')}
		requested = self.__resolve_primary_requested(db_path, session, messages) if 'primary' == self.__role else self.__resolve_child_requested(db_path, session)
		return dfh_finalize_executor_checks('opencode-ui', self.__role, self.__conversation_id, self.__parent_id, requested, observed, history, sources, 'Native OpenCode session_message reports observed model/variant; server execution internals are not inferred')
