# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from dataclasses import dataclass
# 2026-11-27 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
@dataclass
class Finding:
	severity: str
	rule: str
	line: int
	message: str
	excerpt: str = ''
	# @used-by :meth:`Df.Harness.Text.CliRunner.CliRunner.findings_output()`
	# @used-by :meth:`Df.Harness.Text.Workspace.Workspace.__check_gate_response()`
	# @used-by :meth:`Df.Harness.Text.WorkspaceCheckRunner.WorkspaceCheckRunner.__collect_target_and_lint_issues()`
	def format(self, path='') -> str:
		where = f'{path}:{self.line}' if path else f'{self.line}'
		tail = f' | {self.excerpt}' if self.excerpt else ''
		return f'{where}: [{self.severity}] {self.rule}: {self.message}{tail}'
