import { expect, it, vi } from 'vitest';
import { currentPositionStatus } from '@/positions/current-position-status';
import { mapProfessionalSnapshotPosition, snapshotPositionEligibility, type PlayerSnapshot } from '@/positions/player-snapshot-policy';
import { openAcquisitionSlot } from '@/rosters/acquisition-slot';
import { displayTenths } from '@/server/player-statistics';

vi.mock('@/lib/db', () => ({
  getDatabase() {
    throw new Error('Player display tests must run offline');
  },
}));

it.each([
  { value: undefined, expected: 'N/A' },
  { value: null, expected: 'N/A' },
  { value: 0, expected: '0.0' },
  { value: 0n, expected: '0.0' },
  { value: -15n, expected: '-1.5' },
  { value: -2, expected: '-0.2' },
  { value: 135n, expected: '13.5' },
  { value: 125.6, expected: '12.6' },
])('formats $value tenths as $expected', ({ value, expected }) => {
  expect(displayTenths(value)).toBe(expected);
});

const playerId = 'player-1';
const provider = 'nflverse-open-data';
const observedAt = '2026-11-27T01:00:00Z';
const asOf = new Date('2026-11-27T02:00:00Z');

function positionObservation(role: string) {
  const normalized: PlayerSnapshot = {
    kind: 'PLAYER_SNAPSHOT',
    player: { provider, externalId: playerId },
    seasonStartYear: 2026,
    sourceRecordId: playerId,
    sourceFingerprint: 'a'.repeat(64),
    sourceSnapshotDate: null,
    sourceDatePrecision: 'OBSERVED',
    firstObservedAt: observedAt,
    policyAdoptedAt: observedAt,
    validFrom: observedAt,
    validUntil: null,
    policyVersion: 'approved-observed-player-snapshot-1',
    retracted: false,
    facet: {
      type: 'POSITION',
      sourcePosition: role,
      ...mapProfessionalSnapshotPosition('NFL', role),
      context: 'ROSTER_SNAPSHOT',
    },
  };
  return {
    provider,
    entityKey: playerId,
    revisionOrdinal: 1n,
    observedAt: new Date(observedAt),
    normalized,
    decisions: [{
      outcome: 'ACCEPTED',
      decidedAt: new Date(observedAt),
      targets: { playerId, operationalEffectiveAt: observedAt },
    }],
  };
}

it.each([
  { role: 'DB', expected: 'KNOWN_UNSUPPORTED_ROLE' },
  { role: 'NEWCODE', expected: 'UNKNOWN' },
  { role: null, expected: 'UNKNOWN' },
])('displays role evidence for $role as $expected with an open bench slot', ({ role, expected }) => {
  const input = {
    playerId,
    sport: 'NFL' as const,
    seasonYear: 2026,
    asOf,
    observations: role === null ? [] : [positionObservation(role)],
  };
  const { positions } = snapshotPositionEligibility(input);
  expect(positions).toEqual([]);
  expect(currentPositionStatus({ ...input, positions })).toEqual({
    positionStatus: expected,
    professionalPositions: role === null ? [] : [role],
  });
  expect(openAcquisitionSlot({
    sport: input.sport,
    rosterId: 'roster-1',
    starters: ['FLEX'],
    bench: 1,
    universalBench: 0,
    positions: new Set(positions),
    entries: [],
  })).toEqual({ slot: 'BENCH', slotIndex: 1 });
});
