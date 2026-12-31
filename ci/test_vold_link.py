import argparse
import contextlib
import io
from pathlib import Path
import re
import shutil
import tempfile

from check import check_vold_link_dependencies


def expect_failure(source_tree, vold_build, expected):
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            check_vold_link_dependencies(source_tree, vold_build)
    except SystemExit as error:
        if expected not in str(error):
            raise SystemExit(f"Unexpected link-dependency diagnostic: {error}") from error
    else:
        raise SystemExit(f"Link-dependency guard accepted missing dependency {expected}")


def test_vold_link(source_tree):
    vold_build = (source_tree / "system/vold/Android.bp").read_text()
    consumers = ("Android.mk", "libtar/Android.mk")
    libraries = ("libasync_safe", "libsysutils", "libboot_control_client")
    with tempfile.TemporaryDirectory(prefix="twrp-vold-link-") as directory:
        fixture = Path(directory)
        originals = {}
        for filename in consumers:
            destination = fixture / "bootable/recovery" / filename
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source_tree / "bootable/recovery" / filename, destination)
            originals[filename] = destination.read_text()
        check_vold_link_dependencies(fixture, vold_build)
        for filename in consumers:
            destination = fixture / "bootable/recovery" / filename
            for library in libraries:
                modified, count = re.subn(rf"\b{library}\b", "", originals[filename])
                if count == 0:
                    raise SystemExit(f"Regression fixture lacks {library} in {filename}")
                destination.write_text(modified)
                expect_failure(fixture, vold_build, library)
                destination.write_text(originals[filename])
        expect_failure(fixture, vold_build.replace('"libasync_safe",', ""), "static link dependencies changed")
        check_vold_link_dependencies(fixture, vold_build)
    print("Vold link guards reject all six missing-consumer dependencies and changed provider declarations: OK")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source_tree", type=Path)
    arguments = parser.parse_args()
    test_vold_link(arguments.source_tree)


if __name__ == "__main__":
    main()
