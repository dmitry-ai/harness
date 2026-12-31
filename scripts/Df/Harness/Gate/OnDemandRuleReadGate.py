# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
# 2026-12-31
# "Convert OnDemandRuleReadGate to atomic advisory auto-credit":
# https://github.com/dmitry-ai/harness/issues/1520
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
class OnDemandRuleReadGate:
	CODE_RULE_ID = 'rules/11-code-formatting.md'
	NAME = 'ON-DEMAND-RULE-READ-GATE'
	PRIORITY = 12
	# 2026-12-31
	# "Convert OnDemandRuleReadGate to atomic advisory auto-credit":
	# https://github.com/dmitry-ai/harness/issues/1520
	TOOLS = frozenset({'apply_patch', 'edit', 'edit_file', 'multi_replace_file_content', 'patch', 'replace_file_content', 'write', 'write_file', 'write_to_file'}) | ShellCallNormalizer.SHELL_TOOLS
	__DIR_ARG_KEYS = ('Cwd', 'DirectoryPath', 'workdir')
	__MARKUP_SUFFIXES = frozenset({'.htm', '.html', '.ini', '.json', '.less', '.phtml', '.xml'})
	__META_DIR_SEGMENTS = frozenset({'.agents', '.codex', '.gemini', '.git', 'ꘖ', 'ꙮ'})
	__PATCH_FILE_PREFIXES = ('*** Add File:', '*** Delete File:', '*** Move to:', '*** Update File:')
	__PATCH_KEYS = ('diff', 'input', 'patch', 'patchText')
	__SHELL_TOOLS = ShellCallNormalizer.SHELL_TOOLS
	__WRITE_PATH_KEYS = ('AbsolutePath', 'FilePath', 'Path', 'TargetFile', 'filePath', 'file_path', 'path')
	# 2026-12-31
	# "Convert OnDemandRuleReadGate to atomic advisory auto-credit":
	# https://github.com/dmitry-ai/harness/issues/1520
	# @used-by :meth:`OnDemandRuleReadGate.check_pre_tool()`
	@classmethod
	def __build_advisory(cls, binding: Mapping[str, Any], missing: list[str], wm: int, primary: Path) -> dict[str, Any]:
		card = cls.__format_rule_card(missing, primary)
		scope = f"child:{binding.get('actor_id') or binding.get('session_id') or ''}" if binding.get('is_child') else 'primary'
		b_snap, m_snap = (dict(binding), sorted(missing))
		ov = f"{scope}:{wm}:{','.join(m_snap)}"
		return {'advisory': {'hint': card, 'on_allow': lambda b=b_snap, m=m_snap, w=wm: cls.__credit_missing(b, m, w), 'override_reason': ov, 'rule_id': cls.NAME}, 'decision': 'allow', 'reason': f'[HARNESS HINT] ({cls.NAME}): {card}'}
	# 2026-12-31
	# "Convert OnDemandRuleReadGate to atomic advisory auto-credit":
	# https://github.com/dmitry-ai/harness/issues/1520
	# @used-by :meth:`OnDemandRuleReadGate.__build_advisory()`
	@staticmethod
	def __credit_missing(binding: Mapping[str, Any], rule_ids: list[str], watermark: int) -> None:
		from Df.Harness.Gate.RuleReadWindowStore import RuleReadWindowStore
		RuleReadWindowStore.from_binding(binding).record_reads(rule_ids, watermark=watermark)
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.__resolve_base_cwd()`
	@staticmethod
	def __decode_dir(raw: str) -> Path | None:
		s = str(raw or '').strip()
		if s.lower().startswith('file://'):
			from Df.Core.Codec.FileUriCodec import FileUriCodec
			s = FileUriCodec.decode_file_uri(s)
		return Path(s).resolve() if s else None
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`OnDemandRuleReadGate.__required_for_command()`
	@classmethod
	def __deploy_rules_for_cmd(cls, cmd: str, primary: Path) -> list[str]:
		from Df.Harness.App.AppRegistry import AppRegistry
		from Df.Harness.Command.CommandParser import CommandParser
		r: list[str] = []
		for inv in CommandParser.parse_all(cmd):
			hit = CommandParser.classify_invocation(inv)
			if None is not hit and hit[0] in ('harness', 'upwork_project') and hit[1]:
				for fp in AppRegistry.deploy_rules_for_subcommand(hit[1], primary=primary):
					rid = cls.canonical_rule_id(fp)
					if None is not rid and rid not in r:
						r.append(rid)
		return r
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
	# 2026-12-31
	# "Convert OnDemandRuleReadGate to atomic advisory auto-credit":
	# https://github.com/dmitry-ai/harness/issues/1520
	# @used-by :meth:`OnDemandRuleReadGate.__build_advisory()`
	@classmethod
	def __format_rule_card(cls, missing: list[str], primary: Path) -> str:
		items: list[str] = []
		for rid in missing:
			fp = primary / rid
			heads = cls.__rule_headings(fp)
			items.append(f'{fp.as_posix()} [{heads}]' if heads else fp.as_posix())
		return f"Auto-credited required model_decision rule(s): {'; '.join(items)}."
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.__is_full_rule_read()`
	@staticmethod
	def __int_arg(args: Mapping[str, Any], keys: tuple[str, ...]) -> int | None:
		r: int | None = None
		for k in keys:
			val = args.get(k)
			if int is type(val):
				r = val
				break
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
	# @used-by :meth:`OnDemandRuleReadGate.check_pre_tool()`
	@classmethod
	def __missing_required_rules(cls, binding: Mapping[str, Any], reqs: list[str]) -> tuple[list[str], int]:
		# 2026-12-27
		# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
		# https://github.com/dmitry-ai/harness/issues/1112
		from Df.Harness.Gate.RuleReadWindowStore import RuleReadWindowStore
		store = RuleReadWindowStore.from_binding(binding)
		wm = store.watermark(binding)
		# 2026-12-31
		# "Convert OnDemandRuleReadGate to atomic advisory auto-credit":
		# https://github.com/dmitry-ai/harness/issues/1520
		return ([rid for rid in reqs if not store.has_read(rid, watermark=wm)], wm)
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.check_pre_tool()`
	@classmethod
	def __required_for_command(cls, args: Mapping[str, Any], cwd: Path | None, primary: Path) -> list[str]:
		cmd = str(args.get('CommandLine') or args.get('command') or args.get('cmd') or '').strip()
		if not cmd:
			r: list[str] = []
		else:
			# 2026-12-27
			# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
			# https://github.com/dmitry-ai/harness/issues/1112
			from Df.Harness.Tdd.CommandInspector import CommandInspector
			r = cls.__deploy_rules_for_cmd(cmd, primary)
			for rid in cls.__required_for_writes(CommandInspector.shell_write_targets(cmd, cwd=cwd), primary):
				if rid not in r:
					r.append(rid)
		return r
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.__required_for_command()`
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
				# 2026-12-27
				# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
				# https://github.com/dmitry-ai/harness/issues/1112
				deploy_set = {p.resolve() for p in AppRegistry.deploy_rule_files_for_root(app_root, primary)}
				for fp in AppRegistry.rule_files_for_root(app_root, primary):
					if fp.resolve() not in deploy_set:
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
	# 2026-12-31
	# "Convert OnDemandRuleReadGate to atomic advisory auto-credit":
	# https://github.com/dmitry-ai/harness/issues/1520
	# @used-by :meth:`OnDemandRuleReadGate.__format_rule_card()`
	@staticmethod
	def __rule_headings(path: Path) -> str:
		heads: list[str] = []
		if path.is_file():
			try:
				for ln in path.read_text(encoding='utf-8-sig', errors='replace').splitlines():
					if ln.startswith('## '):
						heads.append(ln[3:].strip())
						if 4 <= len(heads):
							break
			except OSError:
				heads = []
		return ', '.join(heads)
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`OnDemandRuleReadGate.__is_governed_code_path()`
	@staticmethod
	def __unwrap_worktree_parts(path: Path) -> tuple[str, ...]:
		parts = path.parts
		r = parts
		for idx in range(len(parts) - 3):
			if ('ꘖ', 'data', 'worktrees') == (parts[idx], parts[idx + 1].lower(), parts[idx + 2].lower()):
				r = parts[idx + 4:]
				break
		return r
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.__app_code_rule_entries()`
	# @used-by :meth:`OnDemandRuleReadGate.__deploy_rules_for_cmd()`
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
	# @used-by tests/201–220/217.py::T217::t1
	# @used-by tests/201–220/217.py::T217::t5
	# @used-by tests/41–60/55.py::T55::t10
	# @used-by tests/41–60/55.py::T55::t2
	# @used-by tests/41–60/55.py::T55::t3
	# @used-by tests/41–60/55.py::T55::t6
	# @used-by tests/41–60/55.py::T55::t9
	# @used-by tests/81–100/98.py::T98::t1
	# @used-by tests/81–100/98.py::T98::t10
	# @used-by tests/81–100/98.py::T98::t2
	# @used-by tests/81–100/98.py::T98::t4
	# @used-by tests/81–100/98.py::T98::t6
	# @used-by tests/81–100/98.py::T98::t9
	@classmethod
	def check_pre_tool(cls, name: str, args: Mapping[str, Any], payload: Mapping[str, Any] | None=None, *, primary: Path | None=None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if isinstance(payload, Mapping) and payload:
			prim = cls.resolve_primary(primary)
			cwd = cls.__resolve_base_cwd(args, payload)
			# 2026-12-27
			# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
			# https://github.com/dmitry-ai/harness/issues/1112
			reqs = cls.__required_for_command(args, cwd, prim) if name in cls.__SHELL_TOOLS else cls.__required_for_writes(cls.__extract_write_targets(name, args, cwd), prim)
			if reqs:
				from Df.Harness.Gate.RuleReadWindowStore import RuleReadWindowStore
				binding = RuleReadWindowStore.resolve_actor_binding(payload)
				# 2026-12-31
				# "Convert OnDemandRuleReadGate to atomic advisory auto-credit":
				# https://github.com/dmitry-ai/harness/issues/1520
				missing, wm = cls.__missing_required_rules(binding, reqs) if None is not binding else ([], 0)
				if missing and None is not binding:
					r = cls.__build_advisory(binding, missing, wm, prim)
		return r
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by tests/41–60/55.py::T55::t9
	@classmethod
	def current_watermark(cls, turns_dir: Path, turn_key: str, *, binding: Mapping[str, Any] | None=None) -> int:
		# 2026-12-27
		# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
		# https://github.com/dmitry-ai/harness/issues/1112
		from Df.Harness.Gate.RuleReadWindowStore import RuleReadWindowStore
		return RuleReadWindowStore.current_watermark(turns_dir, turn_key, binding=binding)
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by tests/201–220/217.py::T217::t1
	# @used-by tests/201–220/217.py::T217::t2
	# @used-by tests/201–220/217.py::T217::t3
	# @used-by tests/201–220/217.py::T217::t5
	# @used-by tests/41–60/55.py::T55::t1
	# @used-by tests/41–60/55.py::T55::t10
	# @used-by tests/41–60/55.py::T55::t4
	# @used-by tests/41–60/55.py::T55::t5
	# @used-by tests/41–60/55.py::T55::t8
	# @used-by tests/41–60/55.py::T55::t9
	@classmethod
	def has_rule_read(cls, turns_dir: Path, turn_key: str, rule_id: str, *, watermark: int=0) -> bool:
		# 2026-12-27
		# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
		# https://github.com/dmitry-ai/harness/issues/1112
		from Df.Harness.Gate.RuleReadWindowStore import RuleReadWindowStore
		return RuleReadWindowStore(turns_dir, turn_key).has_read(rule_id, watermark=watermark)
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`Df.Harness.Gate.PreToolPostAllowRecorder.PreToolPostAllowRecorder.__record_read_digest()`
	# @used-by tests/41–60/55.py::T55::t10
	# @used-by tests/41–60/55.py::T55::t2
	# @used-by tests/41–60/55.py::T55::t3
	# @used-by tests/81–100/98.py::T98::t1
	# @used-by tests/81–100/98.py::T98::t2
	@classmethod
	def record_allowed_read(cls, target_path: str | Path, args: Mapping[str, Any] | None, payload: Mapping[str, Any] | None=None) -> bool:
		r = False
		p = Path(target_path)
		if (not p.is_absolute()) and isinstance(payload, Mapping):
			base = cls.__resolve_base_cwd(args if isinstance(args, Mapping) else {}, payload)
			p = (base / p).resolve() if None is not base else p.resolve()
		rid = cls.canonical_rule_id(p) if cls.__is_full_rule_read(p, args) else None
		if None is not rid and isinstance(payload, Mapping) and payload:
			# 2026-12-27
			# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
			# https://github.com/dmitry-ai/harness/issues/1112
			from Df.Harness.Gate.RuleReadWindowStore import RuleReadWindowStore
			binding = RuleReadWindowStore.resolve_actor_binding(payload)
			if None is not binding:
				store = RuleReadWindowStore.from_binding(binding)
				r = store.record_read(rid, watermark=store.watermark(binding))
		return r
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by tests/41–60/55.py::T55::t1
	@classmethod
	def record_rule_read(cls, turns_dir: Path, turn_key: str, rule_id: str, *, watermark: int=0) -> bool:
		# 2026-12-27
		# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
		# https://github.com/dmitry-ai/harness/issues/1112
		from Df.Harness.Gate.RuleReadWindowStore import RuleReadWindowStore
		return RuleReadWindowStore(turns_dir, turn_key).record_read(rule_id, watermark=watermark)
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