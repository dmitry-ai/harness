# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Implement leaf review contracts and non-waivable ReviewPromptPreToolGate": https://github.com/dmitry-ai/harness/issues/632
from __future__ import annotations
from contextlib import closing
from pathlib import Path
from typing import Literal
from Df.Harness.Review.PromptBiasSpecification import PromptBiasSpecification
import json
import re
import sqlite3
class ReviewPromptPreToolGate:
	NAME = 'REVIEW-PROMPT-GATE'
	PRIORITY = 45
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	TOOLS = frozenset({'invoke_subagent', 'send_message', 'subagent'})
	__ARCH_PKG_RE = re.compile(r'arch-reviews/packages/', re.I)
	__IGNORED_TYPES = frozenset({'af-worker', 'browser', 'research'})
	# 2026-12-23 "Register cross-platform POLICY role and PolicyPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/848
	__POLICY_PKG_RE = re.compile(r'policy-packages/', re.I)
	__UPWORK_RE = re.compile(r'(?<![a-z0-9-])review-input\b|-inputs\.json', re.I)
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`ReviewPromptPreToolGate.__check_pkg_message()`
	# @used-by :meth:`ReviewPromptPreToolGate.__check_subagent()`
	@staticmethod
	def __check_arch_text(text: str) -> str | None:
		errs = PromptBiasSpecification(review_kind='arch').issues(text)
		return f"Reviewer prompt (arch) biases verdict or omits negative schema outcomes: {'; '.join(errs)}. Remove biased outcome literals or include all negative options and required finding fields." if errs else None
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# 2026-12-22 "Register cross-platform arch-strategist role and PivotPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/823
	# 2026-12-23 "Register cross-platform POLICY role and PolicyPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/848
	# @used-by :meth:`ReviewPromptPreToolGate.check()`
	@staticmethod
	def __check_invoke_subagent(args: dict) -> str | None:
		r: str | None = None
		for item in ReviewPromptPreToolGate.__iter_subagent_items(args):
			kind = ReviewPromptPreToolGate.classify_review_kind(item)
			prompt = str(item.get('Prompt') or '')
			if 'policy' == kind:
				r = ReviewPromptPreToolGate.__check_policy_text(prompt)
			elif 'strategist' == kind:
				r = ReviewPromptPreToolGate.__check_strategist_text(prompt)
			elif None is not kind:
				errs = PromptBiasSpecification(review_kind=kind).issues(prompt)
				r = f"Reviewer prompt ({kind}) biases verdict or omits negative schema outcomes: {'; '.join(errs)}. Remove biased outcome literals or include all negative options and required finding fields." if errs else None
			if None is not r:
				break
		return r
	# 2026-12-23 "Register cross-platform POLICY role and PolicyPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/848
	# @used-by :meth:`ReviewPromptPreToolGate.__check_send_message()`
	@staticmethod
	def __check_pkg_message(msg: str, norm: str, is_pol: bool) -> str | None:
		if is_pol:
			r = ReviewPromptPreToolGate.__check_policy_text(msg)
		else:
			from Df.Harness.Arch.PivotPromptEnvelopeSpecification import PivotPromptEnvelopeSpecification
			r = ReviewPromptPreToolGate.__check_strategist_text(msg) if PivotPromptEnvelopeSpecification.is_pivot_package_text(norm) else ReviewPromptPreToolGate.__check_arch_text(msg)
		return r
	# 2026-12-23 "Register cross-platform POLICY role and PolicyPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/848
	# @used-by :meth:`ReviewPromptPreToolGate.__check_invoke_subagent()`
	# @used-by :meth:`ReviewPromptPreToolGate.__check_pkg_message()`
	# @used-by :meth:`ReviewPromptPreToolGate.__check_subagent()`
	@staticmethod
	def __check_policy_text(text: str) -> str | None:
		from Df.Harness.Policy.PolicyPromptEnvelopeSpecification import PolicyPromptEnvelopeSpecification
		errs = PolicyPromptEnvelopeSpecification.issues(text)
		return f"Policy verifier prompt violates sterile PolicyPromptEnvelopeSpecification: {'; '.join(errs)}." if errs else None
	# 2026-12-22 "Register cross-platform arch-strategist role and PivotPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/823
	# 2026-12-23 "Register cross-platform POLICY role and PolicyPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/848
	# @used-by :meth:`ReviewPromptPreToolGate.check()`
	@staticmethod
	def __check_send_message(args: dict, payload: dict | None) -> str | None:
		msg = ReviewPromptPreToolGate.__first_str(args, 'Message', 'message')
		norm = msg.replace('\\', '/')
		is_pol = None is not ReviewPromptPreToolGate.__POLICY_PKG_RE.search(norm)
		is_pkg = is_pol or (None is not ReviewPromptPreToolGate.__ARCH_PKG_RE.search(norm))
		r: str | None = None
		if is_pkg and (not ReviewPromptPreToolGate.__is_upward_parent_msg(args, payload)):
			r = ReviewPromptPreToolGate.__check_pkg_message(msg, norm, is_pol)
		return r
	# 2026-12-22 "Register cross-platform arch-strategist role and PivotPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/823
	# @used-by :meth:`ReviewPromptPreToolGate.__check_invoke_subagent()`
	# @used-by :meth:`ReviewPromptPreToolGate.__check_pkg_message()`
	# @used-by :meth:`ReviewPromptPreToolGate.__check_subagent()`
	@staticmethod
	def __check_strategist_text(text: str) -> str | None:
		from Df.Harness.Arch.PivotPromptEnvelopeSpecification import PivotPromptEnvelopeSpecification
		errs = PivotPromptEnvelopeSpecification.issues(text)
		return f"Strategist prompt violates sterile PivotPromptEnvelopeSpecification: {'; '.join(errs)}." if errs else None
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# 2026-12-22 "Register cross-platform arch-strategist role and PivotPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/823
	# 2026-12-23 "Register cross-platform POLICY role and PolicyPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/848
	# @used-by :meth:`ReviewPromptPreToolGate.check()`
	@staticmethod
	def __check_subagent(args: dict) -> str | None:
		prompt = ReviewPromptPreToolGate.__first_str(args, 'prompt', 'Prompt')
		agent = ReviewPromptPreToolGate.__first_str(args, 'subagent_type', 'agent', 'TypeName').strip()
		sid = ReviewPromptPreToolGate.__first_str(args, 'sessionID', 'session_id').strip()
		kind = ReviewPromptPreToolGate.__classify_subagent_kind(agent, prompt.replace('\\', '/'), sid)
		checkers = {'arch': ReviewPromptPreToolGate.__check_arch_text, 'policy': ReviewPromptPreToolGate.__check_policy_text, 'strategist': ReviewPromptPreToolGate.__check_strategist_text}
		fn = checkers.get(kind) if None is not kind else None
		return fn(prompt) if None is not fn else None
	# 2026-12-23 "Register cross-platform POLICY role and PolicyPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/848
	# @used-by :meth:`ReviewPromptPreToolGate.__check_subagent()`
	@staticmethod
	def __classify_subagent_kind(agent: str, norm: str, sid: str) -> str | None:
		by_agent = {'arch-auditor': 'arch', 'arch-strategist': 'strategist', 'policy-verifier': 'policy'}.get(agent)
		if None is not by_agent:
			r: str | None = by_agent
		elif not sid:
			r = None
		elif 'policy-packages/policy-' in norm.lower():
			r = 'policy'
		elif 'arch-reviews/packages/pivot-' in norm.lower():
			r = 'strategist'
		elif None is not ReviewPromptPreToolGate.__ARCH_PKG_RE.search(norm):
			r = 'arch'
		else:
			r = None
		return r
	# 2026-12-23 "Register cross-platform POLICY role and PolicyPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/848
	# @used-by :meth:`ReviewPromptPreToolGate.__check_send_message()`
	# @used-by :meth:`ReviewPromptPreToolGate.__check_subagent()`
	# @used-by :meth:`ReviewPromptPreToolGate.__is_upward_parent_msg()`
	@staticmethod
	def __first_str(args: dict, *keys: str) -> str:
		return next((str(args[k]) for k in keys if args.get(k)), '')
	# 2026-12-23 "Register cross-platform POLICY role and PolicyPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/848
	# @used-by :meth:`ReviewPromptPreToolGate.__check_send_message()`
	@staticmethod
	def __is_upward_parent_msg(args: dict, payload: dict | None) -> bool:
		rec = ReviewPromptPreToolGate.__first_str(args, 'Recipient', 'recipient').strip().lower()
		par = ReviewPromptPreToolGate.__sender_parent_id(payload)
		return bool(par and rec and par == rec)
	# @used-by :meth:`ReviewPromptPreToolGate.__check_invoke_subagent()`
	@staticmethod
	def __iter_subagent_items(args: dict) -> list[dict]:
		raw_subs = args.get('Subagents')
		invalid = False
		if not isinstance(raw_subs, str):
			subs = raw_subs
		else:
			try:
				subs = json.loads(raw_subs)
			except ValueError:
				subs, invalid = ([], True)
		if not subs and (not invalid):
			subs = [args]
		return [item for item in subs if isinstance(item, dict)] if isinstance(subs, list) else []
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`ReviewPromptPreToolGate.__is_upward_parent_msg()`
	@staticmethod
	def __sender_parent_id(payload: dict | None) -> str:
		r = next((str(payload[k]).strip().lower() for k in ('parentConversationId', 'parent_conversation_id', 'parentId', 'parent_id') if isinstance(payload, dict) and payload.get(k)), '')
		if (not r) and isinstance(payload, dict):
			cid = next((str(payload[k]).strip() for k in ('conversationId', 'conversation_id', 'sessionId', 'session_id') if payload.get(k)), '')
			db_raw = str(payload.get('dbPath') or payload.get('db_path') or '').strip()
			tx_raw = str(payload.get('transcriptPath') or payload.get('transcript_path') or '').strip()
			if cid and db_raw:
				r = ReviewPromptPreToolGate.__query_parent_id(Path(db_raw), 'SELECT parent_id FROM session_v2 WHERE LOWER(id)=LOWER(?) LIMIT 1', cid)
			elif cid and tx_raw:
				be = next((anc for anc in Path(tx_raw).resolve().parents[:6] if (anc / 'conversation_summaries.db').is_file()), None)
				r = ReviewPromptPreToolGate.__query_parent_id(be / 'conversation_summaries.db', 'SELECT parent_conversation_id FROM conversation_summaries WHERE lower(conversation_id)=? LIMIT 1', cid.lower()) if None is not be else ''
		return r
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :meth:`ReviewPromptPreToolGate.__sender_parent_id()`
	@staticmethod
	def __query_parent_id(db_path: Path, sql: str, cid: str) -> str:
		r = ''
		if db_path.is_file():
			try:
				with closing(sqlite3.connect(db_path.resolve().as_uri() + '?mode=ro', uri=True, timeout=0.5)) as conn:
					row = conn.execute(sql, (cid,)).fetchone()
					r = str(row[0] or '').strip().lower() if None is not row and row[0] else ''
			except (OSError, sqlite3.Error):
				r = ''
		return r
	# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
	# @used-by :func:`agent_tools.gates.review_prompt.check()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_05_negative_security_matrix_envelope_spoof_builder_and_invariant_waiver_blocks()`
	# @used-by :meth:`test_arch_strategist_role_and_envelope.ArchStrategistRoleAndEnvelopeTests.test_04_review_prompt_pre_tool_gate_enforces_strategist_envelope_across_surfaces_and_hook_budget()`
	# @used-by :meth:`test_policy_verifier_role_and_envelope.PolicyVerifierRoleAndEnvelopeTests.test_04_review_prompt_and_isolation_gates_enforce_policy_verifier_across_surfaces_and_budget()`
	# @used-by :meth:`test_policy_verifier_role_and_envelope.PolicyVerifierRoleAndEnvelopeTests.test_05_plugin_isolation_null_coercion_and_concurrency_defaults()`
	# @used-by :meth:`test_review_prompt_gate.ReviewPromptGateTests.test_03_pre_tool_gate_classifies_scopes_and_allows_non_review_subagents()`
	# @used-by :meth:`test_reviewer_prompt_builder.ReviewerPromptBuilderTests.test_01_builder_leaf_import_isolation_and_neutral_falsifier_and_standard_prompts()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_01_producer_consumer_roundtrip_review_contracts_and_validator()`
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r: str | None = None
		if isinstance(args, dict):
			if 'invoke_subagent' == name:
				r = ReviewPromptPreToolGate.__check_invoke_subagent(args)
			elif 'send_message' == name:
				r = ReviewPromptPreToolGate.__check_send_message(args, payload)
			elif 'subagent' == name:
				r = ReviewPromptPreToolGate.__check_subagent(args)
		return r
	# 2026-12-23 "Register cross-platform POLICY role and PolicyPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/848
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__is_exempt_reviewer()`
	# @used-by :meth:`ReviewPromptPreToolGate.__check_invoke_subagent()`
	# @used-by :meth:`test_arch_strategist_role_and_envelope.ArchStrategistRoleAndEnvelopeTests.test_04_review_prompt_pre_tool_gate_enforces_strategist_envelope_across_surfaces_and_hook_budget()`
	# @used-by :meth:`test_policy_verifier_role_and_envelope.PolicyVerifierRoleAndEnvelopeTests.test_04_review_prompt_and_isolation_gates_enforce_policy_verifier_across_surfaces_and_budget()`
	@staticmethod
	def classify_review_kind(args: dict) -> Literal['arch', 'policy', 'strategist', 'upwork'] | None:
		type_name = str(args.get('TypeName') or '').strip()
		norm_prompt = str(args.get('Prompt') or '').replace('\\', '/')
		if type_name in ReviewPromptPreToolGate.__IGNORED_TYPES:
			r: Literal['arch', 'policy', 'strategist', 'upwork'] | None = None
		elif 'arch-auditor' == type_name:
			r = 'arch'
		elif 'arch-strategist' == type_name:
			r = 'strategist'
		elif 'policy-verifier' == type_name:
			r = 'policy'
		elif 'self' == type_name and None is not ReviewPromptPreToolGate.__UPWORK_RE.search(norm_prompt):
			r = 'upwork'
		else:
			r = None
		return r
