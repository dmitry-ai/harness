# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Implement StallCircuitState and StallCircuitGate zero-progress loop detector": https://github.com/dmitry-ai/harness/issues/537
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
import hashlib
import json
import re
_COUNTER_RE = re.compile(r'\b(?:checkpoints|consecutive_denials|tool_steps|window_5h)\s*=\s*\d+(?:/\d+)?\b', re.I)
_HEX_RE = re.compile(r'\b[0-9a-f]{16,64}\b', re.I)
_ISO_TS_RE = re.compile(r'\b\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)?\b', re.I)
_LOC_NUM_RE = re.compile(r'\b(?:attempt|col|column|line|lines|step|steps)\s*[:=#]?\s*\d+(?:\s*[-,]\s*\d+)*\b', re.I)
_REJECTED_PFX_RE = re.compile(r'^rejected\s*\([^)]+\)\s*:\s*', re.I)
_SAFE_KEY_RE = re.compile(r'[^A-Za-z0-9_.-]+')
_UUID_RE = re.compile(r'\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b', re.I)
_WS_RE = re.compile(r'\s+')
class StallCircuitState:
	LOCK_TIMEOUT_SECONDS = 1.5
	MAX_CONSECUTIVE_IDENTICAL_DENIALS = 8
	OPEN = 'OPEN'
	TRIPPED_STALL = 'TRIPPED_STALL'
	# @used-by :meth:`Df.Harness.Gate.StallCircuitGate.StallCircuitGate.__resolve_state()`
	# @used-by tests/101–120/120.py::T120::t2
	def __init__(self, turns_dir: Path, turn_key: str, conversation_id: str='', *, max_consecutive_denials: int=MAX_CONSECUTIVE_IDENTICAL_DENIALS) -> None:
		self.__turns_dir = Path(turns_dir)
		self.__turn_key = str(turn_key).strip()
		self.__conversation_id = str(conversation_id).strip().lower()
		self.__max_denials = max(1, int(max_consecutive_denials))
		safe = _SAFE_KEY_RE.sub('_', self.__turn_key).strip('_') or 'turn'
		self.__state_path = self.__turns_dir / f'{safe}-stall.json'
		self.__lock_path = self.__turns_dir / f'{safe}-stall.lock'
	# @used-by :meth:`StallCircuitState.record_denial()`
	def __apply_denial(self, data: dict[str, Any], gate: str, reason: str) -> dict[str, Any]:
		if StallCircuitState.TRIPPED_STALL != data['state']:
			fp = StallCircuitState.normalize_fingerprint(gate, reason)
			if gate == data['last_gate'] and fp == data['last_fingerprint']:
				data['consecutive_denials'] = int(data['consecutive_denials']) + 1
			else:
				data['consecutive_denials'] = 1
				data['last_gate'] = gate
				data['last_fingerprint'] = fp
			if self.__max_denials <= data['consecutive_denials']:
				data['state'] = StallCircuitState.TRIPPED_STALL
				data['tripped_at'] = datetime.now(timezone.utc).isoformat()
			self.__write_state(data)
		return data
	# @used-by :meth:`StallCircuitState.__normalize_loaded()`
	# @used-by :meth:`StallCircuitState.record_progress()`
	def __default_state(self) -> dict[str, Any]:
		return {'consecutive_denials': 0, 'conversation_id': self.__conversation_id, 'last_fingerprint': None, 'last_gate': None, 'state': StallCircuitState.OPEN, 'tripped_at': None, 'turn_key': self.__turn_key, 'updated_at': None}
	# @used-by :meth:`StallCircuitState.__read_state()`
	def __normalize_loaded(self, raw: Any) -> dict[str, Any]:
		r = self.__default_state()
		if isinstance(raw, dict) and self.__turn_key == str(raw.get('turn_key') or '').strip():
			st = raw.get('state')
			cnt = raw.get('consecutive_denials')
			r['state'] = st if st in (StallCircuitState.OPEN, StallCircuitState.TRIPPED_STALL) else StallCircuitState.OPEN
			r['consecutive_denials'] = cnt if isinstance(cnt, int) and (not isinstance(cnt, bool)) and 0 <= cnt else 0
			r['last_gate'] = StallCircuitState.__opt_str(raw.get('last_gate'))
			r['last_fingerprint'] = StallCircuitState.__opt_str(raw.get('last_fingerprint'))
			r['tripped_at'] = StallCircuitState.__opt_str(raw.get('tripped_at'))
			r['updated_at'] = StallCircuitState.__opt_str(raw.get('updated_at'))
		return r
	# @used-by :meth:`StallCircuitState.check_allowed()`
	# @used-by :meth:`StallCircuitState.record_denial()`
	# @used-by :meth:`StallCircuitState.record_progress()`
	def __read_state(self) -> dict[str, Any]:
		raw: Any = None
		if self.__state_path.is_file():
			try:
				raw = json.loads(self.__state_path.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				raw = None
		return self.__normalize_loaded(raw)
	# @used-by :meth:`StallCircuitState.record_progress()`
	def __reset_if_open(self, data: dict[str, Any]) -> dict[str, Any]:
		if StallCircuitState.OPEN == data['state'] and 0 < data['consecutive_denials']:
			data['consecutive_denials'] = 0
			data['last_fingerprint'] = None
			data['last_gate'] = None
			self.__write_state(data)
		return data
	# @used-by :meth:`StallCircuitState.__apply_denial()`
	# @used-by :meth:`StallCircuitState.__reset_if_open()`
	def __write_state(self, data: dict[str, Any]) -> None:
		data['conversation_id'] = self.__conversation_id
		data['turn_key'] = self.__turn_key
		data['updated_at'] = datetime.now(timezone.utc).isoformat()
		try:
			dfh_replace_bytes(self.__state_path, (json.dumps(data, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
		except OSError:
			pass
	# @used-by :meth:`Df.Harness.Gate.StallCircuitGate.StallCircuitGate.check()`
	# @used-by tests/101–120/120.py::T120::t2
	def check_allowed(self) -> str | None:
		r: str | None = None
		if self.__state_path.is_file():
			data = self.__read_state()
			if StallCircuitState.TRIPPED_STALL == data['state']:
				gate = data.get('last_gate') or 'UNKNOWN-GATE'
				count = data.get('consecutive_denials') or self.__max_denials
				# 2026-12-08 "Add RecoveryExemptionPolicy and migrate StallCircuitGate to ActiveTurnPointer": https://github.com/dmitry-ai/harness/issues/639
				# 2026-12-28
				# "Mention emergency-enable on gate deadlock":
				# https://github.com/dmitry-ai/harness/issues/1196
				# 2027-01-02
				# "Route Gate and TurnStatePerimeterCheck runtime lookups to V3 contours (Slice B2)":
				# https://github.com/dmitry-ai/harness/issues/1711
				r = f'Zero-progress stall circuit tripped ({gate}, consecutive_denials={count}/{self.__max_denials}). Fix the underlying gate violation or, if trapped in an acute Harness gate deadlock, proactively activate Emergency Mode via harness.py emergency-enable "<project>" --reason "<deadlock>" (SCOPE-0). Otherwise persist verified state to ꘖ/♺/continuation.md, write the draft to ꘖ/♺/scratch/answer-{self.__turn_key}.md, and exit via harness.py answer-prepare --blocked-report.'
		return r
	# @used-by :meth:`Df.Harness.Gate.StallCircuitGate.StallCircuitGate.record_outcome()`
	# @used-by tests/101–120/120.py::T120::t2
	def record_denial(self, gate_name: str, reason: str) -> dict[str, Any]:
		gate = str(gate_name or '').strip().upper()
		if (not gate) or 'STALL-CIRCUIT-GATE' == gate:
			r = self.__read_state()
		else:
			try:
				with dfh_locked(self.__lock_path, timeout=StallCircuitState.LOCK_TIMEOUT_SECONDS):
					r = self.__apply_denial(self.__read_state(), gate, reason)
			except (OSError, TimeoutError):
				r = self.__read_state()
		return r
	# @used-by :meth:`Df.Harness.Gate.StallCircuitGate.StallCircuitGate.record_outcome()`
	def record_progress(self) -> dict[str, Any]:
		if not self.__state_path.is_file():
			r = self.__default_state()
		else:
			cur = self.__read_state()
			if StallCircuitState.OPEN != cur['state'] or 0 >= cur['consecutive_denials']:
				r = cur
			else:
				try:
					with dfh_locked(self.__lock_path, timeout=StallCircuitState.LOCK_TIMEOUT_SECONDS):
						r = self.__reset_if_open(self.__read_state())
				except (OSError, TimeoutError):
					r = self.__read_state()
		return r
	# @used-by unused
	@property
	def state_path(self) -> Path:
		return self.__state_path
	# @used-by :meth:`StallCircuitState.__normalize_loaded()`
	@staticmethod
	def __opt_str(val: Any) -> str | None:
		s = val.strip() if isinstance(val, str) else ''
		return s or None
	# @used-by :meth:`StallCircuitState.__apply_denial()`
	@staticmethod
	def normalize_fingerprint(gate_name: str, reason: str) -> str:
		gate = str(gate_name or '').strip().upper()
		text = _REJECTED_PFX_RE.sub('', str(reason or '').strip())
		text = _ISO_TS_RE.sub('<ts>', text)
		text = _UUID_RE.sub('<uuid>', text)
		text = _HEX_RE.sub('<hex>', text)
		text = _COUNTER_RE.sub('<ctr>', text)
		text = _LOC_NUM_RE.sub('<loc>', text)
		norm = _WS_RE.sub(' ', text).strip().casefold()
		return hashlib.sha256(f'{gate}\n{norm}'.encode('utf-8')).hexdigest()
