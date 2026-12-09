# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Workflow.StateUpdater import StateUpdater
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
class QuestionClaimer:
	# 2026-12-10 "Fix IntakeIndexer DOC-4 formatting and add audited QuestionRefresher lifecycle recovery": https://github.com/dmitry-ai/harness/issues/654
	__FORBIDDEN_OWNERS = frozenset({'aa', 'af', 'a.a', 'a.f', 'agent', 'arch', 'assistant', 'n/a', 'none', 'null', 'primary', 'self', 'subagent', 'tbd', 'todo', 'unknown'})
	# @used-by :meth:`Df.Harness.Workflow.QuestionRegistry.QuestionRegistry.claim()`
	# @used-by :meth:`test_df_harness_s11_wave2a_workflow.DfHarnessS11Wave2aWorkflowTests.test_workflow_question_registry_and_auditors()`
	def __init__(self, root, ident: str, owner: str, *, update_fn=None) -> None:
		from agent_tools.path_registry import project_paths
		self.__root = project_paths(root, exact_root=True).root
		self.__ident = ident
		# 2026-12-10 "Fix IntakeIndexer DOC-4 formatting and add audited QuestionRefresher lifecycle recovery": https://github.com/dmitry-ai/harness/issues/654
		self.__owner = owner.strip() if isinstance(owner, str) else owner
		self.__update_fn = update_fn
	# @used-by :meth:`QuestionClaimer.claim()`
	def __apply(self, state: dict) -> None:
		q = state['questions'][self.__ident]
		# 2026-12-10 "Fix IntakeIndexer DOC-4 formatting and add audited QuestionRefresher lifecycle recovery": https://github.com/dmitry-ai/harness/issues/654
		if q['status'] in ('complete', 'gap', 'superseded'):
			raise ValueError('Use the existing result; reopening requires a new documented question')
		if q['owner'] and q['owner'] != self.__owner:
			raise ValueError('Question already has an owner; inspect native subagent status before explicit handoff')
		for other in state['questions'].values():
			if other['id'] != self.__ident and other['owner'] and ('running' == other['status']) and (set(other['allowed_outputs']) & set(q['allowed_outputs'])):
				raise ValueError('Another active question owns the same output file')
		q.update(owner=self.__owner, status='running')
	# @used-by :meth:`Df.Harness.Workflow.QuestionRegistry.QuestionRegistry.claim()`
	# @used-by :meth:`test_df_harness_s11_wave2a_workflow.DfHarnessS11Wave2aWorkflowTests.test_workflow_question_registry_and_auditors()`
	def claim(self) -> dict:
		# 2026-12-10 "Fix IntakeIndexer DOC-4 formatting and add audited QuestionRefresher lifecycle recovery": https://github.com/dmitry-ai/harness/issues/654
		owner = self.validate_owner(self.__owner)
		upd = (lambda ev, fn: StateUpdater(self.__root, ev, fn).update()) if None is self.__update_fn else (lambda ev, fn: self.__update_fn(self.__root, ev, fn))
		return upd({'action': 'claim_question', 'question_id': self.__ident, 'owner': owner}, self.__apply)
	# 2026-12-10 "Fix IntakeIndexer DOC-4 formatting and add audited QuestionRefresher lifecycle recovery": https://github.com/dmitry-ai/harness/issues/654
	# @used-by :meth:`Df.Harness.Workflow.QuestionHandoff.QuestionHandoff.handoff()`
	# @used-by :meth:`QuestionClaimer.claim()`
	@classmethod
	def validate_owner(cls, raw: object) -> str:
		owner = raw.strip() if isinstance(raw, str) else ''
		if 2 > len(owner) or (2 == len(owner) and owner.isalpha()) or any((c.isspace() for c in owner)) or owner.lower() in cls.__FORBIDDEN_OWNERS:
			raise ValueError('Owner must be an observed session/subagent ID (not a generic role label or whitespace)')
		return owner
