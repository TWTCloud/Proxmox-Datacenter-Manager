"""Offline behavior checks for signed captures and the Dockerfile guard."""
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
import gzip
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("pdm_plan", ROOT / "scripts/pdm-apt-plan.py")
plan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plan)

FIXED = "1:1.2.1-3"
ARTIFACT = "sha256:" + "a" * 64
DATA = b"synthetic .deb bytes"
DATE = datetime(2026, 12, 4, tzinfo=timezone.utc)


class Promotion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.work = Path(cls.temp.name)
        cls.gpg_home = cls.work / "gnupg"
        cls.gpg_home.mkdir(mode=0o700)
        cls.gpg = ["gpg", "--homedir", str(cls.gpg_home), "--batch", "--pinentry-mode", "loopback",
                   "--passphrase", ""]
        cls.run_gpg("--quick-generate-key", "Local Synthetic APT <fixture@example.invalid>",
                    "ed25519", "sign", "0")
        cls.addClassCleanup(subprocess.run, ["gpgconf", "--homedir", str(cls.gpg_home), "--kill", "gpg-agent"],
                            capture_output=True)
        cls.keyring = cls.work / "key.gpg"
        cls.keyring.write_bytes(cls.run_gpg("--export").stdout)

    @classmethod
    def run_gpg(cls, *args):
        return subprocess.run(cls.gpg + list(args), check=True, capture_output=True)

    def setUp(self):
        self.counter = 0
        self.snapshot = self.read(self.capture([FIXED, "1.2.1-9", "1.1.9"]))
        self.detection = plan.detect(self.snapshot)
        self.exact = plan.exact_tag(FIXED)
        self.tags = {r: {self.exact: None, "1.2": None, "latest": None} for r in plan.REGISTRIES}

    def capture(self, versions, *, days=0, changed=False):
        self.counter += 1
        directory = Path(tempfile.mkdtemp(dir=self.work))
        stanzas = []
        for version in versions:
            digest = plan.sha(b"changed") if changed and version == FIXED else plan.sha(DATA)
            stanzas.append(f"Package: {plan.PACKAGE}\nVersion: {version}\nArchitecture: amd64\n"
                           f"Filename: pool/{version}.deb\nSHA256: {digest}\n")
        plain = "\n".join(stanzas).encode()
        archive = gzip.compress(plain, mtime=0)
        (directory / "Packages.gz").write_bytes(archive)
        prefix = "pdm-no-subscription/binary-amd64/Packages"
        release = directory / "Release"
        release.write_text("Origin: Proxmox\nCodename: trixie\nArchitectures: amd64\n"
                           "Components: pdm-no-subscription\n"
                           f"Date: {format_datetime(DATE + timedelta(days=days))}\nSHA256:\n"
                           f" {plan.sha(plain)} {len(plain)} {prefix}\n"
                           f" {plan.sha(archive)} {len(archive)} {prefix}.gz\n")
        self.run_gpg("--armor", "--output", str(directory / "InRelease"), "--clear-sign", str(release))
        return directory

    def read(self, directory):
        return plan.checked_snapshot(directory, self.keyring, key_sha=plan.sha(self.keyring.read_bytes()))

    def decision(self, promotion, **kwargs):
        return plan.decide(self.detection, FIXED, promotion, self.tags, ARTIFACT, **kwargs)

    def test_identical_and_exact_debian_version(self):
        self.assertEqual(self.detection["build_args"]["PDM_VERSION"], FIXED)
        self.assertNotEqual(self.exact, plan.exact_tag("1.2.1-3"))
        self.assertEqual(bytes.fromhex(self.exact.removeprefix("deb-")).decode(), FIXED)
        same = self.decision(self.snapshot)
        self.assertFalse(same["promotion_snapshot_changed"])
        self.assertEqual(set(same["tags"].values()), {"eligible"})

    def test_newer_patch_holds_both_aliases(self):
        newer = self.read(self.capture([FIXED, "1:1.2.1-4"], days=1))
        result = self.decision(newer)
        self.assertTrue(result["promotion_snapshot_changed"])
        self.assertEqual(result["tags"], {self.exact: "eligible", "1.2": "newer_version:1:1.2.1-4",
                                          "latest": "newer_version:1:1.2.1-4"})

    def test_newer_other_series_holds_latest_only(self):
        newer = self.read(self.capture([FIXED, "1:1.3.0-1"], days=1))
        result = self.decision(newer)["tags"]
        self.assertEqual(result["1.2"], "eligible")
        self.assertEqual(result["latest"], "newer_version:1:1.3.0-1")

    def test_unavailable_holds_aliases(self):
        result = self.decision(None)["tags"]
        self.assertEqual(result["latest"], "promotion_snapshot_unavailable")
        self.assertEqual(result["1.2"], "promotion_snapshot_unavailable")
        self.assertEqual(result[self.exact], "eligible")

    def test_invalid_key_signature_and_archive(self):
        directory = self.capture([FIXED])
        with self.assertRaisesRegex(plan.InvalidSnapshot, "keyring_digest_mismatch"):
            plan.checked_snapshot(directory, self.keyring)
        file = directory / "InRelease"
        valid = file.read_bytes()
        file.write_bytes(valid.replace(b"Origin: Proxmox", b"Origin: Fake"))
        with self.assertRaisesRegex(plan.InvalidSnapshot, "signature_invalid"):
            self.read(directory)
        file.write_bytes(valid)
        with (directory / "Packages.gz").open("ab") as archive:
            archive.write(b"tail")
        with self.assertRaisesRegex(plan.InvalidSnapshot, "index_digest_mismatch"):
            self.read(directory)
        result = self.decision(None, promotion_error="promotion_indeterminate:index_digest_mismatch")
        self.assertEqual(result["tags"]["latest"], "promotion_indeterminate:index_digest_mismatch")

    def test_disappeared_or_changed_exact_package(self):
        for changed, reason in ((False, "requested_version_disappeared"), (True, "requested_package_changed")):
            versions = [FIXED] if changed else ["1:1.2.1-4"]
            current = self.read(self.capture(versions, days=1, changed=changed))
            self.assertEqual(set(self.decision(current)["tags"].values()), {reason})
        with self.assertRaisesRegex(plan.InvalidSnapshot, "requested_version_missing"):
            plan.detect(self.snapshot, "1:1.2.1-4")

    def test_same_version_different_epoch_or_revision_is_refused_before_tags(self):
        for version in ("1.2.1-3", "1:1.2.1-4"):
            with self.assertRaisesRegex(plan.InvalidSnapshot, "installed_version_mismatch"):
                plan.decide(self.detection, version, self.snapshot, self.tags, ARTIFACT)

    def test_exact_tag_collision_and_newer_registry_alias(self):
        self.tags["dockerhub"][self.exact] = {"digest": "sha256:" + "b" * 64, "version": FIXED}
        self.assertEqual(set(self.decision(self.snapshot)["tags"].values()), {"exact_tag_collision:dockerhub"})
        self.tags["dockerhub"][self.exact] = {"digest": ARTIFACT, "version": FIXED}
        self.tags["dockerhub"]["latest"] = {"digest": "sha256:" + "b" * 64, "version": "1:1.2.1-4"}
        self.assertEqual(self.decision(self.snapshot)["tags"]["latest"], "registry_alias_newer:dockerhub")
        del self.tags["ghcr-twtcloud"]["1.2"]
        self.assertEqual(self.decision(self.snapshot)["tags"]["1.2"], "registry_state_unknown:ghcr-twtcloud")

    def test_snapshot_rollback_and_conflicting_date(self):
        older = self.read(self.capture([FIXED], days=-1))
        same_date = self.read(self.capture([FIXED, "1:1.2.1-4"]))
        self.assertEqual(self.decision(older)["tags"]["latest"], "promotion_snapshot_older")
        self.assertEqual(self.decision(same_date)["tags"]["latest"], "conflicting_snapshot_date")


class BuildGate(unittest.TestCase):
    def run_build(self, *, changed=False, missing=False, bad_archive=False, installed=FIXED):
        src = (ROOT / "Dockerfile").read_text()
        start = src.index("RUN apt-get update &&", src.index("# 4. Installe"))
        end = src.index("    # Supprime wget", start)
        script = src[start:end].removeprefix("RUN ").rstrip()
        assert script.endswith("fi && " + chr(92))
        script = script[:-4] + "\n"
        with tempfile.TemporaryDirectory() as work:
            scratch = Path(work)
            inrelease = scratch / "InRelease"
            inrelease.write_bytes(b"changed" if changed else b"fixture signed bytes")
            script = script.replace("/var/lib/apt/lists/download.proxmox.com_debian_pdm_dists_trixie_InRelease",
                                    str(inrelease))
            script = script.replace("/etc/dpkg/dpkg.cfg.d/pdm-docs", str(scratch / "pdm-docs"))
            commands = {
                "apt-cache": f'printf "core | %s | origin\\n" "{FIXED}"',
                "dpkg": f'if [ "$1" = --print-architecture ]; then echo amd64; else exec "{shutil.which("dpkg")}" "$@"; fi',
                "dpkg-query": 'printf "%s" "$ACTUAL_INSTALLED"',
                "apt-get": f'''case "$1" in
                    update) exit 0 ;;
                    download)
                        [ "$2" = "proxmox-datacenter-manager={FIXED}" ] || exit 98
                        touch "$TRACE_DOWNLOAD"
                        [ "$DOWNLOAD_MISSING" = 0 ] || exit 42
                        printf %s "$DEB_FIXTURE" > core.deb ;;
                    install)
                        for arg in "$@"; do case "$arg" in /*/core.deb)
                            [ -f "$arg" ] && touch "$TRACE_INSTALL" && exit 0 ;; esac; done
                        exit 99 ;;
                    *) exit 98 ;;
                esac''',
            }
            for name, body in commands.items():
                file = scratch / name
                file.write_text("#!/bin/sh\nset -eu\n" + body + "\n")
                file.chmod(0o700)
            env = {"PATH": f"{work}:{os.environ['PATH']}", "TMPDIR": work,
                   "PDM_VERSION": FIXED, "PDM_APT_INRELEASE_SHA256": plan.sha(b"fixture signed bytes"),
                   "PDM_APT_PACKAGE_SHA256": plan.sha(DATA), "ACTUAL_INSTALLED": installed,
                   "DOWNLOAD_MISSING": str(int(missing)), "DEB_FIXTURE": "bad" if bad_archive else DATA.decode(),
                   "TRACE_DOWNLOAD": str(scratch/"download"), "TRACE_INSTALL": str(scratch/"install")}
            result = subprocess.run(["/bin/sh", "-ec", script], env=env, cwd=work, capture_output=True)
            return result.returncode, (scratch/"download").exists(), (scratch/"install").exists()

    def test_actual_dockerfile_shell_installs_exact_archive_only(self):
        self.assertEqual(self.run_build(), (0, True, True))

    def test_actual_dockerfile_shell_refuses_changed_index_missing_or_wrong_deb(self):
        self.assertEqual(self.run_build(changed=True), (1, False, False))
        self.assertEqual(self.run_build(missing=True), (1, True, False))
        self.assertEqual(self.run_build(bad_archive=True), (1, True, False))

    def test_actual_dockerfile_shell_refuses_installed_version_mismatch(self):
        self.assertEqual(self.run_build(installed="1.2.1-3"), (1, True, True))


if __name__ == "__main__":
    unittest.main(verbosity=2)
