# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
from __future__ import annotations
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import json
import re
from Df.Harness.Arch.FindingSignatureNormalizer import FindingSignatureNormalizer
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
class AdrPrecedentStore:
	MIN_DECISION_LEN = 30
	# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
	NORMATIVE_CLASSES = frozenset({'missing_pattern', 'overengineering', 'strawman_alternative', 'suboptimal_paradigm'})
	# 2026-12-08 "Harden unified design supersession and Round 2 convergence gates": https://github.com/dmitry-ai/harness/issues/616
	__ABBREV_RE = re.compile(r'(?:^|[\s(\[\u00ab"\'/])(?:(?i:(?:[A-Za-z\u0400-\u04ff]\.){2,})|[a-z\u0430-\u044f\u0451]\.|(?i:(?:approx|cf|dr|eg|etc|fig|ie|inc|jr|ltd|mr|mrs|ms|no|prof|ref|sec|sr|st|vs|\u0433\u043b|\u0434\u0440|\u043d\u0430\u043f\u0440|\u043f\u0440|\u0440\u0438\u0441|\u0441\u043c|\u0441\u0440|\u0441\u0442|\u0441\u0442\u0440|\u0442\u0430\u0431\u043b))\.)$')
	__ADR_TOPIC_RE = re.compile(r'(?i)(?:\badr\b|\bprecedent\b|\barchitectur\w*\s+(?:decision|choice|tradeoff)\b|\u043f\u0440\u0435\u0446\u0435\u0434\u0435\u043d\u0442|\u0430\u0440\u0445\u0438\u0442\u0435\u043a\u0442\u0443\u0440\w*\s+(?:\u0440\u0435\u0448\u0435\u043d|\u0432\u044b\u0431\u043e\u0440))')
	__AFFIRMATIVE_RE = re.compile(r'(?i)(?:\b(?:yes|ok|okay|agreed|confirmed|approve[ds]?|accept(?:ed)?|record|choose|adopt|override)\b|(?<![\w-])(?:\u0434\u0430|\u043e\u043a|\u0441\u043e\u0433\u043b\u0430\u0441\w*|\u043e\u0434\u043e\u0431\u0440\w*|\u043f\u0440\u0438\u043d\u044f\u0442\w*|\u043f\u0440\u0438\u043d\u0438\u043c\w*|\u0437\u0430\u0444\u0438\u043a\u0441\u0438\u0440\w*|\u0443\u0442\u0432\u0435\u0440\u0436\u0434\w*|\u0432\u044b\u0431\u0438\u0440\u0430\w*)(?![\w-]))')
	__ANS_HEADER_RE = re.compile(r'^\s*(A\d+):\s*(.*)$', re.I)
	__ANS_IDX_RE = re.compile(r'^A(\d+)$', re.I)
	__BLOCKING_SEVERITIES = frozenset({'critical', 'significant'})
	# 2026-12-08 "Harden unified design supersession and Round 2 convergence gates": https://github.com/dmitry-ai/harness/issues/616
	__PARA_SPLIT_RE = re.compile(r'\r?\n[ \t]*\r?\n+')
	__REFUSAL_RE = re.compile(r"(?im)(?:\b(?:no|nope|reject(?:ed)?|decline[ds]?|deny|denied|cancel|refuse|do\s+not|don't|dont|never|not\s+approved)\b|(?<![\w-])(?:\u043d\u0435\u0442|\u043e\u0442\u043a\u043b\u043e\u043d\w*|\u043e\u0442\u043a\u0430\u0437\w*|\u043e\u0442\u043c\u0435\u043d\w*|\u043d\u0435\s+(?:\u043e\u0434\u043e\u0431\u0440\w*|\u043f\u0440\u0438\u043d\u0438\u043c\w*|\u0444\u0438\u043a\u0441\u0438\u0440\w*|\u0437\u0430\u0444\u0438\u043a\u0441\u0438\u0440\w*))(?![\w-]))")
	# 2026-12-08 "Harden unified design supersession and Round 2 convergence gates": https://github.com/dmitry-ai/harness/issues/616
	__SENT_END_RE = re.compile(r'([.!?])["\'\)\]\u00bb]*(?=\s+|$)')
	# @used-by :meth:`AdrPrecedentStore.verify_user_adr_consent()`
	@classmethod
	def __collect_events(cls, turn: Mapping[str, Any] | None, turn_state: Mapping[str, Any] | None) -> list[tuple[int, int, str, Any]]:
		events: list[tuple[int, int, str, Any]] = []
		seq = 0
		for req in (turn or {}).get('requests') or ():
			if isinstance(req, Mapping):
				st = req.get('native_step')
				events.append((st if isinstance(st, int) and (not isinstance(st, bool)) else -1, seq, 'req', req))
				seq += 1
		raw_clars = (turn or {}).get('clarifications') or (turn_state or {}).get('clarifications') or ()
		for row in cls.__iter_answers([c for c in raw_clars if isinstance(c, Mapping)]):
			st = row[0].get('answer_step')
			events.append((st if isinstance(st, int) and (not isinstance(st, bool)) else -1, seq, 'clar', row))
			seq += 1
		return sorted(events, key=lambda it: (it[0], it[1]))
	# 2026-12-08 "Harden unified design supersession and Round 2 convergence gates": https://github.com/dmitry-ai/harness/issues/616
	# @used-by :meth:`AdrPrecedentStore.__evaluate_clarification()`
	# @used-by :meth:`AdrPrecedentStore.__evaluate_request()`
	@classmethod
	def __declarative_sentences(cls, text: str) -> list[str]:
		out: list[str] = []
		for para in cls.__PARA_SPLIT_RE.split((text or '').strip()):
			if para.strip():
				out.extend((s for s in cls.__split_paragraph_sentences(para) if '?' not in s))
		return out
	# 2026-12-08 "Harden unified design supersession and Round 2 convergence gates": https://github.com/dmitry-ai/harness/issues/616
	# @used-by :meth:`AdrPrecedentStore.verify_user_adr_consent()`
	@classmethod
	def __evaluate_clarification(cls, item: Mapping[str, Any], ans_id: str, ans_text: str, q_text: str) -> tuple[str, dict[str, Any] | None]:
		clean = ans_text.strip()
		q_has_topic = bool(cls.__ADR_TOPIC_RE.search(q_text))
		has_topic = q_has_topic or bool(cls.__ADR_TOPIC_RE.search(clean))
		decl_sents = cls.__declarative_sentences(clean)
		consented = any((cls.__AFFIRMATIVE_RE.search(s) and (q_has_topic or cls.__ADR_TOPIC_RE.search(s)) for s in decl_sents))
		if cls.__REFUSAL_RE.search(clean) and has_topic:
			r: tuple[str, dict[str, Any] | None] = ('refuse', None)
		elif consented and (not cls.__REFUSAL_RE.search(clean)):
			r = ('consent', {'answer_id': ans_id, 'answer_step': item.get('answer_step'), 'authorized': True, 'source': 'clarifications', 'text': clean})
		else:
			r = ('ignore', None)
		return r
	# 2026-12-08 "Harden unified design supersession and Round 2 convergence gates": https://github.com/dmitry-ai/harness/issues/616
	# @used-by :meth:`AdrPrecedentStore.verify_user_adr_consent()`
	@classmethod
	def __evaluate_request(cls, req: Mapping[str, Any]) -> tuple[str, dict[str, Any] | None]:
		txt = str(req.get('text') or '').strip()
		has_topic = bool(cls.__ADR_TOPIC_RE.search(txt))
		if (not txt) or (not has_topic):
			r: tuple[str, dict[str, Any] | None] = ('ignore', None)
		elif cls.__REFUSAL_RE.search(txt):
			r = ('refuse', None)
		elif any((cls.__ADR_TOPIC_RE.search(s) and cls.__AFFIRMATIVE_RE.search(s) for s in cls.__declarative_sentences(txt))):
			r = ('consent', {'answer_step': req.get('native_step'), 'authorized': True, 'request_id': req.get('id'), 'source': 'requests', 'text': txt})
		else:
			r = ('ignore', None)
		return r
	# @used-by :meth:`AdrPrecedentStore.__collect_events()`
	@classmethod
	def __iter_answers(cls, clars: list[Mapping[str, Any]]) -> list[tuple[Mapping[str, Any], str, str, str]]:
		rows: list[tuple[Mapping[str, Any], str, str, str]] = []
		for item in clars:
			if None is item.get('answer_step'):
				continue
			questions = [str(q or '') for q in (item.get('questions') or ())]
			answers = [a for a in (item.get('answers') or ()) if isinstance(a, Mapping)]
			if (not answers) and str(item.get('raw_output') or '').strip():
				answers = cls.__parse_raw_answers(str(item.get('raw_output') or ''))
			for ans in answers:
				aid = str(ans.get('id') or 'A1').strip() or 'A1'
				rows.append((item, aid, str(ans.get('text') or ''), cls.__question_for_answer(questions, aid)))
		return rows
	# @used-by :meth:`AdrPrecedentStore.__iter_answers()`
	@classmethod
	def __parse_raw_answers(cls, raw_output: str) -> list[dict[str, str]]:
		items: list[dict[str, str]] = []
		for line in (raw_output or '').splitlines():
			m = cls.__ANS_HEADER_RE.match(line)
			if m:
				items.append({'id': m.group(1).upper(), 'text': m.group(2)})
			elif items:
				items[-1]['text'] = f"{items[-1]['text']}\n{line}" if items[-1]['text'] else line
		return [{'id': it['id'], 'text': it['text'].strip()} for it in items]
	# @used-by :meth:`AdrPrecedentStore.__iter_answers()`
	@classmethod
	def __question_for_answer(cls, questions: list[str], ans_id: str) -> str:
		m = cls.__ANS_IDX_RE.match(ans_id)
		if m and 0 <= (idx := int(m.group(1)) - 1) < len(questions):
			r = questions[idx]
		elif (not m) and 1 == len(questions):
			r = questions[0]
		else:
			r = ''
		return r
	# 2026-12-08 "Harden unified design supersession and Round 2 convergence gates": https://github.com/dmitry-ai/harness/issues/616
	# @used-by :meth:`AdrPrecedentStore.__declarative_sentences()`
	@classmethod
	def __split_paragraph_sentences(cls, para: str) -> list[str]:
		norm = ' '.join(para.split())
		out: list[str] = []
		start = 0
		for m in cls.__SENT_END_RE.finditer(norm):
			if '.' == m.group(1) and cls.__ABBREV_RE.search(norm[start:m.start() + 1]):
				continue
			seg = norm[start:m.end()].strip()
			if seg:
				out.append(seg)
			start = m.end()
		tail = norm[start:].strip()
		if tail:
			out.append(tail)
		return out
	# @used-by :meth:`AdrPrecedentStore.record_precedent()`
	# @used-by :meth:`test_arch_m92_wt1_projector_and_blobs.ArchM92Wt1ProjectorAndBlobsTests.test_05_per_file_diff_cap_removal_diff_and_adr_precedent_exclusion()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_04a_precedent_keys_and_user_consent_verification()`
	# @used-by :meth:`test_paradigm_proxy_and_contrast_corpus.ParadigmProxyAndContrastCorpusTests.test_03_strawman_contract_adr_precedent_declared_alternatives_and_acyclic_arch()`
	@staticmethod
	def build_precedent_key(target: str, symbol: str | None, violation_class: str) -> str:
		norm_path, sym = FindingSignatureNormalizer.normalize_target_symbol(target, symbol)
		vcls = str(violation_class or '').strip().casefold()
		if '*' in norm_path or '*' in sym or (not norm_path) or (not sym):
			raise ValueError(f'ADR precedent key cannot use wildcard path or symbol: {norm_path!r}|{sym!r}')
		if vcls not in AdrPrecedentStore.NORMATIVE_CLASSES:
			raise ValueError(f'ADR precedent violation_class must be normative ({sorted(AdrPrecedentStore.NORMATIVE_CLASSES)}), got {vcls!r}')
		return f'{norm_path}|{sym}|{vcls}'
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.__apply_needs_changes()`
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.__evaluate_precedent_verdict()`
	@staticmethod
	def filter_uncovered_findings(index: Mapping[str, Any] | None, findings: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
		precs = (index or {}).get('accepted_adr_precedents')
		if not isinstance(precs, Mapping) or (not precs):
			r = [dict(f) for f in findings or () if isinstance(f, Mapping)]
		else:
			r = [dict(f) for f in findings or () if isinstance(f, Mapping) and (not AdrPrecedentStore.is_covered_by_precedent(index, f))]
		return r
	# @used-by :meth:`Df.Harness.Arch.ConvergenceMetricsEvaluator.ConvergenceMetricsEvaluator.compute_metrics()`
	# @used-by :meth:`test_paradigm_proxy_and_contrast_corpus.ParadigmProxyAndContrastCorpusTests.test_03_strawman_contract_adr_precedent_declared_alternatives_and_acyclic_arch()`
	@staticmethod
	def has_normative_disagreement(findings: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
		return [dict(f) for f in findings or () if isinstance(f, Mapping) and 'open' == f.get('status') and f.get('severity') in AdrPrecedentStore.__BLOCKING_SEVERITIES and str(f.get('violation_class') or '').strip().casefold() in AdrPrecedentStore.NORMATIVE_CLASSES]
	# @used-by :meth:`AdrPrecedentStore.filter_uncovered_findings()`
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.open_blocking_finding_ids()`
	# @used-by :meth:`Df.Harness.Arch.DesignProxyEvaluator.DesignProxyEvaluator.__has_blocking_issue_finding()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.blocking_findings()`
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.__update_rejected_state()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.inspect_status()`
	@staticmethod
	def is_covered_by_precedent(index: Mapping[str, Any] | None, finding: Mapping[str, Any]) -> bool:
		precs = (index or {}).get('accepted_adr_precedents')
		if not isinstance(precs, Mapping) or (not precs):
			r = False
		else:
			r = FindingSignatureNormalizer.precedent_key(finding) in precs
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_record_adr_precedent()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_04b_post_round2_normative_escalation_and_adr_unblock_lifecycle()`
	# @used-by :meth:`test_convergence_sibling_supersession_and_not_planned.ConvergenceSiblingAndNotPlannedTests.test_01_anti_ping_pong_hash_block_and_dead_post_adr_bonus_removed()`
	# @used-by :meth:`test_convergence_unlimited_rounds.ConvergenceUnlimitedRoundsTests.test_01_rounds_1_to_5_and_normative_disagreement_stay_converging()`
	@staticmethod
	def record_precedent(root: Path, *, artifact_key: str, target: str, symbol: str | None, violation_class: str, decision: str, issue_url: str | None=None, consent: Mapping[str, Any] | None=None, parent_id: str | None=None) -> dict[str, Any]:
		if not isinstance(consent, Mapping) or True is not consent.get('authorized'):
			raise ValueError('Explicit verified user ADR consent proof is required before recording an ADR precedent')
		clean_dec = ' '.join(str(decision or '').strip().split())
		if AdrPrecedentStore.MIN_DECISION_LEN > len(clean_dec):
			raise ValueError(f'ADR decision rationale must be >= {AdrPrecedentStore.MIN_DECISION_LEN} characters')
		pkey = AdrPrecedentStore.build_precedent_key(target, symbol, violation_class)
		norm_path, sym = FindingSignatureNormalizer.normalize_target_symbol(target, symbol)
		vcls = str(violation_class or '').strip().casefold()
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		# @used-by :meth:`AdrPrecedentStore.record_precedent()`
		def _apply(index: dict[str, Any]) -> tuple[dict[str, Any], bool]:
			led = (index.get('convergence_ledgers') or {}).get(artifact_key)
			# 2026-12-14 "Remove HARD_BLOCKED and USER_ADR_REQUIRED round-cap locks from convergence gates": https://github.com/dmitry-ai/harness/issues/726
			if not isinstance(led, Mapping) or (2 > int(led.get('total_rounds') or 0) and 'USER_ADR_REQUIRED' != led.get('state')):
				raise ValueError(f'ADR precedents may only be recorded after Round 2 on an active ledger: {artifact_key}')
			precs = index.setdefault('accepted_adr_precedents', {})
			existing = precs.get(pkey)
			if isinstance(existing, Mapping):
				if existing.get('decision') == clean_dec and existing.get('artifact_key') == artifact_key:
					# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
					res: tuple[dict[str, Any], bool] = ({'valid': True, 'storage_root': Path(root).resolve().as_posix(), 'precedent_key': pkey, 'precedent': dict(existing), 'idempotent': True}, False)
				else:
					raise ValueError(f'Immutable ADR precedent already recorded for {pkey}')
			else:
				rec = {'precedent_key': pkey, 'artifact_key': artifact_key, 'issue_url': issue_url or led.get('issue_url'), 'target': norm_path, 'symbol': sym, 'violation_class': vcls, 'decision': clean_dec, 'parent_id': parent_id, 'consent': dict(consent), 'recorded_at': datetime.now(timezone.utc).isoformat()}
				precs[pkey] = rec
				conv = ConvergenceLedger.unblock_by_adr_precedent(index, artifact_key, precedent_key=pkey)
				res = ({'valid': True, 'storage_root': Path(root).resolve().as_posix(), 'precedent_key': pkey, 'precedent': rec, 'convergence': conv, 'idempotent': False}, True)
			return res
		return ReviewIndexRepository.locked_update(root, _apply)
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_record_adr_precedent()`
	@staticmethod
	def resolve_active_turn_consent(project: Path, *, conversation_id: str | None=None, platform: str | None=None, backend: Path | None=None) -> tuple[dict[str, Any] | None, str | None]:
		from Df.Harness.lib.completion_core import dfh_active_turn, dfh_native_scan, dfh_turn_key, dfh_turns_folder
		from Df.Harness.lib.path_resolve import dfh_load_registry
		from Df.Harness.lib.path_schema import dfh_canonicalize_root_dir
		from Df.Harness.lib.runtime_cache import dfh_skip_shell_violations
		from agent_tools.source_grounding import read_only_grounding
		root_p = dfh_canonicalize_root_dir(project, dfh_load_registry())
		with read_only_grounding(), dfh_skip_shell_violations():
			native = dfh_native_scan(root_p, conversation_id, platform=platform, backend=backend)
			turn = dfh_active_turn(native)
			if None is turn:
				r: tuple[dict[str, Any] | None, str | None] = (None, None)
			else:
				tkey = dfh_turn_key(native, turn)
				tpath = dfh_turns_folder(root_p) / f'{tkey}.json'
				state = json.loads(tpath.read_text(encoding='utf-8')) if tpath.is_file() else None
				r = (AdrPrecedentStore.verify_user_adr_consent(turn, state if isinstance(state, dict) else None), str(native.get('conversation_id') or ''))
		return r
	# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_record_adr_precedent()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_01_adr_precedent_consent_in_client_and_persistence_in_storage_root()`
	@staticmethod
	def resolve_storage_root(session_root: Path | str, *, artifact_key: str | None=None, repo: Path | str | None=None, issue_url: str | None=None) -> Path:
		from Df.Harness.Arch.ReviewStorageRouter import ReviewStorageRouter
		parts = [p.strip().lower() for p in str(artifact_key or '').split('::') if p.strip()]
		kind = 'response' if parts and 'response' == parts[-1] else 'adr_precedent'
		return ReviewStorageRouter.resolve_storage_root(session_root, repo, kind=kind, issue_url=issue_url, artifact_key=artifact_key)
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.prepare_package()`
	@staticmethod
	def scoped_precedents(index: Mapping[str, Any] | None, *, targets: Sequence[str]=(), issue_url: str | None=None) -> list[dict[str, Any]]:
		precs = (index or {}).get('accepted_adr_precedents')
		out: list[dict[str, Any]] = []
		if isinstance(precs, Mapping) and precs:
			norm_iss = str(issue_url or '').strip().lower()
			norm_tgts = {FindingSignatureNormalizer.normalize_target_symbol(t, None)[0] for t in targets or () if str(t).strip()}
			for pkey in sorted(precs):
				rec = precs.get(pkey)
				if not isinstance(rec, Mapping):
					continue
				rec_iss = str(rec.get('issue_url') or '').strip().lower()
				rec_tgt = str(rec.get('target') or '').strip().casefold()
				if (not norm_iss and (not norm_tgts)) or (norm_iss and rec_iss == norm_iss) or (norm_tgts and rec_tgt in norm_tgts):
					out.append({'precedent_key': pkey, 'target': rec.get('target'), 'symbol': rec.get('symbol'), 'violation_class': rec.get('violation_class'), 'decision': rec.get('decision'), 'issue_url': rec.get('issue_url'), 'recorded_at': rec.get('recorded_at')})
		return out
	# @used-by :meth:`AdrPrecedentStore.resolve_active_turn_consent()`
	# @used-by :meth:`test_arch_unified_supersession_and_delta_checklist.ArchUnifiedSupersessionAndDeltaChecklistTests.test_03_adr_precedent_consent_accepts_multi_sentence_with_incidental_question_and_rejects_pure_questions()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_04a_precedent_keys_and_user_consent_verification()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_04b_post_round2_normative_escalation_and_adr_unblock_lifecycle()`
	# @used-by :meth:`test_convergence_sibling_supersession_and_not_planned.ConvergenceSiblingAndNotPlannedTests.test_01_anti_ping_pong_hash_block_and_dead_post_adr_bonus_removed()`
	# @used-by :meth:`test_convergence_unlimited_rounds.ConvergenceUnlimitedRoundsTests.test_01_rounds_1_to_5_and_normative_disagreement_stay_converging()`
	@classmethod
	def verify_user_adr_consent(cls, turn: Mapping[str, Any] | None, turn_state: Mapping[str, Any] | None=None) -> dict[str, Any] | None:
		consent: dict[str, Any] | None = None
		for _, _, kind, payload in cls.__collect_events(turn, turn_state):
			action, rec = cls.__evaluate_request(payload) if 'req' == kind else cls.__evaluate_clarification(*payload)
			if 'consent' == action:
				consent = rec
			elif 'refuse' == action:
				consent = None
		return consent
