import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const { createTransport, sendMail } = vi.hoisted(() => {
  const sendMail = vi.fn<(message: {
    from: string;
    to: string;
    subject: string;
    text: string;
  }) => Promise<void>>().mockResolvedValue(undefined);
  return { createTransport: vi.fn(() => ({ sendMail })), sendMail };
});

vi.mock("@better-auth/prisma-adapter", async () => {
  const { memoryAdapter } = await import("better-auth/adapters/memory");
  return {
    prismaAdapter: () => memoryAdapter({ user: [], account: [], session: [], verification: [] }),
  };
});
vi.mock("next/headers", () => ({ headers: vi.fn() }));
vi.mock("next/navigation", () => ({ redirect: vi.fn() }));
vi.mock("nodemailer", () => ({ createTransport }));
vi.mock("@/lib/db", () => ({ getDatabase: vi.fn(() => ({})) }));
vi.mock("@/server/rate-limit", () => ({
  clientIdentity: vi.fn(() => "offline-test"),
  enforceRateLimit: vi.fn(async () => {}),
  RateLimitError: class extends Error {},
}));

const origin = "https://fantasy.example.test";
const redirectTo = origin + "/reset-password";
const mailFrom = "support@example.test";
const email = "manager@example.test";
const password = "initial-test-password";
const newPassword = "updated-test-password";
const resetLifetimeMs = 30 * 60_000;

async function createAccount() {
  const { getAuth } = await import("@/lib/auth");
  const auth = getAuth();
  await auth.api.signUpEmail({ body: { name: "Demo Manager", email, password } });
  return auth.api;
}

function capturedResetToken() {
  expect(sendMail).toHaveBeenCalledTimes(1);
  const [message] = sendMail.mock.calls[0];
  const link = new URL(message.text.split("\n\n")[1]);
  expect(link.origin).toBe(origin);
  expect(link.pathname).toMatch(/^\/api\/auth\/reset-password\/[^/]+$/);
  expect(link.searchParams.get("callbackURL")).toBe(redirectTo);
  expect(message).toEqual({
    from: mailFrom,
    to: email,
    subject: "Reset your Fantasy Evolution password",
    text: "Use this link within 30 minutes to reset your password:\n\n" + link.href,
  });
  return link.pathname.slice("/api/auth/reset-password/".length);
}

describe("password reset through Better Auth", () => {
  beforeEach(() => {
    vi.resetModules();
    vi.clearAllMocks();
    vi.stubEnv("AUTH_SECRET", "offline-only-better-auth-test-secret-6Xr8Jw2");
    vi.stubEnv("AUTH_URL", origin);
    vi.stubEnv("SMTP_URL", "smtp://mail.example.test:25");
    vi.stubEnv("MAIL_FROM", mailFrom);
    vi.setSystemTime(new Date("2026-01-01T00:00:00Z"));
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllEnvs();
  });

  it("returns the same result for known and unknown addresses and mails only the known account", async () => {
    const api = await createAccount();
    const unknown = await api.requestPasswordReset({
      body: { email: "unknown@example.test", redirectTo },
    });
    expect(sendMail).not.toHaveBeenCalled();

    const known = await api.requestPasswordReset({ body: { email, redirectTo } });
    expect(known.status).toBe(true);
    expect(unknown).toEqual(known);
    capturedResetToken();
  });

  it("accepts a fresh token once, changes the password and revokes existing sessions", async () => {
    const api = await createAccount();
    async function signInSession() {
      const response = await api.signInEmail({ body: { email, password }, asResponse: true });
      expect(response.status).toBe(200);
      const cookies = response.headers.getSetCookie().map((cookie) => cookie.split(";")[0]);
      return new Headers({ cookie: cookies.join("; ") });
    }
    const sessionHeaders = [await signInSession(), await signInSession()];
    const sessions = await Promise.all(sessionHeaders.map((headers) => api.getSession({ headers })));
    expect(sessions.map((session) => session?.user.email)).toEqual([email, email]);
    expect(sessions[0]?.session.id).not.toBe(sessions[1]?.session.id);

    await api.requestPasswordReset({ body: { email, redirectTo } });
    const token = capturedResetToken();
    vi.setSystemTime(Date.now() + resetLifetimeMs - 1_000);
    await expect(api.resetPassword({ body: { token, newPassword } })).resolves.toEqual({ status: true });
    await expect(api.resetPassword({ body: { token, newPassword: password } }))
      .rejects.toMatchObject({ body: { code: "INVALID_TOKEN" } });

    for (const headers of sessionHeaders) {
      await expect(api.getSession({ headers })).resolves.toBeNull();
    }
    await expect(api.signInEmail({ body: { email, password } }))
      .rejects.toMatchObject({ body: { code: "INVALID_EMAIL_OR_PASSWORD" } });
    const signedIn = await api.signInEmail({ body: { email, password: newPassword } });
    expect(signedIn.user.email).toBe(email);
  });

  it("rejects an unused token after the 30-minute lifetime without changing the password", async () => {
    const api = await createAccount();
    await api.requestPasswordReset({ body: { email, redirectTo } });
    const token = capturedResetToken();
    vi.setSystemTime(Date.now() + resetLifetimeMs + 1_000);
    await expect(api.resetPassword({ body: { token, newPassword } }))
      .rejects.toMatchObject({ body: { code: "INVALID_TOKEN" } });
    const signedIn = await api.signInEmail({ body: { email, password } });
    expect(signedIn.user.email).toBe(email);
  });

  it.each(["SMTP_URL", "MAIL_FROM"])("disables reset requests when %s is absent", async (missing) => {
    vi.stubEnv(missing, undefined);
    const api = await createAccount();
    await expect(api.requestPasswordReset({ body: { email, redirectTo } })).rejects.toMatchObject({
      body: { code: "RESET_PASSWORD_DISABLED" },
    });
    expect(createTransport).not.toHaveBeenCalled();
    expect(sendMail).not.toHaveBeenCalled();
  });
});
