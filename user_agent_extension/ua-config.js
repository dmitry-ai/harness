// 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
// 2026-12-14 "Implement multi-profile Chrome 139 MV3 User-Agent and Client Hints extension": https://github.com/dmitry-ai/harness/issues/730
export const DEFAULT_SUFFIX = '(Dmitrii Fediuk)';
export const DEFAULT_VERSION = '159.0.8154.59';
export const DYNAMIC_RULE_ID = 100;
export const EXCLUDED_DOMAINS = ['chromewebstore.google.com', 'clients2.google.com', 'update.googleapis.com'];
export const RESOURCE_TYPES = ['font', 'image', 'main_frame', 'media', 'other', 'ping', 'script', 'stylesheet', 'sub_frame', 'websocket', 'xmlhttprequest'];
export const STABLE_FEED_URL = 'https://googlechromelabs.github.io/chrome-for-testing/last-known-good-versions.json';
const VERSION_RE = /^\d+\.\d+\.\d+\.\d+$/;
/**
 * @used-by tests/test_chrome_ua_extension.py
 * @used-by {@link import('./sw.js')}
 * @used-by {@link import('./sw.js')} (runRefresh)
 * @used-by {@link import('./ua-config.js')}
 */
export const buildDynamicRule = (fullVersion, suffix = DEFAULT_SUFFIX) => ({
	id: DYNAMIC_RULE_ID,
	priority: 2,
	action: {type: 'modifyHeaders', requestHeaders: buildHeaders(fullVersion, suffix)},
	condition: {excludedRequestDomains: EXCLUDED_DOMAINS, resourceTypes: RESOURCE_TYPES}
});
/**
 * @used-by {@link buildDynamicRule}
 * @used-by {@link import('./ua-config.js')}
 */
export const buildHeaders = (fullVersion, suffix = DEFAULT_SUFFIX) => {
	const clean = isValidVersion(fullVersion) ? String(fullVersion).trim() : DEFAULT_VERSION;
	const major = clean.split('.')[0];
	const tail = String(suffix || '').trim();
	const baseUa = `Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/${major}.0.0.0 Safari/537.36`;
	const ua = tail ? `${baseUa} ${tail}` : baseUa;
	return [
		{header: 'User-Agent', operation: 'set', value: ua},
		{header: 'Sec-CH-UA', operation: 'set', value: `"Chromium";v="${major}", "Google Chrome";v="${major}", "Not;A=Brand";v="99"`},
		{header: 'Sec-CH-UA-Full-Version-List', operation: 'set', value: `"Chromium";v="${clean}", "Google Chrome";v="${clean}", "Not;A=Brand";v="99.0.0.0"`},
		{header: 'Sec-CH-UA-Full-Version', operation: 'set', value: `"${clean}"`}
	];
};
/**
 * @used-by {@link buildHeaders}
 * @used-by {@link import('./ua-config.js')}
 * @used-by {@link parseStableVersion}
 * @used-by {@link resolveVersion}
 */
export const isValidVersion = value => VERSION_RE.test(String(value || '').trim());
/**
 * @used-by tests/test_chrome_ua_extension.py
 * @used-by {@link import('./sw.js')}
 * @used-by {@link import('./sw.js')} (runRefresh)
 * @used-by {@link import('./ua-config.js')}
 */
export const parseStableVersion = payload => {
	const raw = payload && payload.channels && payload.channels.Stable ? String(payload.channels.Stable.version || '').trim() : '';
	return isValidVersion(raw) ? raw : null;
};
/**
 * @used-by tests/test_chrome_ua_extension.py
 * @used-by {@link import('./sw.js')}
 * @used-by {@link import('./sw.js')} (runRefresh)
 * @used-by {@link import('./ua-config.js')}
 */
export const resolveVersion = (fetched, cached) => {
	let r = DEFAULT_VERSION;
	if (isValidVersion(fetched)) {
		r = String(fetched).trim();
	}
	else if (isValidVersion(cached)) {
		r = String(cached).trim();
	}
	return r;
};
