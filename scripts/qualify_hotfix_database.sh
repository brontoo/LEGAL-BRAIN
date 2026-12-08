#!/usr/bin/env bash
# Run each integration module on its own fresh, socket-only synthetic database.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
snapshot=$(cat "$root/hotfix-linux-snapshot.txt")
case "$snapshot" in /tmp/legal-hotfix-source.*) ;; *) exit 2;; esac
pgbin=/usr/lib/postgresql/18/bin
venv=/tmp/legal-hotfix-venv
"$venv/bin/pip" install --disable-pip-version-check -q google-api-python-client==2.201.0 \
  google-auth==2.59.1 google-auth-oauthlib==1.5.0 python-docx==1.2.0 pymupdf==1.28.2 pillow beautifulsoup4==4.15.0
for source in scripts/run_hotfix_integration.py scripts/test_chat_hotfix_integration.py; do
  cp "$root/$source" "$snapshot/$source"
done
chmod 755 "$snapshot"
cd "$snapshot"
runner=()
if [ "$EUID" -eq 0 ]; then runner=(runuser -u postgres --); fi
status=0
for module in scripts.test_chat_hotfix_integration scripts.test_functional_recovery \
  scripts.test_enterprise_foundation scripts.test_knowledge_hub scripts.test_owned_archive_recovery \
  scripts.test_drafting_studio scripts.test_contract_lifecycle scripts.test_litigation \
  scripts.test_legal_mail scripts.test_workpapers_governance scripts.test_legal_operations \
  scripts.test_knowledge_administration scripts.test_knowledge_parser; do
  # The mail quarantine rehearsal explicitly requires its own fixture prefix.
  # Only the disposable snapshot's bootstrap naming is changed; isolation is identical.
  if [ "$module" = scripts.test_legal_mail ]; then
    cp scripts/bootstrap_governance_fixture.sh scripts/bootstrap_governance_fixture.saved
    sed -i 's/legal-phase3b-phase4d\./legal-phase3b-phase4c./g' scripts/bootstrap_governance_fixture.sh
  fi
  socket=$("${runner[@]}" bash scripts/bootstrap_operations_fixture.sh "$pgbin")
  if [ -f scripts/bootstrap_governance_fixture.saved ]; then
    mv scripts/bootstrap_governance_fixture.saved scripts/bootstrap_governance_fixture.sh
  fi
  trap '"${runner[@]}" "$pgbin/pg_ctl" -D "$socket/data" -m fast -w stop >/dev/null' EXIT
  "${runner[@]}" "$pgbin/psql" -X -U agent -h "$socket" -p 55439 postgres -v ON_ERROR_STOP=1 \
    -f migrations/20261206000100_owned_archive_read.sql \
    -f migrations/20261206000200_owned_archive_model.sql \
    -f migrations/20261206000300_hosted_drive_worker.sql > "$root/hotfix-db-migrations.log" 2>&1
  if ! "${runner[@]}" env PHASE3B_TEST_SOCKET="$socket" PHASE3C_TESSDATA=/usr/share/tesseract-ocr/5/tessdata PYTHONPATH="$snapshot" \
    "$venv/bin/python" scripts/run_hotfix_integration.py "$module" > "$root/hotfix-${module##*.}.log" 2>&1; then status=1; fi
  "${runner[@]}" "$pgbin/pg_ctl" -D "$socket/data" -m fast -w stop >/dev/null
  trap - EXIT
  printf 'Finished %s\n' "$module"
done
exit "$status"
