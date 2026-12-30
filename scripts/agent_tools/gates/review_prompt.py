# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Implement leaf review contracts and non-waivable ReviewPromptPreToolGate": https://github.com/dmitry-ai/harness/issues/632
from __future__ import annotations
NAME = 'REVIEW-PROMPT-GATE'
PRIORITY = 45
# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
TOOLS = frozenset({'invoke_subagent', 'send_message', 'subagent'})
# 2026-12-23 "Register cross-platform POLICY role and PolicyPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/848
# @used-by :func:`check()`
def _first_str(args: dict, *keys: str) -> str:
	return next((str(args[k]) for k in keys if args.get(k)), '')
# 2026-12-23 "Retire policy-verifier role manifests and pre-tool filters": https://github.com/dmitry-ai/harness/issues/857
# @used-by :func:`check()`
def _has_pkg_ref(text: str) -> bool:
	return 'arch-reviews/packages/' in text.replace('\\', '/').lower()
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
# @used-by tests/161–180/164.py::T164::t6
def check(name: str, args: dict, payload: dict | None=None) -> str | None:
	has_subs = isinstance(args, dict) and bool(args.get('Subagents'))
	type_name = _first_str(args, 'TypeName').strip() if isinstance(args, dict) else ''
	if name not in TOOLS or (not isinstance(args, dict)):
		r: str | None = None
	# 2026-12-30 "Route upwork-aa prompt checks and retire af-worker in ReviewPromptPreToolGate":
	# https://github.com/dmitry-ai/harness/issues/1341
	elif 'invoke_subagent' == name and (not has_subs) and type_name in ('browser', 'research'):
		r = None
	elif 'send_message' == name and (not _has_pkg_ref(_first_str(args, 'Message', 'message'))):
		r = None
	# 2026-12-22 "Register cross-platform arch-strategist role and PivotPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/823
	# 2026-12-23 "Retire policy-verifier role manifests and pre-tool filters": https://github.com/dmitry-ai/harness/issues/857
	# 2026-12-30 "Route upwork-aa prompt checks and retire af-worker in ReviewPromptPreToolGate":
	# https://github.com/dmitry-ai/harness/issues/1341
	elif 'subagent' == name and _first_str(args, 'subagent_type', 'agent', 'TypeName').strip() not in ('arch-auditor', 'arch-strategist', 'upwork-aa') and (not _has_pkg_ref(_first_str(args, 'prompt', 'Prompt'))):
		r = None
	else:
		from Df.Harness.Gate.ReviewPromptPreToolGate import ReviewPromptPreToolGate
		r = ReviewPromptPreToolGate().check(name, args, payload)
	return r
