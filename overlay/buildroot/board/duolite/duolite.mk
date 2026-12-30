BANANA_DUOLITE = $(BR2_EXTERNAL_BANANA_PATH)/board/duolite

define BANANA_DUOLITE_KERNEL_PATCHES
	for p in $(sort $(wildcard $(BANANA_DUOLITE)/linux-patches/*.patch)) $(sort $(wildcard $(BANANA_DUOLITE)/banana-kernel-patches/*.patch)); do \
		if patch --dry-run --batch --forward -p1 -d $(LINUX_DIR) < $$p >/dev/null 2>&1; then \
			patch --batch --forward -p1 --no-backup-if-mismatch -d $(LINUX_DIR) < $$p || exit 1; \
		elif patch --dry-run --batch -R -p1 -d $(LINUX_DIR) < $$p >/dev/null 2>&1; then \
			echo "Already upstream: $$p"; \
		else \
			patch --batch --forward -p1 --no-backup-if-mismatch -d $(LINUX_DIR) < $$p; exit 1; \
		fi; \
	done
	cp $(BANANA_DUOLITE)/dts/*.dts $(LINUX_DIR)/arch/arm64/boot/dts/qcom/
	cat $(BANANA_DUOLITE)/fan.dtsi >> $(LINUX_DIR)/arch/arm64/boot/dts/qcom/sm6125-retroid-pocket-duo-lite.dts
	grep -q sm6125-retroid-pocket-duo-lite.dtb $(LINUX_DIR)/arch/arm64/boot/dts/qcom/Makefile || \
		echo 'dtb-$$(CONFIG_ARCH_QCOM) += sm6125-retroid-pocket-duo-lite.dtb' >> $(LINUX_DIR)/arch/arm64/boot/dts/qcom/Makefile
endef
LINUX_POST_PATCH_HOOKS += BANANA_DUOLITE_KERNEL_PATCHES

define BANANA_DUOLITE_BANANADS_PATCH
	$(APPLY_PATCHES) $(@D) $(BR2_EXTERNAL_BANANA_PATH)/../tools/duolite/patches '*.patch'
endef
BANANADS_POST_PATCH_HOOKS += BANANA_DUOLITE_BANANADS_PATCH
BANANADS_CONF_OPTS += -DBANANADS_CPU=cortex-a73 -DBANANADS_PGO=off -DBANANADS_GENGIS=ON -DCMAKE_NO_SYSTEM_FROM_IMPORTED=ON

# Keep the SDK's imported standard include directory as -I, avoiding the GCC
# external-toolchain include_next failure caused by CMake's -isystem ordering.
VULKAN_TOOLS_CONF_OPTS += -DCMAKE_NO_SYSTEM_FROM_IMPORTED=ON

# Rebuild only the DTB when its local policy changes during bring-up.
define BANANA_DUOLITE_REFRESH_DTS
	cp $(BANANA_DUOLITE)/dts/*.dts $(LINUX_DIR)/arch/arm64/boot/dts/qcom/
	cat $(BANANA_DUOLITE)/fan.dtsi >> $(LINUX_DIR)/arch/arm64/boot/dts/qcom/sm6125-retroid-pocket-duo-lite.dts
endef
LINUX_PRE_BUILD_HOOKS += BANANA_DUOLITE_REFRESH_DTS

# Store and Doda Kvarter share the same pinned platform code.
define BANANA_DUOLITE_DODAKVARTER_PLATFORM
	$(APPLY_PATCHES) $(@D) $(BR2_EXTERNAL_BANANA_PATH)/patches/rocknixds-store 0004-kms-support-rotated-unequal-panels.patch
endef
DODAKVARTER_POST_PATCH_HOOKS += BANANA_DUOLITE_DODAKVARTER_PLATFORM

# Kryo 260 implements ARMv8.0; do not emit the RG DS Cortex-A55 ARMv8.2 ISA.
# Bootlin's GCC enables outline-atomics internally by default even with
# -mcpu=cortex-a73, linking libgcc __aarch64_* helpers that contain LSE opcodes.
# Disable outline atomics in TARGET_CFLAGS/CXXFLAGS (autotools/CMake packages).
# Do NOT inject full TARGET_CFLAGS into generic-package $(MAKE) environments:
# its -D_FILE_OFFSET_BITS=64/-D_LARGEFILE64_SOURCE breaks libretro VFS fopen macros.
TARGET_OPTIMIZATION += -mno-outline-atomics
LIBRETRO_BANANANES_MAKE_OPTS += ARCH_FLAGS="-mcpu=cortex-a73" NO_PGO=1

# mupen64plus-next uses std::atomic in C++ sources and its Makefile reads env
# CXXFLAGS. Give it only ISA/atomics flags so large-file macros stay untouched.
define LIBRETRO_MUPEN64PLUS_NEXT_BUILD_CMDS
	$(TARGET_MAKE_ENV) CFLAGS="-mcpu=cortex-a73 -mno-outline-atomics" CXXFLAGS="-mcpu=cortex-a73 -mno-outline-atomics" \
		$(MAKE) -C $(@D) platform=unix ARCH=aarch64 WITH_DYNAREC=aarch64 FORCE_GLES3=1 HAVE_PARALLEL_RSP=0 \
		CC="$(TARGET_CC)" CXX="$(TARGET_CXX)" AS="$(TARGET_AS)"
endef

# fake-08 likewise uses atomics without receiving Buildroot CFLAGS.
define LIBRETRO_FAKE08_BUILD_CMDS
	$(TARGET_MAKE_ENV) CFLAGS="-mcpu=cortex-a73 -mno-outline-atomics" CXXFLAGS="-mcpu=cortex-a73 -mno-outline-atomics" \
		$(MAKE) -C $(@D)/platform/libretro platform=unix CC="$(TARGET_CC)" CXX="$(TARGET_CXX)"
endef

# Check every shipped core and BananaFront immediately after its own package
# builds, so an LSE regression fails within minutes instead of after a full build.
define DUOLITE_CORE_LSE_HOOK
	OBJDUMP=$$(ls $(HOST_DIR)/bin/*objdump 2>/dev/null | head -n 1); \
	test -n "$$OBJDUMP" || { echo "cross objdump missing" >&2; exit 1; }; \
	python3 $(BR2_EXTERNAL_BANANA_PATH)/../tools/duolite/check-lse.py "$$OBJDUMP" $$(find $(@D) -name '*_libretro.so' -type f)
endef

define DUOLITE_BF_LSE_HOOK
	OBJDUMP=$$(ls $(HOST_DIR)/bin/*objdump 2>/dev/null | head -n 1); \
	test -n "$$OBJDUMP" || { echo "cross objdump missing" >&2; exit 1; }; \
	python3 $(BR2_EXTERNAL_BANANA_PATH)/../tools/duolite/check-lse.py "$$OBJDUMP" $(@D)/build/target/bananafront
endef

DUOLITE_LSE_CORE_PACKAGES := \
	LIBRETRO_GPSP LIBRETRO_MGBA LIBRETRO_GAMBATTE LIBRETRO_FCEUMM LIBRETRO_BANANANES \
	LIBRETRO_SNES9X LIBRETRO_PICODRIVE LIBRETRO_VICE LIBRETRO_FUSE LIBRETRO_PCSX_REARMED \
	LIBRETRO_MUPEN64PLUS_NEXT LIBRETRO_FAKE08 LIBRETRO_CITRA LIBRETRO_PPSSPP LIBRETRO_FLYCAST \
	LIBRETRO_GENESIS_PLUS_GX LIBRETRO_MAME2003_PLUS LIBRETRO_CAP32 LIBRETRO_DOLPHIN LIBRETRO_DOSBOX_PURE

$(foreach pkg,$(DUOLITE_LSE_CORE_PACKAGES),$(eval $(pkg)_POST_BUILD_HOOKS += DUOLITE_CORE_LSE_HOOK))
BANANAFRONT_POST_BUILD_HOOKS += DUOLITE_BF_LSE_HOOK

# Upstream recipes tuned for Cortex-A55 emit LSE atomics (e.g. ldaddal), which
# fault with SIGILL on the Cortex-A73 cores. Rebuild these packages for Cortex-A73.
define BANANAFRONT_BUILD_CMDS
	$(TARGET_MAKE_ENV) $(MAKE) -C $(@D) device OUT=$(@D)/build/target \
		CC="$(TARGET_CC)" AR="$(TARGET_AR)" \
		A55_CFLAGS="$(TARGET_CFLAGS) -mcpu=cortex-a73 -mno-outline-atomics -O2" A55_LDFLAGS="$(TARGET_LDFLAGS)" \
		A55_DRM_CFLAGS="-I$(STAGING_DIR)/usr/include/libdrm" VERSION=$(BANANAFRONT_VERSION)
endef

define LIBRETRO_DOSBOX_PURE_BUILD_CMDS
	$(TARGET_MAKE_ENV) $(MAKE) -C $(@D) platform=unix CXX="$(TARGET_CXX)" AR="$(TARGET_AR)" \
		STRIP="$(TARGET_STRIP)" MAKE_CPUFLAGS="-DPAGESIZE=4096 -mcpu=cortex-a73 -mno-outline-atomics"
endef
