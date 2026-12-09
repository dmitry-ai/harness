# 2026-12-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-10 "Fix IntakeIndexer DOC-4 formatting and add audited QuestionRefresher lifecycle recovery": https://github.com/dmitry-ai/harness/issues/654
from __future__ import annotations
from copy import deepcopy
from Df.Core.lib.sha256 import df_sha256
from Df.Harness.Project.Intake.IntakePathGuard import IntakePathGuard
from Df.Harness.Workflow.HashCollector import HashCollector
from Df.Harness.Workflow.KbAuditor import KbAuditor
from Df.Harness.Workflow.ReceiptVerifier import ReceiptVerifier
from Df.Harness.Workflow.StateUpdater import StateUpdater
from Df.Harness.lib.hook_runtime_ops import dfh_scan_doc4_sentence_issues
from agent_tools.research import inside
class QuestionRefresher:
	__LEGACY_INTRO = b'Previous paths in receipts record provenance only. Working links point to permanent evidence.'
	__SPLIT_INTRO_VARIANTS = (b'Previous paths in receipts record provenance only.  \nWorking links point to permanent evidence.', b'Previous paths in receipts record provenance only.\nWorking links point to permanent evidence.', b'Previous paths in receipts record provenance only.\n\nWorking links point to permanent evidence.')
	# @used-by :meth:`Df.Harness.Workflow.QuestionRegistry.QuestionRegistry.refresh()`
	def __init__(self, root, ident: str, reason: str, *, update_fn=None) -> None:
		from agent_tools.path_registry import project_paths
		self.__pp = project_paths(root, exact_root=True)
		self.__root = self.__pp.root
		self.__ident = ident
		self.__reason = reason.strip() if isinstance(reason, str) else ''
		self.__update_fn = update_fn
	# @used-by :meth:`QuestionRefresher.refresh()`
	def __apply(self, state: dict, audit: dict) -> None:
		q = state['questions'].get(self.__ident)
		if None is q or q.get('status') not in ('complete', 'gap'):
			raise ValueError(f'Question {self.__ident} must exist with status complete or gap to refresh')
		if not ReceiptVerifier(self.__root, {'inputs': {}, 'outputs': q['results']}).is_current():
			raise ValueError('Question results changed on disk; question-refresh requires unchanged outputs')
		cur_inputs = HashCollector(self.__root, list(q['inputs'])).collect()
		changed = {rel: {'old': q['inputs'][rel], 'new': dig} for rel, dig in cur_inputs.items() if q['inputs'][rel] != dig}
		if not changed:
			raise ValueError('Question inputs are already current; no refresh needed')
		for rel, pair in changed.items():
			self.__verify_non_semantic_input(rel, pair['old'])
		audit['changed'] = changed
		q['inputs'] = cur_inputs
		q.setdefault('input_refreshes', []).append({'at': HashCollector.utc_now(), 'reason': self.__reason, 'changed': changed})
		self.__sync_research_stage(state, q)
	# @used-by :meth:`QuestionRefresher.__is_formatting_only_history()`
	# @used-by :meth:`QuestionRefresher.__verify_intake_index()`
	@staticmethod
	def __is_doc4_clean(text: str) -> bool:
		return (not KbAuditor.doc4_sentence_issues(text)) and (not dfh_scan_doc4_sentence_issues(text, mode='hook'))
	# @used-by :meth:`QuestionRefresher.__verify_non_semantic_input()`
	def __is_formatting_only_history(self, path, old_sha: str, new_text: str) -> bool:
		hist = self.__pp.data_dir / 'render-history' / df_sha256(str(path.resolve()).encode())[:16] / (old_sha + path.suffix)
		tokens_match = hist.is_file() and ' '.join(hist.read_text(encoding='utf-8-sig').split()) == ' '.join(new_text.split())
		return tokens_match and ('.md' != path.suffix.lower() or self.__is_doc4_clean(new_text))
	# @used-by :meth:`QuestionRefresher.__apply()`
	def __sync_research_stage(self, state: dict, q: dict) -> None:
		research = state.get('stages', {}).get('research')
		if isinstance(research, dict) and isinstance(research.get('research_questions'), dict) and self.__ident in research['research_questions']:
			research['research_questions'][self.__ident] = deepcopy(q)
	# @used-by :meth:`QuestionRefresher.__verify_non_semantic_input()`
	@classmethod
	def __verify_intake_index(cls, rel: str, raw: bytes, text: str, old_sha: str) -> None:
		if not text.startswith(IntakePathGuard.INDEX_MARKER) or (not cls.__is_doc4_clean(text)):
			raise ValueError(f'Generated intake index ({rel}) must carry INDEX_MARKER and satisfy DOC-4 before refresh')
		norm = raw.replace(b'\r\n', b'\n')
		matched = any((v in norm and df_sha256(norm.replace(v, cls.__LEGACY_INTRO, 1)) == old_sha for v in cls.__SPLIT_INTRO_VARIANTS))
		if not matched:
			raise ValueError(f'Generated intake index ({rel}) differs substantively from legacy line-4 migration; use question-add with --supersedes')
	# @used-by :meth:`QuestionRefresher.__apply()`
	def __verify_non_semantic_input(self, rel: str, old_sha: str) -> None:
		target = inside(self.__root, rel)
		raw = target.read_bytes()
		text = raw.decode('utf-8-sig', errors='ignore').replace('\r\n', '\n')
		if target.resolve() == (self.__pp.kb_dir / 'Intake.md').resolve():
			self.__verify_intake_index(rel, raw, text, old_sha)
		elif not self.__is_formatting_only_history(target, old_sha, text):
			raise ValueError(f'Input {rel} has substantive or unproven changes; use question-add with --supersedes instead of non-semantic formatting refresh')
	# @used-by :meth:`Df.Harness.Workflow.QuestionRegistry.QuestionRegistry.refresh()`
	def refresh(self) -> dict:
		if 10 > len(self.__reason):
			raise ValueError('Refresh requires an explicit audit reason (>= 10 chars)')
		audit: dict = {'action': 'refresh_question', 'question_id': self.__ident, 'reason': self.__reason}
		upd = (lambda ev, fn: StateUpdater(self.__root, ev, fn).update()) if None is self.__update_fn else (lambda ev, fn: self.__update_fn(self.__root, ev, fn))
		return upd(audit, lambda state: self.__apply(state, audit))
