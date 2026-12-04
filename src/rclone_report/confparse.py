"""Safe rclone.conf parser.

Keeps ONLY non-secret facts about each remote: its name, its type, booleans
(client_id set? token set? service account set?) and, for wrapper remotes
(crypt, alias, union, ...), what they wrap. Secret values are never stored,
returned or logged. We never call `rclone config show` / `config dump`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple

MAX_CONFIG_BYTES = 1024 * 1024

ENCRYPTED_MARKER = "RCLONE_ENCRYPT_V0:"

# Backends that normally authorise with an OAuth token.
OAUTH_TYPES = {
    "drive", "dropbox", "onedrive", "box", "pcloud", "googlephotos", "yandex",
    "hidrive", "jottacloud", "zoho", "premiumizeme", "putio", "sharefile",
}

# Backends that wrap another remote (value of `remote` / `upstreams`).
WRAPPER_TYPES = {"crypt", "alias", "union", "chunker", "compress", "hasher", "cache", "combine"}

TYPE_NAMES = {
    "drive": "Google Drive",
    "dropbox": "Dropbox",
    "onedrive": "OneDrive",
    "box": "Box",
    "pcloud": "pCloud",
    "googlephotos": "Google Photos",
    "s3": "S3",
    "b2": "Backblaze B2",
    "sftp": "SFTP",
    "webdav": "WebDAV",
    "mega": "MEGA",
    "yandex": "Yandex Disk",
    "crypt": "crypt",
    "alias": "alias",
    "union": "union",
    "local": "local",
}

_TYPE_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
_NAME_HEAD_RE = re.compile(r"^:?[A-Za-z0-9_.+@ -]{0,64}")


def sanitize_spec(spec: str, limit: int = 120) -> str:
    """Make a remote spec safe to show.

    On-the-fly remotes and connection strings (":s3,secret=...:bucket",
    "name,key=value:path") can carry secrets, so only the backend/remote
    name is kept for those.
    """
    spec = spec.strip()
    if spec.startswith(":") or "," in spec.split(":", 1)[0] or "=" in spec:
        head = _NAME_HEAD_RE.match(spec)
        return (head.group(0) if head else "") + "…"
    if len(spec) > limit:
        return spec[: limit - 1] + "…"
    return spec


@dataclass(frozen=True)
class RemoteConf:
    name: str
    type: str
    has_client_id: bool = False
    has_token: bool = False
    has_service_account: bool = False
    wraps: Tuple[str, ...] = ()

    @property
    def type_name(self) -> str:
        return TYPE_NAMES.get(self.type, self.type or "?")

    @property
    def uses_oauth(self) -> bool:
        return self.type in OAUTH_TYPES and not self.has_service_account

    @property
    def authorised(self) -> Optional[bool]:
        """True/False for OAuth remotes, None when not applicable."""
        return self.has_token if self.uses_oauth else None


@dataclass
class ConfigInfo:
    path: str
    state: str  # ok | missing | empty | encrypted | unreadable
    remotes: List[RemoteConf] = field(default_factory=list)


def is_encrypted_text(text: str) -> bool:
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith(("#", ";")):
            continue
        return s.startswith(ENCRYPTED_MARKER)
    return False


def parse_config_text(text: str) -> List[RemoteConf]:
    """Parse rclone.conf text into RemoteConf records (no secret values)."""
    remotes: List[RemoteConf] = []
    current: Optional[dict] = None

    def flush() -> None:
        if current is not None:
            remotes.append(
                RemoteConf(
                    name=current["name"],
                    type=current["type"],
                    has_client_id=current["client_id"],
                    has_token=current["token"],
                    has_service_account=current["sa"],
                    wraps=tuple(current["wraps"]),
                )
            )

    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if line.startswith("[") and line.endswith("]"):
            flush()
            current = {"name": line[1:-1].strip(), "type": "", "client_id": False,
                       "token": False, "sa": False, "wraps": []}
            continue
        if current is None or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip().lower()
        value = value.strip()
        # Only these keys are looked at; their values are reduced right away.
        if key == "type":
            current["type"] = value.lower() if _TYPE_RE.match(value) else "unknown"
        elif key == "client_id":
            current["client_id"] = bool(value)
        elif key == "token":
            current["token"] = bool(value)
        elif key in ("service_account_file", "service_account_credentials"):
            current["sa"] = current["sa"] or bool(value)
        elif key == "remote":
            current["wraps"] = [sanitize_spec(value)] if value else []
        elif key == "upstreams":
            current["wraps"] = [sanitize_spec(v) for v in value.split()][:10]
        # every other key (client_secret, pass, password, key, ...) is ignored
    flush()
    return remotes


def read_config(path: Optional[Path]) -> ConfigInfo:
    if path is None:
        return ConfigInfo(path="", state="missing")
    p = Path(path)
    try:
        if not p.is_file():
            return ConfigInfo(path=str(p), state="missing")
        with p.open("rb") as fh:
            data = fh.read(MAX_CONFIG_BYTES)
    except OSError:
        return ConfigInfo(path=str(p), state="unreadable")
    text = data.decode("utf-8", errors="replace")
    if is_encrypted_text(text):
        return ConfigInfo(path=str(p), state="encrypted")
    remotes = parse_config_text(text)
    return ConfigInfo(path=str(p), state="ok" if remotes else "empty", remotes=remotes)
