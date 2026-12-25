# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections import Counter
from pathlib import Path
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from Df.Harness.Tdd.SubstantiveTestChecker import SubstantiveTestChecker
from agent_tools.shell_audit import parse_issue_url
import difflib
import json
import re
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# @used-by :mod:`agent_tools.tdd.ratchet`
class RatchetGuard:
	RATCHET_OK_LINE_RE = re.compile(r'(?im)^\s*(?:[-*+]\s+)?(?:`|\*\*|__)?RATCHET-OK(?:\*\*|__|`)?\s*:\s*(.+?)\s*$')
	RATCHET_SLOP_RE = re.compile(r'(?i)^(?:updat(?:e|ed|ing)|fix(?:ed|ing)?|adjust(?:ed|ing)?|chang(?:e|ed|ing)|adapt(?:ed|ing)?|relax(?:ed|ing)?|align(?:ed|ing)?)\s+(?:the\s+|failing\s+|broken\s+|existing\s+)?tests?(?:\s+expectations?)?\s+(?:to\s+(?:pass|match|fit|align|reflect)|so\s+(?:it|ci|tests?)\s+(?:pass|turn)|for\s+(?:new|current)\s+(?:code|output|implementation))')
	SKIP_MARKER_RE = re.compile(r'(?:@unittest\.skip\w*\b|@pytest\.mark\.skip\w*\b|\bself\.skipTest\s*\(|\b(?:it|test|describe)\.skip\s*\(|\b(?:xit|xtest|xdescribe)\s*\(|\[(?:Ignore|Skip)\b|\[(?:Fact|Theory)\s*\([^\)]*\bSkip\s*=|#\[ignore\]|\bt\.Skip(?:f|Now)?\s*\(|\$this->markTestSkipped\s*\()')
	TEST_DEF_RE = re.compile(r'^\s*(?:(?:async\s+)?def\s+test_\w+\s*\(|(?:public|private|protected)?\s*(?:static\s+)?function\s+test\w*\s*\(|(?:it|test|describe)\s*\(|\[(?:Fact|Theory|Test|TestMethod)\b|@Test\b|func\s+Test\w*\s*\(|#\[test\]|(?:Describe|Context|It)\s+[\'"]|@test\s+[\'"])')
	# @used-by :func:`agent_tools.tdd.ratchet.ratchet_diff_violations()`
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.__eval_test_ratchet_and_fitting()`
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.__verify_staged_test_file()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd.DfHarnessS11Wave2bTddTests.test_tdd_enforcement_evaluator_events_and_guards()`
	def __init__(self, rel_path: str, old_text: str, new_text: str | None, *, approval: dict | None=None) -> None:
		self.__rel_path = rel_path
		self.__old_text = old_text
		self.__new_text = new_text
		self.__approval = approval
	# @used-by :func:`agent_tools.tdd.ratchet.ratchet_diff_violations()`
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.__eval_test_ratchet_and_fitting()`
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.__verify_staged_test_file()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd.DfHarnessS11Wave2bTddTests.test_tdd_enforcement_evaluator_events_and_guards()`
	def check(self) -> list[str]:
		approved = None is not self.__approval and RatchetGuard.validate_reason(str(self.__approval.get('reason') or ''))[0]
		if approved:
			r: list[str] = []
		elif None is self.__new_text:
			r = [f'TDD-RATCHET: Deleting existing test file {self.__rel_path} is prohibited without audited RATCHET-OK approval.']
		else:
			old_lines = self.__old_text.splitlines()
			new_lines = self.__new_text.splitlines()
			removed, added_counts = RatchetGuard.__diff_added_removed(old_lines, new_lines)
			r = RatchetGuard.__removed_line_violations(self.__rel_path, removed, added_counts)
			old_skip = sum((1 for ln in old_lines if RatchetGuard.SKIP_MARKER_RE.search(ln)))
			new_skip = sum((1 for ln in new_lines if RatchetGuard.SKIP_MARKER_RE.search(ln)))
			if new_skip > old_skip:
				r.append(f'TDD-RATCHET: Existing test file {self.__rel_path} adds skip/ignore marker(s) ({old_skip} -> {new_skip}) without audited RATCHET-OK approval.')
		return r
	# @used-by :meth:`RatchetGuard.check()`
	@staticmethod
	def __diff_added_removed(old_lines: list[str], new_lines: list[str]) -> tuple[list[str], Counter]:
		removed: list[str] = []
		added: list[str] = []
		for line in difflib.unified_diff(old_lines, new_lines, lineterm='', n=0):
			if line.startswith(('---', '+++', '@@')):
				continue
			if line.startswith('-'):
				removed.append(line[1:])
			elif line.startswith('+'):
				added.append(line[1:])
		return (removed, Counter((ln.strip() for ln in added if ln.strip())))
	# @used-by :meth:`RatchetGuard.find_approval()`
	@staticmethod
	def __find_issue_approval(file_path: str | Path, roots: list[Path], issue_urls: list[str] | tuple[str, ...]) -> dict | None:
		from agent_tools.issue_lifecycle import evidence_issue_files
		r = None
		base_root = roots[0]
		for raw_url in issue_urls or ():
			parsed = parse_issue_url(str(raw_url).strip())
			if None is not parsed:
				slug, num = parsed
				for ev_path in evidence_issue_files(base_root, slug, f'issue-{num}.json', candidate_repos=roots):
					hit = RatchetGuard.__match_issue_evidence_file(ev_path, raw_url, file_path)
					if None is not hit:
						r = hit
						break
			if None is not r:
				break
		return r
	# @used-by :meth:`RatchetGuard.find_approval()`
	@staticmethod
	def __find_receipt_approval(file_path: str | Path, receipts: list[dict]) -> dict | None:
		r = None
		for item in receipts:
			reason = str(item.get('reason') or '').strip()
			target = str(item.get('file') or item.get('target') or '').strip()
			ok, _ = RatchetGuard.validate_reason(reason)
			if ok and RatchetGuard.match_target(target, file_path):
				r = {'file': target, 'reason': reason, 'source': 'turn_receipt'}
				break
		return r
	# @used-by :meth:`RatchetGuard.__find_issue_approval()`
	@staticmethod
	def __match_issue_evidence_file(ev_path: Path, raw_url: str, file_path: str | Path) -> dict | None:
		r = None
		try:
			data = json.loads(ev_path.read_text(encoding='utf-8'))
			iss = data.get('issue') if isinstance(data, dict) and isinstance(data.get('issue'), dict) else data
			body = str((iss or {}).get('body') or '')
		except (OSError, ValueError):
			body = ''
		for target_spec, reason in RatchetGuard.parse_ratchet_ok_lines(body):
			ok, _ = RatchetGuard.validate_reason(reason)
			if ok and RatchetGuard.match_target(target_spec, file_path):
				r = {'file': target_spec, 'issue_url': raw_url, 'reason': reason, 'source': str(ev_path)}
				break
		return r
	# @used-by :meth:`RatchetGuard.find_approval()`
	@staticmethod
	def __ratchet_approval_roots(project_root: Path | None, repo_root: Path | None) -> list[Path]:
		r: list[Path] = []
		for cand in (project_root, repo_root):
			if None is not cand:
				rc = Path(cand).resolve()
				if rc not in r:
					r.append(rc)
		if not r:
			r.append(Path.cwd().resolve())
		return r
	# @used-by :meth:`RatchetGuard.check()`
	@staticmethod
	def __removed_line_violations(rel_path: str, removed: list[str], added_counts: Counter) -> list[str]:
		r: list[str] = []
		for rem in removed:
			stripped = rem.strip()
			if not stripped or stripped.startswith(('#', '//', '/*', '*')):
				continue
			if 0 < added_counts[stripped]:
				added_counts[stripped] -= 1
			elif RatchetGuard.TEST_DEF_RE.match(rem):
				r.append(f'TDD-RATCHET: Existing test definition deleted or modified in {rel_path} ("{stripped[:100]}") without audited RATCHET-OK approval.')
			elif SubstantiveTestChecker.ASSERTION_LINE_RE.search(rem):
				r.append(f'TDD-RATCHET: Existing assertion deleted or altered in {rel_path} ("{stripped[:100]}") without audited RATCHET-OK approval.')
		return r
	# @used-by :func:`agent_tools.tdd.ratchet.find_ratchet_approval()`
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.__eval_shell_test_deletes()`
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.__eval_test_ratchet_and_fitting()`
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.__verify_staged_test_file()`
	# @used-by :meth:`Df.Harness.Tdd.TestDurationRatchet.TestDurationRatchet.__check_candidate()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tail_cov.DfHarnessS11Wave2bTailCovTests.test_tdd_exemption_mechanical_ratchet_and_substantive()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_exemption_mechanical_and_ratchet_guard()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_payload_child_subagent_and_stale_pointer_scoping()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_turn_key_scoping_blocks_parallel_and_zombie_receipts()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_wildcard_and_closed_turn_ratchet_rejection()`
	@staticmethod
	def find_approval(file_path: str | Path, *, repo_root: Path | None=None, project_root: Path | None=None, turn_receipts: list[dict] | None=None, issue_urls: list[str] | tuple[str, ...]=(), turn_key: str | None=None, payload: dict | None=None) -> dict | None:
		receipts = list(turn_receipts or ())
		if None is not project_root:
			receipts.extend(RatchetGuard.load_turn_receipts(project_root, turn_key=turn_key, payload=payload))
		elif None is not repo_root:
			receipts.extend(RatchetGuard.load_turn_receipts(repo_root, turn_key=turn_key, payload=payload))
		r = RatchetGuard.__find_receipt_approval(file_path, receipts)
		if None is r:
			r = RatchetGuard.__find_issue_approval(file_path, RatchetGuard.__ratchet_approval_roots(project_root, repo_root), issue_urls)
		return r
	# 2026-12-25 "Reject wildcard RATCHET-OK targets and closed-turn receipts in RatchetGuard": https://github.com/dmitry-ai/harness/issues/926
	# @used-by :meth:`RatchetGuard.load_turn_receipts()`
	# @used-by :meth:`RatchetGuard.match_target()`
	# @used-by :meth:`RatchetGuard.parse_ratchet_ok_lines()`
	# @used-by :meth:`RatchetGuard.prune_wildcard_receipts()`
	# @used-by :meth:`RatchetGuard.validate_target_and_reason()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_wildcard_and_closed_turn_ratchet_rejection()`
	@staticmethod
	def is_wildcard_target(target_spec: str) -> bool:
		spec = CodeClassifier.norm_posix((target_spec or '').strip().strip('`"\'')).lstrip('./').rstrip('/').lower()
		name = Path(spec).name if spec else ''
		has_glob = any((ch in spec for ch in ('*', '?', '[')))
		return (not spec) or spec in {'*', 'all', 'test', 'tests'} or has_glob or ('.' not in name and (not name.startswith('test_')))
	# 2026-12-25 "Reject wildcard RATCHET-OK targets and closed-turn receipts in RatchetGuard": https://github.com/dmitry-ai/harness/issues/926
	# @used-by :func:`agent_tools.tdd.ratchet._load_turn_ratchet_receipts()`
	# @used-by :meth:`RatchetGuard.find_approval()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_exemption_mechanical_and_ratchet_guard()`
	@staticmethod
	def load_turn_receipts(project_root: Path | None, *, turn_key: str | None=None, payload: dict | None=None) -> list[dict]:
		from Df.Harness.Tdd.RatchetTurnScope import RatchetTurnScope
		r: list[dict] = []
		if None is not project_root:
			tk, _, cid, prim = RatchetTurnScope.caller_identity(turn_key, payload)
			for td in RatchetGuard.turn_receipt_dirs(project_root):
				if td.is_dir():
					for rf in RatchetTurnScope.scoped_dir_receipts(td, tk, cid, prim):
						r.extend(RatchetTurnScope.load_receipt_file(rf, RatchetGuard.is_wildcard_target))
		return r
	# 2026-12-25 "Reject wildcard RATCHET-OK targets and closed-turn receipts in RatchetGuard": https://github.com/dmitry-ai/harness/issues/926
	# @used-by :func:`agent_tools.tdd.ratchet._match_ratchet_target()`
	# @used-by :meth:`RatchetGuard.__find_receipt_approval()`
	# @used-by :meth:`RatchetGuard.__match_issue_evidence_file()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_exemption_mechanical_and_ratchet_guard()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_wildcard_and_closed_turn_ratchet_rejection()`
	@staticmethod
	def match_target(target_spec: str, file_path: str | Path) -> bool:
		spec = CodeClassifier.norm_posix((target_spec or '').strip().strip('`"\'')).lstrip('./').rstrip('/').lower()
		if RatchetGuard.is_wildcard_target(spec):
			r = False
		else:
			fp = CodeClassifier.norm_posix(file_path).lstrip('./').lower()
			p = Path(fp)
			r = fp == spec or fp.endswith('/' + spec) or p.name.lower() == spec or p.stem.lower() == spec
		return r
	# 2026-12-25 "Reject wildcard RATCHET-OK targets and closed-turn receipts in RatchetGuard": https://github.com/dmitry-ai/harness/issues/926
	# @used-by :func:`agent_tools.tdd.ratchet._parse_ratchet_ok_lines()`
	# @used-by :meth:`RatchetGuard.__match_issue_evidence_file()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_exemption_mechanical_and_ratchet_guard()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_wildcard_and_closed_turn_ratchet_rejection()`
	@staticmethod
	def parse_ratchet_ok_lines(body: str) -> list[tuple[str, str]]:
		r: list[tuple[str, str]] = []
		for m in RatchetGuard.RATCHET_OK_LINE_RE.finditer(body or ''):
			rest = m.group(1).strip()
			m_split = re.match(r'^([^\s—–:|]+?)\s*(?:—|–|--|\||:|\s-\s)\s*(.+)$', rest)
			if None is not m_split and (not RatchetGuard.is_wildcard_target(m_split.group(1))):
				r.append((m_split.group(1).strip(), m_split.group(2).strip()))
		return r
	# 2026-12-25 "Reject wildcard RATCHET-OK targets and closed-turn receipts in RatchetGuard": https://github.com/dmitry-ai/harness/issues/926
	# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_ratchet_ok()`
	# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_sync_conversation_title()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_wildcard_and_closed_turn_ratchet_rejection()`
	@staticmethod
	def prune_wildcard_receipts(project_root: Path | None, *, extra_dirs: tuple[Path, ...] | list[Path]=()) -> int:
		from Df.Harness.Tdd.RatchetTurnScope import RatchetTurnScope
		cands = [Path(td) for td in (*extra_dirs, *(RatchetGuard.turn_receipt_dirs(project_root) if None is not project_root else ()))]
		return RatchetTurnScope.prune_wildcard_receipts(cands, RatchetGuard.is_wildcard_target)
	# @used-by :func:`agent_tools.tdd.ratchet._turn_receipt_dirs()`
	# @used-by :meth:`Df.Harness.Tdd.MechanicalExemption.MechanicalExemption.__candidate_recipe_dirs()`
	# @used-by :meth:`RatchetGuard.load_turn_receipts()`
	# @used-by :meth:`RatchetGuard.prune_wildcard_receipts()`
	@staticmethod
	def turn_receipt_dirs(project_root: Path) -> list[Path]:
		from agent_tools.path_registry import project_paths
		r = [Path(project_root) / '\ua616/data/turns', Path(project_root) / '_/\ua616/data/turns']
		try:
			td = project_paths(project_root).turns_dir
			if td not in r:
				r.insert(0, td)
		except (OSError, ValueError):
			pass
		return r
	# @used-by :func:`agent_tools.tdd.ratchet.validate_ratchet_reason()`
	# @used-by :meth:`RatchetGuard.__find_receipt_approval()`
	# @used-by :meth:`RatchetGuard.__match_issue_evidence_file()`
	# @used-by :meth:`RatchetGuard.check()`
	# @used-by :meth:`RatchetGuard.validate_target_and_reason()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov2.DfHarnessS11Wave2bTddCov2Tests.test_exemption_mechanical_and_ratchet_guard()`
	@staticmethod
	def validate_reason(reason: str) -> tuple[bool, str | None]:
		cleaned = ' '.join((reason or '').strip().split())
		if 30 > len(cleaned):
			r = (False, 'RATCHET-OK reason must be at least 30 characters explaining why the old expectation changed and by whose decision.')
		elif RatchetGuard.RATCHET_SLOP_RE.search(cleaned):
			r = (False, 'RATCHET-OK reason cannot be a test-fitting excuse ("updating test to pass/match implementation"); cite the requirement/user decision or physical contract change.')
		else:
			r = (True, None)
		return r
	# 2026-12-25 "Reject wildcard RATCHET-OK targets and closed-turn receipts in RatchetGuard": https://github.com/dmitry-ai/harness/issues/926
	# @used-by :func:`Df.Harness.lib.completion_recovery.dfh_ratchet_ok()`
	@staticmethod
	def validate_target_and_reason(file_path: str | None, reason: str | None) -> tuple[str, str]:
		file_clean = (file_path or '').strip()
		if not file_clean:
			raise ValueError('Provide --file identifying the test file whose expectation is intentionally changing')
		if RatchetGuard.is_wildcard_target(file_clean):
			raise ValueError('Wildcard RATCHET-OK targets (*, all, globs) are prohibited; specify an exact test file path')
		ok_r, err_r = RatchetGuard.validate_reason(reason or '')
		if not ok_r:
			raise ValueError(err_r)
		return (file_clean, ' '.join((reason or '').strip().split()))
