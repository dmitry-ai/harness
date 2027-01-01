# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
# 2026-12-30
# "Add lazy journal-resolve and journal-read CLI commands":
# https://github.com/dmitry-ai/harness/issues/1416
class JournalCli:
	# 2026-12-30
	# "Add lazy journal-resolve and journal-read CLI commands":
	# https://github.com/dmitry-ai/harness/issues/1416
	# @used-by :meth:`JournalCli.__run()`
	@staticmethod
	def __eval_spec(spec: str, proj: Path, pmap: Mapping[str, Path], opts: Mapping[str, Any] | None) -> list[dict[str, Any]]:
		from Df.Harness.Journal.JournalCoordinate import JournalCoordinate
		from Df.Harness.Journal.JournalCoordinateResolver import JournalCoordinateResolver
		try:
			coords = JournalCoordinate.parse_spec(spec)
		except ValueError as exc:
			r = [{'coordinate': str(spec), 'error': 'invalid_coordinate', 'message': str(exc), 'ok': False}]
		else:
			r = [JournalCoordinateResolver.read_entry(c, proj, options={**opts, 'project_map': pmap}) if None is not opts else JournalCoordinateResolver.resolve(c, proj, project_map=pmap) for c in coords]
		return r
	# 2026-12-30
	# "Add lazy journal-resolve and journal-read CLI commands":
	# https://github.com/dmitry-ai/harness/issues/1416
	# @used-by :meth:`JournalCli.format_result()`
	@staticmethod
	def __format_item(it: Mapping[str, Any]) -> list[str]:
		if not it.get('ok'):
			hint = f" ({it['hint']})" if it.get('hint') else ''
			r = [f"ERROR {it.get('coordinate')}: {it.get('error')}{hint}"]
		elif 'root' == it.get('kind'):
			req, rs = (it.get('req_steps') or {}, it.get('res_steps') or {})
			r = [f"=== {it.get('coordinate')} ({it.get('journal_root')}) | req={req.get('count', 0)} ({req.get('min')}..{req.get('max')}), res={rs.get('count', 0)} ({rs.get('min')}..{rs.get('max')}) ==="]
		else:
			r = [f"=== {it.get('coordinate')} ({it.get('path')}) ==="]
			if 'text' in it:
				r.append(str(it.get('text') or ''))
			if it.get('request_text'):
				r.extend((f"--- ≻ ({it.get('request_path') or ''}) ---", str(it['request_text'])))
		return r
	# 2026-12-30
	# "Add lazy journal-resolve and journal-read CLI commands":
	# https://github.com/dmitry-ai/harness/issues/1416
	# @used-by :meth:`JournalCli.__run()`
	@staticmethod
	def __parse_project_map(raw_maps: Sequence[str]) -> tuple[dict[str, Path] | None, str]:
		out: dict[str, Path] = {}
		err = ''
		for item in raw_maps:
			key, sep, val = str(item or '').partition('=')
			k, v = (key.strip(), val.strip())
			if (not sep) or (not k) or (not v):
				err = f'Invalid --map entry (expected <PROJ>=<PATH>): {item!r}'
				break
			out[k] = Path(v)
		return (None, err) if err else (out, '')
	# 2026-12-30
	# "Add lazy journal-resolve and journal-read CLI commands":
	# https://github.com/dmitry-ai/harness/issues/1416
	# @used-by :meth:`JournalCli.exec_read()`
	# @used-by :meth:`JournalCli.exec_resolve()`
	@classmethod
	def __run(cls, args: Any, *, read_content: bool) -> dict[str, Any]:
		pmap, err = cls.__parse_project_map(getattr(args, 'map', ()) or ())
		if err or None is pmap:
			r: dict[str, Any] = {'error': 'invalid_project_map', 'items': [], 'message': err, 'valid': False}
		else:
			raw_p = getattr(args, 'project', None)
			proj = Path(raw_p) if None is not raw_p else Path.cwd()
			opts = {'include_request': bool(getattr(args, 'include_request', False)), 'raw_header': bool(getattr(args, 'raw_header', False))} if read_content else None
			items: list[dict[str, Any]] = []
			for spec in getattr(args, 'coords', ()) or ():
				items.extend(cls.__eval_spec(str(spec), proj, pmap, opts))
			p_str = proj.resolve().as_posix() if proj.exists() else proj.as_posix()
			r = {'items': items, 'project_root': p_str, 'valid': bool(items) and all((bool(it.get('ok')) for it in items))}
		return r
	# 2026-12-30
	# "Add lazy journal-resolve and journal-read CLI commands":
	# https://github.com/dmitry-ai/harness/issues/1416
	# @used-by :meth:`JournalCli.register_commands()`
	# @used-by tests/181–200/188.py::T188::t3
	# @used-by tests/181–200/188.py::T188::t4
	@classmethod
	def exec_read(cls, args: Any) -> dict[str, Any]:
		return cls.__run(args, read_content=True)
	# 2026-12-30
	# "Add lazy journal-resolve and journal-read CLI commands":
	# https://github.com/dmitry-ai/harness/issues/1416
	# @used-by :meth:`JournalCli.register_commands()`
	# @used-by tests/181–200/188.py::T188::t2
	@classmethod
	def exec_resolve(cls, args: Any) -> dict[str, Any]:
		return cls.__run(args, read_content=False)
	# 2027-01-01
	# "Implement transactional journal-reunite-turn command for split turns":
	# https://github.com/dmitry-ai/harness/issues/1613
	# @used-by :meth:`JournalCli.register_commands()`
	# @used-by tests/241–260/243.py::T243::t5
	@classmethod
	def exec_reunite(cls, args: Any) -> dict[str, Any]:
		from Df.Harness.Journal.JournalSplitReuniter import JournalSplitReuniter
		raw_rf, raw_step = (getattr(args, 'response_file', None), getattr(args, 'source_body_step', None))
		if None is not raw_rf and None is not raw_step:
			raise ValueError('--response-file and --source-body-step are mutually exclusive')
		resp_txt = Path(raw_rf).read_bytes().decode('utf-8') if None is not raw_rf else None
		opts = {'dry_run': bool(getattr(args, 'dry_run', False)), 'issues_closed': list(getattr(args, 'issues_closed', ()) or ()), 'issues_created': list(getattr(args, 'issues_created', ()) or ()), 'journal_directory': getattr(args, 'journal', None), 'response_text': resp_txt, 'source_body_step': raw_step, 'sync_title': bool(getattr(args, 'sync_title', False))}
		return JournalSplitReuniter(args.project, args.target_key, list(args.absorb_key or ()), opts).run()
	# 2026-12-30
	# "Add lazy journal-resolve and journal-read CLI commands":
	# https://github.com/dmitry-ai/harness/issues/1416
	# @used-by :meth:`JournalCli.register_commands()`
	# @used-by tests/181–200/188.py::T188::t3
	@classmethod
	def format_result(cls, res: Mapping[str, Any], args: Any) -> str | None:
		if 'json' == getattr(args, 'format', 'json'):
			r: str | None = None
		else:
			lines: list[str] = []
			if res.get('error') and (not res.get('items')):
				lines.append(f"ERROR ({res['error']}): {res.get('message') or ''}")
			for it in res.get('items') or ():
				lines.extend(cls.__format_item(it))
			r = '\n'.join(lines) + '\n'
		return r
	# 2026-12-30
	# "Add lazy journal-resolve and journal-read CLI commands":
	# https://github.com/dmitry-ai/harness/issues/1416
	# @used-by :func:`Df.Harness.lib.cli_registry_defs._register_cli_group()`
	@classmethod
	def register_commands(cls, register_fn: Callable) -> None:
		exit_fn = lambda res: 0 if res.get('valid') else 2
		res_specs = (('coords', {'nargs': '+', 'help': 'One or more journal coordinates or {a, b} batches'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'}), ('--map', {'action': 'append', 'default': [], 'help': 'Dynamic <PROJ>=<PATH> project mapping; repeatable'}), ('--project', {'type': Path, 'default': None, 'help': 'Current project root (default: current working directory)'}))
		read_specs = (('coords', {'nargs': '+', 'help': 'One or more journal coordinates or {a, b} batches'}), ('--format', {'choices': ('json', 'text'), 'default': 'text', 'help': 'Output format (default: text)'}), ('--include-request', {'action': 'store_true', 'help': 'Also include paired ≻ user request when reading a ≺ response'}), ('--map', {'action': 'append', 'default': [], 'help': 'Dynamic <PROJ>=<PATH> project mapping; repeatable'}), ('--project', {'type': Path, 'default': None, 'help': 'Current project root (default: current working directory)'}), ('--raw-header', {'action': 'store_true', 'help': 'Preserve leading Harness JSON metadata header'}))
		register_fn('journal-read', 'Read one or more ꙮ or 🕮/ꙮM journal entries, sections, or root summaries with optional --map <PROJ>=<PATH>', read_specs, cls.exec_read, exit_code_fn=exit_fn, text_fn=cls.format_result)
		register_fn('journal-resolve', 'Resolve one or more ꙮ or 🕮/ꙮM journal coordinates or root step ranges with optional --map <PROJ>=<PATH>', res_specs, cls.exec_resolve, exit_code_fn=exit_fn, text_fn=cls.format_result)
		# 2027-01-01
		# "Implement transactional journal-reunite-turn command for split turns":
		# https://github.com/dmitry-ai/harness/issues/1613
		reunite_specs = (('project', {'type': Path, 'help': 'Project root directory'}), ('--absorb-key', {'action': 'append', 'required': True, 'help': 'Delivered split-fragment 40-hex turn key to absorb (repeatable)'}), ('--dry-run', {'action': 'store_true', 'help': 'Validate and preview reunification plan without mutating disk state'}), ('--issues-closed', {'action': 'append', 'default': [], 'help': 'Additional closed GitHub issue URL to merge into header (repeatable)'}), ('--issues-created', {'action': 'append', 'default': [], 'help': 'Additional created GitHub issue URL to merge into header (repeatable)'}), ('--journal', {'type': Path, 'default': None, 'help': 'Optional explicit journal directory override'}), ('--response-file', {'type': Path, 'default': None, 'help': 'Optional UTF-8 response body file (mutually exclusive with --source-body-step)'}), ('--source-body-step', {'type': int, 'default': None, 'help': 'Absorbed step number whose response body to reuse (mutually exclusive with --response-file)'}), ('--sync-title', {'action': 'store_true', 'help': 'Synchronize Antigravity conversation title after commit'}), ('--target-key', {'required': True, 'help': 'Target 40-hex released_conflict turn key'}))
		register_fn('journal-reunite-turn', 'Transactionally reunite a released_conflict Antigravity turn and its delivered split-turn fragments into one atomic answer group', reunite_specs, cls.exec_reunite, exit_code_fn=exit_fn, text_fn=None)