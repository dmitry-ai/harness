# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Admit unreported same-conversation issues in ProblemIssueSpecification": https://github.com/dmitry-ai/harness/issues/523
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
# 2026-12-02 "Implement one-shot lite lease store and user-authorized CLI commands": https://github.com/dmitry-ai/harness/issues/524
from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES
import json
import re
import tempfile
# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.validate()`
class DeliveredIssueTracker:
	__ISSUE_URL_RE = re.compile(r'https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/issues/\d+', re.I)
	__JSON_FENCE_RE = re.compile(r'```json[ \t]*\r?\n([\s\S]*?)\r?\n```')
	# 2026-12-02 "Implement one-shot lite lease store and user-authorized CLI commands": https://github.com/dmitry-ai/harness/issues/524
	__SKIP_TURN_SUFFIXES = AUX_TURN_SUFFIXES
	# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.validate()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_all_seven_turn_state_scanners_ignore_lite_and_budget_sidecars()`
	def __init__(self, root: Path | None, conversation_id: str, *, current_turn_key: str='', current_turn_id: str='') -> None:
		self.__root = Path(root).resolve() if None is not root and str(root).strip() else None
		self.__cid_low = str(conversation_id or '').strip().lower()
		self.__cur_key_low = str(current_turn_key or '').strip().lower()
		self.__cur_tid_low = str(current_turn_id or '').strip().lower()
		self.__reported_urls: set[str] | None = None
	# @used-by :meth:`DeliveredIssueTracker.__candidate_turns_dirs()`
	def __append_registry_turns_dir(self, cands: list[Path]) -> None:
		in_temp = self.__is_temp_path(self.__root)
		try:
			from agent_tools.path_registry import project_paths
			td = project_paths(self.__root, exact_root=True).turns_dir.resolve()
			if (not in_temp) or self.__is_temp_path(td):
				cands.append(td)
		except (OSError, ValueError):
			pass
	# @used-by :meth:`DeliveredIssueTracker.__collect_reported_urls()`
	def __candidate_turns_dirs(self) -> list[Path]:
		cands: list[Path] = []
		if None is not self.__root:
			self.__append_registry_turns_dir(cands)
			for sub in ('_/\ua616/data/turns', '\ua616/data/turns'):
				p = (self.__root / sub).resolve()
				if p not in cands:
					cands.append(p)
		return [d for d in cands if d.is_dir()]
	# @used-by :meth:`DeliveredIssueTracker.was_reported()`
	def __collect_reported_urls(self) -> set[str]:
		urls: set[str] = set()
		if self.__cid_low and None is not self.__root:
			for tdir in self.__candidate_turns_dirs():
				for sf in sorted(tdir.glob('*.json')):
					if not sf.name.endswith(self.__SKIP_TURN_SUFFIXES):
						self.__scan_turn_file(sf, urls)
		return urls
	# @used-by :meth:`DeliveredIssueTracker.__scan_turn_slot()`
	@classmethod
	def __extract_response_body_urls(cls, path: Path, urls: set[str]) -> None:
		try:
			raw = path.read_text(encoding='utf-8', errors='replace')
		except OSError:
			raw = ''
		if raw:
			hdr, body = HeaderRenderer.extract_leading(raw)
			is_jhdr = isinstance(hdr, dict) and ('Journal' in hdr) and ('Issue' not in hdr)
			for found in cls.__ISSUE_URL_RE.findall(body if is_jhdr else raw):
				urls.add(found.strip().rstrip('/').lower())
	# @used-by :meth:`DeliveredIssueTracker.__scan_turn_slot()`
	@classmethod
	def __extract_slot_meta_urls(cls, slot_obj: dict[str, Any], urls: set[str]) -> None:
		meta = {k: v for k, v in slot_obj.items() if 'exec5_check' != k}
		for found in cls.__ISSUE_URL_RE.findall(json.dumps(meta, ensure_ascii=False)):
			urls.add(found.strip().rstrip('/').lower())
	# @used-by :meth:`DeliveredIssueTracker.__scan_turn_file()`
	def __is_prior_delivered_turn(self, data: Any, file_stem: str) -> bool:
		r = False
		if isinstance(data, dict) and 'delivered' == str(data.get('status') or '').strip().lower():
			cid = str(data.get('conversation_id') or '').strip().lower()
			t_key = str(data.get('key') or file_stem).strip().lower()
			t_id = str(data.get('native_turn_id') or '').strip().lower()
			same_cur = (t_key == self.__cur_key_low) if self.__cur_key_low else bool(self.__cur_tid_low and t_id == self.__cur_tid_low)
			r = cid == self.__cid_low and (not same_cur)
		return r
	# @used-by :meth:`DeliveredIssueTracker.__append_registry_turns_dir()`
	@staticmethod
	def __is_temp_path(path: Path | None) -> bool:
		r = False
		if None is not path:
			try:
				r = path.resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
			except (OSError, ValueError):
				r = False
		return r
	# @used-by :meth:`DeliveredIssueTracker.__scan_turn_slot()`
	def __resolve_response_file(self, raw_rf: Any) -> Path | None:
		r: Path | None = None
		txt = str(raw_rf or '').strip()
		if txt:
			p = Path(txt)
			cand = p if p.is_absolute() else (self.__root / p if None is not self.__root else p)
			if cand.is_file():
				r = cand.resolve()
			elif '.md' == cand.suffix.lower() and cand.stem.isdigit():
				st = int(cand.stem)
				lo = ((st - 1) // 20) * 20 + 1
				migrated = cand.parent / f'{lo}\u2013{lo + 19}' / cand.name
				if migrated.is_file():
					r = migrated.resolve()
		return r
	# @used-by :meth:`DeliveredIssueTracker.__collect_reported_urls()`
	def __scan_turn_file(self, sf: Path, urls: set[str]) -> None:
		try:
			data = json.loads(sf.read_text(encoding='utf-8'))
		except (OSError, ValueError):
			data = None
		if self.__is_prior_delivered_turn(data, sf.stem):
			seen_files: set[Path] = set()
			for slot in ('delivery', 'journal_record', 'prepared'):
				self.__scan_turn_slot(slot, data.get(slot), seen_files, urls)
	# @used-by :meth:`DeliveredIssueTracker.__scan_turn_file()`
	def __scan_turn_slot(self, slot: str, obj: Any, seen_files: set[Path], urls: set[str]) -> None:
		if isinstance(obj, dict):
			if slot in ('delivery', 'journal_record'):
				self.__extract_slot_meta_urls(obj, urls)
			rf = self.__resolve_response_file(obj.get('response_file'))
			if None is not rf and rf not in seen_files:
				seen_files.add(rf)
				self.__extract_response_body_urls(rf, urls)
	# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.__check_cross_turn_provenance()`
	def is_same_turn(self, iss_obj: dict[str, Any] | None) -> bool:
		t_key, t_id = self.issue_turn_identity(iss_obj)
		same_key = bool(t_key and self.__cur_key_low and t_key.lower() == self.__cur_key_low)
		same_tid = bool(t_id and self.__cur_tid_low and t_id.lower() == self.__cur_tid_low)
		return same_key or same_tid
	# @used-by :meth:`DeliveredIssueTracker.is_same_turn()`
	@classmethod
	def issue_turn_identity(cls, iss_obj: dict[str, Any] | None) -> tuple[str, str]:
		t_key, t_id = ('', '')
		if isinstance(iss_obj, dict):
			m = cls.__JSON_FENCE_RE.search(str(iss_obj.get('body') or ''))
			if None is not m:
				try:
					parsed = json.loads(m.group(1))
				except ValueError:
					parsed = None
				trace = parsed.get('Trace') if isinstance(parsed, dict) else None
				turn_m = trace.get('Turn') if isinstance(trace, dict) else None
				if isinstance(turn_m, dict):
					t_key = str(turn_m.get('Key') or '').strip()
					t_id = str(turn_m.get('ID') or '').strip()
		return (t_key, t_id)
	# @used-by :meth:`Df.Harness.Grounding.ProblemIssueSpecification.ProblemIssueSpecification.__check_cross_turn_provenance()`
	# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_all_seven_turn_state_scanners_ignore_lite_and_budget_sidecars()`
	def was_reported(self, norm_url: str) -> bool:
		if None is self.__reported_urls:
			self.__reported_urls = self.__collect_reported_urls()
		return str(norm_url or '').strip().rstrip('/').lower() in self.__reported_urls
