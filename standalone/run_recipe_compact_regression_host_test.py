"""Run the standalone compact recipe open/read regression tests.

Documented command from the project root:
    python -B standalone/run_recipe_compact_regression_host_test.py --zig <path-to-zig>

Host only: compiles the production compact reader with synthetic fixtures
into a temporary executable. No bridge, vault, pack, camera, SD, or boot
artifact is read or produced.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zig", type=Path, required=True)
    args = parser.parse_args()

    sources = [
        str(HERE / name)
        for name in (
            "recipe_core.c",
            "recipe_compact.c",
            "test_recipe_compact_regression.c",
        )
    ]
    with tempfile.TemporaryDirectory(prefix="zq-compact-regression-") as tmp:
        exe = Path(tmp) / "test_recipe_compact_regression.exe"
        subprocess.run(
            [
                str(args.zig.resolve()),
                "cc",
                "-std=c99",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-pedantic",
                "-UNDEBUG",
                "-O0",
                "-DZQ_EXTENDED_FORMAT=1",
                *sources,
                "-o",
                str(exe),
            ],
            check=True,
        )
        subprocess.run([str(exe)], check=True)
    print("PASS compact regression runner (temporary host executable removed)")


if __name__ == "__main__":
    main()
