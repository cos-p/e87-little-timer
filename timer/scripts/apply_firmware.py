#!/usr/bin/env python3
"""Apply our repeatable overlay to the pinned, upstream-patched SDK. Never flashes."""
from pathlib import Path
import hashlib
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
SDK = ROOT / 'vendor/jieli-ble-badge-research/tools/community-re/jieli-sdks/e_badge_707_sdk_200/SDK'
UI = SDK / 'apps/common/ui/lvgl_v8'
CACHE = ROOT / 'timer/build/upstream'
CACHE.mkdir(parents=True, exist_ok=True)


def baseline(name, expected, directory=UI):
    saved = CACHE / name
    if not saved.exists():
        data = (directory / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise SystemExit(f'{name}: does not match the pinned upstream badge patch')
        saved.write_bytes(data)
    data = saved.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise SystemExit(f'{name}: cached baseline hash mismatch')
    return data.decode()


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f'Expected exactly one overlay anchor: {old[:80]}')
    return text.replace(old, new, 1)


main = baseline('lvgl_main.c', '418c0daa541ba85d22019b20c737c5b6ee47b6de85a65db5dc18bb7d96952e60')
conf = baseline('lv_conf.h', '658464533458408b28e84866bf2a047385eb6a34c43c46d2078ed56837758276')
main = replace_once(main, '_WEAK_ void jl_gui_init(void)\n{',
    'extern volatile u32 g_timer_ui_heartbeat;\nextern volatile u8 g_timer_ui_stage;\n'
    '#include "little_timer_ui.h"\n\n_WEAK_ void jl_gui_init(void)\n{\n'
    '    g_timer_ui_heartbeat = timer_get_ms(); g_timer_ui_stage = 1;\n'
    '    lt_ui_init();\n    return;')
main = replace_once(main, '    ui_sysinfo_init();\n',
    '    ui_sysinfo_init();\n\n'
    '    ble_off();\n'
    '    for (;;) {\n'
    '        g_timer_ui_heartbeat = timer_get_ms(); g_timer_ui_stage = 2;\n'
    '        lt_ui_tick();\n'
    '        g_timer_ui_heartbeat = timer_get_ms(); g_timer_ui_stage = 3;\n'
    '        lv_timer_handler();\n'
    '        lt_diag_after_lv();\n'
    '        g_timer_ui_heartbeat = timer_get_ms(); g_timer_ui_stage = 4;\n'
    '        os_time_dly(1);\n'
    '    }\n')
# The real Back callback must share the guard, not only the timer key handler.
main = replace_once(main, 'static void ble_off(void)\n{',
    'extern int timer_update_is_locked(void);\n'
    'static int timer_update_controls_locked(void)\n{\n'
    '    extern u8 bt_rcsp_ble_conn_num(void);\n'
    '    return timer_update_is_locked() || g_badge_update_active || bt_rcsp_ble_conn_num();\n'
    '}\n\nstatic void ble_off(void)\n{\n'
    '    if (g_on_update_scr && timer_update_controls_locked()) return;')
main = replace_once(main, '    if (g_badge_update_active) { return; }   /* locked while an update is in progress */',
    '    if (timer_update_controls_locked()) { return; } /* connection or latched transfer */')
# A separate instantaneous classification avoids the upstream minimum-held
# classification falsely reporting BOTH after one of the buttons is released.
main = replace_once(main, 'volatile u8 g_badge_update_active;',
    'volatile u8 g_badge_update_active;\nvolatile u8 g_timer_key_now = NO_KEY;\n'
    'volatile u32 g_timer_key_sample_ms;\nvolatile u8 g_timer_key_released;')
main = main.replace('charge via USB', 'please recharge')
# The charging screen is child-facing: Romanian, with the ă/î add-on font.
main = replace_once(main, 'get_charge_full_flag() ? "CHARGED" : "CHARGING"',
                    'get_charge_full_flag() ? "ÎNCĂRCAT" : "SE ÎNCARCĂ"')
main = replace_once(main, '        lv_obj_set_style_text_font(g_charge_status_lbl, &lv_font_montserrat_36, 0);',
                    '        extern const lv_font_t lt_font_ro_36;\n'
                    '        lv_obj_set_style_text_font(g_charge_status_lbl, &lt_font_ro_36, 0);')
main = main.replace('press any button', 'wait a moment')
rcsp = SDK / 'apps/common/third_party_profile/jieli/rcsp'
ota = baseline('qix_ota_server.c', 'be97a68640ce5f814e6594ecfc770b208035a5248ef2b04b49a327ea34cd7a63', rcsp)
ota = replace_once(ota, '/* ---- OTA receive state ---- */',
    '#include "timer_update_guard.inc"\n\n/* ---- OTA receive state ---- */')
ota = replace_once(ota, '        qix_ota_total  = p[13]',
    '        /* Lock before erase/init; reject a second attempt until reboot. */\n'
    '        if (!timer_update_begin()) { qix_send_ret_update(0); return; }\n'
    '        qix_ota_total  = p[13]')
ota = replace_once(ota, '!qix_ota_total || QIX_STAGE_BASE + qix_ota_total > QIX_STAGE_END',
    '!qix_ota_total || qix_ota_total > QIX_STAGE_END - QIX_STAGE_BASE')
ota = replace_once(ota, 'chunk_size != dlen || chunk_off != qix_ota_offset',
    'chunk_size != dlen || !dlen || dlen > QIX_MAX_PKT || chunk_off != qix_ota_offset ||\n'
    '            qix_ota_offset > qix_ota_total || dlen > qix_ota_total - qix_ota_offset')
ota = replace_once(ota, '    if (qix_rx_len + len > sizeof(qix_rx_buf)) {',
    '    /* Reject an oversized fragment before copying, independent of ATT MTU. */\n'
    '    if (len > sizeof(qix_rx_buf)) { qix_rx_len = 0; return; }\n'
    '    if (qix_rx_len + len > sizeof(qix_rx_buf)) {')
ota = replace_once(ota, '        u16 total = 6 + plen;',
    '        /* A corrupt declared length must not wrap total or stall resync. */\n'
    '        if (plen > sizeof(qix_rx_buf) - 6) { i++; continue; }\n'
    '        u16 total = 6 + plen;')
(rcsp / 'qix_ota_server.c').write_text(ota)
shutil.copyfile(ROOT / 'timer/firmware/timer_update_guard.inc', rcsp / 'timer_update_guard.inc')
raw = baseline('qix_raw_flash.c', '05cdfb7fb36044230ce179df327ae2b2d5366b9e5faef84b0fc46002f8d21293', rcsp)
raw = replace_once(raw, '        g_badge_update_active = 1;',
    '        extern void timer_update_latch(void);\n'
    '        timer_update_latch();\n        g_badge_update_active = 1;')
(rcsp / 'qix_raw_flash.c').write_text(raw)
keydir = SDK / 'apps/common/device/key'
key = baseline('adkey.c', '9c60fd088b78fbac0393f9a9bd56dd38d112ba55066a879d44bde3102d689d0f', keydir)
anchor = '    /* badge: hand the buttons to whoever owns the UI. */'
key = replace_once(key, anchor,
    '#ifdef CONFIG_BADGE_MENU\n'
    '    {\n'
    '        extern volatile u8 g_timer_key_now;\n'
    '        extern volatile u32 g_timer_key_sample_ms;\n'
    '        extern volatile u8 g_timer_key_released;\n'
    '        extern u32 timer_get_ms(void);\n'
    '        u8 current = NO_KEY;\n'
    '        if (press_min != 0xffff && ad_data > 8) {\n'
    '            for (i = 0; i < CONFIG_ADKEY_MAX_NUM; i++) {\n'
    '                if (ad_data <= __this->ad_value[i] && __this->ad_value[i] < 0xfffL) {\n'
    '                    current = __this->key_value[i]; break;\n'
    '                }\n'
    '            }\n'
    '        }\n'
    '        g_timer_key_now = current; /* UI debounces; never minimum-latch a chord. */\n'
    '        /* NO_KEY during press debounce is not evidence of release. */\n'
    '        g_timer_key_released = ad_data >= 3600 && !pb7_low && release_cnt >= 5;\n'
    '        g_timer_key_sample_ms = timer_get_ms();\n'
    '    }\n#endif\n' + anchor)
(keydir / 'adkey.c').write_text(key)
# Start recovery before the UI; its own task runs even when rendering is blocked.
appdir = SDK / 'apps/watch'
app = baseline('app_main.c', 'efb50e1019fd93f641450280999f3b3119b5c86e14f2574b6d3def6535cc925b', appdir)
app = replace_once(app, '#define TASK_PRIO_BASE  20',
    '#define TASK_PRIO_BASE  20\n#ifdef CONFIG_BADGE_MENU\n#include "timer_recovery.inc"\n#endif')
app = replace_once(app, 'const struct task_info task_info_table[] = {',
    'const struct task_info task_info_table[] = {\n#ifdef CONFIG_BADGE_MENU\n'
    '    {"timer_recover", 8 + TASK_PRIO_BASE, 0, 512, 0},\n'
    '    {"timer_beep", 6 + TASK_PRIO_BASE, 0, 512, 0},\n#endif')
app = replace_once(app, '    task_create(app_task_loop, NULL, "app_core");',
    '#ifdef CONFIG_BADGE_MENU\n'
    '    ASSERT(task_create(timer_recovery_task, NULL, "timer_recover") == 0);\n'
    '#endif\n    task_create(app_task_loop, NULL, "app_core");')
(appdir / 'app_main.c').write_text(app)
shutil.copyfile(ROOT / 'timer/firmware/timer_recovery.inc', appdir / 'timer_recovery.inc')
# The Debug readout (Grown-ups -> Debug) counts recovery-task loops.
if True:
    recovery = (ROOT / 'timer/firmware/timer_recovery.inc').read_text()
    recovery = replace_once(recovery, 'volatile u32 g_timer_ui_heartbeat;',
                            'volatile u32 g_timer_ui_heartbeat;\nvolatile u32 g_timer_recover_loops;')
    recovery = replace_once(recovery, '        timer_recovery_step(now);\n',
                            '        timer_recovery_step(now);\n        g_timer_recover_loops++;\n')
    (appdir / 'timer_recovery.inc').write_text(recovery)
# Never feed boot uptime or an unbounded missing-edge interval to the display scheduler.
lcddir = SDK / 'cpu/br35/ui_driver/lcd_drive'
lcd = baseline('lcd_drive.c', '32c8bafaca737f5b5fe35799cf62aafb570aa8fccee9252630f0cc1abb9fa37b', lcddir)
lcd = replace_once(lcd, 'static u32 te_frame_period = 16000;',
    '#include "timer_te_timing.h"\nstatic struct timer_te_sampler timer_te;\n'
    'static u32 te_frame_period = 16000;')
start = lcd.index('#if 1 //跑几次，取最小值即可')
end = lcd.index('\n#endif', start) + len('\n#endif')
lcd = lcd[:start] + '''    timer_te_sample(&timer_te, (u32)get_system_us(), __this->lcd_height,
                    &te_frame_period, &te_line_period);''' + lcd[end:]
lcd = replace_once(lcd, 'void lcd_te_signal_sync_init()\n{',
    'void lcd_te_signal_sync_init()\n{\n'
    '    memset(&timer_te, 0, sizeof(timer_te));\n    te_frame_period = 16000;')
# Debug counters: TE edges seen by the GPIO interrupt.
lcd = replace_once(lcd, 'static void te_signal_sync_int_handler(enum gpio_port port, u32 pin, enum gpio_irq_edge edge)\n{',
    'volatile u32 g_timer_te_edges;\n'
    'static void te_signal_sync_int_handler(enum gpio_port port, u32 pin, enum gpio_irq_edge edge)\n{\n'
    '    g_timer_te_edges++;')
(lcddir / 'lcd_drive.c').write_text(lcd)
shutil.copyfile(ROOT / 'timer/firmware/timer_te_timing.h', lcddir / 'timer_te_timing.h')
conf = replace_once(conf, '#define LV_USE_ARC        0', '#define LV_USE_ARC        1')
conf = replace_once(conf, '#define LV_USE_LINE       0', '#define LV_USE_LINE       1')
for size in (28, 48):
    conf = replace_once(conf, f'#define LV_FONT_MONTSERRAT_{size} 0',
                              f'#define LV_FONT_MONTSERRAT_{size} 1')
(UI / 'lvgl_main.c').write_text(main)
(UI / 'lv_conf.h').write_text(conf)
shutil.copyfile(ROOT / 'timer/core/little_timer.c', UI / 'little_timer_core.inc')
shutil.copyfile(ROOT / 'timer/core/little_timer.h', UI / 'little_timer.h')
shutil.copyfile(ROOT / 'timer/firmware/timer_buzzer.inc', UI / 'timer_buzzer.inc')
shutil.copyfile(ROOT / 'timer/firmware/timer_diag.inc', UI / 'timer_diag.inc')
shutil.copyfile(ROOT / 'timer/firmware/lt_font_ro.inc', UI / 'lt_font_ro.inc')
shutil.copyfile(ROOT / 'timer/firmware/little_timer_ui.h', UI / 'little_timer_ui.h')
# Large SDK fonts include scores of unused pictograms. Keep only the characters
# our UI uses so the application fits the fixed OEM OTA slot. Read pristine font
# sources from the pinned SDK commit each time (the badge patch doesn't edit 28/48).
sdk_repo = SDK.parent
for size, keep in ((28, 'set(range(32, 127))'), (48, 'set(map(ord, "0123456789: min"))')):
    relative = f'SDK/apps/common/ui/lvgl_v8/src/font/lv_font_montserrat_{size}.c'
    pristine = CACHE / f'font_{size}.c'
    pristine.write_bytes(subprocess.check_output(['git', '-C', str(sdk_repo), 'show', f'HEAD:{relative}']))
    with (CACHE / f'font_{size}-strip.log').open('w') as log:
        subprocess.run([sys.executable, str(ROOT / 'vendor/jieli-ble-badge-research/tools/strip_lvgl_font.py'),
                        str(pristine), str(UI / f'src/font/lv_font_montserrat_{size}.c'), keep],
                       stdout=log, check=True)
print('Applied Little Timer overlay. No device connection or flash performed.')
