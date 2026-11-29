import { describe, expect, it } from "vitest";
import { assessRosterCompliance, doesNotWorsenCompliance, firstOpenSlot, type ComplianceEntry } from "@/rosters/compliance";

const entry = (overrides: Partial<ComplianceEntry> = {}): ComplianceEntry => ({
  id: "entry", rosterId: "nfl-roster", playerId: "player", sport: "NFL", slot: "BENCH", slotIndex: 1, irEligible: false, ...overrides,
});

describe("M4.3 roster compliance", () => {
  it("enforces sport and universal capacities independently", () => {
    const entries = [
      ...Array.from({ length: 6 }, (_, index) => entry({ id: `b${index}`, playerId: `p${index}`, slotIndex: index + 1 })),
      ...Array.from({ length: 6 }, (_, index) => entry({ id: `u${index}`, playerId: `u${index}`, slot: "UNIVERSAL_BENCH", slotIndex: index + 1 })),
    ];
    const result = assessRosterCompliance(entries, { universalBenchSlots: 5, universalIrSlots: 5, sportBenchSlots: new Map([["nfl-roster", 5]]) });
    expect(result.state).toBe("OVER_CAPACITY");
    expect(result.reasons).toEqual(expect.arrayContaining([expect.stringContaining("Universal bench"), expect.stringContaining("Sport roster")]));
  });

  it("does not infer IR eligibility from a slot or offseason status", () => {
    const invalid = assessRosterCompliance([entry({ slot: "UNIVERSAL_IR" })], {
      universalBenchSlots: 5, universalIrSlots: 5, sportBenchSlots: new Map([["nfl-roster", 5]]),
    });
    expect(invalid.state).toBe("IR_INELIGIBLE");
    const valid = assessRosterCompliance([entry({ slot: "UNIVERSAL_IR", irEligible: true })], {
      universalBenchSlots: 5, universalIrSlots: 5, sportBenchSlots: new Map([["nfl-roster", 5]]),
    });
    expect(valid).toEqual({ state: "COMPLIANT", reasons: [], violationCount: 0, breaches: {} });
  });

  it("chooses deterministic one-based open slot indexes", () => {
    expect(firstOpenSlot(new Set([1, 3, 4]), 5)).toBe(2);
    expect(firstOpenSlot(new Set([1, 2]), 2)).toBeNull();
  });

  it("identifies the actual violating sport when another sport's draft checks the franchise", () => {
    const nfl = Array.from({ length: 14 }, (_, index) => entry({ id: `nfl-${index}`, playerId: `p-${index}`, slotIndex: index + 1 }));
    const nba = entry({ id: "nba", playerId: "nba-player", sport: "NBA", rosterId: "nba-roster" });
    const result = assessRosterCompliance([...nfl, nba], { universalBenchSlots: 5, universalIrSlots: 5,
      sportBenchSlots: new Map([["nfl-roster", 5], ["nba-roster", 5]]) });
    expect(result.reasons).toContain("Sport roster NFL (nfl-roster) uses 14/5 bench slots.");
    expect(result.state).toBe("OVER_CAPACITY");
    expect(result.breaches["sportBench:nfl-roster"]).toBe(9);
    expect(result.violationCount).toBe(18);
  });

  it("measures incremental overflow correction even when the number of reasons stays constant", () => {
    const limits = { universalBenchSlots: 5, universalIrSlots: 5, sportBenchSlots: new Map([["nfl-roster", 5]]) };
    const entries = Array.from({ length: 14 }, (_, index) => entry({ id: `b${index}`, playerId: `p${index}`, slotIndex: index + 1 }));
    const before = assessRosterCompliance(entries, limits);
    const after = assessRosterCompliance(entries.map((row, index) => index === 13 ? { ...row, slot: "UNIVERSAL_BENCH", slotIndex: 1 } : row), limits);
    expect(before.breaches["sportBench:nfl-roster"]).toBe(9);
    expect(after.breaches["sportBench:nfl-roster"]).toBe(8);
    expect(after.violationCount).toBeLessThan(before.violationCount);
  });

  it("scopes sport violations without hiding shared limits or permitting an offsetting new breach", () => {
    const limits = { universalBenchSlots: 1, universalIrSlots: 1,
      sportBenchSlots: new Map([["nfl", 1], ["nba", 1]]) };
    const before = assessRosterCompliance([
      entry({ rosterId: "nfl", slotIndex: 1 }), entry({ rosterId: "nfl", id: "n2", slotIndex: 2 }),
      entry({ rosterId: "nba", sport: "NBA", id: "b1", slotIndex: 1 }),
    ], limits, new Set(["NBA"]));
    expect(before.state).toBe("COMPLIANT");
    const after = assessRosterCompliance([
      entry({ rosterId: "nfl", slotIndex: 1 }), entry({ rosterId: "nfl", id: "n2", slotIndex: 2 }),
      entry({ rosterId: "nba", sport: "NBA", id: "b1", slotIndex: 1 }),
      entry({ rosterId: "nba", sport: "NBA", id: "u1", slot: "UNIVERSAL_BENCH", slotIndex: 1 }),
      entry({ rosterId: "nba", sport: "NBA", id: "u2", slot: "UNIVERSAL_BENCH", slotIndex: 2 }),
    ], limits, new Set(["NBA"]));
    expect(after.reasons).toContain("Universal bench uses 2/1 slots.");
    expect(doesNotWorsenCompliance(before, after)).toBe(false);
  });

  it("does not transfer another sport's ineligible IR player to an NBA transaction", () => {
    const limits = { universalBenchSlots: 5, universalIrSlots: 5,
      sportBenchSlots: new Map([["nfl", 5], ["nba", 5]]) };
    const entries = [entry({ id: "injured-nfl", rosterId: "nfl", slot: "UNIVERSAL_IR", irEligible: false })];
    expect(assessRosterCompliance(entries, limits).state).toBe("IR_INELIGIBLE");
    expect(assessRosterCompliance(entries, limits, new Set(["NBA"])).state).toBe("COMPLIANT");
  });

  it("checks configured starter counts and indices in the affected sport", () => {
    const limits = { universalBenchSlots: 5, universalIrSlots: 5,
      sportBenchSlots: new Map([["nfl", 5], ["nba", 5]]),
      sportStarterSlots: new Map<string, readonly string[]>([["nfl", ["QB"]], ["nba", ["PG"]]]) };
    const rows = [entry({ id: "first", rosterId: "nfl", slot: "QB", slotIndex: 1 }),
      entry({ id: "second", rosterId: "nfl", slot: "QB", slotIndex: 2 })];
    expect(assessRosterCompliance(rows, limits).breaches).toMatchObject({ "starter:nfl:QB": 1, "starterIndex:second": 1 });
    expect(assessRosterCompliance(rows, limits, new Set(["NBA"])).state).toBe("COMPLIANT");
  });

  it("permits a neutral NBA correction while NFL remains over limit", () => {
    const limits = { universalBenchSlots: 5, universalIrSlots: 5,
      sportBenchSlots: new Map([["nfl", 1], ["nba", 5]]) };
    const before = assessRosterCompliance([entry({ id: "n1", rosterId: "nfl" }), entry({ id: "n2", rosterId: "nfl" })], limits);
    const after = assessRosterCompliance([entry({ id: "n1", rosterId: "nfl" }), entry({ id: "n2", rosterId: "nfl" })], limits);
    expect(doesNotWorsenCompliance(before, after)).toBe(true);
    expect(before.state).toBe("OVER_CAPACITY");
    expect(assessRosterCompliance([], limits, new Set(["NBA"])).state).toBe("COMPLIANT");
  });
});
