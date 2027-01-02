# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
import posixpath
# 2026-12-23 "Enforce turns state perimeter and locked ActiveTurnPointer policy projection": https://github.com/dmitry-ai/harness/issues/847
class TurnStatePerimeterCheck:
	ASPECT_ID = 'file3.turn_state_perimeter'
	__DENY_FILE = 'FILE-3 / FILE-4: Direct file writes or edits inside ꘖ/data/turns/** are prohibited; use sanctioned harness.py CLI commands.'
	__WRITE_TOOLS = frozenset({'edit', 'edit_file', 'multi_replace_file_content', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__check_turn_perimeter()`
	# @used-by tests/161–180/177.py::T177::t2
	# @used-by tests/181–200/183.py::T183::t2
	# @used-by tests/181–200/183.py::T183::t4
	# @used-by tests/221–240/221.py::T221::t4
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		name = str(ctx.target.tool_name or '')
		# 2026-12-31
		# "Retire shell AST perimeter blocking in JournalWriteGate":
		# https://github.com/dmitry-ai/harness/issues/1531
		hit = Stage.PRE_TOOL == ctx.stage and name in TurnStatePerimeterCheck.__WRITE_TOOLS and TurnStatePerimeterCheck.is_turns_path(ctx.target.path)
		return (Violation(aspect_id=TurnStatePerimeterCheck.ASPECT_ID, rule_ref='FILE-3', message=TurnStatePerimeterCheck.__DENY_FILE),) if hit else ()
	# @used-by :meth:`TurnStatePerimeterCheck.is_turns_path()`
	@staticmethod
	def __norm_contains_turns(candidate: str) -> bool:
		cleaned = candidate.strip().strip('\'"`()[]{};,')
		if not cleaned:
			r = False
		else:
			# 2027-01-02
			# "Route Gate and TurnStatePerimeterCheck runtime lookups to V3 contours (Slice B2)":
			# https://github.com/dmitry-ai/harness/issues/1711
			norm = posixpath.normpath(cleaned.replace('\\', '/')).casefold()
			parts = [p for p in norm.split('/') if p]
			r = any((('ꘖ', 'data', 'turns') == tuple(parts[i:i + 3]) for i in range(len(parts) - 2))) or any((('ꘖ', 'Ⰿ'.casefold(), '♕', 'turns') == tuple(parts[i:i + 4]) for i in range(len(parts) - 3)))
		return r
	# @used-by :meth:`TurnStatePerimeterCheck.is_turns_path()`
	@staticmethod
	def __split_candidates(decoded: str) -> list[str]:
		cands = [decoded]
		for sep in ('"', "'", '`', ' ', '\t', '\n', '(', ')', ',', ';', '='):
			if sep in decoded:
				cands.extend(decoded.split(sep))
		extra: list[str] = []
		for c in cands:
			if c.startswith('-') and ':' in c:
				extra.append(c.split(':', 1)[1])
		return cands + extra
	# @used-by :meth:`TurnStatePerimeterCheck.evaluate()`
	@staticmethod
	def is_turns_path(raw: str) -> bool:
		decoded = str(raw or '').replace('\\ua616', 'ꘖ').replace('\\uA616', 'ꘖ')
		return 'ꘖ' in decoded and any((TurnStatePerimeterCheck.__norm_contains_turns(c) for c in TurnStatePerimeterCheck.__split_candidates(decoded)))