"""Inspect one approved Drive root without downloading files or changing any records."""

import argparse
from collections import Counter, deque
import json
import os
from pathlib import Path

from google.auth.exceptions import GoogleAuthError
from google.oauth2 import service_account
from google_auth_httplib2 import AuthorizedHttp
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from httplib2 import Http

from knowledge.provider import DriveAPI, FOLDER, SHORTCUT, ProviderError


def inventory(provider, root, drive, limit):
    pending = deque([(root, 0)])
    seen = set()
    counts = Counter()
    while pending:
        folder, depth = pending.popleft()
        if folder in seen:
            raise ProviderError("duplicate_folder_reference")
        seen.add(folder)
        cursor = None
        tokens = set()
        while True:
            files, cursor = provider.children(folder, cursor)
            for entry in files:
                if entry.drive != drive or entry.parents != (folder,):
                    raise ProviderError("inventory_scope_changed")
                counts["entries"] += 1
                if counts["entries"] > limit:
                    raise ProviderError("inventory_limit")
                if entry.mime == FOLDER:
                    if depth >= 30:
                        raise ProviderError("inventory_depth")
                    pending.append((entry.id, depth + 1))
                    counts["folders"] += 1
                elif entry.mime == SHORTCUT:
                    counts["shortcuts_ignored"] += 1
                else:
                    counts["files"] += 1
            if not cursor:
                break
            if cursor in tokens:
                raise ProviderError("inventory_pagination_loop")
            tokens.add(cursor)
    return dict(counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-entries", type=int, default=1000, metavar="1..10000")
    args = parser.parse_args()
    if not 1 <= args.max_entries <= 10000:
        parser.error("--max-entries must be between 1 and 10000")
    folder = os.environ.get("LEGAL_BRAIN_DRIVE_INVENTORY_ROOT")
    drive = os.environ.get("LEGAL_BRAIN_DRIVE_INVENTORY_SHARED_DRIVE")
    key = os.environ.get("LEGAL_BRAIN_DRIVE_INVENTORY_CREDENTIALS")
    if not folder or not key or not Path(key).is_file():
        parser.error("An approved root and a restricted service identity file are required")
    try:
        credentials = service_account.Credentials.from_service_account_file(
            key, scopes=["https://www.googleapis.com/auth/drive.metadata.readonly"]
        )
        with build("drive","v3",http=AuthorizedHttp(credentials,http=Http(timeout=12)),cache_discovery=False) as service:
            provider = DriveAPI(service, drive)
            root = provider.info(folder)
            if root.mime != FOLDER or root.drive != drive:
                raise ProviderError("approved_root_mismatch")
            print(json.dumps(inventory(provider,folder,drive,args.max_entries)))
    except (ProviderError, GoogleAuthError, HttpError, OSError, ValueError) as exc:
        # Credential and provider data are excluded from output.
        parser.exit(1, f"Inventory failed ({type(exc).__name__}).\n")


if __name__ == "__main__":
    main()
