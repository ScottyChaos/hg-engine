
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import ndspy.rom
import ndspy.narc

ROOT = Path(__file__).resolve().parents[2]

ROM_PATH = ROOT / "rom.nds"
PATCH_DIR = ROOT / "lightning_yellow" / "dialogue"
WORK_DIR = ROOT / "build" / "lightning_yellow"
OUTPUT_DIR = ROOT / "data" / "text" / "custom"

MSGENC = ROOT / "tools" / "msgenc"
CHARMAP = ROOT / "charmap.txt"
VALIDATOR = ROOT / "tools" / "source" / "dumptools" / "validate_text_archive.py"

EXPECTED_ROM_SHA1 = "4fcded0e2713dc03929845de631d0932ea2b5a37"


def load_original_archives():
    if not ROM_PATH.is_file():
        raise FileNotFoundError("Original rom.nds not found.")

    print("Verifying original HeartGold ROM...")

    with ROM_PATH.open("rb") as rom_file:
        actual_hash = hashlib.file_digest(rom_file, "sha1").hexdigest()

    if actual_hash != EXPECTED_ROM_SHA1:
        raise ValueError("Original ROM SHA1 does not match.")

    print("  ROM verification passed.")

    rom = ndspy.rom.NintendoDSRom.fromFile(str(ROM_PATH))

    narc = ndspy.narc.NARC(
        rom.files[rom.filenames["a/0/2/7"]]
    )

    print(f"  Found {len(narc.files)} original message archives.")

    return narc.files


def apply_patch(patch_file, archives):
    patch = json.loads(patch_file.read_text(encoding="utf-8-sig"))

    archive_id = int(patch["archive"])
    archive = f"{archive_id:03d}"

    if not 0 <= archive_id < len(archives):
        raise IndexError(f"Invalid original archive ID: {archive_id}")

    original = WORK_DIR / f"7_{archive}"
    decoded = WORK_DIR / f"{archive}_decoded.txt"
    temporary = WORK_DIR / f"{archive}_patched.txt"
    output = OUTPUT_DIR / f"{archive}.txt"

    original.write_bytes(archives[archive_id])

    print(f"Processing archive {archive}")
    print(f"  {patch['description']}")

    result = subprocess.run(
        [
            str(MSGENC),
            "-d",
            "-c",
            str(CHARMAP),
            str(decoded),
            str(original),
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    expected_key = int(patch["encryption_key"], 16)
    actual_key = int(result.stdout.split("Key:")[1].split()[0], 16)

    if actual_key != expected_key:
        raise ValueError(f"Encryption key mismatch for archive {archive}")

    entries = decoded.read_bytes().decode("utf-8").split("\r\n")

    trailing_separator = entries[-1] == ""

    if trailing_separator:
        entries.pop()

    entries = [
        entry.replace("\n", r"\n")
             .replace("\r", r"\r")
             .replace("\f", r"\f")
        for entry in entries
    ]

    for message_id, replacement in patch["messages"].items():
        index = int(message_id)

        if not 0 <= index < len(entries):
            raise IndexError(f"Invalid message ID: {index}")

        if any(c in replacement for c in "\n\r\f"):
            raise ValueError("Replacement contains unescaped control characters")

        entries[index] = replacement

        print(f"  Patched message {index}")

    text = "\n".join(entries)

    if trailing_separator:
        text += "\n"

    temporary.write_bytes(text.encode("utf-8"))

    subprocess.run(
        [
            sys.executable,
            str(VALIDATOR),
            str(CHARMAP),
            str(temporary),
        ],
        check=True,
    )

    output.write_bytes(temporary.read_bytes())

    print(f"  Generated: {output.relative_to(ROOT)}")


def main():
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    if not MSGENC.is_file():
        raise FileNotFoundError("msgenc must be compiled first.")

    patches = sorted(PATCH_DIR.glob("*.json"))

    print("=" * 50)
    print("Pokemon Lightning Yellow - Dialogue Patcher")
    print("=" * 50)

    archives = load_original_archives()

    for patch in patches:
        apply_patch(patch, archives)

    print("=" * 50)
    print(f"Successfully processed {len(patches)} dialogue patches.")
    print("=" * 50)


if __name__ == "__main__":
    main()
