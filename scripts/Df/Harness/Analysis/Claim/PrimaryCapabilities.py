# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from urllib.parse import urldefrag, urlsplit
from Df.Harness.Analysis.Claim.ManifestPrimaryVerifier import ManifestPrimaryVerifier
from Df.Harness.Analysis.LocalSourceResolver import LocalSourceResolver
from Df.Harness.Analysis.SavedQuoteVerifier import SavedQuoteVerifier
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
class PrimaryCapabilities:
	# 2026-12-09 "Implement ReviewerPromptBuilder and verified probe_error evidence_memento hydration in PackagePreparer": https://github.com/dmitry-ai/harness/issues/643
	__CLAIM_SECTIONS = ('facts', 'claims', 'identity', 'concerns', 'misconceptions', 'causes', 'methods')
	# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
	# @used-by :func:`agent_tools.claims._primary_capabilities()`
	# @used-by :meth:`Df.Harness.Analysis.ClaimGraph.ClaimGraph.__load_one_ref()`
	# @used-by :meth:`PrimaryCapabilities.__verified_probe_ref_url()`
	# @used-by :meth:`test_df_harness_s11_wave2a.DfHarnessS11Wave2aTests.test_claim_graph_and_validators()`
	# @used-by :meth:`test_df_harness_s11_wave2a.DfHarnessS11Wave2aTests.test_z_evidence_manifest_and_loader_paths()`
	# @used-by :meth:`test_probe_error_claim_and_grounding.ProbeErrorClaimAndGroundingTests.test_02_multi_property_2xx_json_claim_verifies_response_bin_not_obs_json()`
	def __init__(self, root, ref: dict, *, claim_properties=()) -> None:
		self.__root = root
		self.__ref = ref
		self.__claim_properties = frozenset(claim_properties) if isinstance(claim_properties, (list, tuple, set, frozenset)) else frozenset()
	# 2026-12-09 "Implement ReviewerPromptBuilder and verified probe_error evidence_memento hydration in PackagePreparer": https://github.com/dmitry-ai/harness/issues/643
	# @used-by :meth:`PrimaryCapabilities.verified_probe_error_urls()`
	@staticmethod
	def __iter_verified_probe_claims(data: dict) -> list[dict]:
		out: list[dict] = []
		if isinstance(data, dict):
			for sec in PrimaryCapabilities.__CLAIM_SECTIONS:
				items = data.get(sec)
				if isinstance(items, list):
					out.extend((c for c in items if isinstance(c, dict) and 'verified' == c.get('verification_status') and 'hypothesis' != c.get('knowledge_type') and (not c.get('missing_checks')) and isinstance(c.get('properties'), list) and 'probe_error' in c['properties']))
		return out
	# @used-by :meth:`PrimaryCapabilities.resolve()`
	def __resolve_experiment(self) -> tuple[set[str], dict]:
		from Df.Harness.Experiment.RunLoader import RunLoader
		exp = RunLoader(self.__root, self.__ref['experiment']).load_run()
		asset = next((a for a in exp.get('artifacts', []) if a.get('id') == self.__ref['artifact_id']), None)
		if not asset or LocalSourceResolver(self.__root, asset['path']).resolve() != LocalSourceResolver(self.__root, self.__ref['source']).resolve() or asset.get('sha256') != self.__ref['source_sha256']:
			raise ValueError('Experiment source must be the exact recorded artifact and hash')
		return (set(exp.get('capabilities', [])), self.__verify_quote())
	# 2026-12-09 "Implement ReviewerPromptBuilder and verified probe_error evidence_memento hydration in PackagePreparer": https://github.com/dmitry-ai/harness/issues/643
	# @used-by :meth:`PrimaryCapabilities.verified_probe_error_urls()`
	@classmethod
	def __verified_probe_ref_url(cls, root, claim: dict, ref) -> str | None:
		r: str | None = None
		if isinstance(ref, dict) and 'observation' == ref.get('kind'):
			try:
				caps, saved = cls(root, ref, claim_properties=claim.get('properties') or ()).resolve()
			except (OSError, ValueError, KeyError, IndexError, TypeError, UnicodeError, ImportError):
				caps, saved = (set(), {})
			if 'probe_error' in caps and True is saved.get('probe_metadata') and isinstance(ref.get('source'), str):
				r = urldefrag(ref['source'].strip())[0].rstrip('/')
		return r
	# 2026-12-08 "Wire probe_error claims and scoped ResponseAuditor error-probe grounding": https://github.com/dmitry-ai/harness/issues/640
	# @used-by :meth:`PrimaryCapabilities.__resolve_experiment()`
	# @used-by :meth:`PrimaryCapabilities.resolve()`
	def __verify_quote(self, *, observation=None) -> dict:
		loc = self.__ref['locator']
		allow_probe_metadata = None is not observation and 'probe_error' in self.__claim_properties and isinstance(loc, dict) and 'json_pointer' == loc.get('type')
		return SavedQuoteVerifier(self.__root, self.__with_locator(self.__ref['source'], loc), self.__ref['quote'], mode=self.__ref.get('quote_match', 'exact'), expected_hash=self.__ref['source_sha256'], require_hash=True, observation=observation, documentation=bool(self.__ref.get('documentation')), exception=self.__ref.get('anchor_exception', {}), locator=loc, require_bound_observation=True, hash_error='Primary source bytes changed from source_sha256', absent_error='Exact quote is absent from the located primary source', allow_probe_metadata=allow_probe_metadata).verify()
	# @used-by :meth:`PrimaryCapabilities.__verify_quote()`
	def __with_locator(self, source: str, locator: dict) -> str:
		base, fragment = urldefrag(source)
		if locator['type'] not in {'anchor', 'json_pointer'}:
			if fragment:
				raise ValueError('A fragment source needs an anchor or json_pointer locator')
			r = base
		else:
			if fragment and fragment != locator['value']:
				raise ValueError('Source fragment and explicit locator disagree')
			r = base + '#' + locator['value']
		return r
	# @used-by :func:`agent_tools.claims._primary_capabilities()`
	# @used-by :meth:`Df.Harness.Analysis.ClaimGraph.ClaimGraph.__load_one_ref()`
	# @used-by :meth:`test_df_harness_s11_wave2a.DfHarnessS11Wave2aTests.test_claim_graph_and_validators()`
	# @used-by :meth:`test_df_harness_s11_wave2a.DfHarnessS11Wave2aTests.test_z_evidence_manifest_and_loader_paths()`
	# @used-by :meth:`test_probe_error_claim_and_grounding.ProbeErrorClaimAndGroundingTests.test_02_multi_property_2xx_json_claim_verifies_response_bin_not_obs_json()`
	def resolve(self) -> tuple[set[str], dict]:
		kind = self.__ref['kind']
		if 'observation' == kind:
			from agent_tools.research import load_observation, observation_capabilities
			meta = load_observation(self.__root, self.__ref['observation'])
			if urlsplit(self.__ref['source']).scheme.lower() not in {'http', 'https'}:
				raise ValueError('An observation primary source must name its captured HTTP(S) URL')
			r = (set(observation_capabilities(meta)), self.__verify_quote(observation=self.__ref['observation']))
		elif 'experiment' != kind:
			r = (ManifestPrimaryVerifier(self.__root, self.__ref).verify(), self.__verify_quote())
		else:
			r = self.__resolve_experiment()
		return r
	# 2026-12-09 "Implement ReviewerPromptBuilder and verified probe_error evidence_memento hydration in PackagePreparer": https://github.com/dmitry-ai/harness/issues/643
	# @used-by :meth:`Df.Harness.Aspect.Checks.Verify1EvidencePresenceCheck.Verify1EvidencePresenceCheck.__check_link()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Verify1QuoteMatchCheck.Verify1QuoteMatchCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Grounding.EvidenceBundleIngestor.EvidenceBundleIngestor.__ingest_verified_probe_errors()`
	# @used-by :meth:`Df.Harness.Review.PackagePreparer.PackagePreparer.__hydrate_evidence_memento()`
	# @used-by :meth:`test_reviewer_prompt_builder.ReviewerPromptBuilderTests.test_05_apex_probe_error_preserves_live_www_sibling_and_ignores_primary_evidence()`
	@classmethod
	def verified_probe_error_urls(cls, root, data: dict) -> set[str]:
		out: set[str] = set()
		for claim in cls.__iter_verified_probe_claims(data):
			refs = claim.get('evidence')
			for ref in refs if isinstance(refs, list) else ():
				if (url := cls.__verified_probe_ref_url(root, claim, ref)):
					out.add(url)
		return out