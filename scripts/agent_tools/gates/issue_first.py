# 2026-11-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
from Df.Harness.Gate.IssueFirstPreToolGate import IssueFirstPreToolGate
NAME = IssueFirstPreToolGate.NAME
PRIORITY = IssueFirstPreToolGate.PRIORITY
TOOLS = IssueFirstPreToolGate.TOOLS
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
# @used-by tests/201–220/219.py::T219::t1
# @used-by tests/201–220/219.py::T219::t2
def check(name: str, args: dict, payload: dict | None=None) -> str | None:
	return IssueFirstPreToolGate().check(name, args, payload)
