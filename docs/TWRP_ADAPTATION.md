# TWRP adaptation, 2027-01-01

## Provenance

This repository remains a GitHub fork of
HanahakiClover/device_nothing_asteroids-recovery, based on upstream commit
b5764fc81618447b60a940e998dcc23eb696d1d3. Original copyright and license
headers, authorship, credits, and Git history are preserved. CI checks the
headers against that upstream revision, including renamed and archived files.

## Conversion

- The product and lunch target use twrp_Asteroids. The device path remains
  device/nothing/Asteroids; the fork branch is twrp_14.1.
- OrangeFox configuration and unused runtime hooks are archived byte-for-byte
  in legacy/orangefox, not included in recovery. No original headers are replaced.
- Native TWRP board flags are included from BoardConfig, vendor properties and
  the recovery fstab are wired explicitly, and native AIDL haptics settings remain.
- The dedicated recovery partition was read as 104857600 bytes on the connected
  A059. The image is kernel-less, uses boot header v4 and LZ4, and retains the
  installed boot kernel rather than building a replacement boot image.
- Native slot switching uses Android's BootControlClient to support the stock
  AIDL boot service, rather than a HIDL-only client. Failed HAL operations no
  longer update TWRP's displayed active slot. Competing HIDL boot services are
  not requested. The patch does not modify existing source copyright headers.
- Module loading includes installed vendor_boot modules. No firmware blobs,
  userdata, metadata, or installed device partitions are rewritten by CI.
- The pinned vendor/twrp kernel-copy rule has its depmod recipe before its
  target declaration. A separate vendor compatibility patch attaches the
  recipe to the kernel-copy target and adds the depmod host-tool prerequisite.
  CI checks the actual patched Makefile with vendor module loading enabled
  and disabled before starting the Android build.
- Recovery and libtar use the Android 14 NDK AIDL module names, including
  Keystore2 V4, matching the synced vold dependencies. Source-sync checks
  reject stale ndk_platform names and mismatched Keystore2 versions without
  disabling FBE support.
- libtar's dynamic-policy callers are incompatible with Android 14.1 vold's
  typed policy API. The fscrypt compatibility patch reverses only the five
  libtar files from TeamWin commit 97b849918cf578eec5419de6a8061f11164527af,
  restoring that API's upstream v1/v2 callers without replacing vold, disabling
  FBE, or changing encryption algorithms. The existing ENOKEY handling remains.
  vold is pinned, source checks reject unsupported helpers, and CI compiles
  libtar before the full image so this dependency fails earlier.
- Both Make consumers of static libvold explicitly link libsysutils and
  libboot_control_client as shared libraries and libasync_safe as a static
  library. Android 14 vold uses these for NetlinkEvent, BootControlClient,
  and async_safe_format_log; the old TWRP Make lists omitted these providers.
  Source checks guard the declarations and the early libtar build tests
  actual linkage. Undefined-symbol checks remain enabled.
- Android 14.1 removed the legacy userdata FDE implementation but retained
  stale recovery callers. The FBE compatibility patch removes those callers
  and rejects unsupported FDE explicitly while retaining existing FBE paths.
  Metadata mounting passes an empty zoned-device argument and the optional
  additional fstab as argument seven, matching the pinned vold declaration.
  Source guards and host-compiled control-flow tests run before the Android
  build; they are not proof of working on-device decryption.
- Old hard-coded build fingerprint and security-date overrides are not carried
  into the active TWRP configuration. No boot-state or attestation claims are added.
- The requested board identifiers are Asteroids, asteroids, and pineapple.

## CI and publication

The workflow performs preflight checks, syncs pinned manifest/recovery/vendor
revisions, checks patch applicability, builds adbd plus recoveryimage, and
validates image size, header, AVB footer, and required ramdisk files. Downloads
and logs appear in the Actions run. A manual Publish release checkbox optionally
attaches a successful build as an explicitly untested GitHub prerelease.
Push builds do not create tags or releases. Pull requests run preflight only.

A successful build is not a device test. In particular, FBE decryption on newer
vendor firmware, haptics, touch, MTP, ADB, fastbootd, slot switching, backups,
and installation must be checked on hardware with a known-good recovery and
backups available. Nothing is flashed or rebooted automatically.
