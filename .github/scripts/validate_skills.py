"""Validate skill metadata and distribution archives from the repository root."""

import re
from pathlib import Path
from zipfile import ZipFile

import yaml


def validate_skill(folder):
    entry = folder / "SKILL.md"
    lines = entry.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        raise ValueError(f"{entry}: expected YAML frontmatter")
    meta = yaml.safe_load("\n".join(lines[1:lines.index("---", 1)]))
    if not isinstance(meta, dict) or meta.get("name") != folder.name:
        raise ValueError(f"{entry}: name must match directory")
    if len(folder.name) > 64 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", folder.name):
        raise ValueError(f"{entry}: invalid skill name")
    desc = meta.get("description")
    if not isinstance(desc, str) or not desc.strip():
        raise ValueError(f"{entry}: expected a nonempty description")


def validate_package(package, folder):
    expected = {p.relative_to(folder.parent).as_posix(): p
                for p in folder.rglob("*") if p.is_file()}
    with ZipFile(package) as archive:
        seen = set()
        for member in archive.infolist():
            name = member.filename
            if member.is_dir():
                if not any(path.startswith(name) for path in expected):
                    raise ValueError(f"{package}: unexpected directory {name}")
                continue
            if name not in expected or name in seen:
                raise ValueError(f"{package}: unexpected or duplicate entry {name}")
            source = expected[name]
            if member.file_size != source.stat().st_size or archive.read(member) != source.read_bytes():
                raise ValueError(f"{package}: contents differ from {source}")
            seen.add(name)
        if missing := expected.keys() - seen:
            raise ValueError(f"{package}: missing {sorted(missing)}")


def main():
    folders = {p.name: p for p in Path("skills").iterdir() if p.is_dir()}
    if not folders:
        raise ValueError("No skill directories found")
    for folder in folders.values():
        validate_skill(folder)
    for target in re.findall(r"\]\((packages/[^)]+)\)", Path("README.md").read_text(encoding="utf-8")):
        if not Path(target).is_file():
            raise ValueError(f"README links to missing package {target}")
    packages = [p for p in Path("packages").iterdir() if p.suffix in {".zip", ".skill"}]
    for package in packages:
        if package.stem not in folders:
            raise ValueError(f"{package}: no corresponding skill directory")
        validate_package(package, folders[package.stem])
    print(f"Validated {len(folders)} skills and {len(packages)} packages.")


if __name__ == "__main__":
    main()
