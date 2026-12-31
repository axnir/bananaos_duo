# BananaLinux 0.8.1 上游同步与 Bug 修复执行方案

日期：2026-12-30

## 1. 同步基线与目标

| 项目 | 当前值 | 目标值 |
| --- | --- | --- |
| BananaLinux 仓库 | `https://github.com/JorreFog/BananaLinux.git` | `https://github.com/Bananalinux/BananaLinux.git` |
| BananaLinux 提交 | `54123092f4cb8195d01b82ad12c880d35de059d0` | `c2d91a2ccc60c0635d1de1171a0ef874fece658b` |
| 对应上游版本 | 0.5.3.6 | 0.8.1 |
| Duo Lite 固件 | 0.1.0-alpha.61 | 同步完成后递增 |
| Buildroot | 2026.02.3 | 本轮保持不变 |

已核实的上游差异：

- 当前固定点到 v0.8.1 有 746 个提交、1392 个变更文件。
- UI 变更文件为 322 个。
- `0001-duo-lite.patch` 触及的 54 个文件中，有 37 个也被上游修改。
- 上游 `main` 包含 0.8.1 之后的开发内容，本轮不直接追逐 `main`。

## 2. 目标和边界

### 本轮目标

1. 将 BananaLinux 基线升级到 v0.8.1。
2. 在新基线上重放 Duo Lite 的硬件、启动、双屏、应用和更新适配。
3. 修复同步造成的构建、配置、启动、存档、显示和输入回归。
4. 同步稳定后，再处理 Duo Lite 已有 Bug。

### 本轮不做

- 不同时升级 Buildroot。
- 不直接跟踪上游 `main`，只按需回挑明确修复。
- 不把 RG DS 的 GPT、U-Boot、extlinux、RK3566 或 Panfrost 配置套到 Duo Lite。
- 不覆盖 OpenABL 原始目录，不修改 Android 或内部启动存储。
- 不修改 PortMaster、其更新器或已安装 ports。
- 不用 Pocket Native 替代 Citra，也不假设它已经解决 Citra 双屏问题。
- 不合并实验性 Venus 分支。
- 不上传本地构建的固件作为公开 Release 资产。

## 3. 高冲突区域

| 文件或区域 | 上游变化 | 合并策略 |
| --- | ---: | --- |
| `system/bananad/bananad.c` | +545 / −106 | 以上游版本为基础，手工重放 Duo 电源、风扇、LED、睡眠和关机逻辑 |
| `ui/src/main.cpp` | +1202 / −137 | 重新接入双屏、应用入口和主界面行为 |
| `ui/src/settings.cpp` | +2565 / −439 | 按上游新设置结构重新实现 Duo 设置项 |
| `ui/src/layout.cpp` | +406 / −32 | 重放异构双屏几何和页面布局 |
| `ui/src/kms.cpp` | +118 / −16 | 合并上游面板重试与 Duo 旋转、输出管理 |
| `buildroot/package/retroarch/cores.in` | +224 | 接受上游核心清单，再逐项验证 ARM64 和 Adreno 支持 |
| `store/apps/activity/banana-activity.cpp` | +153 / −18 | 保留上游修复，重新接入 Duo 显示参数 |

以下补丁需要针对新 UI 重新生成，不能只刷新行号：

- `0004-slopetanium-home-apps.patch`（并入原生应用磁贴、library 与配置调整）
- `0005-home-layout.patch`（并入 HomeGrid、单行/主题适配与状态栏图标缩放）
- `0008-top-touchscreen.patch`
- `0009-wifi-roaming.patch`
- `0011-console-icons.patch`

## 4. 执行阶段

> 勾选核对记录（2026-12-31）：已完成 44 / 76 项。勾选项依据源码审查、主机测试（`make test`、UI 渲染测试）以及 CI 全量构建验证：分支 `sync/v0.8.1`（构建提交 `204c345`）Firmware CI 运行 `52789093346` 绿勾通过（`checks` + `make release` 完整构建、镜像门禁、`legal-info`、`package.py` 全过），`Cores precheck` 运行 `52756074536` 23/23 目标（20 核心 + BananaFront + BananaDS + RetroArch）交叉编译通过且二进制零 LSE。未勾选项集中在真机运行验证（exFAT 实测、睡眠/关机实机验证、旧配置真机迁移、各核心渲染/输入/存档/退出实测、A/B 安装与哈希核对、P0/P1/P2 Bug 修复），原因是当前手头的 Alpha62 固件尚未安装到 Duo Lite 真机（内置存储当前为 GammaOS）。上游 `update` 新增的 extlinux/boot-confirm 试用回滚已由 `update-duolite-boot` 的 BLS `set_default` 覆盖，Duo 采用 Previous version 手动恢复设计。

### 阶段 0：建立可恢复的工作基线

- [x] 确认主仓库和两个上游子模块状态，保留现有工作，不清理历史工作区。
- [x] 初始化当前固定点的子模块。
- [x] 记录当前 `VERSION`、上游提交和已有验证结果。
- [x] 从当前 `main` 创建 `sync/v0.8.1` 分支。
- [x] 如现有 Alpha61 构建证据不足，先执行当前基线的 `make test`，作为同步前对照。

参考命令：

```sh
git submodule update --init upstream/BananaLinux upstream/buildroot
git switch -c sync/v0.8.1
make test
```

完成标准：当前基线和分支明确，没有覆盖已有修改。

### 阶段 1：更新上游固定点并建立冲突清单

- [x] 将 `.gitmodules` 的 BananaLinux URL 改为 `Bananalinux/BananaLinux`。
- [x] 将 `sources.json` 中的 URL 和 commit 更新到 v0.8.1。
- [x] 在 BananaLinux 子模块中获取并检出目标提交。
- [x] 保持 Buildroot 子模块和 `sources.json` 的 Buildroot 固定点不变。
- [x] 运行准备流程，记录每个失败补丁和失败文件。
- [x] 不在此阶段混入 Bug 修复。

参考命令：

```sh
git -C upstream/BananaLinux fetch origin main
git -C upstream/BananaLinux checkout --detach c2d91a2ccc60c0635d1de1171a0ef874fece658b
make clean-source
make prepare
```

完成标准：上游固定点明确，冲突清单完整，失败没有被强行跳过。

### 阶段 2：同步构建和包定义

- [x] 合并 `Makefile`、`buildroot/Config.in`、`buildroot/external.mk`。
- [x] 合并 BananaUI、BananaDS、RetroArch 和相关包定义。
- [x] 接受上游新增核心清单，但先建立 Duo Lite 核心允许列表。
- [x] 保留 Adreno Mesa/Freedreno/Turnip 和 Duo Lite 包来源。
- [x] 排除 RK3566、Panfrost 和 RG DS 专用构建假设。
- [x] 检查上游新增的源码包是否有对应 hash、许可证和来源记录。

完成标准：准备流程能够生成完整源码树，包定义没有丢失 Duo Lite 必需组件。

### 阶段 3：同步系统运行时

#### 3.1 bananad、电源和硬件策略

- [x] 以上游 `bananad.c` 为基础进行三方合并。
- [x] 吸收上游睡眠、关机、play time、ports 睡眠和启动保护修复。
- [x] 保留 Duo 安静风扇上限和紧急温控覆盖。
- [x] 保留充电 LED、按键、轴和可选 rumble 行为。
- [ ] 分开验证睡眠/唤醒、定时关机和正常关机。

#### 3.2 启动器、存档和 RetroArch

- [x] 吸收 GBA 存档目录、state slot、 arcade V-Sync 等修复。
- [x] 吸收游戏启动错误显示和日志保留。
- [x] 吸收启动脚本可执行权限检查。
- [x] 保留 Duo 的临时追加配置，不覆盖用户 RetroArch 文件。
- [ ] 检查所有启动脚本的 CPU 指令、渲染器、库路径和 exFAT 兼容性。

#### 3.3 更新、启动和恢复

- [x] 保留 Duo 的 SD A/B 和 OpenABL BLS 更新实现。
- [x] 逐项审查上游更新空间检查、启动试用和自动回滚逻辑。
- [x] 只移植适用于 OpenABL 的部分，不复制 RG DS 分区参数或 extlinux 文件。
- [x] 增加相应的文件 backed-slot 失败测试后，再考虑真机启动失败测试。

完成标准：系统服务、游戏启动、存档、关机、睡眠和更新脚本的主机测试通过。

### 阶段 4：重放 Launcher 和双屏适配

- [x] 以上游 0.8.1 UI 为准，不保留旧 UI 文件反向覆盖上游。
- [x] 恢复上屏逻辑 1920×1080、下屏 1280×960。
- [x] 恢复共享面板几何、上屏旋转和真实输出绑定。
- [x] 恢复两个触摸屏的来源识别和坐标转换。
- [x] 将 Slopetanium、原生应用磁贴接入上游新的 Apps/Home 结构。
- [x] 将图标排序、1–4 行布局和 Ports 首页入口迁移到新 Home 实现。
- [x] 保留原有 BananaOS 主题、内外层背景和一页式交互。
- [ ] 检查旧 `settings.conf`、`systems.conf`、首页布局和用户配置的迁移。
- [x] 更新真实页面渲染测试，不只验证 Launcher 首页。

完成标准：主机 UI 测试通过，设置页、游戏页、Store/Apps、更新页和通知在异构双屏下均正确渲染。

### 阶段 5：逐个接入上游核心和应用

对每个新增核心或应用执行以下检查：

- [x] 支持 AArch64，并且不依赖 Duo CPU 不支持的 LSE atomics 等指令。
- [x] 不假设 RK3566、Panfrost、RG DS 分辨率或连接器名称。
- [ ] 明确选择 GLES、Vulkan、KMS、X11 或 Wayland 路径。
- [ ] 在 exFAT 数据分区不依赖符号链接、Unix 所有者或可执行权限位。
- [ ] 存档、设置、更新和用户数据位于可写存储。
- [ ] 游戏退出后恢复 Launcher、显示、输入和音频状态。

优先顺序：

1. 上游已有且 Duo 当前已有的核心：先验证同步回归。
2. RetroArch 通用修复和新设置：第二批接入。
3. 新增 2D 核心：逐个构建和运行授权测试内容。
4. PSP、Dreamcast、Pocket Native、 Peel 3DS 等重型组件：最后单独评估。

完成标准：每个启用的核心都有明确的构建、渲染器、输入、存档和退出验证结果；未验证核心不进入默认启用列表。

### 阶段 6：完整构建和真机验证

源码和主机检查：

```sh
make clean-source
make prepare
make test
JOBS=4 make release
```

真机验证前：

- [ ] 使用完整构建镜像，不使用一组临时 live edits。
- [ ] 确认没有正在运行的游戏或应用安装事务。
- [ ] 使用正常 inactive-slot 更新流程和单独测试存档。
- [ ] 安装后比较活动内核、DTB 和完整 SquashFS 哈希。
- [ ] 保留前一版本作为恢复入口。

验证矩阵：

| 区域 | 必须验证 |
| --- | --- |
| 启动与更新 | 新槽启动、Previous Version、失败路径、版本和哈希 |
| 显示 | 双物理面板方向、逻辑尺寸、真实页面和游戏画面 |
| 触摸 | 两块触摸屏、旋转、禁用一块输出、睡眠唤醒后复测 |
| 游戏 | 启动、输入、声音、存档、读档、菜单、正常退出 |
| 应用 | Slopetanium、PortMaster、原生应用磁贴、独立更新和配置保留 |
| 系统 | Wi-Fi 重连、睡眠/唤醒、关机、风扇、LED、耳机和麦克风 |

完成标准：完整镜像检查、安装后哈希和受影响真机项目全部通过；未知物理结果如实记录。

## 5. 同步后的 Bug 修复顺序

### P0：同步回归

- [ ] 用户设置和旧配置迁移错误。
- [ ] 双屏几何、旋转或触摸错误。
- [ ] 按系统/按游戏模拟器选择失效。
- [ ] RetroArch 存档路径、state slot 或 Quick Resume 回归。
- [ ] Slopetanium 应用磁贴或独立更新失效。
- [ ] A/B 更新和 OpenABL 恢复回归。
- [ ] 睡眠、关机、Wi-Fi、音频、风扇或输入回归。

### P1：Duo Lite 现有问题

- [ ] Citra 3DS 仍将两个模拟屏合并到上屏：实现分屏和下屏触摸。
- [ ] 睡眠唤醒后的上屏触摸回归。
- [ ] Steam Link 视频延迟和红色网络警告：分别测量网络、解码和呈现。
- [ ] 蓝牙配对和设备兼容性。
- [ ] Wii Motion、扩展控制器和游戏兼容性。
- [ ] Venus 绿/黑帧和重复 decode/teardown 重启：继续留在实验分支。

### P2：上游 0.8.1 已知问题

先检查上游 `main` 是否已有修复；已有则回挑，没有再在独立提交中修复：

- [ ] Game & Watch `.mgw`/`.7z` 的元数据、封面和 game panel 路由。
- [ ] Reset options 写入失败仍提示成功。
- [ ] PSP 缺少封面时不使用内部 `ICON0.PNG`。
- [ ] 游戏运行中切换扬声器/耳机需重新打开音频设备才生效。

## 6. 提交拆分

按可审查、可回退的批次提交：

1. 上游 URL、固定点和机械性补丁重建。
2. 构建与包定义同步。
3. 系统运行时和更新逻辑同步。
4. Launcher、双屏和应用入口重放。
5. 核心和应用的逐项启用。
6. 同步回归修复。
7. Duo Lite 存量 Bug 修复。

每个提交只描述实际完成的行为和实际执行的验证。遵循仓库现有作者身份规则，不改写已发布标签或历史。

## 7. 最终验收条件

- [x] `sources.json`、子模块 gitlink 和上游 v0.8.1 一致。
- [x] `make prepare` 和 `make test` 通过。
- [x] 完整固件构建和镜像检查通过。
- [x] 没有遗留未经记录的 patch reject 或绕过项。
- [ ] Duo Lite 的 OpenABL、双屏、触摸、音频、风扇、应用和更新边界未被上游通用实现覆盖。
- [ ] 完整固件已按正常 A/B 流程安装并核对活动组件哈希。
- [ ] 同步回归已解决，剩余 Bug 已按 P0/P1/P2 记录。
- [x] 更新相关文档和 `docs/STATE.md`，区分源码、构建、发布、安装和用户观察状态。
