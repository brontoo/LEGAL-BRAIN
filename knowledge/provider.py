"""Read-only provider contracts for scoped Drive synchronization."""

from dataclasses import dataclass
from io import BytesIO
from time import sleep

FOLDER = "application/vnd.google-apps.folder"
SHORTCUT = "application/vnd.google-apps.shortcut"
WORKSPACE_DOC = "application/vnd.google-apps.document"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
LIMIT = 16 * 1024 * 1024
FIELDS = "id,name,mimeType,parents,driveId,version,modifiedTime,size,md5Checksum,trashed"


class ProviderError(Exception):
    def __init__(self, reason: str, *, retry=False):
        super().__init__(reason)
        self.reason = reason
        self.retry = retry


@dataclass(frozen=True)
class File:
    id: str
    name: str
    mime: str
    parents: tuple[str, ...] = ()
    drive: str | None = None
    version: str | None = None
    modified: str | None = None
    size: int | None = None
    checksum: str | None = None

    @classmethod
    def read(cls, value):
        return cls(value["id"], value["name"], value["mimeType"], tuple(value.get("parents", ())),
                   value.get("driveId"), str(value["version"]) if "version" in value else None,
                   value.get("modifiedTime"), int(value["size"]) if "size" in value else None,
                   value.get("md5Checksum"))


@dataclass(frozen=True)
class Change:
    id: str | None
    removed: bool = False
    reconcile: bool = False


@dataclass(frozen=True)
class Feed:
    changes: tuple[Change, ...]
    next_cursor: str
    more: bool


class BoundedBuffer(BytesIO):
    def write(self, data):
        if self.tell() + len(data) > LIMIT:
            raise ProviderError("oversized")
        return super().write(data)


class DriveAPI:
    """Adapter for an injected Google discovery service and one connector cursor scope.

    No credential loading, consent endpoint, modification method or live worker wiring.
    """

    def __init__(self, service, drive=None, *, wait=sleep):
        self.service, self.drive, self.wait = service, drive, wait

    def _retry(self, action, *, cursor=False):
        from googleapiclient.errors import HttpError

        for attempt in range(3):
            try:
                return action()
            except HttpError as exc:
                status = exc.resp.status
                if status == 410 or (cursor and status == 400):
                    raise ProviderError("cursor_expired") from None
                if status in (401, 403, 404):
                    # Google can use 403 for rate limits as well as revoked permission.
                    rate_limit = exc.reason in ("Rate Limit Exceeded", "User Rate Limit Exceeded") or bool(
                        exc.resp.get("retry-after"))
                    if not rate_limit:
                        raise ProviderError("unreachable") from None
                elif status != 429 and status < 500:
                    raise ProviderError("provider_rejected") from None
            except (TimeoutError, OSError):
                pass
            if attempt < 2:
                self.wait(2 ** attempt)
        raise ProviderError("provider_retry_exhausted", retry=True)

    def start(self):
        args = {"supportsAllDrives": True}
        if self.drive:
            args["driveId"] = self.drive
        return self._retry(lambda: self.service.changes().getStartPageToken(**args).execute())["startPageToken"]

    def info(self, identity):
        value = self._retry(lambda: self.service.files().get(
            fileId=identity, supportsAllDrives=True, fields=FIELDS).execute())
        if value.get("trashed"):
            raise ProviderError("unreachable")
        return File.read(value)

    def children(self, folder, token=None):
        # Quote the Drive query literal, including a provider ID containing a backslash.
        escaped = folder.replace("\\", "\\\\").replace("'", "\\'")
        args = dict(q=f"'{escaped}' in parents and trashed = false", supportsAllDrives=True,
                    includeItemsFromAllDrives=True, fields=f"nextPageToken,incompleteSearch,files({FIELDS})",
                    pageSize=100, pageToken=token, corpora="drive" if self.drive else "user")
        if self.drive:
            args["driveId"] = self.drive
        result = self._retry(lambda: self.service.files().list(**args).execute())
        if result.get("incompleteSearch"):
            raise ProviderError("incomplete_discovery", retry=True)
        return tuple(File.read(row) for row in result.get("files", ())), result.get("nextPageToken")

    def changes(self, cursor):
        args = dict(pageToken=cursor, supportsAllDrives=True, includeItemsFromAllDrives=True,
                    includeRemoved=True, pageSize=100,
                    fields="nextPageToken,newStartPageToken,changes(changeType,fileId,removed,file(mimeType))")
        if self.drive:
            args["driveId"] = self.drive
        value = self._retry(lambda: self.service.changes().list(**args).execute(), cursor=True)
        rows = tuple(Change(item.get("fileId"), bool(item.get("removed")),
                    item.get("changeType") != "file" or (item.get("file") or {}).get("mimeType") == FOLDER
                    or bool(item.get("removed") and not item.get("file")))
                    for item in value.get("changes", ()))
        return Feed(rows, value.get("nextPageToken") or value["newStartPageToken"], bool(value.get("nextPageToken")))

    def permissions(self, identity):
        cursor, seen = None, set()
        for _ in range(100):
            value = self._retry(lambda: self.service.permissions().list(
                fileId=identity, supportsAllDrives=True, pageSize=100, pageToken=cursor,
                fields="nextPageToken,permissions(type,emailAddress,role,deleted,expirationTime)").execute())
            yield from value.get("permissions", ())
            cursor = value.get("nextPageToken")
            if not cursor:
                return
            if cursor in seen:
                break
            seen.add(cursor)
        raise ProviderError("permission_pages_incomplete", retry=True)

    def download(self, file):
        from googleapiclient.http import MediaIoBaseDownload

        if file.size is not None and file.size > LIMIT:
            raise ProviderError("oversized")
        mime = DOCX if file.mime == WORKSPACE_DOC else file.mime
        request = (self.service.files().export_media(fileId=file.id, mimeType=mime)
                   if file.mime == WORKSPACE_DOC else self.service.files().get_media(fileId=file.id, supportsAllDrives=True))
        with BoundedBuffer() as buffer:
            reader = MediaIoBaseDownload(buffer, request, chunksize=1024 * 1024)
            for _ in range(32):
                _, done = self._retry(lambda: reader.next_chunk(num_retries=0))
                if done:
                    return mime, buffer.getvalue()
        raise ProviderError("partial_download", retry=True)


def connect_readonly(credentials_path, drive):
    from google.oauth2 import service_account
    from google_auth_httplib2 import AuthorizedHttp
    from googleapiclient.discovery import build
    from httplib2 import Http

    credentials = service_account.Credentials.from_service_account_file(
        credentials_path, scopes=["https://www.googleapis.com/auth/drive.readonly"]
    )
    return build("drive", "v3", http=AuthorizedHttp(credentials, http=Http(timeout=12)),
                 cache_discovery=False)
