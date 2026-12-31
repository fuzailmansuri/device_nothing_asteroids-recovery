# Temporary agent handoff: Asteroids TWRP

Updated: 2027-01-01. This is a handoff, not a successful-build report.
Remove this temporary file once its useful context has been retained elsewhere.
The owner plans to handle `AGENTS.md` separately from a phone-based agent.

## Start here

- Repository: `fuzailmansuri/device_nothing_asteroids-recovery`.
- Working and default branch: `twrp_14.1`, not `fox_14.1`.
- Real GitHub fork of `HanahakiClover/device_nothing_asteroids-recovery`.
- Upstream base: `b5764fc81618447b60a940e998dcc23eb696d1d3`, from `fox_14.1`.
- Last CI-tested state: `b4413840b262fb961259efa237fe029dc666f2eb`; the libtar
  link succeeded, but recovery compilation hit obsolete userdata FDE calls.
- Goal: a proper TWRP adaptation and working GitHub Actions build for Nothing
  Phone (3a) / Pro, retaining the upstream author's work and attribution.
- **No successful TWRP build, recovery artifact, flash, or boot test yet.**
- The owner subsequently requested fixing the error and running it on CI.

First read `docs/TWRP_ADAPTATION.md`, `BoardConfig.mk`, `twrp_Asteroids.mk`,
`twrp.mk`, `ci/source.json`, `ci/build.sh`, `.github/workflows/twrp.yml`, and
`patches/twrp-14.1-compat.patch`, `patches/twrp-14.1-vendor-compat.patch`, and
`ci/check_kernel_make.py`.

## Latest failure: removed userdata FDE APIs

Run: https://github.com/fuzailmansuri/device_nothing_asteroids-recovery/actions/runs/53003461752

The early libtar build completed (5165/5165), confirming the previous link
fix. Full recovery compilation then failed at 19112/21582 because the pinned
TeamWin sources still call set_partition_data, cryptfs_check_footer,
cryptfs_get_password_type, delete_crypto_blk_dev, and cryptfs_check_passwd,
although Android 14.1 vold no longer declares those userdata FDE APIs.

The separate twrp-14.1-fbe-compat.patch removes unsupported FDE fallbacks
without disabling the existing FBE paths or providing success stubs. It also
fixes metadata mounting: the sixth vold argument is zoned_device, not the
fstab path; an empty zoned device and the optional fstab now occupy arguments
six and seven respectively. The encryption/format flags remain false.

Local checks apply all three recovery patches to clean pinned sources,
compare recovery callers with vold, reject reintroduced FDE calls and
misplaced metadata arguments, and compile/run the actual Decrypt_Device
control flow in three feature configurations using host stubs. These tests
do not exercise Android services, actual keys, or a device. CI must still
complete the full Android build and image validation.

The owner explicitly skipped HSF. Do not add the separate HSF work to this
build-failure fix. No flash or reboot is authorized by the CI request.

## Previous failure: missing libvold link providers

Run: https://github.com/fuzailmansuri/device_nothing_asteroids-recovery/actions/runs/52998580798

The fscrypt compatibility fix compiled successfully. The early libtar build
then failed at linking libtar.so (5111/5115), not at fscrypt compilation:
NetlinkEvent::dump/findParam, async_safe_format_log, and
android::hal::BootControlClient::WaitForService were unresolved. Only
diagnostic artifact TWRP-logs-8 was produced; this is not an image build.

Android 14 vold's defaults declare the providers as shared libsysutils and
libboot_control_client, plus static libasync_safe. TWRP's Make consumer lists
did not carry these libvold dependencies through to the final link. The
compatibility patch now adds them to libtar and to recovery (which already
linked libboot_control_client). Source checks guard both consumers against
these omissions and compare linkage types with the pinned vold defaults.
The real early libtar link remains the CI verification gate. No undefined
symbol suppression, encryption changes, or missing-library stubs are used.

Next: validate the follow-up CI run through the full image and packaging.
Keep the separate HSF port out of this build-failure fix. Its scratch
generator is unfinished and has not been applied to the device repository.

## Previous failure: libtar/vold fscrypt API mismatch

Run: https://github.com/fuzailmansuri/device_nothing_asteroids-recovery/actions/runs/52988782956

This run passed graph generation and reached actual compilation (20411/25720).
The first failed target was libtar's block.o, followed by append.o: libtar
used a dynamic fscrypt_policy wrapper and get_policy helpers absent from the
synced vold header. This is separate from the now-resolved AIDL module names.
Only diagnostic artifact TWRP-logs-7 exists; no recovery image was produced.

The fscrypt patch reverses only the five libtar files changed by upstream
97b849918cf578eec5419de6a8061f11164527af, restoring the typed v1/v2 API that
this Android 14.1 vold actually provides. Existing later ENOKEY handling and
copyright headers remain. No vold implementation, encryption algorithm, or
device setting is changed; FBE remains enabled. ci/source.json now pins vold
to the exact revision used in the failed run. Source checks cover these API
types/helpers, and the build compiles libtar before the complete recovery.

Next: validate the follow-up CI build. Static API checks do not prove that
the full image builds or that decryption works on the owner's newer ROM.
The owner also requested reviewing smrth097/android_bootable_recovery_fox's
fox_16.0_hsf high-speed-flash commits for a separate TWRP-compatible port.
They are not included by the fscrypt fix. Do not silently import OrangeFox
runtime hooks or destructive super-partition fallbacks.

## Previous failure: AIDL dependency names

Run: https://github.com/fuzailmansuri/device_nothing_asteroids-recovery/actions/runs/52982346333

This run passed preflight, source sync, the vendor Make regression check, and
Android Make graph generation. The previous kernel.mk error is resolved. Ninja
then stopped before device compilation because libtar requested the missing
`android.security.apc-ndk_platform.so.toc` library. Diagnostic artifact:
`TWRP-logs-6`. There is still no recovery artifact or hardware validation.

The recovery and libtar Makefiles referenced obsolete `-ndk_platform` modules
and Keystore2 V1, while the synced vold uses `-ndk` and Keystore2 V4. The
recovery compatibility patch now aligns all seven references in both files.
FBE remains enabled; no encryption implementation or key-handling behavior
is changed. `ci/check.py --source-tree BUILD_DIR` compares both consumers
against the actual synced vold dependencies before the Android build. The
resolved source manifest is now retained with failed-build diagnostics too.

Next: monitor the follow-up CI build, inspect any new first fatal error, and
do not mistake dependency-name validation for successful compilation or FBE
decryption. The owner has authorized fixing the build and running CI.

## Earlier vendor Make failure and fix

Run: https://github.com/fuzailmansuri/device_nothing_asteroids-recovery/actions/runs/52976664314

This run tested `77c89fc` and failed on 2026-12-31. Preflight, runner setup,
source sync, and application of the recovery compatibility patch succeeded.
The build then failed while generating the Make build graph:

```text
[ 99% 1216/1217] finishing legacy Make module parsing ...
In file included from build/make/core/main.mk:1469:
In file included from build/make/core/Makefile:7730:
vendor/twrp/build/tasks/kernel.mk:594: error: commands commence before first target.
14:09:36 ckati failed with: exit status 1
```

That 99% is **Make module parsing**, not a nearly completed recovery image.
The preceding license-metadata messages are warnings, not this fatal error.
The cause is now diagnosed: the pinned vendor Makefile places the prebuilt
module depmod recipe before the kernel-copy target declaration. With both
`TARGET_PREBUILT_KERNEL` and `TW_LOAD_VENDOR_MODULES` enabled, that recipe
has no target. The vendor compatibility patch moves the target declaration
above the recipe and adds the depmod host-tool prerequisite. Module loading
remains enabled, and no device kernel/blob or original header is replaced.

`ci/check_kernel_make.py` reproduced the original line-594 failure against
the full, exact pinned upstream Makefile using GNU Make. After patching, both
the module-enabled and module-disabled dry runs passed, including checks for
the kernel-copy recipe and depmod prerequisite ordering. The check now runs
after applying the vendor patch during source sync. Static tree/attribution,
shell syntax, and actionlint checks also passed locally. Run `52982346333`
subsequently confirmed the vendor fix passes Android Make graph generation,
but failed later at the unrelated AIDL dependency described above.

Only diagnostic artifact `TWRP-logs-5` was uploaded. Image packaging and release
were skipped. Logs have limited retention; retrieve them before they expire:

```sh
gh run view 52976664314 --repo fuzailmansuri/device_nothing_asteroids-recovery --log-failed
gh run download 52976664314 --repo fuzailmansuri/device_nothing_asteroids-recovery --name TWRP-logs-5 --dir ../twrp-run-52976664314
```

### Next engineering steps

1. Monitor the CI run for the AIDL dependency follow-up. The starting vendor
   revision remains `1b4b1ff73617ff690ea525e1e1955ae9be603cbf`, followed by
   the explicit patch. Read the patched rules, not a different upstream tip.
2. Verify source sync runs the Make regression check and the Android build
   gets past the previous kernel.mk failure. Local GNU Make tests are not a
   substitute for Android ckati and a complete build.
3. Capture the first actual fatal error if another stage fails, rather than
   stacking speculative workarounds or disabling vendor module support.
4. Only after a complete build passes image checks should device testing be
   planned with the owner. Build success alone does not establish bootability.

## Previous failure: fixed, but not a complete build validation

Run `52973649064` failed during lunch/dumpvars with:

```text
Should not set BOARD_EXCLUDE_KERNEL_FROM_RECOVERY_IMAGE if not building recovery image.
```

The adaptation had introduced `TARGET_NO_KERNEL := true`. That disabled the
dedicated recovery-image selection path in the synced build system. It was
removed, and the original upstream declaration restored:

```make
TARGET_PREBUILT_KERNEL        := $(DEVICE_PATH)/prebuilt/kernel
BOARD_EXCLUDE_KERNEL_FROM_RECOVERY_IMAGE := true
```

The existing upstream `prebuilt/kernel` is unchanged. A focused GNU Make test
of the relevant recovery-selection logic passed with this configuration and
reproduced the old failure with `TARGET_NO_KERNEL=true`. The latest CI run also
progressed past lunch to the different kernel.mk error above. Neither result
proves the entire TWRP build works.

The earlier Device Asteroids not found / TeamWin roomservice lookup was
secondary to dumpvars failing, not proof that the device tree was missing.

## Adaptation already present

- Product: `twrp_Asteroids`; lunch: `twrp_Asteroids-ap2a-eng`. Keep the case of
  `PRODUCT_DEVICE := Asteroids` and path `device/nothing/Asteroids`.
- Native TWRP flags are included from `BoardConfig.mk`; active OrangeFox
  configuration is no longer inherited.
- Fstab and vendor-property paths are explicitly wired. Dedicated recovery
  uses boot header v4, a 100 MiB limit, LZ4, and no embedded kernel. It is not
  configured as recovery-as-boot or recovery-in-vendor_boot.
- The recovery compatibility patch changes slot switching to Android's
  `BootControlClient::WaitForService()` / `SetActiveBootSlot()`, allowing the
  stock AIDL boot HAL. Failed calls do not falsely update the displayed slot.
  Competing HIDL boot-service packages were removed. Full compilation and
  runtime behavior of this patch remain unverified.
- AIDL haptics flags are already supported by the pinned vendor/twrp shared
  defaults. Do not re-add the previously considered duplicate CFLAGS patch.
- `TW_LOAD_VENDOR_BOOT_MODULES := true` is enabled. The inherited module list
  includes the QCOM DSP modules, `focaltech_fts.ko`, and `hapticdrv.ko`; this
  adaptation does not build new vendor drivers.
- Removed stale fingerprint, platform-version, and far-future security-date
  overrides. No boot-state or attestation claims were added.
- `android-info.txt` must retain exactly:

  ```text
  require board=Asteroids|asteroids|pineapple
  ```

Original OrangeFox-only files are retained in `legacy/orangefox/`, including
`fox.mk`, disabled `vendorsetup.sh`, and disabled pre/post-flash hooks. They
are not copied into recovery. Their original contents and copyright headers
were preserved. Do not reactivate the archived security-patch reset hook.

## Device evidence and untested areas

Read-only ADB inspection of the owner's A059 established:

- Dedicated `recovery_a` / `recovery_b` partitions exist; `recovery_a` size is
  104857600 bytes. Both installed recovery headers are v4 with kernel size 0
  and header size 1584. The installed boot kernel remains separate.
- `vendor_boot_a` has vendor-boot header v4 and 4096-byte pages.
- `adsp_loader_dlkm.ko`, `focaltech_fts.ko`, and `hapticdrv.ko` exist under
  `/vendor_dlkm/lib/modules/`.
- The connected ROM uses f2fs for `/data` and `/metadata` and is newer than
  the firmware environment from which this recovery tree originated.

FBE decryption on the current ROM, touch, display, haptics, USB/ADB/MTP,
fastbootd, slot switching, backup/restore, and installation are **not tested**
with this adaptation. Do not promise decryption works on newer firmware.
No recovery flashing or rebooting was performed for this work.

## CI behavior and validation

`ci/source.json` records the manifest, recovery, vendor/twrp, repo-launcher,
and upstream-base revisions. The full resolved manifest is exported after
sync. Not every project is independently pinned by this device repository.

- Workflow: `.github/workflows/twrp.yml`; GitHub-hosted Ubuntu 22.04.
- Pushes to `twrp_14.1` build; pull requests run preflight only. Manual builds
  are available. There is no self-hosted runner or source/ccache setup here.
- Each fresh hosted runner syncs sources again. Caching / a persistent Linux
  runner was discussed but not implemented. Do not install or provision one
  without agreement on a host.
- Runner preparation deletes selected toolchains only on that ephemeral CI
  machine and creates swap. Do not execute that cleanup on a personal host.
- `ci/build.sh sync` verifies downloads/revisions, applies the three patches,
  and copies the tree. `build` first links `m -j4 libtar`, then runs
  `m -j4 adbd recoveryimage`. `package` checks
  AVB with the configured test key, header/size, and required ramdisk files.
- `ALLOW_MISSING_DEPENDENCIES=true` is currently set. A passed static check
  is not evidence all runtime dependencies exist.
- Successful images are Actions artifacts. Releases require an explicit
  manual `publish_release=true` and are marked untested prereleases.
- Concurrent runs on the same branch cancel older runs. Image artifacts are
  retained 14 days and diagnostics 7 days.

Static checks, from this repository with its upstream base available:

```sh
git fetch --no-tags --depth=1 https://github.com/HanahakiClover/device_nothing_asteroids-recovery.git b5764fc81618447b60a940e998dcc23eb696d1d3
python3 ci/check.py
bash -n ci/build.sh
bash -n recovery/root/system/bin/runatboot.sh
git diff --check
```

`ci/check.py` checks configuration, original attribution, archived files,
prebuilt gzip/ARM64 magic, XML, and ELF architecture. Its optional image checks
run during packaging. Workflow actionlint and shell syntax had passed locally;
there is no local full AOSP build. The original workstation is Windows without
a configured Linux build environment.

After reviewing and pushing an actual fix, either use its push-triggered run
or, if necessary, dispatch a build without publishing:

```sh
gh workflow run twrp.yml --repo fuzailmansuri/device_nothing_asteroids-recovery --ref twrp_14.1 -f publish_release=false
```

Do not start a duplicate manual run while the push-triggered run is active.

## Attribution and history requirements from the owner

- Preserve HanahakiClover's original copyrights, licenses, credits, authorship,
  and upstream history. Keep GitHub's actual fork relationship.
- Existing custom commits are `88a5164` (TWRP adaptation, including README)
  and `77c89fc` (CI). The adaptation must remain distinct from CI.
- The owner requested all existing README changes be consolidated in one
  commit. That is currently satisfied; do not create another README-only
  cleanup or rewrite history just for this handoff.
- The README already says this is a fork of the upstream repository. Do not
  replace upstream notices with the fork maintainer's name.
- Leave the unrelated `6.1-legacy` branch alone. Avoid new force-pushes,
  branch/tag deletion, or unrelated changes without an explicit request.

## Separate context: kernel and supplied ZIP

Do not confuse this failing recovery workflow with the separate kernel repo:
`fuzailmansuri/android_kernel_nothing_sm7635`, branch `Candy-CLO`. Its run
`52961097851` succeeded at `56595e70627bb0881a66df396d2cc84105746672`, and that
kernel was observed booted on the owner's phone. It uses upstream KernelSU
and SUSFS 2.4.0; BRENE is not baked into the kernel. Its Google Android Clang
toolchain is not a Qualcomm CLO compiler, despite the CLO-based kernel source.
Do not change that working repository to fix the recovery Make error.

The owner supplied a local `pixelos-patches-for-llm.zip` immediately before
requesting this handoff. It contains ROM/device/framework/kernel patches plus
`LLM_README.md` and `MANIFEST.txt`. Only entry names were inspected: nothing
was extracted, applied, executed, committed, or uploaded. Its README/manifest
contents have not been reviewed. It is not available in this repository; ask
the owner to provide it to the next agent if needed. Do not assume those ROM
patches are relevant to this recovery failure or apply them wholesale.

The owner asked not to use the old local skills. Keep subsequent work
evidence-driven, preserve credits, report actual errors, and clearly distinguish
static checks, successful compilation, and hardware testing.
