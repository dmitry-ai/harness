# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Command.CommandParser import CommandParser
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
class JournalWriteGate:
	NAME = 'FILE-3-JOURNAL-GATE'
	PRIORITY = 50
	TOOLS = frozenset({'run_command', 'write_file', 'edit_file'})
	__DIR_KINDS = frozenset({'req', 'res', '\u227a', '\u227b'})
	# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
	# @used-by :meth:`JournalWriteGate.check()`
	# @uses :meth:`Df.Harness.Aspect.Checks.TurnStatePerimeterCheck.TurnStatePerimeterCheck.evaluate()`
	@staticmethod
	def __check_turn_perimeter(name: str, args: dict, payload: dict | None) -> str | None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		eff_payload = {**(payload or {}), 'toolCall': {'args': args, 'name': name}}
		tgt, ctx = StageAdapter.for_pre_tool(eff_payload, surface='shell' if 'run_command' == name else None)
		pol = StageAdapter.resolve_policy_for_pre_tool(eff_payload, target_path=tgt.path or None)
		if pol.grants_aspect('gate.journal_write', tgt.surface):
			r: str | None = None
		else:
			viols = GateEngine(AspectCatalog.sub_registry(('file3.turn_state_perimeter',))).evaluate(Stage.PRE_TOOL, tgt, ctx, pol)['violations']
			r = viols[0].message if viols else None
		return r
	# 2026-12-23 "Enforce turns state perimeter and locked ActiveTurnPointer policy projection": https://github.com/dmitry-ai/harness/issues/847
	# @used-by :meth:`JournalWriteGate.__may_touch_turns()`
	@staticmethod
	def __extract_path_blob(args: dict, cwd_raw: str) -> str:
		p_raw = next((str(args[k]) for k in ('Path', 'TargetFile', 'AbsolutePath', 'path') if args.get(k)), '')
		res = p_raw
		if p_raw:
			try:
				cand = Path(p_raw)
				res = str((Path(cwd_raw) / cand).resolve() if cwd_raw and (not cand.is_absolute()) else cand.resolve())
			except OSError:
				res = p_raw
		return f'{p_raw} {res} {cwd_raw}'
	# @used-by :meth:`JournalWriteGate.__is_journal_path()`
	@staticmethod
	def __is_bucket(seg: str) -> bool:
		parts = seg.replace('\u2013', '-').split('-')
		return 2 == len(parts) and all((p.isdigit() for p in parts))
	# @used-by :meth:`JournalWriteGate.check()`
	@staticmethod
	def __is_journal_path(raw_path: str) -> bool:
		parts = [p for p in raw_path.replace('\\', '/').lower().split('/') if p]
		r = False
		if parts and parts[-1].endswith('.md') and '\ua66e' in parts:
			idx = len(parts) - 1 - parts[::-1].index('\ua66e')
			rest = parts[idx + 1:-1]
			if 1 <= len(rest) and rest[0] in JournalWriteGate.__DIR_KINDS:
				tail = rest[1:]
				r = (not tail) or (1 == len(tail) and JournalWriteGate.__is_bucket(tail[0]))
			elif 2 <= len(rest) and rest[1] in JournalWriteGate.__DIR_KINDS:
				tail = rest[2:]
				r = (not tail) or (1 == len(tail) and JournalWriteGate.__is_bucket(tail[0]))
		return r
	# 2026-12-23 "Enforce turns state perimeter and locked ActiveTurnPointer policy projection": https://github.com/dmitry-ai/harness/issues/847
	# @used-by :meth:`JournalWriteGate.check()`
	@staticmethod
	def __may_touch_turns(name: str, args: dict, payload: dict | None) -> bool:
		cwd_raw = str((payload or {}).get('cwd') or '')
		if 'run_command' == name:
			raw = str(args.get('CommandLine') or args.get('command', ''))
			exp = CommandParser.expand_local_vars(raw) if '$' in raw else raw
			blob = f'{raw} {exp} {cwd_raw}'.lower()
		else:
			blob = JournalWriteGate.__extract_path_blob(args, cwd_raw).lower()
		return '\ua616' in blob or '\\ua616' in blob
	# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
	# @used-by :meth:`JournalWriteGate.check()`
	@staticmethod
	def __policy_allows_journal(name: str, args: dict, payload: dict | None) -> bool:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		eff_payload = {**(payload or {}), 'toolCall': {'args': args, 'name': name}}
		tgt, _ = StageAdapter.for_pre_tool(eff_payload, surface='shell' if 'run_command' == name else None)
		pol = StageAdapter.resolve_policy_for_pre_tool(eff_payload, target_path=tgt.path or None)
		return pol.is_unrestricted() or pol.grants_aspect('gate.journal_write', tgt.surface) or pol.grants_aspect('file3.journal_required', tgt.surface)
	# @used-by :meth:`JournalWriteGate.check()`
	@staticmethod
	def __runs_record_step(cmd: str) -> bool:
		r = False
		for inv in CommandParser.parse_all(cmd):
			if 'git' == inv.executable and inv.args and 'rm' == inv.args[0].lower():
				continue
			tgt = inv.python_target if inv.is_python and 'script' == inv.python_target_kind else inv.raw_executable
			if 'record_step.py' == Path(str(tgt or '').replace('\\', '/')).name.lower():
				r = True
				break
		return r
	# @used-by :func:`agent_tools.gates.journal_write.check()`
	# @used-by tests/21–40/36.py::T36::t14
	# @used-by tests/21–40/36.py::T36::t16
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r = None
		safe_args = args or {}
		if name in ('write_file', 'edit_file'):
			if JournalWriteGate.__is_journal_path(safe_args.get('Path') or ''):
				r = 'FILE-3 / FILE-4: Direct write_file or edit_file to journal req/res (or \u227b/\u227a) files is prohibited; use harness.py answer-prepare to record primary responses with answer-groups receipts.'
		elif 'run_command' == name and JournalWriteGate.__runs_record_step(safe_args.get('CommandLine') or ''):
			r = 'FILE-3 / FILE-4: Executing record_step.py is prohibited; use harness.py answer-prepare to record primary responses with answer-groups receipts.'
		# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
		if None is not r and JournalWriteGate.__policy_allows_journal(name, safe_args, payload):
			r = None
		if None is r and JournalWriteGate.__may_touch_turns(name, safe_args, payload):
			r = JournalWriteGate.__check_turn_perimeter(name, safe_args, payload)
		return r
