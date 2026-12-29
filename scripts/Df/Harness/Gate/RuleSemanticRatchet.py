# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
# 2026-12-27
# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
# https://github.com/dmitry-ai/harness/issues/1095
from Df.Harness.Gate.RuleRatchetAnchorExtractor import RuleRatchetAnchorExtractor as E
import difflib
import re
# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
class RuleSemanticRatchet:
	MIN_MIGRATED_BYTES = 32
	MIN_SHRINK_SECTION_BYTES = 100
	SHRINK_RATIO_LIMIT = 0.90
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.check_shared_rule_semantic_ratchet()`
	# @used-by :meth:`RuleSemanticRatchet.evaluate_staged()`
	# @used-by tests/41–60/50.py::T50::t1
	# @used-by tests/41–60/50.py::T50::t10
	# @used-by tests/41–60/50.py::T50::t12
	# @used-by tests/41–60/50.py::T50::t13
	# @used-by tests/41–60/50.py::T50::t14
	# @used-by tests/41–60/50.py::T50::t15
	# @used-by tests/41–60/50.py::T50::t16
	# @used-by tests/41–60/50.py::T50::t17
	# @used-by tests/41–60/50.py::T50::t18
	# @used-by tests/41–60/50.py::T50::t2
	# @used-by tests/41–60/50.py::T50::t3
	# @used-by tests/41–60/50.py::T50::t9
	# @used-by tests/41–60/60.py::T60::t1
	# @used-by tests/41–60/60.py::T60::t4
	def __init__(self, target_path: Path, baseline_text: str, candidate_text: str, *, repo_root: Path | None=None) -> None:
		self.__target = Path(target_path)
		self.__baseline = str(baseline_text or '')
		self.__candidate = str(candidate_text or '')
		self.__repo_root = Path(repo_root).resolve() if None is not repo_root else None
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleSemanticRatchet.__plan_section_checks()`
	def __build_deleted_item(self, hd: str, secs: tuple[dict[str, str], dict[str, str]], anc_ctx: tuple[dict[str, set[str]], dict[str, dict[str, set[str]]]]) -> dict[str, Any] | None:
		old_s, new_s = secs
		old_a, add_in = anc_ctx
		losses = {k: sorted((x for x in old_a[k] if not any((x in add_in[oh][k] for oh in add_in)))) for k in E.ANCHOR_KINDS}
		losses['headings'] = [hd] if hd else []
		olen = len(old_s[hd].encode('utf-8'))
		shrink_b = olen if RuleSemanticRatchet.MIN_SHRINK_SECTION_BYTES <= olen else 0
		if 0 < shrink_b and RuleSemanticRatchet.__intra_shrink_transferred(hd, old_s, new_s, shrink_b):
			shrink_b = 0
		src = RuleSemanticRatchet.__added_lines_text(self.__baseline, self.__candidate)
		return {'hd': hd, 'losses': losses, 'nbody': '', 'obody': old_s[hd], 'shrink_b': shrink_b, 'source': src} if any(losses.values()) or 0 < shrink_b else None
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleSemanticRatchet.__verify_plan()`
	def __filter_section_losses(self, losses: dict[str, list[str]], ev: dict[str, tuple[Path, str, int, int, bool]]) -> dict[str, list[str]]:
		if not ev:
			r = losses
		else:
			added_text = '\n'.join((txt for _, txt, _, _, _ in ev.values()))
			add_anc = E.extract_anchors(added_text)
			add_thresh = add_anc['thresholds'] | E.extract_thresholds('\n'.join(add_anc['fences']))
			added_links = self.__normalized_added_links(ev)
			r = {
				'backticks': [t for t in losses['backticks'] if not RuleSemanticRatchet.__anchor_migrated('backticks', t, add_anc, added_text)],
				'fences': [f for f in losses['fences'] if f not in add_anc['fences']],
				'headings': [h for h in losses['headings'] if not RuleSemanticRatchet.__anchor_migrated('headings', h, add_anc, added_text)],
				'links': [lk for lk in losses['links'] if not self.__link_migrated(lk, added_links, added_text)],
				'thresholds': [th for th in losses['thresholds'] if th not in add_thresh],
			}
		return r
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.evaluate()`
	def __format_denial(self, missing: dict[str, list[str]], shrunk: list[str]) -> str:
		parts: list[str] = []
		for key in ('headings', 'backticks', 'thresholds', 'fences', 'links'):
			if missing[key]:
				parts.append(f"{key}={', '.join(missing[key][:8])}")
		if shrunk:
			parts.append(f"shrunk_sections(>10%)={', '.join(shrunk[:6])}")
		detail = '; '.join(parts)
		return f'RULES-SEMANTIC-RATCHET: Edit to {self.__target.name} drops normative content without verified RULE_EXTRACT migration ({detail}); migrate removed anchors into added lines of a non-blind linked references/ or skills/ target, or obtain a SCOPE-1 grant on gate.rules_semantic_ratchet.'
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.__filter_section_losses()`
	def __link_migrated(self, raw_link: str, added_links: set[str], added_text: str) -> bool:
		norm, frag = self.__normalize_link_rel(raw_link, self.__target)
		key = f'{norm}#{frag}' if raw_link.strip().strip('<>').startswith('#') and frag else norm
		return key in added_links or E.anchor_matches_prose(added_text, key)
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.__prewarm_targets()`
	# @used-by :meth:`RuleSemanticRatchet.__resolve_section_evidence()`
	def __linked_targets_in(self, text: str) -> list[tuple[Path, str, str]]:
		out: list[tuple[Path, str, str]] = []
		seen: set[tuple[str, str]] = set()
		self_res = self.__target.resolve()
		# 2026-12-27
		# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
		# https://github.com/dmitry-ai/harness/issues/1095
		for raw, repo_rel in E.target_refs_in(text):
			triple = self.__resolve_migration_dest(raw, self_res, repo_rel=repo_rel)
			if None is not triple and (triple[1], triple[2]) not in seen:
				seen.add((triple[1], triple[2]))
				out.append(triple)
		return out
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.__link_migrated()`
	# @used-by :meth:`RuleSemanticRatchet.__normalized_added_links()`
	def __normalize_link_rel(self, raw_link: str, source_file: Path) -> tuple[str, str]:
		dest_str, has_frag, frag = raw_link.strip().strip('<>').partition('#')
		dest_str, norm_frag = (dest_str.strip(), frag.strip().lower() if has_frag else '')
		if (not dest_str) and norm_frag:
			base = self.__rel_or_fallback(source_file.resolve(), source_file.resolve().name)
		elif (not dest_str) or re.match(r'^[a-z]+://', dest_str, re.I):
			base = dest_str
		else:
			base = self.__rel_or_fallback((source_file.resolve().parent / dest_str).resolve(), dest_str)
		return (base, norm_frag)
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.__filter_section_losses()`
	def __normalized_added_links(self, ev: dict[str, tuple[Path, str, int, int, bool]]) -> set[str]:
		out: set[str] = set()
		for dest_path, txt, _, _, _ in ev.values():
			for raw in E.MD_LINK_RE.findall(txt):
				base, frag = self.__normalize_link_rel(raw, dest_path)
				if base:
					out.add(base)
					if frag:
						out.add(f'{base}#{frag}')
		return out
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleSemanticRatchet.evaluate()`
	def __plan_section_checks(self) -> list[dict[str, Any]]:
		old_s, new_s = (E.split_sections(self.__baseline), E.split_sections(self.__candidate))
		old_a = {hd: E.extract_anchors(b) for hd, b in old_s.items()}
		new_a = {hd: E.extract_anchors(b) for hd, b in new_s.items()}
		add_in = {hd: {k: new_a[hd][k] - old_a.get(hd, {k: set()})[k] for k in E.ANCHOR_KINDS} for hd in new_a}
		items: list[dict[str, Any]] = []
		for hd in sorted(old_s):
			item = RuleSemanticRatchet.__build_section_item(hd, (old_s, new_s), (old_a[hd], new_a[hd], add_in)) if hd in new_s else self.__build_deleted_item(hd, (old_s, new_s), (old_a[hd], add_in))
			if None is not item:
				items.append(item)
		return items
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleSemanticRatchet.evaluate()`
	def __prewarm_targets(self, plan: list[dict[str, Any]], *, use_index: bool) -> None:
		if None is not self.__repo_root and (self.__repo_root / '.git').exists():
			rels = sorted({rel for it in plan for _, rel, _ in self.__linked_targets_in(it['source'])})
			if rels:
				from Df.Harness.Tdd.Enforcement import Enforcement
				Enforcement.prewarm_staged(self.__repo_root, rels, use_index=use_index)
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.__target_evidence_entry()`
	def __read_target_current(self, path: Path, rel: str, *, use_index: bool) -> str | None:
		if use_index and None is not self.__repo_root and (self.__repo_root / '.git').exists():
			from Df.Harness.Tdd.Enforcement import Enforcement
			r = Enforcement.git_index_text(self.__repo_root, rel)
		else:
			r = path.read_text(encoding='utf-8-sig', errors='replace') if path.is_file() else None
		return r
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.__target_evidence_entry()`
	def __read_target_head(self, rel: str) -> str | None:
		r: str | None = None
		if None is not self.__repo_root and (self.__repo_root / '.git').exists():
			from Df.Harness.Tdd.Enforcement import Enforcement
			r = Enforcement.git_head_text(self.__repo_root, rel)
		return r
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.__normalize_link_rel()`
	def __rel_or_fallback(self, cand: Path, fallback: str) -> str:
		return cand.relative_to(self.__repo_root).as_posix() if None is not self.__repo_root and cand.is_relative_to(self.__repo_root) else fallback
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.__linked_targets_in()`
	def __resolve_migration_dest(self, raw: str, self_res: Path, *, repo_rel: bool=False) -> tuple[Path, str, str] | None:
		r: tuple[Path, str, str] | None = None
		dest_str, _, frag = raw.strip().strip('<>').partition('#')
		dest_str = dest_str.strip()
		if dest_str and None is not self.__repo_root and (not re.match(r'^[a-z]+://', dest_str, re.I)):
			base_dir = self.__repo_root if repo_rel else self.__target.resolve().parent
			cand = (base_dir / dest_str).resolve()
			if cand != self_res and cand.is_relative_to(self.__repo_root):
				rel = cand.relative_to(self.__repo_root).as_posix()
				if RuleSemanticRatchet.__is_allowed_migration_rel(rel):
					r = (cand, rel, frag.strip().lower())
		return r
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleSemanticRatchet.__verify_plan()`
	def __resolve_section_evidence(self, item: dict[str, Any], *, use_index: bool) -> dict[str, tuple[Path, str, int, int, bool]]:
		ev: dict[str, tuple[Path, str, int, int, bool]] = {}
		for dest in self.__linked_targets_in(item['source']):
			entry = self.__target_evidence_entry(dest, item, use_index=use_index)
			if None is not entry:
				ev[entry[0]] = entry[1]
		return ev
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleSemanticRatchet.__resolve_section_evidence()`
	def __target_evidence_entry(self, dest: tuple[Path, str, str], item: dict[str, Any], *, use_index: bool) -> tuple[str, tuple[Path, str, int, int, bool]] | None:
		path, rel, frag = dest
		cur = self.__read_target_current(path, rel, use_index=use_index)
		parts = RuleSemanticRatchet.__extract_target_texts(cur, self.__read_target_head(rel), frag, item['hd']) if None is not cur else None
		if None is parts:
			r: tuple[str, tuple[Path, str, int, int, bool]] | None = None
		else:
			diff_txt, sec_txt, sec_key = parts
			canon_ok = bool(sec_txt) and RuleSemanticRatchet.__is_canonical_ref_rel(rel) and E.is_canonical_overlap(item['obody'], item['nbody'], sec_txt)
			r = RuleSemanticRatchet.__pack_evidence(path, (rel, frag, sec_key), (diff_txt, sec_txt, canon_ok))
		return r
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleSemanticRatchet.evaluate()`
	def __verify_plan(self, plan: list[dict[str, Any]], *, use_index: bool) -> tuple[dict[str, list[str]], list[str]]:
		rem: dict[str, list[str]] = {k: [] for k in ('headings', 'backticks', 'thresholds', 'fences', 'links')}
		shrunk_fail, passed = ([], [])
		for item in plan:
			ev = self.__resolve_section_evidence(item, use_index=use_index)
			sec_rem = self.__filter_section_losses(item['losses'], ev)
			for k, vals in sec_rem.items():
				rem[k].extend((v for v in vals if v not in rem[k]))
			if 0 < item['shrink_b']:
				label = item['hd'] or '<preamble>'
				if not RuleSemanticRatchet.__shrink_covered(ev, item['shrink_b']):
					shrunk_fail.append(label)
				else:
					passed.append((label, item['shrink_b'], ev))
		if 2 <= len(passed):
			union_ev = {k: val for _, _, ev in passed for k, val in ev.items()}
			if not RuleSemanticRatchet.__shrink_covered(union_ev, sum((sb for _, sb, _ in passed))):
				shrunk_fail.extend((lbl for lbl, _, _ in passed))
		return (rem, sorted(set(shrunk_fail)))
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.check_shared_rule_semantic_ratchet()`
	# @used-by :meth:`RuleSemanticRatchet.evaluate_staged()`
	# @used-by tests/41–60/50.py::T50::t1
	# @used-by tests/41–60/50.py::T50::t10
	# @used-by tests/41–60/50.py::T50::t12
	# @used-by tests/41–60/50.py::T50::t13
	# @used-by tests/41–60/50.py::T50::t14
	# @used-by tests/41–60/50.py::T50::t15
	# @used-by tests/41–60/50.py::T50::t16
	# @used-by tests/41–60/50.py::T50::t17
	# @used-by tests/41–60/50.py::T50::t18
	# @used-by tests/41–60/50.py::T50::t2
	# @used-by tests/41–60/50.py::T50::t3
	# @used-by tests/41–60/50.py::T50::t9
	# @used-by tests/41–60/60.py::T60::t1
	# @used-by tests/41–60/60.py::T60::t4
	def evaluate(self, *, use_index: bool=False) -> dict[str, Any]:
		# 2026-12-27
		# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
		# https://github.com/dmitry-ai/harness/issues/1095
		plan = self.__plan_section_checks()
		if not plan:
			r: dict[str, Any] = {'classification': 'PRESERVED', 'message': None, 'missing': [], 'shrunk_sections': [], 'valid': True}
		else:
			self.__prewarm_targets(plan, use_index=use_index)
			rem, unmigrated_shrunk = self.__verify_plan(plan, use_index=use_index)
			flat = [item for vals in rem.values() for item in vals]
			if (not flat) and (not unmigrated_shrunk):
				r = {'classification': 'RULE_EXTRACT', 'message': None, 'missing': [], 'shrunk_sections': [], 'valid': True}
			else:
				r = {'classification': 'BLOCKED', 'message': self.__format_denial(rem, unmigrated_shrunk), 'missing': flat, 'shrunk_sections': unmigrated_shrunk, 'valid': False}
		return r
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.__build_deleted_item()`
	# @used-by :meth:`RuleSemanticRatchet.__extract_target_texts()`
	# @used-by :meth:`RuleSemanticRatchet.__pack_evidence()`
	@staticmethod
	def __added_lines_text(old_text: str | None, new_text: str) -> str:
		old_lines, new_lines = ((old_text or '').splitlines(), new_text.splitlines())
		added = [new_lines[i] for tag, _, _, j1, j2 in difflib.SequenceMatcher(None, old_lines, new_lines).get_opcodes() if tag in ('insert', 'replace') for i in range(j1, j2)]
		return '\n'.join(added)
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleSemanticRatchet.__filter_section_losses()`
	@staticmethod
	def __anchor_migrated(kind: str, tok: str, add_anc: dict[str, set[str]], added_text: str) -> bool:
		if tok in add_anc[kind]:
			r = True
		elif kind in ('backticks', 'headings'):
			r = E.anchor_matches_prose(added_text, tok)
		else:
			r = False
		return r
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleSemanticRatchet.__plan_section_checks()`
	@staticmethod
	def __build_section_item(hd: str, secs: tuple[dict[str, str], dict[str, str]], anc_ctx: tuple[dict[str, set[str]], dict[str, set[str]], dict[str, dict[str, set[str]]]]) -> dict[str, Any] | None:
		old_s, new_s = secs
		obody, nbody = (old_s[hd], new_s[hd])
		old_a, new_a, add_in = anc_ctx
		losses = {k: sorted((x for x in old_a[k] - new_a[k] if not any((x in add_in[oh][k] for oh in add_in if oh != hd)))) for k in E.ANCHOR_KINDS}
		losses['headings'] = []
		olen, nlen = (len(obody.encode('utf-8')), len(nbody.encode('utf-8')))
		shrink_b = olen - nlen if RuleSemanticRatchet.MIN_SHRINK_SECTION_BYTES <= olen and nlen < int(olen * RuleSemanticRatchet.SHRINK_RATIO_LIMIT) else 0
		if 0 < shrink_b and RuleSemanticRatchet.__intra_shrink_transferred(hd, old_s, new_s, shrink_b):
			shrink_b = 0
		return {'hd': hd, 'losses': losses, 'nbody': nbody, 'obody': obody, 'shrink_b': shrink_b, 'source': nbody} if any(losses.values()) or 0 < shrink_b else None
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleSemanticRatchet.__target_evidence_entry()`
	@staticmethod
	def __extract_target_texts(cur: str, head: str | None, frag: str, hd: str) -> tuple[str, str, str] | None:
		if frag:
			c_sec = E.extract_target_section(cur, frag, hd)
			h_sec = E.extract_target_section(head, frag, hd) if None is not head else ''
			r: tuple[str, str, str] | None = (RuleSemanticRatchet.__added_lines_text(h_sec, c_sec), c_sec, frag) if c_sec else None
		else:
			c_sec = E.extract_target_section(cur, '', hd) if hd else ''
			r = (RuleSemanticRatchet.__added_lines_text(head, cur), c_sec, E.slugify_heading(hd) if hd else '')
		return r
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleSemanticRatchet.__build_deleted_item()`
	# @used-by :meth:`RuleSemanticRatchet.__build_section_item()`
	@staticmethod
	def __intra_shrink_transferred(hd: str, old_s: dict[str, str], new_s: dict[str, str], shrink_b: int) -> bool:
		other_growth = sum((max(0, len(new_s[oh].encode('utf-8')) - len(old_s.get(oh, '').encode('utf-8'))) for oh in new_s if oh != hd))
		if other_growth < shrink_b // 2:
			r = False
		else:
			old_other = '\n'.join((old_s.get(oh, '') for oh in new_s if oh != hd))
			new_other = '\n'.join((new_s[oh] for oh in new_s if oh != hd))
			r = E.is_intra_transfer_overlap(old_s[hd], new_s.get(hd, ''), old_other, new_other)
		return r
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.__resolve_migration_dest()`
	@staticmethod
	def __is_allowed_migration_rel(rel: str) -> bool:
		parts = rel.replace('\\', '/').split('/')
		head = parts[0] if parts else ''
		if 'references' == head or ('rules' == head and parts[-1].endswith('.md')) or ('skills' == head and 'SKILL.md' == parts[-1]):
			r = True
		elif 4 <= len(parts) and 'apps' == head:
			r = ('rules' == parts[2] and parts[-1].endswith('.md')) or ('references' == parts[2] and parts[-1].endswith('.md')) or ('skills' == parts[2] and 'SKILL.md' == parts[-1])
		else:
			r = False
		return r
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleSemanticRatchet.__target_evidence_entry()`
	@staticmethod
	def __is_canonical_ref_rel(rel: str) -> bool:
		parts = rel.replace('\\', '/').split('/')
		head = parts[0] if parts else ''
		return 'references' == head or ('skills' == head and 'SKILL.md' == parts[-1]) or (4 <= len(parts) and 'apps' == head and parts[2] in ('references', 'skills'))
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleSemanticRatchet.__target_evidence_entry()`
	@staticmethod
	def __pack_evidence(path: Path, loc: tuple[str, str, str], texts: tuple[str, str, bool]) -> tuple[str, tuple[Path, str, int, int, bool]] | None:
		rel, frag, sec_key = loc
		diff_txt, sec_txt, canon_ok = texts
		fb = len(diff_txt.encode('utf-8')) if diff_txt.strip() else 0
		if canon_ok:
			extra = RuleSemanticRatchet.__added_lines_text(sec_txt, diff_txt) if (not frag) and 0 < fb else ''
			merged = f'{sec_txt}\n{extra}' if extra else sec_txt
			key = f'{rel}#{sec_key}' if sec_key else rel
			r: tuple[str, tuple[Path, str, int, int, bool]] | None = (key, (path, merged, fb, len(sec_txt.encode('utf-8')), bool(frag)))
		elif 0 < fb:
			r = (f'{rel}#{sec_key}' if frag else rel, (path, diff_txt, fb, 0, bool(frag)))
		else:
			r = None
		return r
	# 2026-12-27
	# "Enforce section-scoped semantic preservation in RuleSemanticRatchet":
	# https://github.com/dmitry-ai/harness/issues/1095
	# @used-by :meth:`RuleSemanticRatchet.__verify_plan()`
	@staticmethod
	def __shrink_covered(ev: dict[str, tuple[Path, str, int, int, bool]], shrink_b: int) -> bool:
		by_rel: dict[str, list[tuple[int, int, bool]]] = {}
		for k, (_, _, fb, cb, is_f) in ev.items():
			by_rel.setdefault(k.split('#', 1)[0], []).append((fb, cb, is_f))
		raw, credit = (0, 0)
		for rows in by_rel.values():
			wide_fb = max((fb for fb, _, is_f in rows if not is_f), default=0)
			if 0 < wide_fb:
				file_fb = max(wide_fb, sum((fb for fb, _, is_f in rows if is_f)))
				c_sum = sum((cb for _, cb, _ in rows))
				raw += max(c_sum, file_fb)
				credit += max(c_sum, file_fb * 2)
			else:
				raw += sum((max(cb, fb) for fb, cb, _ in rows))
				credit += sum((max(cb, fb * 2) for fb, cb, _ in rows))
		return RuleSemanticRatchet.MIN_MIGRATED_BYTES <= raw and shrink_b <= credit
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :func:`agent_tools.gates.rules_semantic_ratchet.check()`
	# @used-by tests/41–60/50.py::T50::t10
	@staticmethod
	def check_pre_tool(name: str, args: dict, payload: dict | None=None) -> str | None:
		from Df.Harness.Gate.RulesAuditor import RulesAuditor
		return RulesAuditor.check_shared_rule_semantic_ratchet(name, args, payload=payload)
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.verify_staged_semantic_ratchet()`
	@classmethod
	def evaluate_staged(cls, repo: Path, candidates: dict[Path, str], *, use_index: bool=True) -> list[str]:
		from Df.Harness.Tdd.Enforcement import Enforcement
		errs: list[str] = []
		rels = [fp.relative_to(repo).as_posix() for fp in sorted(candidates) if fp.is_relative_to(repo)]
		if rels and (repo / '.git').exists():
			Enforcement.prewarm_staged(repo, rels, use_index=False)
		for fp, cand_text in sorted(candidates.items()):
			if fp.is_relative_to(repo):
				base = Enforcement.git_head_text(repo, fp.relative_to(repo).as_posix())
				if None is not base:
					res = cls(fp, base, cand_text, repo_root=repo).evaluate(use_index=use_index)
					if res['message'] and (not res['valid']):
						errs.append(res['message'])
		return errs
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by tests/41–60/50.py::T50::t1
	# @used-by tests/41–60/50.py::T50::t14
	# @used-by tests/41–60/50.py::T50::t18
	@staticmethod
	def extract_anchors(text: str) -> dict[str, set[str]]:
		return E.extract_anchors(text)