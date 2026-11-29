import {computerTimeZone} from './timezone';
/** Persistent owner intent, conversations and acceptance; never an execution queue. */
import type { DatabaseSync } from 'node:sqlite';
import { randomUUID, createHash } from 'node:crypto';
import { readFileSync, lstatSync, realpathSync, readdirSync } from 'node:fs';
import { resolve, join } from 'node:path';
export type Json = Record<string, unknown>;
export type ProductMessage = {
    id: string;
    at: string;
    actor: 'owner' | 'orchestrator';
    kind: string;
    text: string;
};
export type ProductRequest = {
    id: string;
    title: string;
    description: string;
    category: string;
    priority: number;
    affectedPages: string[];
    expectedBehavior: string;
    attachments: {
        name: string;
        type: 'text/plain';
        text: string;
    }[];
    status: string;
    revision: number;
    createdAt: string;
    updatedAt: string;
    thread: ProductMessage[];
    plans: ProductPlan[];
    taskIds: string[];
    verificationOnly?: boolean;
    analysisRequested?: boolean;
    analysisClaimedRevision?: number;
    analysisStatus?: string;
    approvedPlanFingerprint?: string;
};
export type ProductPlan = {
    id: string;
    fingerprint: string;
    requestRevision: number;
    method: string;
    interpretation: string;
    implementationFiles: string[];
    alternatives: string[];
    recommendedApproach: string;
    dependencies: string[];
    requiredPermissions: string[];
    acceptanceCriteria: string[];
    testPlan: string[];
    effort: {
        range: string;
        uncertainty: string;
    };
    risks: string[];
    questions: string[];
    authority: {
        status: string;
        reason: string;
        parentTaskIds: string[];
    };
    contextFiles: {
        path: string;
        sha256: string;
    }[];
    design?: Json;
    managedRunId?: string;
};
export type ManualPacket = {
    id: string;
    requestId: string;
    planFingerprint: string;
    title: string;
    whatChanged: string;
    why: string;
    url: string;
    fixture: string;
    preconditions: string[];
    steps: {
        action: string;
        expected: string;
    }[];
    edgeCases: string[];
    automatedEvidence: string[];
    screenshots: string[];
    limitations: string[];
    cleanup: string[];
    status: string;
    implementationVerified: boolean;
    verifiedSourceFiles?: {
        path: string;
        sha256: string;
    }[];
    verifiedTaskId?: string;
    verifiedOutputFingerprint?: string;
    deliveryProof?: string;
    feedback: {
        at: string;
        decision: string;
        text: string;
    }[];
};
export type ProductNotification = {
    id: string;
    kind: string;
    severity: string;
    title: string;
    summary: string;
    createdAt: string;
    updatedAt: string;
    read: boolean;
    requestId?: string;
    taskId?: string;
    packetId?: string;
    requiredAction: string;
};
const categories = new Set(['minor_change', 'bug', 'feature', 'redesign', 'gameplay', 'research', 'technical', 'priority']);
const idPattern = /^[a-f0-9-]{36}$/;
const credential = /(?:Bearer\s+[A-Za-z0-9._-]{12}|sk-(?:proj-)?[A-Za-z0-9_-]{12}|postgres(?:ql)?:\/\/|(?:password|authorization|api.?key|access_token)\s*[:=]\s*[^\s]{5,})/i;
const sha = (s: string) => createHash('sha256').update(s).digest('hex');
const stable = (v: unknown): string => Array.isArray(v) ? '[' + v.map(stable).join(',') + ']' : v && typeof v === 'object' ? '{' + Object.entries(v).filter(([, x]) => x !== undefined).sort(([a], [b]) => a < b ? -1 : a > b ? 1 : 0).map(([k, x]) => JSON.stringify(k) + ':' + stable(x)).join(',') + '}' : JSON.stringify(v) ?? 'null';
export const productFingerprint = (v: unknown) => sha(stable(v));
const obj = (x: unknown): Json => { if (!x || typeof x !== 'object' || Array.isArray(x))
    throw Error('A structured product action is required.'); return x as Json; };
const text = (v: unknown, max = 12000) => { if (typeof v !== 'string' || !v.trim() || v.length > max || credential.test(v) || /[\u0000-\u0008\u000b\u000c\u000e-\u001f]/.test(v))
    throw Error('Use bounded plain text without credentials.'); return v.trim(); };
const strings = (v: unknown, max = 30) => { if (!Array.isArray(v) || v.length > max)
    return [] as string[]; return v.map(x => text(x, 500)); };
const when = () => new Date().toISOString();
const msg = (actor: ProductMessage['actor'], kind: string, value: string): ProductMessage => ({ id: randomUUID(), at: when(), actor, kind, text: value });
function localPage(value: string) { try {
    return value.startsWith('/') && !value.startsWith('//') && !value.includes(String.fromCharCode(92)) && ![...value].some(c => c.charCodeAt(0) <= 32) && new URL(value, 'http://localhost:3000').origin === 'http://localhost:3000';
}
catch {
    return false;
} }
function document(repo: string, name: string, fallback: unknown) { try {
    const p = join(repo, name);
    if (realpathSync(p) !== p || lstatSync(p).isSymbolicLink() || lstatSync(p).size > 8 * 1024 * 1024)
        return fallback;
    return JSON.parse(readFileSync(p, 'utf8'));
}
catch {
    return fallback;
} }
function source(repo: string, name: string) { if (!/^(?:src\/(?:app|components|server|rosters|positions|simulation)|tests\/(?:unit|integration|e2e)|control-center\/ui)\/[A-Za-z0-9_./[\]-]+\.(?:tsx?|mjs|py)$/.test(name) || name.includes('..'))
    return null; const base = realpathSync(repo), p = resolve(base, name); try {
    if (!p.startsWith(base + '/') || realpathSync(p) !== p || lstatSync(p).isSymbolicLink() || lstatSync(p).size > 128 * 1024)
        return null;
    return { path: name, sha256: sha(readFileSync(p, 'utf8')) };
}
catch {
    return null;
} }
function appFiles(repo: string) { const result: string[] = []; const visit = (name: string, depth = 0) => { if (depth > 9 || result.length >= 800)
    return; try {
    for (const e of readdirSync(join(repo, name), { withFileTypes: true })) {
        if (e.isSymbolicLink())
            continue;
        const n = name + '/' + e.name;
        if (e.isDirectory())
            visit(n, depth + 1);
        else if (/\.(ts|tsx|py|mjs)$/.test(n))
            result.push(n);
    }
}
catch { } }; for (const p of ['src/app', 'src/server', 'src/components', 'src/rosters', 'src/positions', 'tests/unit', 'tests/integration', 'tests/e2e', 'control-center/ui'])
    visit(p); return result; }
function grants(repo: string) { const q = document(repo, 'docs/automation/TASK_QUEUE.json', { tasks: [] }) as {
    tasks: Json[];
}; const g = document(repo, 'docs/automation/DEVELOPMENT_TASKS.json', { tasks: {} }) as {
    tasks: Record<string, Json>;
}; return q.tasks.filter(t => t.execution_kind === 'writable_implementation' && g.tasks[String(t.id)]).map(t => ({ id: String(t.id), status: String(t.status), development: obj(t.development), actions: strings(obj(t.authorization_scope).actions) })); }
export class ProductStore {
    constructor(private db: DatabaseSync, private repo: string) { db.exec(`CREATE TABLE IF NOT EXISTS cc_product_requests(id TEXT PRIMARY KEY,record TEXT NOT NULL);CREATE TABLE IF NOT EXISTS cc_product_events(id TEXT PRIMARY KEY,at TEXT NOT NULL,kind TEXT NOT NULL,request_id TEXT,payload TEXT NOT NULL);CREATE INDEX IF NOT EXISTS cc_product_event_at ON cc_product_events(at);CREATE TABLE IF NOT EXISTS cc_product_notifications(id TEXT PRIMARY KEY,dedupe TEXT UNIQUE NOT NULL,record TEXT NOT NULL);CREATE TABLE IF NOT EXISTS cc_product_packets(id TEXT PRIMARY KEY,record TEXT NOT NULL);CREATE TABLE IF NOT EXISTS cc_product_mutations(id TEXT PRIMARY KEY,request_hash TEXT NOT NULL,result TEXT NOT NULL);`); }
    request(id: unknown) { if (typeof id !== 'string' || !idPattern.test(id))
        throw Error('A valid product request identifier is required.'); const row = this.db.prepare('SELECT record FROM cc_product_requests WHERE id=?').get(id); if (!row)
        throw Error('Product request not found.'); return JSON.parse(String(row.record)) as ProductRequest; }
    private save(r: ProductRequest) { r.updatedAt = when(); this.db.prepare('INSERT OR REPLACE INTO cc_product_requests VALUES(?,?)').run(r.id, JSON.stringify(r)); }
    private event(kind: string, requestId: string | null, payload: unknown) { this.db.prepare('INSERT INTO cc_product_events VALUES(?,?,?,?,?)').run(randomUUID(), when(), kind, requestId, JSON.stringify(payload)); }
    private notify(key: string, value: Omit<ProductNotification, 'id' | 'createdAt' | 'updatedAt' | 'read'>) { const row = this.db.prepare('SELECT record FROM cc_product_notifications WHERE dedupe=?').get(key); const old = row ? JSON.parse(String(row.record)) as ProductNotification : null; const fingerprint = productFingerprint(value); if (old && productFingerprint(Object.fromEntries(Object.entries(old).filter(([k]) => !['id', 'createdAt', 'updatedAt', 'read'].includes(k)))) === fingerprint)
        return; const record = { ...value, id: old?.id ?? randomUUID(), createdAt: old?.createdAt ?? when(), updatedAt: when(), read: false }; this.db.prepare('INSERT OR REPLACE INTO cc_product_notifications VALUES(?,?,?)').run(record.id, key, JSON.stringify(record)); }
    private currentPlan(r: ProductRequest, fp: unknown, recheckSource = true) { const p = r.plans.find(p => p.fingerprint === fp); if (!p || p.requestRevision !== r.revision || productFingerprint({ ...p, id: undefined, fingerprint: undefined }) !== p.fingerprint)
        throw Error('The request or plan changed. Prepare and review the current plan.'); if (recheckSource && p.contextFiles.some(f => source(this.repo, f.path)?.sha256 !== f.sha256))
        throw Error('Affected implementation changed; prepare a fresh product plan.'); return p; }
    buildPlan(r: ProductRequest): ProductPlan {
        const files = appFiles(this.repo), terms = (r.title + ' ' + r.description + ' ' + r.affectedPages.join(' ')).toLowerCase().match(/[a-z]{4,}/g) ?? [];
        const stop = new Set(['that', 'with', 'this', 'from', 'should', 'please', 'request', 'change', 'have', 'when', 'owner', 'feature', 'test']);
        const keywords = [...new Set(terms)].filter(x => !stop.has(x)).slice(0, 30);
        const ranked = files.map(path => ({ path, score: keywords.reduce((n, k) => n + (path.toLowerCase().includes(k) ? 1 : 0), 0) })).filter(f => f.score > 0).sort((a, b) => b.score - a.score || a.path.localeCompare(b.path)).slice(0, 12).map(f => source(this.repo, f.path)).filter((x): x is {
            path: string;
            sha256: string;
        } => !!x);
        const selected = ranked.map(x => x.path), parents = grants(this.repo).filter(g => selected.length > 0 && selected.every(p => (g.development.writable_paths as string[]).includes(p)));
        const protectedIntent = /\b(?:v10|m7|purchase|top.?up|paid api|force.push|reset.{0,20}database|backfill|migration)\b/i.test(r.title + ' ' + r.description);
        const gameplay = r.category === 'gameplay', security = selected.some(x => x.startsWith('control-center/'));
        const authority = protectedIntent ? { status: 'restricted', reason: 'This request mentions a separately gated or prohibited action. Planning grants no execution permission.', parentTaskIds: [] } : gameplay ? { status: 'requires_product_decision', reason: 'Gameplay changes need a separate exact product decision and implementation scope review.', parentTaskIds: [] } : security ? { status: 'requires_security_review', reason: 'Administrative decision surfaces are security-critical; this request needs exact renewed scope review.', parentTaskIds: [] } : parents.length ? { status: 'within_existing_exact_grant', reason: 'Candidate paths fit an existing grant; the controller must still verify the exact task, dependencies, attempts and current authorization.', parentTaskIds: parents.map(p => p.id) } : { status: 'requires_scope_review', reason: 'No existing exact file/check/data grant covers this draft. A trusted scoped task proposal must be reviewed before admission.', parentTaskIds: [] };
        const p: ProductPlan = { id: randomUUID(), fingerprint: '', requestRevision: r.revision, method: 'deterministic_repository_context', interpretation: `${r.title}: ${r.description}${r.thread.filter(m => m.actor === 'owner' && m.kind === 'feedback').length ? ' Owner feedback is retained in this revision and must be considered before implementation.' : ''}`, implementationFiles: selected, alternatives: ['Use the existing components and service boundaries with a focused change.', 'Split the request into bounded phases if it spans several features.', 'Defer implementation until missing product decisions or evidence are available.'], recommendedApproach: r.category === 'redesign' ? 'Review the design phases below, revise the proposal in this thread, and approve the intended design before scoped implementation.' : 'Confirm the expected behavior, inspect the matched repository files, then use an exact reviewed grant and the existing implementation/test/independent-review workflow.', dependencies: [], requiredPermissions: [authority.reason, 'Preserve $0 spending, V9, frozen D1–D6, existing data and owner pause.'], acceptanceCriteria: [r.expectedBehavior, 'Preserve confirmed gameplay and authentication behavior.', 'Verify the change with relevant automated checks and explicit owner testing where required.'], testPlan: ['Reproduce the requested behavior with an isolated fixture.', 'Run the targeted existing tests for the affected implementation.', 'Verify responsive/accessibility behavior where the UI is affected.', 'Prepare an owner acceptance packet; automated success does not establish owner acceptance.'], effort: { range: r.category === 'redesign' ? 'Several implementation phases; estimate after design review.' : 'One to several bounded changes; estimate after reproduction and file review.', uncertainty: 'High until the exact implementation and scope have been reviewed; no completion-time claim.' }, risks: [...(ranked.length ? [] : ['No repository filename match was established; deeper inspection is needed.']), 'Filename/context matching is deterministic discovery, not semantic certification or execution authorization.', ...(protectedIntent ? ['Restricted actions remain gated regardless of natural-language instructions.'] : [])], questions: [...(r.expectedBehavior.length < 20 ? ['What observable result and edge cases should define completion?'] : []), ...(gameplay ? ['Which confirmed gameplay rule is intentionally being changed, and what exact replacement should be approved?'] : []), ...(r.category === 'redesign' ? ['Which navigation and page hierarchy should the owner approve before implementation?'] : [])], authority, contextFiles: ranked };
        if (r.category === 'redesign')
            p.design = { navigation: files.filter(f => /src\/app\/.+page\.tsx$/.test(f)).slice(0, 40), pageHierarchy: 'Start from the actual route inventory; agree the proposed hierarchy in this thread.', designSystem: 'Reuse existing typography, spacing, contrast and component tokens unless explicitly revised.', components: selected, responsive: ['Desktop', 'Tablet', 'Mobile', '200% reflow'], accessibility: ['Keyboard order', 'Visible focus', 'Semantic labels', 'Contrast', 'Reduced motion'], visualAcceptance: ['Owner-reviewed screenshots for affected pages', 'No layout overflow at supported sizes'], phases: ['Inventory and owner design review', 'Bounded component/navigation implementation', 'Responsive/accessibility verification', 'Owner manual acceptance'] };
        p.fingerprint = productFingerprint({ ...p, id: undefined, fingerprint: undefined });
        return p;
    }
    private addPlan(r: ProductRequest) { if (r.plans.length >= 100 || r.thread.length >= 500)
        throw Error('Request history reached its bounded size; retain it and open a linked follow-up.'); const p = this.buildPlan(r); r.plans.push(p); r.status = 'plan_ready'; r.thread.push(msg('orchestrator', 'repository_plan', `Prepared a repository-informed draft with ${p.implementationFiles.length} matched files. Method: deterministic repository context, not an AI reasoning claim. ${p.authority.reason} ${p.questions.join(' ')}`)); this.save(r); this.event('plan_prepared', r.id, { fingerprint: p.fingerprint, method: p.method }); this.notify('plan:' + r.id, { kind: 'implementation_proposal', severity: 'info', title: 'Product plan ready for review', summary: r.title, requestId: r.id, requiredAction: 'Review the plan, alternatives, questions and exact scope; reply to revise it.' }); return p; }
    private deliveryProofValid(proof: string) { const manifest = document(this.repo, 'docs/product/delivery-acceptance.json', null) as Json | null; if (!manifest || productFingerprint(manifest) !== proof || manifest.automatedVerificationPassed !== true || !Array.isArray(manifest.evidence) || !manifest.evidence.length || !Array.isArray(manifest.sources) || !manifest.sources.length)
        return false; for (const value of [...manifest.evidence, ...manifest.sources]) {
        const f = value as {
            path: string;
            sha256: string;
        };
        if (typeof f.path !== 'string' || f.path.includes('..') || !/^(?:reports\/product-[a-z-]+\.json|scripts\/automation\/[a-z_]+\.py|(?:src|tests|control-center)\/[A-Za-z0-9_./[\]-]+\.(?:ts|tsx|mjs|py|css|html))$/.test(f.path))
            return false;
        const path = join(this.repo, f.path);
        try {
            if (realpathSync(path) !== path || lstatSync(path).size > 8 * 1024 * 1024 || sha(readFileSync(path, 'utf8')) !== f.sha256)
                return false;
        }
        catch {
            return false;
        }
    } return true; }
    private deliveryPackets() { const manifest = document(this.repo, 'docs/product/delivery-acceptance.json', null) as Json | null; if (!manifest)
        return; const proof = productFingerprint(manifest); if (!this.deliveryProofValid(proof) || !Array.isArray(manifest.packets))
        return; for (const value of manifest.packets) {
        const input = value as Json;
        if (typeof input.key !== 'string' || !/^[a-z-]{3,60}$/.test(input.key) || typeof input.title !== 'string' || !Array.isArray(input.steps))
            continue;
        const hex = sha(proof + input.key), id = hex.slice(0, 8) + '-' + hex.slice(8, 12) + '-' + hex.slice(12, 16) + '-' + hex.slice(16, 20) + '-' + hex.slice(20, 32);
        if (this.db.prepare('SELECT id FROM cc_product_packets WHERE id=?').get(id))
            continue;
        const r: ProductRequest = { id, title: text(input.title, 200), description: 'Delivery acceptance for the original owner-requested implementation. Automated verification and owner acceptance are separate.', category: 'technical', priority: 80, affectedPages: ['/'], expectedBehavior: text(input.expectedBehavior, 4000), attachments: [], status: 'ready_for_owner_testing', revision: 1, createdAt: when(), updatedAt: when(), thread: [msg('orchestrator', 'delivery', 'Original owner request implemented; review the evidence and perform the manual packet. No owner acceptance is inferred.')], plans: [], taskIds: [] };
        const p = this.buildPlan(r);
        r.plans = [p];
        this.save(r);
        const packet = this.makePacket(r, p);
        packet.id = id;
        packet.title = r.title;
        packet.deliveryProof = proof;
        packet.implementationVerified = true;
        packet.verifiedSourceFiles = [];
        packet.fixture = text(input.fixture, 4000);
        packet.url = typeof input.url === 'string' && !input.url.includes(String.fromCharCode(92)) && /^http:\/\/(?:localhost|127\.0\.0\.1):(?:3000|3100)(?:\/[^\s]*)?$/.test(input.url) ? input.url : 'http://localhost:3100/';
        packet.steps = (input.steps as Json[]).map(x => ({ action: text(x.action, 4000), expected: text(x.expected, 4000) }));
        packet.automatedEvidence = (manifest.evidence as Json[]).map(x => String(x.path) + ' SHA-256 ' + String(x.sha256));
        packet.screenshots = strings(input.screenshots);
        packet.limitations = ['Root delivery verification; distinct from an autonomous controller receipt. Owner acceptance remains pending.', 'No development DB mutation, activation or model execution is authorized by this packet.'];
        packet.status = 'pending';
        this.db.prepare('INSERT INTO cc_product_packets VALUES(?,?)').run(id, JSON.stringify(packet));
        this.notify('delivery:' + id, { kind: 'manual_testing', severity: 'info', title: 'Delivered feature ready for owner testing', summary: r.title, requestId: id, packetId: id, requiredAction: 'Follow the versioned manual test packet; select Pass, Fail, Request changes or Defer.' });
    } }
    private packetProofValid(packet: ManualPacket, r: ProductRequest) { if (packet.deliveryProof)
        return this.deliveryProofValid(packet.deliveryProof); const state = document(this.repo, '.automation/state.json', { tasks: {}, product_task_bindings: {} }) as {
        tasks: Record<string, Json>;
        product_task_bindings?: Record<string, Json>;
    }; const task = state.tasks[packet.verifiedTaskId ?? ''], v = task?.verification as Json | undefined, binding = state.product_task_bindings?.[packet.verifiedTaskId ?? '']; return !!task && ['completed', 'verification'].includes(String(task.status)) && v?.reviewer_distinct === true && v.review_verdict === 'accept' && v.output_fingerprint === packet.verifiedOutputFingerprint && Array.isArray(v.checks) && v.checks.length > 0 && (v.checks as Json[]).every(c => c.exitCode === 0) && binding?.requestId === r.id && binding.planFingerprint === packet.planFingerprint && binding.requestRevision === r.revision; }
    requestIndex(before?: number, query = '') { if (before !== undefined && (!Number.isSafeInteger(before) || before < 1) || query.length > 200)
        throw Error('Invalid request index cursor.'); const rows = this.db.prepare("SELECT rowid,id,json_extract(record,'$.title') title,json_extract(record,'$.category') category,json_extract(record,'$.priority') priority,json_extract(record,'$.status') status,json_extract(record,'$.createdAt') createdAt,json_extract(record,'$.updatedAt') updatedAt FROM cc_product_requests WHERE rowid<? AND (?='' OR lower(json_extract(record,'$.title')) LIKE ?) ORDER BY rowid DESC LIMIT 25").all(before ?? Number.MAX_SAFE_INTEGER, query.toLowerCase(), '%' + query.toLowerCase() + '%'); return { items: rows.map(({ rowid, ...r }) => { void rowid; return r; }), before: rows.length ? Number(rows[rows.length - 1].rowid) : null, retained: Number(this.db.prepare('SELECT count(*) n FROM cc_product_requests').get()?.n ?? 0), coverage: 'Bounded title index; full request/thread pages remain in the persistent store.' }; }
    detail(id: unknown, beforeMessage?: number, beforePlan?: number) { const r = this.request(id), me = beforeMessage ?? r.thread.length, pe = beforePlan ?? r.plans.length; if (!Number.isInteger(me) || me < 0 || me > r.thread.length || !Number.isInteger(pe) || pe < 0 || pe > r.plans.length)
        throw Error('Invalid retained-history cursor.'); let ms = Math.max(0, me - 30), ps = Math.max(0, pe - 3); const out = () => ({ ...r, thread: r.thread.slice(ms, me), plans: r.plans.slice(ps, pe), history: { messagesRetained: r.thread.length, plansRetained: r.plans.length, messageBefore: ms || null, planBefore: ps || null, partial: ms > 0 || ps > 0 || me < r.thread.length || pe < r.plans.length } }); while (Buffer.byteLength(JSON.stringify(out())) > 512 * 1024 && (ms < me || ps < pe)) {
        if (ms < me)
            ms++;
        else
            ps++;
    } return out(); }
    private makePacket(r: ProductRequest, p: ProductPlan) { const packet: ManualPacket = { id: randomUUID(), requestId: r.id, planFingerprint: p.fingerprint, title: r.title, whatChanged: r.expectedBehavior, why: r.description, url: r.affectedPages.find(localPage) ?? 'http://localhost:3000', fixture: 'Use a disposable test account/league; no fixture is silently created in development.', preconditions: ['Review the current plan and associated implementation evidence.', 'Use the documented disposable fixture; do not modify accepted/finalized data.'], steps: [{ action: `Open ${r.affectedPages[0] ?? 'the affected local page'} and reproduce the reported behavior.`, expected: r.expectedBehavior }, { action: 'Exercise keyboard navigation, mobile layout and documented edge cases.', expected: 'Existing gameplay and authentication remain correct.' }], edgeCases: p.testPlan, automatedEvidence: [], screenshots: [], limitations: ['No linked verified implementation is established for this newly generated packet. Owner pass is gated until actual evidence is attached.'], cleanup: ['Remove only disposable fixture records through normal authorized UI actions.', 'Do not reset/reseed development or alter historical/finalized evidence.'], status: 'awaiting_implementation', implementationVerified: false, feedback: [] }; return packet; }
    mutate(payload: unknown) {
        const data = obj(payload), action = String(data.action), allowed: Record<string, string[]> = { create: ['request', 'mutationId'], message: ['requestId', 'text', 'mutationId'], plan: ['requestId', 'mutationId'], approvePlan: ['requestId', 'planFingerprint', 'confirmed', 'mutationId'], admit: ['requestId', 'planFingerprint', 'parentTaskId', 'confirmed', 'mutationId'], manualPacket: ['requestId', 'planFingerprint', 'mutationId'], acceptance: ['packetId', 'decision', 'feedback', 'mutationId'], readNotification: ['notificationId', 'read', 'mutationId'], priority: ['requestId', 'priority', 'mutationId'], managedAnalysis: ['requestId', 'confirmed', 'mutationId'] };
        if (!allowed[action] || Object.keys(data).some(k => k !== 'action' && !allowed[action].includes(k)) || typeof data.mutationId !== 'string' || !idPattern.test(data.mutationId))
            throw Error('Unsupported product action or fields.');
        const hash = productFingerprint(data), previous = this.db.prepare('SELECT * FROM cc_product_mutations WHERE id=?').get(data.mutationId);
        if (previous) {
            if (previous.request_hash !== hash)
                throw Error('Mutation identifier already belongs to different content.');
            return JSON.parse(String(previous.result)) as Json;
        }
        this.db.exec('BEGIN IMMEDIATE');
        try {
            let result: Json = { ok: true };
            if (action === 'create') {
                if (Number(this.db.prepare('SELECT count(*) n FROM cc_product_requests').get()?.n ?? 0) >= 5000)
                    throw Error('Local request capacity reached; preserve/export history before adding more.');
                const input = obj(data.request);
                if (Object.keys(input).some(k => !['title', 'description', 'category', 'priority', 'affectedPages', 'expectedBehavior', 'attachments', 'verificationOnly'].includes(k)))
                    throw Error('Unsupported request fields.');
                if (!categories.has(String(input.category)) || typeof input.priority !== 'number' || !Number.isInteger(input.priority) || input.priority < 0 || input.priority > 1000)
                    throw Error('Choose a supported category and priority.');
                if (input.affectedPages !== undefined && (!Array.isArray(input.affectedPages) || input.affectedPages.length > 30))
                    throw Error('Affected pages must be an array of at most 30 bounded text entries.');
                const attachments = (input.attachments ?? []) as unknown[];
                if (!Array.isArray(attachments) || attachments.length > 3)
                    throw Error('At most three safe text attachments are supported.');
                const r: ProductRequest = { id: randomUUID(), title: text(input.title, 200), description: text(input.description), category: String(input.category), priority: input.priority, affectedPages: strings(input.affectedPages), expectedBehavior: text(input.expectedBehavior, 4000), attachments: attachments.map(v => { const a = obj(v); if (Object.keys(a).some(k => !['name', 'type', 'text'].includes(k)) || a.type !== 'text/plain')
                        throw Error('Only bounded plain-text attachments are supported.'); return { name: text(a.name, 120), type: 'text/plain', text: text(a.text, 4096) }; }), verificationOnly: input.verificationOnly === true, status: 'submitted', revision: 1, createdAt: when(), updatedAt: when(), thread: [], plans: [], taskIds: [] };
                r.thread.push(msg('owner', 'request', r.description));
                this.save(r);
                this.event('request_submitted', r.id, { category: r.category });
                this.addPlan(r);
                result = { ok: true, requestId: r.id, status: r.status };
            }
            else if (action === 'readNotification') {
                const row = this.db.prepare('SELECT record,dedupe FROM cc_product_notifications WHERE id=?').get(String(data.notificationId));
                if (!row || typeof data.read !== 'boolean')
                    throw Error('Notification not found.');
                const record = JSON.parse(String(row.record)) as ProductNotification;
                record.read = data.read;
                this.db.prepare('UPDATE cc_product_notifications SET record=? WHERE id=?').run(JSON.stringify(record), record.id);
                result = { ok: true };
            }
            else if (action === 'acceptance') {
                const row = this.db.prepare('SELECT record FROM cc_product_packets WHERE id=?').get(String(data.packetId));
                if (!row || !['pass', 'fail', 'changes', 'defer'].includes(String(data.decision)))
                    throw Error('A valid acceptance packet and decision are required.');
                const packet = JSON.parse(String(row.record)) as ManualPacket, r = this.request(packet.requestId);
                this.currentPlan(r, packet.planFingerprint, false);
                if (data.decision === 'pass' && (!packet.implementationVerified || (!packet.deliveryProof && (!packet.verifiedSourceFiles?.length || packet.verifiedSourceFiles.some(f => source(this.repo, f.path)?.sha256 !== f.sha256))) || !this.packetProofValid(packet, r)))
                    throw Error('Owner pass cannot certify an implementation without current verified evidence.');
                const feedback = typeof data.feedback === 'string' && data.feedback.trim() ? text(data.feedback, 4000) : '';
                if(data.decision==='pass')r.status='owner_accepted';
                packet.status = ({ pass: 'passed', fail: 'failed', changes: 'changes_requested', defer: 'deferred' } as Record<string, string>)[String(data.decision)];
                packet.feedback.push({ at: when(), decision: String(data.decision), text: feedback });
                this.db.prepare('UPDATE cc_product_packets SET record=? WHERE id=?').run(JSON.stringify(packet), packet.id);
                r.thread.push(msg('owner', 'acceptance', `${packet.status}: ${feedback}`));
                if (['fail', 'changes'].includes(String(data.decision))) {
                    r.revision++;
                    r.status = 'changes_requested';
                    r.thread.push(msg('orchestrator', 'follow_up_proposal', 'Owner feedback requires a scoped follow-up proposal. Existing tasks, attempts and acceptance evidence remain preserved; this does not create a replacement execution.'));
                    this.addPlan(r);
                }
                else
                    this.save(r);
                this.event('owner_acceptance_' + String(data.decision), r.id, { packetId: packet.id });
                this.notify('acceptance:' + packet.id, { kind: 'manual_testing', severity: data.decision === 'fail' ? 'warning' : 'info', title: 'Owner acceptance updated', summary: r.title, requestId: r.id, packetId: packet.id, requiredAction: packet.status === 'passed' ? 'No further owner test action recorded.' : 'Review retained feedback and the next scoped proposal.' });
                result = { ok: true, requestId: r.id, packetId: packet.id, status: packet.status };
            }
            else {
                const r = this.request(data.requestId);
                if (r.thread.length >= 500)
                    throw Error('Request history reached its bounded size; retain it and create a linked follow-up.');
                if (action === 'message') {
                    r.thread.push(msg('owner', 'feedback', text(data.text, 8000)));
                    r.revision++;
                    this.save(r);
                    this.addPlan(r);
                    result = { ok: true, requestId: r.id, status: r.status };
                }
                else if (action === 'plan') {
                    const p = this.addPlan(r);
                    result = { ok: true, requestId: r.id, planFingerprint: p.fingerprint };
                }
                else if (action === 'priority') {
                    if (typeof data.priority !== 'number' || !Number.isInteger(data.priority) || data.priority < 0 || data.priority > 1000)
                        throw Error('Priority must be an integer from zero through1000.');
                    r.priority = data.priority;
                    this.save(r);
                    this.event('priority_changed', r.id, { priority: r.priority });
                    result = { ok: true, requestId: r.id };
                }
                else if (action === 'managedAnalysis') {
                    if (data.confirmed !== true)
                        throw Error('Confirm bounded managed analysis.');
                    r.revision++;
                    r.analysisRequested = true;
                    r.analysisClaimedRevision = undefined;
                    r.status = 'awaiting_managed_analysis';
                    r.thread.push(msg('orchestrator', 'waiting', 'Deeper analysis requested for the persistent orchestrator. Owner pause, exact active authorization and the existing shared launch budget must permit execution; polling launches no model.'));
                    this.save(r);
                    this.event('managed_analysis_requested', r.id, {});
                    result = { ok: true, requestId: r.id, status: r.status };
                }
                else {
                    const p = this.currentPlan(r, data.planFingerprint, action !== 'manualPacket');
                    if (action === 'approvePlan') {
                        if (data.confirmed !== true)
                            throw Error('Confirm the exact plan.');
                        r.approvedPlanFingerprint = p.fingerprint;
                        r.status = p.authority.status === 'requires_product_decision' ? 'product_decision_required' : 'plan_approved_scope_pending';
                        r.thread.push(msg('owner', 'plan_approval', r.verificationOnly ? 'Verification-only plan confirmation. No actual product acceptance or execution authority is granted.' : 'Approved this exact planning/design revision. Restricted decisions and execution authority remain separate.'));
                        this.save(r);
                        this.event('plan_approved', r.id, { planFingerprint: p.fingerprint, grantsExecutionAuthority: false });
                        this.notify('scope:' + r.id, { kind: 'restricted_approval', severity: 'decision', title: 'Exact execution scope requires review', summary: r.title, requestId: r.id, requiredAction: p.authority.reason });
                        result = { ok: true, requestId: r.id, status: r.status, publishRequirements: true };
                    }
                    else if (action === 'admit') {
                        if (data.confirmed !== true || r.approvedPlanFingerprint !== p.fingerprint)
                            throw Error('Review and approve the current plan before task admission.');
                        if (r.verificationOnly || typeof data.parentTaskId !== 'string' || !p.authority.parentTaskIds.includes(data.parentTaskId)) {
                            r.status = 'awaiting_scope_review';
                            r.thread.push(msg('orchestrator', 'admission_hold', p.authority.reason));
                            this.save(r);
                            this.notify('scope:' + r.id, { kind: 'restricted_approval', severity: 'decision', title: 'Task admission needs an exact grant', summary: r.title, requestId: r.id, requiredAction: 'Review a bounded file/data/check/budget proposal. Natural-language approval is not a grant.' });
                            result = { ok: true, requestId: r.id, status: r.status, admitted: false };
                        }
                        else
                            result = { ok: true, requestId: r.id, status: 'admission_validation_required', admit: { requestId: r.id, planFingerprint: p.fingerprint, parentTaskId: data.parentTaskId } };
                    }
                    else if (action === 'manualPacket') {
                        const packet = this.makePacket(r, p);
                        this.db.prepare('INSERT INTO cc_product_packets VALUES(?,?)').run(packet.id, JSON.stringify(packet));
                        this.event('acceptance_packet_prepared', r.id, { packetId: packet.id });
                        result = { ok: true, requestId: r.id, packetId: packet.id, status: packet.status };
                    }
                }
            }
            this.db.prepare('INSERT INTO cc_product_mutations VALUES(?,?,?)').run(data.mutationId, hash, JSON.stringify(result));
            this.db.exec('COMMIT');
            return result;
        }
        catch (e) {
            this.db.exec('ROLLBACK');
            throw e;
        }
    }
    synchronize() {
        const rows = this.db.prepare('SELECT record FROM cc_product_requests ORDER BY rowid DESC LIMIT 100').all();
        const state = document(this.repo, '.automation/state.json', { tasks: {} }) as {
            tasks: Record<string, Json>;
        };
        for (const row of rows) {
            const r = JSON.parse(String(row.record)) as ProductRequest;
            if (!r.analysisRequested)
                continue;
            const packet = document(this.repo, '.automation/product-plans/' + r.id + '-' + r.revision + '.json', null) as Json | null;
            if (!packet || packet.requestId !== r.id || packet.requestRevision !== r.revision || packet.executionAuthorityGranted !== false || typeof packet.runId !== 'string' || !/^[a-f0-9]{32}$/.test(packet.runId))
                continue;
            const task = state.tasks[String(packet.taskId)];
            if (!task || task.status !== 'completed' || task.run_id !== packet.runId || task.product_request_id !== r.id)
                continue;
            try {
                if (!Array.isArray(packet.contextFiles) || (packet.contextFiles as Json[]).some(f => typeof f.path !== 'string' || source(this.repo, f.path)?.sha256 !== f.sha256))
                    throw Error('Managed planning context is stale.');
                r.revision++;
                const p = this.buildPlan(r);
                p.method = 'managed_orchestrator';
                p.managedRunId = packet.runId;
                p.recommendedApproach = text(packet.summary, 20000);
                p.risks.push(...strings(packet.findings, 30));
                if (packet.requiresOwnerDecision === true)
                    p.authority = { status: 'requires_product_decision', reason: 'The managed read-only review identified unresolved owner decisions. This does not approve them.', parentTaskIds: [] };
                p.fingerprint = productFingerprint({ ...p, id: undefined, fingerprint: undefined });
                r.plans.push(p);
                r.analysisRequested = false;
                r.status = 'managed_plan_ready';
                r.thread.push(msg('orchestrator', 'managed_repository_review', p.recommendedApproach));
                this.save(r);
                this.event('managed_plan_imported', r.id, { runId: packet.runId, taskId: packet.taskId, planFingerprint: p.fingerprint });
                this.notify('managed-plan:' + r.id + ':' + r.revision, { kind: 'implementation_proposal', severity: 'info', title: 'Orchestrator analysis ready', summary: r.title, requestId: r.id, requiredAction: 'Review the native read-only analysis and current exact plan; no execution permission was granted.' });
            }
            catch {
                this.notify('managed-plan-invalid:' + r.id, { kind: 'critical_failure', severity: 'warning', title: 'Planning handoff needs inspection', summary: r.title, requestId: r.id, requiredAction: 'Inspect the bounded structured review; no result was admitted.' });
            }
        }
    }
    finishMutation(id: string, result: Json) { this.db.prepare('UPDATE cc_product_mutations SET result=? WHERE id=?').run(JSON.stringify(result), id); }
    recordAdmission(requestId: string, result: Json) { const r = this.request(requestId); if (result.admitted === true && typeof result.taskId === 'string') {
        if (result.requestRevision !== r.revision || result.planFingerprint !== r.approvedPlanFingerprint) {
            r.taskIds = [...new Set([...r.taskIds, result.taskId])];
            r.thread.push(msg('orchestrator', 'stale_admission', 'A prior reviewed revision reached admission while this request changed. The controller binding prevents execution until the current revision is reviewed.'));
            this.save(r);
            return;
        }
        r.taskIds = [...new Set([...r.taskIds, result.taskId])];
        r.status = 'queued';
        r.thread.push(msg('orchestrator', 'task_admitted', `Admitted exact scoped task ${result.taskId} to the existing canonical controller queue. Execution still obeys owner pause and active authorization.`));
    }
    else {
        r.status = 'awaiting_scope_review';
        r.thread.push(msg('orchestrator', 'admission_hold', typeof result.reason === 'string' ? result.reason : 'Exact controller authority or task dependencies currently prevent admission.'));
    } this.save(r); this.event('admission_result', r.id, { admitted: result.admitted === true, taskId: result.taskId ?? null }); }
    observe(state: Json, workspace: Json, approvals: Json[], usage: Json, expansion: Json) {
        const tasks = Array.isArray(state.tasks) ? state.tasks as Json[] : [];
        for (const t of tasks) {
            const status = String(t.status);
            if (!['completed', 'verification', 'blocked', 'failed', 'approval_required', 'interrupted'].includes(status))
                continue;
            this.notify('task:' + String(t.id) + ':' + status, { kind: status === 'completed' && (t.execution_kind === 'read_only_review' || t.phase === 'planning') ? 'completed_analysis' : status === 'completed' ? 'completed_feature' : status === 'verification' ? 'manual_testing' : String(t.blocker_classification).includes('EXTERNAL') ? 'external_evidence' : 'task_intervention', severity: ['failed', 'interrupted'].includes(status) ? 'critical' : status === 'completed' ? 'info' : 'warning', title: `${String(t.id)}: ${status.replaceAll('_', ' ')}`, summary: String(t.title ?? t.id), taskId: String(t.id), requiredAction: String(t.blocker_classification ?? 'Review the task evidence and remaining owner acceptance.') });
        }
        for (const row of this.db.prepare('SELECT record FROM cc_product_requests ORDER BY rowid DESC LIMIT 100').all()) {
            const r = JSON.parse(String(row.record)) as ProductRequest, p = r.plans.find(x => x.fingerprint === r.approvedPlanFingerprint && x.requestRevision === r.revision);
            if (!p || r.verificationOnly)
                continue;
            const verified = tasks.find(t => r.taskIds.includes(String(t.id)) && ['completed', 'verification'].includes(String(t.status)) && (t.product_request as Json | undefined)?.planFingerprint === p.fingerprint && (t.product_request as Json | undefined)?.requestRevision === r.revision && ((t.verification as Json | undefined)?.reviewer_distinct === true));
            if (!verified)
                continue;
            const proof = verified.verification as Json, checks = proof.checks as Json[] | undefined;
            if (!checks?.length || checks.some(c => c.exitCode !== 0) || proof.review_verdict !== 'accept')
                continue;
            const existing = this.db.prepare('SELECT record FROM cc_product_packets ORDER BY rowid DESC LIMIT 100').all().map(x => JSON.parse(String(x.record)) as ManualPacket).find(x => x.requestId === r.id && x.planFingerprint === p.fingerprint);
            const packet = existing ?? this.makePacket(r, p);
            if (packet.implementationVerified)
                continue;
            const tested = obj(proof.context_hashes ?? proof.file_hashes ?? {});
            const sources = p.implementationFiles.map(f => source(this.repo, f));
            if (!sources.length || sources.some(f => !f || tested[f.path] !== f.sha256))
                continue;
            packet.implementationVerified = true;
            packet.verifiedSourceFiles = sources as {
                path: string;
                sha256: string;
            }[];
            packet.verifiedTaskId = String(verified.id);
            packet.verifiedOutputFingerprint = String(proof.output_fingerprint);
            packet.automatedEvidence = checks.map(c => `${String(c.kind)} ${String(c.path)}: exit0; receipt ${String(c.stdoutSha256 ?? 'not exposed')}`);
            packet.automatedEvidence.push('Independent implementation review accepted; commit ' + String(verified.associated_commit));
            packet.limitations = ['Automated implementation verification is not owner acceptance or scientific/milestone acceptance.'];
            packet.status = 'pending';
            this.db.prepare('INSERT OR REPLACE INTO cc_product_packets VALUES(?,?)').run(packet.id, JSON.stringify(packet));
            r.status = 'ready_for_owner_testing';
            r.thread.push(msg('orchestrator', 'manual_test_ready', 'Verified scoped implementation is ready for the separate owner testing packet. No owner pass was inferred.'));
            this.save(r);
            this.notify('manual-ready:' + packet.id, { kind: 'manual_testing', severity: 'info', title: 'Feature ready for owner testing', summary: r.title, requestId: r.id, packetId: packet.id, requiredAction: 'Follow the exact packet, then choose Pass, Fail, Request changes or Defer.' });
        }
        for (const a of approvals)
            if (a.status === 'pending')
                this.notify('approval:' + String(a.id) + ':' + String(a.target_fingerprint), { kind: 'restricted_approval', severity: 'decision', title: 'Exact owner approval required', summary: String(a.exact_proposed_action ?? a.id), taskId: undefined, requiredAction: 'Review the exact current target, expiry and affected scope in Approvals.' });
        const services = Array.isArray(workspace.services) ? workspace.services as Json[] : [];
        for (const s of services)
            if (['unavailable', 'degraded', 'stopped'].includes(String(s.status)) && ['fantasy-web', 'draft-timer', 'gameplay', 'professional-data', 'postgres'].includes(String(s.id)))
                this.notify('service:' + String(s.id) + ':' + String(s.status), { kind: 'service_degradation', severity: s.id === 'postgres' ? 'critical' : 'warning', title: `${String(s.name ?? s.id)} ${String(s.status)}`, summary: 'A supported health observation needs inspection; a running process is not proof of full readiness.', requiredAction: 'Inspect health evidence. Normal shutdown blockers are not general system failures.' });
        if (['MODEL_LAUNCH_BUDGET', 'CODEX_USAGE_LIMIT'].includes(String(state.reason)))
            this.notify('usage:' + String(state.reason), { kind: 'usage_exhaustion', severity: 'warning', title: 'Development is waiting for capacity', summary: String(state.reason), requiredAction: 'Wait for the supported provider reset or local reservation expiry; no budget reset/top-up.' });
        const recovery = expansion.recovery as Json | undefined;
        if (recovery?.interventionRequired === true)
            this.notify('recovery:intervention', { kind: 'failed_recovery', severity: 'critical', title: 'Managed recovery needs owner intervention', summary: 'A failed, interrupted or unreadable recovery receipt is retained.', requiredAction: 'Inspect recovery evidence; do not blindly retry or stop unrelated services.' });
        void usage;
    }
    private sinceLastVisit() { try {
        const login = this.db.prepare("SELECT at FROM cc_audit WHERE kind='owner_login' ORDER BY at DESC LIMIT 1 OFFSET 1").get();
        const since = login ? String(login.at) : null;
        const events = this.db.prepare('SELECT at,kind FROM cc_audit WHERE at>=? ORDER BY at DESC LIMIT 200').all(since ?? '');
        const counts = new Map<string, number>();
        for (const e of events)
            counts.set(String(e.kind), (counts.get(String(e.kind)) ?? 0) + 1);
        return { since, items: [...counts].map(([kind, n]) => `${n} ${kind.replaceAll('_', ' ')} recorded.`), coverage: 'Up to 200 recorded control events since the previous local owner login; no inference or fabricated task completion.' };
    }
    catch {
        return { since: null, items: [], coverage: 'No retained previous-visit audit available.' };
    } }
    snapshot() { this.synchronize(); this.deliveryPackets(); const requests: ReturnType<ProductStore['detail']>[] = []; let used = 0; for (const row of this.db.prepare('SELECT id FROM cc_product_requests ORDER BY rowid DESC LIMIT 100').all()) {
        const r = this.detail(row.id), size = Buffer.byteLength(JSON.stringify(r));
        if (used + size > 1024 * 1024)
            break;
        requests.push(r);
        used += size;
    } const notifications = this.db.prepare('SELECT record FROM cc_product_notifications ORDER BY rowid DESC LIMIT 200').all().map(x => JSON.parse(String(x.record)) as ProductNotification), manualPackets = this.db.prepare('SELECT record FROM cc_product_packets ORDER BY rowid DESC LIMIT 100').all().map(x => JSON.parse(String(x.record)) as ManualPacket).map(packet=>{if(!packet.implementationVerified)return packet;let valid=false;try{const r=this.request(packet.requestId);valid=r.plans.at(-1)?.fingerprint===packet.planFingerprint&&this.packetProofValid(packet,r)&&!!(packet.deliveryProof||(packet.verifiedSourceFiles?.length&&packet.verifiedSourceFiles.every(f=>source(this.repo,f.path)?.sha256===f.sha256)));}catch{/* Missing or changed evidence is not current readiness. */}return valid?packet:{...packet,implementationVerified:false,status:packet.status==='passed'?'passed_historical_evidence_changed':packet.status==='pending'?'stale_evidence':packet.status};}); const timezone=computerTimeZone(), day = new Intl.DateTimeFormat('en-CA', { timeZone: timezone, year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date()), events = this.db.prepare('SELECT at,kind,request_id FROM cc_product_events ORDER BY at DESC LIMIT 1000').all().filter(x => new Intl.DateTimeFormat('en-CA', { timeZone: timezone, year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(String(x.at))) === day); const summary = new Map<string, number>(); for (const e of events)
        summary.set(String(e.kind), (summary.get(String(e.kind)) ?? 0) + 1); return { generatedAt: when(), sinceLastVisit: this.sinceLastVisit(), catalogue: document(this.repo, 'docs/product/catalogue.json', {}), requirements: (document(this.repo, 'docs/product/requirements.json', { requirements: [] }) as {
            requirements: unknown[];
        }).requirements, requests, notifications, manualPackets, dailySummary: { date: day, timezone, items: [...summary].map(([kind, n]) => `${n} ${kind.replaceAll('_', ' ')} event${n === 1 ? '' : 's'} recorded.`), coverage: 'Latest1000 actual product events; no model-generated progress or completion claim.' }, intakeAuthority: { active: false, reason: 'Request/plan persistence is active. Execution requires exact controller grants and current reviewed authorization; owner pause remains authoritative.' }, notificationPolicy: { nativeMacOS: 'proposal_only_not_enabled', remote: 'not_authorized' }, coverage: { requestLimit: 100, requestsReturned: requests.length, requestsRetained: Number(this.db.prepare('SELECT count(*) n FROM cc_product_requests').get()?.n ?? 0), requestHistoryEndpoint: '/api/product/requests', notificationLimit: 200, packetLimit: 100, historyRetained: true } }; }
}
