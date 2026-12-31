# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Command.CommandParser import CommandParser
# 2026-12-31
# "Retire shell AST perimeter blocking in JournalWriteGate":
# https://github.com/dmitry-ai/harness/issues/1531
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
class JournalWriteGate:
	NAME = 'FILE-3-JOURNAL-GATE'
	PRIORITY = 50
	# 2026-12-31
	# "Retire shell AST perimeter blocking in JournalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1531
	TOOLS = ShellCallNormalizer.SHELL_TOOLS | frozenset({'edit_file', 'write_file'})
	__DIR_KINDS = frozenset({'req', 'res', '≺', '≻'})
	__JOURNAL_ROOTS = frozenset({'ꙮ', 'ꙮm'})
	# @used-by :func:`agent_tools.gates.journal_write.check()`
	# @used-by tests/161–180/177.py::T177::t1
	# @used-by tests/161–180/177.py::T177::t4
	# @used-by tests/181–200/183.py::T183::t1
	# @used-by tests/181–200/183.py::T183::t3
	# @used-by tests/181–200/183.py::T183::t7
	# @used-by tests/181–200/183.py::T183::t9
	# @used-by tests/21–40/36.py::T36::t14
	# @used-by tests/21–40/36.py::T36::t16
	# @used-by tests/221–240/221.py::T221::t1
	# @used-by tests/221–240/221.py::T221::t2
	# @used-by tests/221–240/221.py::T221::t3
	# @used-by tests/221–240/221.py::T221::t5
	# @used-by tests/41–60/42.py::T42::t15
	# @used-by tests/41–60/42.py::T42::t16
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r = None
		safe_args = args or {}
		cwd_raw = str((payload or {}).get('cwd') or '')
		if name in ('write_file', 'edit_file'):
			if JournalWriteGate.__file_targets_journal(safe_args, cwd_raw):
				r = 'FILE-3 / FILE-4: Direct write_file or edit_file to journal req/res (or ≻/≺) files is prohibited; use harness.py answer-prepare to record primary responses with answer-groups receipts.'
		# 2026-12-31
		# "Retire shell AST perimeter blocking in JournalWriteGate":
		# https://github.com/dmitry-ai/harness/issues/1531
		elif ShellCallNormalizer.is_shell_tool(name):
			cmd = str(ShellCallNormalizer.normalize_args(name, safe_args).get('CommandLine') or '')
			if JournalWriteGate.__runs_record_step(cmd):
				r = 'FILE-3 / FILE-4: Executing record_step.py is prohibited; use harness.py answer-prepare to record primary responses with answer-groups receipts.'
		# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
		if None is not r and JournalWriteGate.__policy_allows_journal(name, safe_args, payload):
			r = None
		if None is r and name in ('write_file', 'edit_file') and JournalWriteGate.__may_touch_turns(safe_args, cwd_raw):
			r = JournalWriteGate.__check_turn_perimeter(name, safe_args, payload)
		return r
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
		tgt, ctx = StageAdapter.for_pre_tool(eff_payload, surface=None)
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
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalWriteGate.check()`
	@staticmethod
	def __file_targets_journal(args: dict, cwd_raw: str) -> bool:
		p_raw = next((str(args[k]) for k in ('Path', 'TargetFile', 'AbsolutePath', 'path') if args.get(k)), '')
		cands: list[str] = []
		if p_raw:
			cands.extend((JournalWriteGate.__norm_path(p_raw), JournalWriteGate.__join_norm(cwd_raw, p_raw)))
			try:
				cp = Path(p_raw)
				cands.append(str((Path(cwd_raw) / cp).resolve() if cwd_raw and (not cp.is_absolute()) else cp.resolve()))
			except OSError:
				pass
		return any((JournalWriteGate.__is_journal_path(c) for c in cands if c))
	# @used-by :meth:`JournalWriteGate.__is_journal_path()`
	@staticmethod
	def __is_bucket(seg: str) -> bool:
		parts = seg.replace('–', '-').split('-')
		return 2 == len(parts) and all((p.isdigit() for p in parts))
	# @used-by :meth:`JournalWriteGate.__file_targets_journal()`
	@staticmethod
	def __is_journal_path(raw_path: str) -> bool:
		# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
		parts = [p for p in JournalWriteGate.__norm_path(raw_path).lower().split('/') if p]
		r, idx = (False, next((i for i in range(len(parts) - 1, -1, -1) if parts[i] in JournalWriteGate.__JOURNAL_ROOTS), -1))
		if 0 <= idx and parts[-1].endswith('.md'):
			rest = parts[idx + 1:-1]
			if 1 <= len(rest) and rest[0] in JournalWriteGate.__DIR_KINDS:
				tail = rest[1:]
				r = (not tail) or (1 == len(tail) and JournalWriteGate.__is_bucket(tail[0]))
			elif 2 <= len(rest) and rest[1] in JournalWriteGate.__DIR_KINDS:
				tail = rest[2:]
				r = (not tail) or (1 == len(tail) and JournalWriteGate.__is_bucket(tail[0]))
		return r
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalWriteGate.__file_targets_journal()`
	@staticmethod
	def __join_norm(base: str, raw: str) -> str:
		import posixpath
		val = str(raw or '').strip().strip('\'"').replace('\\', '/')
		b = str(base or '').strip().replace('\\', '/')
		if not val:
			r = b
		elif val.startswith('/') or (2 <= len(val) and ':' == val[1]):
			r = posixpath.normpath(val)
		else:
			r = posixpath.normpath(f'{b}/{val}') if b else posixpath.normpath(val)
		return r
	# 2026-12-23 "Enforce turns state perimeter and locked ActiveTurnPointer policy projection": https://github.com/dmitry-ai/harness/issues/847
	# @used-by :meth:`JournalWriteGate.check()`
	@staticmethod
	def __may_touch_turns(args: dict, cwd_raw: str) -> bool:
		blob = JournalWriteGate.__extract_path_blob(args, cwd_raw).lower()
		return 'ꘖ' in blob or '\\ua616' in blob
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalWriteGate.__file_targets_journal()`
	# @used-by :meth:`JournalWriteGate.__is_journal_path()`
	@staticmethod
	def __norm_path(raw: str) -> str:
		import posixpath
		cleaned = str(raw or '').strip().strip('\'"`()[]{};,').replace('\\', '/')
		return posixpath.normpath(cleaned) if cleaned else ''
	# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
	# @used-by :meth:`JournalWriteGate.check()`
	@staticmethod
	def __policy_allows_journal(name: str, args: dict, payload: dict | None) -> bool:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		eff_payload = {**(payload or {}), 'toolCall': {'args': args, 'name': name}}
		# 2026-12-31
		# "Retire shell AST perimeter blocking in JournalWriteGate":
		# https://github.com/dmitry-ai/harness/issues/1531
		surf = 'shell' if ShellCallNormalizer.is_shell_tool(name) else None
		tgt, _ = StageAdapter.for_pre_tool(eff_payload, surface=surf)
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