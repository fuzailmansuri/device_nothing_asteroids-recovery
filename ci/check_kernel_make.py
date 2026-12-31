import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile


HARNESS = """TARGET_KERNEL_SOURCE := missing-kernel-source
TARGET_PREBUILT_KERNEL := prebuilt-kernel
BOARD_KERNEL_IMAGE_NAME := Image
KERNEL_ARCH := arm64
TARGET_OUT_INTERMEDIATES := intermediates
TARGET_RECOVERY_ROOT_OUT := recovery
INSTALLED_KERNEL_TARGET := installed-kernel
DEPMOD := host-depmod
transform-prebuilt-to-target = @echo COPY_KERNEL

include kernel.mk

.PHONY: prebuilt-kernel host-depmod
prebuilt-kernel:
	@echo PREBUILT_READY
host-depmod:
	@echo HOST_DEPMOD_READY
"""


def check_kernel_make(kernel_make, make):
    with tempfile.TemporaryDirectory(prefix="twrp-kernel-make-") as directory:
        workspace = Path(directory)
        shutil.copyfile(kernel_make, workspace / "kernel.mk")
        (workspace / "check.mk").write_text(HARNESS)
        for modules in ("", "focaltech_fts.ko hapticdrv.ko"):
            result = subprocess.run(
                [make, "--no-print-directory", "-rR", "-n", "-f", "check.mk",
                 "installed-kernel", f"TW_LOAD_VENDOR_MODULES={modules}"],
                cwd=workspace, capture_output=True, text=True, check=False,
            )
            if result.returncode:
                raise SystemExit(f"Prebuilt kernel Make regression failed: {result.stdout}{result.stderr}")
            output = result.stdout
            if output.count("COPY_KERNEL") != 1:
                raise SystemExit(f"Kernel copy recipe missing or duplicated: {output}")
            depmod = "host-depmod -b recovery/vendor 1.1"
            if modules:
                if depmod not in output or "HOST_DEPMOD_READY" not in output:
                    raise SystemExit(f"Prebuilt module depmod recipe/dependency missing: {output}")
                if output.index("HOST_DEPMOD_READY") > output.index(depmod):
                    raise SystemExit(f"depmod would run before its host tool is built: {output}")
            elif depmod in output:
                raise SystemExit(f"depmod unexpectedly enabled without vendor modules: {output}")
    print("Prebuilt kernel Make parsing, copy recipe, and module depmod dependency: OK")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("kernel_make", type=Path)
    parser.add_argument("--make", default="make")
    arguments = parser.parse_args()
    check_kernel_make(arguments.kernel_make, arguments.make)


if __name__ == "__main__":
    main()
