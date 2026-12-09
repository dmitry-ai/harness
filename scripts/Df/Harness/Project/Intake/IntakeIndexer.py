# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Core.lib.sha256 import df_sha256
from Df.Harness.Analysis.OwnedPublisher import OwnedPublisher
from Df.Harness.Project.CardSyncer import CardSyncer
from Df.Harness.Project.Intake.IntakePathGuard import IntakePathGuard
from agent_tools.path_registry import project_paths
from pathlib import Path
import json
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
class IntakeIndexer:
	# 2026-12-10 "Fix IntakeIndexer DOC-4 formatting and add audited QuestionRefresher lifecycle recovery": https://github.com/dmitry-ai/harness/issues/654
	__LEGACY_INTRO = b'Previous paths in receipts record provenance only. Working links point to permanent evidence.'
	__SPLIT_INTRO_VARIANTS = (b'Previous paths in receipts record provenance only.  \nWorking links point to permanent evidence.', b'Previous paths in receipts record provenance only.\nWorking links point to permanent evidence.', b'Previous paths in receipts record provenance only.\n\nWorking links point to permanent evidence.')
	# @used-by :func:`agent_tools.intake._index()`
	# @used-by :meth:`Df.Harness.Project.Intake.CaptureCommitter.CaptureCommitter.__init__()`
	# @used-by :meth:`test_intake_doc4_and_question_recovery.IntakeDoc4MigrationTests.test_02_owned_publisher_migrates_legacy_line4_and_preserves_manual_notes()`
	def __init__(self, project: Path) -> None:
		self.__project = project
	# 2026-12-10 "Fix IntakeIndexer DOC-4 formatting and add audited QuestionRefresher lifecycle recovery": https://github.com/dmitry-ai/harness/issues/654
	# @used-by :meth:`IntakeIndexer.rebuild()`
	@classmethod
	def __matches_legacy_intro(cls, previous: bytes, expected: str | None) -> bool:
		r = False
		if expected:
			norm = previous.replace(b'\r\n', b'\n')
			for variant in cls.__SPLIT_INTRO_VARIANTS:
				if variant in norm and df_sha256(norm.replace(variant, cls.__LEGACY_INTRO, 1)) == expected:
					r = True
					break
		return r
	# @used-by :meth:`IntakeIndexer.rebuild()`
	def __render_lines(self, kb_rel: str, ev_rel: str) -> list[str]:
		ev_in_kb = Path(ev_rel).relative_to(kb_rel).as_posix() if Path(ev_rel).is_relative_to(kb_rel) else 'Evidence'
		# 2026-12-10 "Fix IntakeIndexer DOC-4 formatting and add audited QuestionRefresher lifecycle recovery": https://github.com/dmitry-ai/harness/issues/654
		r = [IntakePathGuard.INDEX_MARKER.rstrip(), '# Source Materials', '', 'Previous paths in receipts record provenance only.  ', 'Working links point to permanent evidence.', '']
		for path in sorted(IntakePathGuard.within(self.__project, f'{ev_rel}/Intake').glob('*.json')):
			receipt = json.loads(IntakePathGuard.read_stable(path).decode('utf-8-sig'))
			r.extend([f"## {receipt['capture_id']}", '', f'[Receipt]({ev_in_kb}/Intake/{path.name}).', ''])
			for entry in receipt['entries']:
				rel = Path(entry['durable_file']).relative_to(kb_rel).as_posix()
				label = entry['original_relative_provenance'].replace('[', '\\[').replace(']', '\\]')
				r.append(f"- [{label}](<{rel}>) — SHA-256 `{entry['sha256']}`.")
			r.append('')
		return r
	# 2026-12-10 "Fix IntakeIndexer DOC-4 formatting and add audited QuestionRefresher lifecycle recovery": https://github.com/dmitry-ai/harness/issues/654
	# @used-by :func:`agent_tools.intake._index()`
	# @used-by :meth:`Df.Harness.Project.Intake.CaptureCommitter.CaptureCommitter.__init__()`
	# @used-by :meth:`test_intake_doc4_and_question_recovery.IntakeDoc4MigrationTests.test_02_owned_publisher_migrates_legacy_line4_and_preserves_manual_notes()`
	def rebuild(self) -> None:
		pp = project_paths(self.__project, exact_root=True)
		kb_rel, ev_rel = (pp.rel_to_root(pp.kb_dir), pp.rel_to_root(pp.evidence_dir))
		target = IntakePathGuard.within(self.__project, f'{kb_rel}/Intake.md')
		if target.exists() and (not IntakePathGuard.read_stable(target).decode('utf-8-sig').replace('\r\n', '\n').startswith(IntakePathGuard.INDEX_MARKER)):
			raise ValueError('Manual KB/Intake.md is preserved; intake drain is deferred')
		lines = self.__render_lines(kb_rel, ev_rel)
		if 'conflict' == OwnedPublisher(target, '\n'.join(lines) + '\n', history=False, legacy_match_fn=self.__matches_legacy_intro).publish()['status']:
			raise ValueError('Intake index was manually changed; preserve it and reconcile the publication candidate')
		nav = CardSyncer(self.__project, IntakePathGuard.within(self.__project, f'{kb_rel}/.md'), 'intake-navigation', '## Source Materials\n\n[Saved sources and import receipts](Intake.md).\n', position='append', source=target).sync()
		if 'conflict' == nav['status']:
			raise ValueError('Intake navigation was manually changed; staging is preserved for reconciliation')
