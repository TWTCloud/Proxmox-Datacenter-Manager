#!/usr/bin/env python3
"""Verify local APT captures and print a PDM build or tag plan. No registry writes."""
import argparse
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from functools import cmp_to_key
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

PACKAGE = "proxmox-datacenter-manager"
ARCH = "amd64"
KEY_SHA = "136673be77aba35dcce385b28737689ad64fd785a797e57897589aed08db6e45"
SOURCE = Path(__file__).with_name("pdm.sources")
REGISTRIES = ("ghcr-personnel", "ghcr-twtcloud", "dockerhub")
SHA = re.compile(r"[a-f0-9]{64}")
DIGEST = re.compile(r"sha256:[a-f0-9]{64}")
VERSION = re.compile(r"[0-9][A-Za-z0-9.+:~\-]*")
SERIES = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:[+~].*)?")


class InvalidSnapshot(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise InvalidSnapshot(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def source_identity():
    source = dict(line.split(": ", 1) for line in SOURCE.read_text().splitlines())
    return {"uri": source["URIs"], "suite": source["Suites"],
            "component": source["Components"], "architecture": ARCH,
            "signed_by": source["Signed-By"]}


def full_version(value):
    return bool(isinstance(value, str) and VERSION.fullmatch(value) and subprocess.run(
        ["dpkg", "--validate-version", value], capture_output=True
    ).returncode == 0)


def compare(left, right):
    for operator, result in (("lt", -1), ("gt", 1)):
        proc = subprocess.run(["dpkg", "--compare-versions", left, operator, right])
        if proc.returncode == 0:
            return result
        if proc.returncode != 1:
            raise InvalidSnapshot("dpkg_version_comparison_failed")
    return 0


def checked_release(path, keyring, expected_key_sha):
    trusted = keyring.read_bytes()
    require(sha(trusted) == expected_key_sha, "keyring_digest_mismatch")
    # Verify and parse exactly the same bytes, even if the caller replaces its capture.
    raw = path.read_bytes()
    with tempfile.TemporaryDirectory() as work:
        copy = Path(work) / "InRelease"
        copy.write_bytes(raw)
        key_copy = Path(work) / "trust.gpg"
        key_copy.write_bytes(trusted)
        proc = subprocess.run(["gpgv", "--homedir", work, "--keyring", str(key_copy),
                               "--status-fd", "1", str(copy)], capture_output=True)
    require(proc.returncode == 0, "signature_invalid")
    signatures = re.findall(rb"^\[GNUPG:\] VALIDSIG ([A-Fa-f0-9]+) ", proc.stdout, re.M)
    require(bool(signatures), "signature_missing")
    lines = raw.splitlines()
    require(bool(lines) and lines[0] == b"-----BEGIN PGP SIGNED MESSAGE-----", "invalid_inrelease")
    try:
        begin = lines.index(b"") + 1
        end = lines.index(b"-----BEGIN PGP SIGNATURE-----", begin)
        payload = b"\n".join(line.removeprefix(b"- ") for line in lines[begin:end])
    except ValueError as error:
        raise InvalidSnapshot("invalid_inrelease") from error
    return raw, payload.decode("utf-8"), signatures[0].decode("ascii")


def checked_snapshot(directory, keyring, *, key_sha=KEY_SHA):
    root = source_identity()
    raw, release, signer = checked_release(directory / "InRelease", keyring, key_sha)
    headers = dict(line.split(": ", 1) for line in release.splitlines()
                   if line and not line.startswith(" ") and ": " in line)
    require(headers.get("Origin") == "Proxmox" and headers.get("Codename") == root["suite"]
            and ARCH in headers.get("Architectures", "").split()
            and root["component"] in headers.get("Components", "").split(), "wrong_apt_root")
    require("Date" in headers, "missing_release_date")
    require(parsedate_to_datetime(headers["Date"]).tzinfo is not None, "release_date_without_timezone")
    if headers.get("Valid-Until"):
        require(datetime.now(timezone.utc) <= parsedate_to_datetime(headers["Valid-Until"]),
                "release_expired")
    base = f'{root["component"]}/binary-{ARCH}/Packages'
    section = re.search(r"^SHA256:\n((?: +[^\n]+\n?)+)", release, re.M)
    require(section is not None, "release_has_no_sha256")
    entries = {}
    for line in section.group(1).splitlines():
        digest, size, path = line.split()
        require(path not in entries and bool(SHA.fullmatch(digest)), "bad_index_digest_entry")
        entries[path] = (digest, int(size))
    compressed = (directory / "Packages.gz").read_bytes()
    require(entries.get(base + ".gz") == (sha(compressed), len(compressed)), "index_digest_mismatch")
    plain = gzip.decompress(compressed)
    require(entries.get(base) == (sha(plain), len(plain)), "decompressed_index_digest_mismatch")
    packages = {}
    for stanza in plain.decode("utf-8").split("\n\n"):
        fields = dict(line.split(": ", 1) for line in stanza.splitlines()
                      if line and not line.startswith((" ", "\t")) and ": " in line)
        if fields.get("Package") != PACKAGE or fields.get("Architecture") != ARCH:
            continue
        version = fields.get("Version")
        digest = fields.get("SHA256", "")
        filename = fields.get("Filename", "")
        require(full_version(version) and bool(SHA.fullmatch(digest))
                and filename and not filename.startswith("/") and ".." not in Path(filename).parts,
                "invalid_package_record")
        item = {"version": version, "filename": filename, "sha256": digest}
        require(packages.get(version, item) == item, "conflicting_package_records")
        packages[version] = item
    require(bool(packages), "no_core_packages")
    return {"root": root, "release_date": headers["Date"], "signer": signer,
            "inrelease_sha256": sha(raw), "packages_gz_sha256": sha(compressed),
            "packages_sha256": sha(plain), "packages": packages}


def highest(versions):
    values = sorted(versions, key=cmp_to_key(compare))
    if len(values) > 1:
        require(compare(values[-1], values[-2]) != 0, "ambiguous_debian_order")
    return values[-1] if values else None


def detect(snapshot, requested=None):
    version = highest(snapshot["packages"]) if requested is None else requested
    require(version in snapshot["packages"], "requested_version_missing")
    package = snapshot["packages"][version]
    return {"snapshot": {k: v for k, v in snapshot.items() if k != "packages"}, "package": package,
            "build_args": {"PDM_VERSION": version,
                           "PDM_APT_INRELEASE_SHA256": snapshot["inrelease_sha256"],
                           "PDM_APT_PACKAGE_SHA256": package["sha256"]}}


def upstream_series(version):
    upstream = version.split(":", 1)[-1].rsplit("-", 1)[0]
    match = SERIES.fullmatch(upstream)
    if not match or "~" in upstream:
        return None
    return ".".join(match.group(1, 2))


def exact_tag(version):
    if re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        return version
    tag = "deb-" + version.encode("ascii").hex()
    require(len(tag) <= 128, "exact_tag_too_long")
    return tag


def registry_reason(inventory, tag, digest, version, *, movable):
    for name in REGISTRIES:
        state = inventory.get(name)
        if not isinstance(state, dict) or tag not in state:
            return f"registry_state_unknown:{name}"
        prior = state[tag]
        if prior is None:
            continue
        prior_digest = prior.get("digest") if isinstance(prior, dict) else None
        if not isinstance(prior_digest, str) or not DIGEST.fullmatch(prior_digest):
            return f"registry_state_invalid:{name}"
        if prior["digest"] != digest and not movable:
            return f"exact_tag_collision:{name}"
        if not full_version(prior.get("version")):
            return f"registry_version_unknown:{name}"
        if prior["digest"] == digest and prior["version"] != version:
            return f"digest_version_mismatch:{name}"
        if movable and compare(prior["version"], version) > 0:
            return f"registry_alias_newer:{name}"
    return None


def decide(plan, installed, promotion, inventory, digest, *, promotion_error=None):
    version = plan["package"]["version"]
    require(installed == version, "installed_version_mismatch")
    require(bool(DIGEST.fullmatch(digest)), "invalid_candidate_digest")
    require(isinstance(inventory, dict), "invalid_registry_inventory")
    exact = exact_tag(version)
    minor = upstream_series(version)
    tags = {}
    changed = None
    exact_reason = None
    if promotion:
        require(promotion["root"] == plan["snapshot"]["root"], "different_promotion_root")
        changed = promotion["inrelease_sha256"] != plan["snapshot"]["inrelease_sha256"]
        previous_date = parsedate_to_datetime(plan["snapshot"]["release_date"])
        promotion_date = parsedate_to_datetime(promotion["release_date"])
        if promotion_date < previous_date:
            promotion_error = "promotion_snapshot_older"
        elif (promotion_date == previous_date
              and promotion["packages_sha256"] != plan["snapshot"]["packages_sha256"]):
            promotion_error = "conflicting_snapshot_date"
        elif version not in promotion["packages"]:
            exact_reason = "requested_version_disappeared"
        elif promotion["packages"][version] != plan["package"]:
            exact_reason = "requested_package_changed"
    exact_reason = exact_reason or registry_reason(inventory, exact, digest, version, movable=False)
    tags[exact] = exact_reason or "eligible"
    for alias in (minor, "latest"):
        if alias is None:
            continue
        reason = exact_reason or promotion_error
        if minor is None:
            reason = reason or "upstream_series_unsupported"
        if promotion is None:
            reason = reason or "promotion_snapshot_unavailable"
        if reason is None:
            try:
                leader = highest(v for v in promotion["packages"]
                                 if alias == "latest" or upstream_series(v) == minor)
            except InvalidSnapshot as error:
                reason = str(error)
            else:
                if leader != version:
                    reason = f"newer_version:{leader}"
        tags[alias] = reason or registry_reason(inventory, alias, digest, version, movable=True) or "eligible"
    return {"mode": "dry-run", "version": version, "candidate_digest": digest,
            "promotion_snapshot_changed": changed, "tags": tags}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keyring", required=True, type=Path)
    parser.add_argument("detection", type=Path)
    sub = parser.add_subparsers(dest="command", required=True)
    planning = sub.add_parser("detect")
    planning.add_argument("--version")
    promotion = sub.add_parser("promote")
    promotion.add_argument("--plan", type=Path, required=True)
    promotion.add_argument("--installed", required=True)
    promotion.add_argument("--digest", required=True)
    promotion.add_argument("--inventory", type=Path, required=True)
    promotion.add_argument("--snapshot", type=Path)
    args = parser.parse_args()
    try:
        initial = checked_snapshot(args.detection, args.keyring)
        if args.command == "detect":
            result = detect(initial, args.version)
        else:
            plan = json.loads(args.plan.read_text())
            require(plan == detect(initial, plan["package"]["version"]), "invalid_build_plan")
            verified = None
            reason = None
            if args.snapshot:
                try:
                    verified = checked_snapshot(args.snapshot, args.keyring)
                except (ValueError, OSError) as error:
                    reason = f"promotion_indeterminate:{error}" if isinstance(error, InvalidSnapshot) else "promotion_indeterminate:unavailable_or_invalid_snapshot"
            result = decide(plan, args.installed, verified, json.loads(args.inventory.read_text()),
                            args.digest, promotion_error=reason)
    except (ValueError, OSError, KeyError) as error:
        parser.exit(1, f"plan held: {error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
