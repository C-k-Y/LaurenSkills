"""Check released skill packages against the Git index, or rebuild one skill."""

import argparse
import subprocess
import sys
from collections import Counter
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
RELEASES = {
    "aisbench-dataset-onboarding": (".zip",),
    "detailed-design": (".zip", ".skill"),
    "quantize-autoeval": (".zip",),
}
TEXT_SUFFIXES = {".md", ".py", ".ps1", ".xml", ".yaml", ".yml", ".json", ".txt"}


def source_files(skill):
    paths = subprocess.check_output(
        ["git", "ls-files", "-z", "--", f"skills/{skill}/"], cwd=ROOT,
    ).decode("utf-8").split("\0")
    files = {
        path.removeprefix("skills/"): subprocess.check_output(["git", "show", f":{path}"], cwd=ROOT)
        for path in paths if path
    }
    if f"{skill}/SKILL.md" not in files:
        raise ValueError(f"{skill}/SKILL.md is missing from the Git index")
    return files


def rebuild(package, files):
    with NamedTemporaryFile(dir=package.parent, delete=False) as tmp:
        temporary = Path(tmp.name)
    try:
        with ZipFile(temporary, "w") as archive:
            for name, content in sorted(files.items()):
                info = ZipInfo(name)  # The default timestamp is fixed.
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                archive.writestr(info, content, compress_type=ZIP_DEFLATED)
        temporary.replace(package)
    finally:
        temporary.unlink(missing_ok=True)


def check(package, files):
    errors = []
    with ZipFile(package) as archive:
        members = Counter(info.filename for info in archive.infolist() if not info.is_dir())
        for name in sorted(set(members) | set(files)):
            if name not in files:
                errors.append(f"unexpected: {name}")
            elif name not in members:
                errors.append(f"missing: {name}")
            elif members[name] > 1:
                errors.append(f"duplicate: {name}")
            else:
                expected, actual = files[name], archive.read(name)
                if Path(name).suffix.lower() in TEXT_SUFFIXES:
                    expected = expected.replace(b"\r\n", b"\n")
                    actual = actual.replace(b"\r\n", b"\n")
                if expected != actual:
                    errors.append(f"changed: {name}")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", choices=RELEASES, metavar="SKILL", help="rebuild this skill before checking")
    args = parser.parse_args()
    ok = True
    for skill, extensions in RELEASES.items():
        files = source_files(skill)
        for ext in extensions:
            package = ROOT / "packages" / (skill + ext)
            try:
                if args.build == skill:
                    rebuild(package, files)
                errors = check(package, files)
            except (OSError, BadZipFile) as exc:
                errors = [str(exc)]
            if errors:
                ok = False
                for error in errors:
                    print(f"{package.name}: {error}", file=sys.stderr)
            else:
                print(f"{package.name}: {len(files)} files match")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
