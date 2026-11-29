import "dotenv/config";
import { randomUUID } from "node:crypto";
import { afterAll, expect, it } from "vitest";
import { getDatabase } from "@/lib/db";
import { createLeague } from "@/server/league";
import { commissionerRelease } from "@/server/roster-administration";
import { currentCompliance, setLineupSlot } from "@/server/rosters";
import { addFreeAgent } from "@/server/rosters";
import { submitWaiver } from "@/server/waivers";

const db = getDatabase();
afterAll(() => db.$disconnect());

it("permits incremental legal overflow repair and records explicit commissioner releases once", async () => {
  const user = await db.user.findUniqueOrThrow({ where: { email: process.env.DEMO_EMAIL } });
  const league = await createLeague(user.id, { name: `Overflow repair ${randomUUID()}`, sports: ["NFL", "NBA"], maxTeams: 2, historical: true, seasonYear: 2084 });
  try {
    const sport = await db.leagueSport.findFirstOrThrow({ where: { leagueId: league.id, sport: "NFL" } });
    const team = await db.fantasyTeam.findFirstOrThrow({ where: { leagueId: league.id } });
    const roster = await db.fantasyRoster.findFirstOrThrow({ where: { teamId: team.id, sport: "NFL" } });
    const entries = [];
    for (let index = 1; index <= 8; index++) {
      const player = await db.player.create({ data: { sport: "NFL", displayName: `Overflow ${randomUUID()}`, isSynthetic: true } });
      entries.push(await db.rosterEntry.create({ data: { leagueId: league.id, teamId: team.id, rosterId: roster.id, playerId: player.id, sport: "NFL", seasonId: sport.seasonId, slot: "BENCH", slotIndex: index } }));
    }
    expect((await currentCompliance(db, team.id, new Date())).breaches[`sportBench:${roster.id}`]).toBe(3);
    await setLineupSlot(user.id, league.id, entries[7].id, "UNIVERSAL_BENCH", "NFL", null, 1);
    expect((await currentCompliance(db, team.id, new Date())).breaches[`sportBench:${roster.id}`]).toBe(2);
    await expect(commissionerRelease(randomUUID(), league.id, entries[6].id, "Unauthorized release attempt")).rejects.toThrow(/commissioner/i);
    await commissionerRelease(user.id, league.id, entries[6].id, "Explicit fixture overflow correction");
    await commissionerRelease(user.id, league.id, entries[6].id, "Idempotent repeat of correction");
    expect(await db.commissionerAuditEvent.count({ where: { targetId: entries[6].id, action: "RELEASE_ROSTER_PLAYER" } })).toBe(1);
    expect(await db.fantasyTransaction.count({ where: { leagueId: league.id, playerId: entries[6].playerId, type: "DROP" } })).toBe(1);
    expect((await currentCompliance(db, team.id, new Date())).breaches[`sportBench:${roster.id}`]).toBe(1);
    await db.rosterEntry.update({ where: { id: entries[5].id }, data: { lockedAt: new Date() } });
    await expect(commissionerRelease(user.id, league.id, entries[5].id, "Locked fixture correction refused")).rejects.toThrow(/locked/i);
    expect((await db.rosterEntry.findUniqueOrThrow({ where: { id: entries[5].id } })).releasedAt).toBeNull();
  } finally { await db.league.delete({ where: { id: league.id } }); }
});

it("admits unrelated NBA acquisition and waiver while NFL overflow stays visible, but enforces shared capacity", async () => {
  const user = await db.user.findUniqueOrThrow({ where: { email: process.env.DEMO_EMAIL } });
  const league = await createLeague(user.id, { name: `Scoped acquisition ${randomUUID()}`, sports: ["NFL", "NBA"], maxTeams: 2, historical: true, seasonYear: 2084 });
  try {
    const team = await db.fantasyTeam.findFirstOrThrow({ where: { leagueId: league.id, managerId: user.id } });
    const nfl = await db.fantasyRoster.findFirstOrThrow({ where: { teamId: team.id, sport: "NFL" }, include: { leagueSport: true } });
    for (let index = 1; index <= 6; index++) {
      const player = await db.player.create({ data: { sport: "NFL", displayName: `Legacy ${randomUUID()}`, isSynthetic: true } });
      await db.rosterEntry.create({ data: { leagueId: league.id, teamId: team.id, rosterId: nfl.id, playerId: player.id, sport: "NFL", seasonId: nfl.leagueSport.seasonId, slot: "BENCH", slotIndex: index } });
    }
    const free = await db.player.create({ data: { sport: "NBA", displayName: `Free ${randomUUID()}`, isSynthetic: true } });
    const waiver = await db.player.create({ data: { sport: "NBA", displayName: `Waiver ${randomUUID()}`, isSynthetic: true } });
    await expect(addFreeAgent(user.id, league.id, free.id, "NBA")).resolves.toMatchObject({ playerId: free.id, slot: "BENCH" });
    await expect(submitWaiver(user.id, { leagueId: league.id, sport: "NBA", addPlayerId: waiver.id, bid: 0 })).resolves.toMatchObject({ addPlayerId: waiver.id });
    expect((await currentCompliance(db, team.id, new Date())).reasons.join(" ")).toMatch(/NFL.*6\/5 bench/);
    for (let index = 1; index <= 6; index++) {
      const shared = await db.player.create({ data: { sport: "NFL", displayName: `Shared ${randomUUID()}`, isSynthetic: true } });
      await db.rosterEntry.create({ data: { leagueId: league.id, teamId: team.id, rosterId: nfl.id, playerId: shared.id, sport: "NFL", seasonId: nfl.leagueSport.seasonId, slot: "UNIVERSAL_BENCH", slotIndex: index } });
    }
    await expect(addFreeAgent(user.id, league.id, waiver.id, "NBA")).rejects.toThrow(/noncompliance/i);
  } finally { await db.league.delete({ where: { id: league.id } }); }
});
