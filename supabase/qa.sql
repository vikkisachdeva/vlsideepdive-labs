-- vlsideepdive labs: "Ask" Q&A board (Supabase / PostgreSQL).
-- Run once in the Supabase SQL editor (Dashboard -> SQL Editor -> New query -> paste -> Run).
-- Safe to run again: everything is create-or-replace / if-not-exists.
--
-- Rules enforced here, in the database, so they hold even if someone bypasses the web page:
--   * anyone can read; only signed-in users who have a profile (display name) can post
--   * no links, no email addresses, no phone numbers, no vulgar words (qa_check_text)
--   * only display names are shown (emails stay in auth.users and are never exposed)
--   * any signed-in user can report a post once; 3 reports hide it until an admin reviews it
--   * authors can delete their own posts; admins can hide, unhide or delete any post
--   * nobody can edit a post after it is published (so a clean post cannot be changed into a bad one)

-- ---------- admins ----------
create table if not exists public.qa_admins (
  user_id uuid primary key references auth.users (id) on delete cascade
);
alter table public.qa_admins enable row level security;
-- no policies: nobody can read or change this table through the API

create or replace function public.qa_is_admin() returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.qa_admins where user_id = auth.uid());
$$;
grant execute on function public.qa_is_admin() to anon, authenticated;

-- ---------- content filter ----------
-- Returns null when the text is fine, otherwise a short reason shown to the poster.
create or replace function public.qa_check_text(t text) returns text
language plpgsql immutable set search_path = public as $$
declare
  s text;      -- lower case
  n text;      -- lower case, leetspeak folded, only letters and single spaces
  squeezed text;
  w text;
  m text[];
  digits text;
  bad text[] := array[
    -- English
    'fuck','fucks','fucked','fucker','fuckers','fucking','fuckin','motherfucker','motherfuckers','fck','fcuk','fuk','fuq','wtf','stfu',
    'shit','shits','shitty','bullshit','bitch','bitches','bastard','bastards','asshole','assholes','ass','arse','arsehole','dick','dicks','dickhead',
    'cock','cocks','cunt','cunts','pussy','pussies','twat','wanker','wank','slut','sluts','whore','whores','hoe','hoes','prick','douche','douchebag',
    'porn','porno','pornography','nude','nudes','naked','sex','sexy','horny','boobs','boob','tits','tit','penis','vagina','dildo','blowjob','handjob','cum','orgasm',
    'nigger','nigga','niggas','faggot','fag','fags','retard','retards','retarded','rape','rapist','kys',
    -- Hindi / Hinglish
    'chutiya','chutiye','chutia','chootiya','madarchod','maderchod','bhenchod','behenchod','bhenchodd','bsdk','bhosdike','bhosadike','bhosda','bhosdi',
    'gandu','gaandu','gand','gaand','lund','lauda','loda','lavda','lawda','randi','raand','harami','haramzada','haramzadi','kamina','kamine',
    'chod','chodu','chodna','jhatu','jhaat','tatte','tatti','behen ke','maa ki','teri maa ki'
  ];
begin
  if t is null then return null; end if;
  s := lower(t);

  -- links: any scheme, www., or something that looks like a domain name
  if s ~ '(https?|ftp)\s*:\s*/' or s ~ '\mwww\s*\.' or s ~ '(^|[^a-z0-9@])[a-z0-9][a-z0-9-]*(\.|\s+dot\s+)(com|net|org|in|io|co|ly|me|ai|app|dev|xyz|info|biz|site|online|link|gl|gg|tk|ml|ru|cn|us|uk|tv|to|sh|page|club|shop|store|live|tech|blog|so|be|cc|ws|edu|gov)\M'
     or s ~ '\m(bit\s*\.\s*ly|t\s*\.\s*me|wa\s*\.\s*me|youtu\s*\.\s*be|discord\s*\.\s*gg|tinyurl|linktr\s*\.\s*ee)' then
    return 'Links are not allowed. Describe the resource instead (for example: "the async FIFO lab on this site").';
  end if;

  -- email addresses (also "name at gmail dot com")
  if s ~ '[a-z0-9._%+-]+\s*@\s*[a-z0-9-]+\s*\.\s*[a-z]{2,}' or s ~ '[a-z0-9._-]+\s*(\(at\)|\[at\]|\sat\s)\s*(gmail|yahoo|outlook|hotmail|rediff|proton|icloud)' then
    return 'Email addresses are not allowed. Keep the discussion here, and keep your contact details private.';
  end if;

  -- phone numbers: 10 to 13 digits with at most 3 spaces or dashes between them (e.g. +91 98765 43210),
  -- but not values made only of 0s and 1s (binary is fine) and not lists of numbers like "10 20 30 40 50"
  for m in select regexp_matches(s, '(\+?\d[\d -]*\d)', 'g') loop
    digits := regexp_replace(m[1], '\D', '', 'g');
    if length(digits) between 10 and 13 and digits !~ '^[01]+$'
       and length(m[1]) - length(regexp_replace(m[1], '[ -]', '', 'g')) <= 3 then
      return 'Phone numbers are not allowed. Keep your contact details private.';
    end if;
  end loop;

  -- vulgar words: fold common disguises (leetspeak, symbols between letters) and match whole words
  -- "1", "!" and "|" can stand for i or l, so check both readings
  n := translate(s, '0134578@$!|', 'oleastbasii') || ' ' || translate(s, '0134578@$!|', 'oieastbasii');
  n := regexp_replace(n, '[^a-z]+', ' ', 'g');
  n := ' ' || trim(n) || ' ';
  squeezed := regexp_replace(n, '([a-z])\1{2,}', '\1\1', 'g');       -- fuuuuck -> fuuck
  foreach w in array bad loop
    if position(' ' || w || ' ' in n) > 0 or position(' ' || w || ' ' in squeezed) > 0
       or position(' ' || w || ' ' in regexp_replace(squeezed, '([a-z])\1', '\1', 'g')) > 0 then
      return 'Please keep it clean: vulgar or abusive words are not allowed.';
    end if;
  end loop;
  -- spaced-out words like "f u c k" or "f.u.c.k"
  if regexp_replace(n, '\m([a-z]) (?=[a-z]\M)', '\1', 'g') ~ '\m(fuck|shit|bitch|cunt|chutiya|madarchod|bhenchod|behenchod|gandu|randi|bhosdike)' then
    return 'Please keep it clean: vulgar or abusive words are not allowed.';
  end if;
  return null;
end $$;
grant execute on function public.qa_check_text(text) to anon, authenticated;

-- ---------- tables ----------
create table if not exists public.qa_questions (
  id bigint generated always as identity primary key,
  user_id uuid not null default auth.uid() references public.profiles (id) on delete cascade,
  topic text not null default 'general' check (topic in ('general','logic','verilog','systemverilog','vhdl','sva','dv','synth','cdc','sta','pd','lp','career')),
  title text not null check (char_length(btrim(title)) between 10 and 150),
  body text not null default '' check (char_length(body) <= 3000),
  answer_count int not null default 0,
  report_count int not null default 0,
  hidden boolean not null default false,
  created_at timestamptz not null default now()
);
create index if not exists qa_questions_created on public.qa_questions (created_at desc);
-- related vlsideepdive YouTube video (set by an admin only, once the question is answered)
alter table public.qa_questions add column if not exists video_id text check (video_id ~ '^[A-Za-z0-9_-]{11}$');
alter table public.qa_questions add column if not exists video_title text check (char_length(video_title) <= 200);

create table if not exists public.qa_answers (
  id bigint generated always as identity primary key,
  question_id bigint not null references public.qa_questions (id) on delete cascade,
  user_id uuid not null default auth.uid() references public.profiles (id) on delete cascade,
  body text not null check (char_length(btrim(body)) between 2 and 3000),
  report_count int not null default 0,
  hidden boolean not null default false,
  created_at timestamptz not null default now()
);
create index if not exists qa_answers_q on public.qa_answers (question_id, created_at);

create table if not exists public.qa_reports (
  kind text not null check (kind in ('q','a')),
  post_id bigint not null,
  user_id uuid not null default auth.uid() references auth.users (id) on delete cascade,
  reason text not null default 'other' check (reason in ('vulgar','spam','personal','wrong','other')),
  created_at timestamptz not null default now(),
  primary key (kind, post_id, user_id)
);

-- ---------- triggers ----------
create or replace function public.qa_before_write() returns trigger
language plpgsql security definer set search_path = public as $$
declare why text;
begin
  if tg_op = 'INSERT' then
    if auth.uid() is null then raise exception 'Sign in to post.'; end if;
    new.user_id := auth.uid();
    new.created_at := clock_timestamp();
    new.hidden := false;
    new.report_count := 0;
    if tg_table_name = 'qa_questions' then
      new.answer_count := 0;
      if not public.qa_is_admin() then new.video_id := null; new.video_title := null; end if;
      new.title := btrim(new.title); new.body := btrim(coalesce(new.body, ''));
      why := coalesce(public.qa_check_text(new.title), public.qa_check_text(new.body));
    else
      new.body := btrim(new.body);
      if not exists (select 1 from public.qa_questions q where q.id = new.question_id and not q.hidden) then
        raise exception 'This question is not open for answers.';
      end if;
      why := public.qa_check_text(new.body);
    end if;
    if why is not null then raise exception '%', why using errcode = 'P0001'; end if;
    return new;
  end if;
  -- UPDATE: content can never change. Admins may change "hidden"; the counters are kept by triggers.
  if new.user_id is distinct from old.user_id or new.created_at is distinct from old.created_at or new.body is distinct from old.body then
    raise exception 'Posts cannot be edited.';
  end if;
  if tg_table_name = 'qa_questions' then
    if new.title is distinct from old.title or new.topic is distinct from old.topic then raise exception 'Posts cannot be edited.'; end if;
  elsif to_jsonb(new)->>'question_id' is distinct from to_jsonb(old)->>'question_id' then
    raise exception 'Posts cannot be edited.';
  end if;
  if new.hidden is distinct from old.hidden and not public.qa_is_admin() and current_setting('qa.internal', true) is distinct from 'on' then
    raise exception 'Only an admin can hide or unhide posts.';
  end if;
  return new;
end $$;
drop trigger if exists qa_q_before on public.qa_questions;
create trigger qa_q_before before insert or update on public.qa_questions for each row execute function public.qa_before_write();
drop trigger if exists qa_a_before on public.qa_answers;
create trigger qa_a_before before insert or update on public.qa_answers for each row execute function public.qa_before_write();

-- keep answer_count right
create or replace function public.qa_answer_count() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  perform set_config('qa.internal', 'on', true);
  update public.qa_questions q set answer_count = (select count(*) from public.qa_answers a where a.question_id = q.id and not a.hidden)
   where q.id = coalesce(new.question_id, old.question_id);
  perform set_config('qa.internal', 'off', true);
  return null;
end $$;
drop trigger if exists qa_a_count on public.qa_answers;
create trigger qa_a_count after insert or delete or update of hidden on public.qa_answers for each row execute function public.qa_answer_count();

-- reports: one per user per post; 3 reports hide the post
create or replace function public.qa_after_report() returns trigger
language plpgsql security definer set search_path = public as $$
declare c int;
begin
  select count(*) into c from public.qa_reports where kind = new.kind and post_id = new.post_id;
  perform set_config('qa.internal', 'on', true);
  if new.kind = 'q' then
    update public.qa_questions set report_count = c, hidden = hidden or c >= 3 where id = new.post_id;
  else
    update public.qa_answers set report_count = c, hidden = hidden or c >= 3 where id = new.post_id;
  end if;
  perform set_config('qa.internal', 'off', true);
  return null;
end $$;
drop trigger if exists qa_report_after on public.qa_reports;
create trigger qa_report_after after insert on public.qa_reports for each row execute function public.qa_after_report();

create or replace function public.qa_before_report() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if auth.uid() is null then raise exception 'Sign in to report.'; end if;
  new.user_id := auth.uid(); new.created_at := now();
  if new.kind = 'q' and not exists (select 1 from public.qa_questions where id = new.post_id) then raise exception 'Post not found.'; end if;
  if new.kind = 'a' and not exists (select 1 from public.qa_answers where id = new.post_id) then raise exception 'Post not found.'; end if;
  return new;
end $$;
drop trigger if exists qa_report_before on public.qa_reports;
create trigger qa_report_before before insert on public.qa_reports for each row execute function public.qa_before_report();

-- ---------- row-level security ----------
alter table public.qa_questions enable row level security;
alter table public.qa_answers enable row level security;
alter table public.qa_reports enable row level security;

drop policy if exists "qa q read" on public.qa_questions;
drop policy if exists "qa q insert" on public.qa_questions;
drop policy if exists "qa q delete" on public.qa_questions;
drop policy if exists "qa q admin update" on public.qa_questions;
create policy "qa q read" on public.qa_questions for select using (not hidden or user_id = auth.uid() or public.qa_is_admin());
create policy "qa q insert" on public.qa_questions for insert to authenticated with check (user_id = auth.uid());
create policy "qa q delete" on public.qa_questions for delete to authenticated using (user_id = auth.uid() or public.qa_is_admin());
create policy "qa q admin update" on public.qa_questions for update to authenticated using (public.qa_is_admin()) with check (public.qa_is_admin());

drop policy if exists "qa a read" on public.qa_answers;
drop policy if exists "qa a insert" on public.qa_answers;
drop policy if exists "qa a delete" on public.qa_answers;
drop policy if exists "qa a admin update" on public.qa_answers;
create policy "qa a read" on public.qa_answers for select using (not hidden or user_id = auth.uid() or public.qa_is_admin());
create policy "qa a insert" on public.qa_answers for insert to authenticated with check (user_id = auth.uid());
create policy "qa a delete" on public.qa_answers for delete to authenticated using (user_id = auth.uid() or public.qa_is_admin());
create policy "qa a admin update" on public.qa_answers for update to authenticated using (public.qa_is_admin()) with check (public.qa_is_admin());

-- reporters stay private: users only see their own reports, admins see all
drop policy if exists "qa r insert" on public.qa_reports;
drop policy if exists "qa r read" on public.qa_reports;
create policy "qa r insert" on public.qa_reports for insert to authenticated with check (user_id = auth.uid());
create policy "qa r read" on public.qa_reports for select to authenticated using (user_id = auth.uid() or public.qa_is_admin());

grant select on public.qa_questions, public.qa_answers to anon, authenticated;
grant insert, delete, update on public.qa_questions, public.qa_answers to authenticated;
grant select, insert on public.qa_reports to authenticated;

-- ---------- make the site owner an admin ----------
-- Replace the email below with the address you sign in with, then run this line once:
-- insert into public.qa_admins (user_id) select id from auth.users where email = 'you@example.com' on conflict do nothing;
