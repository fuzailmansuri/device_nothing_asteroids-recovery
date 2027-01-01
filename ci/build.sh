#!/usr/bin/env bash
set -eo pipefail

WORKSPACE=$(cd "$(dirname "$0")/.." && pwd)
CONFIG="$WORKSPACE/ci/source.json"
DIST="$WORKSPACE/dist"
mkdir -p "$DIST"

read_config() {
    python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$CONFIG" "$1"
}

sync_sources() {
    mkdir -p "$BUILD_DIR" "$HOME/.local/bin"
    local launcher_commit launcher_sha manifest_url manifest_commit
    launcher_commit=$(read_config repo_launcher_commit)
    launcher_sha=$(read_config repo_launcher_sha256)
    curl --fail --location --retry 4 "https://raw.githubusercontent.com/GerritCodeReview/git-repo/$launcher_commit/repo" -o "$HOME/.local/bin/repo"
    echo "$launcher_sha  $HOME/.local/bin/repo" | sha256sum --check
    chmod 755 "$HOME/.local/bin/repo"
    export PATH="$HOME/.local/bin:$PATH"
    git config --global user.name "TWRP CI"
    git config --global user.email "actions@users.noreply.github.com"
    manifest_url=$(read_config manifest_url)
    manifest_commit=$(read_config manifest_commit)
    cd "$BUILD_DIR"
    repo init -u "$manifest_url" -b "$manifest_commit" --depth=1 --no-clone-bundle --no-tags
    mkdir -p .repo/local_manifests
    python3 - "$CONFIG" <<'PY'
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ElementTree

config = json.loads(Path(sys.argv[1]).read_text())
manifest = ElementTree.Element("manifest")
for name, key in (("android_bootable_recovery", "recovery_commit"),
                  ("android_system_vold", "vold_commit"),
                  ("android_vendor_twrp", "vendor_twrp_commit")):
    ElementTree.SubElement(manifest, "extend-project", name=name, revision=config[key])
ElementTree.ElementTree(manifest).write(".repo/local_manifests/asteroids.xml", encoding="utf-8", xml_declaration=True)
PY
    local attempt
    for attempt in 1 2 3; do
        if repo sync -c -j6 --no-clone-bundle --no-tags --optimized-fetch --prune --fail-fast; then
            break
        fi
        if [[ "$attempt" == 3 ]]; then
            return 1
        fi
        sleep 20
    done
    repo manifest -r -o "$DIST/source-manifest.xml"
    test "$(git -C bootable/recovery rev-parse HEAD)" = "$(read_config recovery_commit)"
    test "$(git -C system/vold rev-parse HEAD)" = "$(read_config vold_commit)"
    test "$(git -C vendor/twrp rev-parse HEAD)" = "$(read_config vendor_twrp_commit)"
    git -C bootable/recovery apply --check "$WORKSPACE/patches/twrp-14.1-compat.patch"
    git -C bootable/recovery apply "$WORKSPACE/patches/twrp-14.1-compat.patch"
    git -C bootable/recovery apply --check "$WORKSPACE/patches/twrp-14.1-fscrypt-compat.patch"
    git -C bootable/recovery apply "$WORKSPACE/patches/twrp-14.1-fscrypt-compat.patch"
    git -C bootable/recovery apply --check "$WORKSPACE/patches/twrp-14.1-fbe-compat.patch"
    git -C bootable/recovery apply "$WORKSPACE/patches/twrp-14.1-fbe-compat.patch"
    git -C bootable/recovery apply --check "$WORKSPACE/patches/twrp-14.1-hsf.patch"
    git -C bootable/recovery apply "$WORKSPACE/patches/twrp-14.1-hsf.patch"
    git -C vendor/twrp apply --check "$WORKSPACE/patches/twrp-14.1-vendor-compat.patch"
    git -C vendor/twrp apply "$WORKSPACE/patches/twrp-14.1-vendor-compat.patch"
    python3 "$WORKSPACE/ci/check_kernel_make.py" "$BUILD_DIR/vendor/twrp/build/tasks/kernel.mk"
    python3 "$WORKSPACE/ci/check.py" --source-tree "$BUILD_DIR"
    python3 "$WORKSPACE/ci/test_vold_link.py" "$BUILD_DIR"
    python3 "$WORKSPACE/ci/test_fbe_compat.py" "$BUILD_DIR"
    local device_path
    device_path=$(read_config device_path)
    mkdir -p "$device_path"
    rsync -a --exclude=.git --exclude=.github --exclude=ci --exclude=docs --exclude=legacy --exclude=patches --exclude=dist "$WORKSPACE/" "$device_path/"
    df -h .
}

build_recovery() {
    cd "$BUILD_DIR"
    export ALLOW_MISSING_DEPENDENCIES=true
    export LC_ALL=C
    export USE_CCACHE=0
    export BUILD_USERNAME=fuzailmansuri
    export BUILD_HOSTNAME=github-actions
    source build/envsetup.sh
    lunch "$(read_config lunch)"
    m -j4 libtar
    m -j4 adbd recoveryimage
}

package_recovery() {
    cd "$BUILD_DIR"
    local product_out
    product_out=out/target/product/Asteroids
    test -s "$product_out/recovery.img"
    cp "$product_out/recovery.img" "$DIST/recovery.img"
    python3 external/avb/avbtool.py verify_image --image "$DIST/recovery.img" --key external/avb/test/data/testkey_rsa4096.pem
    mkdir -p "$RUNNER_TEMP/recovery-unpacked"
    python3 system/tools/mkbootimg/unpack_bootimg.py --boot_img "$DIST/recovery.img" --out "$RUNNER_TEMP/recovery-unpacked" > "$DIST/image-header.txt"
    lz4 --decompress --stdout "$RUNNER_TEMP/recovery-unpacked/ramdisk" | cpio --list > "$DIST/ramdisk-files.txt"
    python3 "$WORKSPACE/ci/check.py" --image "$DIST/recovery.img" --ramdisk-list "$DIST/ramdisk-files.txt"
    python3 - "$WORKSPACE" "$DIST" <<'PY'
import json
import os
from pathlib import Path
import sys

workspace, output = map(Path, sys.argv[1:])
config = json.loads((workspace / "ci/source.json").read_text())
config.update(device_tree_commit=os.environ["GITHUB_SHA"], run_url=os.environ["GITHUB_SERVER_URL"] + "/" + os.environ["GITHUB_REPOSITORY"] + "/actions/runs/" + os.environ["GITHUB_RUN_ID"], device_tested=False)
(output / "build-info.json").write_text(json.dumps(config, indent=2) + "\n")
PY
    cp "$WORKSPACE/patches/twrp-14.1-compat.patch" "$DIST/"
    cp "$WORKSPACE/patches/twrp-14.1-fscrypt-compat.patch" "$DIST/"
    cp "$WORKSPACE/patches/twrp-14.1-fbe-compat.patch" "$DIST/"
    cp "$WORKSPACE/patches/twrp-14.1-hsf.patch" "$DIST/"
    cp "$WORKSPACE/patches/twrp-14.1-vendor-compat.patch" "$DIST/"
}

case "$1" in
    sync) sync_sources ;;
    build) build_recovery ;;
    package) package_recovery ;;
    *) echo "Expected sync, build, or package" >&2; exit 2 ;;
esac
