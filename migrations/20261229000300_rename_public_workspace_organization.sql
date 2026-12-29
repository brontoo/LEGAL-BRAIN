begin;
set local lock_timeout = '3s';

-- Owner's choice (Telegram 2026-12-29 12:43): the word "Evaluation" is gone from
-- the public workspace everywhere, including the organization name. Cosmetic only:
-- no grant, ACL, function or role changes with it.
update legal_brain.organizations
set name = 'LEGAL BRAIN'
where id = 'e8c74d75-008a-4d6e-bec8-245de43a6c56'
  and name = 'LEGAL BRAIN Evaluation';

commit;
