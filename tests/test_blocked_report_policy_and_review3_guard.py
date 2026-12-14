# 2026-12-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-10 "Implement BlockedReportPolicySpecification for pre-finalize DOC-5 and REVIEW-3 integrity": https://github.com/dmitry-ai/harness/issues/656
from __future__ import annotations
from pathlib import Path
from typing import override
import json
import os
import sqlite3
import sys
import time
import unittest
import uuid
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
TESTS = WT_ROOT / 'tests'
for p in (SCRIPTS, TESTS):
	if str(p) not in sys.path:
		sys.path.insert(0, str(p))
from Df.Harness.Analysis.SchemaHelp import SchemaHelp
from Df.Harness.lib import blocked_report_ops as bops
from agent_tools import completion, workflow as flow
from agent_tools.path_registry import project_paths
from test_analysis_workflow import ProjectCase
from test_blocked_report_hygiene_and_doc5_m2 import DOC5_HARNESS_BLOCKER
from test_continuation_binding import wire
MIXED_DOC5_PART2 = (
	'# \U0001d678\U0001d678. \u041d\u043e\u0432\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n\n'
	'## 1. \u0411\u043b\u043e\u043a\u0438\u0440\u043e\u0432\u043a\u0430 `stage research`\n\n'
	'### 1.1. \u041c\u0435\u0442\u0430\u0434\u0430\u043d\u043d\u044b\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n\n'
	'```json\n{\n\t"Time": "2026-12-10 01:00:00 UTC+3",\n\t"Issue": null,\n\t"Project": {\n\t\t"Name": "Demo",\n\t\t"Path": "demo"\n\t}\n}\n```\n\n'
	'### 1.2. \u041e\u043f\u0438\u0441\u0430\u043d\u0438\u0435 \u043f\u0440\u043e\u0431\u043b\u0435\u043c\u044b\n\n'
	'\u041a\u043e\u043c\u0430\u043d\u0434\u0430 `stage research` \u0437\u0430\u0431\u043b\u043e\u043a\u0438\u0440\u043e\u0432\u0430\u043d\u0430 \u0438\u0437-\u0437\u0430 \u0440\u0430\u0441\u0445\u043e\u0436\u0434\u0435\u043d\u0438\u044f \u0445\u0435\u0448\u0430 ([continuation.md](\ua616/data/continuation.md)).  \n\n'
	'### 1.3. \u0410\u043d\u0430\u043b\u0438\u0437 \u043f\u0435\u0440\u0432\u043e\u043f\u0440\u0438\u0447\u0438\u043d\n\n'
	'#### 1.3.1. H-1: \u0420\u0430\u0441\u0445\u043e\u0436\u0434\u0435\u043d\u0438\u0435 \u0445\u0435\u0448\u0430 \u0438\u043d\u0434\u0435\u043a\u0441\u0430\n\n'
	# 2026-12-14 "Implement typed epistemic and Pareto candidate admissibility core": https://github.com/dmitry-ai/harness/issues/720
	'- **\u0421\u0442\u0430\u0442\u0443\u0441:** hypothesis  \n'
	'- **\u0421\u0443\u0442\u044c:** \u0413\u0435\u043d\u0435\u0440\u0430\u0442\u043e\u0440 \u043d\u0430\u0440\u0443\u0448\u0438\u043b `DOC-4` ([continuation.md](\ua616/data/continuation.md)).  \n'
	'- **\u0414\u043e\u0432\u043e\u0434\u044b \u0437\u0430:** \u0412\u043e\u0441\u043f\u0440\u043e\u0438\u0437\u0432\u0435\u0434\u0435\u043d\u043e \u043d\u0430 \u043f\u0440\u043e\u0435\u043a\u0442\u0435.  \n'
	'- **\u0414\u043e\u0432\u043e\u0434\u044b \u043f\u0440\u043e\u0442\u0438\u0432:** \u041a\u043e\u043d\u0442\u0440\u0441\u0432\u0438\u0434\u0435\u0442\u0435\u043b\u044c\u0441\u0442\u0432 \u043d\u0435 \u043d\u0430\u0439\u0434\u0435\u043d\u043e.  \n'
	'- **\u041f\u0440\u043e\u0432\u0435\u0440\u043a\u0430 \u0434\u043b\u044f \u0432\u0435\u0440\u0438\u0444\u0438\u043a\u0430\u0446\u0438\u0438:** \u0421\u0432\u0435\u0440\u0438\u0442\u044c \u0432\u044b\u0432\u043e\u0434 \u0433\u0435\u043d\u0435\u0440\u0430\u0442\u043e\u0440\u0430 \u0441 \u0445\u0435\u0448\u0435\u043c \u0438\u043d\u0434\u0435\u043a\u0441\u0430.  \n'
	'- **\u041e\u0446\u0435\u043d\u043a\u0430:** 70% (\u043f\u0440\u044f\u043c\u043e\u0435 \u0432\u043e\u0441\u043f\u0440\u043e\u0438\u0437\u0432\u0435\u0434\u0435\u043d\u0438\u0435).  \n\n'
	'#### 1.3.2. H-2: \u0412\u043d\u0435\u0448\u043d\u044f\u044f \u043f\u0440\u0430\u0432\u043a\u0430 \u0438\u043d\u0434\u0435\u043a\u0441\u0430\n\n'
	'- **\u0421\u0442\u0430\u0442\u0443\u0441:** unverified_check  \n'
	'- **\u0421\u0443\u0442\u044c:** \u0424\u0430\u0439\u043b \u0438\u0437\u043c\u0435\u043d\u0451\u043d \u0432\u043d\u0435 \u0433\u0435\u043d\u0435\u0440\u0430\u0442\u043e\u0440\u0430 ([continuation.md](\ua616/data/continuation.md)).  \n'
	'- **\u0414\u043e\u0432\u043e\u0434\u044b \u0437\u0430:** \u0425\u0435\u0448 \u0438\u0437\u043c\u0435\u043d\u0438\u043b\u0441\u044f.  \n'
	'- **\u0414\u043e\u0432\u043e\u0434\u044b \u043f\u0440\u043e\u0442\u0438\u0432:** \u0418\u0437\u043c\u0435\u043d\u0435\u043d\u0430 \u0442\u043e\u043b\u044c\u043a\u043e \u0441\u0442\u0440\u043e\u043a\u0430 4.  \n'
	'- **\u041f\u0440\u043e\u0432\u0435\u0440\u043a\u0430 \u0434\u043b\u044f \u0432\u0435\u0440\u0438\u0444\u0438\u043a\u0430\u0446\u0438\u0438:** \u041f\u0440\u043e\u0432\u0435\u0440\u0438\u0442\u044c \u0432\u0440\u0435\u043c\u044f \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u044f \u0438 \u0436\u0443\u0440\u043d\u0430\u043b \u0437\u0430\u043f\u0438\u0441\u0435\u0439 \u0444\u0430\u0439\u043b\u0430.  \n'
	'- **\u041e\u0446\u0435\u043d\u043a\u0430:** 30% (\u0430\u043b\u044c\u0442\u0435\u0440\u043d\u0430\u0442\u0438\u0432\u043d\u0430\u044f \u0432\u0435\u0440\u0441\u0438\u044f).  \n\n'
	'### 1.4. \u0412\u0438\u043d\u043e\u0432\u043d\u0438\u043a, \u0442\u0435\u0441\u0442\u044b \u0438 \u0416\u0443\u0440\u043d\u0430\u043b\n\n'
	'\u0412\u0438\u043d\u043e\u0432\u043d\u0438\u043a \u2014 \u0433\u0435\u043d\u0435\u0440\u0430\u0442\u043e\u0440; \u0442\u0435\u0441\u0442\u044b \u043d\u0435 \u043f\u0440\u043e\u0432\u0435\u0440\u044f\u043b\u0438 `DOC-4`; \u0416\u0443\u0440\u043d\u0430\u043b `\ua66e` \u0432\u0435\u0434\u0451\u0442\u0441\u044f \u043a\u043e\u0440\u0440\u0435\u043a\u0442\u043d\u043e.  \n\n'
	'### 1.5. \u0420\u0435\u0448\u0435\u043d\u0438\u044f\n\n'
	'#### 1.5.1. M-1: \u0414\u043e\u0431\u0430\u0432\u0438\u0442\u044c `question-refresh`\n\n'
	'- **\u0421\u0442\u0430\u0442\u0443\u0441:** selected  \n'
	'- **\u0420\u0435\u0436\u0438\u043c:** single_canonical_fix  \n'
	'- **\u0426\u0435\u043b\u0435\u0432\u0430\u044f \u043f\u0440\u0438\u0447\u0438\u043d\u0430:** H-1, H-2  \n'
	'- **\u041f\u043e\u0447\u0435\u043c\u0443 \u0431\u0435\u0437 \u0440\u0430\u0437\u0432\u0438\u043b\u043a\u0438:** \u0410\u0442\u043e\u043c\u0430\u0440\u043d\u044b\u0439 \u043f\u0435\u0440\u0435\u0441\u0447\u0451\u0442 \u0445\u0435\u0448\u0430 \u0438 \u043f\u043e\u0447\u0438\u043d\u043a\u0430 \u0433\u0435\u043d\u0435\u0440\u0430\u0442\u043e\u0440\u0430 \u043e\u0434\u043d\u043e\u0432\u0440\u0435\u043c\u0435\u043d\u043d\u043e \u0437\u0430\u043a\u0440\u044b\u0432\u0430\u044e\u0442 \u043e\u0431\u0435 \u043f\u0440\u0438\u0447\u0438\u043d\u044b.  \n'
	'- **\u0421\u0443\u0442\u044c:** \u041e\u0431\u043d\u043e\u0432\u0438\u0442\u044c \u0433\u0435\u043d\u0435\u0440\u0430\u0442\u043e\u0440 \u0438 \u0434\u043e\u0431\u0430\u0432\u0438\u0442\u044c \u043a\u043e\u043c\u0430\u043d\u0434\u0443.  \n'
	'- **\u0414\u043e\u0432\u043e\u0434\u044b \u0437\u0430:** \u0421\u043e\u0445\u0440\u0430\u043d\u044f\u0435\u0442 \u0430\u0443\u0434\u0438\u0442.  \n'
	'- **\u0414\u043e\u0432\u043e\u0434\u044b \u043f\u0440\u043e\u0442\u0438\u0432:** \u0422\u0440\u0435\u0431\u0443\u0435\u0442 \u0442\u0435\u0441\u0442\u043e\u0432.  \n'
	'- **\u041e\u0446\u0435\u043d\u043a\u0430:** 95% (\u043d\u0430\u0434\u0451\u0436\u043d\u043e\u0441\u0442\u044c).  \n\n'
	'### 1.6. \u041f\u043b\u0430\u043d\n\n'
	'\u0418\u0441\u043f\u0440\u0430\u0432\u0438\u0442\u044c \u0433\u0435\u043d\u0435\u0440\u0430\u0442\u043e\u0440 \u0438 \u043f\u0440\u043e\u0432\u0435\u0440\u0438\u0442\u044c \u0442\u0435\u0441\u0442\u0430\u043c\u0438.  \n'
)
class BlockedReportPolicyAndReview3GuardTests(ProjectCase):
	# @used-by :mod:`unittest`
	# @see :meth:`test_analysis_workflow.ProjectCase.setUp()`
	@override
	def setUp(self) -> None:
		super().setUp()
		self.valid_review_analysis()
		self.home = self.root / 'ag-home'
		self.backend = self.home / '.gemini/antigravity'
		(self.backend / 'conversations').mkdir(parents=True)
		self.cid = str(uuid.uuid4())
		self.job_id = flow.load(self.project)['job_id']
		self.req_text = f'/upwork-init https://www.upwork.com/jobs/{self.job_id}'
		conn_s = sqlite3.connect(self.backend / 'conversation_summaries.db')
		try:
			conn_s.execute('CREATE TABLE conversation_summaries(conversation_id TEXT,parent_conversation_id TEXT,agent_name TEXT,workspace_uris TEXT)')
			conn_s.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?)', (self.cid, '', '', json.dumps([self.project.as_uri()])))
			conn_s.commit()
		finally:
			conn_s.close()
		conn_c = sqlite3.connect(self.backend / 'conversations' / f'{self.cid}.db')
		try:
			conn_c.execute('CREATE TABLE steps(idx INTEGER,step_type INTEGER,status INTEGER,step_format INTEGER,step_payload BLOB,metadata BLOB)')
			conn_c.execute('INSERT INTO steps VALUES(0,14,3,0,?,NULL)', (wire(19, wire(2, self.req_text.encode('utf-8'))),))
			conn_c.commit()
		finally:
			conn_c.close()
		log = self.backend / 'brain' / self.cid / '.system_generated/logs/transcript_full.jsonl'
		log.parent.mkdir(parents=True, exist_ok=True)
		log.write_text(json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': self.req_text}) + '\n', encoding='utf-8')
		flow.adopt_requests(self.project, self.cid, backend=self.backend, platform='antigravity')
		self.put_project('\ua616/data/continuation.md', '# Active Blocker\n\n\u0411\u043b\u043e\u043a\u0435\u0440: \u043e\u0448\u0438\u0431\u043a\u0430 \u0432\u0430\u043b\u0438\u0434\u0430\u0446\u0438\u0438 \u044d\u0442\u0430\u043f\u0430 research.\n\u0421\u043b\u0435\u0434\u0443\u044e\u0449\u0438\u0439 \u0448\u0430\u0433: \u0438\u0441\u043f\u0440\u0430\u0432\u0438\u0442\u044c \u0431\u043b\u043e\u043a\u0435\u0440.\n')
	# @used-by :mod:`unittest`
	def test_01_workflow_blocked_report_rejects_plain_non_doc5_response_like_step5(self) -> None:
		pp = project_paths(self.project)
		plain_step5 = '# 1. \u041e\u0442\u0432\u0435\u0442 \u043f\u043e \u0441\u0430\u0439\u0442\u0443\n\n\u0421\u0430\u0439\u0442 \u0440\u0430\u0431\u043e\u0442\u0430\u0435\u0442 \u043d\u0430 WordPress \u0438 WooCommerce.  \n'
		errs = bops.dfh_blocked_report_issues(pp, plain_step5, workflow_exists=True, is_finalized=False)
		self.assertTrue(any(('DOC-5' in e for e in errs)), errs)
		chk_bad = completion.check_answer(self.project, plain_step5, self.cid, platform='antigravity', backend=self.backend, blocked_report=True)
		self.assertFalse(chk_bad['valid'])
		clean_mixed = '# \U0001d678. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\n\n## 1. \u0421\u0442\u0430\u0442\u0443\u0441 \u0440\u0430\u0431\u043e\u0442\u044b\n\n\u0412\u044b\u043f\u043e\u043b\u043d\u0435\u043d \u0441\u0431\u043e\u0440 \u043f\u0435\u0440\u0432\u0438\u0447\u043d\u044b\u0445 \u0430\u0440\u0442\u0435\u0444\u0430\u043a\u0442\u043e\u0432, \u0437\u0430\u0442\u0435\u043c \u0432\u043e\u0437\u043d\u0438\u043a \u0431\u043b\u043e\u043a\u0435\u0440.  \n\n' + MIXED_DOC5_PART2
		self.assertEqual([], bops.dfh_blocked_report_issues(pp, clean_mixed, workflow_exists=True, is_finalized=False))
		self.assertEqual([], bops.dfh_blocked_report_issues(pp, DOC5_HARNESS_BLOCKER, workflow_exists=True, is_finalized=False))
	# @used-by :mod:`unittest`
	def test_02_continuation_freshness_rejects_stale_prior_turn_and_archived_only_continuation(self) -> None:
		pp = project_paths(self.project)
		self.put_project('\ua616/data/continuation.md', '# Continuation\n\n## Completed\n\nResolved old blocker error from step 1.\n\n## Next Steps\n\nContinue normal work.\n')
		archived_errs = bops.dfh_blocked_report_issues(pp, DOC5_HARNESS_BLOCKER, workflow_exists=True, is_finalized=False)
		self.assertTrue(any(('continuation.md' in e for e in archived_errs)), archived_errs)
		self.put_project('\ua616/data/continuation.md', '# Active Blocker\n\n\u0411\u043b\u043e\u043a\u0435\u0440: \u043e\u0448\u0438\u0431\u043a\u0430 \u044d\u0442\u0430\u043f\u0430 research.\n')
		old_ts = time.time() - 600.0
		os.utime(pp.continuation_md, (old_ts, old_ts))
		stale_errs = bops.dfh_blocked_report_issues(pp, DOC5_HARNESS_BLOCKER, workflow_exists=True, is_finalized=False)
		self.assertTrue(any(('stale' in e.lower() or 'continuation.md' in e for e in stale_errs)), stale_errs)
		now_ts = time.time()
		os.utime(pp.continuation_md, (now_ts, now_ts))
		self.assertEqual([], bops.dfh_blocked_report_issues(pp, DOC5_HARNESS_BLOCKER, workflow_exists=True, is_finalized=False))
	# @used-by :mod:`unittest`
	def test_03_review3_structural_guard_blocks_renamed_hypotheses_and_probs_in_part1_while_allowing_part2(self) -> None:
		pp = project_paths(self.project)
		smuggled_step6 = (
			'# \U0001d678. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\n\n'
			'## 1. \u0412\u0435\u0440\u0441\u0438\u0438 \u043f\u043e \u0441\u0430\u0439\u0442\u0443 \u043a\u043b\u0438\u0435\u043d\u0442\u0430\n\n'
			'### 1.1. \u0413\u0438\u043f\u043e\u0442\u0435\u0437\u0430 1: \u041e\u0448\u0438\u0431\u043a\u0430 \u0442\u0435\u043c\u044b\n\n'
			'- **\u0414\u043e\u0432\u043e\u0434\u044b \u0437\u0430:** \u0412\u0438\u0434\u043d\u043e \u0432 \u0432\u0451\u0440\u0441\u0442\u043a\u0435.  \n'
			'- **\u0414\u043e\u0432\u043e\u0434\u044b \u043f\u0440\u043e\u0442\u0438\u0432:** \u041d\u0435\u0442 \u0434\u043e\u0441\u0442\u0443\u043f\u0430 \u043a \u0430\u0434\u043c\u0438\u043d\u043a\u0435.  \n'
			'- **\u042d\u043a\u0441\u043f\u0435\u0440\u0442\u043d\u0430\u044f \u043f\u0440\u0430\u0432\u0434\u043e\u043f\u043e\u0434\u043e\u0431\u043d\u043e\u0441\u0442\u044c:** 85%.  \n\n'
			+ MIXED_DOC5_PART2
		)
		errs_s6 = bops.dfh_blocked_report_issues(pp, smuggled_step6, workflow_exists=True, is_finalized=False)
		self.assertTrue(any(('REVIEW-3' in e for e in errs_s6)), errs_s6)
		smuggled_step1 = (
			'# \U0001d678. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\n\n'
			'## 1. \u041f\u0440\u0435\u0434\u0432\u0430\u0440\u0438\u0442\u0435\u043b\u044c\u043d\u0430\u044f \u043e\u0446\u0435\u043d\u043a\u0430\n\n'
			'\u042d\u043a\u0441\u043f\u0435\u0440\u0442\u043d\u0430\u044f \u043f\u0440\u0430\u0432\u0434\u043e\u043f\u043e\u0434\u043e\u0431\u043d\u043e\u0441\u0442\u044c \u043f\u0440\u0438\u0447\u0438\u043d\u044b \u0441\u043e\u0441\u0442\u0430\u0432\u043b\u044f\u0435\u0442 75%.  \n\n'
			+ MIXED_DOC5_PART2
		)
		errs_s1 = bops.dfh_blocked_report_issues(pp, smuggled_step1, workflow_exists=True, is_finalized=False)
		self.assertTrue(any(('REVIEW-3' in e for e in errs_s1)), errs_s1)
		smuggled_generic_p1 = (
			'# \U0001d678. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\n\n'
			'## 1. \u0421\u0442\u0430\u0442\u0443\u0441\n\n'
			'\u041f\u0440\u0438\u0447\u0438\u043d\u0430 H-1 \u0438 \u0441\u043f\u043e\u0441\u043e\u0431 M-1 \u0432 \u043f\u0435\u0440\u0432\u043e\u0439 \u0447\u0430\u0441\u0442\u0438.  \n\n'
			+ MIXED_DOC5_PART2
		)
		errs_gp1 = bops.dfh_blocked_report_issues(pp, smuggled_generic_p1, workflow_exists=True, is_finalized=False)
		self.assertTrue(any(('REVIEW-3' in e for e in errs_gp1)), errs_gp1)
	# @used-by :mod:`unittest`
	def test_04_blocked_report_emits_workflow_adoption_diagnostics_for_orphaned_and_unadopted_requests(self) -> None:
		flow.update(self.project, {'action': 'seed_orphan'}, lambda st: st['requests'].append({'id': 'orphan-req-1', 'native_conversation_id': str(uuid.uuid4()), 'text': 'old', 'response_prepared': None}))
		now_ts = time.time() + 5.0
		os.utime(project_paths(self.project).continuation_md, (now_ts, now_ts))
		res = completion.prepare(self.project, DOC5_HARNESS_BLOCKER, self.cid, platform='antigravity', backend=self.backend, blocked_report=True)
		self.assertTrue(res['ready'])
		state_file = project_paths(self.project).turns_dir / f"{res['turn_key']}.json"
		saved = json.loads(state_file.read_text(encoding='utf-8'))
		diag = saved.get('blocked_workflow_adoption_diagnostics')
		self.assertIsInstance(diag, dict, saved)
		self.assertIn('orphan-req-1', diag['orphaned_unprepared_request_ids'])
		self.assertEqual([], diag['unadopted_current_request_ids'])
	# @used-by :mod:`unittest`
	def test_05_schema_help_blocked_report_example_roundtrips_with_doc5_requirement(self) -> None:
		pp = project_paths(self.project)
		ex = SchemaHelp('blocked-report').payload()['minimal_example']
		self.put_project('\ua616/data/continuation.md', ex['continuation_markdown'])
		now_ts = time.time() + 5.0
		os.utime(pp.continuation_md, (now_ts, now_ts))
		self.assertEqual([], bops.dfh_blocked_report_issues(pp, ex['response_markdown'], workflow_exists=True, is_finalized=False))
	# @used-by :mod:`unittest`
	def test_06_f1_to_f5_leading_trailing_h1_standalone_cont_schema_doc5_and_same_conv_orphans(self) -> None:
		from Df.Harness.Completion.BlockedReportPolicySpecification import BlockedReportPolicySpecification
		from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
		from agent_tools import blocked_report
		import tempfile
		pp = project_paths(self.project)
		smuggled_client_h1 = '# V. \u041f\u0440\u0435\u0434\u0432\u0430\u0440\u0438\u0442\u0435\u043b\u044c\u043d\u044b\u0439 \u0430\u043d\u0430\u043b\u0438\u0437 \u0441\u0430\u0439\u0442\u0430\n\n## 1. \u0413\u0438\u043f\u043e\u0442\u0435\u0437\u0430 1\n\n- \u0414\u043e\u0432\u043e\u0434\u044b \u0437\u0430: A.  \n- \u0414\u043e\u0432\u043e\u0434\u044b \u043f\u0440\u043e\u0442\u0438\u0432: B.  \n- \u042d\u043a\u0441\u043f\u0435\u0440\u0442\u043d\u0430\u044f \u043f\u0440\u0430\u0432\u0434\u043e\u043f\u043e\u0434\u043e\u0431\u043d\u043e\u0441\u0442\u044c: 85%.  \n'
		lead_errs = bops.dfh_blocked_report_issues(pp, smuggled_client_h1 + '\n' + DOC5_HARNESS_BLOCKER, workflow_exists=True, is_finalized=False)
		self.assertTrue(any(('REVIEW-3' in e for e in lead_errs)), lead_errs)
		trail_errs = bops.dfh_blocked_report_issues(pp, DOC5_HARNESS_BLOCKER + '\n' + smuggled_client_h1, workflow_exists=True, is_finalized=False)
		self.assertTrue(any(('REVIEW-3' in e for e in trail_errs)), trail_errs)
		mixed_trail = '# \U0001d678. \u0427\u0442\u043e \u0441\u0434\u0435\u043b\u0430\u043d\u043e\n\n## 1. \u0421\u0442\u0430\u0442\u0443\u0441\n\n\u041e\u043a.  \n\n' + MIXED_DOC5_PART2 + '\n' + smuggled_client_h1
		m_trail_errs = bops.dfh_blocked_report_issues(pp, mixed_trail, workflow_exists=True, is_finalized=False)
		self.assertTrue(any(('REVIEW-3' in e for e in m_trail_errs)), m_trail_errs)
		with tempfile.TemporaryDirectory() as td:
			standalone_cont = Path(td) / 'continuation.md'
			standalone_cont.write_text('# Active Blocker\n\nExternal API returned HTTP 403 error.\n', encoding='utf-8')
			self.assertIsNone(blocked_report._continuation_blocker_issue(standalone_cont))
		pay = SchemaHelp('blocked-report').payload()
		pats = pay['enums']['forbidden_patterns']
		self.assertEqual(BlockedReportPolicySpecification.CLIENT_HYP_HEADING_RE.pattern, pats['client_hypothesis_headings'])
		self.assertEqual(BlockedReportPolicySpecification.FOR_ARG_RE.pattern, pats['arguments_for'])
		self.assertEqual(BlockedReportPolicySpecification.AGAINST_ARG_RE.pattern, pats['arguments_against'])
		self.assertEqual(BlockedReportPolicySpecification.EXPERT_PROB_RE.pattern, pats['expert_probability'])
		self.assertEqual([], DfAnalysisValidator(pay['minimal_example']['response_markdown'], mode='auto').validate(include_scatter_banner=False))
		diag = BlockedReportPolicySpecification.workflow_adoption_diagnostics({'requests': [{'id': 'r-old-same', 'native_conversation_id': self.cid, 'response_prepared': None}, {'id': 'r-none-cid', 'native_conversation_id': None, 'response_prepared': None}, {'id': 'r-cur', 'native_conversation_id': self.cid, 'response_prepared': None}]}, {'r-cur'})
		self.assertEqual(['r-none-cid', 'r-old-same'], diag['orphaned_unprepared_request_ids'])
	# @used-by :mod:`unittest`
	def test_07_complete_stage_and_reply_prepared_invalidate_stale_continuation(self) -> None:
		pp = project_paths(self.project)
		old_ts = time.time() - 60.0
		os.utime(pp.continuation_md, (old_ts, old_ts))
		for action in ('complete_stage', 'reply_prepared'):
			with self.subTest(action=action):
				flow.update(self.project, {'action': action, 'stage': 'capture'}, lambda st: None)
				errs = bops.dfh_blocked_report_issues(pp, DOC5_HARNESS_BLOCKER, workflow_exists=True, is_finalized=False)
				self.assertTrue(any(('stale' in e.lower() for e in errs)), errs)
				fresh_ts = time.time() + 10.0
				os.utime(pp.continuation_md, (fresh_ts, fresh_ts))
				self.assertEqual([], bops.dfh_blocked_report_issues(pp, DOC5_HARNESS_BLOCKER, workflow_exists=True, is_finalized=False))
				os.utime(pp.continuation_md, (old_ts, old_ts))
if '__main__' == __name__:
	unittest.main()