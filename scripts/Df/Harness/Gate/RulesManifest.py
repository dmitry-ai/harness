# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
from Df.Harness.Gate.RulesBudgetPolicy import RulesBudgetPolicy
import json
import math
import re
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
class RulesManifest:
	ALLOWED_TRIGGERS = frozenset({'always_on', 'model_decision'})
	# 2026-12-28
	# "Project Codex-free OpenCode workspace AGENTS.md adapter in NativeBuilder":
	# https://github.com/dmitry-ai/harness/issues/1157
	CODEX_LEAK_RE = re.compile(r'(?:--platform\s+codex\b|\bCODEX_THREAD_ID\b|\bCODEX_HOME\b|^#\s*Codex\b)', re.I | re.M)
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	DEFAULT_POLICY = RulesBudgetPolicy()
	__FRONTMATTER_RE = re.compile(r'^---\r?\n(.*?)\r?\n---\r?\n?', re.S)
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :func:`agent_tools.rules_manifest.validate_shared_rules_for_doctor()`
	# @used-by tests/41–60/47.py::T47::t4
	def __init__(self, primary: Path, *, max_file_bytes: int | None=None, max_always_on_bytes: int | None=DEFAULT_POLICY.max_always_on_bytes, max_always_on_tokens: int | None=DEFAULT_POLICY.max_always_on_tokens) -> None:
		self.__primary = Path(primary)
		self.__policy = RulesBudgetPolicy.from_overrides(max_file_bytes=max_file_bytes, max_always_on_bytes=max_always_on_bytes, max_always_on_tokens=max_always_on_tokens)
		self.__check_always_on_bytes = None is not max_always_on_bytes
		self.__check_always_on_tokens = None is not max_always_on_tokens
	# @used-by :func:`agent_tools.rules_manifest.validate_shared_rules_for_doctor()`
	# @used-by tests/41–60/47.py::T47::t4
	def validate_for_doctor(self) -> tuple[list[Path], dict[str, int], dict]:
		entries = RulesManifest.scan_rules(self.__primary)
		if not entries:
			raise ValueError('Rules are missing in shared rules directory')
		for entry in entries:
			# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
			RulesManifest.__validate_rule_entry(entry, self.__policy)
		always = [e for e in entries if 'always_on' == e['trigger']]
		on_demand = [e for e in entries if 'model_decision' == e['trigger']]
		always_bytes = sum((e['bytes'] for e in always))
		always_tokens = sum((e['estimated_tokens'] for e in always))
		# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
		if self.__check_always_on_bytes and self.__policy.max_always_on_bytes < always_bytes:
			raise ValueError(f'Aggregate always_on rules ({always_bytes} bytes) exceed the {self.__policy.max_always_on_bytes:,}-byte budget')
		if self.__check_always_on_tokens and self.__policy.max_always_on_tokens < always_tokens:
			raise ValueError(f'Aggregate always_on rules ({always_tokens} estimated tokens) exceed the {self.__policy.max_always_on_tokens:,}-token budget')
		meta = RulesManifest.__build_doctor_rule_meta(self.__primary, always, on_demand, always_bytes, always_tokens)
		return ([e['path'] for e in entries], {e['name']: e['bytes'] for e in entries}, meta)
	# @used-by :meth:`RulesManifest.validate_for_doctor()`
	@staticmethod
	def __build_doctor_rule_meta(primary: Path, always: list[dict], on_demand: list[dict], always_bytes: int, always_tokens: int) -> dict:
		from Df.Harness.Gate.RulesAuditor import RulesAuditor
		audit = RulesAuditor(primary).audit()
		return {'always_on_rules': [e['name'] for e in always], 'model_decision_rules': [e['name'] for e in on_demand], 'always_on_rule_bytes': always_bytes, 'always_on_estimated_tokens': always_tokens, 'rules_audit': {'valid': audit['valid'], 'issue_count': audit['issue_count'], 'issues': audit['issues'], 'total_always_on_bytes': audit['total_always_on_bytes'], 'total_always_on_tokens': audit['total_always_on_tokens']}}
	# 2026-12-27 "Align cross-platform model_decision and app rule projections": https://github.com/dmitry-ai/harness/issues/1023
	# @used-by :meth:`RulesManifest.render_codex_loader()`
	# @used-by :meth:`RulesManifest.render_on_demand_catalog()`
	# @used-by :meth:`RulesManifest.render_opencode_loader()`
	@staticmethod
	def __classify_local_rules(local, prim: Path, disp: Path) -> tuple[list[Path], list[tuple[Path, str]]]:
		always: list[Path] = []
		on_demand: list[tuple[Path, str]] = []
		prim_res = prim.resolve()
		for raw in local:
			p = Path(raw)
			shown = disp / p.resolve().relative_to(prim_res) if p.is_file() and p.resolve().is_relative_to(prim_res) else p
			meta = RulesManifest.__safe_read_frontmatter(p)
			if 'model_decision' == meta.get('trigger'):
				on_demand.append((shown, RulesManifest.__clean_desc(meta)))
			else:
				always.append(shown)
		return (always, on_demand)
	# 2026-12-27 "Align cross-platform model_decision and app rule projections": https://github.com/dmitry-ai/harness/issues/1023
	# @used-by :meth:`RulesManifest.__classify_local_rules()`
	# @used-by :meth:`RulesManifest.__split_codex_rule_paths()`
	@staticmethod
	def __clean_desc(meta: dict[str, str]) -> str:
		return (meta.get('description') or '').strip() or 'Read when relevant'
	# 2026-12-27 "Align cross-platform model_decision and app rule projections": https://github.com/dmitry-ai/harness/issues/1023
	# @used-by :meth:`RulesManifest.__format_on_demand_lines()`
	@staticmethod
	def __dedup_on_demand(entries: list[tuple[Path, str]]) -> list[tuple[Path, str]]:
		seen: set[str] = set()
		out: list[tuple[Path, str]] = []
		for path, desc in entries:
			key = path.as_posix()
			if key not in seen:
				seen.add(key)
				out.append((path, desc))
		return out
	# 2026-12-27 "Align cross-platform model_decision and app rule projections": https://github.com/dmitry-ai/harness/issues/1023
	# @used-by :meth:`RulesManifest.render_codex_loader()`
	# @used-by :meth:`RulesManifest.render_on_demand_catalog()`
	# @used-by :meth:`RulesManifest.render_opencode_loader()`
	@staticmethod
	def __format_on_demand_lines(entries: list[tuple[Path, str]]) -> list[str]:
		merged = RulesManifest.__dedup_on_demand(entries)
		return ['On-demand rules (trigger: model_decision — read before executing matching work):  ', *(f'- {path.as_posix()} — {desc}  ' for path, desc in merged)] if merged else []
	# @used-by :meth:`RulesManifest.parse_frontmatter()`
	@staticmethod
	def __parse_frontmatter_value(raw: str) -> str:
		val = raw.strip()
		if val.startswith('"') and val.endswith('"'):
			try:
				r = str(json.loads(val))
			except ValueError:
				r = val.strip('"')
		else:
			r = val.strip("'") if val.startswith("'") and val.endswith("'") else val
		return r
	# 2026-12-27 "Align cross-platform model_decision and app rule projections": https://github.com/dmitry-ai/harness/issues/1023
	# @used-by :meth:`RulesManifest.__classify_local_rules()`
	# @used-by :meth:`RulesManifest.__split_codex_rule_paths()`
	@staticmethod
	def __safe_read_frontmatter(path: Path) -> dict[str, str]:
		r: dict[str, str] = {}
		if path.is_file():
			try:
				r = RulesManifest.parse_frontmatter(path.read_text(encoding='utf-8-sig', errors='replace'))
			except OSError:
				r = {}
		return r
	# @used-by :meth:`RulesManifest.render_codex_loader()`
	# @used-by :meth:`RulesManifest.render_on_demand_catalog()`
	# @used-by :meth:`RulesManifest.render_opencode_loader()`
	@staticmethod
	def __split_codex_rule_paths(primary: Path, display_root: Path | None=None) -> tuple[list[Path], list[tuple[Path, str]]]:
		disp = Path(display_root) if None is not display_root else Path(primary)
		always_paths: list[Path] = []
		on_demand: list[tuple[Path, str]] = []
		for path in sorted((Path(primary) / 'rules').glob('*.md')):
			# 2026-12-27 "Align cross-platform model_decision and app rule projections": https://github.com/dmitry-ai/harness/issues/1023
			meta = RulesManifest.__safe_read_frontmatter(path)
			shown = disp / 'rules' / path.name
			if 'model_decision' == meta.get('trigger'):
				on_demand.append((shown, RulesManifest.__clean_desc(meta)))
			else:
				always_paths.append(shown)
		return (always_paths, on_demand)
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :meth:`RulesManifest.validate_for_doctor()`
	@staticmethod
	def __validate_rule_entry(entry: dict, policy: RulesBudgetPolicy) -> None:
		trig = entry['trigger']
		if trig not in RulesManifest.ALLOWED_TRIGGERS:
			raise ValueError(f"Shared rule {entry['name']} has unsupported or missing trigger {trig!r}; expected one of {sorted(RulesManifest.ALLOWED_TRIGGERS)}")
		limit = policy.limit_for_trigger(trig)
		if limit < entry['bytes']:
			raise ValueError(f"Rule {entry['name']} ({entry['bytes']} bytes) exceeds the {limit:,}-byte per-file limit for trigger {trig}")
		if 'model_decision' == trig and (not entry['description'].strip()):
			raise ValueError(f"Shared rule {entry['name']} with trigger: model_decision requires a non-empty description")
	# @used-by :func:`agent_tools.rules_manifest.estimate_tokens()`
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.__build_rule_entry()`
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.__inspect_workspace_auto_files()`
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.__prospective_always_on_totals()`
	# @used-by :meth:`RulesManifest.inspect_rule()`
	@staticmethod
	def estimate_tokens(text: str) -> int:
		raw_len = len((text or '').encode('utf-8'))
		return math.ceil(raw_len / 3.5) if 0 < raw_len else 0
	# @used-by :func:`agent_tools.rules_manifest.inspect_shared_rule()`
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.__build_rule_entry()`
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.__prospective_always_on_totals()`
	# @used-by :meth:`RulesManifest.scan_rules()`
	@staticmethod
	def inspect_rule(path: Path) -> dict:
		raw = Path(path).read_bytes()
		text = raw.decode('utf-8-sig', errors='replace')
		meta = RulesManifest.parse_frontmatter(text)
		return {'path': Path(path), 'name': Path(path).name, 'bytes': len(raw), 'lines': len(text.splitlines()), 'words': len(text.split()), 'estimated_tokens': RulesManifest.estimate_tokens(text), 'trigger': str(meta.get('trigger') or '').strip(), 'description': str(meta.get('description') or '').strip()}
	# 2026-12-28
	# "Project Codex-free OpenCode workspace AGENTS.md adapter in NativeBuilder":
	# https://github.com/dmitry-ai/harness/issues/1157
	# @used-by :meth:`Df.Harness.Gate.RulesAuditChecker.RulesAuditChecker.is_generated_codex_adapter()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutCleanRestoreSpecification.MainCheckoutCleanRestoreSpecification.__is_generated_agents_head()`
	# @used-by tests/41–60/58.py::T58::t7
	@staticmethod
	def is_generated_workspace_adapter(filename: str, text: str) -> bool:
		r = False
		if 'agents.md' == str(filename or '').strip().lower():
			lines = [ln.strip() for ln in (text or '').splitlines() if ln.strip()][:2]
			hdr = lines[0].lower() if lines else ''
			has_gen = 2 == len(lines) and lines[1].startswith('<!-- Generated from ') and lines[1].endswith('; run harness.py build-native to update. -->')
			r = has_gen and (hdr.startswith('# codex:') or ('# harness: opencode' == hdr and None is RulesManifest.CODEX_LEAK_RE.search(text or '')))
		return r
	# @used-by :func:`agent_tools.rules_manifest.parse_rule_frontmatter()`
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.__build_rule_entry()`
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.__check_shared_rule_content()`
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.__prospective_always_on_totals()`
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.check_projected_shared_rule()`
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.check_shared_rule_semantic_ratchet()`
	# @used-by :meth:`Df.Harness.Gate.RulesBudgetGate.RulesBudgetGate.__check_local_content()`
	# @used-by :meth:`RulesManifest.__safe_read_frontmatter()`
	# @used-by :meth:`RulesManifest.inspect_rule()`
	@staticmethod
	def parse_frontmatter(text: str) -> dict[str, str]:
		match = RulesManifest.__FRONTMATTER_RE.match(text or '')
		values: dict[str, str] = {}
		for line in match.group(1).splitlines() if match else ():
			key, sep, raw_val = line.partition(':')
			if sep and key.strip() and (not key.startswith(' ')):
				values[key.strip()] = RulesManifest.__parse_frontmatter_value(raw_val)
		return values
	# @used-by :func:`agent_tools.rules_manifest.render_codex_loader()`
	# @used-by tests/201–220/212.py::T212::t5
	# @used-by tests/41–60/58.py::T58::t1
	@staticmethod
	def render_codex_loader(primary: Path, local=(), *, restore_global: bool=True, display_root: Path | None=None) -> str:
		prim = Path(primary)
		disp = Path(display_root) if None is not display_root else prim
		always_paths, shared_od = RulesManifest.__split_codex_rule_paths(prim, disp)
		# 2026-12-27 "Align cross-platform model_decision and app rule projections": https://github.com/dmitry-ai/harness/issues/1023
		loc_always, loc_od = RulesManifest.__classify_local_rules(local, prim, disp)
		paths = [*always_paths, disp / 'platforms/codex.md', *loc_always]
		lines = ['Read the listed canonical rule sources before executing the task.  ', 'Shared always_on rules and the Codex adapter are mandatory in every new chat, including child subagents.  ', 'For project-specific sources, honor the frontmatter trigger; links are not copies of the rules.  ']
		if restore_global:
			lines.extend([f'''First run the Python tool "{(disp / 'scripts/harness.py').as_posix()}" policy-instructions --platform codex; apply the returned global developer_instructions of the active profile in addition to these rules.  ''', 'That command reads only the required TOML key rather than the entire configuration file.  '])
		lines.extend((f'- {path.as_posix()}' for path in dict.fromkeys(paths)))
		# 2026-12-27 "Align cross-platform model_decision and app rule projections": https://github.com/dmitry-ai/harness/issues/1023
		lines.extend(RulesManifest.__format_on_demand_lines([*shared_od, *loc_od]))
		# 2026-12-31
		# "Remove obsolete --no-optional-locks boilerplate from RulesManifest loaders":
		# https://github.com/dmitry-ai/harness/issues/1509
		lines.extend(['Then, in the exact project root of the current chat, read local .agents/rules/*.md and .agents/rules.json.  ', 'Read all additional path sources from rules.json while honoring their trigger; you do not need to re-read the shared rules directory.  ', 'Never pick a neighboring project.  ', 'If the root of the current task is unknown, determine it from the explicit chat binding.  ', f'''For the established root of every turn, run the Python tool "{(disp / 'scripts/harness.py').as_posix()}" turn-begin "<exact root of current chat>" --platform codex; the UUID is read from CODEX_THREAD_ID and the profile from CODEX_HOME.  ''', 'FILE-3 and EXEC-5 also apply to ordinary analytical responses and .agents investigations; the article/proposal profile does not define their scope.  ', 'Read rules in batches without Get-Content output truncation and do not bundle git calls with initial rule reading before turn-begin completes.  ', 'Before publishing the final response, the primary agent runs answer-prepare with the exact UTF-8 bytes per references/turn-completion.md; a child subagent does not maintain the user journal.  '])
		return '\n'.join(lines)
	# 2026-12-27 "Align cross-platform model_decision and app rule projections": https://github.com/dmitry-ai/harness/issues/1023
	# @used-by :meth:`Df.Harness.Arch.NativeRole.NativeRole.populate_antigravity()`
	# @used-by :meth:`Df.Harness.Arch.NativeRole.NativeRole.populate_opencode()`
	# @used-by tests/41–60/58.py::T58::t2
	@staticmethod
	def render_on_demand_catalog(primary: Path, display_root: Path | None=None, *, local=()) -> list[str]:
		prim = Path(primary)
		disp = Path(display_root) if None is not display_root else prim
		_, shared_od = RulesManifest.__split_codex_rule_paths(prim, disp)
		_, loc_od = RulesManifest.__classify_local_rules(local, prim, disp)
		return RulesManifest.__format_on_demand_lines([*shared_od, *loc_od])
	# 2026-12-28
	# "Project Codex-free OpenCode workspace AGENTS.md adapter in NativeBuilder":
	# https://github.com/dmitry-ai/harness/issues/1157
	# @used-by :meth:`Df.Harness.Config.NativeBuilder.NativeBuilder.__prepare_opencode_outputs()`
	# @used-by tests/201–220/212.py::T212::t5
	# @used-by tests/41–60/58.py::T58::t7
	@staticmethod
	def render_opencode_loader(primary: Path, local=(), *, display_root: Path | None=None) -> str:
		prim = Path(primary)
		disp = Path(display_root) if None is not display_root else prim
		always_paths, shared_od = RulesManifest.__split_codex_rule_paths(prim, disp)
		loc_always, loc_od = RulesManifest.__classify_local_rules(local, prim, disp)
		paths = [*always_paths, disp / 'platforms/opencode.md', *loc_always]
		lines = ['Read the listed canonical rule sources before executing the task.  ', 'Shared always_on rules and the OpenCode adapter are mandatory in every new session, including child subagents.  ', 'For project-specific sources, honor the frontmatter trigger; links are not copies of the rules.  ']
		lines.extend((f'- {path.as_posix()}' for path in dict.fromkeys(paths)))
		lines.extend(RulesManifest.__format_on_demand_lines([*shared_od, *loc_od]))
		# 2026-12-31
		# "Remove obsolete --no-optional-locks boilerplate from RulesManifest loaders":
		# https://github.com/dmitry-ai/harness/issues/1509
		lines.extend(['Then, in the exact project root of the current session, read local .agents/rules/*.md and .agents/rules.json.  ', 'Read all additional path sources from rules.json while honoring their trigger; you do not need to re-read the shared rules directory.  ', 'Never pick a neighboring project.  ', 'If the root of the current task is unknown, determine it from the explicit session binding.  ', f'''For the established root of every turn, run the Python tool "{(disp / 'scripts/harness.py').as_posix()}" turn-begin "<exact root of current session>" --platform opencode; the session ID is read from OPENCODE_SESSION_ID.  ''', 'FILE-3 and EXEC-5 also apply to ordinary analytical responses and .agents investigations; the article/proposal profile does not define their scope.  ', 'Before publishing the final response, the primary agent runs answer-prepare with the exact UTF-8 bytes and --platform opencode per references/turn-completion.md; a child subagent does not maintain the user journal.  '])
		return '\n'.join(lines)
	# @used-by :func:`agent_tools.rules_manifest.resolve_rules_primary()`
	@staticmethod
	def resolve_primary(primary: str | Path | None, fallback: Path) -> Path:
		if None is not primary:
			r = Path(primary)
		else:
			from agent_tools.path_cache import resolve_code_anchor
			checkout = Path(__file__).resolve().parents[4]
			is_wt = (checkout / '.git').is_file() and (checkout / 'rules').is_dir() and resolve_code_anchor(checkout).resolve() == Path(fallback).resolve()
			r = checkout if is_wt else Path(fallback)
		return r
	# @used-by :func:`agent_tools.rules_manifest.scan_shared_rules()`
	# @used-by :meth:`RulesManifest.validate_for_doctor()`
	@staticmethod
	def scan_rules(primary: Path) -> list[dict]:
		return [RulesManifest.inspect_rule(p) for p in sorted((Path(primary) / 'rules').glob('*.md'))]
