import type { Sport } from '@/generated/prisma/enums';
import { fitsSlot, slotRule } from '@/simulation/config';
import { firstOpenSlot } from './compliance';

type Entry = { id: string; rosterId: string; slot: string; slotIndex: number; locked: boolean; positions: ReadonlySet<string> };
export type ComputerAssignment = { id: string; slot: string; slotIndex: number };
/** Bounded placement only; never releases ownership or manufactures eligibility.
 * IR, rookie overflow, other sports and locked occupants remain untouched. */
export function planComputerLineup(input: { sport: Sport; rosterId: string; starters: readonly string[]; bench: number; universalBench: number; entries: readonly Entry[] }): ComputerAssignment[] | null {
  const movable = input.entries.filter(entry => entry.rosterId === input.rosterId && !entry.locked &&
    (input.starters.includes(entry.slot) || entry.slot === 'BENCH' || entry.slot === 'UNIVERSAL_BENCH'));
  const movingIds = new Set(movable.map(entry => entry.id));
  const fixed = input.entries.filter(entry => !movingIds.has(entry.id));
  const reserved = (slot: string) => new Set(fixed.filter(entry => entry.slot === slot &&
    (slot === 'UNIVERSAL_BENCH' || entry.rosterId === input.rosterId)).map(entry => entry.slotIndex));
  const counts = new Map<string, number>();
  const slots = input.starters.map((slot, order) => {
    const index = (counts.get(slot) ?? 0) + 1; counts.set(slot, index);
    return { slot, slotIndex: index, order, breadth: slotRule(input.sport, slot).positions.length };
  }).filter(({slot, slotIndex}) => !reserved(slot).has(slotIndex))
    .sort((a,b) => a.breadth-b.breadth || a.order-b.order);
  for (const entry of fixed) {
    const targetStarter = entry.rosterId === input.rosterId && input.starters.includes(entry.slot);
    const targetBench = entry.rosterId === input.rosterId && entry.slot === 'BENCH';
    const sharedBench = entry.slot === 'UNIVERSAL_BENCH';
    const capacity = targetStarter ? counts.get(entry.slot)! : targetBench ? input.bench : sharedBench ? input.universalBench : null;
    if (capacity !== null && (!Number.isInteger(entry.slotIndex) || entry.slotIndex < 1 || entry.slotIndex > capacity)) return null;
  }
  // Bipartite matching prevents a flexible athlete from stranding a specialist.
  const assigned = new Map<number, Entry>();
  const place = (entry: Entry, seen: Set<number>): boolean => {
    for (let index = 0; index < slots.length; index++) {
      if (seen.has(index) || !fitsSlot(input.sport, slots[index].slot, entry.positions)) continue;
      seen.add(index); const previous = assigned.get(index);
      if (!previous || place(previous, seen)) { assigned.set(index, entry); return true; }
    }
    return false;
  };
  for (const entry of movable) place(entry, new Set());
  const result: ComputerAssignment[] = [...assigned].map(([index,entry]) => ({id:entry.id,slot:slots[index].slot,slotIndex:slots[index].slotIndex}));
  const starters = new Set(result.map(entry => entry.id));
  const usedBench = reserved('BENCH'), usedUniversal = reserved('UNIVERSAL_BENCH');
  for (const entry of movable.filter(entry => !starters.has(entry.id))) {
    // Preserve a legal reserve position first, so shared capacity is not churned.
    let slot = entry.slot === 'UNIVERSAL_BENCH' ? 'UNIVERSAL_BENCH' : 'BENCH';
    let used = slot === 'BENCH' ? usedBench : usedUniversal;
    let capacity = slot === 'BENCH' ? input.bench : input.universalBench;
    let index = entry.slot === slot && entry.slotIndex >= 1 && entry.slotIndex <= capacity && !used.has(entry.slotIndex)
      ? entry.slotIndex : firstOpenSlot(used, capacity);
    if (!index) {
      slot = slot === 'BENCH' ? 'UNIVERSAL_BENCH' : 'BENCH';
      used = slot === 'BENCH' ? usedBench : usedUniversal;
      capacity = slot === 'BENCH' ? input.bench : input.universalBench;
      index = firstOpenSlot(used, capacity);
    }
    if (!index) return null;
    used.add(index); result.push({id:entry.id,slot,slotIndex:index});
  }
  return result;
}
