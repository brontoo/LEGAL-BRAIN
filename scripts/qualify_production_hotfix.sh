#!/usr/bin/env bash
# Local Linux-only qualification. Never reads a hosted DSN or loads model weights.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
venv=/tmp/legal-hotfix-venv
python3 -m venv "$venv"
"$venv/bin/pip" install --disable-pip-version-check -q \
  fastapi==0.142.2 pydantic==2.13.5 python-dotenv==1.2.4 \
  'psycopg[binary]==3.3.3' PyJWT==2.15.1 cryptography httpx \
  openpyxl==3.1.5 defusedxml==0.7.1 typing_extensions \
  supabase==2.32.0 langgraph==1.2.12 langchain-core==1.6.6 \
  langchain-google-genai==4.4.0 google-genai==2.28.0
snapshot=$(mktemp -d /tmp/legal-hotfix-source.XXXXXX)
git -C "$root" archive HEAD | tar -x -C "$snapshot"
# Overlay only reviewed source changes, normalizing checkout CRLF back to Git LF.
"$venv/bin/python" - "$root" "$snapshot" <<'PY'
import pathlib, subprocess, sys
root, target = map(pathlib.Path, sys.argv[1:])
changed = subprocess.check_output(['git','-C',str(root),'diff','--name-only'], text=True).splitlines()
added = ['provider_execution.py','chat_execution.py','tests/test_production_hotfix.py',
         'scripts/test_chat_hotfix_integration.py']
for name in changed + added:
    source = root / name
    if source.is_file():
        output = target / name
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(source.read_bytes().replace(b'\r\n',b'\n'))
PY
cd "$snapshot"
set +e
"$venv/bin/python" -m unittest discover -s tests -t . > "$root/hotfix-linux-tests.log" 2>&1
result=$?
set -e
printf 'Unit suite exit: %s; snapshot: %s\n' "$result" "$snapshot"
printf '%s\n' "$snapshot" > "$root/hotfix-linux-snapshot.txt"
if [ "$result" -ne 0 ]; then exit "$result"; fi
bash "$root/scripts/qualify_hotfix_database.sh"
