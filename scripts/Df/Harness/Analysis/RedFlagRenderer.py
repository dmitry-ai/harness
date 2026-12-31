# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-28 "Switch root .md to bare URLs and structured Red Flags headings": https://github.com/dmitry-ai/harness/issues/417
from Df.Harness.Analysis.RedFlagValidator import CARD_HEADINGS, FLAGS
RU_STATUSES = {'confirmed': 'подтверждено', 'suspected': 'гипотеза', 'unresolved': 'не установлено по доступным данным'}
STATUSES = {'confirmed': 'confirmed', 'suspected': 'hypothesis', 'unresolved': 'unresolved from available data'}
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
class RedFlagRenderer:
	# @used-by :func:`agent_tools.red_flags.render_red_flags()`
	# @used-by :meth:`Df.Harness.Analysis.RedFlagSyncer.RedFlagSyncer.__build_section()`
	# @used-by :meth:`Df.Harness.Analysis.Renderer.Renderer.render()`
	def __init__(self, value: dict, *, project_card: bool=False, analysis_rel: str='ꘖ/KB/Analysis.json') -> None:
		self.__value = value
		self.__project_card = project_card
		self.__analysis_rel = analysis_rel
	# 2026-11-28 "Switch root .md to bare URLs and structured Red Flags headings": https://github.com/dmitry-ai/harness/issues/417
	# @used-by :meth:`RedFlagRenderer.render()`
	def __combo_warning(self, by_id: dict) -> list[str]:
		suspected = 'suspected' == by_id['RF-CLIENT-INTERMEDIARY']['status']
		if self.__project_card:
			qual = ' (посредничество пока является гипотезой)' if suspected else ''
			r = [f'**Оба Red Flags одновременно{qual}: высокая вероятность отказа от проекта.**  ']
		else:
			qual = ' (intermediation is currently a hypothesis)' if suspected else ''
			r = [f'**Both Red Flags simultaneously{qual}: high likelihood of declining the project.**  ']
		return r
	# 2026-11-28 "Switch root .md to bare URLs and structured Red Flags headings": https://github.com/dmitry-ai/harness/issues/417
	# @used-by :meth:`RedFlagRenderer.render()`
	def __render_flag(self, ident: str, flag: dict, pointers: dict[str, str]) -> list[str]:
		heading = CARD_HEADINGS[ident] if self.__project_card else FLAGS[ident][0]
		status_lbl = 'Статус' if self.__project_card else 'Status'
		status_val = RU_STATUSES[flag['status']] if self.__project_card else STATUSES[flag['status']]
		basis_lbl = 'Основание' if self.__project_card else 'Basis'
		refs = ', '.join((f"[{(ref)}](<{(pointers[ref] if self.__project_card else '#' + ref.lower())}>)" for ref in flag['basis_ids']))
		summary = '  \n'.join((ln.rstrip() for ln in flag['summary'].strip().splitlines()))
		return [f'## {heading}', f'{status_lbl}: {status_val}.  ', f'{summary}  ', f'{basis_lbl}: {refs}.  ']
	# 2026-11-28 "Switch root .md to bare URLs and structured Red Flags headings": https://github.com/dmitry-ai/harness/issues/417
	# @used-by :func:`agent_tools.red_flags.render_red_flags()`
	# @used-by :meth:`Df.Harness.Analysis.RedFlagSyncer.RedFlagSyncer.__build_section()`
	# @used-by :meth:`Df.Harness.Analysis.Renderer.Renderer.render()`
	def render(self) -> str:
		flags = self.__value.get('red_flags', [])
		if not flags:
			r = ''
		else:
			by_id = {flag['id']: flag for flag in flags}
			lines = ['# Red Flags']
			if 2 == len(by_id):
				lines.extend(self.__combo_warning(by_id))
			pointers = {claim['id']: f'{self.__analysis_rel}#/identity/{index}' for index, claim in enumerate(self.__value['identity'])}
			for ident in FLAGS:
				if ident in by_id:
					lines.extend(self.__render_flag(ident, by_id[ident], pointers))
			r = '\n'.join(lines) + '\n'
		return r