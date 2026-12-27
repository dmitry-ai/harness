# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
import difflib
import re
# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
class RuleSemanticRatchet:
	MIN_MIGRATED_BYTES = 32
	MIN_SHRINK_SECTION_BYTES = 100
	SHRINK_RATIO_LIMIT = 0.90
	__BACKTICK_RE = re.compile(r'`([^`\n]+)`')
	__FRONTMATTER_RE = re.compile(r'^---\r?\n.*?\r?\n---\r?\n?', re.S)
	__HEADING_RE = re.compile(r'^##\s+(.+?)\s*$', re.M)
	__MD_LINK_RE = re.compile(r'\[[^\]]+\]\(\s*<?([^)>\s]+)>?\s*\)')
	__THRESHOLD_RE = re.compile(r'(?:<=|>=|<|>)\s*\d[\d,._]*(?:%|(?:ms|s|kb|mb|b)\b)?', re.I)
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.check_shared_rule_semantic_ratchet()`
	# @used-by :meth:`RuleSemanticRatchet.evaluate_staged()`
	# @used-by tests/41–60/50.py::T50::t1
	# @used-by tests/41–60/50.py::T50::t10
	# @used-by tests/41–60/50.py::T50::t12
	# @used-by tests/41–60/50.py::T50::t13
	# @used-by tests/41–60/50.py::T50::t2
	# @used-by tests/41–60/50.py::T50::t3
	# @used-by tests/41–60/50.py::T50::t9
	# @used-by tests/41–60/60.py::T60::t1
	def __init__(self, target_path: Path, baseline_text: str, candidate_text: str, *, repo_root: Path | None=None) -> None:
		self.__target = Path(target_path)
		self.__baseline = str(baseline_text or '')
		self.__candidate = str(candidate_text or '')
		self.__repo_root = Path(repo_root).resolve() if None is not repo_root else None
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.__collect_migration_diffs()`
	@staticmethod
	def __added_lines_text(old_text: str | None, new_text: str) -> str:
		old_lines, new_lines = ((old_text or '').splitlines(), new_text.splitlines())
		added = [new_lines[i] for tag, _, _, j1, j2 in difflib.SequenceMatcher(None, old_lines, new_lines).get_opcodes() if tag in ('insert', 'replace') for i in range(j1, j2)]
		return '\n'.join(added)
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.evaluate()`
	def __collect_migration_diffs(self, *, use_index: bool) -> dict[str, tuple[Path, str]]:
		out: dict[str, tuple[Path, str]] = {}
		if None is not self.__repo_root:
			targets = self.__linked_targets_in(RuleSemanticRatchet.__strip_fences_and_fm(self.__candidate))
			if targets and (self.__repo_root / '.git').exists():
				from Df.Harness.Tdd.Enforcement import Enforcement
				Enforcement.prewarm_staged(self.__repo_root, [rel for _, rel in targets], use_index=use_index)
			for dest in targets:
				cur = self.__read_target_current(dest, use_index=use_index)
				if None is not cur:
					diff_txt = RuleSemanticRatchet.__added_lines_text(self.__read_target_head(dest), cur)
					if diff_txt.strip():
						out[dest[1]] = (dest[0], diff_txt)
		return out
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.evaluate()`
	def __filter_unmigrated(self, losses: dict[str, list[str]], target_diffs: dict[str, tuple[Path, str]]) -> dict[str, list[str]]:
		if not target_diffs:
			r = losses
		else:
			added_text = '\n'.join((txt for _, txt in target_diffs.values()))
			add_anc = RuleSemanticRatchet.extract_anchors(added_text)
			added_links = self.__normalized_added_links(target_diffs)
			r = {
				'backticks': [t for t in losses['backticks'] if t not in add_anc['backticks'] and (not RuleSemanticRatchet.__has_token(added_text, t))],
				'headings': [h for h in losses['headings'] if h not in add_anc['headings'] and (not RuleSemanticRatchet.__has_token(added_text, h))],
				'links': [lk for lk in losses['links'] if not self.__link_migrated(lk, added_links, added_text)],
				'thresholds': [th for th in losses['thresholds'] if th not in add_anc['thresholds']],
			}
		return r
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.evaluate()`
	def __format_denial(self, missing: dict[str, list[str]], shrunk: list[str]) -> str:
		parts: list[str] = []
		for label, key in (('headings', 'headings'), ('backticks', 'backticks'), ('thresholds', 'thresholds'), ('links', 'links')):
			if missing[key]:
				parts.append(f"{label}={', '.join(missing[key][:8])}")
		if shrunk:
			parts.append(f"shrunk_sections(>10%)={', '.join(shrunk[:6])}")
		detail = '; '.join(parts)
		return f'RULES-SEMANTIC-RATCHET: Edit to {self.__target.name} drops normative content without verified RULE_EXTRACT migration ({detail}); migrate removed anchors into added lines of a non-blind linked references/ or skills/ target, or obtain a SCOPE-1 grant on gate.rules_semantic_ratchet.'
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.__filter_unmigrated()`
	# @used-by :meth:`RuleSemanticRatchet.__link_migrated()`
	@staticmethod
	def __has_token(text: str, token: str) -> bool:
		return bool(re.search(rf'(?<![A-Za-z0-9_.-]){re.escape(token)}(?![A-Za-z0-9_.-])', text))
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
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.__filter_unmigrated()`
	def __link_migrated(self, raw_link: str, added_links: set[str], added_text: str) -> bool:
		norm, frag = self.__normalize_link_rel(raw_link, self.__target)
		key = f'{norm}#{frag}' if raw_link.strip().strip('<>').startswith('#') and frag else norm
		return key in added_links or RuleSemanticRatchet.__has_token(added_text, key)
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.__collect_migration_diffs()`
	# @used-by :meth:`RuleSemanticRatchet.__unmigrated_shrunk()`
	def __linked_targets_in(self, text: str) -> list[tuple[Path, str]]:
		from Df.Harness.Gate.RulesAuditChecker import RulesAuditChecker
		out: list[tuple[Path, str]] = []
		seen: set[str] = set()
		self_res = self.__target.resolve()
		for line in text.splitlines():
			if RulesAuditChecker.is_blind_reference_line(line):
				continue
			for raw in RuleSemanticRatchet.__MD_LINK_RE.findall(line):
				pair = self.__resolve_migration_dest(raw, self_res)
				if None is not pair and pair[1] not in seen:
					seen.add(pair[1])
					out.append(pair)
		return out
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.__unmigrated_shrunk()`
	@staticmethod
	def __migrated_bytes(rels: set[str], target_diffs: dict[str, tuple[Path, str]]) -> int:
		return sum((len(target_diffs[rel][1].encode('utf-8')) for rel in rels if rel in target_diffs))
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
	# @used-by :meth:`RuleSemanticRatchet.__filter_unmigrated()`
	def __normalized_added_links(self, target_diffs: dict[str, tuple[Path, str]]) -> set[str]:
		out: set[str] = set()
		for dest_path, txt in target_diffs.values():
			for raw in RuleSemanticRatchet.__MD_LINK_RE.findall(txt):
				base, frag = self.__normalize_link_rel(raw, dest_path)
				if base:
					out.add(base)
					if frag:
						out.add(f'{base}#{frag}')
		return out
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.__normalize_link_rel()`
	def __rel_or_fallback(self, cand: Path, fallback: str) -> str:
		return cand.relative_to(self.__repo_root).as_posix() if None is not self.__repo_root and cand.is_relative_to(self.__repo_root) else fallback
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.__collect_migration_diffs()`
	def __read_target_current(self, dest: tuple[Path, str], *, use_index: bool) -> str | None:
		path, rel = dest
		if use_index and None is not self.__repo_root and (self.__repo_root / '.git').exists():
			from Df.Harness.Tdd.Enforcement import Enforcement
			r = Enforcement.git_index_text(self.__repo_root, rel)
		else:
			r = path.read_text(encoding='utf-8-sig', errors='replace') if path.is_file() else None
		return r
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.__collect_migration_diffs()`
	def __read_target_head(self, dest: tuple[Path, str]) -> str | None:
		r: str | None = None
		if None is not self.__repo_root and (self.__repo_root / '.git').exists():
			from Df.Harness.Tdd.Enforcement import Enforcement
			r = Enforcement.git_head_text(self.__repo_root, dest[1])
		return r
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.__linked_targets_in()`
	def __resolve_migration_dest(self, raw: str, self_res: Path) -> tuple[Path, str] | None:
		r: tuple[Path, str] | None = None
		dest_str = raw.strip().strip('<>').split('#', 1)[0].strip()
		if dest_str and None is not self.__repo_root and (not re.match(r'^[a-z]+://', dest_str, re.I)):
			cand = (self.__target.resolve().parent / dest_str).resolve()
			if cand != self_res and cand.is_relative_to(self.__repo_root):
				rel = cand.relative_to(self.__repo_root).as_posix()
				if RuleSemanticRatchet.__is_allowed_migration_rel(rel):
					r = (cand, rel)
		return r
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.__shrunk_sections()`
	@staticmethod
	def __sections(text: str) -> dict[str, str]:
		clean = RuleSemanticRatchet.__strip_fences_and_fm(text)
		matches = list(RuleSemanticRatchet.__HEADING_RE.finditer(clean))
		out: dict[str, str] = {}
		for idx, m in enumerate(matches):
			end = matches[idx + 1].start() if idx + 1 < len(matches) else len(clean)
			out[m.group(1).strip()] = clean[m.end():end].strip()
		return out
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.evaluate()`
	@staticmethod
	def __shrunk_sections(old_text: str, new_text: str) -> list[tuple[str, int, str]]:
		old_s, new_s = (RuleSemanticRatchet.__sections(old_text), RuleSemanticRatchet.__sections(new_text))
		shrunk: list[tuple[str, int, str]] = []
		for hd, obody in sorted(old_s.items()):
			if hd in new_s:
				olen, nlen = (len(obody.encode('utf-8')), len(new_s[hd].encode('utf-8')))
				if RuleSemanticRatchet.MIN_SHRINK_SECTION_BYTES <= olen and nlen < int(olen * RuleSemanticRatchet.SHRINK_RATIO_LIMIT):
					shrunk.append((hd, olen - nlen, new_s[hd]))
		return shrunk
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.__collect_migration_diffs()`
	# @used-by :meth:`RuleSemanticRatchet.__sections()`
	# @used-by :meth:`RuleSemanticRatchet.extract_anchors()`
	@staticmethod
	def __strip_fences_and_fm(text: str) -> str:
		from Df.Harness.Gate.RulesAuditChecker import RulesAuditChecker
		no_fm = RuleSemanticRatchet.__FRONTMATTER_RE.sub('', text or '', count=1)
		return RulesAuditChecker.FENCE_RE.sub('', no_fm)
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`RuleSemanticRatchet.evaluate()`
	def __unmigrated_shrunk(self, shrunk: list[tuple[str, int, str]], target_diffs: dict[str, tuple[Path, str]]) -> list[str]:
		out: list[str] = []
		passed: list[tuple[str, int, set[str]]] = []
		for hd, shrink_bytes, new_body in shrunk:
			sec_rels = {rel for _, rel in self.__linked_targets_in(new_body)}
			if RuleSemanticRatchet.__migrated_bytes(sec_rels, target_diffs) < max(RuleSemanticRatchet.MIN_MIGRATED_BYTES, shrink_bytes // 2):
				out.append(hd)
			else:
				passed.append((hd, shrink_bytes, sec_rels))
		if 2 <= len(passed):
			union_rels = set().union(*(rels for _, _, rels in passed))
			total_shrink = sum((sb for _, sb, _ in passed))
			if RuleSemanticRatchet.__migrated_bytes(union_rels, target_diffs) < max(RuleSemanticRatchet.MIN_MIGRATED_BYTES, total_shrink // 2):
				out.extend((hd for hd, _, _ in passed))
		return sorted(set(out))
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :func:`agent_tools.gates.rules_semantic_ratchet.check()`
	# @used-by tests/41–60/50.py::T50::t10
	@staticmethod
	def check_pre_tool(name: str, args: dict, payload: dict | None=None) -> str | None:
		from Df.Harness.Gate.RulesAuditor import RulesAuditor
		return RulesAuditor.check_shared_rule_semantic_ratchet(name, args, payload=payload)
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.check_shared_rule_semantic_ratchet()`
	# @used-by :meth:`RuleSemanticRatchet.evaluate_staged()`
	# @used-by tests/41–60/50.py::T50::t1
	# @used-by tests/41–60/50.py::T50::t10
	# @used-by tests/41–60/50.py::T50::t12
	# @used-by tests/41–60/50.py::T50::t13
	# @used-by tests/41–60/50.py::T50::t2
	# @used-by tests/41–60/50.py::T50::t3
	# @used-by tests/41–60/50.py::T50::t9
	# @used-by tests/41–60/60.py::T60::t1
	def evaluate(self, *, use_index: bool=False) -> dict[str, Any]:
		old_a, new_a = (RuleSemanticRatchet.extract_anchors(self.__baseline), RuleSemanticRatchet.extract_anchors(self.__candidate))
		losses = {k: sorted(old_a[k] - new_a[k]) for k in ('backticks', 'headings', 'links', 'thresholds')}
		shrunk = RuleSemanticRatchet.__shrunk_sections(self.__baseline, self.__candidate)
		if (not any(losses.values())) and (not shrunk):
			r: dict[str, Any] = {'classification': 'PRESERVED', 'message': None, 'missing': [], 'shrunk_sections': [], 'valid': True}
		else:
			diffs = self.__collect_migration_diffs(use_index=use_index)
			rem = self.__filter_unmigrated(losses, diffs)
			unmigrated_shrunk = self.__unmigrated_shrunk(shrunk, diffs)
			flat = [item for vals in rem.values() for item in vals]
			if (not flat) and (not unmigrated_shrunk):
				r = {'classification': 'RULE_EXTRACT', 'message': None, 'missing': [], 'shrunk_sections': [], 'valid': True}
			else:
				r = {'classification': 'BLOCKED', 'message': self.__format_denial(rem, unmigrated_shrunk), 'missing': flat, 'shrunk_sections': unmigrated_shrunk, 'valid': False}
		return r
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
	# @used-by :meth:`RuleSemanticRatchet.__filter_unmigrated()`
	# @used-by :meth:`RuleSemanticRatchet.evaluate()`
	# @used-by tests/41–60/50.py::T50::t1
	@staticmethod
	def extract_anchors(text: str) -> dict[str, set[str]]:
		clean = RuleSemanticRatchet.__strip_fences_and_fm(text)
		headings = {m.group(1).strip() for m in RuleSemanticRatchet.__HEADING_RE.finditer(clean)}
		backticks = {tok.strip() for tok in RuleSemanticRatchet.__BACKTICK_RE.findall(clean) if 2 <= len(tok.strip())}
		thresholds = {re.sub(r'\s+', ' ', m.group(0).strip()) for m in RuleSemanticRatchet.__THRESHOLD_RE.finditer(clean)}
		links = {d for raw in RuleSemanticRatchet.__MD_LINK_RE.findall(clean) if (d := raw.strip().strip('<>').split('#', 1)[0].strip() or raw.strip().strip('<>'))}
		return {'backticks': backticks, 'headings': headings, 'links': links, 'thresholds': thresholds}