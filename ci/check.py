import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import xml.etree.ElementTree as ElementTree


ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "ci/source.json").read_text())
RENAMES = {
    "fox_Asteroids.mk": "twrp_Asteroids.mk",
    "fox.mk": "legacy/orangefox/fox.mk",
    "vendorsetup.sh": "legacy/orangefox/vendorsetup.sh.disabled",
    "recovery/root/system/bin/postrecoveryboot.sh": "legacy/orangefox/postrecoveryboot.sh.disabled",
    "recovery/root/system/bin/post_rom_flash_completion.sh": "legacy/orangefox/post_rom_flash_completion.sh.disabled",
    "recovery/root/system/bin/pre_rom_flash.sh": "legacy/orangefox/pre_rom_flash.sh.disabled",
}


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def git(*arguments):
    return subprocess.check_output(["git", "-C", str(ROOT), *arguments])


def check_attribution():
    revision = CONFIG["upstream_commit"]
    paths = git("ls-tree", "-r", "--name-only", revision).decode().splitlines()
    checked = 0
    for original in paths:
        destination = ROOT / RENAMES.get(original, original)
        require(destination.is_file(), f"Upstream file missing: {original}")
        if destination.suffix not in {".mk", ".sh", ".disabled", ".bp", ".rc", ".prop", ".txt"}:
            continue
        previous = git("show", f"{revision}:{original}")
        current = destination.read_bytes().replace(bytes([13, 10]), bytes([10]))
        if original in RENAMES and original != "fox_Asteroids.mk":
            require(previous == current, f"Archived upstream file changed: {original}")
        prefix = []
        for line in previous.splitlines(keepends=True):
            if not line.strip() or line.lstrip().startswith((b"#", b"//")):
                prefix.append(line)
            else:
                break
        header = b"".join(prefix)
        if b"copyright" in header.lower():
            require(current.startswith(header), f"Original header changed: {original}")
            checked += 1
    print(f"Original copyright/license headers preserved: {checked}")


def check_tree():
    product = (ROOT / "twrp_Asteroids.mk").read_text()
    products = (ROOT / "AndroidProducts.mk").read_text()
    board = (ROOT / "BoardConfig.mk").read_text()
    require("PRODUCT_NAME := twrp_Asteroids" in product, "Incorrect TWRP product name")
    require(CONFIG["lunch"] in products, "Lunch target mismatch")
    require("TARGET_PREBUILT_KERNEL        := $(DEVICE_PATH)/prebuilt/kernel" in board,
            "Recovery build tooling requires the upstream prebuilt kernel")
    require("TARGET_NO_KERNEL" not in board and "BOARD_EXCLUDE_KERNEL_FROM_RECOVERY_IMAGE := true" in board,
            "Keep the recovery target enabled while excluding its embedded kernel")
    with gzip.open(ROOT / "prebuilt/kernel", "rb") as stream:
        kernel_header = stream.read(64)
    require(kernel_header[56:60] == b"ARMd", "Upstream prebuilt is not a gzip-compressed arm64 kernel")
    require("TARGET_RECOVERY_FSTAB := $(DEVICE_PATH)/recovery/root/system/etc/recovery.fstab" in board,
            "Recovery fstab is not wired into the build")
    require("TARGET_VENDOR_PROP := $(DEVICE_PATH)/vendor.prop" in board, "Vendor properties not included")
    require("include $(DEVICE_PATH)/twrp.mk" in board, "TWRP board settings not included")
    require((ROOT / "android-info.txt").read_text().strip() == "require board=Asteroids|asteroids|pineapple",
            "Requested board identifiers changed")
    for name in ("AndroidProducts.mk", "twrp_Asteroids.mk", "BoardConfig.mk", "device.mk", "twrp.mk"):
        for line in (ROOT / name).read_text().splitlines():
            if not line.lstrip().startswith("#"):
                require(not any(token in line for token in ("fox_", "/fox.mk", "OF_", "FOX_")),
                        f"Active OrangeFox configuration in {name}: {line}")
    require(not (ROOT / "vendorsetup.sh").exists(), "OrangeFox environment hook remains active")
    require(not (ROOT / "recovery/root/system/bin/postrecoveryboot.sh").exists(),
            "Legacy property-reset hook remains active")
    for path in (ROOT / "recovery").rglob("*.xml"):
        ElementTree.parse(path)
    for path in (ROOT / "recovery/root").rglob("*"):
        if path.is_file():
            with path.open("rb") as stream:
                header = stream.read(20)
            if header.startswith(b"\x7fELF"):
                require(header[4] == 2 and struct.unpack_from("<H", header, 18)[0] == 183,
                        f"Non-arm64 recovery ELF: {path.relative_to(ROOT)}")
    check_attribution()
    print("TWRP product, recovery layout, XML, arm64 prebuilts, and provenance: OK")


def check_source_tree(source_tree):
    vold_build = (source_tree / "system/vold/Android.bp").read_text()
    pattern = re.compile(
        r"\bandroid\.(?:security\.(?:apc|authorization|maintenance)|system\.keystore2)"
        r"(?:-V\d+)?-ndk(?:_platform)?\b"
    )
    providers = set(pattern.findall(vold_build))
    require(len(providers) == 4 and not any("ndk_platform" in name for name in providers),
            "Unexpected vold AIDL dependencies; review source compatibility")
    for filename in ("Android.mk", "libtar/Android.mk"):
        dependencies = set(pattern.findall((source_tree / "bootable/recovery" / filename).read_text()))
        expected = providers if filename.startswith("libtar/") else providers - {"android.security.apc-ndk"}
        require(dependencies == expected,
                f"Recovery AIDL dependencies in {filename} differ from vold: "
                f"expected {sorted(expected)}, found {sorted(dependencies)}")
    print("Recovery and libtar AIDL dependency names/versions match vold: OK")
    check_vold_link_dependencies(source_tree, vold_build)
    policy_header = (source_tree / "system/vold/fscrypt_policy.h").read_text()
    tar_header = (source_tree / "bootable/recovery/libtar/libtar.h").read_text()
    for version in (1, 2):
        require(re.search(rf"struct fscrypt_policy_v{version}\s*\*fep;", tar_header),
                f"libtar must use vold's typed fscrypt policy v{version} interface")
        require(f"struct fscrypt_policy_v{version}" in policy_header,
                f"vold no longer provides the expected fscrypt policy v{version} interface")
    helpers = re.compile(r"\b(?:get_policy(?:_size|_descriptor|_content)?|fscrypt_policy_size)\s*\(")
    for filename in ("append.c", "block.c", "extract.c", "output.c"):
        source = (source_tree / "bootable/recovery/libtar" / filename).read_text()
        for helper in helpers.findall(source):
            require(helper in policy_header,
                    f"libtar/{filename} calls an unsupported vold fscrypt helper: {helper}")
    print("libtar fscrypt policy types/helpers match the pinned vold API: OK")
    check_fbe_api(source_tree)


def check_fbe_api(source_tree):
    recovery = source_tree / "bootable/recovery"
    partition = (recovery / "partition.cpp").read_text()
    manager = (recovery / "partitionmanager.cpp").read_text()
    retired = (
        "set_partition_data", "cryptfs_check_footer", "cryptfs_get_password_type",
        "delete_crypto_blk_dev", "cryptfs_check_passwd",
    )
    for filename, source in (("partition.cpp", partition), ("partitionmanager.cpp", manager)):
        for function in retired:
            require(not re.search(rf"\b{function}\s*\(", source),
                    f"{filename} still calls retired FDE API {function}")
    require("android::keystore::Decrypt_DE()" in partition and
            "android::keystore::Decrypt_User(" in manager,
            "Existing FBE decryption entry points must remain enabled")
    metadata = (source_tree / "system/vold/MetadataCrypt.h").read_text()
    declaration = re.search(r"\bfscrypt_mount_metadata_encrypted\((.*?)\);", metadata, re.DOTALL)
    require(declaration, "vold metadata-mount API is missing")
    parameters = declaration[1].split(",")
    require(len(parameters) == 7 and "zoned_device" in parameters[5] and "fstab_path" in parameters[6],
            "vold metadata-mount parameters changed; review recovery compatibility")
    arguments = re.search(r"android::vold::fscrypt_mount_metadata_encrypted\((.*)\)\)\s*{", manager)
    require(arguments, "Recovery metadata-mount call is missing")
    expected = ('Decrypt_Data->Actual_Block_Device,Decrypt_Data->Mount_Point,false,false,'
                'Decrypt_Data->Current_File_System,"",'
                'TWFunc::Path_Exists(additional_fstab)?additional_fstab:""')
    require(re.sub(r"\s+", "", arguments[1]) == expected,
            "Recovery must pass an empty zoned device and its fstab as metadata argument seven")
    print("FBE-only recovery rejects retired FDE APIs and matches vold metadata-mount arguments: OK")


def check_vold_link_dependencies(source_tree, vold_build):
    default_libs = re.search(r'name:\s*"vold_default_libs",(.*?)\n}', vold_build, re.DOTALL)
    require(default_libs, "vold_default_libs is missing; review libvold link dependencies")
    expected = {
        "static": {"libasync_safe"},
        "shared": {"libsysutils", "libboot_control_client"},
    }
    for linkage, libraries in expected.items():
        declared = re.search(rf"\b{linkage}_libs:\s*\[(.*?)\]", default_libs[1], re.DOTALL)
        require(declared, f"vold no longer declares {linkage} link dependencies")
        require(libraries <= set(re.findall(r'"([^"\n]+)"', declared[1])),
                f"vold's {linkage} link dependencies changed; review the recovery patch")
    for filename in ("Android.mk", "libtar/Android.mk"):
        build = (source_tree / "bootable/recovery" / filename).read_text()
        primary_module = re.split(r"(?m)^include \$\(BUILD_", build, maxsplit=1)[0]
        primary_module = primary_module.replace("\\\n", " ")
        for linkage, libraries in expected.items():
            assignments = re.findall(
                rf"(?m)^\s*LOCAL_{linkage.upper()}_LIBRARIES\s*(?::=|\+=|=)\s*([^\n]*)",
                primary_module,
            )
            dependencies = set(" ".join(assignments).split())
            missing = libraries - dependencies
            require(not missing,
                    f"{filename} is missing libvold {linkage} link dependencies: {sorted(missing)}")
    print("Recovery and libtar declare libvold's Netlink, async-safe, and boot-control link providers: OK")


def check_image(image, listing):
    data = image.read_bytes()
    require(len(data) <= CONFIG["recovery_partition_size"], "Recovery exceeds the device partition")
    require(data[:8] == b"ANDROID!", "Invalid recovery boot-image magic")
    kernel_size, ramdisk_size = struct.unpack_from("<II", data, 8)
    header_size = struct.unpack_from("<I", data, 20)[0]
    version = struct.unpack_from("<I", data, 40)[0]
    require(version == 4 and header_size == 1584, "Expected Android boot header v4")
    require(kernel_size == 0 and ramdisk_size > 0, "Unexpected kernel or empty recovery ramdisk")
    require(data[-64:-60] == b"AVBf", "Recovery AVB footer missing")
    if listing:
        entries = {line.removeprefix("./") for line in listing.read_text().splitlines()}
        for filename in ("recovery", "adbd", "otaripper", "recovery.fstab", "android.hardware.boot-service.qti"):
            require(any(entry.endswith("/" + filename) for entry in entries), f"Ramdisk missing {filename}")
        require(not any("postrecoveryboot.sh" in entry or "legacy/orangefox" in entry for entry in entries),
                "Legacy hooks leaked into recovery ramdisk")
    checksum = hashlib.sha256(data).hexdigest()
    image.with_suffix(image.suffix + ".sha256").write_text(f"{checksum}  {image.name}\n")
    print(f"Recovery header, geometry, AVB footer, and ramdisk: OK ({checksum})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", type=Path)
    parser.add_argument("--ramdisk-list", type=Path)
    parser.add_argument("--source-tree", type=Path)
    arguments = parser.parse_args()
    if arguments.image:
        check_image(arguments.image, arguments.ramdisk_list)
    elif arguments.source_tree:
        check_source_tree(arguments.source_tree)
    else:
        check_tree()


if __name__ == "__main__":
    main()
