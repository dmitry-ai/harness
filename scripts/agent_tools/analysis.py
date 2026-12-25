# 2026-10-15 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Extract general duplicated helpers into Df/Core and Df/Qa": https://github.com/dmitry-ai/harness/issues/378
from Df.Core.lib.sha256 import df_sha256
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
from Df.Harness.Analysis.OwnedPublisher import OwnedPublisher
from Df.Harness.Analysis.Publisher import Publisher
from Df.Harness.Analysis.Renderer import Renderer, TITLES
from Df.Harness.Analysis.Saver import Saver
from Df.Harness.Analysis.Validator import SECTIONS, Validator
from .diagnostics import require_valid
from .storage import replace_bytes
# @used-by :func:`agent_tools.workflow.check_project()`
# @used-by :func:`validate_analysis()`
# @used-by :mod:`agent_tools.analysis`
# @used-by :mod:`agent_tools.workflow`
def analysis_issues(value):
	return Validator(value).issues()
# @used-by :func:`Df.Harness.lib.cli_domain_ops.dfh_execute_collect()`
# @used-by :mod:`agent_tools.analysis`
def digest(data):
	return df_sha256(data)
# @used-by :mod:`agent_tools.analysis`
def iter_arguments(value):
	return Validator.iter_arguments(value)
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_render_analysis()`
# @used-by :mod:`agent_tools.analysis`
def publish_analysis(source, target=None):
	return Publisher(source, target).publish()
# @used-by :func:`Df.Harness.lib.cli_domain_ops.dfh_execute_collect()`
# @used-by :mod:`agent_tools.analysis`
# @used-by :mod:`agent_tools.knowledge`
# @used-by :mod:`agent_tools.workflow`
def publish_owned(target, content, *, source=None, history=True):
	return OwnedPublisher(target, content, source=source, history=history, replace_fn=replace_bytes).publish()
# @used-by :mod:`agent_tools.analysis`
# @used-by :mod:`agent_tools.knowledge`
def render_analysis(value):
	return Renderer(value).render()
# @used-by :mod:`agent_tools.analysis`
def require_current_contract(value):
	Validator.require_current_contract(value)
# 2026-12-08 "Add topological ClaimGraph derived_from rehashing to save-analysis": https://github.com/dmitry-ai/harness/issues/633
# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_save_analysis()`
# @used-by :mod:`agent_tools.analysis`
def save_analysis(root, candidate, expected_sha256=None, *, rehash_derived: bool=False):
	return Saver(root, candidate, expected_sha256, rehash_derived=rehash_derived).save()
# @used-by :mod:`agent_tools.analysis`
def source_uri(argument, registry):
	return Validator.source_uri(argument, registry)
# @used-by :mod:`agent_tools.analysis`
def valid_gap(gap):
	return isinstance(gap, dict) and gap.get('status') in ('not_found', 'unavailable') and isinstance(gap.get('reviewed_sources'), list) and bool(gap['reviewed_sources']) and all((isinstance(x, str) and x.strip() for x in gap['reviewed_sources'])) and isinstance(gap.get('limitations'), str) and bool(gap['limitations'].strip())
# @used-by :mod:`agent_tools.analysis`
# @used-by :mod:`agent_tools.knowledge`
def validate_analysis(value):
	require_valid(analysis_issues(value))
__all__ = ['SECTIONS', 'TITLES', 'analysis_issues', 'digest', 'iter_arguments', 'publish_analysis', 'publish_owned', 'render_analysis', 'require_current_contract', 'save_analysis', 'source_uri', 'valid_gap', 'validate_analysis']