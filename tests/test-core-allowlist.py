#!/usr/bin/env python3
"""Phase 5 checks: clean systems.conf merge, core allowlist and Duo launch routing."""
import configparser
import importlib.util
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'build/source'
OVERLAY = ROOT / 'overlay'


def load_merge_module():
    spec = importlib.util.spec_from_file_location('merge_systems', OVERLAY / 'tools/duolite/merge-systems.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def enabled_libretro_names():
    text = (OVERLAY / 'buildroot/configs/banana_duolite_defconfig').read_text()
    kconfig = set(re.findall(r'^BR2_PACKAGE_LIBRETRO_(\w+)=y', text, re.M))
    special = {
        'VICE': 'vice_x64sc',
        'PCSX_REARMED': 'pcsx_rearmed',
        'MUPEN64PLUS_NEXT': 'mupen64plus_next',
        'MAME2003_PLUS': 'mame2003_plus',
        'GENESIS_PLUS_GX': 'genesis_plus_gx',
    }
    return {special.get(k, k.lower()) for k in kconfig}


class CoreAllowlistAndSystems(unittest.TestCase):
    def merged_text(self):
        mod = load_merge_module()
        image = SOURCE / 'system/rootfs/etc/banana/systems.conf'
        extra = OVERLAY / 'buildroot/board/duolite/systems-extra.conf'
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'systems.conf'
            subprocess.run(['python3', str(OVERLAY / 'tools/duolite/merge-systems.py'),
                            str(image), str(extra), str(out)], check=True)
            return out.read_text()

    def test_image_systems_conf_is_strict_and_uses_duo_launchers(self):
        text = self.merged_text()
        cfg = configparser.ConfigParser(interpolation=None, strict=True)
        cfg.read_string(text)
        sections = re.findall(r'^\[(.+)\]$', text, re.M)
        self.assertEqual(len(sections), len(set(sections)), 'duplicate sections in merged systems.conf')
        expected = {
            '3ds': 'citra', 'psp': 'ppsspp', 'dreamcast': 'flycast',
            'mastersystem': 'genesis_plus_gx', 'amstradcpc': 'cap32',
            'mame': 'mame2003_plus', 'wii': 'dolphin',
        }
        for system, core in expected.items():
            with self.subTest(system=system):
                self.assertEqual(cfg[system]['run'],
                                 f'/usr/libexec/banana/run-retroarch {core} %ROM%')
                self.assertEqual(cfg[system]['always'], 'yes')
        self.assertIn('slopetanium', cfg.sections())
        self.assertNotIn('rocknixdsstore', cfg.sections())
        for section in cfg.sections():
            run = cfg[section].get('run', '')
            self.assertNotIn('run-easy', run)
            self.assertNotIn('run-3ds', run)

    def test_systems_merge_with_card_preserves_duo_routing(self):
        sm = SOURCE / 'system/rootfs/usr/libexec/banana/systems-merge'
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            img = tmp / 'img.conf'
            img.write_text(self.merged_text())
            card = tmp / 'card.conf'
            card.write_text('[psp]\nperf = powersave\n[nes]\nrun = /usr/libexec/banana/run-retroarch fceumm %ROM%\n')
            hist = tmp / 'history'
            hist.write_text('nes\trun\t/usr/libexec/banana/run-retroarch fceumm %ROM%\n')
            out = tmp / 'merged.conf'
            subprocess.run(['sh', str(sm), str(img), str(card), str(out), str(hist)], check=True)
            cfg = configparser.ConfigParser(interpolation=None, strict=True)
            cfg.read(out)
            self.assertEqual(cfg['psp']['run'], '/usr/libexec/banana/run-retroarch ppsspp %ROM%')
            self.assertEqual(cfg['psp']['perf'], 'powersave')
            # Card value equal to an older upstream default is treated as history, not user override.
            self.assertIn('banananes', cfg['nes']['run'])

    def test_allowlist_matches_image_check_and_default_systems(self):
        import ast
        enabled = enabled_libretro_names()
        tree = ast.parse((OVERLAY / 'tools/duolite/check-image.py').read_text())
        packaged = None
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'core_names' for t in node.targets):
                packaged = set(ast.literal_eval(node.value))
        self.assertIsNotNone(packaged)
        self.assertEqual(enabled, packaged, 'defconfig allowlist and check-image.py core list drifted')
        # No unverified new core is enabled by default.
        for unverified in ('gw', 'fbneo', 'atari800', 'ardens', 'mesen'):
            self.assertNotIn(unverified, enabled)
        self.assertIn('dosbox_pure', enabled)
        cfg = configparser.ConfigParser(interpolation=None, strict=True)
        cfg.read_string(self.merged_text())
        for system in cfg.sections():
            run = cfg[system].get('run', '')
            if cfg[system].get('always', fallback='no') == 'yes' and run.startswith('/usr/libexec/banana/run-retroarch '):
                with self.subTest(always_system=system):
                    self.assertIn(run.split()[1], enabled)

    def test_cortex_a73_flags_for_bananafront_and_dosbox_pure(self):
        mk = (OVERLAY / 'buildroot/board/duolite/duolite.mk').read_text()
        self.assertIn('TARGET_OPTIMIZATION += -mno-outline-atomics', mk)
        # Never inject full TARGET_CFLAGS (large-file macros) into generic make envs.
        self.assertNotIn('TARGET_MAKE_ENV += CFLAGS=', mk)
        self.assertIn('LIBRETRO_MUPEN64PLUS_NEXT_BUILD_CMDS', mk)
        self.assertIn('LIBRETRO_FAKE08_BUILD_CMDS', mk)
        self.assertIn('POST_BUILD_HOOKS += DUOLITE_CORE_LSE_HOOK', mk)
        self.assertIn('A55_CFLAGS="$(TARGET_CFLAGS) -mcpu=cortex-a73 -mno-outline-atomics -O2"', mk)
        self.assertIn('MAKE_CPUFLAGS="-DPAGESIZE=4096 -mcpu=cortex-a73 -mno-outline-atomics"', mk)
        self.assertNotIn('cortex-a55', mk.replace('do not emit the RG DS Cortex-A55 ARMv8.2 ISA', ''))
        defconfig = (OVERLAY / 'buildroot/configs/banana_duolite_defconfig').read_text()
        self.assertIn('BR2_PACKAGE_BANANAFRONT=y', defconfig)
        # Patch 0012 routes Duo BananaFront to the unrotated landscape bottom panel.
        patch = (ROOT / 'patches/0012-duolite-bananafront.patch').read_text()
        self.assertIn('gameScreen = useBf', patch)
        self.assertIn('MON=1', patch)


class RunRetroarchDuoLite(unittest.TestCase):
    def run_launcher(self, system='psp', card_lines='', defaults_lines='', exit_code=0, log_text=''):
        script = OVERLAY / 'system/rootfs/usr/libexec/banana/run-retroarch-duolite'
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / 'data'
            run = root / 'run'
            (data / 'banana').mkdir(parents=True)
            (data / 'banana/settings.conf').write_text(card_lines)
            defaults = root / 'settings-defaults.conf'
            defaults.write_text(defaults_lines or 'ra_vsync = on\nra_audio_latency = 64\n')
            user_cfg = data / 'retroarch/retroarch.cfg'
            user_cfg.parent.mkdir(parents=True)
            user_cfg.write_text('user_custom = "untouched"\n')

            coreopts_calls = root / 'coreopts-calls'
            coreopts = root / 'fake-ra-coreopts'
            coreopts.write_text(f'#!/bin/sh\nprintf "%s\\n" "$*" >> "{coreopts_calls}"\nexit 0\n')
            seed_calls = root / 'seed-calls'
            seed = root / 'fake-gba-seed'
            seed.write_text(f'#!/bin/sh\nprintf "%s\\n" "$*" >> "{seed_calls}"\nexit 0\n')
            for f in (coreopts, seed):
                f.chmod(0o755)

            append_dump = root / 'append-dump.cfg'
            fake_ra = root / 'retroarch'
            fake_ra.write_text(
                '#!/bin/sh\n'
                'log=""\nprev=""\n'
                'for a in "$@"; do [ "$prev" = "--log-file" ] && log="$a"; prev="$a"; done\n'
                'if [ -n "$FAKE_APPEND_DUMP" ] && [ -n "$BANANA_RA_APPEND_CONFIG" ]; then cp "$BANANA_RA_APPEND_CONFIG" "$FAKE_APPEND_DUMP"; fi\n'
                'printf "%s\\n" "$FAKE_LOG_TEXT" > "$log"\n'
                'exit "$FAKE_EXIT"\n'
            )
            fake_ra.chmod(0o755)

            env = dict(os.environ)
            env.update({
                'PATH': str(root) + ':' + env.get('PATH', ''),
                'BANANA_ROOT': str(data), 'BANANA_RUN_DIR': str(run), 'BANANA_SYSTEM': system,
                'DEFAULT_SETTINGS': str(defaults),
                'DUOLITE_RA_CONTROLS': str(OVERLAY / 'system/rootfs/usr/libexec/banana/retroarch-controls-duolite'),
                'DUOLITE_CORE_PROFILE_DIR': str(root / 'profiles'),
                'RA_COREOPTS': str(coreopts), 'GBA_SEED': str(seed),
                'FAKE_APPEND_DUMP': str(append_dump), 'FAKE_EXIT': str(exit_code),
                'FAKE_LOG_TEXT': log_text,
            })
            proc = subprocess.run(['sh', str(script), '/usr/lib/libretro/' + system + '_libretro.so', str(data / 'roms' / (system + '.bin'))],
                                  env=env, capture_output=True, text=True, timeout=20)
            self.assertEqual(user_cfg.read_text(), 'user_custom = "untouched"\n', 'user retroarch.cfg must not be rewritten')
            self.assertFalse((run / 'retroarch-native.cfg').exists(), 'temporary append config cleaned up')
            self.assertFalse((run / 'retroarch.cmd').exists(), 'temporary FIFO cleaned up')
            append = append_dump.read_text() if append_dump.exists() else ''
            coreopts_text = coreopts_calls.read_text() if coreopts_calls.exists() else ''
            seed_text = seed_calls.read_text() if seed_calls.exists() else ''
            return proc, append, coreopts_text, seed_text

    def test_psp_controls_vsync_and_save_dir_without_user_cfg_writes(self):
        proc, append, coreopts, seed = self.run_launcher(
            system='psp', card_lines='ra_vsync = off\nra_swap_ab.psp = on\n')
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn('stdin_cmd_enable = "true"', append)
        self.assertIn('savefile_directory = "', append)
        self.assertIn('/saves"\n', append)
        self.assertIn('sort_savefiles_enable = "false"', append)
        self.assertIn('video_vsync = "false"', append)
        self.assertIn('audio_latency = "64"', append)
        self.assertIn('input_player1_a_btn = "1"', append)  # SDL canonical A/B swap
        self.assertIn('psp ', coreopts.strip()[:4])
        self.assertEqual(seed, '')

    def test_gba_shared_save_folder_and_seed(self):
        proc, append, coreopts, seed = self.run_launcher(system='gba')
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn('savefile_directory = "', append)
        self.assertIn('/saves/gba"', append)
        self.assertIn('sort_savefiles_enable = "false"', append)
        self.assertTrue(seed.strip().endswith('gba.bin'), seed)
        self.assertTrue(coreopts.startswith('gba '), coreopts)

    def test_failure_surfaces_core_error_for_game_log(self):
        proc, _, _, _ = self.run_launcher(
            system='pcsx_rearmed', exit_code=1,
            log_text='[INFO] normal start\n[libretro ERROR] Missing BIOS file scph5501.bin')
        self.assertEqual(proc.returncode, 1)
        self.assertIn('run-retroarch: error: Missing BIOS file scph5501.bin', proc.stderr)


if __name__ == '__main__':
    unittest.main()
