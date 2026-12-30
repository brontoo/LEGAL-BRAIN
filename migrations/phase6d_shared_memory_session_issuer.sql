-- من صاحب الجلسة؟ دالةٌ واحدة تُعيد مُصدِر الهوية، فيُميَّز الزائر المجهول عن المسجَّل.
--
-- لماذا: دور التطبيق لا يملك صلاحية القراءة على `profiles` ولا على `auth_sessions`
-- (permission denied)، فكان كل كاتبٍ يُعامَل كزائر مجهول وتُثبَّت ذاكرته على جلسته.
-- وهذا آمن لكنه يمنع الذاكرة من البقاء بين جلسات المستخدم المسجَّل. الدالة هنا
-- SECURITY DEFINER كـ`actor()` تماماً، وتكشف المُصدِر وحده — لا اسماً ولا بريداً.
--
-- إضافية بالكامل: دالة قراءة واحدة ومنح تنفيذها. لا جدول ولا صفّ ولا صلاحية قائمة تتغيّر.
begin;
set local search_path = legal_brain, public, extensions, pg_catalog;

create or replace function session_issuer() returns text
language sql stable security definer set search_path = pg_catalog as $$
  select p.issuer
  from legal_brain.auth_sessions s join legal_brain.profiles p on p.id = s.user_id
  where s.digest = current_setting('legal_brain.session', true)
    and s.revoked_at is null and s.expires_at > statement_timestamp() and p.enabled
$$;
revoke all on function session_issuer() from public;
grant execute on function session_issuer() to legal_brain_app;
commit;
