# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-24 "Switch ResponseAuditor onto GateEngine and EvidenceIndexProvider": https://github.com/dmitry-ai/harness/issues/876
from Df.Harness.Aspect.Providers.EvidenceIndexProvider import EvidenceIndexProvider
from Df.Harness.Grounding.AnswerAuditContext import AnswerAuditContext
from Df.Harness.Grounding.CliCommandAuditor import CliCommandAuditor
from Df.Harness.Research.LinkAuditor import LinkAuditor
import json
import re
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
# 2026-12-24 "Switch ResponseAuditor onto GateEngine and EvidenceIndexProvider": https://github.com/dmitry-ai/harness/issues/876
class ResponseAuditor:
	__RELEASE_TAG_RE = re.compile(r'^https://github\.com/[^/\s]+/[^/\s]+/releases/tag/[^/\s#?]+$', re.I)
	__SHARED_ATTRS = (
		'attributed_quotes',
		'authored_links',
		'authored_urls',
		'client_urls',
		'failed_apex_hosts',
		'invalid_observations',
		'local_repo_urls',
		'observed_anchors',
		'observed_error_probe_texts',
		'observed_error_probes',
		'observed_http_topics',
		'observed_http_urls',
		'observed_texts',
		'observed_titles',
		'observed_topic_titles',
		'observed_topics',
		'observed_urls',
		'user_facing_urls',
		'verified_probe_error_urls',
		'working_apex_hosts',
	)
	# 2026-11-28 "Wire ProblemReportEvaluator into answer-check, answer-prepare, Stop Gate, TurnAuditor, and CrashAuditor": https://github.com/dmitry-ai/harness/issues/430
	# 2026-12-24 "Switch ResponseAuditor onto GateEngine and EvidenceIndexProvider": https://github.com/dmitry-ai/harness/issues/876
	# @used-by :func:`agent_tools.response_grounding.response_source_and_kb_issues()`
	# @used-by tests/21–40/26.py::T26::t10
	# @used-by tests/221–240/240.py
	# @used-by tests/221–240/240.py::T240::t1
	# @used-by tests/221–240/240.py::T240::t2
	def __init__(self, root: Path, response: str, requests: list[dict], *, touched_files=None, turn=None, native=None, turn_state=None, skip_df_analysis: bool=False) -> None:
		# 2026-12-27 "Defer PreTool policy loading and inject AnswerAuditContext across completion": https://github.com/dmitry-ai/harness/issues/1038
		self.__setup(response, AnswerAuditContext(root, native=native, requests=requests, skip_df_analysis=bool(skip_df_analysis), touched_files=touched_files, turn=turn, turn_state=turn_state))
	# 2026-12-24 "Switch ResponseAuditor onto GateEngine and EvidenceIndexProvider": https://github.com/dmitry-ai/harness/issues/876
	# @used-by :meth:`ResponseAuditor.validate()`
	def __eval_segment(self, engine, seg: dict, *, use_self_index: bool, include_touched: bool) -> list[str]:
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		tf = self.touched_files if include_touched else None
		idx = self.__index if use_self_index else EvidenceIndexProvider(self.root, seg['text'], requests=self.requests, touched_files=tf, turn=self.turn, turn_state=self.turn_state)
		# 2026-12-31
		# "Hydrate owned GitHub release receipts in ResponseAuditor":
		# https://github.com/dmitry-ai/harness/issues/1594
		self.__hydrate_release_receipts(idx)
		extra = {'evidence_index': idx, 'requests': self.requests, 'root': self.root, 'touched_files': tf, 'turn': self.turn, 'turn_state': self.turn_state}
		tgt, ctx = StageAdapter.for_answer_prepare(seg['text'], surface=seg['surface'], segment_id=seg['segment_id'], extra=extra, policy=self.__policy)
		res = engine.evaluate(Stage.ANSWER_PREPARE, tgt, ctx, policy=self.__policy)
		pfx = f"[artifact {seg['segment_id']}] " if 'plan_artifact' == seg['surface'] and seg['segment_id'] else ''
		return [f'{pfx}{v.message}' if pfx and (not v.message.startswith('[artifact ')) else v.message for v in res['violations']]
	# @used-by :meth:`ResponseAuditor.__eval_segment()`
	# @used-by :meth:`ResponseAuditor.__release_receipt_files()`
	# @used-by :meth:`ResponseAuditor.__setup()`
	# @used-by :meth:`ResponseAuditor.extract_markdown_refs()`
	# @used-by :meth:`ResponseAuditor.validate()`
	def __getattr__(self, name: str):
		if '_extract_markdown_refs' == name:
			return self.extract_markdown_refs
		raise AttributeError(f'{type(self).__name__!r} object has no attribute {name!r}')
	# 2026-12-31
	# "Hydrate owned GitHub release receipts in ResponseAuditor":
	# https://github.com/dmitry-ai/harness/issues/1594
	# @used-by :meth:`ResponseAuditor.__eval_segment()`
	def __hydrate_release_receipts(self, idx: EvidenceIndexProvider) -> None:
		if '/releases/tag/' in (idx.response or ''):
			for fp in self.__release_receipt_files():
				try:
					parsed = json.loads(fp.read_text(encoding='utf-8-sig'))
				except (OSError, ValueError):
					continue
				if isinstance(parsed, dict):
					self.__record_release_receipt(idx, parsed)
	# 2026-12-31
	# "Hydrate owned GitHub release receipts in ResponseAuditor":
	# https://github.com/dmitry-ai/harness/issues/1594
	# @used-by :meth:`ResponseAuditor.__hydrate_release_receipts()`
	def __release_receipt_files(self) -> list[Path]:
		found: list[Path] = []
		seen: set[str] = set()
		for base in (self.root / 'ꘖ/KB/Evidence/GitHub', self.root / 'ꘖ/KB/Evidence/github', self.root / 'ꘖ/data/releases'):
			if base.is_dir():
				for fp in base.rglob('release-*.json'):
					key = str(fp.resolve()).casefold()
					if fp.is_file() and key not in seen:
						seen.add(key)
						found.append(fp)
		return found
	# 2026-12-27 "Defer PreTool policy loading and inject AnswerAuditContext across completion": https://github.com/dmitry-ai/harness/issues/1038
	# @used-by :meth:`ResponseAuditor.__init__()`
	def __setup(self, response: str, ctx: AnswerAuditContext) -> None:
		self.root, self.response, self.requests, self.touched_files, self.turn, self.native, self.turn_state, self.skip_df_analysis = (Path(ctx.root).resolve(), response, list(ctx.requests), ctx.touched_files, ctx.turn, ctx.native, ctx.turn_state, bool(ctx.skip_df_analysis))
		if None is not ctx.policy:
			self.__policy = ctx.policy
		else:
			from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
			self.__policy = PlanDeliverableSpecification.resolve_answer_policy(root=self.root, turn=self.turn, native=self.native, turn_state=self.turn_state)
		self.__ctx = AnswerAuditContext(self.root, doc4_checked=ctx.doc4_checked, native=self.native, policy=self.__policy, requests=self.requests, skip_df_analysis=self.skip_df_analysis, touched_files=self.touched_files, turn=self.turn, turn_state=self.turn_state)
		self.errors = list(LinkAuditor.chat_reply_link_issues(response, root=self.root, policy=self.__policy))
		self.__index = EvidenceIndexProvider(self.root, response, requests=self.requests, touched_files=self.touched_files, turn=self.turn, turn_state=self.turn_state)
		for attr in self.__SHARED_ATTRS:
			setattr(self, attr, getattr(self.__index, attr))
	# @used-by :meth:`ResponseAuditor.__getattr__()`
	def extract_markdown_refs(self) -> None:
		self.__index.extract_markdown_refs()
	# 2026-11-28 "Enforce non-www user URL policy with KB alias grounding": https://github.com/dmitry-ai/harness/issues/416
	# 2026-12-24 "Switch ResponseAuditor onto GateEngine and EvidenceIndexProvider": https://github.com/dmitry-ai/harness/issues/876
	# @used-by :func:`agent_tools.response_grounding.response_source_and_kb_issues()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__audit_composite()`
	# @used-by tests/21–40/26.py::T26::t10
	# @used-by tests/221–240/240.py
	# @used-by tests/221–240/240.py::T240::t1
	# @used-by tests/221–240/240.py::T240::t2
	def validate(self) -> list[str]:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
		engine = GateEngine(AspectCatalog.sub_registry(AspectCatalog.RESPONSE_AUDITOR_ASPECT_IDS))
		segs = PlanDeliverableSpecification.split_composite_segments(self.response)
		single = 1 == len(segs)
		for idx, seg in enumerate(segs):
			for msg in self.__eval_segment(engine, seg, use_self_index=single, include_touched=0 == idx):
				if msg not in self.errors:
					self.errors.append(msg)
		self.local_repo_urls = self.__index.local_repo_urls
		# 2026-11-28 "Wire ProblemReportEvaluator into answer-check, answer-prepare, Stop Gate, TurnAuditor, and CrashAuditor": https://github.com/dmitry-ai/harness/issues/430
		# 2026-12-27 "Defer PreTool policy loading and inject AnswerAuditContext across completion": https://github.com/dmitry-ai/harness/issues/1038
		self.errors.extend(CliCommandAuditor.audit_turn_gates(self.response, self.__ctx))
		return self.errors
	# 2026-12-31
	# "Hydrate owned GitHub release receipts in ResponseAuditor":
	# https://github.com/dmitry-ai/harness/issues/1594
	# @used-by :meth:`ResponseAuditor.__hydrate_release_receipts()`
	@classmethod
	def __record_release_receipt(cls, idx: EvidenceIndexProvider, data: dict) -> None:
		rel = data.get('release') if isinstance(data.get('release'), dict) else data
		title = next((str(v).strip() for v in (rel.get('name'), rel.get('title'), rel.get('tag_name'), data.get('name'), data.get('tag_name')) if isinstance(v, str) and v.strip()), '')
		texts = [str(v).strip() for v in (rel.get('body'), rel.get('name'), rel.get('tag_name'), data.get('body')) if isinstance(v, str) and v.strip()]
		for raw_u in (data.get('html_url'), data.get('url'), rel.get('html_url'), rel.get('url')):
			if isinstance(raw_u, str) and cls.__RELEASE_TAG_RE.match(raw_u.strip()):
				nu = raw_u.strip().rstrip('/')
				idx.observed_urls.add(nu)
				idx.observed_http_urls.add(nu)
				if title:
					idx.observed_titles.setdefault(nu, title)
				if texts:
					idx.observed_texts.setdefault(nu, []).extend(texts)
	# 2026-12-27 "Defer PreTool policy loading and inject AnswerAuditContext across completion": https://github.com/dmitry-ai/harness/issues/1038
	# @used-by :func:`agent_tools.response_grounding.response_source_and_kb_issues()`
	# @used-by :meth:`Df.Harness.Journal.ArtifactBackfillReconciler.ArtifactBackfillReconciler.__audit_composite()`
	@classmethod
	def from_context(cls, response: str, ctx: AnswerAuditContext) -> ResponseAuditor:
		obj = cls.__new__(cls)
		obj.__setup(response, ctx)
		return obj
	# @used-by :func:`agent_tools.response_grounding._is_descriptive_title_label()`
	@staticmethod
	def is_descriptive_title_label(label: str, href: str) -> bool:
		return EvidenceIndexProvider.is_descriptive_title_label(label, href)
	# @used-by :func:`agent_tools.response_grounding._titles_compatible()`
	@staticmethod
	def titles_compatible(claimed: str, observed: str) -> bool:
		return EvidenceIndexProvider.titles_compatible(claimed, observed)