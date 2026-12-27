# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
import json
# 2026-12-27
# "Escape C1 and line-separator characters in CLI JSON output":
# https://github.com/dmitry-ai/harness/issues/1106
class JsonControlCharEscaper:
	__ESCAPE_MAP = str.maketrans({**{cp: f'\\u{cp:04x}' for cp in range(0x80, 0xA0)}, 0x2028: '\\u2028', 0x2029: '\\u2029'})
	# 2026-12-27
	# "Escape C1 and line-separator characters in CLI JSON output":
	# https://github.com/dmitry-ai/harness/issues/1106
	# @used-by :func:`Df.Harness.lib.cli_input.dfh_dump_json()`
	# @used-by tests/81–100/96.py::T96::t1
	# @used-by tests/81–100/96.py::T96::t3
	@classmethod
	def dumps(cls, payload: Any, *, indent: int | None=None, **kwargs: Any) -> str:
		kwargs.setdefault('ensure_ascii', False)
		return cls.escape_text(json.dumps(payload, indent=indent, **kwargs))
	# 2026-12-27
	# "Escape C1 and line-separator characters in CLI JSON output":
	# https://github.com/dmitry-ai/harness/issues/1106
	# @used-by :meth:`JsonControlCharEscaper.dumps()`
	# @used-by tests/81–100/96.py::T96::t2
	@classmethod
	def escape_text(cls, text: str) -> str:
		return text.translate(cls.__ESCAPE_MAP)