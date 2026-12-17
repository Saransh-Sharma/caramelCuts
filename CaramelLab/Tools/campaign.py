#!/usr/bin/env python3
"""Run Caramel Lab on the paired iPhone 15 Plus and/or 11-inch M1 iPad Pro."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
import sys
import tempfile
from types import SimpleNamespace

import device

LAB = Path(__file__).resolve().parents[1]
ROOT = LAB.parent
TARGETS = {"iphone": ("iPhone15,5", "iPhone"), "ipad": ("iPad13,4", "iPad")}
SUITES = ("quick", "cold", "full", "soak", "profile", "playback", "playback-check", "campaign")


class NotReady(Exception):
    pass


def control(*args):
    # devicectl writes environment information into JSON. Keep it private and
    # short-lived, and never copy it into the exported measurement folders.
    with tempfile.TemporaryDirectory(prefix=".discovery-", dir=LAB / "Tools") as folder:
        path = Path(folder) / "state.json"
        result = subprocess.run(["xcrun", "devicectl", *args, "--timeout", "12",
                                 "--quiet", "--json-output", str(path)],
                                cwd=LAB, capture_output=True, timeout=20)
        if result.returncode or not path.is_file():
            raise NotReady("Xcode could not verify device state. Connect, unlock and trust the device, then retry.")
        data = json.loads(path.read_text())
        if data.get("info", {}).get("outcome") != "success" or not isinstance(data.get("result"), dict):
            raise NotReady("Device status is unknown. Check the connection in Xcode.")
        return data["result"]


def paired(entries, key):
    product = TARGETS[key][0]
    matches = []
    for item in entries:
        hardware = item.get("hardwareProperties", {})
        state = item.get("connectionProperties", {})
        if (hardware.get("productType") == product and hardware.get("reality") == "physical"
                and hardware.get("platform") == "iOS" and state.get("pairingState") == "paired"):
            matches.append(item)
    if len(matches) > 1:
        raise NotReady(f"Multiple paired {product} devices. Use Tools/device.py with your chosen identifier.")
    if not matches or not matches[0].get("identifier"):
        raise NotReady("No matching paired physical device.")
    item = matches[0]
    if item["connectionProperties"].get("tunnelState") in (None, "unavailable"):
        raise NotReady("Offline. Connect and unlock it, then run again.")
    if item.get("deviceProperties", {}).get("developerModeStatus") != "enabled":
        raise NotReady("Developer Mode is unavailable. Check the device in Xcode.")
    return item


def verify(key, expected=None, entries=None):
    if entries is None:
        entries = control("list", "devices").get("devices", [])
    item = paired(entries, key)
    identifier = item["identifier"]
    if expected is not None and expected != identifier:
        raise NotReady("The paired device changed during this run. No further jobs will be launched.")
    state = control("device", "info", "lockState", "--device", identifier)
    returned = state.get("deviceIdentifier")
    if returned and returned not in (identifier, item["hardwareProperties"].get("udid")):
        raise NotReady("The lock-state response came from a different device.")
    # Both properties are necessary. A once-unlocked device can be locked now.
    if (state.get("unlockedSinceBoot", state.get("hasBeenUnlockedSinceBoot")) is not True
            or state.get("passcodeRequired", state.get("isPasscodeRequired")) is not False
            or state.get("isLocked", False) is not False):
        raise NotReady("Locked or lock state uncertain. Unlock the device and retry.")
    return identifier


def signing_teams():
    identities = subprocess.check_output(["security", "find-identity", "-v", "-p", "codesigning"],
                                         cwd=LAB, text=True)
    valid = {item.upper() for item in re.findall(
        r'\b([A-F0-9]{40})\s+"Apple Development:', identities, flags=re.I)}
    if not valid:
        return set()
    certs = subprocess.check_output(["security", "find-certificate", "-a", "-c", "Apple Development", "-p"],
                                   cwd=LAB, text=True)
    teams = set()
    for pem in re.findall(r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", certs, re.S):
        # find-identity reports SHA-1 thumbprints. The OU carries the team ID,
        # whereas the parenthesized value in a certificate's display name may not.
        digest = hashlib.sha1(ssl.PEM_cert_to_DER_cert(pem)).hexdigest().upper()
        if digest not in valid:
            continue
        subject = subprocess.check_output(["openssl", "x509", "-noout", "-subject", "-nameopt", "RFC2253"],
                                          cwd=LAB, text=True, input=pem)
        match = re.search(r"(?:^|,)OU=([A-Z0-9]{10})(?:,|$)", subject.strip())
        if match:
            teams.add(match.group(1))
    return teams


def team_id(override):
    if override:
        if not re.fullmatch(r"[A-Z0-9]{10}", override):
            raise NotReady("TEAM_ID must be a ten-character Apple development team ID.")
        return override
    teams = signing_teams()
    if len(teams) != 1:
        raise NotReady("No unique Apple Development team. Set TEAM_ID or use --no-install with the installed app.")
    return next(iter(teams))


def packages(names, use_all):
    records = json.loads((ROOT / "Reports/models.json").read_text())
    # The refinement stays outside the frozen 19-package evaluation.
    extra = ROOT / "Models/Experimental/Balanced-4DPlus"
    if names and "Balanced-4DPlus" in names and (extra / "manifest.json").is_file():
        idx = json.loads((ROOT / "Reports/refinement.json").read_text())
        records.append(dict(id=extra.name, path=str(extra.relative_to(ROOT)), sha256=idx["manifest_sha256"]))
    by_name = {entry["id"]: entry for entry in records}
    if len(by_name) != len(records):
        raise NotReady("Duplicate package ID in Reports/models.json.")
    chosen = list(by_name) if use_all else list(dict.fromkeys(names or ["Balanced-5"]))
    result = []
    for name in chosen:
        if name not in by_name or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_\-]{0,60}", name):
            raise NotReady(f"Unknown model {name}. Available models: {', '.join(by_name)}.")
        package = by_name[name]
        folder = (ROOT / package["path"]).resolve()
        if not folder.is_relative_to((ROOT / "Models").resolve()) or folder.name != name:
            raise NotReady(f"Unexpected package path for {name}.")
        manifest = (folder / "manifest.json").read_bytes()
        if hashlib.sha256(manifest).hexdigest() != package["sha256"] or json.loads(manifest)["id"] != name:
            raise NotReady(f"The {name} manifest differs from the model index.")
        result.append(folder)
    return result


def run(args):
    selected = packages(args.model, args.all_models)
    if args.suite == "playback-check":
        runs = [("quick", None)] + [("playback", name) for name in
                                    ("coffee", "narration-female", "narration-male", "long")]
    elif args.suite == "campaign":
        runs = [("full", None), ("soak", None)]
    else:
        runs = [(args.suite, getattr(args,"script","coffee") if args.suite == "playback" else None)]
    keys = list(TARGETS) if args.target in ("auto", "both") else [args.target]
    if not re.fullmatch(r"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+){2,}", args.bundle):
        raise NotReady("Use a valid reverse-domain Caramel Lab bundle identifier.")
    print("Dry run. No builds, installs, transfers or tests." if args.dry_run else "Caramel Lab device benchmarks")
    print("Models:", ", ".join(p.name for p in selected))
    print("Suites:", " + ".join(suite + ("/" + script if script else "") for suite,script in runs))
    schedule = getattr(args, "schedule", "reference")
    installed = getattr(args, "installed_models", False)
    print("Flow schedule:", schedule)
    if installed: print("Using installed models. No transfer.")
    entries = control("list", "devices").get("devices", [])
    targets = {}
    for key in keys:
        product, label = TARGETS[key]
        try:
            targets[key] = verify(key, entries=entries)
            print(f"{label} ({product}) ready → Benchmarks/{label}")
        except NotReady as error:
            print(f"{label} ({product}) · {error}")
    if not args.dry_run and (not targets or (args.target != "auto" and len(targets) != len(keys))):
        raise NotReady("No action taken. Connect and unlock the requested hardware, then rerun this command.")
    if not args.no_install:
        team = team_id(args.team)
        print("Signing team supplied." if args.team else "Found one Apple Development team.")
    if args.dry_run:
        return
    if not args.no_install:
        print("Building the signed Release app once…", flush=True)
        subprocess.run(["Tools/build.sh", "ios"], cwd=LAB, check=True,
                       env=dict(os.environ, TEAM_ID=team, BUNDLE_ID=args.bundle))
    for key, identifier in targets.items():
        product, label = TARGETS[key]
        install = not args.no_install
        for folder in selected:
            for index, (suite, script) in enumerate(runs):
                print(f"\n{label} · {folder.name} · {suite}" + (f" · {script}" if script else ""), flush=True)
                request = SimpleNamespace(
                    device=identifier, suite=suite, install=install, team=None, app=device.APP,
                    bundle=args.bundle, model=[folder], timeout=args.timeout,
                    out=ROOT / "Benchmarks" / label, expected_hardware=product,
                    ensure_ready=lambda k=key, ident=identifier: verify(k, expected=ident), skip_stage=installed or index > 0,
                    installed_models=installed, schedule=schedule,
                    playback=getattr(args,"playback","adaptive"), script=script)
                device.launch(request)
                install = False
    print("Finished. Exported reports are in Benchmarks/iPhone or Benchmarks/iPad.")
    print("Refresh rankings with python3 Reports/rank.py from the project root.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog="Default: quick Balanced-5 check on ready devices. No background jobs.")
    parser.add_argument("--dry-run", action="store_true", help="Read and check eligibility only")
    parser.add_argument("--target", choices=["auto", "iphone", "ipad", "both"], default="auto")
    parser.add_argument("--suite", choices=SUITES, default="quick", help="campaign runs full plus soak. playback-check runs quick and four matched playback checks")
    parser.add_argument("--schedule", choices=["reference", "fast", "sprint"], default="reference",
                        help="Live / Narration steps: reference 7/16, experimental fast 5/10, sprint 4/8")
    parser.add_argument("--script", choices=tuple(device.PREVIEWS), default="coffee", help="For --suite playback")
    parser.add_argument("--playback", choices=["adaptive","buffered","raw"], default="adaptive", help="For --suite playback")
    parser.add_argument("--installed-models", action="store_true",
                        help="Verify and use existing packages in the app without another transfer")
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--model", action="append", metavar="ID", help="Model ID from Reports/models.json. Repeat for more.")
    choice.add_argument("--all-models", action="store_true", help="Include Original and every indexed quantized package")
    parser.add_argument("--team", default=os.environ.get("TEAM_ID"))
    parser.add_argument("--bundle", default=device.BUNDLE, help="Only override for a custom Caramel Lab identifier")
    parser.add_argument("--no-install", action="store_true", help="Use Caramel Lab already installed on each device")
    parser.add_argument("--timeout", type=int, default=7200, help="Maximum seconds per job")
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    try:
        run(args)
    except (NotReady, OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        raise SystemExit(f"Stopped. {error}") from None


if __name__ == "__main__":
    main()
