// 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
// 2026-12-14 "Implement multi-profile Chrome 139 MV3 User-Agent and Client Hints extension": https://github.com/dmitry-ai/harness/issues/730
import {DEFAULT_SUFFIX, DYNAMIC_RULE_ID, STABLE_FEED_URL, buildDynamicRule, parseStableVersion, resolveVersion} from './ua-config.js';
const ALARM_NAME = 'harness-ua-refresh';
let inFlight = null;
/**
 * @used-by user_agent_extension/manifest.json
 * @used-by {@link import('./sw.js')}
 */
async function ensureAlarm() {
	const existing = await chrome.alarms.get(ALARM_NAME);
	if (!existing) {
		await chrome.alarms.create(ALARM_NAME, {periodInMinutes: 1440});
	}
}
/**
 * @used-by user_agent_extension/manifest.json
 * @used-by {@link import('./sw.js')}
 */
async function refreshDynamicRule() {
	if (null === inFlight) {
		inFlight = runRefresh().finally(() => {
			inFlight = null;
		});
	}
	return inFlight;
}
/**
 * @used-by {@link runRefresh}
 */
async function resolveFeedUrl() {
	let r = STABLE_FEED_URL;
	try {
		const res = await fetch(chrome.runtime.getURL('feed.json'));
		if (res.ok) {
			const data = await res.json();
			if (data && 'string' === typeof data.url && data.url.startsWith('http')) {
				r = data.url;
			}
		}
	}
	catch (_err) {
		r = STABLE_FEED_URL;
	}
	return r;
}
/**
 * @used-by {@link refreshDynamicRule}
 */
async function runRefresh() {
	const stored = await chrome.storage.local.get('stableVersion');
	const cached = stored && 'string' === typeof stored.stableVersion ? stored.stableVersion : null;
	let fetched = null;
	try {
		const feedUrl = await resolveFeedUrl();
		const res = await fetch(feedUrl, {cache: 'no-store'});
		if (res.ok) {
			fetched = parseStableVersion(await res.json());
		}
	}
	catch (_err) {
		fetched = null;
	}
	const version = resolveVersion(fetched, cached);
	await chrome.storage.local.set({stableVersion: version});
	await chrome.declarativeNetRequest.updateDynamicRules({removeRuleIds: [DYNAMIC_RULE_ID], addRules: [buildDynamicRule(version, DEFAULT_SUFFIX)]});
}
chrome.runtime.onInstalled.addListener(() => {
	ensureAlarm().catch(() => null);
	refreshDynamicRule().catch(() => null);
});
chrome.runtime.onStartup.addListener(() => {
	ensureAlarm().catch(() => null);
	refreshDynamicRule().catch(() => null);
});
chrome.alarms.onAlarm.addListener(alarm => {
	if (alarm && ALARM_NAME === alarm.name) {
		refreshDynamicRule().catch(() => null);
	}
});
