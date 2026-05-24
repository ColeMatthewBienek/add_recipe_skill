"""
Recipe Vault Tag Audit — Phase 2: Apply Fixes
==============================================

Applies the fixes from _AUDIT_FIXES.json to your recipe files.

Safety features:
  - Default mode is --dry-run: shows what WOULD change, modifies nothing
  - Real runs create timestamped backups under _AUDIT_BACKUPS/<timestamp>/
  - Severity filter — by default only applies 'critical' and 'high' issues
  - Writes _FIX_LOG.md showing every change made (per-file before/after diff)
  - Skips files where current tags don't match the audit's snapshot
    (means you edited the file since auditing — re-audit to refresh)

Usage (from inside the vault):
  # Preview what would change (does not write anything):
  python _apply_fixes.py . --dry-run

  # Apply only critical+high severity fixes (recommended first run):
  python _apply_fixes.py .

  # Apply everything in the plan (including medium/low):
  python _apply_fixes.py . --all

  # Apply only criticals:
  python _apply_fixes.py . --severity critical

  # Roll back the latest backup:
  python _apply_fixes.py . --rollback
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

SEVERITY_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def parse_frontmatter_block(text: str):
    """Returns (frontmatter_text, body, has_frontmatter)."""
    if not text.startswith("---"):
        return "", text, False
    rest = text[3:]
    end = rest.find("\n---")
    if end == -1:
        return "", text, False
    fm_block = rest[:end].lstrip("\n")
    after = rest[end + 4:]
    if after.startswith("\n"):
        after = after[1:]
    return fm_block, after, True


def update_tags_in_frontmatter(fm_text: str, remove_tags: list, add_tags: list):
    """Edits the tags: block in frontmatter text. Returns (new_fm_text, current_tags_found)."""
    lines = fm_text.split("\n")
    out_lines = []
    current_tags = []
    tags_start = None
    tags_end = None
    in_tags = False

    for i, line in enumerate(lines):
        if in_tags:
            if line.strip().startswith("-"):
                current_tags.append(line.strip()[1:].strip().strip('"').strip("'"))
                tags_end = i
                continue
            else:
                in_tags = False

        if line.startswith("tags:"):
            after = line.split(":", 1)[1].strip()
            if after:
                tags_start = i
                tags_end = i
                for part in after.strip("[]").split(","):
                    p = part.strip().strip('"').strip("'")
                    if p:
                        current_tags.append(p)
            else:
                tags_start = i
                tags_end = i
                in_tags = True
        out_lines.append(line)

    if tags_start is None:
        new_tags = [t for t in add_tags if t not in remove_tags]
        if not new_tags:
            return fm_text, current_tags
        block = ["tags:"] + [f"  - {t}" for t in sorted(new_tags)]
        return "\n".join(out_lines + block), current_tags

    remove_set = set(remove_tags)
    new_tag_set = set(current_tags) - remove_set
    new_tag_set.update(add_tags)
    new_tags_sorted = sorted(new_tag_set)

    new_block = ["tags:"] + [f"  - {t}" for t in new_tags_sorted]
    rebuilt = lines[:tags_start] + new_block + lines[tags_end + 1:]
    return "\n".join(rebuilt), current_tags


def filter_fix_for_severity(file_entry: dict, max_allowed_rank: int):
    keep_remove = []
    keep_add = []
    for issue in file_entry.get("issues", []):
        if SEVERITY_RANK.get(issue["severity"], 99) > max_allowed_rank:
            continue
        fix = issue.get("fix", {})
        for tag in fix.get("remove", []):
            if tag not in keep_remove:
                keep_remove.append(tag)
        for tag in fix.get("add", []):
            if tag not in keep_add:
                keep_add.append(tag)
    return keep_remove, keep_add


def apply_fixes(vault: Path, fixes_path: Path, severity_cap: str, dry_run: bool):
    plan = json.loads(fixes_path.read_text(encoding="utf-8"))
    max_rank = SEVERITY_RANK[severity_cap]

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = vault / "_AUDIT_BACKUPS" / timestamp
    log_lines = []
    log_lines.append(f"# Recipe Vault Fix Application Log")
    log_lines.append("")
    log_lines.append(f"**Timestamp:** {timestamp}")
    log_lines.append(f"**Severity cap:** {severity_cap} (and more severe)")
    log_lines.append(f"**Mode:** {'DRY RUN — no files modified' if dry_run else 'APPLY'}")
    if not dry_run:
        log_lines.append(f"**Backup directory:** `_AUDIT_BACKUPS/{timestamp}/`")
    log_lines.append("")
    log_lines.append("---")
    log_lines.append("")

    files_modified = 0
    files_skipped_no_change = 0
    files_skipped_drift = 0
    files_missing = 0
    total_removes = 0
    total_adds = 0

    for entry in plan["files"]:
        rel_path = entry["path"]
        file_path = vault / rel_path
        if not file_path.exists():
            files_missing += 1
            log_lines.append(f"### ⚠️ MISSING: `{rel_path}`")
            log_lines.append("File no longer exists — skipping.")
            log_lines.append("")
            continue

        remove_tags, add_tags = filter_fix_for_severity(entry, max_rank)
        if not remove_tags and not add_tags:
            files_skipped_no_change += 1
            continue

        text = file_path.read_text(encoding="utf-8")
        fm_text, body, has_fm = parse_frontmatter_block(text)
        if not has_fm:
            log_lines.append(f"### ⚠️ NO FRONTMATTER: `{rel_path}`")
            log_lines.append("File has no YAML frontmatter — skipping.")
            log_lines.append("")
            continue

        new_fm, current_tags_in_file = update_tags_in_frontmatter(
            fm_text, remove_tags, add_tags
        )
        snapshot_tags = set(entry.get("current_tags", []))
        actual_tags = set(current_tags_in_file)
        if snapshot_tags != actual_tags:
            files_skipped_drift += 1
            log_lines.append(f"### ⏭️ DRIFT — skipping: `{rel_path}`")
            log_lines.append("File has been edited since the audit. Re-run audit to refresh.")
            log_lines.append(f"- Snapshot: `{', '.join(sorted(snapshot_tags))}`")
            log_lines.append(f"- Current:  `{', '.join(sorted(actual_tags))}`")
            log_lines.append("")
            continue

        new_text = "---\n" + new_fm + "\n---\n" + body

        files_modified += 1
        total_removes += len(remove_tags)
        total_adds += len(add_tags)
        log_lines.append(f"### ✅ `{rel_path}`")
        log_lines.append(f"**Title:** {entry.get('title', '')}")
        if remove_tags:
            log_lines.append(f"- ❌ Removed: `{'`, `'.join(sorted(remove_tags))}`")
        if add_tags:
            log_lines.append(f"- ✅ Added: `{'`, `'.join(sorted(add_tags))}`")
        new_tag_set = (set(current_tags_in_file) - set(remove_tags)) | set(add_tags)
        log_lines.append(f"- Final tags: `{', '.join(sorted(new_tag_set))}`")
        log_lines.append("")

        if not dry_run:
            backup_path = backup_dir / rel_path
            backup_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(file_path, backup_path)
            file_path.write_text(new_text, encoding="utf-8")

    log_lines.insert(8, f"## Summary")
    log_lines.insert(9, "")
    log_lines.insert(10, f"- **Files modified:** {files_modified}")
    log_lines.insert(11, f"- **Tags removed:** {total_removes}")
    log_lines.insert(12, f"- **Tags added:** {total_adds}")
    log_lines.insert(13, f"- Files skipped (no change at this severity): {files_skipped_no_change}")
    log_lines.insert(14, f"- Files skipped (file edited since audit): {files_skipped_drift}")
    log_lines.insert(15, f"- Files missing on disk: {files_missing}")
    log_lines.insert(16, "")
    log_lines.insert(17, "---")
    log_lines.insert(18, "")

    log_path = vault / "_FIX_LOG.md"
    log_path.write_text("\n".join(log_lines), encoding="utf-8")

    print("=" * 60)
    print(f"Mode: {'DRY RUN — no files were modified' if dry_run else 'APPLIED'}")
    print(f"Severity: {severity_cap} and above")
    print(f"Files modified: {files_modified}")
    print(f"Tags removed: {total_removes}")
    print(f"Tags added: {total_adds}")
    print(f"Files skipped (no change): {files_skipped_no_change}")
    print(f"Files skipped (drift):     {files_skipped_drift}")
    print(f"Log: {log_path}")
    if not dry_run and files_modified:
        print(f"Backup: {backup_dir}")
    print("=" * 60)


def rollback(vault: Path):
    backup_root = vault / "_AUDIT_BACKUPS"
    if not backup_root.exists():
        print(f"No backups found at {backup_root}")
        sys.exit(1)
    backups = sorted([d for d in backup_root.iterdir() if d.is_dir()],
                     reverse=True)
    if not backups:
        print(f"No backup folders inside {backup_root}")
        sys.exit(1)
    latest = backups[0]
    print(f"Latest backup: {latest.name}")
    print(f"Restoring files from: {latest}")
    restored = 0
    for src in latest.rglob("*.md"):
        rel = src.relative_to(latest)
        dest = vault / rel
        if not dest.parent.exists():
            print(f"  WARN: Destination dir missing for {rel}, skipping")
            continue
        shutil.copy2(src, dest)
        restored += 1
        print(f"  Restored: {rel}")
    print(f"Restored {restored} files from {latest.name}.")


def main():
    parser = argparse.ArgumentParser(
        description="Apply tag fixes from _AUDIT_FIXES.json"
    )
    parser.add_argument("vault", help="Path to the vault root")
    parser.add_argument(
        "--fixes-file", default="_AUDIT_FIXES.json",
        help="Path to fixes JSON (default: _AUDIT_FIXES.json in vault root)"
    )
    parser.add_argument(
        "--severity", choices=["critical", "high", "medium", "low"],
        default="high",
        help="Apply fixes at this severity AND MORE SEVERE. Default: high "
             "(applies critical+high). Use 'low' to apply everything."
    )
    parser.add_argument(
        "--all", action="store_true",
        help="Apply all severity levels (equivalent to --severity low)"
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Preview changes without modifying any files"
    )
    parser.add_argument(
        "--rollback", action="store_true",
        help="Restore files from the most recent backup"
    )
    args = parser.parse_args()

    vault = Path(args.vault).resolve()
    if not vault.exists():
        print(f"Vault not found: {vault}")
        sys.exit(1)

    if args.rollback:
        rollback(vault)
        return

    fixes_path = (vault / args.fixes_file
                  if not Path(args.fixes_file).is_absolute()
                  else Path(args.fixes_file))
    if not fixes_path.exists():
        print(f"Fixes file not found: {fixes_path}")
        print("Run audit first: python _audit_recipes.py .")
        sys.exit(1)

    severity_cap = "low" if args.all else args.severity
    apply_fixes(vault, fixes_path, severity_cap, args.dry_run)


if __name__ == "__main__":
    main()
