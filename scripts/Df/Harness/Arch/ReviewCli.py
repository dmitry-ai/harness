# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable
from pathlib import Path
import json
# 2026-12-12 "Integrate OpenCode into Harness metadata and agent context resolution": https://github.com/dmitry-ai/harness/issues/691
import os
import subprocess
# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
from Df.Harness.Arch.AdrPrecedentStore import AdrPrecedentStore
from Df.Harness.Arch.FactualClaimVerifier import FactualClaimVerifier
from Df.Harness.Arch.ReviewStore import ReviewStore
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
from Df.Harness.Tdd.CommentDiff import CommentDiff
# 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630
from agent_tools.cli_common import consume_scratch_input, load_operation_input, read_input_text
# 2026-11-27 "Reorganize Harness scripts into single-class Mage2Pro modules": https://github.com/dmitry-ai/harness/issues/338
class ReviewCli:
	# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
	# @used-by :meth:`ReviewCli.__changed_code_diff_files()`
	@staticmethod
	def __diff_base_ref(repo_p: Path, head_sha: list[str], main_sha: list[str]) -> str:
		if head_sha != main_sha and bool(main_sha):
			mb = ReviewCli.__git_lines(repo_p, 'merge-base', 'main', 'HEAD')
			r = mb[0].strip() if mb and mb[0].strip() else 'main'
		else:
			r = 'HEAD'
		return r
	# 2026-12-17 "Supersede resolved findings on approved verdicts and auto-collect code_diff files in arch-prepare": https://github.com/dmitry-ai/harness/issues/771
	# @used-by :meth:`ReviewCli.__changed_code_diff_files()`
	# @used-by :meth:`ReviewCli.__diff_base_ref()`
	@staticmethod
	def __git_lines(repo_p: Path, *args: str) -> list[str]:
		cp = subprocess.run(['git', '--no-optional-locks', '-C', str(repo_p), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', check=False, timeout=30, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
		return cp.stdout.splitlines() if 0 == cp.returncode else []
	# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
	# @used-by :meth:`ReviewCli.__is_semantic_diff()`
	@staticmethod
	def __git_show_text(repo_p: Path, ref: str, norm: str) -> str | None:
		cp = subprocess.run(['git', '--no-optional-locks', '-C', str(repo_p), 'show', f'{ref}:{norm}'], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', check=False, timeout=30, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
		return cp.stdout if 0 == cp.returncode else None
	# 2026-12-17 "Supersede resolved findings on approved verdicts and auto-collect code_diff files in arch-prepare": https://github.com/dmitry-ai/harness/issues/771
	# @used-by :meth:`ReviewCli.__changed_code_diff_files()`
	@staticmethod
	def __is_prod_candidate(repo_p: Path, norm: str) -> bool:
		skip = CodeClassifier.SKIP_SCAN_DIRS | frozenset({'.agents'})
		in_skip = any((part.lower() in skip for part in Path(norm).parts))
		return bool(norm) and (not in_skip) and (repo_p / norm).is_file() and ('production' == CodeClassifier(norm).classify())
	# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
	# @used-by :meth:`ReviewCli.__changed_code_diff_files()`
	@staticmethod
	def __is_semantic_diff(repo_p: Path, base_ref: str, norm: str) -> bool:
		base_txt = ReviewCli.__git_show_text(repo_p, base_ref, norm)
		if None is base_txt:
			r = True
		else:
			cur_txt = (repo_p / norm).read_text(encoding='utf-8', errors='replace')
			r = base_txt != cur_txt and CommentDiff(norm, base_txt, cur_txt).classify() not in ('comment_only', 'whitespace_only')
		return r
	# 2026-12-17 "Supersede resolved findings on approved verdicts and auto-collect code_diff files in arch-prepare": https://github.com/dmitry-ai/harness/issues/771
	# 2026-12-20 "Filter comment-only diffs and harden Tier-0 architecture preflight": https://github.com/dmitry-ai/harness/issues/798
	# @used-by :meth:`ReviewCli.__exec_arch_prepare()`
	@staticmethod
	def __changed_code_diff_files(repo: Path | None, kind: str) -> list[str] | None:
		r: list[str] | None = None
		if 'code_diff' == kind and None is not repo:
			repo_p = Path(repo).resolve()
			if (repo_p / '.git').exists():
				diff_h = ReviewCli.__git_lines(repo_p, 'diff', '--name-only', 'HEAD')
				raw = diff_h if diff_h else ReviewCli.__git_lines(repo_p, 'diff', '--cached', '--name-only')
				raw.extend(ReviewCli.__git_lines(repo_p, 'ls-files', '--others', '--exclude-standard'))
				head_sha = ReviewCli.__git_lines(repo_p, 'rev-parse', '--verify', '--quiet', 'HEAD')
				main_sha = ReviewCli.__git_lines(repo_p, 'rev-parse', '--verify', '--quiet', 'main')
				if head_sha != main_sha and bool(main_sha):
					raw.extend(ReviewCli.__git_lines(repo_p, 'diff', '--name-only', 'main...HEAD'))
				base_ref = ReviewCli.__diff_base_ref(repo_p, head_sha, main_sha)
				picked = sorted({norm for item in raw if ReviewCli.__is_prod_candidate(repo_p, norm := item.strip().replace('\\', '/').lstrip('./')) and ReviewCli.__is_semantic_diff(repo_p, base_ref, norm)})
				r = picked if picked else None
		return r
	# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
	# @used-by :meth:`ReviewCli.register()`
	@staticmethod
	def __exec_arch_abort_dispatch(args) -> dict:
		# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
		return ReviewStore.abort_dispatch(args.project, args.package, parent_id=args.parent, reviewer_id=args.reviewer, reason=args.reason, native_evidence=args.native_evidence, wait_timeout=float(getattr(args, 'wait_timeout', 0.0)), platform=getattr(args, 'platform', None), instance=getattr(args, 'instance', None), repo=getattr(args, 'repo', None))
	# 2026-12-01 "Scope open arch-auditor findings to owning conversation and targets": https://github.com/dmitry-ai/harness/issues/419
	# @used-by :meth:`ReviewCli.register()`
	@staticmethod
	def __exec_arch_check(args) -> dict:
		resp_txt = read_input_text(args.response_file, encoding='utf-8') if args.response_file else None
		return ReviewStore.inspect_status(args.project, repo=args.repo, response_text=resp_txt, issue_url=args.issue, parent_id=getattr(args, 'parent', None))
	# 2026-12-05 "Allow child subagent parent binding in Antigravity ReviewProver": https://github.com/dmitry-ai/harness/issues/549
	# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
	# 2026-12-08 "Implement ReviewLedgerWriter and bounded Round 2 delta convergence": https://github.com/dmitry-ai/harness/issues/611
	# @used-by :meth:`ReviewCli.register()`
	@staticmethod
	def __exec_arch_prepare(args) -> dict:
		resp_bytes = load_operation_input(args, args.response_file) if args.response_file else None
		spec_bytes = load_operation_input(args, args.spec_file) if args.spec_file else None
		rem_path = getattr(args, 'remediation_log', None)
		rem_bytes = load_operation_input(args, rem_path) if rem_path else None
		rem_entries = ReviewCli.__load_remediation_entries(rem_bytes, getattr(args, 'remediation', None))
		# 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630
		# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
		# 2026-12-17 "Supersede resolved findings on approved verdicts and auto-collect code_diff files in arch-prepare": https://github.com/dmitry-ai/harness/issues/771
		res = ReviewStore.prepare_package(args.project, args.parent, kind=args.kind, response_text=resp_bytes.decode('utf-8') if None is not resp_bytes else None, spec_text=spec_bytes.decode('utf-8') if None is not spec_bytes else None, repo=args.repo, files=args.file or ReviewCli.__changed_code_diff_files(args.repo, args.kind), issue_url=args.issue, platform=getattr(args, 'platform', None), instance=getattr(args, 'instance', None), remediation_log=rem_entries or None)
		for path_arg, raw_b in ((args.response_file, resp_bytes), (args.spec_file, spec_bytes), (rem_path, rem_bytes)):
			if None is not raw_b:
				res = consume_scratch_input(args, path_arg, raw_b, res)
		return res
	# 2026-12-08 "Implement ReviewLedgerWriter and bounded Round 2 delta convergence": https://github.com/dmitry-ai/harness/issues/611
	# @used-by :meth:`ReviewCli.__exec_arch_prepare()`
	@staticmethod
	def __load_remediation_entries(rem_bytes: bytes | None, cli_items) -> list:
		out: list = []
		if None is not rem_bytes:
			parsed = json.loads(rem_bytes.decode('utf-8'))
			if isinstance(parsed, list):
				out.extend(parsed)
			elif isinstance(parsed, dict):
				out.extend(({'finding_id': k, 'summary': v} for k, v in parsed.items()))
		if cli_items:
			out.extend(cli_items)
		return out
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
	# @used-by :meth:`ReviewCli.register()`
	@staticmethod
	def __exec_arch_record_adr_precedent(args) -> dict:
		consent, cid = AdrPrecedentStore.resolve_active_turn_consent(args.project, conversation_id=getattr(args, 'conversation', None), platform=getattr(args, 'platform', None), backend=getattr(args, 'backend', None))
		store_root = AdrPrecedentStore.resolve_storage_root(args.project, artifact_key=args.artifact_key, repo=getattr(args, 'repo', None), issue_url=getattr(args, 'issue', None))
		return AdrPrecedentStore.record_precedent(store_root, artifact_key=args.artifact_key, target=args.target, symbol=getattr(args, 'symbol', None), violation_class=args.violation_class, decision=args.decision, issue_url=getattr(args, 'issue', None), consent=consent, parent_id=cid or getattr(args, 'conversation', None))
	# @used-by :meth:`ReviewCli.register()`
	@staticmethod
	def __exec_arch_record_review(args) -> dict:
		payload = load_operation_input(args, args.report)
		res = ReviewStore(args.project).record_review(payload, parent_id=args.parent, reviewer_id=args.reviewer, native_evidence=args.native_evidence, wait_timeout=float(getattr(args, 'wait_timeout', 0.0)), platform=getattr(args, 'platform', None), instance=getattr(args, 'instance', None), repo=getattr(args, 'repo', None))
		return consume_scratch_input(args, args.report, payload, res)
	# 2026-12-12 "Integrate OpenCode into Harness metadata and agent context resolution": https://github.com/dmitry-ai/harness/issues/691
	# @used-by :meth:`ReviewCli.register()`
	@staticmethod
	def __exec_arch_review_input(args) -> dict:
		rev = args.reviewer or os.environ.get('OPENCODE_SESSION_ID') or os.environ.get('CODEX_THREAD_ID') or os.environ.get('ANTIGRAVITY_CONVERSATION_ID') or None
		return ReviewStore.read_review_input(args.project, args.package, parent_id=args.parent, reviewer_id=rev, repo=getattr(args, 'repo', None))
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# @used-by :meth:`ReviewCli.register()`
	@staticmethod
	def __exec_arch_verify_factual_claim(args) -> dict:
		return FactualClaimVerifier.verify(args.repo, args.file, claim=args.claim, symbol=getattr(args, 'symbol', None), limit=getattr(args, 'limit', None))
	# @used-by :meth:`ReviewCli.register()`
	@staticmethod
	def __format_arch_check(res: dict, args) -> str | None:
		if 'json' == args.format:
			r = None
		else:
			status = 'PASS' if res.get('valid') else 'FAIL'
			lines = [f"arch-check {status}: approved_modules={res.get('approved_module_count', 0)} approved_subjects={res.get('approved_subject_count', 0)} blocking={len(res.get('blocking_findings') or ())}"]
			for msg in res.get('issues') or ():
				lines.append(f'- {msg}')
			r = '\n'.join(lines) + '\n'
		return r
	# @used-by :func:`agent_tools.arch.review_cli.register_arch_commands()`
	# @used-by :meth:`test_arch_bounded_delta_convergence.ArchBoundedDeltaConvergenceTests.test_05_cli_remediation_flags_parser_and_protocol()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_03_review_cli_registers_repo_flag_and_routes_commands()`
	# @used-by :meth:`test_arch_finding_scope.FindingScopeTests.test_arch_check_parent_filters_foreign_findings()`
	# @used-by :meth:`test_arch_verdict_and_abort.ArchVerdictAndAbortTests.test_abort_dispatch_cli_registers_command()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_05_cli_commands_registration_and_protocol_parity()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_review_cli_registers_and_executes_all_arch_commands()`
	# @used-by :meth:`test_paradigm_proxy_and_contrast_corpus.ParadigmProxyAndContrastCorpusTests.test_05_cli_delta_audit_docs_and_spec_validator_heading_precision()`
	def register(self, register_fn: Callable) -> None:
		# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
		# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
		register_fn('arch-abort-dispatch', 'Abort a deadlocked dispatched architecture review package when its reviewer could not produce a schema-valid verdict', (('project', {'type': Path}), ('--package', {'required': True, 'help': 'Dispatched package path or SHA-256 to transition DISPATCHED -> ABORTED'}), ('--parent', {'required': True, 'help': 'Parent conversation UUID'}), ('--reviewer', {'required': True, 'help': 'Dispatched arch-auditor conversation UUID'}), ('--reason', {'required': True, 'help': 'Concrete non-empty reason the dispatched auditor could not produce a valid verdict'}), ('--repo', {'type': Path, 'help': 'Optional code repository root for explicit storage_root resolution'}), ('--native-evidence', {'type': Path, 'help': 'Optional saved native-review-proof JSON path'}), ('--wait-timeout', {'type': float, 'default': 0.0, 'help': 'Bounded wait seconds for reviewer completion'})), ReviewCli.__exec_arch_abort_dispatch)
		# 2026-12-01 "Scope open arch-auditor findings to owning conversation and targets": https://github.com/dmitry-ai/harness/issues/419
		register_fn('arch-check', 'Run read-only architecture pattern specification and arch-auditor receipt diagnostics', (('project', {'type': Path}), ('--repo', {'type': Path, 'help': 'Optional code repository root to check structural triggers and cached modules'}), ('--response-file', {'type': Path, 'help': 'Optional UTF-8 candidate response Markdown file'}), ('--issue', {'help': 'Optional parent GitHub Issue URL'}), ('--parent', {'help': 'Optional conversation UUID; limits blocking findings to that conversation and unattributed findings'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'})), ReviewCli.__exec_arch_check, exit_code_fn=lambda res: 0 if res.get('valid') else 2, text_fn=ReviewCli.__format_arch_check)
		register_fn('arch-prepare', 'Freeze an immutable architecture review package for independent arch-auditor verification', (('project', {'type': Path}), ('--parent', {'required': True, 'help': 'Parent conversation UUID'}), ('--kind', {'choices': ('design', 'code_diff', 'response'), 'required': True, 'help': 'Subject kind to freeze'}), ('--response-file', {'type': Path, 'help': 'Candidate response Markdown file (for --kind response)'}), ('--spec-file', {'type': Path, 'help': 'Architecture specification Markdown file (for --kind design or code_diff)'}), ('--repo', {'type': Path, 'help': 'Code repository root (for --kind code_diff)'}), ('--file', {'action': 'append', 'default': [], 'help': 'Explicit repo-relative production file path; repeatable'}), ('--issue', {'help': 'Optional parent GitHub Issue URL'}), ('--remediation-log', {'type': Path, 'help': 'Optional UTF-8 JSON remediation log mapping Round-1 finding IDs to changes'}), ('--remediation', {'action': 'append', 'default': [], 'help': 'Repeatable ID=summary remediation note for Round 2 delta verification'}), ('--consume-input', {'action': 'store_true', 'help': 'Delete verified scratch input file(s) after success'})), ReviewCli.__exec_arch_prepare)
		# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
		# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
		# 2026-12-14 "Implement acyclic Arch proxy enforcement for read-only paradigm invariants and contrast replay": https://github.com/dmitry-ai/harness/issues/724
		register_fn('arch-record-adr-precedent', 'Record an immutable user-authorized ADR precedent for a post-Round-2 normative disagreement', (('project', {'type': Path}), ('--artifact-key', {'required': True, 'help': 'Convergence ledger artifact_key in USER_ADR_REQUIRED or post-Round-2 state'}), ('--target', {'required': True, 'help': 'Concrete module path for the precedent key (wildcards rejected)'}), ('--symbol', {'help': 'Optional symbol name (defaults to __module__ when path is concrete)'}), ('--violation-class', {'choices': tuple(sorted(AdrPrecedentStore.NORMATIVE_CLASSES)), 'required': True, 'help': 'Normative architectural violation class'}), ('--decision', {'required': True, 'help': 'Explicit user-approved ADR rationale (>= 30 chars)'}), ('--issue', {'help': 'Optional parent GitHub Issue URL'}), ('--repo', {'type': Path, 'help': 'Optional code repository root for explicit storage_root resolution'}), ('--conversation', {'help': 'Optional native conversation UUID for user consent verification'}), ('--backend', {'type': Path, 'help': 'Optional native backend directory override'})), ReviewCli.__exec_arch_record_adr_precedent)
		register_fn('arch-record-review', 'Validate and record an immutable arch-auditor falsifier verdict with native provenance proof', (('project', {'type': Path}), ('--report', {'type': Path, 'required': True, 'help': 'UTF-8 JSON verdict file emitted by arch-auditor'}), ('--parent', {'required': True, 'help': 'Parent conversation UUID'}), ('--reviewer', {'required': True, 'help': 'Independent arch-auditor subagent conversation UUID'}), ('--repo', {'type': Path, 'help': 'Optional code repository root for explicit storage_root resolution'}), ('--native-evidence', {'type': Path, 'help': 'Optional saved native-review-proof JSON path'}), ('--wait-timeout', {'type': float, 'default': 0.0, 'help': 'Bounded wait seconds for reviewer completion'}), ('--consume-input', {'action': 'store_true', 'help': 'Delete verified scratch report file after recording'})), ReviewCli.__exec_arch_record_review)
		register_fn('arch-review-input', 'Read and cryptographically verify an immutable architecture review package inside arch-auditor', (('project', {'type': Path}), ('--package', {'required': True, 'help': 'Project-relative path to frozen package under ꘖ/data/arch-reviews/packages/'}), ('--parent', {'help': 'Optional parent conversation UUID'}), ('--reviewer', {'help': 'Optional reviewer conversation UUID'}), ('--repo', {'type': Path, 'help': 'Optional code repository root for explicit storage_root resolution'})), ReviewCli.__exec_arch_review_input)
		register_fn('arch-verify-factual-claim', 'Deterministically verify a factual AST symbol, import, or CODE-4 SLOC claim in milliseconds', (('repo', {'type': Path}), ('--file', {'required': True, 'help': 'Repository-relative Python file path'}), ('--claim', {'choices': ('import_exists', 'sloc_budget', 'symbol_exists'), 'required': True, 'help': 'Factual claim type to verify'}), ('--symbol', {'help': 'Symbol or dotted import name (required for symbol_exists and import_exists)'}), ('--limit', {'type': int, 'help': 'Optional explicit file SLOC cap override for sloc_budget'})), ReviewCli.__exec_arch_verify_factual_claim)
