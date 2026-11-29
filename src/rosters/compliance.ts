import type { RosterComplianceState, Sport } from "@/generated/prisma/enums";

export type ComplianceEntry = {
  id: string;
  rosterId: string;
  playerId: string;
  sport: Sport;
  slot: string;
  slotIndex: number;
  irEligible: boolean;
};

export type ComplianceLimits = {
  universalBenchSlots: number;
  universalIrSlots: number;
  sportBenchSlots: ReadonlyMap<string, number>;
  sportStarterSlots?: ReadonlyMap<string, readonly string[]>;
};

export function assessRosterCompliance(entries: readonly ComplianceEntry[], limits: ComplianceLimits, affectedSports?: ReadonlySet<Sport>) {
  const applicable = affectedSports ? entries.filter(({ sport }) => affectedSports.has(sport)) : entries;
  const reasons: string[] = [];
  const breaches: Record<string, number> = {};
  let violationCount = applicable.filter(({ slot }) => slot === "ROOKIE_OVERFLOW").length;
  for (const rosterId of new Set(applicable.filter(({ slot }) => slot === "ROOKIE_OVERFLOW").map(({ rosterId }) => rosterId))) {
    breaches[`rookie:${rosterId}`] = applicable.filter((entry) => entry.rosterId === rosterId && entry.slot === "ROOKIE_OVERFLOW").length;
    reasons.push(`Rookie draft overflow on ${rosterId}: move or release players before the season and other acquisitions.`);
  }
  const universalBench = entries.filter(({ slot }) => slot === "UNIVERSAL_BENCH");
  const universalIr = entries.filter(({ slot }) => slot === "UNIVERSAL_IR" || slot === "IR");
  const applicableIr = affectedSports ? universalIr.filter(({ sport }) => affectedSports.has(sport)) : universalIr;
  violationCount += Math.max(0, universalBench.length - limits.universalBenchSlots) + Math.max(0, universalIr.length - limits.universalIrSlots)
    + applicableIr.filter(({ irEligible }) => !irEligible).length;
  if (universalBench.length > limits.universalBenchSlots) breaches.universalBench = universalBench.length - limits.universalBenchSlots;
  if (universalIr.length > limits.universalIrSlots) breaches.universalIr = universalIr.length - limits.universalIrSlots;
  for (const entry of universalBench) if (entry.slotIndex < 1 || entry.slotIndex > limits.universalBenchSlots) {
    breaches[`universalBenchIndex:${entry.id}`] = 1; violationCount++; reasons.push(`Player ${entry.playerId} occupies an invalid universal bench index.`);
  }
  for (const entry of universalIr) if (entry.slotIndex < 1 || entry.slotIndex > limits.universalIrSlots) {
    breaches[`universalIrIndex:${entry.id}`] = 1; violationCount++; reasons.push(`Player ${entry.playerId} occupies an invalid universal IR index.`);
  }
  for (const entry of applicableIr) if (!entry.irEligible) breaches[`irEligibility:${entry.id}`] = 1;
  if (universalBench.length > limits.universalBenchSlots) reasons.push(`Universal bench uses ${universalBench.length}/${limits.universalBenchSlots} slots.`);
  if (universalIr.length > limits.universalIrSlots) reasons.push(`Universal IR uses ${universalIr.length}/${limits.universalIrSlots} slots.`);
  for (const entry of applicableIr) if (!entry.irEligible) reasons.push(`Player ${entry.playerId} lacks current verified IR eligibility.`);

  for (const [rosterId, limit] of limits.sportBenchSlots) {
    if (affectedSports && !applicable.some((entry) => entry.rosterId === rosterId)) continue;
    const bench = entries.filter((entry) => entry.rosterId === rosterId && entry.slot === "BENCH");
    const count = bench.length;
    violationCount += Math.max(0, count - limit);
    if (count > limit) {
      breaches[`sportBench:${rosterId}`] = count - limit;
      const sports = [...new Set(entries.filter(entry => entry.rosterId === rosterId).map(entry => entry.sport))];
      const label = sports.length === 1 ? sports[0] : "mixed sport";
      reasons.push(`Sport roster ${label} (${rosterId}) uses ${count}/${limit} bench slots.`);
    }
    for (const entry of bench) if (entry.slotIndex < 1 || entry.slotIndex > limit) {
      breaches[`sportBenchIndex:${entry.id}`] = 1; violationCount++; reasons.push(`Player ${entry.playerId} occupies an invalid sport bench index.`);
    }
  }
  for (const [rosterId, configured] of limits.sportStarterSlots ?? []) {
    const rosterEntries = applicable.filter((entry) => entry.rosterId === rosterId && !["BENCH", "UNIVERSAL_BENCH", "IR", "UNIVERSAL_IR", "ROOKIE_OVERFLOW"].includes(entry.slot));
    for (const slot of new Set(rosterEntries.map((entry) => entry.slot))) {
      const allowed = configured.filter((value) => value === slot).length;
      const occupants = rosterEntries.filter((entry) => entry.slot === slot);
      const excess = Math.max(0, occupants.length - allowed);
      if (excess) { breaches[`starter:${rosterId}:${slot}`] = excess; violationCount += excess; reasons.push(`Sport roster ${rosterId} uses ${occupants.length}/${allowed} ${slot} starter slots.`); }
      for (const entry of occupants) if (entry.slotIndex < 1 || entry.slotIndex > allowed) {
        breaches[`starterIndex:${entry.id}`] = 1; violationCount++; reasons.push(`Player ${entry.playerId} occupies an invalid ${slot} starter index.`);
      }
    }
  }

  let state: RosterComplianceState = "COMPLIANT";
  if (reasons.some((reason) => reason.includes("lacks current verified IR"))) state = "IR_INELIGIBLE";
  else if (reasons.length) state = "OVER_CAPACITY";
  return { state, reasons, violationCount, breaches };
}

export function doesNotWorsenCompliance(before: { breaches: Record<string, number> }, after: { breaches: Record<string, number> }) {
  return Object.entries(after.breaches).every(([key, amount]) => amount <= (before.breaches[key] ?? 0));
}

export function firstOpenSlot(used: ReadonlySet<number>, capacity: number) {
  for (let index = 1; index <= capacity; index++) if (!used.has(index)) return index;
  return null;
}
