// The Instagram + Facebook queue and its clock, against a fake Graph API (nothing reaches Meta).
//   node --test cloud/tests/social.test.mjs
import { test, before, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { writeFileSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { bundle } from "../build.mjs";
import { fakeD1 } from "./d1.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const BASE = "https://almas-shop.example.workers.dev";
const KEY = "admin-key-for-tests";
const JPEG = new Uint8Array([0xff, 0xd8, 0xff, 0xe0, 1, 2, 3, 4, 0xff, 0xd9]);
let mod, env, calls, fail;

before(async () => {
  const dir = mkdtempSync(join(tmpdir(), "almas-social-"));
  const file = join(dir, "worker.mjs");
  writeFileSync(file, bundle(), "utf8");
  mod = await import(pathToFileURL(file).href);
  const real = globalThis.fetch;
  globalThis.fetch = async (input, init = {}) => {
    const u = typeof input === "string" ? input : input.url;
    if (!u.startsWith("https://graph.facebook.com/")) return real(input, init);
    const path = new URL(u).pathname.split("/").slice(2).join("/");
    const form = Object.fromEntries(new URLSearchParams(init.body || ""));
    calls.push({ method: init.method || "GET", path, form, auth: (init.headers || {}).Authorization });
    const ok = (d) => new Response(JSON.stringify(d), { headers: { "content-type": "application/json" } });
    if (fail && fail(path, form)) return ok({ error: { message: "refused by the fake" } });
    if (path === "me/accounts") return ok({ data: [{ id: "1378518105352280", access_token: "PAGE-TOKEN" }] });
    if (path.endsWith("/photos")) return ok({ id: "ph" + calls.length });
    if (path.endsWith("/feed")) return ok({ id: "fbpost" + calls.length });
    if (path.endsWith("/media_publish")) return ok({ id: "igpub" + calls.length });
    if (path.endsWith("/media")) return ok({ id: "c" + calls.length });
    if ((init.method || "GET") === "GET") return ok({ status_code: "FINISHED" });
    return ok({});
  };
});

beforeEach(() => {
  calls = [];
  fail = null;
  env = { DB: fakeD1(join(HERE, "..", "schema.sql")), ADMIN_KEY: KEY, SESSION_SECRET: "s", META_TOKEN: "MANAGER-TOKEN" };
});

function call(path, { method = "GET", body, raw, key = KEY } = {}) {
  const headers = { Authorization: "Bearer " + key };
  if (body) headers["Content-Type"] = "application/json";
  return mod.default.fetch(new Request(BASE + path, { method, headers, body: raw || (body ? JSON.stringify(body) : undefined) }), env, { waitUntil() {} });
}

const item = (id) => ({ id, kind: "shelf", name: id, slides: [`${id}-1.jpg`, `${id}-2.jpg`], story: `${id}-story.jpg`,
  fb: "FB caption " + id, ig: "IG caption " + id + String.fromCharCode(10) + "line 2" });

async function load(...ids) {
  const r = await (await call("/admin/api/social/queue", { method: "POST", body: { items: ids.map(item) } })).json();
  assert.equal(r.loaded, ids.length);
  await call("/admin/api/social/start", { method: "POST", body: {} }).catch(() => {});
}

test("pictures: the key uploads them, anyone can fetch them, the rest is refused", async () => {
  const put = await call("/admin/api/social/img/a-1.jpg", { method: "PUT", raw: JPEG });
  assert.equal((await put.json()).bytes, JPEG.length);
  const got = await mod.default.fetch(new Request(BASE + "/social/img/a-1.jpg"), env, {});
  assert.equal(got.status, 200);
  assert.equal(got.headers.get("content-type"), "image/jpeg");
  assert.deepEqual(new Uint8Array(await got.arrayBuffer()), JPEG);
  assert.equal((await call("/admin/api/social/img/a-2.jpg", { method: "PUT", raw: JPEG, key: "wrong" })).status, 401);
  assert.equal((await call("/admin/api/social/img/a-3.jpg", { method: "PUT", raw: new Uint8Array([1, 2, 3]) })).status, 400);
  assert.equal((await call("/admin/api/social/img/..%2Fx.jpg", { method: "PUT", raw: JPEG })).status, 400);
  assert.equal((await mod.default.fetch(new Request(BASE + "/social/img/none.jpg"), env, {})).status, 404);
  assert.equal((await mod.default.fetch(new Request(BASE + "/admin/api/social"), env, {})).status, 401); // no key, no cookie
});

test("one run posts the next carousel on the Page, on Instagram, then its story; the next run takes the next one", async () => {
  await env.DB.prepare("insert into settings (k, v) values ('social_base', ?)").bind(BASE).run();
  await load("a", "b");
  const r = await (await call("/admin/api/social/run", { method: "POST", body: {} })).json();
  assert.equal(r.ok, true, JSON.stringify(r));
  assert.equal(r.id, "a");
  assert.ok(r.fb && r.ig && r.story);
  const fbPhotos = calls.filter((c) => c.path.endsWith("/photos"));
  assert.deepEqual(fbPhotos.map((c) => c.form.url), [`${BASE}/social/img/a-1.jpg`, `${BASE}/social/img/a-2.jpg`]);
  assert.ok(fbPhotos.every((c) => c.form.published === "false" && c.auth === "Bearer PAGE-TOKEN"));
  const feed = calls.find((c) => c.path.endsWith("/feed"));
  assert.equal(feed.form.message, "FB caption a");
  assert.ok(feed.form["attached_media[1]"]);
  const carousel = calls.find((c) => c.form.media_type === "CAROUSEL");
  assert.equal(carousel.form.children.split(",").length, 2);
  assert.ok(calls.find((c) => c.form.media_type === "STORIES" && c.form.image_url === `${BASE}/social/img/a-story.jpg`));
  assert.ok(calls.every((c) => !JSON.stringify(c.form).includes("TOKEN")), "no token in a request body");
  const r2 = await (await call("/admin/api/social/run", { method: "POST", body: {} })).json();
  assert.equal(r2.id, "b");
  const st = await (await call("/admin/api/social")).json();
  assert.equal(st.done, 2);
  assert.equal(st.left, 0);
});

test("a refusal is retried in later slots, then the post is skipped after 3 tries", async () => {
  await env.DB.prepare("insert into settings (k, v) values ('social_base', ?)").bind(BASE).run();
  await load("a", "b");
  fail = (path) => path.endsWith("/photos");
  for (let i = 0; i < 3; i++) {
    const r = await (await call("/admin/api/social/run", { method: "POST", body: {} })).json();
    assert.equal(r.ok, false);
    assert.equal(r.id, "a");
  }
  const st = await (await call("/admin/api/social")).json();
  assert.equal(st.skipped, 1);
  assert.match(st.errors[0].err, /facebook: refused by the fake/);
  fail = null;
  assert.equal((await (await call("/admin/api/social/run", { method: "POST", body: {} })).json()).id, "b");
});

test("a Facebook post already made is not made again when Instagram failed", async () => {
  await env.DB.prepare("insert into settings (k, v) values ('social_base', ?)").bind(BASE).run();
  await load("a");
  fail = (path, form) => form.media_type === "CAROUSEL";
  await call("/admin/api/social/run", { method: "POST", body: {} });
  fail = null;
  calls = [];
  const r = await (await call("/admin/api/social/run", { method: "POST", body: {} })).json();
  assert.equal(r.ok, true);
  assert.equal(calls.filter((c) => c.path.endsWith("/feed")).length, 0);
  assert.ok(r.ig);
});

test("the clock posts once per slot, only in the posting hours, only when switched on", async () => {
  await env.DB.prepare("insert into settings (k, v) values ('social_base', ?)").bind(BASE).run();
  await load("a", "b", "c");
  const alarms = [];
  const clock = new mod.SocialClock({ storage: { setAlarm: async (t) => alarms.push(t - Date.now()) } }, env);
  const realNow = Date.now;
  const at = (hhmm) => { Date.now = () => Date.parse(`2026-12-02T${hhmm}:00Z`); };
  try {
    at("09:05");
    await clock.alarm(); // switched off: nothing
    assert.equal(calls.filter((c) => c.path.endsWith("/feed")).length, 0);
    await call("/admin/api/social/on", { method: "POST", body: { on: true } });
    await clock.alarm();
    await clock.alarm(); // same slot: no second post
    assert.equal(calls.filter((c) => c.path.endsWith("/feed")).length, 1);
    at("11:25");
    await clock.alarm();
    assert.equal(calls.filter((c) => c.path.endsWith("/feed")).length, 2);
    at("03:00");
    await clock.alarm(); // night: nothing
    at("16:00");
    at("14:00"); // 13:40 slot, 20 minutes late: still posted
    await clock.alarm();
    assert.equal(calls.filter((c) => c.path.endsWith("/feed")).length, 3);
    assert.equal(alarms.length, 6);
    assert.ok(alarms.every((d) => d === 5 * 60 * 1000), "the alarm always re-arms itself 5 minutes on");
  } finally {
    Date.now = realNow;
  }
});

test("a slot missed by more than 90 minutes is not posted late", async () => {
  await env.DB.prepare("insert into settings (k, v) values ('social_base', ?), ('social_on', '1')").bind(BASE).run();
  await load("a");
  const clock = new mod.SocialClock({ storage: { setAlarm: async () => {} } }, env);
  const realNow = Date.now;
  try {
    Date.now = () => Date.parse("2026-12-02T10:45:00Z"); // 09:00 slot + 105 min, before 11:20
    await clock.alarm();
    assert.equal(calls.filter((c) => c.path.endsWith("/feed")).length, 0);
  } finally {
    Date.now = realNow;
  }
});

test("a dated post waits for its day, then goes first in line (the big-day countdown)", async () => {
  await env.DB.prepare("insert into settings (k, v) values ('social_base', ?)").bind(BASE).run();
  const items = [item("a"), { ...item("later"), due: "2999-01-01" }, { ...item("today"), due: "2000-01-01" }, item("b")];
  assert.equal((await (await call("/admin/api/social/queue", { method: "POST", body: { items } })).json()).loaded, 4);
  const run = async () => (await (await call("/admin/api/social/run", { method: "POST", body: {} })).json()).id;
  assert.equal(await run(), "today");  // its day has come: ahead of the older carousels
  assert.equal(await run(), "a");
  assert.equal(await run(), "b");
  assert.equal(await run(), undefined); // "later" is not posted before its day
  // re-queued without a date, it loses the wait
  await call("/admin/api/social/queue", { method: "POST", body: { items: [item("later")] } });
  assert.equal(await run(), "later");
});
