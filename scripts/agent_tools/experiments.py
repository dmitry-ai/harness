# 2026-10-18 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
from Df.Harness.Experiment.PlanStore import PlanStore as ExperimentPlanStore
from Df.Harness.Experiment.RequirementValidator import METHODS, OPERATORS, PROPERTY_METHODS, RequirementValidator, STATUSES
from Df.Harness.Experiment.ResultValidator import ResultValidator
from Df.Harness.Experiment.RunValidator import RunValidator as ExperimentRunValidator
from Df.Harness.Experiment.TraceInspector import TraceInspector as BrowserTraceInspector
# @used-by :mod:`agent_tools.experiments`
def _event_actions(event):
	return BrowserTraceInspector.event_actions(event)
# @used-by :mod:`agent_tools.experiments`
def _event_browser_identity(event):
	return BrowserTraceInspector.event_browser_identity(event)
# @used-by :mod:`agent_tools.experiments`
def digest(value):
	return RequirementValidator.digest(value)
# @used-by :mod:`agent_tools.experiments`
def evaluate_assertions(run, contents):
	return ExperimentRunValidator(None, run, contents).evaluate_assertions()
# @used-by :mod:`agent_tools.experiments`
def load_experiment(root, reference):
	return ExperimentRunValidator.load(root, reference)
# @used-by :mod:`agent_tools.experiments`
def load_plan(root, reference):
	return ExperimentPlanStore(root).load(reference)
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_prepare_experiment()`
# @used-by :mod:`agent_tools.experiments`
def prepare_experiment(root, requirement, *, amendment_of=None, amendment_reason=None):
	return ExperimentPlanStore(root).prepare(requirement, amendment_of=amendment_of, amendment_reason=amendment_reason)
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_record_experiment()`
# @used-by :mod:`agent_tools.experiments`
def record_experiment(root, specification, *, tool_trace=None):
	return ExperimentRunValidator.record(root, specification, tool_trace=tool_trace)
# @used-by :mod:`agent_tools.experiments`
def requirement_issues(requirements):
	return RequirementValidator(requirements).issues()
# @used-by :mod:`agent_tools.experiments`
def result_issues(root, requirement, result):
	return ResultValidator(root, requirement, result).issues()
__all__ = ['BrowserTraceInspector', 'ExperimentPlanStore', 'ExperimentRunValidator', 'METHODS', 'OPERATORS', 'PROPERTY_METHODS', 'STATUSES', '_event_actions', '_event_browser_identity', 'digest', 'evaluate_assertions', 'load_experiment', 'load_plan', 'prepare_experiment', 'record_experiment', 'requirement_issues', 'result_issues']
