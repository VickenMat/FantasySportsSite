import { describe, expect, it, vi } from "vitest";
import type { Prisma, Sport } from "@/generated/prisma/client";
import { getDatabase } from "@/lib/db";
import { buildPickOrder, chooseAutomaticPlayer, makePick, queuePlayer, teamForPick } from "@/server/draft";
import { hasGameplayTable } from "@/server/gameplay-storage";
import { createLeagueSchema, historicalReplayAuthorized, seasonMetadata } from "@/server/league";
import { roundRobinPairings } from "@/server/matchups";
import { checkDraftBeforeProfessionalStart } from "@/server/professional-calendar";
import { previewSelectedSeasons } from "@/server/scheduling";
import { configSchema, defaultSlots } from "@/simulation/config";

const sports = ["NFL", "NBA", "MLB", "NHL"] as const;

vi.mock("@/lib/db", () => ({ getDatabase: vi.fn() }));
vi.mock("@/server/gameplay-storage", async (importOriginal) => ({
  ...await importOriginal<typeof import("@/server/gameplay-storage")>(),
  hasGameplayTable: vi.fn(),
}));

describe("Sport draft mutations", () => {
  it.each(["NFL", "NBA"] as const)("appends to the private %s queue after earlier ranks are removed", async (sport) => {
    const tx = {
      draft: { findUniqueOrThrow: vi.fn().mockResolvedValue({ leagueId: "league", sport, status: "ACTIVE" }) },
      leagueMember: { findUnique: vi.fn().mockResolvedValue({ fantasyTeam: { id: "team" } }) },
      player: { findUniqueOrThrow: vi.fn().mockResolvedValue({ sport }) },
      draftQueueEntry: {
        findFirst: vi.fn().mockResolvedValue({ rank: 2 }),
        upsert: vi.fn(),
      },
    };
    const database = { $transaction: vi.fn((work: (client: typeof tx) => Promise<unknown>) => work(tx)) };
    await vi.mocked(getDatabase).withImplementation(() => database as unknown as ReturnType<typeof getDatabase>, async () => {
      await vi.mocked(hasGameplayTable).withImplementation(async () => false, async () => {
        await queuePlayer("manager", "draft", "player");
      });
    });
    expect(tx.draftQueueEntry.findFirst).toHaveBeenCalledWith({
      where: { draftId: "draft", teamId: "team" }, orderBy: { rank: "desc" }, select: { rank: true },
    });
    expect(tx.draftQueueEntry.upsert).toHaveBeenCalledWith(expect.objectContaining({
      create: { draftId: "draft", teamId: "team", playerId: "player", rank: 3 },
    }));
  });

  it("rejects an automatic selection for an earlier turn before writing it", async () => {
    const tx = {
      draft: { findUniqueOrThrow: vi.fn().mockResolvedValue({ currentPick: 2, status: "ACTIVE" }) },
    };
    await expect(makePick({
      userId: "commissioner",
      draftId: "b1476438-5350-4824-b79d-4c2886736300",
      playerId: "dc584484-0a54-42a8-8ed3-13cc40572047",
      automatic: true,
      expectedPick: 1,
    }, tx as unknown as Prisma.TransactionClient)).rejects.toThrow("The draft pick changed before selection");
  });
});

describe("M3.6 league configuration", () => {
  it("restricts Historical Replay to tests and allowlisted non-production administrators", () => {
    expect(historicalReplayAuthorized("demo@example.test", { NODE_ENV: "production", DEMO_EMAIL: "demo@example.test", HISTORICAL_REPLAY_ADMIN_EMAILS: "" })).toBe(false);
    expect(historicalReplayAuthorized("manager@example.test", { NODE_ENV: "development", DEMO_EMAIL: "demo@example.test", HISTORICAL_REPLAY_ADMIN_EMAILS: "admin@example.test" })).toBe(false);
    expect(historicalReplayAuthorized("admin@example.test", { NODE_ENV: "development", DEMO_EMAIL: "demo@example.test", HISTORICAL_REPLAY_ADMIN_EMAILS: "admin@example.test" })).toBe(true);
    expect(historicalReplayAuthorized("fixture@example.test", { NODE_ENV: "test", DEMO_EMAIL: undefined, HISTORICAL_REPLAY_ADMIN_EMAILS: undefined })).toBe(true);
  });
  it("accepts every league size from 2 through 16 and defaults to 12", () => {
    for (let teams = 2; teams <= 16; teams++) {
      expect(createLeagueSchema.parse({ name: "Size Test", sports: ["NFL"], maxTeams: teams }).maxTeams).toBe(teams);
      expect(configSchema.parse({ sport: "NFL", teams }).teams).toBe(teams);
    }
    expect(createLeagueSchema.parse({ name: "Default Size" }).maxTeams).toBe(12);
  });

  it("accepts all 15 nonempty sport combinations and defaults to all four", () => {
    const combinations: Sport[][] = [];
    for (let mask = 1; mask < 16; mask++) combinations.push(sports.filter((_, index) => mask & (1 << index)) as Sport[]);
    expect(combinations).toHaveLength(15);
    for (const selection of combinations) expect(createLeagueSchema.parse({ name: "Combination", sports: selection }).sports).toEqual(selection);
    expect(createLeagueSchema.parse({ name: "Default Sports" }).sports).toEqual(sports);
  });

  it("models Dynasty, Redraft, keepers, privacy, and spanning seasons", () => {
    expect(createLeagueSchema.parse({ name: "Dynasty League" })).toMatchObject({ format: "DYNASTY", visibility: "PRIVATE" });
    expect(createLeagueSchema.parse({ name: "Keeper League", format: "REDRAFT", keeperLimits: { NFL: 2 } })).toMatchObject({ format: "REDRAFT", keeperLimits: { NFL: 2 } });
    expect(seasonMetadata("NBA", new Date("2026-11-01T00:00:00Z"))).toEqual({ startYear: 2026, label: "2026-27" });
    expect(seasonMetadata("NHL", new Date("2026-02-01T00:00:00Z"))).toEqual({ startYear: 2025, label: "2025-26" });
    expect(seasonMetadata("NFL", new Date("2026-02-01T00:00:00Z"))).toEqual({ startYear: 2026, label: "2026" });
  });
});

describe("M3.6 draft and schedule invariants", () => {
  it("uses accepted calendar dates from later pages for NFL, NBA, MLB and NHL", async () => {
    const now = new Date("2026-01-10T00:00:00Z");
    const openings = { NFL: "2026-09-10", NBA: "2026-10-20", MLB: "2026-03-27", NHL: "2026-10-07" };
    const seasons = sports.map(sport => ({ id: sport, sport, startYear: 2026, label: "2026" }));
    const filler = seasons.flatMap(({ id, sport }) => Array.from({ length: 1_000 }, (_, index) => ({
      id: `${sport}-${String(index).padStart(4, "0")}`, sport, provider: "fixture", entityKey: "unaccepted",
      observedAt: now, revisionOrdinal: 1n, normalized: {},
      decisions: [{ version: 1, outcome: "QUARANTINED", decidedAt: now, targets: { seasonId: id } }],
    })));
    const calendars = seasons.map(({ id, sport }) => ({
      id: `calendar-${sport}`, sport, provider: "fixture", entityKey: sport, observedAt: now, revisionOrdinal: 1n,
      normalized: {
        kind: "SEASON_DATE_SNAPSHOT", seasonStartYear: 2026, label: "2026",
        regularSeasonStartsOn: openings[sport], regularSeasonEndsOn: sport === "MLB" ? "2026-09-28" : "2027-04-15",
        sourceZone: "America/New_York", precision: "DAY", sourceRecordId: sport,
        reviewedFactsFingerprint: "a".repeat(64), proofKind: "REVIEWED_OFFICIAL_PUBLIC_CALENDAR_FACTS",
        independentlyVerified: true, firstObservedAt: now.toISOString(), policyAdoptedAt: now.toISOString(),
        validFrom: now.toISOString(), retracted: false, policyVersion: "approved-season-date-snapshot-1",
      },
      decisions: [
        { version: 2, outcome: "QUARANTINED", decidedAt: new Date("2026-01-11"), targets: { seasonId: id } },
        { version: 1, outcome: "ACCEPTED", decidedAt: now, targets: { seasonId: id, operationalEffectiveAt: now.toISOString() } },
      ],
    }));
    const observations = [...filler, ...calendars].sort((a, b) => a.id < b.id ? -1 : 1);
    const findObservations = vi.fn(async (query: {
      take: number; where: { id?: { gt: string }; decisions?: { some: { targets: { equals: string } } } };
      include: { decisions: { where: { decidedAt: { lte: Date } }; take: number } };
    }) => {
      const seasonId = query.where.decisions?.some.targets.equals;
      const decisions = query.include.decisions;
      return observations
        .filter(row => row.id > (query.where.id?.gt ?? "") &&
          (!seasonId || row.decisions.some(decision => decision.targets.seasonId === seasonId)))
        .slice(0, query.take)
        .map(row => ({ ...row, decisions: row.decisions.filter(decision => decision.decidedAt <= decisions.where.decidedAt.lte).slice(0, decisions.take) }));
    });
    const client = {
      season: { findMany: async () => seasons },
      professionalSeasonScheduleRevision: { findMany: async () => [], findFirst: async () => null },
      professionalDataObservation: { findMany: findObservations },
    } as unknown as Prisma.TransactionClient;
    const previews = await previewSelectedSeasons(client, { sports, seasonOffset: 0, competitionType: "CUMULATIVE", now });
    expect(findObservations.mock.calls.length).toBeGreaterThan(1);
    expect(previews.map(row => row.sport)).toEqual(sports);
    for (const preview of previews) {
      const opening = openings[preview.sport];
      expect(preview).toMatchObject({ status: "PENDING_DATA", seasonStartYear: 2026, draftDeadlineAt: null,
        firstScoringAt: null, verifiedDateScope: { regularSeasonStartsOn: opening } });
      const endsBeforeOpening = new Date(`${opening}T03:59:59Z`);
      const endsOnOpening = new Date(`${opening}T04:00:00Z`);
      const input = { seasonId: preview.sport, asOf: now };
      findObservations.mockClear();
      expect(await checkDraftBeforeProfessionalStart(client, { ...input, endsAt: endsBeforeOpening }))
        .toMatchObject({ verified: true, allowed: true });
      expect(findObservations.mock.calls.map(([query]) => query.where.id?.gt))
        .toEqual([undefined, `${preview.sport}-0999`]);
      expect(await checkDraftBeforeProfessionalStart(client, { ...input, endsAt: endsOnOpening }))
        .toMatchObject({ verified: true, allowed: false });
    }
  });

  it("snakes correctly for every supported league size", () => {
    for (let size = 2; size <= 16; size++) {
      const order = Array.from({ length: size }, (_, index) => `T${index + 1}`);
      for (let pick = 1; pick <= size; pick++) expect(teamForPick(order, pick)).toBe(order[pick - 1]);
      for (let pick = 1; pick <= size; pick++) expect(teamForPick(order, size + pick)).toBe(order[size - pick]);
      expect(buildPickOrder(order, 2)).toHaveLength(size * 2);
    }
  });

  it("supports retained players by removing only that franchise's later picks", () => {
    expect(buildPickOrder(["A", "B"], 3, new Map([["A", 1]]))).toEqual(["A", "B", "B", "A", "B"]);
  });

  it("creates two-team and odd-team rounds with byes and no phantom teams", () => {
    expect(roundRobinPairings(["A", "B"], 3)).toEqual([
      { round: 1, homeTeamId: "A", awayTeamId: "B" }, { round: 2, homeTeamId: "A", awayTeamId: "B" }, { round: 3, homeTeamId: "A", awayTeamId: "B" },
    ]);
    const odd = roundRobinPairings(["A", "B", "C"], 3);
    expect(odd).toHaveLength(3);
    expect(new Set(odd.flatMap(({ homeTeamId, awayTeamId }) => [homeTeamId, awayTeamId]))).toEqual(new Set(["A", "B", "C"]));
  });

  it("selects deterministic position-fitting computer picks", () => {
    const candidates = [{ id: "qb", positions: ["QB"] }, { id: "rb", positions: ["RB"] }];
    expect(chooseAutomaticPlayer("NFL", defaultSlots.NFL, [], candidates)?.id).toBe("qb");
    const oneQuarterback = [{ id: "owned-qb", positions: ["QB"] }];
    expect(chooseAutomaticPlayer("NFL", defaultSlots.NFL, oneQuarterback, candidates)?.id).toBe("qb");
    expect(chooseAutomaticPlayer("NFL", defaultSlots.NFL, [...oneQuarterback, { id: "owned-second", positions: ["QB"] }], candidates)?.id).toBe("rb");
    const twoFlexOverride = defaultSlots.NFL.map((slot) => slot === "SUPERFLEX" ? "FLEX" : slot);
    expect(chooseAutomaticPlayer("NFL", twoFlexOverride, oneQuarterback, candidates)?.id).toBe("rb");
  });
});
