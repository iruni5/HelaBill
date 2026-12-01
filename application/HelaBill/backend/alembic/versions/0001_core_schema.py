"""Core schema (blueprint §3, implemented exactly).

Adds, only where Supabase's own ``auth.users`` does not exist (local development
database), a minimal ``auth.users`` table so foreign keys and the profile trigger
work identically in both environments.

Revision ID: 0001
Revises:
Create Date: 2026-11-29
"""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

PUBLIC_TABLES = [
    "profiles", "premises", "documents", "jobs", "extraction_runs", "extracted_fields",
    "bills", "tariff_sources", "tariff_versions", "calculations", "kb_documents",
    "kb_chunks", "conversations", "messages", "ai_usage", "audit_log",
]

LOCAL_AUTH = """
do $$
begin
  if not exists (
    select 1 from information_schema.tables where table_schema = 'auth' and table_name = 'users'
  ) then
    create schema if not exists auth;
    -- Minimal stand-in for Supabase's auth.users (LOCAL DEVELOPMENT ONLY).
    create table auth.users (
      id uuid primary key default gen_random_uuid(),
      email text unique,
      encrypted_password text,
      raw_app_meta_data jsonb not null default '{}',
      raw_user_meta_data jsonb not null default '{}',
      created_at timestamptz not null default now()
    );
  end if;
end $$;
"""

STATEMENTS = [
    "create extension if not exists vector",
    "create extension if not exists btree_gist",
    "create type lang as enum ('en','si','ta')",
    "create type utility as enum ('CEB','LECO')",
    "create type doc_status as enum "
    "('uploaded','queued','processing','needs_review','confirmed','failed')",
    "create type field_status as enum ('ok','needs_review','missing','corrected')",
    "create type bill_source as enum ('upload','manual','synthetic')",
    "create type job_status as enum ('queued','running','done','failed')",
    "create type tariff_status as enum ('draft','verified','retired')",
    "create type msg_role as enum ('user','assistant','tool')",
    """
    create table profiles (
      id uuid primary key references auth.users(id) on delete cascade,
      display_name text check (char_length(display_name) <= 80),
      preferred_language lang not null default 'en',
      created_at timestamptz not null default now(),
      updated_at timestamptz not null default now()
    )""",
    """
    create table premises (
      id uuid primary key default gen_random_uuid(),
      user_id uuid not null references auth.users(id) on delete cascade,
      nickname text not null default 'Home',
      utility utility not null default 'CEB',
      tariff_category text not null default 'DOMESTIC',
      account_ref_hash text,
      account_ref_last4 text,
      created_at timestamptz not null default now(),
      unique (user_id, account_ref_hash)
    )""",
    """
    create table documents (
      id uuid primary key default gen_random_uuid(),
      user_id uuid not null references auth.users(id) on delete cascade,
      premises_id uuid references premises(id) on delete set null,
      storage_path text not null unique,
      original_filename text not null,
      mime_type text not null check (mime_type in ('application/pdf','image/jpeg','image/png')),
      size_bytes int not null check (size_bytes between 1 and 10485760),
      sha256 char(64) not null,
      page_count int check (page_count between 1 and 5),
      status doc_status not null default 'uploaded',
      error_code text,
      created_at timestamptz not null default now(),
      delete_after timestamptz not null default now() + interval '90 days',
      unique (user_id, sha256)
    )""",
    "create index on documents (user_id, created_at desc)",
    """
    create table jobs (
      id bigint generated always as identity primary key,
      kind text not null check (kind in ('extract_document','ingest_kb_document','purge_expired')),
      document_id uuid references documents(id) on delete cascade,
      payload jsonb not null default '{}',
      status job_status not null default 'queued',
      attempts int not null default 0 check (attempts <= 5),
      run_after timestamptz not null default now(),
      locked_at timestamptz,
      last_error text,
      created_at timestamptz not null default now()
    )""",
    "create index on jobs (status, run_after)",
    """
    create table extraction_runs (
      id uuid primary key default gen_random_uuid(),
      document_id uuid not null references documents(id) on delete cascade,
      route text not null check (route in ('text','ocr','hybrid')),
      layout_id text,
      engine_versions jsonb not null default '{}',
      page_metrics jsonb not null default '[]',
      started_at timestamptz not null default now(),
      finished_at timestamptz
    )""",
    """
    create table extracted_fields (
      id uuid primary key default gen_random_uuid(),
      run_id uuid not null references extraction_runs(id) on delete cascade,
      field_name text not null,
      raw_text text,
      value text,
      confidence numeric(4,3) check (confidence between 0 and 1),
      page int,
      bbox jsonb,
      status field_status not null,
      user_value text,
      unique (run_id, field_name)
    )""",
    """
    create table bills (
      id uuid primary key default gen_random_uuid(),
      user_id uuid not null references auth.users(id) on delete cascade,
      premises_id uuid not null references premises(id) on delete cascade,
      document_id uuid unique references documents(id) on delete set null,
      source bill_source not null,
      period_start date not null,
      period_end date not null,
      prev_reading int check (prev_reading >= 0),
      curr_reading int check (curr_reading >= 0),
      meter_rollover boolean not null default false,
      units_kwh numeric(10,2) not null check (units_kwh >= 0),
      tariff_category text not null,
      printed_total numeric(12,2),
      printed_breakdown jsonb not null default '{}',
      due_date date,
      confirmed_at timestamptz not null default now(),
      check (period_end - period_start between 1 and 120),
      exclude using gist (premises_id with =, daterange(period_start, period_end, '[)') with &&)
    )""",
    "create index on bills (user_id, period_end desc)",
    """
    create table tariff_sources (
      id uuid primary key default gen_random_uuid(),
      publisher text not null, title text not null, url text not null,
      published_on date, sha256 char(64), retrieved_at timestamptz not null
    )""",
    """
    create table tariff_versions (
      id text primary key,
      category text not null,
      effective_from date not null,
      effective_to date,
      status tariff_status not null default 'draft',
      source_id uuid not null references tariff_sources(id),
      source_pages text not null,
      rules jsonb not null,
      rules_sha256 char(64) not null,
      verified_by text, verified_at timestamptz, notes text,
      exclude using gist (category with =,
        daterange(effective_from, coalesce(effective_to, 'infinity'::date), '[)') with &&)
        where (status = 'verified')
    )""",
    """
    create table calculations (
      id uuid primary key default gen_random_uuid(),
      user_id uuid references auth.users(id) on delete cascade,
      bill_id uuid references bills(id) on delete cascade,
      tariff_version_ids text[] not null,
      engine_version text not null,
      input jsonb not null,
      line_items jsonb not null,
      total numeric(12,2) not null,
      is_estimate boolean not null,
      warnings jsonb not null default '[]',
      created_at timestamptz not null default now()
    )""",
    "create index on calculations (bill_id, created_at desc)",
    """
    create table kb_documents (
      id uuid primary key default gen_random_uuid(),
      source_url text not null, title text not null, publisher text not null,
      doc_type text not null, language lang not null,
      published_on date, effective_from date, effective_to date,
      sha256 char(64) not null unique, storage_path text,
      status text not null check (status in ('pending','ingested','failed','retired')),
      retrieved_at timestamptz not null
    )""",
    """
    create table kb_chunks (
      id bigint generated always as identity primary key,
      kb_document_id uuid not null references kb_documents(id) on delete cascade,
      chunk_index int not null,
      page_from int, page_to int, section text,
      content text not null,
      token_count int not null,
      embedding vector(768) not null,
      tsv tsvector generated always as (to_tsvector('simple', content)) stored,
      unique (kb_document_id, chunk_index)
    )""",
    "create index on kb_chunks using hnsw (embedding vector_cosine_ops)",
    "create index on kb_chunks using gin (tsv)",
    """
    create table conversations (
      id uuid primary key default gen_random_uuid(),
      user_id uuid not null references auth.users(id) on delete cascade,
      title text, language lang not null default 'en',
      created_at timestamptz not null default now(), updated_at timestamptz not null default now()
    )""",
    """
    create table messages (
      id bigint generated always as identity primary key,
      conversation_id uuid not null references conversations(id) on delete cascade,
      role msg_role not null, content text not null,
      citations jsonb not null default '[]', tool_calls jsonb not null default '[]',
      model text, tokens_in int, tokens_out int,
      created_at timestamptz not null default now()
    )""",
    "create index on messages (conversation_id, id)",
    """
    create table ai_usage (
      user_id uuid not null references auth.users(id) on delete cascade,
      day date not null, requests int not null default 0,
      primary key (user_id, day)
    )""",
    """
    create table audit_log (
      id bigint generated always as identity primary key,
      user_id uuid, action text not null, entity text not null, entity_id text,
      meta jsonb not null default '{}', at timestamptz not null default now()
    )""",
    # Calculations are immutable: a recalculation is a new row.
    """
    create or replace function public.calculations_immutable() returns trigger
    language plpgsql as $$
    begin
      raise exception 'calculations are immutable; insert a new row instead';
    end $$""",
    """
    create trigger calculations_no_update before update on calculations
    for each row execute function public.calculations_immutable()""",
    # Profile row for every new auth user.
    """
    create or replace function public.handle_new_user() returns trigger
    language plpgsql security definer set search_path = public as $$
    begin
      insert into public.profiles (id, display_name)
      values (new.id, left(nullif(new.raw_user_meta_data ->> 'display_name', ''), 80))
      on conflict (id) do nothing;
      return new;
    end $$""",
    """
    create trigger on_auth_user_created after insert on auth.users
    for each row execute function public.handle_new_user()""",
]


def upgrade() -> None:
    op.execute(LOCAL_AUTH)
    for statement in STATEMENTS:
        op.execute(statement)
    # Every public table: RLS on, no client policies (backend-only access, §3).
    for table in PUBLIC_TABLES:
        op.execute(f"alter table public.{table} enable row level security")


def downgrade() -> None:
    op.execute("drop trigger if exists on_auth_user_created on auth.users")
    op.execute("drop function if exists public.handle_new_user()")
    for table in reversed(PUBLIC_TABLES):
        op.execute(f"drop table if exists public.{table} cascade")
    op.execute("drop function if exists public.calculations_immutable()")
    for enum in ("msg_role", "tariff_status", "job_status", "bill_source", "field_status",
                 "doc_status", "utility", "lang"):
        op.execute(f"drop type if exists {enum}")
