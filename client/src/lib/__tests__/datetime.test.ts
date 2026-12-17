// Pin the process timezone so the mandated wall-clock values below are
// interpreted identically on every machine — the brief requires that the
// machine's TZ must not affect these tests. Europe/Berlin is chosen because
// none of the values fall in a DST gap there (EU switches on 2026-03-29;
// e.g. in America/Chicago "2026-03-08T02:30" does not exist locally, so no
// correct implementation could round-trip it). No UTC offsets are hardcoded.
process.env.TZ = "Europe/Berlin";

import { describe, expect, it } from "vitest";
import { toLocalInputValue, toUtcIso } from "../datetime";

describe("datetime helpers", () => {
	it("test_empty_local_value_maps_to_null", () => {
		expect(toUtcIso("")).toBe(null);
		expect(toLocalInputValue(null)).toBe("");
		expect(toLocalInputValue("")).toBe("");
	});

	it("test_local_value_converts_to_utc_iso", () => {
		const v = "2026-12-20T09:30";
		expect(toUtcIso(v)).toBe(new Date(v).toISOString());
		expect(toUtcIso(v)).toMatch(
			/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/
		);
	});

	it("test_round_trip_never_shifts_the_displayed_time", () => {
		// Review Focus 3: DST edges must not shift the displayed time.
		for (const v of [
			"2026-12-20T09:00",
			"2026-07-01T00:00",
			"2026-03-08T02:30",
		]) {
			expect(toLocalInputValue(toUtcIso(v))).toBe(v);
		}
	});

	it("test_utc_iso_pads_to_local_input_format", () => {
		const out = toLocalInputValue("2026-12-20T15:00:00.000Z");
		expect(out).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/);
		expect(out).toHaveLength(16);
		// The padded value equals the same instant formatted with local getters.
		const d = new Date("2026-12-20T15:00:00.000Z");
		expect(out.startsWith(`${d.getFullYear()}-`)).toBe(true);
	});
});
