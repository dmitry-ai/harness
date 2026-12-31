# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from typing import Any
from Df.Harness.Gate.SyntheticSystemMessageSpecification import SyntheticSystemMessageSpecification
import re
# 2026-12-31
# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
# https://github.com/dmitry-ai/harness/issues/1550
class WaitYieldStatusSpecification:
	MAX_CHARS = 220
	# 2026-12-31
	# "Remove wait-line filler prefixes and internal task or UUID identifiers":
	# https://github.com/dmitry-ai/harness/issues/1583
	__EXTERNAL_URL_RE = re.compile(r'https?://\S+', re.I)
	__FALLBACK_TARGETS = frozenset({'arch-auditor', 'arch-prepare', 'bg', 'build-native', 'df_github_issue', 'git', 'install-global', 'pytest', 'shadow-replay', 'worktree-land'})
	__INTERNAL_ID_RE = re.compile(r'(?i)(?:\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}(?:/task-\d+)?\b|\btask-\d+\b)')
	__ISSUE_REF_RE = re.compile(r'#\d+\b')
	__LEADING_FILLER_WORDS = frozenset({'жду', 'ожидаю', 'waiting'})
	__WORD_TOKEN_RE = re.compile(r'[a-z0-9_.-]+')
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`WaitYieldStatusSpecification.__land_and_prep_violations()`
	@staticmethod
	def __contains_number(text: str, num: int) -> bool:
		return bool(re.search(rf'(?<!\d){int(num)}(?!\d)', text))
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`WaitYieldStatusSpecification.__friction_violations()`
	@staticmethod
	def __contains_round(text: str, round_num: int) -> bool:
		return bool(re.search(rf'(?i)(?<![a-z0-9])r{int(round_num)}(?!\d)', text))
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`WaitYieldStatusSpecification.friction_violations()`
	@classmethod
	def __friction_violations(cls, line: str, low: str, snapshot: Mapping[str, Any]) -> list[str]:
		issues: list[str] = []
		if snapshot.get('emergency_active') and ('𝗘' not in line) and ('emergency' not in low):
			issues.append('wait status must disclose active Emergency Mode (𝗘 / EMERGENCY)')
		arch_r = int(snapshot.get('arch_round') or 0)
		if 2 <= arch_r and (not cls.__contains_round(line, arch_r)):
			issues.append(f'wait status must disclose arch-auditor round R{arch_r}')
		if snapshot.get('queue_waiting') and ('очеред' not in low) and ('queue' not in low):
			issues.append('wait status must disclose worktree-land queue wait')
		issues.extend(cls.__land_and_prep_violations(line, low, snapshot))
		# 2026-12-31
		# "Remove wait-line filler prefixes and internal task or UUID identifiers":
		# https://github.com/dmitry-ai/harness/issues/1583
		issues.extend(cls.__style_violations(line))
		return issues
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`WaitYieldStatusSpecification.__friction_violations()`
	@classmethod
	def __land_and_prep_violations(cls, line: str, low: str, snapshot: Mapping[str, Any]) -> list[str]:
		issues: list[str] = []
		land_try = int(snapshot.get('land_try') or 0)
		stage = str(snapshot.get('last_land_stage') or '').strip()
		if 2 <= land_try and (not cls.__contains_number(line, land_try)):
			issues.append(f'wait status must disclose worktree-land attempt {land_try}')
		if stage and stage.lower() not in low:
			issues.append(f'wait status must disclose last worktree-land failure stage ({stage})')
		prep_try = int(snapshot.get('prep_try') or 0)
		if 2 <= prep_try and (not cls.__contains_number(line, prep_try)):
			issues.append(f'wait status must disclose answer-prepare attempt {prep_try}')
		return issues
	# 2026-12-31
	# "Remove wait-line filler prefixes and internal task or UUID identifiers":
	# https://github.com/dmitry-ai/harness/issues/1583
	# @used-by :meth:`WaitYieldStatusSpecification.__friction_violations()`
	@classmethod
	def __style_violations(cls, line: str) -> list[str]:
		issues: list[str] = []
		first = line.split(None, 1)[0].lower().rstrip(':,') if line.strip() else ''
		if first in cls.__LEADING_FILLER_WORDS:
			issues.append(f'wait status must omit filler prefix "{first}"')
		if cls.__INTERNAL_ID_RE.search(line):
			issues.append('wait status must not include internal task/UUID identifiers')
		return issues
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`WaitYieldStatusSpecification.__target_violation()`
	@classmethod
	def __target_tokens(cls, snapshot: Mapping[str, Any]) -> list[str]:
		# 2026-12-31
		# "Remove wait-line filler prefixes and internal task or UUID identifiers":
		# https://github.com/dmitry-ai/harness/issues/1583
		tokens: list[str] = []
		for seq in (snapshot.get('active_bg_labels') or (), snapshot.get('active_subagents') or (), snapshot.get('active_worktrees') or ()):
			for raw in seq:
				tok = str(raw or '').strip().lower()
				if tok and (not cls.__INTERNAL_ID_RE.search(tok)):
					tokens.append(tok)
		return list(dict.fromkeys(tokens))
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`WaitYieldStatusSpecification.structural_violations()`
	@classmethod
	def __target_violation(cls, line: str, low: str, snapshot: Mapping[str, Any]) -> str | None:
		# 2026-12-31
		# "Remove wait-line filler prefixes and internal task or UUID identifiers":
		# https://github.com/dmitry-ai/harness/issues/1583
		cleaned_low = cls.__INTERNAL_ID_RE.sub('', low)
		tokens = cls.__target_tokens(snapshot)
		words = set(cls.__WORD_TOKEN_RE.findall(cleaned_low))
		has_ext = bool(cls.__EXTERNAL_URL_RE.search(line)) or bool(cls.__ISSUE_REF_RE.search(line))
		ok = has_ext or any((tok in cleaned_low for tok in tokens)) or bool(words & cls.__FALLBACK_TARGETS)
		return None if ok else 'wait status must identify an active external target (URL, subagent role, worktree, command, or #<issue>) without internal task/UUID IDs'
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`Df.Harness.Hook.ActiveWaitStopGuard.ActiveWaitStopGuard.evaluate()`
	# @used-by :meth:`WaitYieldStatusSpecification.violations()`
	# @used-by tests/221–240/230.py::T230::t9
	@classmethod
	def friction_violations(cls, text: str, snapshot: Mapping[str, Any]) -> list[str]:
		lines = [ln.strip() for ln in str(text or '').splitlines() if ln.strip()]
		return cls.__friction_violations(lines[0], lines[0].lower(), snapshot) if 1 == len(lines) else []
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`Df.Harness.Hook.ActiveWaitStopGuard.ActiveWaitStopGuard.evaluate()`
	# @used-by :meth:`WaitYieldStatusSpecification.violations()`
	# @used-by tests/221–240/230.py::T230::t9
	@classmethod
	def structural_violations(cls, text: str, snapshot: Mapping[str, Any]) -> list[str]:
		lines = [ln.strip() for ln in str(text or '').splitlines() if ln.strip()]
		r: list[str] = []
		if 1 != len(lines):
			r.append('wait status must be exactly one non-empty line')
		else:
			line = lines[0]
			if cls.MAX_CHARS < len(line):
				r.append(f'wait status exceeds {cls.MAX_CHARS} chars ({len(line)})')
			r.extend(SyntheticSystemMessageSpecification.violations(text))
			if None is not (t_err := cls.__target_violation(line, line.lower(), snapshot)):
				r.append(t_err)
		return r
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by tests/221–240/230.py::T230::t1
	# @used-by tests/221–240/230.py::T230::t9
	@classmethod
	def violations(cls, text: str, snapshot: Mapping[str, Any]) -> list[str]:
		return cls.structural_violations(text, snapshot) + cls.friction_violations(text, snapshot)