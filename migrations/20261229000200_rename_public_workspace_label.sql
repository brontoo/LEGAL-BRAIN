begin;
set local lock_timeout = '3s';

-- Owner's choice (Telegram 2026-12-29 12:41, option 1): the shared public
-- workspace is labelled LEGAL BRAIN instead of Evaluation Entity. Cosmetic only:
-- no grant, ACL, function or role changes with it, and the shared profile keeps
-- exactly the access it had before this statement.
update legal_brain.entities
set name = 'LEGAL BRAIN'
where org_id = 'e8c74d75-008a-4d6e-bec8-245de43a6c56'
  and id = 'd27318de-488b-4f20-b4b2-c607fad76b22'
  and name = 'Evaluation Entity';

commit;
