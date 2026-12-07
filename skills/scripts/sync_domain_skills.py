#!/usr/bin/env python3
"""Install pinned upstream domain guides. Python 3.9+, stdlib, no AdsCrawl calls."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import ssl
import stat
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile

SOURCE_REPO = "https://github.com/browser-use/browser-harness"
SOURCE_PATH = "agent-workspace/domain-skills"
PIN_FILE = Path(__file__).resolve().parents[1] / "references/domain-skills-source.json"
MAX_DOWNLOAD = 32 * 1024 * 1024
MAX_UNPACKED = 256 * 1024 * 1024
MAX_FILE = 16 * 1024 * 1024
MAX_ENTRIES = 10000
MARKER = ".adscrawl-source.json"
LICENSE = "browser-harness-LICENSE"


class SyncError(Exception):
    """A safe, actionable failure without remote URLs or response bodies."""


def commit_sha(value):
    value = str(value).removeprefix("main@")
    if not re.fullmatch(r"[0-9a-fA-F]{40}", value):
        raise SyncError("Use a full 40-character commit SHA, not a branch or tag.")
    return value.lower()


def read_pin(path):
    try:
        pin = json.loads(path.read_text(encoding="utf-8"))
        if pin.get("sourceRepo") != SOURCE_REPO or pin.get("sourcePath") != SOURCE_PATH:
            raise SyncError("The source manifest must describe Browser Harness domain skills.")
        sha = commit_sha(pin.get("sourceRef", ""))
        digest = pin.get("archiveSha256")
        if digest is not None and not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise SyncError("Invalid archive SHA-256 in the source manifest.")
        return sha, digest
    except (OSError, ValueError, TypeError, AttributeError):
        raise SyncError("Cannot read the source manifest. Install the complete skill directory.") from None


def default_workspace():
    return Path(os.environ.get("BH_AGENT_WORKSPACE") or "~/.config/adscrawl-harness/domain-workspace").expanduser()


def validate_destination(path):
    path = Path(path).expanduser()
    if ".." in path.parts:
        raise SyncError("The destination must not contain parent-directory traversal.")
    path = Path(os.path.abspath(path))
    if path.name != "domain-skills":
        raise SyncError("The destination must be a directory named domain-skills inside a workspace.")
    for part in [path, *path.parents]:
        if part.is_symlink():
            raise SyncError("The destination and its parents must not be symbolic links.")
        if part.exists() and not part.is_dir():
            raise SyncError("The destination and its parents must be directories.")
    return path


def validate_download_url(url):
    try:
        u = urllib.parse.urlsplit(url)
        valid = (u.scheme == "https" and u.hostname in {"github.com", "codeload.github.com"}
                 and u.port in (None, 443) and u.username is None and u.password is None)
    except ValueError:
        valid = False
    if not valid:
        raise SyncError("Download refused: expected HTTPS on an allowed GitHub host.")


class GitHubRedirects(urllib.request.HTTPRedirectHandler):
    max_redirections = 5

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_download_url(newurl)  # Check each hop before requesting it.
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download_archive(sha, target):
    url = "https://codeload.github.com/browser-use/browser-harness/zip/" + sha
    validate_download_url(url)
    opener = urllib.request.build_opener(
        GitHubRedirects(), urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    try:
        with opener.open(url, timeout=60) as response, target.open("xb") as output:
            validate_download_url(response.geturl())
            size = response.headers.get("Content-Length")
            if size is not None and (not size.isdigit() or int(size) > MAX_DOWNLOAD):
                raise SyncError("The archive exceeds the download limit or has an invalid length.")
            total = 0
            while True:
                chunk = response.read(64 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_DOWNLOAD:
                    raise SyncError("The archive exceeds the download limit.")
                output.write(chunk)
    except (urllib.error.URLError, OSError, ValueError):
        raise SyncError("Download failed. Check connectivity and the pinned commit, then retry.") from None


def archive_digest(archive):
    if archive.stat().st_size > MAX_DOWNLOAD:
        raise SyncError("The archive exceeds the download limit.")
    digest = hashlib.sha256()
    with archive.open("rb") as stream:
        for chunk in iter(lambda: stream.read(64 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def extract_archive(archive, staging, sha, expected_digest=None):
    digest = archive_digest(archive)
    if expected_digest and digest != expected_digest:
        raise SyncError("Archive checksum mismatch. The previous installation was not replaced.")
    root = "browser-harness-" + sha
    prefix = root + "/" + SOURCE_PATH + "/"
    selected = []
    license_info = None
    seen = set()
    total = 0
    with zipfile.ZipFile(archive) as zf:
        if len(zf.infolist()) > MAX_ENTRIES:
            raise SyncError("Too many archive entries.")
        for info in zf.infolist():
            name = info.orig_filename
            parts = name.rstrip("/").split("/")
            if ("\\" in name or any(ord(c) < 32 for c in name)
                    or any(p in ("", ".", "..") or ":" in p for p in parts)
                    or parts[0] != root):
                raise SyncError("Unsafe archive path or wrong source commit.")
            key = name.rstrip("/").casefold()
            if key in seen:
                raise SyncError("Duplicate archive path.")
            seen.add(key)
            kind = stat.S_IFMT(info.external_attr >> 16)
            # The repository also contains unrelated engine Skill symlinks.
            # They are never installed; reject links in the selected tree/license.
            selected_path = name.startswith(prefix) or name == root + "/LICENSE"
            if selected_path and kind not in (0, stat.S_IFREG, stat.S_IFDIR):
                raise SyncError("Archive links and special files are not allowed.")
            if info.flag_bits & 1:
                raise SyncError("Encrypted archive entries are not supported.")
            total += info.file_size
            if info.file_size > MAX_FILE or total > MAX_UNPACKED:
                raise SyncError("The archive exceeds the extraction limit.")
            if name == root + "/LICENSE" and not info.is_dir():
                license_info = info
            if name.startswith(prefix) and name != prefix:
                relative = PurePosixPath(name[len(prefix):])
                if relative.parts[0].casefold() in {MARKER.casefold(), LICENSE.casefold()}:
                    raise SyncError("Archive conflicts with installation metadata.")
                selected.append((info, relative))
        if license_info is None or not any(i.filename.endswith(".md") for i, _ in selected):
            raise SyncError("The archive must include domain guides and the upstream root LICENSE.")
        staging.mkdir()
        for info, relative in [*selected, (license_info, PurePosixPath(LICENSE))]:
            target = staging.joinpath(*relative.parts)
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as source, target.open("xb") as output:
                written = 0
                while True:
                    chunk = source.read(64 * 1024)
                    if not chunk:
                        break
                    written += len(chunk)
                    if written > MAX_FILE or written > info.file_size:
                        raise SyncError("An archive entry exceeds the extraction limit.")
                    output.write(chunk)
        receipt = {"sourceRepo": SOURCE_REPO, "sourceRef": sha, "sourcePath": SOURCE_PATH,
                   "archiveSha256": digest}
        (staging / MARKER).write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        return {**receipt, "hostDirectories": sum(p.is_dir() for p in staging.iterdir()),
                "markdownFiles": len(list(staging.rglob("*.md")))}


def sync(sha, destination, force=False, archive=None, expected_digest=None):
    destination = validate_destination(destination)
    if destination.exists() and any(destination.iterdir()) and not force:
        raise SyncError("The destination is not empty. Review it before using --force.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    lock = destination.parent / ".domain-skills.sync.lock"
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise SyncError("A sync lock already exists. Check for another running sync before retrying.") from None
    os.close(fd)
    work = None
    preserve_backup = False
    installed = False
    try:
        work = Path(tempfile.mkdtemp(prefix=".domain-skills.sync-", dir=destination.parent))
        if archive is None:
            archive = work / "source.zip"
            download_archive(sha, archive)
        staging = work / "payload"
        result = extract_archive(Path(archive), staging, sha, expected_digest)
        validate_destination(destination)
        if destination.exists() and any(destination.iterdir()) and not force:
            raise SyncError("The destination changed during sync; it was not replaced.")
        backup = work / "previous"
        try:
            if destination.exists():
                destination.rename(backup)
            staging.rename(destination)
            installed = True
        except BaseException:
            if backup.exists():
                try:
                    if destination.exists() or destination.is_symlink():
                        raise OSError("destination is occupied")
                    backup.rename(destination)
                except BaseException:
                    preserve_backup = True
                    raise SyncError("Replacement and rollback failed. Previous files are preserved at: " + str(backup)) from None
            raise SyncError("Replacement failed. The previous installation was restored.") from None
        return {"ok": True, **result, "destination": str(destination)}
    finally:
        try:
            if work is not None:
                if (work / "previous").exists() and not installed:
                    preserve_backup = True
                if not preserve_backup:
                    shutil.rmtree(work)
        finally:
            lock.unlink()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref", help="Reviewed full commit SHA; defaults to the bundled source manifest")
    parser.add_argument("--catalog", type=Path, default=PIN_FILE, help="Pinned source manifest or catalog")
    parser.add_argument("--dest", type=Path, help="Target directory named domain-skills within your workspace")
    parser.add_argument("--force", action="store_true", help="Replace an existing directory after successful validation")
    parser.add_argument("--archive", type=Path, help="Read a local GitHub ZIP instead of downloading it")
    args = parser.parse_args(argv)
    try:
        pinned_sha, expected_digest = read_pin(args.catalog)
        sha = commit_sha(args.ref) if args.ref else pinned_sha
        if sha != pinned_sha:
            expected_digest = None
        result = sync(sha, args.dest or default_workspace() / "domain-skills", args.force,
                      args.archive, expected_digest)
        print(json.dumps(result, ensure_ascii=True))
        return 0
    except SyncError as exc:
        print("error: " + str(exc), file=sys.stderr)
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile):
        print("error: Sync failed; inspect local permissions and the archive before retrying.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
