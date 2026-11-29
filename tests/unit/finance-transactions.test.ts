import { expect, it, vi } from "vitest";
import type { FaabAccount, Prisma } from "@/generated/prisma/client";
import { auctionWinner } from "@/finance/rules";
import { releaseFaabReservation, reserveFaab, settleFaab } from "@/server/faab";
import { bookFinance } from "@/server/finance";

vi.mock("@/lib/db", () => ({
  getDatabase: () => { throw new Error("Expected a scripted transaction."); },
}));

type Entry = {
  idempotencyKey: string;
  accountId: string;
  type: string;
  reservedDelta: number;
  claimId?: string;
  metadata?: Prisma.InputJsonValue;
  capDelta?: number;
  payrollDelta?: number;
  deadDelta?: number;
  availableAfter?: number;
  balanceDelta?: number;
  balanceAfter?: number;
  reservedAfter?: number;
};

function ledger() {
  const entries = new Map<string, Entry>();
  return {
    findUnique: async ({ where }: { where: { idempotencyKey: string } }) =>
      entries.get(where.idempotencyKey) ?? null,
    create: vi.fn(async ({ data }: { data: Entry }) => {
      if (entries.has(data.idempotencyKey)) throw new Error("Duplicate ledger key.");
      entries.set(data.idempotencyKey, structuredClone(data));
      return data;
    }),
  };
}

it("settles Vickrey and FAAB while a trade hold still encumbers salary cap", async () => {
  const opening = { baseCap: 100, capAdjustment: -5, payroll: 50, deadCap: 5, reserved: 0 };
  const waiver = faabFixture();
  const accounts = new Map(["winner", "runner-up"].map((id) => [id, { id, ...opening }]));
  const financeLedgerEntry = ledger();
  const update = vi.fn(async ({ where, data }: { where: { id: string }; data: Partial<typeof opening> }) => {
    const next = { ...accounts.get(where.id)!, ...data };
    accounts.set(where.id, next);
    return next;
  });
  const tx = {
    ...waiver.tx,
    financeLedgerEntry,
    financeAccount: {
      findUniqueOrThrow: async ({ where }: { where: { id: string } }) => accounts.get(where.id),
      update,
    },
  } as unknown as Prisma.TransactionClient;
  const trade = { proposalId: "trade", version: 1, index: 0 };
  await bookFinance(tx, "winner", "trade:hold", "TRADE_RESERVATION", { reserved: 15 }, trade);
  const bids = [
    { teamId: "winner", maximum: 24, tieRank: 2 },
    { teamId: "runner-up", maximum: 17, tieRank: 1 },
  ];
  for (const bid of bids) {
    await bookFinance(tx, bid.teamId, `bid:${bid.teamId}`, "BID_RESERVATION", { reserved: bid.maximum }, { auctionId: "auction" });
  }
  await reserveFaab(tx, { ...waiver.account }, "first", 8);
  await reserveFaab(tx, { ...waiver.account }, "second", 12);
  const replay = await bookFinance(tx, "winner", "trade:hold", "TRADE_RESERVATION",
    { reserved: 15, cap: 0 }, { index: 0, version: 1, proposalId: "trade" });
  expect(replay.reserved).toBe(39);
  await expect(bookFinance(tx, "winner", "trade:hold", "TRADE_RESERVATION", { reserved: 14 }, trade))
    .rejects.toThrow(/idempotency key/);
  await expect(bookFinance(tx, "winner", "trade:hold", "TRADE_RESERVATION", { reserved: 15 }, { ...trade, version: 2 }))
    .rejects.toThrow(/idempotency key/);
  await expect(bookFinance(tx, "winner", "extra:hold", "BID_RESERVATION", { reserved: 2 }, {}))
    .rejects.toThrow(/Insufficient unreserved/);
  expect(update).toHaveBeenCalledTimes(3);
  expect(financeLedgerEntry.create).toHaveBeenCalledTimes(3);

  const winner = auctionWinner(bids, 1, "VICKREY");
  expect(winner).toEqual({ teamId: "winner", price: 18 });
  for (const bid of bids) {
    await bookFinance(tx, bid.teamId, `release:${bid.teamId}`, "BID_RELEASE", { reserved: -bid.maximum }, { auctionId: "auction" });
  }
  const settled = await bookFinance(tx, winner.teamId, "auction:pay", "AUCTION_SETTLEMENT", { payroll: winner.price }, winner);
  expect(settled).toMatchObject({ reserved: 15, payroll: 68 });
  expect(waiver.account).toMatchObject({ balance: 25, reserved: 20 });
  await expect(reserveFaab(tx, { ...waiver.account }, "extra", 6)).rejects.toThrow(/unreserved FAAB/);
  await releaseFaabReservation(tx, "first", "Claim cancelled.");
  await releaseFaabReservation(tx, "first", "Claim cancelled.");
  expect(await settleFaab(tx, "second")).toMatchObject({ balance: 13, reserved: 0 });
  expect(await settleFaab(tx, "second")).toMatchObject({ balance: 13, reserved: 0 });
  expect(accounts.get("winner")).toMatchObject({ reserved: 15, payroll: 68 });
  expect(accounts.get("runner-up")).toMatchObject({ reserved: 0, payroll: 50 });

  const afterTradeRelease = await bookFinance(tx, "winner", "trade:release", "TRADE_RESERVATION", { reserved: -15 }, trade, false);
  expect(afterTradeRelease).toMatchObject({ reserved: 0, payroll: 68 });
  expect(await bookFinance(tx, "winner", "auction:pay", "AUCTION_SETTLEMENT", { payroll: winner.price }, winner))
    .toEqual(afterTradeRelease);
  await expect(bookFinance(tx, "runner-up", "auction:pay", "AUCTION_SETTLEMENT", { payroll: winner.price }, winner))
    .rejects.toThrow(/idempotency key/);
  await expect(bookFinance(tx, "winner", "auction:pay", "BID_RELEASE", { payroll: winner.price }, winner))
    .rejects.toThrow(/idempotency key/);
  expect(update).toHaveBeenCalledTimes(7);
  expect(financeLedgerEntry.create.mock.calls.map(([{ data }]) => [
    data.accountId, data.reservedDelta, data.payrollDelta, data.availableAfter,
  ])).toEqual([
    ["winner", 15, 0, 25], ["winner", 24, 0, 1], ["runner-up", 17, 0, 23],
    ["winner", -24, 0, 25], ["runner-up", -17, 0, 40], ["winner", 0, 18, 7],
    ["winner", -15, 0, 22],
  ]);
  expect(waiver.updateMany).toHaveBeenCalledTimes(5);
  expect(waiver.faabLedgerEntry.create.mock.calls.map(([{ data }]) => [
    data.claimId, data.balanceDelta, data.reservedDelta, data.balanceAfter, data.reservedAfter,
  ])).toEqual([
    ["first", 0, 8, 25, 8],
    ["second", 0, 12, 25, 20],
    ["first", 0, -8, 25, 12],
    ["second", -12, -12, 13, 0],
  ]);
});

function faabFixture() {
  const account: FaabAccount = {
    id: "waiver-funds", leagueId: "league", teamId: "winner", scope: "UNIVERSAL",
    leagueSportId: null, championshipCycleId: "cycle", openingBalance: 25,
    balance: 25, reserved: 0, createdAt: new Date(0),
  };
  const claims = new Map([["first", 8], ["second", 12]]);
  const faabLedgerEntry = ledger();
  const updateMany = vi.fn(async ({ where, data }: {
    where: { id: string; balance?: { gte: number }; reserved: number | { gte: number } };
    data: { balance?: { decrement: number }; reserved: { increment: number } | { decrement: number } };
  }) => {
    const reservedMatches = typeof where.reserved === "number"
      ? account.reserved === where.reserved
      : account.reserved >= where.reserved.gte;
    if (where.id !== account.id || !reservedMatches || account.balance < (where.balance?.gte ?? 0)) {
      return { count: 0 };
    }
    account.balance -= data.balance?.decrement ?? 0;
    account.reserved += "increment" in data.reserved ? data.reserved.increment : -data.reserved.decrement;
    return { count: 1 };
  });
  const tx = {
    faabLedgerEntry,
    faabAccount: { updateMany },
    waiverClaim: {
      findUniqueOrThrow: async ({ where }: { where: { id: string } }) => {
        const bid = claims.get(where.id);
        if (bid === undefined) throw new Error("Unknown scripted claim.");
        return { bid, faabAccount: { ...account } };
      },
    },
  } as unknown as Prisma.TransactionClient;
  return { tx, account, updateMany, faabLedgerEntry };
}

it("replays FAAB reservations, releases and settlements and records the resulting balances", async () => {
  const { tx, account, updateMany, faabLedgerEntry } = faabFixture();
  const opening = { ...account };
  await reserveFaab(tx, opening, "first", 8);
  // A new claim must use the current reservation total even if its bid fits.
  await expect(reserveFaab(tx, opening, "second", 12)).rejects.toThrow(/unreserved FAAB/);
  expect(account).toMatchObject({ balance: 25, reserved: 8 });
  expect(faabLedgerEntry.create).toHaveBeenCalledTimes(1);
  await reserveFaab(tx, { ...account }, "second", 12);
  await reserveFaab(tx, opening, "first", 8);
  await reserveFaab(tx, { ...account }, "first", 8);
  await expect(reserveFaab(tx, { ...account }, "first", 7)).rejects.toThrow(/idempotency key/);
  await expect(reserveFaab(tx, { ...account, id: "other-account" }, "first", 8)).rejects.toThrow(/idempotency key/);
  expect(updateMany).toHaveBeenCalledTimes(3);
  await expect(reserveFaab(tx, { ...account }, "over-budget", 6)).rejects.toThrow(/unreserved FAAB/);
  expect(account).toMatchObject({ balance: 25, reserved: 20 });
  expect(faabLedgerEntry.create).toHaveBeenCalledTimes(2);

  await releaseFaabReservation(tx, "first", "Claim cancelled.");
  await releaseFaabReservation(tx, "first", "Claim cancelled.");
  await expect(settleFaab(tx, "first")).rejects.toThrow(/released FAAB claim/);
  expect(updateMany).toHaveBeenCalledTimes(5);
  expect(account).toMatchObject({ balance: 25, reserved: 12 });

  expect(await settleFaab(tx, "second")).toMatchObject({ balance: 13, reserved: 0 });
  expect(await settleFaab(tx, "second")).toMatchObject({ balance: 13, reserved: 0 });
  await reserveFaab(tx, opening, "first", 8);
  expect(updateMany).toHaveBeenCalledTimes(6);
  expect(faabLedgerEntry.create.mock.calls.map(([{ data }]) => [
    data.idempotencyKey, data.type, data.balanceDelta, data.reservedDelta, data.balanceAfter, data.reservedAfter,
  ])).toEqual([
    ["faab-reserve:first", "RESERVATION", 0, 8, 25, 8],
    ["faab-reserve:second", "RESERVATION", 0, 12, 25, 20],
    ["faab-release:first", "RESERVATION_RELEASE", 0, -8, 25, 12],
    ["faab-settle:second", "SETTLEMENT", -12, -12, 13, 0],
  ]);
});

it("rejects a release after settlement even when another FAAB hold could cover it", async () => {
  const { tx, account, updateMany, faabLedgerEntry } = faabFixture();
  await reserveFaab(tx, { ...account }, "first", 8);
  await reserveFaab(tx, { ...account }, "second", 12);
  await settleFaab(tx, "first");
  await expect(releaseFaabReservation(tx, "first", "Late cancellation.")).rejects.toThrow(/settled FAAB claim/);
  expect(account).toMatchObject({ balance: 17, reserved: 12 });
  expect(updateMany).toHaveBeenCalledTimes(3);
  expect(faabLedgerEntry.create).toHaveBeenCalledTimes(3);
});
