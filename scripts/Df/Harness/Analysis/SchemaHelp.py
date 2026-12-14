# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
class SchemaHelp:
	# 2026-12-08 "Expand SchemaHelp facade to eight workflow topics and align review template": https://github.com/dmitry-ai/harness/issues/638
	TOPICS = ('analysis', 'blocked-report', 'experiment', 'experiment-run', 'question', 'question-finish', 'review', 'stage')
	# @used-by :func:`agent_tools.schema_help.schema_help_payload()`
	# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_05_schema_help_blocked_report_example_roundtrips_with_doc5_requirement()`
	# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_06_f1_to_f5_leading_trailing_h1_standalone_cont_schema_doc5_and_same_conv_orphans()`
	# @used-by :meth:`test_df_harness_s11_wave2a.DfHarnessS11Wave2aTests.test_schema_help_classes()`
	# @used-by :meth:`test_df_harness_s11_wave2a.DfHarnessS11Wave2aTests.test_z_project_sync_and_schema_paths()`
	# @used-by :meth:`test_intake_doc4_and_question_recovery.QuestionRecoveryTests.test_04_f1_to_f6_marker_spoof_crlf_reclaim_cycle_running_supersede_and_cli_parity()`
	# @used-by :meth:`test_schema_help_facade.SchemaHelpFacadeTests.test_01_topics_cli_choices_and_lazy_startup_isolation()`
	# @used-by :meth:`test_schema_help_facade.SchemaHelpFacadeTests.test_03_review_topic_leaf_import_isolation_and_prompt_bias_zero()`
	# @used-by :meth:`test_schema_help_facade.SchemaHelpFacadeTests.test_04_blocked_report_topic_matches_owner_and_roundtrips()`
	# @used-by :meth:`test_schema_help_facade.SchemaHelpFacadeTests.test_05_experiment_run_and_question_topics_match_owners()`
	# @used-by :meth:`test_schema_help_facade.SchemaHelpFacadeTests.test_06_question_finish_and_stage_topics_match_owners()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_01_producer_consumer_roundtrip_review_contracts_and_validator()`
	def __init__(self, topic: str) -> None:
		self.__topic = str(topic or '').strip().lower()
	# @used-by :meth:`SchemaHelp.payload()`
	def __analysis(self) -> dict:
		from Df.Harness.Analysis.Claim.StructureAuditor import KINDS, PROPERTIES, STATUSES
		from Df.Harness.Analysis.Validator import SECTIONS
		return {
			'valid': True,
			'topic': 'analysis',
			'schema_version': 3,
			'commands': ['harness.py save-analysis <project> --candidate <file> [--merge] [--partial] [--expected-sha256 <sha>]', 'harness.py validate-analysis <project>/\ua616/KB/Analysis.json --format json --evidence', 'harness.py render-analysis <project>/\ua616/KB/Analysis.json'],
			'required_fields': {'top_level': ['schema_version', 'facts', *SECTIONS, 'notes', 'websites', 'red_flags'], 'claim': ['id', 'essence', 'assessment_basis', 'knowledge_type', 'verification_status', 'scope', 'properties', 'derived_from', 'evidence', 'missing_checks', 'materiality', 'novelty', 'category', 'impact'], 'stage_claim_extra': ['for', 'against', 'counterevidence (when against is empty)', 'probability_percent (or score_percent + criterion + applicability + validation for methods)', 'addresses (required for causes/methods)', 'alternative_explanations + discriminating_check (for causes/misconceptions)']},
			'enums': {'knowledge_type': sorted(KINDS), 'verification_status': sorted(STATUSES), 'properties': sorted(PROPERTIES), 'materiality': ['routine', 'significant'], 'novelty': ['new', 'restatement'], 'category': ['architecture', 'causal', 'descriptive', 'interaction', 'pricing']},
			'common_pitfalls': ['Never put inline source/quote inside for/against when referencing claim_id or evidence_id.', 'Unverified hypotheses with empty against cannot exceed probability_percent 75.', 'Use save-analysis --merge --partial to validate and stage sections incrementally into \ua616/data/analysis-draft.json.'],
			'minimal_example': {'schema_version': 3, 'facts': [], 'identity': [{'id': 'F-ID', 'essence': 'Verbatim intake fact.', 'assessment_basis': 'Saved intake.', 'knowledge_type': 'client_report', 'verification_status': 'verified', 'scope': {'description': 'Intake only.', 'sample': ['Evidence/intake.json'], 'limitations': ['No admin access.']}, 'properties': ['content'], 'derived_from': [], 'evidence': [{'id': 'E-1', 'kind': 'intake', 'source': 'Evidence/intake.json', 'manifest': 'Evidence/intake.json', 'source_sha256': '<64-hex>', 'quote': 'Verbatim intake fact.', 'locator': {'type': 'json_pointer', 'value': '/title'}}], 'missing_checks': [], 'materiality': 'routine', 'novelty': 'new', 'category': 'descriptive', 'impact': {'severity': 'unknown', 'basis': 'Not measured.', 'evidence_claim_ids': []}, 'probability_percent': 100, 'addresses': [], 'for': [{'argument': 'Exact quote.', 'evidence_id': 'E-1'}], 'against': [], 'counterevidence': {'status': 'not_found', 'reviewed_sources': ['Evidence/intake.json'], 'limitations': 'Intake only.'}}], 'concerns': [], 'misconceptions': [], 'causes': [], 'methods': [], 'notes': {'concerns': 'Explain empty section.'}, 'websites': [{'role': 'client', 'url': None, 'basis_id': 'F-ID'}], 'red_flags': []},
		}
	# 2026-12-08 "Expand SchemaHelp facade to eight workflow topics and align review template": https://github.com/dmitry-ai/harness/issues/638
	# @used-by :meth:`SchemaHelp.payload()`
	def __blocked_report(self) -> dict:
		from Df.Harness.Completion.BlockedReportPolicySpecification import BlockedReportPolicySpecification
		from Df.Harness.lib import blocked_report_ops as blocked_ops
		return {
			'valid': True,
			'topic': 'blocked-report',
			'schema_version': 1,
			'commands': ['harness.py answer-check <project> --response-file <project>/\ua616/data/scratch/answer-<turn_key>.md --blocked-report [--turn-key <key>]', 'harness.py answer-prepare <project> --response-file <project>/\ua616/data/scratch/answer-<turn_key>.md --blocked-report --consume-input [--turn-key <key>]'],
			'required_fields': {'continuation_file': ['\ua616/data/continuation.md (>= 20 chars active non-archived blocker prose via ContinuationBlockerSpecification, refreshed after latest workflow event)'], 'response_file': ['\ua616/data/scratch/answer-<turn_key>.md (separate from \ua616/data/continuation.md; never shared answer.md during parallel turns)'], 'workflow_project_sections': ['structured DOC-5 blocker report (standalone 4-track ## 0..## 4 or mixed # I operational status + # II. New Problems)'], 'code_workspace_doc5_tracks': ['4 hierarchical tracks (## 0..## 4)', '## 0 tab-indented JSON metadata with open unparented parent GitHub issue saved in local Evidence/GitHub']},
			'enums': {'allowed_scopes': ['pre_finalize_workflow_project', 'tracked_github_code_workspace_doc5'], 'forbidden_reasons': ['CONTEXT_ROTATION_REQUIRED', 'compaction_context_rotation', 'autonomous_context_rotation', 'context compaction', 'turn budget ceiling/limit', 'max_tool_steps', 'max_checkpoints', 'graceful_checkpoint_required'], 'forbidden_patterns': {'arguments_against': BlockedReportPolicySpecification.AGAINST_ARG_RE.pattern, 'arguments_for': BlockedReportPolicySpecification.FOR_ARG_RE.pattern, 'client_hm_claims': blocked_ops._CLIENT_HM_CLAIM_RE.pattern, 'client_hypothesis_headings': BlockedReportPolicySpecification.CLIENT_HYP_HEADING_RE.pattern, 'expert_probability': BlockedReportPolicySpecification.EXPERT_PROB_RE.pattern, 'generic_hm_claims': blocked_ops._HM_CLAIM_RE.pattern, 'stage_headings': blocked_ops._STAGE_HEADING_RE.pattern, 'rotation_or_budget': blocked_ops._FORBIDDEN_BLOCKED_REPORT_RE.pattern}, 'validator_entrypoint': f'{blocked_ops.__name__}.{blocked_ops.dfh_blocked_report_issues.__name__}'},
			'common_pitfalls': ['REVIEW-3: analytical H-*/M-* claims, five-stage analysis headings, and unreviewed client hypothesis/argument-balance/expert-probability blocks outside # II are prohibited in --blocked-report; complete A.A review authorization instead.', '#629: --blocked-report is prohibited for CONTEXT_ROTATION_REQUIRED, compaction/rotation, or step/compaction budget exits; recover autonomously via recover-checkpoint, Red-First tests, subtask split, or self subagent delegation.', 'Keep \ua616/data/continuation.md (persistent active blocker and resume state refreshed after latest workflow event) strictly separate from \ua616/data/scratch/answer-<turn_key>.md (ephemeral turn response passed to --response-file --consume-input).', '--blocked-report requires a structured DOC-5 blocker report in both pre-finalize tracked Upwork projects and tracked GitHub code workspaces.'],
			# 2026-12-10 "Implement BlockedReportPolicySpecification for pre-finalize DOC-5 and REVIEW-3 integrity": https://github.com/dmitry-ai/harness/issues/656
			# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
			'minimal_example': {'continuation_path': '\ua616/data/continuation.md', 'continuation_markdown': '# Active Blocker\n\nTarget API returned HTTP 403 error on authenticated export; next step is credential verification.\n', 'response_path': '\ua616/data/scratch/answer-<turn_key>.md', 'response_markdown': '# I. Completed Work\n\n## 1. Status\n\nSaved verified intake artifacts before encountering an external HTTP 403 blocker.  \n\n# II. New Problems\n\n## 1. Export endpoint HTTP 403\n\n### 1.1. Metadata\n\n```json\n{\n\t"Time": "2026-12-10 01:00:00 UTC+3",\n\t"Issue": null,\n\t"Project": {\n\t\t"Name": "Demo",\n\t\t"Path": "demo"\n\t}\n}\n```\n\n### 1.2. Problem Description\n\nAuthenticated export returned `HTTP 403 Forbidden` (`error: missing export scope`) ([continuation.md](\ua616/data/continuation.md)).  \n\n### 1.3. Root Causes\n\n#### 1.3.1. H-1: Missing read-only token scope\n\n- **Status:** hypothesis  \n- **Essence:** Export endpoint rejects current credentials ([continuation.md](\ua616/data/continuation.md)).  \n- **Arguments for:** HTTP 403 observed directly.  \n- **Arguments against:** Token ACL not directly inspectable.  \n- **Discriminating Check:** Inspect assigned read-only export scopes in the client API portal.  \n- **Plausibility:** 70% (direct HTTP error).  \n\n#### 1.3.2. H-2: IP allowlist restriction\n\n- **Status:** unverified_check  \n- **Essence:** Upstream firewall filters caller IP ([continuation.md](\ua616/data/continuation.md)).  \n- **Arguments for:** 403 can originate at WAF.  \n- **Arguments against:** No WAF headers observed (not_found).  \n- **Discriminating Check:** Retry the read-only export call from an allowlisted egress IP.  \n- **Plausibility:** 30% (unverified alternative).  \n\n### 1.4. Culprit, Test Escape, and Journal\n\nExternal portal credentials; automated tests cover local pipeline only; Journal updated via `--blocked-report`.  \n\n### 1.5. Solutions\n\n#### 1.5.1. M-1: Verify read-only export credentials and IP allowlist\n\n- **Status:** selected  \n- **Mode:** single_canonical_fix  \n- **Target Cause:** H-1, H-2  \n- **Why No Fork:** Confirming read-only token scopes and caller IP allowlist is the sole safe path that resolves both hypotheses without dropping private export coverage.  \n- **Essence:** Confirm token scope and allowlist status and resume from `continuation.md`.  \n- **Arguments for:** Resolves both root blocker hypotheses safely.  \n- **Arguments against:** Requires client confirmation before continuing.  \n- **Score:** 90% (reliability).  \n\n### 1.6. Plan\n\nConfirm read-only export access and resume from `\ua616/data/continuation.md`.  \n'},
		}
	# @used-by :meth:`SchemaHelp.payload()`
	def __experiment(self) -> dict:
		from Df.Harness.Experiment.RequirementValidator import METHODS, OPERATORS, PROPERTY_METHODS, STATUSES
		return {
			'valid': True,
			'topic': 'experiment',
			'schema_version': 1,
			'commands': ['harness.py prepare-experiment <project> --spec <plan.json>', 'harness.py record-experiment <project> --spec <run.json>'],
			'required_fields': {'requirement': ['id', 'claim', 'property', 'method', 'scope.objects', 'conditions', 'expected', 'falsification', 'discriminating_test', 'completion_criterion', 'alternatives', 'assertions'], 'assertion': ['id', 'artifact_id XOR artifact_role', 'locator {type, value}', 'operator', 'expected', 'disconfirming {operator, expected}'], 'run': ['plan', 'plan_sha256', 'status', 'actual_result', 'actual_steps', 'conditions', 'artifacts']},
			'enums': {'methods': list(METHODS), 'operators': list(OPERATORS), 'statuses': list(STATUSES), 'property_methods': {k: sorted(v) for k, v in sorted(PROPERTY_METHODS.items())}},
			'common_pitfalls': ['property must be supported by the chosen method in property_methods.', 'Every assertion requires exactly one of artifact_id or artifact_role and both positive and disconfirming comparisons.', 'json_pointer locator values must be empty or start with "/".'],
			'minimal_example': {'id': 'EXP-1', 'claim': 'Target page exposes Product JSON-LD.', 'property': 'markup', 'method': 'http', 'scope': {'objects': ['https://example.com/product']}, 'conditions': {'session': {'mode': 'unknown'}}, 'expected': 'JSON-LD script contains Product type.', 'falsification': 'No Product type appears in fetched HTML.', 'discriminating_test': 'Inspect extracted JSON-LD @type.', 'completion_criterion': 'Saved HTTP observation inspected.', 'alternatives': ['Markup injected only after client JS.'], 'assertions': [{'id': 'A-1', 'artifact_id': 'page_html', 'locator': {'type': 'text', 'value': 'Product'}, 'operator': 'contains', 'expected': 'Product', 'disconfirming': {'operator': 'equals', 'expected': ''}}]},
		}
	# 2026-12-08 "Expand SchemaHelp facade to eight workflow topics and align review template": https://github.com/dmitry-ai/harness/issues/638
	# @used-by :meth:`SchemaHelp.payload()`
	def __experiment_run(self) -> dict:
		from Df.Harness.Experiment.RequirementValidator import METHODS, STATUSES
		from Df.Harness.Experiment.RunRecorder import RunRecorder, _OWNED_KEYS
		from Df.Harness.Experiment.RunValidator import RunValidator
		return {
			'valid': True,
			'topic': 'experiment-run',
			'schema_version': 1,
			'commands': ['harness.py prepare-experiment <project> --spec <plan.json> [--consume-input]', 'harness.py record-experiment <project> --spec <run.json> [--consume-input]'],
			'required_fields': {'run': ['plan', 'plan_sha256', 'status', 'actual_result', 'actual_steps', 'conditions', 'artifacts'], 'conditional': ['limitation (required when status is unverified or unavailable)', 'native_trace (required for browser_scenario, admin, serp, or native_event_id artifacts)'], 'artifact_input': ['id (regex [A-Za-z0-9_-]{1,100})', 'observation XOR path XOR native_event_id', 'role (optional; e.g. observation, geolocation, native-tool-output)'], 'recorder_owned_forbidden_in_spec': list(_OWNED_KEYS), 'recorded_output_hashes': ['experiment (Evidence/Experiments/<digest>/experiment.json)', 'experiment_sha256', 'artifacts[*].sha256', 'artifacts[*].source_observation_sha256 (for collector observations)']},
			'enums': {'statuses': list(STATUSES), 'methods': list(METHODS), 'context_fields': sorted(RunValidator.CONTEXT_FIELDS), 'session_modes': sorted((*RunValidator.MODE_PATTERNS, 'unknown')), 'verified_session_modes': sorted(RunValidator.MODE_PATTERNS), 'recorder_owned_keys': list(_OWNED_KEYS), 'validator_owners': [RunValidator.__name__, RunRecorder.__name__]},
			'common_pitfalls': ['Never include recorder-owned keys (' + ', '.join(_OWNED_KEYS) + ') in the record-experiment input JSON.', 'plan must reference the immutable Evidence/Experiments/Plans/<plan-digest>/plan.json path emitted by prepare-experiment and loaded by PlanLoader.', 'Verified/refuted runs require fresh observations or native actions timestamped strictly after plan.prepared_at and matching preregistered conditions.', 'Artifact sha256, bytes, and source_observation_sha256 are computed by ArtifactIngestor during record-experiment from saved collector observations or project files.', 'Unverified or unavailable runs must include a non-empty limitation string.'],
			'minimal_example': {'plan': 'Evidence/Experiments/Plans/<plan-digest>/plan.json', 'plan_sha256': '<64-hex-plan-sha256>', 'status': 'unavailable', 'conditions': {'session': {'mode': 'unknown'}}, 'actual_steps': [], 'artifacts': [], 'actual_result': 'Target endpoint timed out before returning content.', 'limitation': 'Target endpoint was unavailable; content claim remains unverified.'},
		}
	# 2026-12-08 "Expand SchemaHelp facade to eight workflow topics and align review template": https://github.com/dmitry-ai/harness/issues/638
	# @used-by :meth:`SchemaHelp.payload()`
	def __question(self) -> dict:
		from Df.Harness.Experiment.RequirementValidator import METHODS, RequirementValidator
		from Df.Harness.Workflow.QuestionAdder import QuestionAdder
		from inspect import signature as inspect_sig
		adder_params = [p for p in inspect_sig(QuestionAdder.__init__).parameters if p not in ('self', 'root', 'update_fn')]
		return {
			'valid': True,
			'topic': 'question',
			'schema_version': 1,
			# 2026-12-10 "Fix IntakeIndexer DOC-4 formatting and add audited QuestionRefresher lifecycle recovery": https://github.com/dmitry-ai/harness/issues/654
			'commands': ['harness.py question-add <project> --spec <question.json> [--supersedes <Q-ID>] [--consume-input]', 'harness.py question-claim <project> <Q-ID> --owner <owner>', 'harness.py question-refresh <project> <Q-ID> --reason <text>', 'harness.py question-search <project> <Q-ID> --owner <owner> --query <text> [--useful] [--method-change <text>]', 'harness.py question-handoff <project> <Q-ID> --previous-owner <old> --new-owner <new> --reason <text>'],
			'required_fields': {'question_spec': ['id', 'question', 'impact', 'done_when', 'inputs', 'outputs', 'requirements'], 'adder_params': adder_params, 'requirement_item': ['id', 'claim', 'property', 'method', 'scope.objects', 'conditions', 'expected', 'falsification', 'discriminating_test', 'completion_criterion', 'alternatives', 'assertions']},
			'enums': {'id_pattern': '^[A-Z][A-Z0-9-]*$', 'lifecycle_statuses': ['pending', 'running', 'complete', 'gap', 'superseded'], 'requirement_methods': list(METHODS), 'validator_owners': [QuestionAdder.__name__, RequirementValidator.__name__]},
			'common_pitfalls': ['CLI subcommand is question-add (backed by QuestionAdder / add_question); outputs must stay under \ua616/ and must never target \ua616/data/workflow*.', 'id must match ^[A-Z][A-Z0-9-]*$ and must not already exist in workflow.json questions.', 'inputs must be non-empty existing project files hashed at add time; modifying an input later invalidates question-finish.', 'requirements must be a non-empty list passing schema-help experiment (RequirementValidator).'],
			'minimal_example': {'id': 'Q-CONTENT-1', 'question': 'Inspect target page markup for Product JSON-LD.', 'impact': 'Determines whether structured data is emitted in raw HTML.', 'done_when': 'Saved HTTP observation or explicit unavailability gap recorded.', 'inputs': ['\ua616/project.json'], 'outputs': ['\ua616/KB/Evidence/q-content-1-report.json'], 'requirements': [{'id': 'EXP-1', 'claim': 'Target page exposes Product JSON-LD.', 'property': 'markup', 'method': 'http', 'scope': {'objects': ['https://example.com/product']}, 'conditions': {'session': {'mode': 'unknown'}}, 'expected': 'JSON-LD script contains Product type.', 'falsification': 'No Product type appears in fetched HTML.', 'discriminating_test': 'Inspect extracted JSON-LD @type.', 'completion_criterion': 'Saved HTTP observation inspected.', 'alternatives': ['Markup injected only after client JS.'], 'assertions': [{'id': 'A-1', 'artifact_id': 'page_html', 'locator': {'type': 'text', 'value': 'Product'}, 'operator': 'contains', 'expected': 'Product', 'disconfirming': {'operator': 'equals', 'expected': ''}}]}]},
		}
	# 2026-12-08 "Expand SchemaHelp facade to eight workflow topics and align review template": https://github.com/dmitry-ai/harness/issues/638
	# @used-by :meth:`SchemaHelp.payload()`
	def __question_finish(self) -> dict:
		from Df.Harness.Experiment import ResultValidator as result_mod
		from Df.Harness.Workflow.QuestionFinisher import QuestionFinisher
		from inspect import signature as inspect_sig
		finisher_params = [p for p in inspect_sig(QuestionFinisher.__init__).parameters if p not in ('self', 'root', 'update_fn')]
		return {
			'valid': True,
			'topic': 'question-finish',
			'schema_version': 1,
			'commands': ['harness.py question-finish <project> <Q-ID> --owner <owner> --output <rel-path> [--gap <text>] --results <results.json|->'],
			'required_fields': {'cli_args': ['id', '--owner', '--output (repeatable; subset of declared allowed_outputs)', '--results (JSON array file or -)', '--gap (required when any result status is unverified or unavailable)'], 'finisher_params': finisher_params, 'result_item': ['requirement_id', 'experiment', 'experiment_sha256', 'status'], 'result_item_conditional': ['limitation (required when status is unverified or unavailable)']},
			'enums': {'final_question_status': ['complete', 'gap'], 'required_prior_status': ['running'], 'result_statuses': list(result_mod.STATUSES), 'validator_owners': [QuestionFinisher.__name__, result_mod.ResultValidator.__name__]},
			'common_pitfalls': ['CLI subcommand is question-finish (backed by QuestionFinisher / finish_question); claim the question first with question-claim so status is running and owner matches.', 'Every --output must be in the exact allowed_outputs declared at question-add, and all question inputs must retain their original SHA-256 hashes.', 'Every declared requirement needs exactly one result item in --results matching the immutable experiment.json SHA-256, requirement_sha256, and status from record-experiment.', 'Any unverified or unavailable result requires both result.limitation and a non-empty --gap argument on question-finish.'],
			'minimal_example': {'cli_args': {'id': 'Q-CONTENT-1', 'owner': 'native-worker', 'outputs': ['\ua616/KB/Evidence/q-content-1-report.json'], 'gap': 'Target endpoint unavailable; content claim remains unverified.'}, 'results_payload': [{'requirement_id': 'EXP-1', 'experiment': 'Evidence/Experiments/<run-digest>/experiment.json', 'experiment_sha256': '<64-hex-experiment-sha256>', 'status': 'unavailable', 'limitation': 'Target endpoint unavailable; content claim remains unverified.'}]},
		}
	# 2026-12-08 "Expand SchemaHelp facade to eight workflow topics and align review template": https://github.com/dmitry-ai/harness/issues/638
	# @used-by :meth:`SchemaHelp.payload()`
	def __review(self) -> dict:
		from Df.Harness.Review.ReportContract import REPORT_CONTRACT, REVIEW_SCHEMA, SCOPES, TASK_FLAGS
		disproved_ex = dict(zip(REPORT_CONTRACT['disproved_claim_fields'], ('<claim-id>', '<verbatim excerpt from candidate response>', '<Tier-0 project-relative source path>', '<verbatim contradicting quote from Tier-0 source>', '<why the Tier-0 source disproves the claim>')))
		finding_ex = dict(zip(REPORT_CONTRACT['finding_fields'], ('<unique-finding-id>', ['<claim-id>'], ' | '.join(REPORT_CONTRACT['severity_options']), '<concrete falsification or defect description>', ' | '.join(REPORT_CONTRACT['finding_required']['status_options']))))
		return {
			'valid': True,
			'topic': 'review',
			'schema_version': REVIEW_SCHEMA,
			'commands': ['harness.py prepare-review <project> --parent <uuid> --spec <spec.json> --response-file <resp.md>', 'harness.py review-input <project> --package <pkg-json>', 'harness.py native-review-proof <project> --parent <uuid> --reviewer <child-uuid> [--wait-timeout 60]', 'harness.py record-review <project> --parent <uuid> --reviewer <child-uuid> --report <report.json> --native-evidence <proof.json>'],
			'required_fields': {'falsifier_report': list(REPORT_CONTRACT['falsifier_required_top_level_fields']), 'standard_report': list(REPORT_CONTRACT['required_top_level_fields']), 'claim_review': list(REPORT_CONTRACT['claim_review_fields']), 'disproved_claim': list(REPORT_CONTRACT['disproved_claim_fields']), 'finding': list(REPORT_CONTRACT['finding_fields']), 'test_alignment': list(REPORT_CONTRACT['test_alignment_fields'])},
			'enums': {'result': list(REPORT_CONTRACT['result_options']), 'review_mode': ['falsifier', 'standard'], 'outcome': list(REPORT_CONTRACT['outcome_options']), 'relationship': list(REPORT_CONTRACT['relationship_options']), 'severity': list(REPORT_CONTRACT['severity_options']), 'finding_status': list(REPORT_CONTRACT['finding_required']['status_options']), 'scope': list(SCOPES), 'task_flags': sorted(TASK_FLAGS)},
			'common_pitfalls': ['Copy test_alignment.target_claim verbatim from review-input claim_targets[claim_id] without paraphrasing.', 'Return the JSON verdict once in the final native PLANNER_RESPONSE message; never duplicate full JSON via send_message.', 'Include top-level summary and keep reviewer prompts neutral (list both approved and needs_changes plus finding object fields instead of a single verdict or empty findings array).', 'Default significant /upwork-init audits to one adversarial falsifier reviewer; escalate to 2 only on findings/needs_changes.'],
			'minimal_example': {'schema_version': REVIEW_SCHEMA, 'review_mode': 'falsifier', 'package': '<package-rel-path>', 'package_sha256': '<64-hex>', 'scope': list(SCOPES), 'result': ' | '.join(REPORT_CONTRACT['result_options']), 'summary': '<concise factual verdict summary>', 'disproved_claims': [disproved_ex], 'findings': [finding_ex]},
			'report_contract': dict(REPORT_CONTRACT),
		}
	# 2026-12-08 "Expand SchemaHelp facade to eight workflow topics and align review template": https://github.com/dmitry-ai/harness/issues/638
	# @used-by :meth:`SchemaHelp.payload()`
	def __stage(self) -> dict:
		from Df.Harness.Workflow.StageCompleter import STAGES, StageCompleter
		from Df.Harness.Workflow.StageEngine import StageEngine
		from inspect import signature as inspect_sig
		engine_params = [p for p in inspect_sig(StageEngine.complete_stage).parameters if 'self' != p]
		return {
			'valid': True,
			'topic': 'stage',
			'schema_version': 1,
			'commands': ['harness.py stage <project> <stage> --input <rel-path> --output <rel-path> [--note <text>]', 'harness.py status <project>'],
			'required_fields': {'cli_args': ['stage', '--input (repeatable; existing project files)', '--output (repeatable; existing project files)', '--note (required for kb_review)'], 'engine_params': engine_params, 'forbidden_proof_paths': ['\ua616/data/workflow.json', '\ua616/data/rendered.json', '\ua616/KB/Progress.md'], 'stage_prerequisites': {'identity_init': 'Native project/folder registration complete.', 'research': 'All research questions complete or gap with current input/output hashes.', 'analysis': 'Valid schema 3 \ua616/KB/Analysis.json in --output and clean check-project.', 'review': 'Current review authorization and clean check-project.', 'kb_review': 'Non-empty --note, current review authorization, and clean check-project.', 'finalize': 'Prepared journal outputs, clean drift guard, current review approval, and clean check-project.'}},
			'enums': {'stages': list(STAGES), 'stage_statuses': ['pending', 'complete', 'stale'], 'validator_owners': [StageEngine.__name__, StageCompleter.__name__]},
			'common_pitfalls': ['CLI subcommand is stage (backed by StageEngine.complete_stage / StageCompleter); all preceding stages in STAGES must be complete first.', 'Generated workflow/navigation state (\ua616/data/workflow.json, \ua616/data/rendered.json, \ua616/KB/Progress.md) cannot serve as --input or --output proof.', 'Completing an earlier stage automatically marks all downstream stage receipts stale.', 'analysis requires \ua616/KB/Analysis.json in --output; kb_review requires a non-empty --note.'],
			'minimal_example': {'stage': 'analysis', 'inputs': ['\ua616/project.json'], 'outputs': ['\ua616/KB/Analysis.json'], 'note': 'Validated schema 3 Analysis.json and clean check-project.'},
		}
	# 2026-12-08 "Expand SchemaHelp facade to eight workflow topics and align review template": https://github.com/dmitry-ai/harness/issues/638
	# @used-by :func:`agent_tools.schema_help.schema_help_payload()`
	# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_05_schema_help_blocked_report_example_roundtrips_with_doc5_requirement()`
	# @used-by :meth:`test_blocked_report_policy_and_review3_guard.BlockedReportPolicyAndReview3GuardTests.test_06_f1_to_f5_leading_trailing_h1_standalone_cont_schema_doc5_and_same_conv_orphans()`
	# @used-by :meth:`test_df_harness_s11_wave2a.DfHarnessS11Wave2aTests.test_schema_help_classes()`
	# @used-by :meth:`test_df_harness_s11_wave2a.DfHarnessS11Wave2aTests.test_z_project_sync_and_schema_paths()`
	# @used-by :meth:`test_intake_doc4_and_question_recovery.QuestionRecoveryTests.test_04_f1_to_f6_marker_spoof_crlf_reclaim_cycle_running_supersede_and_cli_parity()`
	# @used-by :meth:`test_schema_help_facade.SchemaHelpFacadeTests.test_01_topics_cli_choices_and_lazy_startup_isolation()`
	# @used-by :meth:`test_schema_help_facade.SchemaHelpFacadeTests.test_03_review_topic_leaf_import_isolation_and_prompt_bias_zero()`
	# @used-by :meth:`test_schema_help_facade.SchemaHelpFacadeTests.test_04_blocked_report_topic_matches_owner_and_roundtrips()`
	# @used-by :meth:`test_schema_help_facade.SchemaHelpFacadeTests.test_05_experiment_run_and_question_topics_match_owners()`
	# @used-by :meth:`test_schema_help_facade.SchemaHelpFacadeTests.test_06_question_finish_and_stage_topics_match_owners()`
	# @used-by :meth:`test_upwork_workflow_roundtrip_and_cold_budget.UpworkWorkflowRoundtripAndColdBudgetTests.test_01_producer_consumer_roundtrip_review_contracts_and_validator()`
	def payload(self) -> dict:
		builders = {'analysis': self.__analysis, 'blocked-report': self.__blocked_report, 'experiment': self.__experiment, 'experiment-run': self.__experiment_run, 'question': self.__question, 'question-finish': self.__question_finish, 'review': self.__review, 'stage': self.__stage}
		builder = builders.get(self.__topic)
		if None is builder:
			raise ValueError('Supported schema-help topics: ' + ', '.join(self.TOPICS))
		return builder()