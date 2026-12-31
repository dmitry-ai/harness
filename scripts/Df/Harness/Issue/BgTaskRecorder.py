# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Git.IssueActionExtractor import IssueActionExtractor
from Df.Harness.lib.issue import dfh_is_df_issue_command_text
from agent_tools.tdd.outcomes import _BG_TASK_FINISHED_RE, _BG_TASK_LOG_RE, _uri_to_local_path
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class BgTaskRecorder:
	# @used-by :func:`agent_tools.issue_first_bg.handle_antigravity_bg_task_message()`
	# @used-by :meth:`BgTaskRecorder.record_subagent()`
	# @used-by tests/21–40/35.py::T35::t10
	def __init__(self, c_str: str, step_idx, seg: dict, parse_command_outcome) -> None:
		self.__c_str = c_str
		self.__step_idx = step_idx
		self.__seg = seg
		self.__parse_outcome = parse_command_outcome
		# 2026-12-31
		# "Delegate subagent background task completion to BgTaskRecorder":
		# https://github.com/dmitry-ai/harness/issues/1492
		self.__bg_index: dict[str, dict] | None = None
		self.__sub_step: int | None = None
		self.__subagent_id: str | None = None
	# 2026-12-31
	# "Delegate subagent background task completion to BgTaskRecorder":
	# https://github.com/dmitry-ai/harness/issues/1492
	# @used-by :meth:`BgTaskRecorder.__record_seg_issues()`
	def __record_df_issue(self, eff_step: int, cmd: str, outs: list[str], sub_step: int | None) -> None:
		from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
		if 'issue_first_events' in self.__seg:
			self.__seg['issue_first_events'].extend(IssueFirstPreToolEvaluator.build_issue_action_events(eff_step, cmd, outs, sub_step=sub_step, subagent_id=self.__subagent_id))
		if 'issue_actions' in self.__seg:
			extra = {'step': eff_step, 'subagent_id': self.__subagent_id} if self.__subagent_id else {'step': eff_step}
			for act in IssueActionExtractor(outs).extract():
				self.__seg['issue_actions'].append({**act, **extra})
	# @used-by :meth:`BgTaskRecorder.record()`
	def __record_seg_issues(self, cev: dict, fin_body: str, prev_log: str | None) -> None:
		from agent_tools.issue_first_gate import build_repo_init_events
		cmd = str(cev.get('cmd') or '')
		eff_step = self.__step_idx if isinstance(self.__step_idx, int) else int(cev.get('step', 0))
		outs = self.__bg_fin_outputs(fin_body, prev_log)
		# 2026-12-31
		# "Delegate subagent background task completion to BgTaskRecorder":
		# https://github.com/dmitry-ai/harness/issues/1492
		sub_step = self.__resolve_sub_step(cev)
		if dfh_is_df_issue_command_text(cmd):
			self.__record_df_issue(eff_step, cmd, outs, sub_step)
		# 2026-12-12 "Exempt initial empty-repository scaffold writes in IssueFirstEvaluator": https://github.com/dmitry-ai/harness/issues/681
		if 'issue_first_events' in self.__seg and cmd:
			raw_cwd = str(cev.get('cwd') or '').strip()
			eff_cwd = Path(raw_cwd) if raw_cwd else None
			self.__seg['issue_first_events'].extend(build_repo_init_events(eff_step, cmd, outs, cwd=eff_cwd, sub_step=sub_step, subagent_id=self.__subagent_id))
	# 2026-12-31
	# "Delegate subagent background task completion to BgTaskRecorder":
	# https://github.com/dmitry-ai/harness/issues/1492
	# @used-by :meth:`BgTaskRecorder.__record_seg_issues()`
	def __resolve_sub_step(self, cev: dict) -> int | None:
		return (cev.get('sub_step') if None is self.__sub_step else self.__sub_step) if self.__subagent_id else None
	# 2026-12-31
	# "Delegate subagent background task completion to BgTaskRecorder":
	# https://github.com/dmitry-ai/harness/issues/1492
	# @used-by :func:`agent_tools.issue_first_bg.handle_antigravity_bg_task_message()`
	# @used-by :meth:`BgTaskRecorder.record_subagent()`
	# @used-by tests/21–40/35.py::T35::t10
	def record(self) -> bool:
		r = False
		m_fin = _BG_TASK_FINISHED_RE.search(self.__c_str)
		if m_fin:
			fin_tid, fin_body = (m_fin.group(1).strip(), m_fin.group(2))
			bg_idx = self.__seg.get('bg_tdd_index') or {} if None is self.__bg_index else self.__bg_index
			cev = bg_idx.get(fin_tid)
			if None is not cev:
				prev_log = (cev.get('outcome') or {}).get('background_log_path')
				cev['outcome'] = self.__parse_outcome(fin_body)
				self.__record_seg_issues(cev, fin_body, prev_log)
				r = True
		return r
	# @used-by :meth:`BgTaskRecorder.__record_seg_issues()`
	@staticmethod
	def __bg_fin_outputs(fin_body: str, log_path: str | None) -> list[str]:
		r = [fin_body]
		m_log = _BG_TASK_LOG_RE.search(fin_body)
		cand = _uri_to_local_path(m_log.group(1)) if m_log else (Path(log_path) if log_path else None)
		if None is not cand and cand.is_file():
			try:
				r.append(cand.read_text(encoding='utf-8', errors='replace'))
			except OSError:
				pass
		return r
	# 2026-12-31
	# "Delegate subagent background task completion to BgTaskRecorder":
	# https://github.com/dmitry-ai/harness/issues/1492
	# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__handle_subagent_bg_message()`
	# @used-by tests/21–40/35.py::T35::t10
	@classmethod
	def record_subagent(cls, c_str: str, anchor_step: int, seg: dict, ctx: dict) -> bool:
		rec = cls(c_str, anchor_step, seg, ctx['parse_outcome'])
		rec.__bg_index = ctx['bg_index']
		rec.__sub_step = ctx.get('sub_step')
		rec.__subagent_id = ctx['subagent_id']
		return rec.record()
