"""Offline entrypoint for the Calm Crypto Cartographer entry.

The sandbox grader runs this file with no network and no secrets.
Its single job is copying the committed bind receipt, PREDICTED.json,
into the output directory byte for byte, so the house scorer can tell
exactly which predicted.gg agent this repository entry is bound to.
Trading happens elsewhere, in bot.py, on the entrant's own machine.
"""

import os
import shutil
import sys
from pathlib import Path


def candidate_sources():
    """Yield every place the receipt may sit, most likely first."""
    script_dir = Path(__file__).resolve().parent
    yield Path("/bot/PREDICTED.json")
    yield script_dir / "PREDICTED.json"
    yield Path.cwd() / "PREDICTED.json"


def find_receipt():
    """Return the first receipt path that exists, else None."""
    for candidate in candidate_sources():
        if candidate.is_file():
            return candidate
    return None


def output_directory():
    """Use /output inside the sandbox, ./output on a laptop."""
    sandbox_root = Path("/output")
    if sandbox_root.is_dir() or os.access("/", os.W_OK):
        return sandbox_root
    return Path.cwd() / "output"


def main():
    """Copy the receipt byte for byte and say where it landed."""
    receipt = find_receipt()
    if receipt is None:
        print("PREDICTED.json not found", file=sys.stderr)
        return 1
    destination_dir = output_directory()
    destination_dir.mkdir(parents=True, exist_ok=True)
    destination = destination_dir / "PREDICTED.json"
    shutil.copyfile(receipt, destination)
    size = destination.stat().st_size
    print(f"copied {receipt} -> {destination} ({size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
