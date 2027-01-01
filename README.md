# TWRP for Nothing Phone (3a) / Pro

Recovery tree for the Nothing Phone (3a), codenamed `asteroids`.

This is a fork of
[HanahakiClover/device_nothing_asteroids-recovery](https://github.com/HanahakiClover/device_nothing_asteroids-recovery),
adapted for TWRP and maintained by fuzailmansuri.
The branch is `twrp_14.1`; its build product is `twrp_Asteroids`.


## Information

Device                  | Nothing Phone (3a) / Pro
:-----------------------|:-------------------------------------------
SoC                     | Qualcomm Snapdragon® 7s Gen 3 (SM7635)
Board                   | `volcano`
CPU                     | Octa-core (1x2.5 GHz Cortex-A720 & 3x2.4 GHz Cortex-A720 & 4x1.8 GHz Cortex-A520)
GPU                     | Adreno 810
Memory                  | 8/12 GB RAM
Shipped Android version | Android 15 (Nothing OS 3.0)
Storage                 | 128/256 GB UFS 2.2
Micro SD                | None
Battery                 | Non-removable 5000 mAh
Dimensions              | 163.5 x 77.5 x 8.4 mm
Display                 | 6.77" AMOLED, 120hz

Recovery        | Team Win Recovery Project (unofficial)
:---------------|:-------------------
Manifest used   | `twrp-14.1`

## CI and validation

Run **Actions > Build TWRP > Run workflow**, selecting `twrp_14.1`.
Pushes to this branch also build; pull requests run preflight checks only.
The output is a dedicated-partition `recovery.img`, its SHA-256 checksum,
build provenance, a resolved source manifest, and diagnostic logs.
CI never flashes a phone or wipes data. Push builds do not publish releases;
select the manual Publish release checkbox to attach a successful image as
an explicitly untested prerelease.

The connected A059 reports a 104857600-byte recovery partition, matching
this tree. This is a kernel-less recovery image that uses the installed
boot kernel and loads device modules from the installed vendor images.
The original prebuilt kernel remains in history and the tree for attribution,
but is not substituted for the device's installed kernel.

A passing build is not proof of boot, touchscreen, USB, slot-switching,
decryption, or flashing support. The inherited checklist below describes
the upstream OrangeFox build, **not validated TWRP results**. Do not treat
this adaptation as device-tested until those checks are repeated.

OrangeFox-only configurations and hooks are retained unmodified under
`legacy/orangefox/`, excluded from TWRP builds. Original license headers
are retained in active files too. The source patch adapts native AIDL boot
control; native AIDL haptics settings are retained. Base revisions are recorded in
`ci/source.json`. See `docs/TWRP_ADAPTATION.md` for the conversion details.

## Upstream OrangeFox checklist (not TWRP validation)

### Functionality

- [x] Installing and flashing images
    - [x] .zip files
    - [x] .img files
- [x] Backup and restore
    - [x] To external/removable devices (e.g. OTG device)
- [x] Built-in features work normally
    - [x] ADB
        - [x] Sideload
    - [x] FastbootD
    - [x] Screen and brightnesss
    - [x] Touchscreen
    - [x] MTP
    - [x] Filesystem/Mounts
    - [x] Slot switch
    - [x] Haptics
- [x] Settings persistence
- [x] Data decryption
    - [x] Without a password
    - [x] With a password

### Advanced functionality

- [x] Recovery password protection
- [x] Flashlight
- [x] Changing themes and splash after reboot

> [!NOTE]
> This functionality list was adapted from the [Maintainership requirements](https://wiki.orangefox.tech/en/dev/maintainerships#test-suite) of OrangeFox in the Test Suite section, and [chickendrop89](https://github.com/chickendrop89)'s [device tree](https://github.com/chickendrop89/device_xiaomi_amethyst-recovery) README.md file

## Building

> [!NOTE]
> Use the [TWRP minimal AOSP manifest](https://github.com/minimal-manifest-twrp/platform_manifest_twrp_aosp/tree/twrp-14.1).

After syncing the manifest, place this tree at `device/nothing/Asteroids`,
apply `patches/twrp-14.1-compat.patch` to `bootable/recovery`, then build:

```
export ALLOW_MISSING_DEPENDENCIES=true
source build/envsetup.sh
lunch twrp_Asteroids-ap2a-eng
m -j4 adbd recoveryimage
```
 
## Credits

- [HanahakiClover](https://github.com/HanahakiClover), upstream device-tree author and maintainer.
- TeamWin and the OrangeFox contributors.

- The countless device trees I took inspiration from.
- [chickendrop89](https://github.com/chickendrop89)'s [device tree](https://github.com/chickendrop89/device_xiaomi_amethyst-recovery) for the Xiaomi Redmi Note _14 Pro+_ 5G, which has the same board and processor as the Nothing Phone (3a)
- [ROM dumps](https://dumps.tadiphone.dev/dumps/nothing/asteroids/-/tree/qssi_64-user-16-BQ2A.250721.001-BP2A.250605.031.A3-2511181551-release-keys?ref_type=heads) from the Nothing Phone (3a), which I took some files from in order to make this device tree.
- [MrYacha](https://gitlab.com/MrYacha)'s original tree which I forked to continue his work.
- The [OrangeFox discord server](https://discord.gg/GpYTArw22N) which helped me through some of the hard work and gave tips.
- [Samarth (smrth097)](https://github.com/smrth097) for the High-Speed Flash (HSF) recovery implementation ([`android_bootable_recovery_fox`](https://github.com/smrth097/android_bootable_recovery_fox)) and `otaripper` integration ([`device-nothing-frogger-recovery`](https://gitlab.com/smrth097/device-nothing-frogger-recovery/-/commit/a994450517927e3a5f611c749c4ded5d7960afaf)), building on [`khargosxh18/android_bootable_recovery_fox`](https://github.com/khargosxh18/android_bootable_recovery_fox) and [`Sanjis-Android-Playground/device_xiaomi_alioth_recovery`](https://github.com/Sanjis-Android-Playground/device_xiaomi_alioth_recovery) (`otaripper` prebuilt).


