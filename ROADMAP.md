# Suspend and resume for nds-bootstrap

Goal: a launcher can start an SD-backed DS title on DSi or DSi XL, suspend it, and resume it after a power cycle using another launcher. No Porchlight menu installation should be needed. The regular loader stays usable without the feature. This branch is experimental and independent of the upstream teams.

## Milestones

1. **Build baselines — complete.** The development branch starts at upstream 920e026e. Unmodified retail and homebrew nightly builds succeeded. The [Porchlight Beta 5 loader](https://github.com/KOStudiosLLC/Porchlight/tree/e2ac2264f0bf291596eede30502fa47761cd1194/source/loader) uses 3791a9e6 as its base, 78 commits earlier. Reconstructed 1,437 inputs from that commit and verified them against the published manifest. Rebuilt the reference loader and homehop.bin.
2. **Discover sessions — implemented and host tested.** The retail loader accepts LIST. A C API lets other launchers inspect seven HOP5 files without writing them. Both modified nightly targets compile. Device display and mount behavior are untested.
3. **Isolate the runtime — prototype.** Build the pinned engine with the hardware stand-in guest instead of the Porchlight menu. Check START and RESUME requests before slot selection. Provision a disposable FAT32 image independently. Verify one in-game pause, memory restoration, sound, both screens and input on DSi. Check what happens when a title cannot suspend. The diagnostic guest is temporary.
4. **Prove persistent restoration — open.** Use a backed-up save and a fixed build. Suspend at a repeatable point, power down, restart with a matching request from a second frontend and verify ordinary saves afterwards. Test rejection of changed save bytes, moved files, interrupted writes, stale build, fragmented allocation, full storage and repeated resume. Never silently replace a requested restore with a fresh launch. Keep a recovery path for abandoned RUNS records.
5. **Integrate with current upstream — open.** Port the validated components behind an optional build flag. Review the 78 intervening commits against ARM7/ARM9 memory maps, card engines, reset paths and per-game fixes. Replace the test guest with a minimal in-game menu. Move allocation into the loader with FAT chain checks, no overwrite of existing slots, and clear failure status. Test the normal path with no extra files or configuration.
6. **Launcher interoperability — open.** Publish a versioned capabilities query, opaque session IDs tied to a generation, stable status codes and explicit discard confirmation. Test two unrelated launchers. Expose multiple sessions only after the single-session recovery tests pass. Investigate CTR TWL mode, flashcards and DSiWare separately.

## Results on 2027-01-01

- Baseline retail 1,699,840 bytes. Retail with LIST 1,700,864 bytes. The homebrew build was 516,608 bytes in both runs.
- Five catalogue tests passed with synthetic HOP5 metadata. The stamp fixture and refusal field offset were cross-checked with the original C definitions. The dispatch test exercised the actual handler with host stubs for seven cases.
- The lab built a 2,150,400-byte loader, a 3,716-byte test guest and a 32,768-byte homehop.bin. A temporary partitioned FAT32 image passed byte readback and single-extent checks for all three plus seven 6,946,816-byte session files. No real title ran. No capture, power-off or restore result is claimed.

## Build and test

Run from a full checkout in Linux with Git, Python 3.9+, GCC with static libc, Docker with linux/amd64 support and mtools. The scripts use the devkitPro image digest shared by the reference build and upstream's 20241104 toolchain. Build containers have networking disabled. The reference scripts execute code from the specified source archive. Use the pinned archive below.

```sh
python3 -B tools/suspend/test_catalog.py -v
python3 -B tools/suspend/test_request.py
bash tools/suspend/build.sh
curl -fL https://codeload.github.com/KOStudiosLLC/Porchlight/tar.gz/e2ac2264f0bf291596eede30502fa47761cd1194 -o porchlight.tar.gz
python3 -B tools/suspend/reference.py porchlight.tar.gz
python3 -B tools/suspend/reference.py porchlight.tar.gz --lab
```

The normal build reads the **Git index**, so stage intended changes first. Use `--keep` for local nightly binaries. The reference build reads the archive and historical Git objects. The lab additionally reads the working tree's catalogue files and adapter. Use `--lab --keep-image` only for a new emulator fixture in bin/suspend-lab.img. No script writes to a physical SD device. The image contains no game, save, launcher or INI. It is not a bootable DSi installation.

## What runs where

| Build | Entry point | Current behavior |
| --- | --- | --- |
| Standard retail fork | SUSPEND_ACTION absent or OFF | Normal game launch |
| Standard retail fork | SUSPEND_ACTION=LIST | Displays metadata and stops before opening the game. Clear the key before a normal launch. Other nonempty actions are refused. |
| Launcher source integration | [suspend_catalog.h](retail/arm9/include/suspend_catalog.h) and [suspend_catalog.c](retail/arm9/source/suspend_catalog.c) | Read-only inspection by file path or slot 1–7. Waiting is a metadata state. It does not certify compatibility. |
| Lab only | START or RESUME with NDS_PATH, SAV_PATH and QUIT_PATH | Single-session experiment on a fresh SD image, using the older reference engine. No supported end-user restore path yet. |

The reader checks file size, HOP5 signature, lifecycle state, completed-sector count, bounded paths and metadata stamp. Restoring also requires checking the actual game, save, engine, file allocation and machine state. Keep test images separate from real sessions. The lab isolates the frontend, but the reference engine still contains TWiLight-specific optional settings and fallback paths.

## Provenance

The format and stamp follow [home_hop.h](https://github.com/KOStudiosLLC/Porchlight/blob/e2ac2264f0bf291596eede30502fa47761cd1194/source/loader/retail/common/include/home_hop.h) and [hoprule.h](https://github.com/KOStudiosLLC/Porchlight/blob/e2ac2264f0bf291596eede30502fa47761cd1194/source/loader/retail/homehop/source/hoprule.h) by KO Studios, GPLv3. Retain component notices. The reference loader is built in temporary storage. Its source and assets are not vendored here. This fork uses AI-assisted development. See [upstream guidelines](AI-GUIDELINES.md) before considering any upstream submission.
