# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-29
# "Stratify grounding attribution scope and unify active corpus hydration":
# https://github.com/dmitry-ai/harness/issues/1277
from Df.Harness.Grounding.AttributionScopeSpecification import AttributionScopeSpecification
from Df.Harness.Grounding.BlockLineAuditor import BlockLineAuditor
from Df.Harness.Grounding.Tier0Index import Tier0Index
from Df.Harness.lib.grounding import META_REFUTATION_RE, RELATIONAL_MOD_RE, TIER2_NUMERIC_DOMAIN_RE, dfh_classify_provenance_tier, dfh_extract_block_links, dfh_filter_primary_sources, dfh_is_normative_harness_doc, dfh_is_primary_local_source, dfh_load_fact_ledger, dfh_markdown_parser
from agent_tools.claims import standalone_numbers
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class LocalSourceAuditor:
	# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
	# @used-by :func:`Df.Harness.lib.hook_markdown_ops._raw_doc_grounding_and_links()`
	# @used-by :func:`agent_tools.source_grounding.local_source_grounding_issues()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.LinkLocalTargetCheck.LinkLocalTargetCheck.__audit_touched_text()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.LinkLocalTargetCheck.LinkLocalTargetCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Verify1LocalNumbersCheck.Verify1LocalNumbersCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Issue.CommentGrounder.CommentGrounder.check_grounding()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__check_comments_evidence()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__lint_saved_issue_obj()`
	# @used-by :meth:`LocalSourceAuditor.__audit_linked_analyses()`
	# @used-by tests/141–160/141.py::T141::t1
	# @used-by tests/141–160/141.py::T141::t2
	# @used-by tests/141–160/141.py::T141::t3
	# @used-by tests/141–160/141.py::T141::t4
	# @used-by tests/141–160/141.py::T141::t5
	def __init__(self, root: Path, content: str, *, doc_path: Path | None=None, observed_texts: dict | None=None, cache: dict | None=None, visited: set | None=None, dedupe: bool=True) -> None:
		self.root, self.content = (Path(root).resolve(), content)
		self.doc_path = Path(doc_path).resolve() if None is not doc_path else None
		self.observed_texts, self.__dedupe = (observed_texts, bool(dedupe))
		self.cache = cache if None is not cache else {}
		self.visited = visited if None is not visited else set()
		self.index, self.errors = (Tier0Index.for_root(self.root), [])
		# 2026-12-29
		# "Stratify grounding attribution scope and unify active corpus hydration":
		# https://github.com/dmitry-ai/harness/issues/1277
		self.default_sources = self.__resolve_default_sources(self.doc_path)
		self.__reset_section_scope()
		self.quote_depth, self.list_depth, self.block_pure_discourse = (0, 0, False)
		self.linked_analyses: list[Path] = []
		# 2026-11-29 "Lazy-load LocalSourceAuditor.ledger_tuples to prevent PreToolUse hook timeouts": https://github.com/dmitry-ai/harness/issues/471
		self.__ledger_tuples: list[dict] | None = None
	# @used-by :meth:`LocalSourceAuditor.run()`
	def __audit_block(self, block) -> None:
		if 'heading_open' == block.type or ('list_item_open' == block.type and 1 == self.list_depth):
			self.__reset_section_scope()
		elif block.type in ('bullet_list_open', 'ordered_list_open'):
			self.list_depth += 1
		elif block.type in ('bullet_list_close', 'ordered_list_close'):
			self.list_depth = max(0, self.list_depth - 1)
		elif 'blockquote_open' == block.type:
			self.quote_depth += 1
		elif 'blockquote_close' == block.type:
			self.quote_depth = max(0, self.quote_depth - 1)
		elif 'inline' == block.type and block.content:
			self.__audit_inline_block(block)
	# @used-by :meth:`LocalSourceAuditor.__audit_block()`
	def __audit_inline_block(self, block) -> None:
		local_all, ext_urls, filtered_locals, primary_here, orphan_analyses = self.__resolve_block_sources(block)
		self.__check_tier2_sole_evidence(block.content, local_all, orphan_analyses, primary_here, ext_urls)
		# 2026-12-29
		# "Stratify grounding attribution scope and unify active corpus hydration":
		# https://github.com/dmitry-ai/harness/issues/1277
		local_disc = AttributionScopeSpecification.local_discourse_refs(local_all, primary_here)
		ev_exts = AttributionScopeSpecification.evidential_ext_urls(ext_urls)
		if not primary_here:
			if ev_exts and (not self.section_ext_urls):
				self.section_ext_urls = list(ev_exts)
		else:
			self.section_sources = primary_here
			self.section_all_locals = list(dict.fromkeys(filtered_locals + primary_here))
			self.section_ext_urls = list(ev_exts)
		self.__check_relational_operands(block.content, filtered_locals, ext_urls)
		self.block_pure_discourse = AttributionScopeSpecification.is_pure_discourse_block(self.doc_path, primary_here, local_disc, ext_urls)
		active_primary = [] if self.block_pure_discourse else (primary_here or self.section_sources or self.default_sources)
		block_locals = local_disc if self.block_pure_discourse else list(dict.fromkeys(filtered_locals + local_disc))
		BlockLineAuditor(self, block, block_locals, ext_urls, active_primary).audit()
	# @used-by :meth:`LocalSourceAuditor.run()`
	def __audit_linked_analyses(self) -> None:
		for ap in self.linked_analyses:
			try:
				a_text = ap.read_text(encoding='utf-8')
			except OSError:
				a_text = None
			if None is not a_text:
				sub_errs = LocalSourceAuditor(self.root, a_text, doc_path=ap, observed_texts=self.observed_texts, cache=self.cache, visited=self.visited).run()
				for se in sub_errs[:5]:
					self.errors.append(f'Linked {ap.parent.parent.name}/{ap.name} -> {se}')
	# @used-by :meth:`LocalSourceAuditor.__audit_inline_block()`
	def __check_relational_operands(self, text: str, filtered_locals: list[Path], ext_urls: list[str]) -> None:
		if RELATIONAL_MOD_RE.search(text) and (not META_REFUTATION_RE.search(text)):
			rel_operands = list(dict.fromkeys(filtered_locals + self.section_all_locals))
			if 2 > len(rel_operands) + len(ext_urls):
				self.errors.append('VERIFY-1 / LINK-1: Relational modification claim requires at least two distinct primary source operands (observed file and baseline reference), but fewer than 2 sources are linked')
			elif 2 <= len(rel_operands):
				op_hashes = {self.index.load_source_info(p, self.cache)['sha256'] for p in rel_operands if self.index.load_source_info(p, self.cache)['sha256']}
				if 1 == len(op_hashes):
					self.errors.append('VERIFY-1 / LINK-1: Relational modification claim is refuted because the linked local source operands are byte-identical (matching SHA-256)')
	# @used-by :meth:`LocalSourceAuditor.__audit_inline_block()`
	def __check_tier2_sole_evidence(self, text: str, local_all: list[Path], orphan_analyses: list[Path], primary_here: list[Path], ext_urls: list[str]) -> None:
		tier2_here = [p for p in local_all if 'tier_2' == dfh_classify_provenance_tier(p, self.root)] + orphan_analyses
		if tier2_here and (not primary_here) and (not ext_urls) and (not META_REFUTATION_RE.search(text)):
			non_analysis = [p for p in tier2_here if ('analysis.md' != p.name.lower() or p in orphan_analyses) and (not dfh_is_normative_harness_doc(p))]
			if non_analysis and TIER2_NUMERIC_DOMAIN_RE.search(text) and standalone_numbers(text):
				self.errors.append(f'VERIFY-1 / SCOPE-1: Tier 2 file ({non_analysis[0].name}) cannot serve as sole primary evidence for factual or numeric claims; cite a Tier 0 primary observation')
				for disc in self.index.discover_entities(text):
					dp = (self.root / disc['path']).resolve()
					if dp.is_file() and dp not in primary_here:
						primary_here.append(dp)
	# @used-by :meth:`LocalSourceAuditor.__resolve_block_sources()`
	def __collect_analysis_siblings(self, local_all: list[Path]) -> tuple[list[Path], list[Path]]:
		sibling_tier0: list[Path] = []
		orphan_analyses: list[Path] = []
		for lp in local_all:
			if 'analysis.md' == lp.name.lower():
				if not (lp.parent / 'source.md').is_file():
					orphan_analyses.append(lp)
				else:
					if lp not in self.linked_analyses:
						self.linked_analyses.append(lp)
					sib = (lp.parent / 'source.md').resolve()
					if sib not in sibling_tier0:
						sibling_tier0.append(sib)
		return (sibling_tier0, orphan_analyses)
	# @used-by :meth:`LocalSourceAuditor.ledger_tuples()`
	def __load_ledger_tuples(self) -> list[dict]:
		r: list[dict] = []
		seen_keys: set[tuple] = set()
		for tup in dfh_load_fact_ledger(self.root):
			self.__append_unique_tuple(tup, seen_keys, r)
		for disc in self.index.discover_entities(self.content):
			dp = (self.root / disc['path']).resolve()
			if dp.is_file():
				for tup in self.index.load_source_info(dp, self.cache).get('fact_tuples') or []:
					self.__append_unique_tuple(tup, seen_keys, r)
		return r
	# @used-by :meth:`LocalSourceAuditor.__audit_block()`
	# @used-by :meth:`LocalSourceAuditor.__init__()`
	def __reset_section_scope(self) -> None:
		self.section_sources = list(self.default_sources)
		self.section_all_locals = list(self.default_sources)
		self.section_ext_urls = []
	# @used-by :meth:`LocalSourceAuditor.__audit_inline_block()`
	def __resolve_block_sources(self, block) -> tuple[list[Path], list[str], list[Path], list[Path], list[Path]]:
		local_all, ext_urls = dfh_extract_block_links(block, self.root, self.doc_path)
		sibling_tier0, orphan_analyses = self.__collect_analysis_siblings(local_all)
		filtered_locals = dfh_filter_primary_sources(local_all)
		primary_here = [p for p in filtered_locals if dfh_is_primary_local_source(p)]
		for sib in sibling_tier0:
			if sib not in primary_here:
				primary_here.append(sib)
		return (local_all, ext_urls, filtered_locals, primary_here, orphan_analyses)
	# 2026-11-29 "Lazy-load LocalSourceAuditor.ledger_tuples to prevent PreToolUse hook timeouts": https://github.com/dmitry-ai/harness/issues/471
	# @used-by unused
	@property
	def ledger_tuples(self) -> list[dict]:
		if None is self.__ledger_tuples:
			self.__ledger_tuples = self.__load_ledger_tuples()
		return self.__ledger_tuples
	# @used-by :func:`Df.Harness.lib.hook_markdown_ops._raw_doc_grounding_and_links()`
	# @used-by :func:`agent_tools.source_grounding.local_source_grounding_issues()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.LinkLocalTargetCheck.LinkLocalTargetCheck.__audit_touched_text()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.LinkLocalTargetCheck.LinkLocalTargetCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Verify1LocalNumbersCheck.Verify1LocalNumbersCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Issue.CommentGrounder.CommentGrounder.check_grounding()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__check_comments_evidence()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__lint_saved_issue_obj()`
	# @used-by :meth:`LocalSourceAuditor.__audit_linked_analyses()`
	# @used-by tests/141–160/141.py::T141::t1
	# @used-by tests/141–160/141.py::T141::t2
	# @used-by tests/141–160/141.py::T141::t3
	# @used-by tests/141–160/141.py::T141::t4
	# @used-by tests/141–160/141.py::T141::t5
	def run(self) -> list[str]:
		r: list[str] = []
		if self.content and isinstance(self.content, str):
			skip = False
			if None is not self.doc_path:
				if dfh_is_normative_harness_doc(self.doc_path) or str(self.doc_path) in self.visited:
					skip = True
				else:
					self.visited.add(str(self.doc_path))
			if not skip:
				# 2026-11-29 "Lazy-load LocalSourceAuditor.ledger_tuples to prevent PreToolUse hook timeouts": https://github.com/dmitry-ai/harness/issues/471
				for block in dfh_markdown_parser().parse(self.content):
					self.__audit_block(block)
				self.__audit_linked_analyses()
				# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
				r = list(dict.fromkeys(self.errors)) if self.__dedupe else list(self.errors)
		return r
	# @used-by :meth:`LocalSourceAuditor.__load_ledger_tuples()`
	@staticmethod
	def __append_unique_tuple(tup: dict, seen_keys: set[tuple], out: list[dict]) -> None:
		tkey = (tup.get('entity'), tup.get('attribute'), tup.get('value'), tup.get('source_locator'))
		if tkey not in seen_keys:
			seen_keys.add(tkey)
			out.append(tup)
	# 2026-12-29
	# "Stratify grounding attribution scope and unify active corpus hydration":
	# https://github.com/dmitry-ai/harness/issues/1277
	# @used-by :meth:`LocalSourceAuditor.__init__()`
	@staticmethod
	def __resolve_default_sources(doc_path: Path | None) -> list[Path]:
		if None is not doc_path and (not AttributionScopeSpecification.is_plan_doc_path(doc_path)) and (doc_path.parent / 'source.md').is_file() and 'source.md' != doc_path.name.lower():
			r = [(doc_path.parent / 'source.md').resolve()]
		else:
			r = []
		return r