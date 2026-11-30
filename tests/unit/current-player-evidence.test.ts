import { expect, it, vi } from 'vitest';
import { getDatabase } from '@/lib/db';
import { currentPlayerEvidence } from '@/server/current-player-evidence';

vi.mock('@/lib/db', () => ({ getDatabase: vi.fn() }));

it('preserves complete, ordered current eligibility across a large player and observation inventory', async () => {
  const asOf = new Date('2026-11-30');
  const earlier = new Date('2026-10-01');
  const later = new Date('2026-11-01');
  const playerIds = Array.from({ length: 4_000 }, (_, i) => `player-${i}`).reverse();
  const [unknownPlayer, revisedPlayer] = playerIds;
  const finalPlayer = playerIds.at(-1)!;
  const listed = (playerId: string, code: string) => ({
    id: `${playerId}:${code}`, playerId, kind: 'LISTED', position: { code },
    knownAt: earlier, effectiveAt: earlier, season: { startYear: 2026 },
  });
  const uuid = (i: number) => `00000000-0000-4000-8000-${String(i).padStart(12, '0')}`;
  const decision = (playerId: string, outcome: string, version = 1) => ({
    version, outcome, decidedAt: earlier, targets: { playerId },
  });
  const observation = (i: number, category: string, revisionOrdinal: bigint | null, publishedAt: Date | null) => ({
    id: uuid(i), category, provider: 'fixture', entityKey: `stream-${i % playerIds.length}`,
    revisionOrdinal, publishedAt, effectiveAt: publishedAt, observedAt: earlier,
    normalized: {}, decisions: [decision(playerIds[i % playerIds.length], 'PENDING_DATA')],
  });
  const revision = (i: number, ordinal: bigint | null, publishedAt: Date, code: string) => ({
    ...observation(i, 'POSITION_REVISION', ordinal, publishedAt), entityKey: 'position-revision',
    decisions: [
      decision(revisedPlayer, 'QUARANTINED', 2),
      { ...decision(revisedPlayer, 'ACCEPTED'), targets: {
        playerId: revisedPlayer, originalEvidenceId: `${revisedPlayer}:QB`,
        replacementEvidenceIds: [`${revisedPlayer}:${code}`],
      } },
    ],
  });
  const rows = Array.from({ length: 40_000 }, (_, i) =>
    observation(i, 'PLAYER_SNAPSHOT', BigInt(Math.floor(i / playerIds.length)), null));
  rows[1] = revision(1, null, later, 'WR');
  rows[20_000] = revision(20_000, null, earlier, 'RB');
  rows[35_000] = revision(35_000, 10n, later, 'RB');
  rows[38_000] = revision(38_000, null, later, 'TE');
  rows[39_999] = {
    ...observation(39_999, 'TEAM_ASSIGNMENT', 1n, earlier),
    normalized: { kind: 'TEAM_ASSIGNMENT', player: { provider: 'fixture', externalId: finalPlayer },
      team: null, seasonStartYear: 2026, assignment: 'FREE_AGENT' },
    decisions: [decision(finalPlayer, 'ACCEPTED')],
  };
  rows.push(revision(40_000, null, new Date('2026-12-01'), 'WR'));

  const readObservationIds: string[] = [];
  const findObservations = vi.fn(async (query: {
    take?: number; orderBy?: { id: string };
    where: { id?: { gt: string }; sport: string; OR: [{ publishedAt: { lte: Date } }] };
    include: { decisions: { orderBy: { version: string } } };
  }) => {
    const after = query.where.id?.gt ?? '';
    const cutoff = query.where.OR[0].publishedAt.lte;
    const page = rows.filter(row => row.id > after && (!row.publishedAt || row.publishedAt <= cutoff)).slice(0, query.take);
    expect(query.take).toBe(1_000);
    expect(query.orderBy).toEqual({ id: 'asc' });
    expect(query.include.decisions.orderBy).toEqual({ version: 'desc' });
    readObservationIds.push(...page.map(row => row.id));
    return page;
  });
  const findPositions = vi.fn(async (query: { where: { playerId: { in: string[] } } }) =>
    query.where.playerId.in.flatMap(id => id === unknownPlayer ? [] :
      (id === revisedPlayer ? ['QB', 'WR', 'RB', 'TE'] : ['QB']).map(code => listed(id, code))));
  const database = {
    playerPositionEvidence: { findMany: findPositions },
    professionalDataObservation: { findMany: findObservations },
  };
  await vi.mocked(getDatabase).withImplementation(() => database as unknown as ReturnType<typeof getDatabase>, async () => {
    const result = await currentPlayerEvidence({ playerIds: [...playerIds, unknownPlayer], sport: 'NFL', seasonYear: 2026, asOf });
    expect([...result.keys()]).toEqual(playerIds);
    expect([...result.values()].map(row => row.positions)).toEqual(
      playerIds.map(id => id === unknownPlayer ? [] : id === revisedPlayer ? ['WR'] : ['QB']));
    expect(result.get(unknownPlayer)).toMatchObject({ positionsAvailable: false, positionStatus: 'UNKNOWN', currentTeam: null });
    expect(result.get(finalPlayer)).toMatchObject({ positionStatus: 'SUPPORTED', teamStatus: 'SOURCE_RECORDED', currentTeam: { code: 'FA' } });
  });
  expect(findObservations.mock.calls.length).toBeGreaterThan(1);
  expect(readObservationIds).toEqual(rows.slice(0, -1).map(row => row.id));
  expect(findPositions.mock.calls.length).toBeGreaterThan(1);
  expect(findPositions.mock.calls.flatMap(([query]) => query.where.playerId.in)).toEqual(playerIds);
});
