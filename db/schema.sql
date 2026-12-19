-- Awaaz database schema. Run this first in the Supabase SQL editor, then db/seed.sql.

drop table if exists status_events cascade;
drop table if exists reports cascade;
drop table if exists issues cascade;
drop table if exists authorities cascade;
drop sequence if exists issue_seq;

create table authorities (
  authority_id text primary key,
  name         text not null,
  categories   text[] not null
);

create sequence issue_seq start 1001;

create table issues (
  issue_id          text primary key,                       -- AWZ-LHR-#####
  category          text not null check (category in ('roads','water','sewage','electricity','streetlights','waste','other')),
  severity          text not null check (severity in ('low','medium','high','urgent')),
  authority_id      text not null references authorities(authority_id),
  status            text not null default 'filed'
                    check (status in ('filed','acknowledged','in_progress','resolved')),
  summary_en        text not null,
  area              text,
  lat               double precision not null,
  lng               double precision not null,
  report_count      integer not null default 1,
  first_reported_at timestamptz not null default now(),
  updated_at        timestamptz not null default now()
);

create table reports (
  report_id    uuid primary key,
  issue_id     text not null references issues(issue_id) on delete cascade,
  description  text not null,
  language     text,
  photo_url    text,
  photo_data   bytea,          -- used only when Supabase Storage is not configured
  photo_mime   text,
  lat          double precision not null,
  lng          double precision not null,
  created_at   timestamptz not null default now(),
  session_hash text
);

create table status_events (
  event_id    bigserial primary key,
  issue_id    text not null references issues(issue_id) on delete cascade,
  from_status text,
  to_status   text not null,
  changed_at  timestamptz not null default now(),
  changed_by  text
);

create index issues_authority_status_idx on issues (authority_id, status);
create index issues_category_idx on issues (category, status);
create index issues_latlng_idx on issues (lat, lng);
create index reports_issue_idx on reports (issue_id);
create index events_issue_idx on status_events (issue_id);

-- Block the public Supabase REST API from these tables. The app connects as the database owner, which is unaffected.
alter table authorities enable row level security;
alter table issues enable row level security;
alter table reports enable row level security;
alter table status_events enable row level security;
