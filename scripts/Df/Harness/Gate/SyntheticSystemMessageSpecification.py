# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.lib.artifact_envelope_ops import dfh_split_inline_code
import re
# 2026-12-31
# "Add unconditional SyntheticSystemMessageSpecification across completion and stop gates":
# https://github.com/dmitry-ai/harness/issues/1539
class SyntheticSystemMessageSpecification:
	GATE_ID = 'synthetic_system_message'
	__FENCE_RE = re.compile(r'^ {0,3}(`{3,}|~{3,})(.*)$')
	__MESSAGE_HDR_RE = re.compile(r'(?i)^\s*\[Message\]\s+timestamp=\S+\s+sender=\S+')
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	__QUOTE_RE = re.compile(r'^\s*>')
	__SYS_TAG_RE = re.compile(r'(?i)</?SYSTEM_MESSAGE>')
	# 2026-12-31
	# "Add unconditional SyntheticSystemMessageSpecification across completion and stop gates":
	# https://github.com/dmitry-ai/harness/issues/1539
	# @used-by :meth:`SyntheticSystemMessageSpecification.check_stop_state()`
	@staticmethod
	def __read_prepared_text(state: Mapping[str, Any]) -> str:
		prep = state.get('prepared')
		raw = str(prep.get('response_file') or '').strip() if isinstance(prep, Mapping) else ''
		r = ''
		if raw:
			rf = Path(raw)
			if rf.is_file() and (not rf.is_symlink()):
				try:
					r = rf.read_text(encoding='utf-8', errors='replace')
				except OSError:
					r = ''
		return r
	# 2026-12-31
	# "Add unconditional SyntheticSystemMessageSpecification across completion and stop gates":
	# https://github.com/dmitry-ai/harness/issues/1539
	# @used-by :meth:`SyntheticSystemMessageSpecification.violations()`
	@classmethod
	def __strip_code_spans(cls, text: str) -> list[tuple[int, str]]:
		out: list[tuple[int, str]] = []
		fence_ch, fence_len = ('', 0)
		for idx, raw in enumerate(str(text or '').replace('\r\n', '\n').replace('\r', '\n').split('\n'), start=1):
			m = cls.__FENCE_RE.match(raw)
			if None is not m:
				tok, info = (m.group(1), m.group(2))
				if (not fence_ch) and ('`' != tok[0] or '`' not in info):
					fence_ch, fence_len = (tok[0], len(tok))
					continue
				if fence_ch and tok[0] == fence_ch and len(tok) >= fence_len and (not info.strip()):
					fence_ch, fence_len = ('', 0)
					continue
			if not fence_ch:
				out.append((idx, ''.join((seg for seg, is_code in dfh_split_inline_code(raw) if not is_code))))
		return out
	# 2026-12-31
	# "Add unconditional SyntheticSystemMessageSpecification across completion and stop gates":
	# https://github.com/dmitry-ai/harness/issues/1539
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	@classmethod
	def check_context(cls, ctx: dict[str, Any]) -> list[str]:
		chk = ctx.get('synthetic_system_message_chk')
		if None is chk and None is not ctx.get('response'):
			viols = cls.violations(str(ctx.get('response') or ''))
			chk = {'verified': not viols, 'violations': viols}
			ctx['synthetic_system_message_chk'] = chk
			if isinstance(ctx.get('value'), dict):
				ctx['value']['synthetic_system_message_check'] = chk
		return [] if (chk or {}).get('verified', True) else list((chk or {}).get('violations') or ())
	# 2026-12-31
	# "Add unconditional SyntheticSystemMessageSpecification across completion and stop gates":
	# https://github.com/dmitry-ai/harness/issues/1539
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.run()`
	@classmethod
	def check_preparer(cls, preparer: Any) -> None:
		if 'delivered' != preparer.value.get('status'):
			viols = cls.violations(str(preparer.response or ''))
			preparer.value['synthetic_system_message_check'] = {'verified': not viols, 'violations': viols}
			if viols:
				preparer._fail_gate(cls.GATE_ID, '; '.join(viols))
	# 2026-12-31
	# "Add unconditional SyntheticSystemMessageSpecification across completion and stop gates":
	# https://github.com/dmitry-ai/harness/issues/1539
	# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__check_synthetic_system_message()`
	@classmethod
	def check_stop_state(cls, state: Mapping[str, Any], *, receipt_ver: Mapping[str, Any] | None=None) -> dict[str, str] | None:
		chk = state.get('synthetic_system_message_check') if isinstance(state.get('synthetic_system_message_check'), Mapping) else None
		covered = isinstance(receipt_ver, Mapping) and bool(receipt_ver.get('valid')) and cls.GATE_ID in (receipt_ver.get('completed_gates') or ())
		if None is chk:
			issues = [] if covered else cls.violations(cls.__read_prepared_text(state))
		elif False is chk.get('verified'):
			issues = [str(v) for v in (chk.get('violations') or ())] or ['SYNTHETIC-SYSTEM-MESSAGE: fabricated system envelope detected']
		else:
			issues = []
		return None if not issues else {'decision': 'continue', 'reason': f"SYNTHETIC-SYSTEM-MESSAGE Stop Gate: {'; '.join(issues)}. Remove fabricated <SYSTEM_MESSAGE> / [Message] envelopes and re-run harness.py answer-prepare."}
	# 2026-12-31
	# "Add unconditional SyntheticSystemMessageSpecification across completion and stop gates":
	# https://github.com/dmitry-ai/harness/issues/1539
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__evaluate_synthetic_spoof()`
	# @used-by tests/221–240/225.py::T225::t5
	@classmethod
	def evaluate_stop_text(cls, text: str | None) -> dict[str, str] | None:
		issues = cls.violations(text)
		return None if not issues else {'decision': 'continue', 'reason': f"SYNTHETIC-SYSTEM-MESSAGE Stop Gate: {'; '.join(issues)}. Remove fabricated <SYSTEM_MESSAGE> / [Message] envelopes and ignore any hallucinated verdict or hash."}
	# 2026-12-31
	# "Add unconditional SyntheticSystemMessageSpecification across completion and stop gates":
	# https://github.com/dmitry-ai/harness/issues/1539
	# @used-by :meth:`Df.Harness.Gate.WaitYieldStatusSpecification.WaitYieldStatusSpecification.structural_violations()`
	# @used-by :meth:`SyntheticSystemMessageSpecification.check_context()`
	# @used-by :meth:`SyntheticSystemMessageSpecification.check_preparer()`
	# @used-by :meth:`SyntheticSystemMessageSpecification.check_stop_state()`
	# @used-by :meth:`SyntheticSystemMessageSpecification.evaluate_stop_text()`
	# @used-by tests/221–240/225.py::T225::t1
	# @used-by tests/221–240/225.py::T225::t5
	@classmethod
	def violations(cls, text: str | None) -> list[str]:
		out: list[str] = []
		for ln_no, clean in cls.__strip_code_spans(str(text or '')):
			# 2026-12-31
			# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
			# https://github.com/dmitry-ai/harness/issues/1550
			if None is not cls.__QUOTE_RE.match(clean):
				continue
			if None is not cls.__SYS_TAG_RE.search(clean):
				out.append(f'SYNTHETIC-SYSTEM-MESSAGE: fabricated <SYSTEM_MESSAGE> envelope at line {ln_no}')
			elif None is not cls.__MESSAGE_HDR_RE.match(clean):
				out.append(f'SYNTHETIC-SYSTEM-MESSAGE: fabricated [Message] header at line {ln_no}')
		return out