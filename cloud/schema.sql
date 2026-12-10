-- Almas back office, Cloudflare D1 (SQLite). Applied statement by statement by deploy.py; every statement is
-- idempotent ("if not exists"), so a redeploy never touches existing rows. One statement per ";".

create table if not exists orders (
  id text primary key,
  at text not null,
  lang text not null default 'ar',
  name text not null default '',
  phone text not null default '',
  phone_norm text not null default '',
  address text not null default '',
  notes text not null default '',
  pay text not null default 'cod',
  paid integer not null default 0,
  paid_at text,
  stripe_session text,
  total real not null default 0,
  status text not null default 'new',
  admin_note text not null default '',
  source text not null default '',
  updated_at text
);
create index if not exists orders_at on orders (at);
create index if not exists orders_phone on orders (phone_norm, at);
create index if not exists orders_status on orders (status, at);

-- idx = position of the line in the order: (order_id, idx) is unique, so a retried ingest cannot duplicate a line
create table if not exists order_items (
  order_id text not null,
  idx integer not null,
  product text not null,
  name_till text not null default '',
  name text not null default '',
  qty real not null,
  unit text not null default 'piece',
  unit_price real not null default 0,
  line real not null default 0,
  primary key (order_id, idx)
);
create index if not exists order_items_product on order_items (product);

create table if not exists customers (
  phone_norm text primary key,
  name text not null default '',
  kind text not null default 'home',
  business text not null default '',
  tags text not null default '',
  notes text not null default '',
  follow_up text not null default '',
  first_at text,
  last_at text,
  updated_at text
);

create table if not exists quotes (
  id text primary key,
  at text not null,
  lang text not null default 'ar',
  type text not null default '',
  business text not null default '',
  contact text not null default '',
  phone text not null default '',
  phone_norm text not null default '',
  city text not null default '',
  event_date text not null default '',
  guests text not null default '',
  freq text not null default '',
  items text not null default '',
  status text not null default 'new',
  admin_note text not null default '',
  updated_at text
);
create index if not exists quotes_at on quotes (at);
create index if not exists quotes_phone on quotes (phone_norm);

create table if not exists reviews (
  id integer primary key autoincrement,
  product text not null,
  rating integer not null,
  text text not null default '',
  name text not null default '',
  lang text not null default 'ar',
  order_id text not null default '',
  verified integer not null default 0,
  status text not null default 'pending',
  at text not null,
  ip_hash text not null default ''
);
create index if not exists reviews_product on reviews (product, status, at);
create index if not exists reviews_status on reviews (status, at);

-- rate limits: k = 'login:<iphash>' or 'review:<iphash>', at = unix seconds. Raw addresses are never stored.
create table if not exists hits (k text not null, at integer not null);
create index if not exists hits_k on hits (k, at);

-- standing orders: a customer's basket repeated on a rhythm (7, 14 or 30 days). Requested from the website as
-- 'pending'; the owner activates it; each run creates a normal order at the day's till prices.
create table if not exists standing (
  id integer primary key autoincrement,
  phone_norm text not null,
  phone text not null default '',
  name text not null default '',
  business text not null default '',
  address text not null default '',
  notes text not null default '',
  admin_note text not null default '',
  lang text not null default 'ar',
  pay text not null default 'cod',
  every_days integer not null default 14,
  next_date text not null default '',
  items text not null default '[]',
  status text not null default 'pending',
  from_order text not null default '',
  last_order text not null default '',
  last_done text,
  created_at text not null,
  updated_at text
);
create index if not exists standing_due on standing (status, next_date);
create index if not exists standing_phone on standing (phone_norm);
create unique index if not exists standing_from on standing (from_order) where from_order <> '';

-- small key/value settings set from the back office (the Google Sheet link and its secret)
create table if not exists settings (k text primary key, v text not null default '', updated_at text);

-- loyalty points: one signed row per movement. kind = earn (an order was delivered), redeem (spent on an order),
-- adjust (set by the owner, with a note), expire (the balance lapsed 12 months after the last earning). The balance
-- is the sum. One earn and one redeem at most per order (a retried request or a second status change adds nothing).
create table if not exists points (
  id integer primary key autoincrement,
  phone_norm text not null,
  kind text not null,
  points integer not null,
  order_id text not null default '',
  mad real not null default 0,
  note text not null default '',
  at text not null
);
create index if not exists points_phone on points (phone_norm, at);
create unique index if not exists points_order on points (order_id, kind) where order_id <> '';

-- referrals: an invite code per customer with a delivered order, and one row per newcomer's first order that came
-- with a code. status: pending, rewarded, review (same address as the inviter), capped (too many this month),
-- small (first order under the minimum), approved (by the owner), rejected. A newcomer can be invited once.
create table if not exists ref_codes (phone_norm text primary key, code text not null, created_at text not null);
create unique index if not exists ref_codes_code on ref_codes (code);
create table if not exists referrals (
  order_id text primary key,
  code text not null,
  referrer text not null,
  referee text not null,
  status text not null default 'pending',
  note text not null default '',
  at text not null,
  decided_at text
);
create unique index if not exists referrals_referee on referrals (referee);
create index if not exists referrals_referrer on referrals (referrer, status, decided_at);

-- push notifications: one row per installed Android app (its Firebase token). phone_norm is set only with the same
-- proof as "My orders" (phone AND one of its order numbers). mine = the owner's own phone, for test sends.
create table if not exists devices (
  id integer primary key autoincrement,
  token text not null,
  lang text not null default 'ar',
  phone_norm text not null default '',
  app text not null default '',
  mine integer not null default 0,
  created_at text not null,
  seen_at text not null
);
create unique index if not exists devices_token on devices (token);
create index if not exists devices_phone on devices (phone_norm);
-- the same for the installed web app (PWA): a browser push subscription (Web Push, VAPID). Kept apart from devices
-- because a browser needs its own keys (p256dh, auth) to read the encrypted message.
create table if not exists webpush (
  id integer primary key autoincrement,
  endpoint text not null,
  p256dh text not null,
  auth text not null,
  lang text not null default 'ar',
  phone_norm text not null default '',
  mine integer not null default 0,
  created_at text not null,
  seen_at text not null
);
create unique index if not exists webpush_endpoint on webpush (endpoint);
create index if not exists webpush_phone on webpush (phone_norm);
create index if not exists webpush_lang on webpush (lang, id);
-- what the owner sent, and to whom (audience: all, ar, fr, en, es, phone, mine; or order:<status> for the automatic ones)
create table if not exists pushes (
  id integer primary key autoincrement,
  at text not null,
  title text not null default '',
  body text not null default '',
  link text not null default '',
  audience text not null default '',
  sent integer not null default 0,
  failed integer not null default 0,
  note text not null default ''
);
create index if not exists pushes_at on pushes (at);

-- the Instagram + Facebook Page queue (owner, 2026-12-01: "7 a day"): one carousel per slot, 09:00 to 23:00 Morocco
-- time, posted by the SocialClock Durable Object's alarm. slides and story are picture names in social_img.
create table if not exists social_posts (
  id text primary key,
  seq integer not null,
  kind text not null default '',
  name text not null default '',
  slides text not null default '[]',
  story text not null default '',
  fb text not null default '',
  ig text not null default '',
  fb_id text not null default '',
  ig_id text not null default '',
  story_id text not null default '',
  fb_at text not null default '',
  ig_at text not null default '',
  story_at text not null default '',
  tries integer not null default 0,
  err text not null default '',
  skipped integer not null default 0
);
create index if not exists social_posts_seq on social_posts (seq);
-- a post that must wait for its day (the big-day countdown, 2026-12-10): not posted before day (YYYY-MM-DD, Morocco =
-- UTC), and first in line once its day has come
create table if not exists social_due (
  id text primary key,
  day text not null
);
-- the pictures Instagram and Facebook fetch by URL (/social/img/<name>), JPEG bytes
create table if not exists social_img (name text primary key, ct text not null default 'image/jpeg', data blob not null, at text not null);
