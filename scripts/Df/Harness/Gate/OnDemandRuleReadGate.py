# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import json
import re
# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
class OnDemandRuleReadGate:
	CODE_RULE_ID = 'rules/11-code-formatting.md'
	DEPLOY_SUBCOMMANDS = frozenset({'magento-deploy', 'magento-sync'})
	MAGENTO_DEPLOY_RULE_ID = 'apps/magento/rules/21-magento-deploy-lockdown.md'
	NAME = 'ON-DEMAND-RULE-READ-GATE'
	PRIORITY = 12
	TOOLS = frozenset({'apply_patch', 'bash', 'edit', 'edit_file', 'exec_command', 'multi_replace_file_content', 'patch', 'replace_file_content', 'run_command', 'shell', 'write', 'write_file', 'write_to_file'})
	__DIR_ARG_KEYS = ('Cwd', 'DirectoryPath', 'workdir')
	__MARKUP_SUFFIXES = frozenset({'.htm', '.html', '.ini', '.json', '.less', '.phtml', '.xml'})
	__META_DIR_SEGMENTS = frozenset({'.agents', '.codex', '.gemini', '.git', '\ua616', '\ua66e'})
	__PATCH_FILE_PREFIXES = ('*** Add File:', '*** Delete File:', '*** Move to:', '*** Update File:')
	__PATCH_KEYS = ('diff', 'input', 'patch', 'patchText')
	__SAFE_KEY_RE = re.compile(r'[^A-Za-z0-9_.-]+')
	__SHELL_TOOLS = frozenset({'bash', 'exec_command', 'run_command', 'shell'})
	__WRITE_PATH_KEYS = ('AbsolutePath', 'FilePath', 'Path', 'TargetFile', 'filePath', 'file_path', 'path')
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.__resolve_base_cwd()`
	@staticmethod
	def __decode_dir(raw: str) -> Path | None:
		s = str(raw or '').strip()
		if s.lower().startswith('file://'):
			from Df.Core.Codec.FileUriCodec import FileUriCodec
			s = FileUriCodec.decode_file_uri(s)
		return Path(s).resolve() if s else None
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.__extract_write_targets()`
	@staticmethod
	def __extract_patch_paths(raw_patch: str, cwd: Path | None) -> list[Path]:
		out: list[Path] = []
		for ln in (raw_patch or '').splitlines():
			s = ln.strip()
			raw = s.split(':', 1)[1].strip() if s.startswith(OnDemandRuleReadGate.__PATCH_FILE_PREFIXES) else (s[4:].split('\t', 1)[0].strip().removeprefix('b/') if s.startswith('+++ ') else '')
			if raw and '/dev/null' != raw:
				p = Path(raw)
				out.append((cwd / p).resolve() if None is not cwd and (not p.is_absolute()) else p.resolve())
		return out
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.check_pre_tool()`
	@classmethod
	def __extract_write_targets(cls, name: str, args: Mapping[str, Any], cwd: Path | None) -> list[Path]:
		if name in ('apply_patch', 'patch'):
			r = cls.__extract_patch_paths(cls.__first_arg(args, cls.__PATCH_KEYS), cwd)
		else:
			raw = cls.__first_arg(args, cls.__WRITE_PATH_KEYS)
			if not raw:
				r = []
			else:
				p = Path(raw)
				r = [(cwd / p).resolve() if None is not cwd and (not p.is_absolute()) else p.resolve()]
		return r
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.__extract_write_targets()`
	# @used-by :meth:`OnDemandRuleReadGate.__resolve_base_cwd()`
	@staticmethod
	def __first_arg(args: Mapping[str, Any], keys: tuple[str, ...]) -> str:
		return next((str(args.get(k) or '').strip() for k in keys if str(args.get(k) or '').strip()), '')
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.__resolve_base_cwd()`
	@staticmethod
	def __first_ws(ws: Any) -> str:
		return next((u.strip() for u in ws if isinstance(u, str) and u.strip()), '') if isinstance(ws, (list, tuple)) else ''
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.check_pre_tool()`
	@staticmethod
	def __format_denial(missing: list[str], primary: Path) -> str:
		paths = ', '.join(((primary / rid).as_posix() for rid in missing))
		return f'ON-DEMAND-RULE-READ-GATE: Read required model_decision rule(s) in the current turn window before modifying code or running app deploy/sync: {paths}. Call read_file on the full rule file(s) without StartLine/EndLine/ByteOffset/offset/limit (or run worktree-begin --include-code-rules for code formatting), or obtain a SCOPE-1 grant on gate.on_demand_rule_read.'
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.__is_full_rule_read()`
	@staticmethod
	def __int_arg(args: Mapping[str, Any], keys: tuple[str, ...]) -> int | None:
		r: int | None = None
		for k in keys:
			val = args.get(k)
			if isinstance(val, int) and (not isinstance(val, bool)):
				r = val
				break
		return r
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.__is_harness_deploy_cmd()`
	@staticmethod
	def __is_deploy_invocation(inv: Any) -> bool:
		r = False
		if (not inv.is_non_exec) and inv.args:
			is_py_h = inv.is_python and 'script' == inv.python_target_kind and 'harness.py' == Path(inv.python_target).name.lower()
			is_direct_h = 'harness.py' == Path(inv.executable).name.lower() if inv.executable else False
			r = (is_py_h or is_direct_h) and inv.args[0].lower() in OnDemandRuleReadGate.DEPLOY_SUBCOMMANDS
		return r
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.record_allowed_read()`
	@classmethod
	def __is_full_rule_read(cls, target_path: Path, args: Mapping[str, Any] | None) -> bool:
		if not isinstance(args, Mapping):
			r = True
		else:
			bo = cls.__int_arg(args, ('ByteOffset', 'byte_offset'))
			start = cls.__int_arg(args, ('StartLine', 'start_line', 'offset'))
			end = cls.__int_arg(args, ('EndLine', 'end_line', 'limit'))
			if (None is not bo and 0 < bo) or (None is not start and 1 < start):
				r = False
			elif None is end:
				r = True
			else:
				r = target_path.is_file() and len(target_path.read_text(encoding='utf-8-sig', errors='replace').splitlines()) <= end
		return r
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.__required_for_writes()`
	@staticmethod
	def __is_governed_code_path(path: Path) -> bool:
		parts = OnDemandRuleReadGate.__unwrap_worktree_parts(path)
		if any((seg.lower() in OnDemandRuleReadGate.__META_DIR_SEGMENTS for seg in parts)):
			r = False
		elif path.suffix.lower() in OnDemandRuleReadGate.__MARKUP_SUFFIXES:
			r = True
		else:
			from Df.Harness.Tdd.CodeClassifier import CodeClassifier
			r = CodeClassifier.is_software_code_file(path)
		return r
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.__required_for_command()`
	@staticmethod
	def __is_harness_deploy_cmd(cmd: str) -> bool:
		from Df.Harness.Command.CommandParser import CommandParser
		return any((OnDemandRuleReadGate.__is_deploy_invocation(inv) for inv in CommandParser.parse_all(cmd)))
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.__trace_checkpoint_step()`
	@staticmethod
	def __last_checkpoint_from_rows(rows: Any) -> int:
		seq = rows or ()
		last_u = max((i for i, row in enumerate(seq) if isinstance(row, Mapping) and 'USER_INPUT' == row.get('type')), default=-1)
		tail = seq[last_u + 1:] if 0 <= last_u else seq
		steps = [row['step_index'] for row in tail if isinstance(row, Mapping) and 'CHECKPOINT' == row.get('type') and isinstance(row.get('step_index'), int) and (not isinstance(row.get('step_index'), bool))]
		return max(steps, default=0)
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.check_pre_tool()`
	@classmethod
	def __missing_required_rules(cls, binding: Mapping[str, Any], reqs: list[str]) -> list[str]:
		tdir, tk = (Path(binding['turns_dir']), str(binding['turn_key']))
		wm = cls.current_watermark(tdir, tk, binding=binding)
		return [rid for rid in reqs if not cls.has_rule_read(tdir, tk, rid, watermark=wm)]
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.__trace_checkpoint_step()`
	@staticmethod
	def __oc_compaction_step(binding: Mapping[str, Any]) -> int:
		from contextlib import closing, suppress
		import sqlite3
		raw_db, sid = (binding.get('db_path'), str(binding.get('session_id') or '').strip())
		db_p = Path(raw_db).resolve() if raw_db else None
		start = binding.get('native_start_step')
		r = 0
		if None is not db_p and db_p.is_file() and sid:
			with suppress(Exception), closing(sqlite3.connect(db_p.as_uri() + '?mode=ro', uri=True)) as conn:
				if isinstance(start, int) and (not isinstance(start, bool)):
					row = conn.execute("SELECT MAX(seq) FROM session_message WHERE session_id=? AND type='compaction' AND seq>=?", (sid, start)).fetchone()
				else:
					row = conn.execute("SELECT MAX(seq) FROM session_message WHERE session_id=? AND type='compaction' AND seq>=COALESCE((SELECT MAX(seq) FROM session_message WHERE session_id=? AND type='user'), 0)", (sid, sid)).fetchone()
				r = int(row[0]) if row and None is not row[0] else 0
		return r
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.has_rule_read()`
	# @used-by :meth:`OnDemandRuleReadGate.record_rule_read()`
	@staticmethod
	def __read_store(path: Path, turn_key: str) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if path.is_file():
			try:
				data = json.loads(path.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				data = None
			if isinstance(data, dict) and turn_key == str(data.get('turn_key') or '').strip():
				r = dict(data)
		return r
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.check_pre_tool()`
	@staticmethod
	def __required_for_command(args: Mapping[str, Any]) -> list[str]:
		cmd = str(args.get('CommandLine') or args.get('command') or args.get('cmd') or '').strip()
		return [OnDemandRuleReadGate.MAGENTO_DEPLOY_RULE_ID] if cmd and OnDemandRuleReadGate.__is_harness_deploy_cmd(cmd) else []
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.check_pre_tool()`
	@staticmethod
	def __required_for_writes(targets: list[Path], primary: Path) -> list[str]:
		gov = [p for p in targets if OnDemandRuleReadGate.__is_governed_code_path(p)]
		if not gov:
			r: list[str] = []
		else:
			from Df.Harness.App.AppRegistry import AppRegistry
			reqs = [OnDemandRuleReadGate.CODE_RULE_ID]
			apps, app_root, _ = AppRegistry.resolve_apps_and_root_for_paths(gov)
			if apps and None is not app_root:
				for fp in AppRegistry.rule_files_for_root(app_root, primary):
					if 'deploy' not in fp.name.lower():
						rid = OnDemandRuleReadGate.canonical_rule_id(fp)
						if None is not rid and rid not in reqs:
							reqs.append(rid)
			r = reqs
		return r
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.check_pre_tool()`
	# @used-by :meth:`OnDemandRuleReadGate.record_allowed_read()`
	@classmethod
	def __resolve_base_cwd(cls, args: Mapping[str, Any], payload: Mapping[str, Any]) -> Path | None:
		base = cls.__decode_dir(str(payload.get('cwd') or '')) or cls.__decode_dir(cls.__first_ws(payload.get('workspacePaths')))
		arg_d = cls.__first_arg(args, cls.__DIR_ARG_KEYS)
		if arg_d:
			dp = Path(arg_d)
			base = (base / dp).resolve() if None is not base and (not dp.is_absolute()) else dp.resolve()
		return base
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.__store_path()`
	# @used-by :meth:`OnDemandRuleReadGate.current_watermark()`
	@staticmethod
	def __safe_key(turn_key: str) -> str:
		return OnDemandRuleReadGate.__SAFE_KEY_RE.sub('_', str(turn_key or '').strip()).strip('_') or 'turn'
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.has_rule_read()`
	# @used-by :meth:`OnDemandRuleReadGate.record_rule_read()`
	@staticmethod
	def __store_path(turns_dir: Path, turn_key: str) -> Path:
		return Path(turns_dir) / 'read-digests' / f'{OnDemandRuleReadGate.__safe_key(turn_key)}-rules.json'
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.current_watermark()`
	@classmethod
	def __trace_checkpoint_step(cls, binding: Mapping[str, Any] | None) -> int:
		r = 0
		if isinstance(binding, Mapping):
			rows = binding.get('rows')
			if 'opencode' == str(binding.get('platform') or '').strip().lower() or binding.get('db_path'):
				r = max(cls.__oc_compaction_step(binding), cls.__last_checkpoint_from_rows(rows))
			elif rows:
				r = cls.__last_checkpoint_from_rows(rows)
			elif binding.get('log_file') and Path(binding['log_file']).is_file():
				from Df.Harness.Hook.TraceEventCache import TraceEventCache
				r = cls.__last_checkpoint_from_rows(TraceEventCache(Path(binding['log_file']), cwd=binding.get('canon_root')).run())
		return r
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.__is_governed_code_path()`
	@staticmethod
	def __unwrap_worktree_parts(path: Path) -> tuple[str, ...]:
		parts = path.parts
		r = parts
		for idx in range(len(parts) - 3):
			if ('\ua616', 'data', 'worktrees') == (parts[idx], parts[idx + 1].lower(), parts[idx + 2].lower()):
				r = parts[idx + 4:]
				break
		return r
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.__required_for_writes()`
	# @used-by :meth:`OnDemandRuleReadGate.record_allowed_read()`
	# @used-by tests/41–60/55.py::T55::t1
	@staticmethod
	def canonical_rule_id(path: str | Path) -> str | None:
		parts = [seg for seg in str(path or '').strip().replace('\\', '/').split('/') if seg]
		r: str | None = None
		if 2 <= len(parts) and parts[-1].lower().endswith('.md') and 'rules' == parts[-2].lower() and (3 > len(parts) or '.agents' != parts[-3].lower()):
			if 4 <= len(parts) and 'apps' == parts[-4].lower():
				r = f'apps/{parts[-3]}/rules/{parts[-1]}'
			else:
				r = f'rules/{parts[-1]}'
		return r
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :func:`agent_tools.gates.on_demand_rule_read.check()`
	# @used-by tests/41–60/55.py::T55::t10
	# @used-by tests/41–60/55.py::T55::t2
	# @used-by tests/41–60/55.py::T55::t3
	# @used-by tests/41–60/55.py::T55::t6
	# @used-by tests/41–60/55.py::T55::t9
	@classmethod
	def check_pre_tool(cls, name: str, args: Mapping[str, Any], payload: Mapping[str, Any] | None=None, *, primary: Path | None=None) -> str | None:
		r: str | None = None
		if isinstance(payload, Mapping) and payload:
			prim = cls.resolve_primary(primary)
			cwd = cls.__resolve_base_cwd(args, payload)
			reqs = cls.__required_for_command(args) if name in cls.__SHELL_TOOLS else cls.__required_for_writes(cls.__extract_write_targets(name, args, cwd), prim)
			if reqs:
				from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
				binding = ActiveTurnPointer.resolve_turn_context(payload)
				missing = cls.__missing_required_rules(binding, reqs) if None is not binding else []
				if missing:
					r = cls.__format_denial(missing, prim)
		return r
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.__precredit_code_rule()`
	# @used-by :meth:`OnDemandRuleReadGate.__missing_required_rules()`
	# @used-by :meth:`OnDemandRuleReadGate.record_allowed_read()`
	# @used-by tests/41–60/55.py::T55::t9
	@classmethod
	def current_watermark(cls, turns_dir: Path, turn_key: str, *, binding: Mapping[str, Any] | None=None) -> int:
		rec_step = 0
		rec_p = Path(turns_dir) / f'{cls.__safe_key(turn_key)}-checkpoint-recovery.json'
		if rec_p.is_file():
			try:
				doc = json.loads(rec_p.read_text(encoding='utf-8'))
				raw = doc.get('covered_checkpoint_step') if isinstance(doc, dict) else None
				rec_step = raw if isinstance(raw, int) and (not isinstance(raw, bool)) and 0 <= raw else 0
			except (OSError, ValueError):
				rec_step = 0
		return max(rec_step, cls.__trace_checkpoint_step(binding))
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.__missing_required_rules()`
	# @used-by tests/41–60/55.py::T55::t1
	# @used-by tests/41–60/55.py::T55::t10
	# @used-by tests/41–60/55.py::T55::t5
	# @used-by tests/41–60/55.py::T55::t8
	# @used-by tests/41–60/55.py::T55::t9
	@classmethod
	def has_rule_read(cls, turns_dir: Path, turn_key: str, rule_id: str, *, watermark: int=0) -> bool:
		data = cls.__read_store(cls.__store_path(turns_dir, turn_key), str(turn_key or '').strip())
		reads = data.get('rule_reads') if isinstance(data.get('rule_reads'), dict) else {}
		val = reads.get(str(rule_id or '').strip())
		return isinstance(val, int) and (not isinstance(val, bool)) and int(watermark) <= val
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__record_read_digest()`
	# @used-by tests/41–60/55.py::T55::t10
	# @used-by tests/41–60/55.py::T55::t2
	# @used-by tests/41–60/55.py::T55::t3
	@classmethod
	def record_allowed_read(cls, target_path: str | Path, args: Mapping[str, Any] | None, payload: Mapping[str, Any] | None=None) -> bool:
		r = False
		p = Path(target_path)
		if (not p.is_absolute()) and isinstance(payload, Mapping):
			base = cls.__resolve_base_cwd(args if isinstance(args, Mapping) else {}, payload)
			p = (base / p).resolve() if None is not base else p.resolve()
		rid = cls.canonical_rule_id(p) if cls.__is_full_rule_read(p, args) else None
		if None is not rid and isinstance(payload, Mapping) and payload:
			from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
			binding = ActiveTurnPointer.resolve_turn_context(payload)
			if None is not binding:
				tdir, tk = (Path(binding['turns_dir']), str(binding['turn_key']))
				r = cls.record_rule_read(tdir, tk, rid, watermark=cls.current_watermark(tdir, tk, binding=binding))
		return r
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.__precredit_code_rule()`
	# @used-by :meth:`OnDemandRuleReadGate.record_allowed_read()`
	# @used-by tests/41–60/55.py::T55::t1
	@classmethod
	def record_rule_read(cls, turns_dir: Path, turn_key: str, rule_id: str, *, watermark: int=0) -> bool:
		from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
		tk, rid, fp, r = (str(turn_key or '').strip(), str(rule_id or '').strip(), cls.__store_path(turns_dir, turn_key), False)
		if tk and rid:
			try:
				fp.parent.mkdir(parents=True, exist_ok=True)
				with dfh_locked(fp.with_suffix('.lock'), timeout=2.0):
					data = cls.__read_store(fp, tk)
					reads = dict(data.get('rule_reads')) if isinstance(data.get('rule_reads'), dict) else {}
					prev = reads.get(rid)
					reads[rid] = max(prev if isinstance(prev, int) and (not isinstance(prev, bool)) else 0, int(watermark))
					doc = {'checkpoint_watermark': max(int(data.get('checkpoint_watermark') or 0), int(watermark)), 'rule_reads': reads, 'turn_key': tk, 'updated_at': datetime.now(timezone.utc).isoformat()}
					dfh_replace_bytes(fp, (json.dumps(doc, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
					r = True
			except (OSError, TimeoutError, ValueError):
				r = False
		return r
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.attach_code_rules()`
	# @used-by :meth:`OnDemandRuleReadGate.check_pre_tool()`
	@staticmethod
	def resolve_primary(primary: Path | str | None=None) -> Path:
		if None is not primary:
			r = Path(primary).resolve()
		else:
			local_p = Path(__file__).resolve().parents[4]
			if (local_p / OnDemandRuleReadGate.CODE_RULE_ID).is_file():
				r = local_p
			else:
				from Df.Harness.lib.path_resolve import dfh_var_value
				r = Path(dfh_var_value('HARNESS_CODE')).resolve()
		return r