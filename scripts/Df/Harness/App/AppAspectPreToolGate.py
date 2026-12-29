# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
from __future__ import annotations
from collections.abc import Mapping, Sequence
from contextlib import closing, suppress
from pathlib import Path
from typing import Any
from Df.Core.Codec.FileUriCodec import FileUriCodec
from Df.Harness.App.AppRegistry import AppRegistry
# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
from Df.Harness.App.AppWriteContentProjector import AppWriteContentProjector
from Df.Harness.Codec.PathUriCodec import PathUriCodec
import json
import os
import sqlite3
class AppAspectPreToolGate:
	NAME = 'APP-ASPECTS-GATE'
	PRIORITY = 135
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	TOOLS = frozenset({'apply_patch', 'bash', 'edit', 'edit_file', 'exec_command', 'multi_replace_file_content', 'patch', 'replace_file_content', 'run_command', 'shell', 'write', 'write_file', 'write_to_file'})
	__DIR_ARG_KEYS = ('Cwd', 'DirectoryPath', 'workdir')
	__FILE_ARG_KEYS = ('AbsolutePath', 'Path', 'TargetFile', 'filePath', 'file_path', 'path')
	# @used-by :meth:`AppAspectPreToolGate.__extract_command_paths()`
	@classmethod
	def __command_path_token(cls, raw_tok: str, base_cwd: Path | None) -> Path | None:
		s = raw_tok.split('=', 1)[1].strip() if raw_tok.startswith('-') and '=' in raw_tok else raw_tok.strip()
		tok = s[1:-1] if 2 <= len(s) and s[0] == s[-1] and s[0] in ('"', "'") else s
		is_uri = tok.lower().startswith('file://')
		is_remote = '@' in tok and ':' in tok and tok.index('@') < tok.index(':')
		has_sep = is_uri or '/' in tok or '\\' in tok or (2 <= len(tok) and ':' == tok[1])
		r: Path | None = None
		if tok and (not tok.startswith('-')) and has_sep and (not is_remote) and (is_uri or '://' not in tok):
			cand = cls.__decode_path(tok)
			r = cand if cand.is_absolute() else ((base_cwd / cand) if None is not base_cwd else None)
		return r
	# @used-by :meth:`AppAspectPreToolGate.__command_path_token()`
	# @used-by :meth:`AppAspectPreToolGate.__decode_str_list()`
	# @used-by :meth:`AppAspectPreToolGate.__extract_payload_paths()`
	# @used-by :meth:`AppAspectPreToolGate.__extract_tool_arg_paths()`
	# @used-by :meth:`AppAspectPreToolGate.__join_decoded()`
	# @used-by :meth:`AppAspectPreToolGate.__query_oc_session()`
	# @used-by :meth:`AppAspectPreToolGate.__resolve_target_path()`
	@staticmethod
	def __decode_path(raw: str) -> Path:
		s = raw.strip()
		return Path(FileUriCodec.decode_file_uri(s)) if s.lower().startswith('file://') else PathUriCodec.normalize_host_path(s)
	# @used-by :meth:`AppAspectPreToolGate.__extract_payload_paths()`
	# @used-by :meth:`AppAspectPreToolGate.__parse_uri_list()`
	@classmethod
	def __decode_str_list(cls, raw: Any) -> list[Path]:
		return [cls.__decode_path(u) for u in raw if isinstance(u, str) and u.strip()] if isinstance(raw, list) else []
	# @used-by :meth:`AppAspectPreToolGate.__extract_payload_paths()`
	@staticmethod
	def __dedup_paths(paths: Sequence[Path], *, exclude: Sequence[Path]=()) -> tuple[Path, ...]:
		skip = {os.path.normcase(os.path.abspath(str(p))) for p in exclude}
		dedup: dict[str, Path] = {}
		for p in paths:
			key = os.path.normcase(os.path.abspath(str(p)))
			if key not in skip:
				dedup.setdefault(key, p)
		return tuple(dedup.values())
	# @used-by :meth:`AppAspectPreToolGate.check()`
	@classmethod
	def __evaluate(cls, app_ids: tuple[str, ...], app_root: Path | None, name: str, args: dict[str, Any], eff: dict[str, Any]) -> str | None:
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
		sub_reg = AppRegistry.sub_registry_for_apps(app_ids)
		target_path, eff_cwd = cls.__resolve_target_path(args, str(eff.get('cwd') or '').strip(), app_root)
		# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
		secs = AppWriteContentProjector.extract_patch_sections(args, Path(eff_cwd) if eff_cwd else app_root, lambda rel, b: cls.__join_decoded(rel, b, resolve=True)) if name in ('apply_patch', 'patch') else []
		items: list[tuple[str, tuple[Path, str, list[str]] | None]] = [(str(s[0]), s) for s in secs] if secs else [(target_path, None)]
		r: str | None = None
		for tpath, psec in items:
			norm_eff = cls.__normalize_eff(eff, args, app_root, tpath, eff_cwd)
			light_tgt = TargetDescriptor(surface=StageAdapter.infer_surface(tpath), path=tpath, tool_name=name or None, file_ext=Path(tpath).suffix.lower() if tpath else '', repo_root=str(app_root or eff_cwd))
			selected = sub_reg.select(Stage.PRE_TOOL, light_tgt)
			err = cls.__run_selected(sub_reg, selected, name, args, norm_eff, tpath, patch_section=psec) if selected else None
			if None is not err:
				r = err
				break
		return r
	# @used-by :meth:`AppAspectPreToolGate.__extract_tool_arg_paths()`
	@classmethod
	def __extract_command_paths(cls, cmd: str, base_cwd: Path | None) -> list[Path]:
		from Df.Harness.Command.CommandParser import CommandParser
		out: list[Path] = []
		for inv in CommandParser.parse_all(cmd):
			toks = (*([inv.raw_executable] if inv.raw_executable else ()), *inv.args, *([inv.python_target] if inv.python_target else ()), *(tgt for _, tgt in inv.redirects if tgt))
			for tok in toks:
				cand = cls.__command_path_token(tok, base_cwd)
				if None is not cand:
					out.append(cand)
		return out
	# @used-by :meth:`AppAspectPreToolGate.resolve_payload_apps()`
	@classmethod
	def __extract_payload_paths(cls, payload: Mapping[str, Any]) -> tuple[tuple[Path, ...], tuple[Path, ...]]:
		cwd_raw = str(payload.get('cwd') or '').strip()
		cwd_p = cls.__decode_path(cwd_raw) if cwd_raw else None
		ws_list = ([cwd_p] if None is not cwd_p else []) + cls.__decode_str_list(payload.get('workspacePaths'))
		ws_paths = cls.__dedup_paths(ws_list)
		tc = payload.get('toolCall')
		raw_args = tc.get('args') if isinstance(tc, Mapping) else None
		args = raw_args if isinstance(raw_args, Mapping) else {}
		return (ws_paths, cls.__dedup_paths(cls.__extract_tool_arg_paths(args, cwd_p), exclude=ws_paths))
	# @used-by :meth:`AppAspectPreToolGate.__extract_payload_paths()`
	@classmethod
	def __extract_tool_arg_paths(cls, args: Mapping[str, Any], cwd_p: Path | None) -> list[Path]:
		out: list[Path] = []
		arg_cwd = cwd_p
		for key in (*cls.__DIR_ARG_KEYS, *cls.__FILE_ARG_KEYS):
			raw = str(args.get(key) or '').strip()
			if raw:
				tp = cls.__decode_path(raw)
				resolved = (arg_cwd / tp) if None is not arg_cwd and (not tp.is_absolute()) else tp
				out.append(resolved)
				if key in cls.__DIR_ARG_KEYS:
					arg_cwd = resolved
		# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
		cmd = str(args.get('CommandLine') or args.get('command') or args.get('cmd') or '').strip()
		if cmd:
			out.extend(cls.__extract_command_paths(cmd, arg_cwd))
		# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
		out.extend((sec[0] for sec in AppWriteContentProjector.extract_patch_sections(args, arg_cwd, lambda rel, b: cls.__join_decoded(rel, b, resolve=True))))
		return out
	# @used-by :meth:`AppAspectPreToolGate.__resolve_fallback_apps()`
	@classmethod
	def __fallback_native_db_apps(cls, payload: Mapping[str, Any], cid: str, t_path: Path | None, prior_bounds: tuple[Path, ...], seen_pairs: set[tuple[str, str]]) -> tuple[tuple[str, ...], Path | None]:
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		if cid.startswith('ses_') or str(payload.get('dbPath') or '').strip():
			_, db_p = HookWorkspaceLocator.active_opencode_backend(payload, None)
			roots, root_cid = cls.__query_oc_session(db_p, cid) if None is not db_p else ([], '')
		else:
			be = HookWorkspaceLocator.active_backend(t_path, None)
			roots, root_cid = cls.__query_ag_session(be / 'conversation_summaries.db', cid) if None is not be else ([], '')
		db_apps, db_root, db_bounds = AppRegistry.resolve_apps_and_root_for_paths(roots)
		if db_apps:
			r: tuple[tuple[str, ...], Path | None] = (db_apps, db_root)
		else:
			cids = (cid, root_cid) if root_cid else (cid,)
			h_apps, h_root, _ = cls.__scan_handoffs((*prior_bounds, *db_bounds), cids, ws_keys=frozenset(), seen_pairs=seen_pairs)
			r = (h_apps, h_root)
		return r
	# @used-by :meth:`AppAspectPreToolGate.__normalize_shell_args()`
	# @used-by :meth:`AppAspectPreToolGate.__resolve_target_path()`
	@staticmethod
	def __first_arg(args: Mapping[str, Any], keys: tuple[str, ...]) -> str:
		return next((v for k in keys if (v := str(args.get(k) or '').strip())), '')
	# @used-by :meth:`AppAspectPreToolGate.__evaluate()`
	# @used-by :meth:`AppAspectPreToolGate.__extract_tool_arg_paths()`
	# @used-by :meth:`AppAspectPreToolGate.__resolve_target_path()`
	@classmethod
	def __join_decoded(cls, raw: str, base: Path | None, *, resolve: bool=False) -> Path | None:
		r: Path | None = None
		if raw:
			p = cls.__decode_path(raw)
			joined = (base / p) if None is not base and (not p.is_absolute()) else p
			r = joined.resolve() if resolve and None is not base and (not p.is_absolute()) else joined
		return r
	# 2026-12-29
	# "Add proactive referenced-spec prompt mapping and bounded PreToolUse denial policy refresh":
	# https://github.com/dmitry-ai/harness/issues/1255
	# @used-by :meth:`AppAspectPreToolGate.__run_selected()`
	@classmethod
	def __maybe_refresh_denial(cls, sub_reg: Any, selected: tuple[Any, ...], res: dict[str, Any], ctx_pack: dict[str, Any]) -> dict[str, Any]:
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Polarity import Polarity
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		waiv_ids = {s.id for s in selected if s.waivable and Polarity.HARD_INVARIANT != s.polarity}
		all_waiv = all((v.aspect_id in waiv_ids for v in res['violations']))
		denied_ids = sorted({v.aspect_id for v in res['violations']}) if all_waiv else []
		r = res
		if denied_ids:
			from Df.Harness.Policy.DenialPolicyRefresher import DenialPolicyRefresher
			denial = {'aspect_ids': denied_ids, 'gate_name': 'APP-ASPECTS-GATE', 'reason': '; '.join((v.message for v in res['violations'][:3])), 'target_display': ctx_pack['target_path'], 'tool_name': ctx_pack['name']}
			ref_pol = DenialPolicyRefresher.recompile_for_pre_tool(ctx_pack['norm_eff'], denial, target_path=ctx_pack['target_path'] or None, opts={'extra_registry': sub_reg})
			if None is not ref_pol and ref_pol.policy_sha256 != ctx_pack['policy'].policy_sha256:
				tgt2, ctx2 = StageAdapter.for_pre_tool(ctx_pack['norm_eff'], raw_text=ctx_pack['raw_text'], baseline_text=ctx_pack['baseline_text'], allow_disk_baseline=False, policy=ref_pol)
				r = GateEngine(sub_reg).evaluate(Stage.PRE_TOOL, tgt2, ctx2)
		return r
	# @used-by :meth:`AppAspectPreToolGate.__evaluate()`
	@classmethod
	def __normalize_eff(cls, eff: dict[str, Any], args: dict[str, Any], app_root: Path | None, target_path: str, eff_cwd: str) -> dict[str, Any]:
		norm_args = dict(args)
		tc = eff.get('toolCall')
		tname = str(tc.get('name') or '') if isinstance(tc, Mapping) else ''
		if target_path:
			norm_args['Path'] = target_path
		# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
		cls.__normalize_shell_args(norm_args, tname, eff_cwd)
		return {**eff, 'cwd': str(app_root) if None is not app_root else eff_cwd, 'toolCall': {'args': norm_args, 'name': tname}}
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`AppAspectPreToolGate.__normalize_eff()`
	@classmethod
	def __normalize_shell_args(cls, norm_args: dict[str, Any], tname: str, eff_cwd: str) -> None:
		if tname in ('bash', 'exec_command', 'run_command', 'shell'):
			if eff_cwd:
				norm_args['Cwd'] = eff_cwd
			if not cls.__first_arg(norm_args, ('CommandLine', 'command')):
				cmd_val = cls.__first_arg(norm_args, ('cmd',))
				if cmd_val:
					norm_args['CommandLine'] = cmd_val
	# @used-by :meth:`AppAspectPreToolGate.__query_ag_session()`
	@classmethod
	def __parse_uri_list(cls, raw: Any) -> list[Path]:
		out: list[Path] = []
		if isinstance(raw, str) and raw.strip():
			with suppress(ValueError):
				out = cls.__decode_str_list(json.loads(raw))
		return out
	# @used-by :meth:`AppAspectPreToolGate.__scan_handoffs()`
	@classmethod
	def __probe_turns_pointer(cls, boundary: Path, cid: str, seen_pairs: set[tuple[str, str]]) -> tuple[tuple[str, ...], Path | None, bool]:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		pair = (os.path.normcase(str(boundary)), cid.lower())
		r: tuple[tuple[str, ...], Path | None, bool] = ((), None, False)
		if cid and pair not in seen_pairs:
			seen_pairs.add(pair)
			found = HookWorkspaceLocator.fast_turns_dir(boundary)
			ptr = ActiveTurnPointer.read(found[1], cid) if None is not found else None
			if isinstance(ptr, dict):
				h_raw = str(ptr.get('handoff_target_root') or '').strip()
				if h_raw:
					h_apps, h_root, _ = AppRegistry.resolve_apps_and_root_for_paths((Path(h_raw),))
					r = (h_apps, h_root if h_apps else None, bool(h_apps))
				else:
					r = ((), None, 'primary' == str(ptr.get('role') or '').strip().lower())
		return r
	# @used-by :meth:`AppAspectPreToolGate.__fallback_native_db_apps()`
	@classmethod
	def __query_ag_session(cls, db_p: Path, cid: str) -> tuple[list[Path], str]:
		out, cur, root_cid, seen = ([], cid.strip().lower(), '', set())
		if db_p.is_file():
			with suppress(OSError, sqlite3.Error), closing(sqlite3.connect(db_p.resolve().as_uri() + '?mode=ro', uri=True, timeout=2)) as conn:
				for _ in range(8):
					if (not cur) or cur in seen:
						break
					seen.add(cur)
					row = conn.execute('SELECT parent_conversation_id, workspace_uris FROM conversation_summaries WHERE lower(conversation_id)=? LIMIT 1', (cur,)).fetchone()
					if None is row:
						break
					out.extend(cls.__parse_uri_list(row[1]))
					cur = str(row[0] or '').strip().lower()
					root_cid = cur or root_cid
		return (out, root_cid)
	# @used-by :meth:`AppAspectPreToolGate.__fallback_native_db_apps()`
	@classmethod
	def __query_oc_session(cls, db_p: Path, cid: str) -> tuple[list[Path], str]:
		out, cur, root_cid, seen = ([], cid.strip(), '', set())
		if db_p.is_file():
			with suppress(OSError, sqlite3.Error), closing(sqlite3.connect(db_p.resolve().as_uri() + '?mode=ro', uri=True, timeout=2)) as conn:
				for _ in range(8):
					if (not cur) or cur.lower() in seen:
						break
					seen.add(cur.lower())
					row = conn.execute('SELECT parent_id, directory FROM session_v2 WHERE LOWER(id)=LOWER(?) LIMIT 1', (cur,)).fetchone()
					if None is row:
						break
					if (d_raw := str(row[1] or '').strip()):
						out.append(cls.__decode_path(d_raw))
					cur = str(row[0] or '').strip()
					root_cid = cur or root_cid
		return (out, root_cid)
	# @used-by :meth:`AppAspectPreToolGate.resolve_payload_apps()`
	@classmethod
	def __resolve_fallback_apps(cls, payload: Mapping[str, Any], ws_bounds: tuple[Path, ...], arg_bounds: tuple[Path, ...]) -> tuple[tuple[str, ...], Path | None]:
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		cid, _, t_path = HookWorkspaceLocator.extract_payload_context(payload)
		if not cid:
			r: tuple[tuple[str, ...], Path | None] = ((), None)
		else:
			all_bounds = (*ws_bounds, *arg_bounds)
			ws_keys = frozenset((os.path.normcase(str(b)) for b in ws_bounds))
			seen_pairs: set[tuple[str, str]] = set()
			h_apps, h_root, confirmed_prim = cls.__scan_handoffs(all_bounds, (cid,), ws_keys=ws_keys, seen_pairs=seen_pairs)
			r = (h_apps, h_root) if h_apps or confirmed_prim else cls.__fallback_native_db_apps(payload, cid, t_path, all_bounds, seen_pairs)
		return r
	# @used-by :meth:`AppAspectPreToolGate.__evaluate()`
	@classmethod
	def __resolve_target_path(cls, args: Mapping[str, Any], raw_cwd: str, app_root: Path | None) -> tuple[str, str]:
		cwd_p = cls.__decode_path(raw_cwd) if raw_cwd else app_root
		# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
		base_p = cls.__join_decoded(cls.__first_arg(args, cls.__DIR_ARG_KEYS), cwd_p, resolve=True) or cwd_p
		tgt_p = cls.__join_decoded(cls.__first_arg(args, cls.__FILE_ARG_KEYS), base_p, resolve=True)
		return (str(tgt_p) if None is not tgt_p else '', str(base_p) if None is not base_p else '')
	# @used-by :meth:`AppAspectPreToolGate.__evaluate()`
	@classmethod
	def __run_selected(cls, sub_reg: Any, selected: tuple[Any, ...], name: str, args: dict[str, Any], norm_eff: dict[str, Any], target_path: str, *, patch_section: tuple[Path, str, list[str]] | None=None) -> str | None:
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Polarity import Polarity
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
		raw_text, baseline_text = AppWriteContentProjector.compute_content(name, args, target_path, patch_section=patch_section)
		needs_policy = any((s.waivable and Polarity.HARD_INVARIANT != s.polarity for s in selected))
		policy = StageAdapter.resolve_policy_for_pre_tool(norm_eff, target_path=target_path or None) if needs_policy else TurnAspectPolicy.empty()
		tgt, ctx = StageAdapter.for_pre_tool(norm_eff, raw_text=raw_text, baseline_text=baseline_text, allow_disk_baseline=False, policy=policy)
		res = GateEngine(sub_reg).evaluate(Stage.PRE_TOOL, tgt, ctx)
		# 2026-12-29
		# "Add proactive referenced-spec prompt mapping and bounded PreToolUse denial policy refresh":
		# https://github.com/dmitry-ai/harness/issues/1255
		if 'deny' == res['decision'] and res['violations'] and needs_policy:
			res = cls.__maybe_refresh_denial(sub_reg, selected, res, {'baseline_text': baseline_text, 'name': name, 'norm_eff': norm_eff, 'policy': policy, 'raw_text': raw_text, 'target_path': target_path})
		return '; '.join((v.message for v in res['violations'][:3])) if 'deny' == res['decision'] and res['violations'] else None
	# @used-by :meth:`AppAspectPreToolGate.__fallback_native_db_apps()`
	# @used-by :meth:`AppAspectPreToolGate.__resolve_fallback_apps()`
	@classmethod
	def __scan_handoffs(cls, boundaries: Sequence[Path], cids: Sequence[str], *, ws_keys: frozenset[str], seen_pairs: set[tuple[str, str]]) -> tuple[tuple[str, ...], Path | None, bool]:
		found_apps, found_root, confirmed_prim = ((), None, False)
		for b in boundaries:
			bkey = os.path.normcase(str(b))
			for cid in cids:
				apps, root, is_prim = cls.__probe_turns_pointer(b, cid, seen_pairs)
				if apps:
					found_apps, found_root, confirmed_prim = (apps, root, True)
					break
				if is_prim and bkey in ws_keys:
					confirmed_prim = True
			if found_apps:
				break
		return (found_apps, found_root, confirmed_prim)
	# @used-by :func:`agent_tools.gates.app_aspects.check()`
	# @used-by tests/41–60/41.py::T41::t10
	# @used-by tests/41–60/41.py::T41::t2
	# @used-by tests/41–60/41.py::T41::t8
	# @used-by tests/41–60/56.py::T56::t13
	@classmethod
	def check(cls, name: str, args: dict[str, Any], payload: dict[str, Any] | None=None) -> str | None:
		eff = {**(payload if isinstance(payload, dict) else {}), 'toolCall': {'args': args or {}, 'name': name}}
		app_ids, app_root = cls.resolve_payload_apps(eff)
		return cls.__evaluate(app_ids, app_root, name, args or {}, eff) if app_ids else None
	# @used-by :meth:`AppAspectPreToolGate.check()`
	@classmethod
	def resolve_payload_apps(cls, payload: Mapping[str, Any] | None) -> tuple[tuple[str, ...], Path | None]:
		if not isinstance(payload, Mapping):
			r: tuple[tuple[str, ...], Path | None] = ((), None)
		else:
			ws_paths, arg_paths = cls.__extract_payload_paths(payload)
			ws_apps, ws_root, ws_bounds = AppRegistry.resolve_apps_and_root_for_paths(ws_paths)
			arg_apps, arg_root, arg_bounds = AppRegistry.resolve_apps_and_root_for_paths(arg_paths)
			merged = tuple(dict.fromkeys((*ws_apps, *arg_apps)))
			r = (merged, arg_root if arg_apps else ws_root) if merged else cls.__resolve_fallback_apps(payload, ws_bounds, arg_bounds)
		return r