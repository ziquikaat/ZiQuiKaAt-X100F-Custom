"""Create a synthetic X100F 2.12 application plan for a 1 GiB DRAM test."""

import argparse
import hashlib
import json
import struct
from pathlib import Path

DRAM_BYTES = 1 << 30
BOOT_ENTRY = 0x00010000
NOR_MIB = 64
LOW_PAGE = (DRAM_BYTES // 2) - 4096
HIGH_PAGE = DRAM_BYTES - 4096

# Store distinct words 512 MiB apart, read both words, and signal success in R6.
# An aliased backing cannot preserve both words.
PROBE = (
    0xE5802000,  # str r2, [r0]
    0xE5813000,  # str r3, [r1]
    0xE5904000,  # ldr r4, [r0]
    0xE5915000,  # ldr r5, [r1]
    0xE1540002,  # cmp r4, r2
    0x01550003,  # cmpeq r5, r3
    0x03A06001,  # moveq r6, #1
    0xEAFFFFFE,  # b . (also the idle secondary core's entry)
)


def create_probe(output):
    output.mkdir()
    program = struct.pack(f"<{len(PROBE)}I", *PROBE)
    (output / "dram-probe.bin").write_bytes(program)
    erased_chunk = b"\xff" * (1 << 20)
    with (output / "erased-nor.bin").open("xb") as nor:
        for _ in range(NOR_MIB):
            nor.write(erased_chunk)

    registers = [["Pc", BOOT_ENTRY], ["Pstate", 0xD3]]
    for number, value in enumerate((LOW_PAGE, HIGH_PAGE, 0x125A4CA1, 0x325AB7E2)):
        registers.append([{"Arm32": {"R": number}}, value])
    registers.append([{"Arm32": {"R": 6}}, 0])
    secondary = [["Pc", BOOT_ENTRY + len(program) - 4], ["Pstate", 0xD3]]
    plan = {
        "configuration_id": "x100f-212",
        "flash": "erased-nor.bin",
        "images": [{
            "address": BOOT_ENTRY,
            "file": "dram-probe.bin",
            "sha256": hashlib.sha256(program).hexdigest(),
        }],
        "board": {"kind": "xpp", "registers": [registers, secondary]},
    }
    plan_path = output / "x100f-212-dram-probe.json"
    with plan_path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(plan, stream, indent=2)
        stream.write("\n")
    return plan_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory for synthetic artifacts")
    args = parser.parse_args()
    try:
        plan = create_probe(args.output)
    except OSError as exc:
        parser.exit(1, f"X100F DRAM probe: {exc}\n")
    print(plan)


if __name__ == "__main__":
    main()
