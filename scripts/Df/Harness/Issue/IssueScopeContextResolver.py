# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Issue.RepoLocator import RepoLocator, V2_CODE_RELS
from Df.Harness.Issue.SessionDetector import SessionDetector
from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES
from Df.Harness.lib.path_template import dfh_is_linked
import json
import os
import tempfile
# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
class IssueScopeContextResolver:
	__ENV_KEYS = ('ANTIGRAVITY_CONVERSATION_ID', 'ANTIGRAVITY_SOURCE_METADATA', 'ANTIGRAVITY_TRAJECTORY_ID', 'CODEX_THREAD_ID', 'OPENCODE_SESSION_ID')
	__INACTIVE_STATUSES = frozenset({'abandoned', 'delivered', 'handed_off'})
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`IssueScopeContextResolver.__collect_repo_candidates()`
	@staticmethod
	def __append_repo_roots(out: list[Path], base: Path) -> None:
		for cand in (base, base / 'code', *(base / rel for rel in V2_CODE_RELS)):
			if cand not in out:
				out.append(cand)
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`IssueScopeContextResolver.resolve()`
	@classmethod
	def __assemble_binding(cls, c: Mapping[str, Any], hints: Mapping[str, Any], tdir: Path | None, state: tuple[str, str, Mapping[str, Any], Mapping[str, Any], Path | None]) -> dict[str, Any]:
		env_plat, cid, ptr, tdata, code_repo = state
		be = c['backend'] if None is not c.get('backend') else (ptr.get('backend') if None is not ptr.get('backend') else tdata.get('native_backend'))
		inst = c['instance'] if None is not c.get('instance') else (ptr.get('instance') if None is not ptr.get('instance') else tdata.get('instance'))
		raw_plat = str(c.get('platform') or ptr.get('platform') or tdata.get('platform') or env_plat or '')
		plat = cls.__infer_platform(raw_plat, cid, ptr, be)
		tk = str(c.get('turn_key') or ptr.get('turn_key') or tdata.get('key') or '').strip()
		pr = hints['project_root'] if None is not hints['project_root'] else cls.__project_root_from_turns(tdir)
		return {'backend': be, 'code_repo': code_repo, 'conversation_id': cid, 'instance': inst, 'platform': plat, 'project_root': pr, 'turn_key': tk, 'turns_dir': tdir}
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`IssueScopeContextResolver.__collect_repo_candidates()`
	# @used-by :meth:`IssueScopeContextResolver.__turns_bases()`
	@classmethod
	def __bounded_ancestors(cls, path: Path, isolated: bool) -> list[Path]:
		start = path if path.is_dir() else path.parent
		out: list[Path] = []
		for anc in (start, *start.parents):
			out.append(anc)
			if isolated and (not cls.__under_temp(anc.parent)):
				break
		return out
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`IssueScopeContextResolver.__resolve_code_repo()`
	@classmethod
	def __collect_repo_candidates(cls, hints: Mapping[str, Any], isolated: bool) -> list[Path]:
		cands: list[Path] = []
		roots = [p for p in (hints['repo_root'], hints['project_root']) if None is not p]
		for sp in hints['sources']:
			roots.extend(cls.__bounded_ancestors(sp, isolated))
		if not isolated:
			roots.extend(cls.__bounded_ancestors(Path.cwd().resolve(), False))
			prim = cls.__primary_root_if_match(hints['repo_slug'], isolated)
			if None is not prim:
				roots.append(prim)
		for base in dict.fromkeys(roots):
			cls.__append_repo_roots(cands, base)
		return cands
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`IssueScopeContextResolver.__first_valid_turns()`
	# @used-by :meth:`IssueScopeContextResolver.__turns_for_base()`
	@staticmethod
	def __direct_turns(base: Path) -> Path | None:
		return next((c for c in (base / '\ua616/data/turns', base / '_/\ua616/data/turns') if c.is_dir()), None)
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`IssueScopeContextResolver.__parse_hints()`
	@staticmethod
	def __extract_sources(ctx: Mapping[str, Any]) -> list[Path]:
		out: list[Path] = []
		for key in ('consumable', 'source_files'):
			for item in ctx.get(key) or ():
				raw = item[0] if isinstance(item, tuple) and item else item
				if isinstance(raw, (Path, str)) and str(raw).strip():
					p = Path(str(raw)).resolve()
					if p not in out:
						out.append(p)
		return out
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`IssueScopeContextResolver.__resolve_turns_dir()`
	@classmethod
	def __first_valid_turns(cls, bases: list[Path], direct_only: bool) -> Path | None:
		r: Path | None = None
		for base in bases:
			cand = cls.__direct_turns(base) if direct_only else cls.__turns_for_base(base)
			if None is not cand and cand.is_dir() and (not dfh_is_linked(cand)):
				r = cand
				break
		return r
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`IssueScopeContextResolver.__resolve_pointer()`
	@classmethod
	def __follow_handoff(cls, tdir: Path, cid: str, ptr: Mapping[str, Any]) -> tuple[Path, Mapping[str, Any]]:
		h_raw, p_tdir = (str(ptr.get('handoff_target_root') or '').strip(), str(ptr.get('turns_dir') or '').strip())
		eff_td, eff_ptr = (tdir, ptr)
		if h_raw:
			h_td = cls.__turns_for_base(Path(h_raw).resolve())
			if None is not h_td and (not dfh_is_linked(h_td)):
				nxt = ActiveTurnPointer.read(h_td, cid)
				eff_td = h_td
				if isinstance(nxt, Mapping) and 'child' != str(nxt.get('role') or '').strip().lower():
					eff_ptr = nxt
		elif p_tdir and (cand := Path(p_tdir).resolve()).is_dir() and (not dfh_is_linked(cand)):
			eff_td = cand
		return (eff_td, eff_ptr)
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`IssueScopeContextResolver.__assemble_binding()`
	@staticmethod
	def __infer_platform(raw_plat: str, cid: str, ptr: Mapping[str, Any], be: Any) -> str:
		plat = str(raw_plat or '').strip().lower()
		tid = str(ptr.get('turn_id') or '').strip().lower()
		be_n = f"/{str(be or '').replace(chr(92), '/').lower()} /{str(ptr.get('t_path') or '').replace(chr(92), '/').lower()}"
		if plat:
			r = plat
		elif cid.startswith('ses_') or tid.startswith('oc-') or ptr.get('db_path'):
			r = 'opencode'
		elif tid.startswith('ag-') or '/.gemini/antigravity' in be_n:
			r = 'antigravity'
		elif tid.startswith('cx-') or '/.codex' in be_n:
			r = 'codex'
		else:
			r = ''
		return r
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`IssueScopeContextResolver.__resolve_pointer()`
	@classmethod
	def __is_live_turn(cls, tdir: Path, tk: str) -> bool:
		p = tdir / f'{tk}.json'
		r = True
		if p.is_file() and (not dfh_is_linked(p)):
			try:
				st = json.loads(p.read_text(encoding='utf-8'))
				r = not (isinstance(st, dict) and str(st.get('status') or '').strip().lower() in cls.__INACTIVE_STATUSES)
			except (OSError, ValueError):
				r = True
		return r
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`IssueScopeContextResolver.__resolve_turn_state()`
	@classmethod
	def __load_open_turn(cls, tdir: Path | None, plat: str, cid: str, env: dict[str, str] | None) -> tuple[str, dict[str, Any]]:
		if None is tdir or (not tdir.is_dir()) or dfh_is_linked(tdir):
			r: tuple[str, dict[str, Any]] = (cid, {})
		else:
			open_rows = cls.__scan_open_turns(tdir)
			targets, rec_cid, _ = TurnScopeResolver(open_rows, plat, cid, env=env).select()
			data: dict[str, Any] = {}
			if targets and (not dfh_is_linked(targets[0])):
				try:
					loaded = json.loads(targets[0].read_text(encoding='utf-8'))
					data = loaded if isinstance(loaded, dict) else {}
				except (OSError, ValueError):
					data = {}
			r = (str(rec_cid or data.get('conversation_id') or cid or '').strip().lower(), data)
		return r
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`IssueScopeContextResolver.resolve()`
	@classmethod
	def __parse_hints(cls, ctx: Mapping[str, Any]) -> dict[str, Any]:
		raw_pr = ctx.get('project_root') or ctx.get('workspace_root')
		raw_td, raw_rr, raw_repo = (ctx.get('turns_dir'), ctx.get('repo_root'), ctx.get('repo'))
		repo_p = Path(str(raw_repo)).resolve() if None is not raw_repo and str(raw_repo).strip() and Path(str(raw_repo)).is_dir() else None
		slug = str(ctx.get('repo_slug') or '').strip()
		if (not slug) and isinstance(raw_repo, str) and '/' in raw_repo and None is repo_p:
			slug = raw_repo.strip()
		return {
			'project_root': Path(str(raw_pr)).resolve() if None is not raw_pr and str(raw_pr).strip() else None,
			'repo': repo_p,
			'repo_root': Path(str(raw_rr)).resolve() if None is not raw_rr and str(raw_rr).strip() else None,
			'repo_slug': slug,
			'sources': cls.__extract_sources(ctx),
			'turns_dir': Path(str(raw_td)).resolve() if None is not raw_td and str(raw_td).strip() else None,
		}
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`IssueScopeContextResolver.__collect_repo_candidates()`
	# @used-by :meth:`IssueScopeContextResolver.__turns_bases()`
	@staticmethod
	def __primary_root_if_match(slug: str, isolated: bool) -> Path | None:
		r: Path | None = None
		if slug and (not isolated):
			from agent_tools.path_registry import store_path, store_value
			prim = str(store_value('primary_github_repo') or '').strip().lower()
			if prim and prim == slug.lower():
				r = store_path('agent_dir').parent.resolve()
		return r
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`IssueScopeContextResolver.__assemble_binding()`
	@staticmethod
	def __project_root_from_turns(tdir: Path | None) -> Path | None:
		r: Path | None = None
		if None is not tdir and 'turns' == tdir.name and 'data' == tdir.parent.name and '\ua616' == tdir.parents[1].name:
			base = tdir.parents[2]
			r = base.parent if '_' == base.name and 3 < len(tdir.parents) else base
		return r
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :meth:`IssueScopeContextResolver.__resolve_pointer()`
	@classmethod
	def __resolve_child_target(cls, tdir: Path, cid: str, plat: str, env: dict[str, str] | None) -> tuple[str, Mapping[str, Any] | None, bool]:
		parent_cid, blocked = ActivePolicyProjection.resolve_issue_parent_cid(tdir, cid)
		raw = None if blocked else ActiveTurnPointer.read(tdir, parent_cid or cid)
		eff_cid = parent_cid or cid
		if (not parent_cid) and isinstance(raw, Mapping) and 'child' == str(raw.get('role', '')).strip().lower():
			prim = str(TurnScopeResolver.resolve_primary_cid(plat or str(raw.get('platform') or ''), cid, env=env) or '').strip().lower()
			eff_cid, raw = (prim, ActiveTurnPointer.read(tdir, prim)) if prim and prim != cid else (cid, None)
		return (eff_cid, raw, blocked)
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`IssueScopeContextResolver.resolve()`
	@classmethod
	def __resolve_code_repo(cls, hints: Mapping[str, Any], isolated: bool) -> Path | None:
		slug = hints['repo_slug']
		if None is not hints['repo']:
			r: Path | None = hints['repo']
		elif not (slug or hints['repo_root']):
			r = None
		else:
			r = None
			for cand in cls.__collect_repo_candidates(hints, isolated):
				if cand.is_dir() and (RepoLocator.repo_matches_slug(cand, slug) if slug else (cand / '.git').exists()):
					r = cand.resolve()
					break
		return r
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`IssueScopeContextResolver.__resolve_turn_state()`
	@classmethod
	def __resolve_pointer(cls, tdir: Path | None, cid: str, plat: str, env: dict[str, str] | None) -> tuple[Path | None, str, Mapping[str, Any], bool]:
		if None is tdir or (not tdir.is_dir()) or (not cid):
			r: tuple[Path | None, str, Mapping[str, Any], bool] = (tdir, cid, {}, False)
		else:
			# 2026-12-29
			# "Inherit parent policy and overrides from child active-context pointers":
			# https://github.com/dmitry-ai/harness/issues/1288
			eff_cid, raw, blocked = cls.__resolve_child_target(tdir, cid, plat, env)
			if isinstance(raw, Mapping) and 'child' != str(raw.get('role') or '').strip().lower():
				eff_td, eff_ptr = cls.__follow_handoff(tdir, eff_cid, raw)
				tk = str(eff_ptr.get('turn_key') or '').strip()
				r = (eff_td, eff_cid, eff_ptr, False) if (not tk) or cls.__is_live_turn(eff_td, tk) else (eff_td, eff_cid, {}, False)
			else:
				r = (tdir, eff_cid, {}, blocked)
		return r
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`IssueScopeContextResolver.resolve()`
	@classmethod
	def __resolve_session(cls, ctx: Mapping[str, Any], env: dict[str, str] | None) -> tuple[str, str]:
		cid = str(ctx.get('conversation_id') or '').strip().lower()
		eff = env if None is not env else os.environ
		has_env = any((str(eff.get(k) or '').strip() for k in cls.__ENV_KEYS))
		if not (cid or has_env):
			r = ('', '')
		elif not has_env:
			r = ('', cid)
		else:
			r = SessionDetector(conversation_id=cid or None, env=env).detect()
		return r
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`IssueScopeContextResolver.resolve()`
	@classmethod
	def __resolve_turn_state(cls, tdir: Path | None, env_plat: str, cid: str, env: dict[str, str] | None) -> tuple[Path | None, str, Mapping[str, Any], dict[str, Any]]:
		# 2026-12-29
		# "Inherit parent policy and overrides from child active-context pointers":
		# https://github.com/dmitry-ai/harness/issues/1288
		tdir, cid, ptr, blocked = cls.__resolve_pointer(tdir, cid, env_plat, env)
		need = (not blocked) and ((not ptr) or (not ptr.get('turn_key')) or (None is ptr.get('backend') and None is ptr.get('instance')))
		cid, tdata = cls.__load_open_turn(tdir, env_plat, cid, env) if need else (cid, {})
		if (not blocked) and (not ptr) and cid and None is not tdir:
			tdir, cid, ptr, _ = cls.__resolve_pointer(tdir, cid, env_plat, env)
		return (tdir, cid, ptr, tdata)
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`IssueScopeContextResolver.resolve()`
	@classmethod
	def __resolve_turns_dir(cls, hints: Mapping[str, Any], code_repo: Path | None, isolated: bool) -> Path | None:
		if None is not hints['turns_dir']:
			r: Path | None = None if dfh_is_linked(hints['turns_dir']) else hints['turns_dir']
		else:
			bases = cls.__turns_bases(hints, code_repo, isolated)
			r = cls.__first_valid_turns(bases, True) or cls.__first_valid_turns(bases, False)
		return r
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`IssueScopeContextResolver.__load_open_turn()`
	@staticmethod
	def __scan_open_turns(tdir: Path) -> list[tuple[Path, str, str]]:
		rows: list[tuple[Path, str, str]] = []
		for tf in sorted(tdir.glob('*.json')):
			if tf.name.endswith(AUX_TURN_SUFFIXES) or dfh_is_linked(tf):
				continue
			try:
				data = json.loads(tf.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				continue
			if isinstance(data, dict) and 'open' == data.get('status'):
				rows.append((tf, str(data.get('platform') or '').strip().lower(), str(data.get('conversation_id') or '').strip()))
		return rows
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`IssueScopeContextResolver.__resolve_turns_dir()`
	@classmethod
	def __turns_bases(cls, hints: Mapping[str, Any], code_repo: Path | None, isolated: bool) -> list[Path]:
		bases = [p for p in (hints['project_root'], code_repo, hints['repo_root']) if None is not p]
		for sp in hints['sources']:
			bases.extend(cls.__bounded_ancestors(sp, isolated))
		prim = cls.__primary_root_if_match(hints['repo_slug'], isolated)
		if None is not prim:
			bases.append(prim)
		return list(dict.fromkeys(bases))
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`IssueScopeContextResolver.__first_valid_turns()`
	# @used-by :meth:`IssueScopeContextResolver.__follow_handoff()`
	@classmethod
	def __turns_for_base(cls, base: Path) -> Path | None:
		direct = cls.__direct_turns(base)
		if None is not direct:
			r: Path | None = direct
		else:
			pair = EvidenceWorkspace.issue_target_for_path(base)
			r = pair[1] if None is not pair and pair[1].is_dir() else None
		return r
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`IssueScopeContextResolver.__bounded_ancestors()`
	# @used-by :meth:`IssueScopeContextResolver.resolve()`
	@staticmethod
	def __under_temp(path: Path) -> bool:
		try:
			r = path.resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
		except (OSError, ValueError):
			r = False
		return r
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`Df.Harness.Issue.IssueAtomicityVerifier.IssueAtomicityVerifier.__resolve_turn_binding()`
	# @used-by :meth:`Df.Harness.Issue.Linter.Linter.__enrich_scope_ctx()`
	# @used-by tests/141–160/151.py
	# @used-by tests/141–160/151.py::T151::t4
	# @used-by tests/141–160/151.py::T151::t5
	# @used-by tests/141–160/151.py::T151::t8
	# @used-by tests/181–200/193.py
	# @used-by tests/81–100/81.py
	# @used-by tests/81–100/81.py::T81::t2
	# @used-by tests/81–100/81.py::T81::t3
	# @used-by tests/81–100/82.py
	@classmethod
	def resolve(cls, ctx: Mapping[str, Any] | None) -> dict[str, Any]:
		c = ctx if isinstance(ctx, Mapping) else {}
		env = dict(c['env']) if isinstance(c.get('env'), Mapping) else None
		hints = cls.__parse_hints(c)
		temp_refs = [p for p in (hints['turns_dir'], hints['project_root'], hints['repo_root'], hints['repo'], *hints['sources']) if None is not p]
		isolated = any((cls.__under_temp(p) for p in temp_refs)) and (not cls.__under_temp(Path.cwd()))
		env_plat, cid = cls.__resolve_session(c, env)
		code_repo = cls.__resolve_code_repo(hints, isolated)
		tdir = cls.__resolve_turns_dir(hints, code_repo, isolated)
		tdir, cid, ptr, tdata = cls.__resolve_turn_state(tdir, env_plat, cid, env)
		return cls.__assemble_binding(c, hints, tdir, (env_plat, cid, ptr, tdata, code_repo))
