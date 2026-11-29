import { describe, expect, it } from "vitest";
import { assessRosterCompliance, firstOpenSlot, type ComplianceEntry } from "@/rosters/compliance";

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
    expect(valid).toEqual({ state: "COMPLIANT", reasons: [], violationCount: 0 });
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
    expect(result.reasons).toEqual(["Sport roster NFL (nfl-roster) uses 14/5 bench slots."]);
    expect(result.state).toBe("OVER_CAPACITY");
    expect(result.violationCount).toBe(9);
  });

  it("measures incremental overflow correction even when the number of reasons stays constant", () => {
    const limits = { universalBenchSlots: 5, universalIrSlots: 5, sportBenchSlots: new Map([["nfl-roster", 5]]) };
    const entries = Array.from({ length: 14 }, (_, index) => entry({ id: `b${index}`, playerId: `p${index}`, slotIndex: index + 1 }));
    const before = assessRosterCompliance(entries, limits);
    const after = assessRosterCompliance(entries.map((row, index) => index === 13 ? { ...row, slot: "UNIVERSAL_BENCH", slotIndex: 1 } : row), limits);
    expect(before.violationCount).toBe(9);
    expect(after.violationCount).toBe(8);
    expect(after.reasons).toHaveLength(before.reasons.length);
  });
});
