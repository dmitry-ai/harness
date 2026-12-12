# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
from Df.Harness.Platform.OpenCode.TurnScanner import TurnScanner as OpenCodeTurnScanner
from Df.Harness.lib.oc_db import dfh_oc_native_requests, dfh_oc_require_current_binding
from Df.Harness.lib.trace_review import dfh_reviewer_isolation_issues as reviewer_isolation_issues
from ..runtime import settings
from . import trace_common as _trace_common
# 2026-12-12 "Implement OpenCode SQLite TurnScanner and platform adapter core": https://github.com/dmitry-ai/harness/issues/688
# @used-by :func:`native_answers()`
def _oc_ops() -> dict[str, Any]:
	return {'settings': settings, 'shell_violations_fn': _trace_common.collect_shell_violations}
# @used-by :func:`agent_tools.platforms.adapter()`
def native_answers(root, conversation_id, *, backend=None, instance=None):
	return OpenCodeTurnScanner(root, conversation_id, backend=backend, instance=instance, _ops=_oc_ops()).scan()
# @used-by :func:`agent_tools.platforms.adapter()`
def native_requests(root, conversation_id, *, backend=None, instance=None):
	return dfh_oc_native_requests(root, conversation_id, backend=backend, instance=instance, settings_fn=settings)
# @used-by :func:`agent_tools.platforms.adapter()`
def require_current_binding(root, conversation_id, *, backend=None, instance=None, session=None, messages=None, until=None, role='AA'):
	return dfh_oc_require_current_binding(root, conversation_id, backend=backend, instance=instance, session=session, messages=messages, until=until, role=role, settings_fn=settings)
