# Development handoff

Last reviewed: **2026-11-24**. This file records a dated snapshot; check GitHub,
the device and local manifests before assuming a build is installed or published.
Stable project rules live in [AGENTS.md](../AGENTS.md), not in this snapshot.

## v0.8.1 sync progress (2026-12-30, `sync/v0.8.1`)

- BananaLinux pin is `c2d91a2ccc60c0635d1de1171a0ef874fece658b` (v0.8.1) on `Bananalinux/BananaLinux`; Buildroot stays `2026.02.3`. `VERSION`/`RELEASE` bumped to `0.1.0-alpha.62` with `BUILD = alpha62` for the branch-only CI firmware build (not a tagged public release). Commits through `44347a4` cover sync plan stages 1-4. `make clean-source && make prepare` applies all 7 patches with zero rejects.
- Phase 5 partial work on this branch (not yet a completed stage 5):
  - Fixed `post-build.sh` raw `cat` of upstream `systems.conf` + `systems-extra.conf`, which produced 5 duplicate sections (`3ds`, `psp`, `dreamcast`, `mastersystem`, `amstradcpc`) with upstream's Pocket Native (`run-3ds`) and RG DS Mali-only `run-easy` defaults first. That broke strict `configparser` in `check-image.py` and duplicated shelves. `merge-systems.py` now merges per section/key cleanly; defaults `ra_frontend = retroarch` (BananaFront is not built for Duo and its recipe uses `-mcpu=cortex-a55`).
  - Extended `run-retroarch-duolite` (append-only, user `retroarch.cfg` untouched): applies `ra-coreopts` colour options, GBA shared save folder via `gba-seed`, `ra_vsync`/`ra_audio_latency`/`ra_scale` in temporary config, and surfaces `run-retroarch: error: ...` from `retroarch.log` on nonzero exit for `banana-ui`'s `game.log` display.
- Verified on host: `make clean-source && make prepare` and every `Makefile` `test` recipe item pass in a Debian bookworm aarch64 Linux container (`tests/test-core-allowlist.py` added); `post-build.sh` plus `check-native-root.py` pass on a test target root with Duo runs preserved after merge.
- Cortex-A73 / LSE rebuild work (user requested BananaFront and more software):
  - `duolite.mk` overrides `BANANAFRONT_BUILD_CMDS` (`A55_CFLAGS` = `-mcpu=cortex-a73 -mno-outline-atomics`) and `LIBRETRO_DOSBOX_PURE_BUILD_CMDS` (`MAKE_CPUFLAGS` = `-mcpu=cortex-a73 -mno-outline-atomics`); upstream BananaDS Cortex-A55 override remains. BananaFront and `BR2_PACKAGE_LIBRETRO_DOSBOX_PURE` are now enabled in `banana_duolite_defconfig`; `ra_frontend` default is `auto`.
  - Patch `0012-duolite-bananafront.patch`: on Duo, BananaFront uses the unrotated 1280x960 bottom panel (Duo's top panel is portrait-native and rotated in software by banana-ui; BananaFront's KMS backend does not rotate output and resets plane rotation). Non-lease `run-bananafront` also defaults `MON` to `1` on Duo.
  - `check-image.py` now checks `core_names` including `dosbox_pure`, `bananafront` ARM64 ELF, `ra_frontend = auto`, and zero LSE atomics in all 20 cores + BananaFront via cross `objdump` (`lse_re`).
  - Verified in Buildroot (out-of-tree Docker volumes `duolite-br-*`): both packages compiled with the exact Cortex-A73 flags; `bananafront` (98,876 instructions) and `dosbox_pure_libretro.so` (455,902 instructions) have **0** LSE instructions. With the target `ld-linux-aarch64.so.1` loader, `bananafront --help` printed usage (exit 2) and `dosbox_pure_libretro.so` loaded via `dlopen(RTLD_NOW)` returning `retro_api_version() == 1`. All host test items pass.
  - LSE scanner note: `-mcpu=cortex-a55` (ARMv8.2) emits inline `ldaddal`; `-moutline-atomics` pulls in libgcc `__aarch64_*` helpers with guarded LSE. Both are excluded here so binaries contain no LSE instructions at all. Positive/negative control verified (`a55` `ldaddal` caught, `stlr`/`ldaxr`/`stlxr` not flagged).
- Still pending for Phase 5/6: on-device install and emulator validation of all 20 enabled cores, BananaFront on-device check on bottom panel (input/quit/game-panel interaction) and DOSBox Pure gameplay/L3 keyboard/exFAT zip check (full CI firmware build and image checks have since passed — see Alpha62 build entry below). `docs/UPSTREAM-SYNC-0.8.1.md` checkboxes audited on 2026-12-31: 44/76 checked (source/host-test/CI-verified items only; device/runtime items left unchecked). Game & Watch stays disabled (P2 metadata/cover bug); Pocket Native and Peel 3DS are not used to replace Citra.

- CI branch build run 52661136879 (`0.1.0-alpha.62`, commit `4732960`): `checks` passed (6m48s); `build` compiled the complete image and passed GPT, OpenABL, SquashFS ownership and `systems.conf` checks, then failed in our new LSE scan on `mupen64plus_next_libretro.so` (4 LSE instructions `ldadda`/`ldaddl` from libgcc `__aarch64_ldadd*` helpers). Root cause proven locally: Bootlin GCC enables `-moutline-atomics` internally by default even with `-mcpu=cortex-a73`, so C++ `std::atomic` emits calls to `__aarch64_*` helpers; packages like mupen64 use env `TARGET_CFLAGS` and linked them in (the first 10 cores happened not to use such atomics). Fixed in `duolite.mk` with `TARGET_OPTIMIZATION += -mno-outline-atomics`, which propagates into both `TARGET_CFLAGS` and `TARGET_CXXFLAGS` for all target packages (all 20 core recipes verified to use env `TARGET_CFLAGS`, none override `CFLAGS=` on command line). Verified via Buildroot `printvars` and a cross-compiled `std::atomic` `.so` with 0 outline symbols / 0 LSE, plus full host tests.
- CI branch run 52679260049 failed at the exact same `mupen64plus_next` offsets (`0x264c4c`): `TARGET_OPTIMIZATION` had no effect on mupen64 because Buildroot's `generic-package` runs `$(TARGET_MAKE_ENV) $(MAKE)` and `TARGET_MAKE_ENV` only sets `PATH`/`GIT_DIR` (no `CFLAGS`/`CXXFLAGS`), so 14 hand-written `$(MAKE)` libretro recipes never received Buildroot CFLAGS (CMake recipes do via CMAKE_CXXFLAGS). Fix: also append `CFLAGS="$(TARGET_CFLAGS)" CXXFLAGS="$(TARGET_CXXFLAGS)"` to `TARGET_MAKE_ENV` (as environment vars before `$(MAKE)` so Makefile `CFLAGS +=` preserves both). Verified with real mupen64 Makefile dry-run (compile line contains both `-mno-outline-atomics` and `-std=gnu++11`/`-D__LIBRETRO__`) and cross-compiled `std::atomic` object with 0 `__aarch64_` symbols, plus full host tests.

- CI branch run 52698093079 failed in `libretro-picodrive` compile (`dr_mp3.h` `*ppFile = fopen64(...)` `RFILE*` vs `FILE*`): our global `TARGET_MAKE_ENV += CFLAGS="$(TARGET_CFLAGS)"` injected `-D_FILE_OFFSET_BITS=64`/`-D_LARGEFILE64_SOURCE` into 14 hand-written `$(MAKE)` libretro recipes; libretro VFS maps `fopen` to `RFILE*` but not `fopen64`, so picodrive's `dr_mp3.h` took the `fopen64` branch it never takes without those macros. Root fix: reverted global `TARGET_MAKE_ENV` CFLAGS injection (other cores return to exact upstream build commands); overrode only `LIBRETRO_MUPEN64PLUS_NEXT_BUILD_CMDS` with minimal env `CFLAGS`/`CXXFLAGS = -mcpu=cortex-a73 -mno-outline-atomics` (no largefile macros). Added `tools/duolite/check-lse.py` and per-package `POST_BUILD_HOOKS` on all 20 cores + BananaFront so LSE fails right after that package compiles (minutes) instead of after full packaging, and made `check-image.py`'s LSE scan report all offenders in one run rather than asserting on the first. Verified locally before push: real cross-compile of picodrive `platform/common/mp3_drmp3.o` from upstream Makefile compiles cleanly with 0 LSE; mupen64 merged flags dry-run + `std::atomic` object compile = 0 LSE; `check-lse.py` positive control catches `-mcpu=cortex-a55` output; full host tests pass; Buildroot hook vars parse.

### Alpha62 branch test firmware build succeeded (2026-12-30/31 CI, not installed on device yet)

- Follow-up fixes after run 52698093079: `fake08` override with minimal `-mcpu=cortex-a73 -mno-outline-atomics` (commit `9cd38ac`); pre-seeded verified `a630_sqe.fw`, `LICENSE.qcom` (repo-root path, fixed `.mk` URL) and `NOTICE.txt` into `native-dl` via `scripts/build.sh` to bypass GitLab raw HTTP 429 on CI IPs (commit `204c345`); `release.yml` now saves ccache even on failure (`if: always()`, `CCACHE_MAXSIZE=6G`, commit `6e46deb`). Manual `Cores precheck` matrix (`.github/workflows/cores-precheck.yml`, run 52756074536) passed 23/23 targets (20 cores + BananaFront + BananaDS + RetroArch) with 0 LSE.
- Full Firmware CI run **52789093346** on fork `axnir/bananaos_duo` (`sync/v0.8.1`, commit `204c34574ec5404cda541d21c478882b45d2de5c`, `0.1.0-alpha.62` / `BUILD = alpha62`) completed **success** (`checks` 6m06s, `build` 75m01s). Branch build only — **no public tag/release published**.
- Downloaded locally to `build/downloads/alpha62/`: `banana-duolite-0.1.0-alpha.62.update.tar` (sha256 `d6b630a0f769e0c588158fdfe5bd3432f74d83c03b44e7f11655e9c934eb1f36`) and `.img.gz` (sha256 `e3c0b0ea8512008b1b7b985736e92e5a027d8c1bf1340c99cfed4df899dcdd59`), both verified against CI `SHA256SUMS-duolite.txt`. Extracted components in `build/downloads/alpha62/images/banana-duolite-0.1.0-alpha.62.update/` match `release-manifest.json` hashes (`Image` `ebca9483...`, DTB `edb65858...`, `rootfs.squashfs` `b965087c...`).
- **Not installed on the handheld yet.** Handheld was last recorded on Alpha61 slot A (Alpha60 recovery in slot B); current device state not re-verified since 2026-11-24. Next step: stage 6/5 inactive-slot install via `/usr/libexec/banana/update apply <local .update.tar>` after confirming no game/install is running, then `scripts/verify-installed.py --images build/downloads/alpha62/images/banana-duolite-0.1.0-alpha.62.update --host root@<DUO_IP>` and the 6-area device matrix including 20 cores, BananaFront (bottom panel) and DOSBox Pure.

### TODO — BananaFront follow-up (deferred by user on 2026-12-30; do not block stage 5/6)

Current state: BananaFront builds clean for Cortex-A73 (`-mcpu=cortex-a73 -mno-outline-atomics`, 0 LSE instructions), is enabled in defconfig, and `ra_frontend` defaults to `auto` (superseding the earlier temporary `retroarch` default). It runs on the **bottom 1280x960 landscape panel** on Duo (`0012-duolite-bananafront.patch`). Verified so far: cross-build, LSE scan, `--help` execution, and host tests only — no physical-device run yet. Controls mappings (`ra_btn_l2/r2/l3/r3`, `ra_swap_ab`, `ra_swap_xy`) and `AUDIO_REINIT` pipe are handled natively by the BananaFront binary (`src/main.c:571-578,480`, `src/util.c:172`), not by `retroarch-controls-duolite`.

To revisit later:
- [ ] Top-panel support / explicit `ra_screen = top`: BananaFront's `src/kms.c` does not rotate frames and resets plane rotation to 0, so on Duo's portrait-native top panel (rotated in software by `banana-ui`) picture renders sideways. Today default goes to bottom, but an explicit `ra_screen = top` or `retroarch_panel` configuration can still put it on top unrotated. Decide whether to add rotation support to BananaFront upstream (separate repo/PR decision per AGENTS.md) or clamp/guard screen choice on Duo.
- [ ] Deduplicate frontend routing logic: `main.cpp` (`gameScreen = useBf` block in patch 0012) reimplements `run-retroarch`'s `BF_SYSTEMS` / `ra_frontend` / hardcore rules in C++; keep one source of truth (e.g. shared helper or launcher-passed screen decision) so future changes to frontend routing or `snes` core choice cannot drift.
- [ ] On-device behavior checks: confirm which in-game menu opens (`banana_menu` bridge vs BananaFront `menu.c`), `retroarch_panel` game-panel touch tiles over the lease, quit/save-resume (`resume-once` + `--resume-load` + `state_slot` behavior, unlike RetroArch slot `-1`), headphone jack `AUDIO_REINIT`, and A/B swap with non-default `core.<system>`.



## Versions and repositories

| Item | Verified state |
| --- | --- |
| Public firmware release | `v0.1.0-alpha.35`; later local development versions are not public OTA releases yet |
| Current local firmware | `0.1.0-alpha.61`; native X11/GLX support, standard DMA heaps and connected-network background scans off by default; experimental Venus remains disabled |
| Development handheld | Alpha61 running/default in slot A; active kernel, DTB and complete root hashes verified. Verified Alpha60 remains in slot B for recovery; original Alpha46 DTB retained |
| Steam Link Duo | LOCAL `0.1.0-alpha.3`, installed as a writable home-menu app; real Steam Deck video/audio/controls confirmed, video latency remains under investigation; no public app repository/release |
| Slopetanium | Public `v0.3.2-beta`; writable app independently updated from CI and all 34 packaged files verified; next nightly seed pin updated in `sources.json` |
| GBA DS Duo | Fork PR [#1](https://github.com/rzrbld/gba-ds/pull/1) merged; [v1.6.1.1](https://github.com/rzrbld/gba-ds/releases/tag/v1.6.1.1) published by CI and installed through Slopetanium; all 23 payload files matched the release ZIP |

The maintained local firmware checkout is `port/` inside the bring-up workspace.
The GBA DS fork checkout is `work/gba-ds-duo/`; Slopetanium is a separate sibling
repository. Paths and private device connection details belong to the workspace,
not public deployment configuration.

## Recent verified findings

- CI release handoff: Firmware run [45394058477](https://github.com/rzrbld/bananaos_duo/actions/runs/45394058477)
  succeeded for Alpha56 and uploaded a manual/main-branch artifact; it did not
  publish a release. At the user's request, immutable tag `v0.1.0-alpha.61` was
  created at `5dbf1a6` and the existing Firmware workflow dispatched as
  [45434833865](https://github.com/rzrbld/bananaos_duo/actions/runs/45434833865).
  That tagged run builds/checks/packages/publishes all prerelease assets through
  CI; no local asset upload is involved. Source/A-B/hardware checks have passed;
  launcher checks were running at this handoff. Do not rewrite the tag or claim
  the prerelease published before its build/publish jobs succeed. The handheld
  remains on its verified local Alpha61; no device changes were made for CI.

- Alpha61 fixes a proven video-buffer capacity/fragmentation failure. The 32 MiB
  CMA pool repeatedly rejected 376-page allocations despite free general RAM.
  The kernel now reserves 128 MiB, with the same device tree, radio scan policy,
  drivers and audio routing. The installed complete image hashes matched; a
  real 64 MiB DMA allocation/mmap/cache-sync test passed. During the subsequent
  real stream, 129 sampled audio progress intervals had no stationary pointer
  and the kernel logged zero CMA allocation failures. The user confirmed sound
  stayed on and video jitter/warnings were noticeably better. The stream ended
  normally (client exit 0). This does not establish zero end-to-end latency.
- A movement-sensitive red network warning remains. The user reports both
  endpoints are on the same AP and suspects Steam reacts more strongly than
  Xbox streaming. Reported signal/rate vary; the latest frame-allocation fix
  must not be confused with a proven RF/protocol diagnosis. Further controlled
  link/stream comparisons are still separate work.

- Alpha60 was installed through the normal inactive-slot updater. The active
  kernel, device tree and complete SquashFS bytes match its local image; the
  top-bar build label now also matches source metadata. Kernel/DTB are unchanged
  from verified Alpha59. Background better-AP scans are off by default, with a
  writable opt-in documented in [WIFI.md](WIFI.md). The user's policy file is off.
  A live control-socket observation saw no automatic scans for 35 seconds, then
  verified an explicit manual scan started and completed. Initial connection and
  disconnected-network discovery remain enabled; no BSSID pin was added.
- The earlier Alpha57 black screen was a LOCAL PACKAGING ERROR: extracted host
  ownership made setuid BusyBox switch to UID 1000 before privileged startup.
  SDK fakeroot packaging preserves root and service owners. A real SquashFS
  regression accepts root ownership and rejects the broken host-owned case;
  complete image checks now enforce privileged startup/setuid ownership.
- Steam Link's unmodified ARM64 Raspberry Pi client needs a DMA buffer heap
  even with software decoding. Both X11 and Wayland crashed in allocator cleanup
  while the heap was absent. Alpha59 enabled standard core/system/CMA heap
  drivers on the stable kernel, preserving the existing 32 MiB pool and DTB.
  `/dev/dma_heap/reserved` passed a 4 MiB allocation/mmap/cache-sync/read/write
  test. Native Xwayland OpenGL rendering separately reported FD610.
- Steam Link is a separate LOCAL project at `work/steamlink-duo`, kept private
  at the user's explicit request. Valve client bytes and pairing were preserved;
  the app ZIP excludes client downloads and profiles. The menu uses app-owned
  Xwayland; Alpha3 video uses native Wayland and OS DMA heaps/graphics drivers.
  Decoding remains software. X11 video worked briefly but hit a native pollqueue
  assertion after about 80 seconds; the Wayland test ran for six minutes without
  that assertion. The user confirmed real Steam Deck video/audio and responsive
  controls, but video delay remains greater than their Xbox stream. Face buttons
  follow Xbox positions, so labelled A is Back and labelled B confirms.
- The user observed a red network warning with small movements despite both
  endpoints using the same access point. Reported Duo signal was -76 to -82 dBm;
  raw wired-PC receive tests averaged 103/130 Mbit/s but varied considerably.
  Wired-PC ping samples had 2–240 ms latency. Disabling power saving alone did
  not visibly solve it and the original setting was restored. Background scans
  were disabled at the user's request; do not claim video latency is resolved.

- CI run 45392642107 exposed an incorrect relative path in the new battery
  regression invocation; commit 76fbe55 corrects it, and the exact command passed
  locally. Replacement manual run [45394058477](https://github.com/rzrbld/bananaos_duo/actions/runs/45394058477)
  completed successfully, including its full build/source packaging; its artifact
  was not a published release because it ran on main.
- Alpha56 work: firmware CI run 45316271038 compiled and passed image/source
  checks, then failed at `legal-info` because tests had generated Python bytecode
  inside authored overlay directories, changing prepare's fingerprint. Preparation
  now excludes `__pycache__`, `.pyc` and `.pyo` from both fingerprint and overlay
  copying; its regression still detects real content/mode changes. The complete
  test-then-prepare sequence passed locally.
- The live fuel gauge and charge ratio agreed at 66%. The near-full launcher
  icon was a scale mismatch: its 1.6x frame was drawn at native asset size while
  its fill used the Duo's 2x logical scale. Status art now scales from its 1x
  dimensions to the actual UI scale. Real dark/light rendered regressions verify
  25%, 66% and 100% fills at 1x/1.6x/2x. No battery calibration was changed.
- Seven original transparent 32px console sprites replace generic icons for
  3DS, PSP, Dreamcast, Master System, MAME, Amstrad CPC and Wii. Their exact
  system aliases override the generic category map; user themes remain separate.
  The complete Alpha56 image was installed and all active hashes verified. The user confirmed both the icons and battery indicator look better.

- Alpha46 restores upper touchscreen initialization after the first
  display modeset and provides per-output compositor assignments. An initial
  live reprobe registered the existing Himax driver, and the user confirmed
  accurate top-panel touch in Greenlight. Native UI and SDL coordinate checks
  cover rotation, unequal panels and filtering a disabled lower output. The
  full image and source checks passed locally. Complete Alpha46 was A/B-installed
  in slot A; active kernel, DTB and complete immutable root hashes matched the
  built image. Both touchscreens registered automatically after reboot, with
  upper DSI-1 and lower DP-1 output assignments. The user subsequently confirmed
  top touch in the app and a real console stream. Sleep/resume still needs a
  separate touch regression check. A fresh SDL build exposed a short-context audio
  patch failure; its hunks are consolidated against the pinned SDL tarball,
  preserving the existing nonblocking writes, refill polling and prefill policy.

- Greenlight is an independent app at `rzrbld/greenlight`, not firmware content.
  The user confirmed clean, responsive real console streaming on restored
  Alpha46 with explicit 720p negotiation and ANGLE over native Turnip/Vulkan.
  They described this as the best streaming result on the handheld so far.
  The measured H.264 stream was 1280×720 at roughly 60 decoded frames/s;
  decoding remains explicitly software. GPU composition is accelerated.
  This does not establish button-to-photon latency or cloud-streaming behavior.
  App commit `afa7c4a` preserves the tested launcher settings;
  [Duo.4](https://github.com/rzrbld/greenlight/releases/tag/v2.4.2-duo.4)
  was built and published by CI. The downloaded ZIP matched the published
  checksum, passed ARM64/exFAT/native-driver checks and contained no browser
  profile or credential-store paths. Earlier Duo.3 was installed through Slopetanium and
  verified against all 598 packaged files, but its CPU composition was choppy.
  The successful Duo.4 trial used isolated code and an authenticated profile
  copy. The public CI release was then installed through Slopetanium and all
  598 packaged files matched its checksums. The successful authenticated profile
  was reused locally with the previous profile backed up; no profile content
  was read, printed or published. The installed release has the exact tested
  launcher flags; a subsequent user stream test is still separate from the trial.

- Greenlight Duo.6 was built/published by app CI and installed through
  Slopetanium; all 598 packaged files verified. Built-in face buttons now use
  Xbox positions (B→A, A→B, Y→X, X→Y). Home quits; Select+Start is no longer a
  quit chord. Navigation-loop tests cover menus/streams, chord pass-through and
  external Guide isolation. Physical confirmation of these new controls is pending.

- Wi-Fi diagnosis found no configured connected-state background scanning.
  A manual scan moved the Duo from a weaker 20 MHz link to an 80 MHz AP;
  local TCP measured about 299 Mbps down / 171 Mbps up with power saving on,
  versus 310 / 174 with it off. Original power saving was restored. The user
  then changed the farther AP; both now advertise channel 36 / 80 MHz, and
  the Duo is associated with the stronger point. Alpha53 adds a default
  `simple:15:-70:1800` background-roaming policy without pinning a BSSID,
  changing country codes or modifying saved credentials. It also includes
  `iw` for diagnostics. The weak threshold is below the measured healthy
  nearby link; the 30-minute healthy-link fallback avoids frequent scan jitter. This uses the verified Alpha46 kernel/DTB and excludes
  the experimental Venus changes. Source regressions and complete SD image
  validation passed. The local image reused the verified original Alpha46 root,
  changing only the authored Wi-Fi helper, release/build labels and adding the
  pinned ARM64 iw binary. All other original file contents were compared.
  Kernel/DTB are byte-identical to Alpha46. The complete A/B update was installed
  in slot A; all three active component hashes matched the image. Wi-Fi joined
  automatically after reboot, using channel 36 / 80 MHz with a reported
  433 Mbps receive rate. A bounded private monitor was started; user-observed
  walking/stream recovery is still pending. Android throughput has not been
  measured under the same conditions, so Android performance parity is unproven.

- Alpha53 walking feedback: the stream continued/recovered without reopening
  Greenlight. The user clarified that quality and frame rate normalized over
  about ten seconds, **not** that Wi-Fi was disconnected for ten seconds.
  Monitoring caught a same-IP AP transition with about a three-second ath10k
  old-key timeout. Both APs advertise Neighbor Report and BSS Transition, but
  the observed authentication suite is PSK without advertised FT.
  Alpha54 adapts David Heidelberg's WCN3990 pairwise-delete RFC, restricted to
  this hardware and explicit pairwise removal. The removal command is still
  sent; new keys, group keys, other hardware and send errors keep their checks.
  The actual C routine passed branch/error regressions. A clean stable-source
  kernel build passed with configuration identical to running Alpha53 and a DTB
  byte-identical to original Alpha46. Complete Alpha54 installed/hash-verified,
  but controlled handovers still took 3.3–3.8 seconds: the added guard incorrectly
  tested WMI_KEY_PAIRWISE as a bit, although its real value is zero. Alpha55
  instead checks mac80211's actual pairwise-key flag and keeps the WMI group
  exclusion. The regression now imports flag definitions from the real kernel
  headers rather than synthetic constants. Corrected kernel build/test passed;
  complete Alpha55 source/image checks and installed component verification
  passed. Controlled handovers completed in 582 ms and 399 ms with unchanged
  IP; the kernel logged about 255–260 ms from disconnect to association and no
  key timeout. The original AP was restored and the launcher left running.
  These are controlled idle tests, not a post-fix Xbox streaming measurement.
  The user's stream/quality recovery test is deferred until next session.
  CI run [45316271038](https://github.com/rzrbld/bananaos_duo/actions/runs/45316271038)
  was manually started on functional source commit `91c22ad`. It is a main-branch
  artifact build, not a public OTA release; completion is still pending.
  Upstream reference: https://lore.kernel.org/linux-wireless/20260918-ath10k-del-v1-1-53cd7a7d682b@ixit.cz/

- Experimental Venus work is preserved separately on
  [`experimental/venus-sm6125`](https://github.com/rzrbld/bananaos_duo/tree/experimental/venus-sm6125).
  Complete native and VA-API 720p clips produced correct pixels, but streaming
  showed green/black frames and repeated decode/teardown tests rebooted the
  device. Alpha52's power-handoff correction did not solve the second-session
  reset. The user requested rollback; the entire historical Alpha46 payload,
  including its device tree, was restored and hash-verified. Do not merge the
  experimental branch into stable/nightly or describe Venus streaming as working.

- Alpha45 removes the multi-row frame and page counter, reuses the themed
  horizontal rail for touch page navigation, enlarges the selected grid icon by
  10% with a bold system-accent outline, and uses normal themed face buttons for
  editing. The one-row bubble/carousel remains. Source and image checks passed;
  real-icon tests verify blue/red selection in dark/light themes, page scrubbing,
  edit-only zoom, normal footer actions and retained ordering/collection links.
  Complete Alpha45 was A/B-installed and its active kernel, DTB and full root
  matched the built image. A brief installed input-event test captured three-row
  edit and normal scanouts, then restored the original row count and exact
  writable layout bytes. Actual 1280×960 scanouts show the requested styling.

- Alpha44 incorporates the user's correction to the home UI: the original
  bubble/carousel remains in one row, compact grids remain at two to four rows,
  and the original normal face buttons return at every density (X is Edit).
  Zoom buttons and their hit targets exist only while editing. Source checks,
  real launcher previews and the expanded input/rendered regression passed,
  including inactive hidden zoom targets and the normal X footer at all densities.
  The complete firmware passed image checks and A/B installation; its active
  kernel, DTB and full root hashes matched. Actual 1280×960 scanout shows the
  restored one-row bubble, carousel and footer without normal-mode zoom buttons.
  The writable layout file's checksum was unchanged across the update.

- Alpha43 adds the standard Dark/Light home editor (X, A pick/place, B cancel),
  one-to-four-row density (touch −/+ or editing L/R), and optional installed-port
  home shortcuts (editing Y). Emulators precede apps by default; custom stable-ID
  ordering, density and port visibility persist in writable home-layout.conf.
  Source checks, actual-library regressions and rendered/input tests passed;
  real launcher entry-point previews covered all densities, dark/light themes and
  unequal panels. Tests cover collection remapping, canonical port statistics,
  canceled moves, rescan/reinstallation and settings retention. Alpha43 was built
  completely, image-checked, A/B-installed and hash-verified. Its running 1280×960
  lower-panel capture shows the new menu and icons; the user requested the one-row/footer restoration recorded above. Ports/PortMaster and Slopetanium's own views remain separate.

- Alpha41 fixed stale Qualcomm submission/DSP positions after prepare. The
  silent hardware probe advanced 31,680 frames per 0.6 s after both explicit
  prepare and XRUN recovery, versus 2,880 / 1,920 on Alpha40. The user then heard
  audio but reported distortion. An emulator-free SDL test reproduced repeated
  underruns. Alpha42 prefills two playback periods in a three-period ring and
  polls refill availability briefly; capture buffering is unchanged. Installed
  Alpha42 consumed 196,608 bytes of queued 48 kHz stereo S16 silence in one second
  without logged underruns, versus 71,680 on Alpha41. A controlled GBA DS test
  using the complete candidate library ran 59.3–60 FPS, advanced the PCM pointer
  at 48 kHz and exited normally with temporary saves. The installed-firmware test
  also completed normally, and the user confirmed that GBA DS audio sounded okay
  on Alpha42. This confirmation is specific to the reported playback issue.

- Slopetanium v0.3.2-beta caches successful startup checks for one hour across
  launches; only stale repositories are refreshed. Manual X / Check for updates
  bypasses the cache, and failed network checks can retry after a minute. Existing
  periodic intervals are preserved; new settings default to hourly. All nine
  saved timestamps stayed unchanged in the Duo preview and the installed release
  performed zero automatic rechecks on reopening. Menus no longer fade in;
  retained shelf composition and solid-colour texture fills reduced the measured
  first-open submission from about 630 ms to 270 ms in the balanced test profile.
  The installed normal-helper test measured about 330 ms cold / 150 ms warm;
  timings vary with workload. Existing layout/pixel tests and ten new cache
  regressions passed. An installed-API test also confirmed zero startup check
  jobs followed by one successful forced manual refresh of a fresh entry.

- Alpha38 restored gamepad registration by making rumble optional. A failed
  haptic provider must not defer or prevent the controller probe.
- Alpha39 fixed Slopetanium's exFAT startup and moved its code to writable
  storage. Its actual-card self-update/rollback and settings retention passed.
- Slopetanium v0.3.1-beta recognizes legacy PortMaster launchers without port
  metadata while retaining native-app detection. Vurus used the PortMaster path;
  the original GBA DS ZIP installed through the native-app path.
- Upstream GBA DS v1.6 crashes on this CPU at `ldaddal` (`0x463960`); the CPU's
  feature list lacks LSE atomics. The Linux build used `-mcpu=cortex-a55`.
  The authorized fork uses ARMv8-A plus tuning for both the app and mGBA.
- The fork rotates the final GPU target using OS-provided panel mounting. Its
  pixel/pointer tests pass at all four right angles. The real device produced a
  1920×1080 logical top screenshot and generated its library logos without SIGILL.
- Real gameplay exposed an OS SDL audio-thread hang in blocking ALSA playback
  when closing a game. Alpha40 uses the existing nonblocking path
  and recovers startup underruns. Temporary testing with its built library ran
  about 59 FPS, recovered an underrun and exited normally; the launcher restored.
  This is software evidence, not a new user confirmation of audible output.
- Fork installer testing creates `GBA DS Duo.sh` without replacing the existing
  upstream `GBA DS.sh` tile or package. GBA DS remains a separately updated app.
  The CI-built v1.6.1.1 installation matched all 23 packaged files; the upstream
  executable hash was unchanged. Its installed-release gameplay/exit smoke test
  on Alpha40 passed (about 57 FPS in the measured interval), with temporary saves
  and automatic launcher restoration. The store core exited after installation.

## Current user requests (2026-11-24)

- Battery artwork and seven console icons are fixed and user-confirmed.
- Direct Steam Remote Play is functional in the local writable Steam Link app;
  publication/Slopetanium listing is deliberately deferred at the user's request.
- Continue video latency/network-warning diagnosis if requested. Automatic
  better-AP background scans are now off; manual discovery still works. Keep
  profiles private and distinguish network, decode and presentation timing.

## Outstanding checks and boundaries

- Recheck audible output and physical panel orientation with the user when they
  return if those results have not been observed directly.
- Bluetooth pairing needs broader device testing. 3DS still combines screens on
  the upper panel; split-screen/touch integration is not implemented. Wii game
  compatibility and motion-dependent controls need broader testing.
- Headphone popping was user-confirmed fixed after Alpha32. Preserve that codec
  PA ordering and the working headset/built-in microphone routes.
- Keep the quiet fan ceiling and emergency policy; rumble is optional.

Current local/installed versions are listed above. Public firmware remains
Alpha35 until a separate tagged CI release is published. Main-branch firmware
CI produces test artifacts; it does not publish a release automatically.

Latest private firmware evidence is under `work/duolite/local61/`, with the
scan-policy checks under `work/duolite/local60/` and initial heap bring-up under
`work/duolite/local59/`. Steam runtime/radio
evidence is under `work/steamlink-reference/`. Earlier roaming tests remain in
`work/duolite/local55/`. No device logs, credentials or pairing are committed.

Earlier private local evidence is under `work/duolite/gba-ds-diagnosis/`
and `work/duolite/local40/`. Earlier verified image manifests and exFAT tests are
under `work/duolite/local39/`. These are workspace paths, intentionally untracked.
