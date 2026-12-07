"""Offline sync, archive validation, install isolation and failure recovery tests."""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import urllib.request
import warnings
import zipfile

SCRIPT = Path(__file__).parents[1] / "skills/scripts/sync_domain_skills.py"
spec = importlib.util.spec_from_file_location("sync_domain_skills", SCRIPT)
syncer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(syncer)
SHA = "a" * 40
ROOT = "browser-harness-" + SHA
PREFIX = ROOT + "/agent-workspace/domain-skills/"


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        self.dest = self.base / "workspace/domain-skills"
        self.archive = self.base / "source.zip"
        self.make_archive()

    def make_archive(self, extra=(), license=True, guide=True):
        with warnings.catch_warnings(), zipfile.ZipFile(self.archive, "w") as zf:
            warnings.simplefilter("ignore", UserWarning)
            if license:
                zf.writestr(ROOT + "/LICENSE", "MIT Copyright Browser Use")
            zf.writestr(ROOT + "/outside.txt", "must not install")
            if guide:
                zf.writestr(PREFIX + "github/read.md", "# Read GitHub")
                zf.writestr(PREFIX + "docs/", "")
            for name, body in extra:
                zf.writestr(name, body)

    def old_install(self):
        self.dest.mkdir(parents=True)
        (self.dest / "custom.md").write_text("preserve me")

    def assert_old_preserved(self):
        self.assertEqual((self.dest / "custom.md").read_text(), "preserve me")
        self.assertFalse(list(self.dest.parent.glob(".domain-skills.sync*")))

    def install(self, **kwargs):
        return syncer.sync(SHA, self.dest, archive=self.archive, **kwargs)

    def test_install_scoped_files_license_and_receipt(self):
        result = self.install()
        self.assertTrue(result["ok"])
        self.assertEqual(result["hostDirectories"], 2)
        self.assertEqual(result["markdownFiles"], 1)
        self.assertEqual((self.dest / "github/read.md").read_text(), "# Read GitHub")
        self.assertEqual((self.dest / syncer.LICENSE).read_text(), "MIT Copyright Browser Use")
        self.assertEqual(json.loads((self.dest / syncer.MARKER).read_text())["sourceRef"], SHA)
        self.assertFalse((self.dest / "outside.txt").exists())
        self.assertFalse(list(self.dest.parent.glob(".domain-skills.sync*")))

    def test_existing_nonempty_destination_is_refused(self):
        self.old_install()
        with mock.patch.object(syncer, "extract_archive") as extract:
            with self.assertRaises(syncer.SyncError):
                self.install()
            extract.assert_not_called()
        self.assert_old_preserved()

    def test_empty_destination_can_be_installed(self):
        self.dest.mkdir(parents=True)
        self.install()
        self.assertTrue((self.dest / syncer.LICENSE).exists())

    def test_force_replaces_only_after_validation(self):
        self.old_install()
        foreign = self.dest.parent / "domain-skills.staging"
        foreign.mkdir()
        (foreign / "keep").write_text("another task")
        self.install(force=True)
        self.assertFalse((self.dest / "custom.md").exists())
        self.assertEqual((foreign / "keep").read_text(), "another task")

    def test_failed_replace_rolls_back_old_install(self):
        self.old_install()
        rename = Path.rename
        def fail_payload(path, target):
            if path.name == "payload":
                raise OSError("injected rename failure")
            return rename(path, target)
        with mock.patch.object(Path, "rename", fail_payload):
            with self.assertRaisesRegex(syncer.SyncError, "restored"):
                self.install(force=True)
        self.assert_old_preserved()

    def test_failed_rollback_retains_recoverable_backup(self):
        self.old_install()
        rename = Path.rename
        def fail_payload_and_rollback(path, target):
            if path.name in ("payload", "previous"):
                raise OSError("injected failure")
            return rename(path, target)
        with mock.patch.object(Path, "rename", fail_payload_and_rollback):
            with self.assertRaisesRegex(syncer.SyncError, "preserved at"):
                self.install(force=True)
        backups = list(self.dest.parent.glob(".domain-skills.sync-*/previous/custom.md"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_text(), "preserve me")
        self.assertFalse((self.dest.parent / ".domain-skills.sync.lock").exists())

    def test_download_failure_keeps_old_files(self):
        self.old_install()
        with mock.patch.object(syncer, "download_archive", side_effect=syncer.SyncError("offline")):
            with self.assertRaisesRegex(syncer.SyncError, "offline"):
                syncer.sync(SHA, self.dest, force=True)
        self.assert_old_preserved()

    def test_checksum_failure_keeps_old_files(self):
        self.old_install()
        with self.assertRaisesRegex(syncer.SyncError, "checksum"):
            self.install(force=True, expected_digest="0" * 64)
        self.assert_old_preserved()

    def test_archive_traversal_absolute_and_ambiguous_names_rejected(self):
        self.old_install()
        for name in [PREFIX + "../../escape", "/tmp/escape", PREFIX + "a\\b", PREFIX + "./a",
                     PREFIX + "a//b", PREFIX + "C:/escape", PREFIX + ".adscrawl-source.json",
                     PREFIX + "browser-harness-LICENSE", PREFIX + "a\nb"]:
            with self.subTest(name=name):
                self.make_archive(extra=[(name, "bad")])
                with self.assertRaises(syncer.SyncError):
                    self.install(force=True)
                self.assert_old_preserved()

    def test_archive_symlink_rejected(self):
        entry = zipfile.ZipInfo(PREFIX + "link")
        entry.create_system = 3
        entry.external_attr = (stat.S_IFLNK | 0o777) << 16
        self.make_archive(extra=[(entry, "/outside")])
        with self.assertRaisesRegex(syncer.SyncError, "links"):
            self.install()

    def test_unrelated_upstream_symlinks_are_never_installed(self):
        entry = zipfile.ZipInfo(ROOT + "/src/browser_harness/SKILL.md")
        entry.create_system = 3
        entry.external_attr = (stat.S_IFLNK | 0o777) << 16
        self.make_archive(extra=[(entry, "../../SKILL.md")])
        self.install()
        self.assertFalse((self.dest / "src").exists())

    def test_interrupt_during_replacement_restores_old_install(self):
        self.old_install()
        rename = Path.rename
        def interrupt_payload(path, target):
            if path.name == "payload":
                raise KeyboardInterrupt()
            return rename(path, target)
        with mock.patch.object(Path, "rename", interrupt_payload):
            with self.assertRaisesRegex(syncer.SyncError, "restored"):
                self.install(force=True)
        self.assert_old_preserved()

    def test_duplicate_casefold_path_rejected(self):
        for name in [PREFIX + "github/read.md", PREFIX + "GITHUB/READ.MD"]:
            self.make_archive(extra=[(name, "collision")])
            with self.assertRaisesRegex(syncer.SyncError, "Duplicate"):
                self.install()

    def test_wrong_commit_root_rejected(self):
        self.make_archive(extra=[("browser-harness-" + "b" * 40 + "/file", "wrong")])
        with self.assertRaisesRegex(syncer.SyncError, "commit"):
            self.install()

    def test_missing_license_or_guides_rejected(self):
        for args in [{"license": False}, {"guide": False}]:
            self.make_archive(**args)
            with self.assertRaisesRegex(syncer.SyncError, "LICENSE"):
                self.install()

    def test_invalid_zip_keeps_old_files(self):
        self.old_install()
        self.archive.write_bytes(b"invalid zip")
        with self.assertRaises(zipfile.BadZipFile):
            self.install(force=True)
        self.assert_old_preserved()

    def test_archive_limits_keep_old_files(self):
        self.old_install()
        for constant in ["MAX_DOWNLOAD", "MAX_ENTRIES", "MAX_FILE", "MAX_UNPACKED"]:
            with self.subTest(constant=constant), mock.patch.object(syncer, constant, 1):
                with self.assertRaises(syncer.SyncError):
                    self.install(force=True)
                self.assert_old_preserved()

    def test_destination_symlinks_and_unsafe_paths_rejected(self):
        actual = self.base / "actual"
        actual.mkdir()
        link = self.base / "link"
        link.symlink_to(actual, target_is_directory=True)
        self.dest.parent.mkdir()
        self.dest.symlink_to(actual, target_is_directory=True)
        for target in [self.dest, link / "domain-skills", Path("/"), self.base,
                       self.base / ".." / "domain-skills"]:
            with self.subTest(target=target), self.assertRaises(syncer.SyncError):
                syncer.validate_destination(target)

    def test_file_destination_is_rejected(self):
        self.dest.parent.mkdir()
        self.dest.write_text("not a directory")
        with self.assertRaises(syncer.SyncError):
            self.install(force=True)
        self.assertEqual(self.dest.read_text(), "not a directory")

    def test_other_sync_lock_is_not_removed(self):
        self.dest.parent.mkdir()
        lock = self.dest.parent / ".domain-skills.sync.lock"
        lock.write_text("other sync")
        with self.assertRaisesRegex(syncer.SyncError, "lock"):
            self.install()
        self.assertEqual(lock.read_text(), "other sync")

    def test_full_commit_required(self):
        for value in ["main", "v1", "a" * 7, "g" * 40, "a" * 41, "../main"]:
            with self.subTest(value=value), self.assertRaises(syncer.SyncError):
                syncer.commit_sha(value)
        self.assertEqual(syncer.commit_sha("main@" + SHA.upper()), SHA)

    def test_redirect_allowlist_checks_host_before_request(self):
        handler = syncer.GitHubRedirects()
        request = urllib.request.Request("https://github.com/browser-use/browser-harness/archive/" + SHA + ".zip")
        for url in ["http://github.com/file", "https://github.com.evil.test/file",
                    "https://evil.test/github.com/file", "https://evil.test/?host=github.com",
                    "https://user:secret@github.com/file", "https://github.com:444/file"]:
            with self.subTest(url=url), self.assertRaises(syncer.SyncError):
                handler.redirect_request(request, None, 302, "Found", {}, url)
        allowed = "https://codeload.github.com/browser-use/browser-harness/zip/" + SHA
        self.assertEqual(handler.redirect_request(request, None, 302, "Found", {}, allowed).full_url, allowed)

    def test_download_enforces_stream_limit_without_content_length(self):
        response = mock.MagicMock()
        response.__enter__.return_value = response
        response.headers = {}
        response.geturl.return_value = "https://codeload.github.com/archive"
        response.read.side_effect = [b"123", b"456", b""]
        opener = mock.Mock()
        opener.open.return_value = response
        with mock.patch.object(syncer.urllib.request, "build_opener", return_value=opener), mock.patch.object(syncer, "MAX_DOWNLOAD", 5):
            with self.assertRaisesRegex(syncer.SyncError, "limit"):
                syncer.download_archive(SHA, self.base / "download.zip")

    def test_copied_skill_uses_bundled_manifest_without_repo_catalog(self):
        installed = self.base / "installed-skill"
        shutil.copytree(SCRIPT.parents[1], installed)
        pin = {"sourceRepo": syncer.SOURCE_REPO, "sourcePath": syncer.SOURCE_PATH,
               "sourceRef": "main@" + SHA, "archiveSha256": hashlib.sha256(self.archive.read_bytes()).hexdigest()}
        (installed / "references/domain-skills-source.json").write_text(json.dumps(pin))
        process = subprocess.run([sys.executable, str(installed / "scripts/sync_domain_skills.py"),
                                  "--archive", str(self.archive), "--dest", str(self.dest)],
                                 cwd=self.base, text=True, capture_output=True)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertEqual(json.loads(process.stdout)["sourceRef"], SHA)

    def test_defaults_respect_workspace_env(self):
        with mock.patch.dict(os.environ, {"BH_AGENT_WORKSPACE": str(self.base)}, clear=True):
            self.assertEqual(syncer.default_workspace(), self.base)
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertTrue(str(syncer.default_workspace()).endswith(".config/adscrawl-harness/domain-workspace"))

    def test_missing_manifest_does_not_download(self):
        with mock.patch.object(syncer, "download_archive") as download, contextlib.redirect_stderr(io.StringIO()):
            code = syncer.main(["--catalog", str(self.base / "missing.json"), "--dest", str(self.dest)])
        self.assertEqual(code, 1)
        download.assert_not_called()


if __name__ == "__main__":
    unittest.main()
