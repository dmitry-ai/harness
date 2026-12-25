# 2026-10-15 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
from Df.Harness.Analysis.RedFlagRenderer import RedFlagRenderer, STATUSES
from Df.Harness.Analysis.RedFlagSyncer import END, RedFlagSyncer, START
from Df.Harness.Analysis.RedFlagValidator import FLAGS, RedFlagValidator
# @used-by :mod:`agent_tools.red_flags`
def red_flag_issues(value, claims):
	return RedFlagValidator(value, claims).issues()
# @used-by :mod:`agent_tools.red_flags`
def render_red_flags(value, *, project_card=False, analysis_rel='\ua616/KB/Analysis.json'):
	return RedFlagRenderer(value, project_card=project_card, analysis_rel=analysis_rel).render()
# @used-by :mod:`agent_tools.red_flags`
def sync_project_red_flags(root, value):
	return RedFlagSyncer(root, value).sync()
__all__ = ['END', 'FLAGS', 'START', 'STATUSES', 'red_flag_issues', 'render_red_flags', 'sync_project_red_flags']