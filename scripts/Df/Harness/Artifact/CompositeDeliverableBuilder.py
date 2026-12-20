# 2026-12-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-20 "Implement composite deliverable envelope codec and journal artifact header metadata": https://github.com/dmitry-ai/harness/issues/788
from __future__ import annotations
from collections.abc import Sequence
from typing import Any
from urllib.parse import unquote, urldefrag
from Df.Core.Codec.FileUriCodec import FileUriCodec
from Df.Harness.Artifact.TurnArtifactDescriptor import TurnArtifactDescriptor
from Df.Harness.Grounding.HeadingNumberingSpecification import HeadingNumberingSpecification
from Df.Harness.Grounding.HeadingTreeParser import HeadingTreeParser
from Df.Harness.Research.MarkdownHeadingParser import MarkdownHeadingParser
from Df.Harness.lib.artifact_envelope_ops import ARTIFACT_END_MARKER, dfh_encode_begin_marker, dfh_split_inline_code
from Df.Harness.lib.grounding_md import dfh_mask_fenced_lines
import hashlib
import re
_ATX_RE = re.compile(r'^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*$')
_BARE_FILE_RE = re.compile(r'(?<![(\[<`])(file:///[^\s<>)\]]+)')
_CLOSING_HASH_RE = re.compile(r'[ \t]+#+[ \t]*$')
_EXPLICIT_ID_RE = re.compile(r'\s*\{#([^\s}]+)\}\s*$')
_INTERNAL_ANCHOR_RE = re.compile(r'(\]\()(#[^)\s]+)(\))')
_MD_LINK_DEST_RE = re.compile(r'(\]\()(<[^>\r\n]+>|[^)\s]+)(\))')
_ROMAN_VALS = (('M', 1000), ('CM', 900), ('D', 500), ('CD', 400), ('C', 100), ('XC', 90), ('L', 50), ('XL', 40), ('X', 10), ('IX', 9), ('V', 5), ('IV', 4), ('I', 1))
_UNI_ROMAN_CHARS = {'C': '\u216d', 'D': '\u216e', 'I': '\u2160', 'L': '\u216c', 'M': '\u216f', 'V': '\u2164', 'X': '\u2169'}
class CompositeDeliverableBuilder:
	# @used-by :meth:`Df.Harness.Artifact.DeliverableEnvelopeCodec.DeliverableEnvelopeCodec.build()`
	def __init__(self, chat_body: str, artifacts: Sequence[TurnArtifactDescriptor], *, backfilled: bool=False) -> None:
		self.__chat_body = chat_body or ''
		self.__artifacts = [a for a in artifacts if not a.already_inline and (a.content or '').strip()]
		self.__backfilled = backfilled
	# @used-by :meth:`CompositeDeliverableBuilder.__build_one()`
	@classmethod
	def __allocate_root_title(cls, family: str, script: str | None, next_num: int, title: str) -> tuple[str, tuple[int, ...]]:
		if 'roman' == family:
			r: tuple[str, tuple[int, ...]] = (f'{cls.__encode_roman(next_num, script)}. {title}', ())
		else:
			r = (f'{next_num}. {title}', (next_num,))
		return r
	# @used-by :meth:`CompositeDeliverableBuilder.__shift_artifact_body()`
	@staticmethod
	def __base_heading_level(masked: list[tuple[int, str, bool]]) -> int:
		lvls = [len(m.group(1)) for _, raw, fenced in masked if (not fenced) and (None is not (m := _ATX_RE.match(raw)))]
		return min(lvls) if lvls else 1
	# @used-by :meth:`CompositeDeliverableBuilder.build()`
	def __build_one(self, art: TurnArtifactDescriptor, fam: str, script: str | None, slot_num: int, chat_tail: str, chat_out: str, used_slugs: set[str]) -> tuple[str, str, dict[str, Any]]:
		root_title, parent_nums = self.__allocate_root_title(fam, script, slot_num, art.title)
		root_slug = self.__compute_slug(root_title, used_slugs)
		shifted_body, slug_map = self.__shift_artifact_body(art.content, parent_nums, used_slugs)
		target_norm = self.__norm_match_path(art.source_path or art.source_uri)[0]
		next_chat, rewrites = self.__rewrite_chat_links(chat_out, target_norm, art.artifact_id, root_slug, slug_map)
		meta = {'anchor': f'#{root_slug}', 'artifact_id': art.artifact_id, 'backfilled': bool(self.__backfilled or art.backfilled), 'chat_tail': chat_tail, 'rewritten_uris': rewrites, 'sha256': art.sha256, 'source_uri': art.source_uri, 'title': art.title}
		return (next_chat, self.__render_block(meta, root_title, shifted_body), meta)
	# @used-by :meth:`CompositeDeliverableBuilder.__build_one()`
	# @used-by :meth:`CompositeDeliverableBuilder.__shift_heading_line()`
	@staticmethod
	def __compute_slug(raw_title: str, used_slugs: set[str]) -> str:
		parsed = MarkdownHeadingParser(f'# {raw_title}').parse()[0]
		sec = parsed[0]['section_anchors'] if parsed else []
		base = sec[-1] if sec else ''
		cand, num = (base, 0)
		while cand and cand in used_slugs:
			num += 1
			cand = f'{base}-{num}'
		if cand:
			used_slugs.add(cand)
		return cand
	# @used-by :meth:`CompositeDeliverableBuilder.build()`
	@staticmethod
	def __detect_topology(chat_body: str) -> tuple[str, str | None, int]:
		h1s = [n for n in HeadingTreeParser(chat_body).parse() if 1 == n.level]
		fam, script, max_num = ('arabic', None, 0)
		for node in h1s:
			tok = HeadingNumberingSpecification.parse_heading_token(node.title)
			if None is tok:
				continue
			if 'roman' == tok['family']:
				fam, script, max_num = ('roman', tok.get('script'), max(max_num, int(tok['roman_value'])))
			elif 'arabic' == tok['family'] and tok['nums']:
				max_num = max(max_num, int(tok['nums'][0]))
		return (fam, script, max_num + 1)
	# @used-by :meth:`CompositeDeliverableBuilder.__allocate_root_title()`
	@staticmethod
	def __encode_roman(num: int, script: str | None) -> str:
		rem, out = (max(1, num), [])
		for sym, val in _ROMAN_VALS:
			while rem >= val:
				out.append(sym)
				rem -= val
		ascii_rom = ''.join(out)
		if 'math_monospace' == script:
			r = ''.join((chr(0x1D670 + ord(c) - 65) for c in ascii_rom))
		elif 'unicode_roman' == script:
			r = ''.join((_UNI_ROMAN_CHARS.get(c, c) for c in ascii_rom))
		else:
			r = ascii_rom
		return r
	# @used-by :meth:`CompositeDeliverableBuilder.__shift_artifact_body()`
	@staticmethod
	def __extract_frontmatter(text: str) -> tuple[str, str]:
		fm_m = re.match(r'\A---[ \t]*\r?\n([^\r\n]+(?:\r?\n.*?)?)\r?\n(?:---|\.\.\.)[ \t]*(?:\r?\n|$)', text, re.DOTALL)
		r = ('', text)
		if None is not fm_m:
			fm_lines = fm_m.group(1).splitlines()
			valid_yaml = bool(fm_lines) and (not fm_lines[0].lstrip().startswith('#')) and all((re.match(r'^(?:[A-Za-z0-9_.-]+\s*:.*|[ \t]+(?:-|\S).*|-\s+.*|[ \t]*#.*|[ \t]*)$', ln) for ln in fm_lines)) and any((re.match(r'^[A-Za-z0-9_.-]+\s*:', ln) for ln in fm_lines))
			if valid_yaml:
				fenced_fm = f'```yaml\n{fm_m.group(1).rstrip(chr(13) + chr(10))}\n```\n\n'
				r = (fenced_fm, text[fm_m.end():])
		return r
	# @used-by :meth:`CompositeDeliverableBuilder.__shift_heading_line()`
	@staticmethod
	def __next_counter(counters: list[int], depth: int) -> list[int]:
		out = list(counters[:depth])
		while len(out) < depth:
			out.append(0)
		out[depth - 1] += 1
		return out
	# @used-by :meth:`CompositeDeliverableBuilder.__build_one()`
	# @used-by :meth:`CompositeDeliverableBuilder.__rewrite_single_match()`
	@staticmethod
	def __norm_match_path(raw_href: str) -> tuple[str, str]:
		clean = (raw_href or '').strip()
		if clean.startswith('<') and clean.endswith('>'):
			clean = clean[1:-1].strip()
		base, frag = urldefrag(clean)
		decoded = FileUriCodec.decode_file_uri(base) if 'file:' == base[:5].casefold() else unquote(base)
		return (decoded.replace('\\', '/').casefold(), unquote(frag))
	# @used-by :meth:`CompositeDeliverableBuilder.__build_one()`
	@staticmethod
	def __render_block(meta: dict[str, Any], root_title: str, shifted_body: str) -> str:
		body = f'# {root_title}\n\n{shifted_body.strip()}' if shifted_body.strip() else f'# {root_title}'
		return f'{dfh_encode_begin_marker(meta)}\n{body}\n{ARTIFACT_END_MARKER}'
	# @used-by :meth:`CompositeDeliverableBuilder.__build_one()`
	@classmethod
	def __rewrite_chat_links(cls, chat_body: str, target_norm: str, artifact_id: str, root_anchor: str, slug_map: dict[str, str]) -> tuple[str, list[dict[str, Any]]]:
		rewrites: list[dict[str, Any]] = []
		if not target_norm:
			r = (chat_body, rewrites)
		else:
			out, offset, raw_lines = ([], 0, chat_body.splitlines(keepends=True))
			masked = dfh_mask_fenced_lines(chat_body)
			for idx, raw_line in enumerate(raw_lines):
				fenced = masked[idx][2] if idx < len(masked) else False
				line_out = raw_line if fenced else cls.__rewrite_line_segments(raw_line, offset, target_norm, artifact_id, root_anchor, slug_map, rewrites)
				out.append(line_out)
				offset += len(line_out)
			r = (''.join(out), rewrites)
		return r
	# @used-by :meth:`CompositeDeliverableBuilder.__shift_artifact_body()`
	@staticmethod
	def __rewrite_internal_anchors(text: str, slug_map: dict[str, str]) -> str:
		changed = {k: v for k, v in slug_map.items() if k and v and k != v}
		if not changed:
			r = text
		else:
			# @used-by :meth:`CompositeDeliverableBuilder.__rewrite_internal_anchors()`
			def _sub(m: re.Match[str]) -> str:
				frag = unquote(m.group(2)[1:])
				return f'{m.group(1)}#{changed[frag]}{m.group(3)}' if frag in changed else m.group(0)
			out = [raw if fenced else ''.join((seg if is_code else _INTERNAL_ANCHOR_RE.sub(_sub, seg) for seg, is_code in dfh_split_inline_code(raw))) for _, raw, fenced in dfh_mask_fenced_lines(text)]
			r = '\n'.join(out)
		return r
	# @used-by :meth:`CompositeDeliverableBuilder.__rewrite_chat_links()`
	@classmethod
	def __rewrite_line_segments(cls, raw_line: str, line_offset: int, target_norm: str, artifact_id: str, root_anchor: str, slug_map: dict[str, str], rewrites: list[dict[str, Any]]) -> str:
		out, cur_off = ([], line_offset)
		for seg, is_code in dfh_split_inline_code(raw_line):
			rep = seg if is_code else cls.__rewrite_plain_segment(seg, cur_off, target_norm, artifact_id, root_anchor, slug_map, rewrites)
			out.append(rep)
			cur_off += len(rep)
		return ''.join(out)
	# @used-by :meth:`CompositeDeliverableBuilder.__rewrite_line_segments()`
	@classmethod
	def __rewrite_plain_segment(cls, seg: str, seg_offset: int, target_norm: str, artifact_id: str, root_anchor: str, slug_map: dict[str, str], rewrites: list[dict[str, Any]]) -> str:
		pat = re.compile(f'{_MD_LINK_DEST_RE.pattern}|{_BARE_FILE_RE.pattern}')
		out, pos, out_len = ([], 0, seg_offset)
		for m in pat.finditer(seg):
			prefix = seg[pos:m.start()]
			out.append(prefix)
			out_len += len(prefix)
			rep, rec = cls.__rewrite_single_match(m, out_len, target_norm, artifact_id, root_anchor, slug_map)
			out.append(rep)
			out_len += len(rep)
			if None is not rec:
				rewrites.append(rec)
			pos = m.end()
		out.append(seg[pos:])
		return ''.join(out)
	# @used-by :meth:`CompositeDeliverableBuilder.__rewrite_plain_segment()`
	@classmethod
	def __rewrite_single_match(cls, match: re.Match[str], start_off: int, target_norm: str, artifact_id: str, root_anchor: str, slug_map: dict[str, str]) -> tuple[str, dict[str, Any] | None]:
		is_md = None is not match.group(2)
		raw_dest = match.group(2) if is_md else match.group(4)
		path_norm, frag = cls.__norm_match_path(raw_dest)
		if path_norm != target_norm:
			r: tuple[str, dict[str, Any] | None] = (match.group(0), None)
		else:
			anchor = '#' + (slug_map.get(frag) or root_anchor) if frag else f'#{root_anchor}'
			src_uri = raw_dest[1:-1] if raw_dest.startswith('<') and raw_dest.endswith('>') else raw_dest
			if is_md:
				rep, src_raw, tgt_raw = (f'{match.group(1)}{anchor}{match.group(3)}', f'({raw_dest})', f'({anchor})')
				span = [start_off + 1, start_off + len(rep)]
			else:
				rep, src_raw, tgt_raw = (f'[{artifact_id}]({anchor})', raw_dest, f'[{artifact_id}]({anchor})')
				span = [start_off, start_off + len(rep)]
			r = (rep, {'anchor': anchor, 'source_raw': src_raw, 'source_uri': src_uri, 'span': span, 'target_raw': tgt_raw})
		return r
	# @used-by :meth:`CompositeDeliverableBuilder.__build_one()`
	@classmethod
	def __shift_artifact_body(cls, content: str, parent_nums: tuple[int, ...], used_slugs: set[str]) -> tuple[str, dict[str, str]]:
		fm, body = cls.__extract_frontmatter(content or '')
		old_by_line = {h['start_line'] + 1: h for h in MarkdownHeadingParser(body).parse()[0]}
		masked = dfh_mask_fenced_lines(body)
		base_lvl = cls.__base_heading_level(masked)
		slug_map, counters, prev_lvl, out = ({}, [], 1, [])
		for ln, raw, fenced in masked:
			m = None if fenced else _ATX_RE.match(raw)
			if None is m:
				out.append(raw)
			else:
				new_line, counters, prev_lvl = cls.__shift_heading_line(m, old_by_line.get(ln), base_lvl, prev_lvl, counters, parent_nums, used_slugs, slug_map)
				out.append(new_line)
		return (fm + cls.__rewrite_internal_anchors('\n'.join(out), slug_map), slug_map)
	# @used-by :meth:`CompositeDeliverableBuilder.__shift_artifact_body()`
	@classmethod
	def __shift_heading_line(cls, match: re.Match[str], old_info: dict[str, Any] | None, base_lvl: int, prev_lvl: int, counters: list[int], parent_nums: tuple[int, ...], used_slugs: set[str], slug_map: dict[str, str]) -> tuple[str, list[int], int]:
		raw_title = _CLOSING_HASH_RE.sub('', (match.group(2) or '').strip()).strip()
		m_id = _EXPLICIT_ID_RE.search(raw_title)
		exp_id, title_no_id = (m_id.group(1), raw_title[:m_id.start()].strip()) if None is not m_id else (None, raw_title)
		target_lvl = min(6, min(prev_lvl + 1, 2 + max(0, len(match.group(1)) - base_lvl)))
		next_counters = cls.__next_counter(counters, target_lvl - 1)
		_, rest = HeadingNumberingSpecification.strip_heading_prefix(title_no_id)
		num_id = '.'.join((str(n) for n in (*parent_nums, *next_counters)))
		new_title = (f'{num_id}. {rest}' if rest else f'{num_id}.') + (f' {{#{exp_id}}}' if exp_id else '')
		new_slug = cls.__compute_slug(new_title, used_slugs)
		for old_anc in (old_info.get('section_anchors') or ()) if isinstance(old_info, dict) else ():
			if old_anc and old_anc not in slug_map:
				slug_map[old_anc] = exp_id if old_anc == exp_id else new_slug
		return (f"{'#' * target_lvl} {new_title}", next_counters, target_lvl)
	# @used-by :meth:`Df.Harness.Artifact.DeliverableEnvelopeCodec.DeliverableEnvelopeCodec.build()`
	def build(self) -> dict[str, Any]:
		body_sha = hashlib.sha256(self.__chat_body.encode('utf-8')).hexdigest()
		if not self.__artifacts:
			r: dict[str, Any] = {'artifacts_meta': [], 'body_sha256': body_sha, 'composite_text': self.__chat_body, 'embedded_count': 0, 'raw_chat_body': self.__chat_body}
		else:
			fam, script, next_num = self.__detect_topology(self.__chat_body)
			used_slugs = set(MarkdownHeadingParser(self.__chat_body).parse()[1])
			stripped_chat = self.__chat_body.rstrip('\r\n')
			chat_tail = self.__chat_body[len(stripped_chat):]
			chat_out, blocks, metas = (self.__chat_body, [], [])
			for idx, art in enumerate(self.__artifacts):
				chat_out, blk, meta = self.__build_one(art, fam, script, next_num + idx, chat_tail, chat_out, used_slugs)
				blocks.append(blk)
				metas.append(meta)
			nl = '\r\n' if '\r\n' in self.__chat_body else '\n'
			comp = f'{chat_out.rstrip(chr(13) + chr(10))}{nl}{nl}' + f'{nl}{nl}'.join(blocks) + chat_tail
			r = {'artifacts_meta': metas, 'body_sha256': body_sha, 'composite_text': comp, 'embedded_count': len(metas), 'raw_chat_body': self.__chat_body}
		return r
