/* Included in the upstream lvgl_main.c after its static update/power helpers.
 * All model calls and UI changes occur on the LVGL task, never in an ISR.
 * This is a reference-board candidate, not a verified driver configuration
 * for our physical badge. See docs/hardware.md before installation. */
#include "little_timer_core.inc"
#include "lt_font_ro.inc" /* ă â î ș ț; falls back to Montserrat for the rest */
extern u8 get_charge_online_flag(void);
extern int lcd_drv_backlight_ctrl(u8 percent);

static lv_obj_t *lt_root, *lt_time_label, *lt_arc, *lt_confirm;
static lv_obj_t *lt_parent;
static int lt_drawn_phase = -1, lt_drawn_selection = -2;
static u32 lt_shown_seconds = 0xffffffffu, lt_shown_progress = 0xffffffffu;
static u8 lt_screen_off, lt_alert_enabled;
static u32 lt_alert_start, lt_confirm_since;
#define LT_CONFIRM_MS 6000u /* "Oprim acum?" gives up after this */
static int lt_alert_color = -1, lt_observed_phase = -1;
static u8 lt_single_key = NO_KEY, lt_chord_seen, lt_chord_fired, lt_chord_timing;
static u32 lt_chord_since;
static int lt_press_phase, lt_update_state = -1;
static lv_obj_t *lt_restart_label;
static u8 lt_restart_confirm;
static u32 lt_restart_since;
static int lt_backlight = -1;
/* Recalled from hands-on use, not verified: bottom = old cancel key (ADKEY0); top is ADKEY1. */
#define LT_TOP_KEY KEY_AD_NUM1
#define LT_BOTTOM_KEY KEY_AD_NUM0
#define LT_VERSION "v9"
/* Grown-ups entry: hold both buttons 3 s -> "Doar pentru adulți" lock screen, then
 * tap the screen edge top, right, bottom, left. Any other tap closes it.
 * Keeping both buttons held 10 s opens Update directly (no touch needed). */
#define LT_BOTH_HOLD_MS 3000u
#define LT_UPDATE_HOLD_MS 10000u
#define LT_LOCK_TIMEOUT_MS 15000u
#define LT_PARENT_IDLE_MS 60000u
#define LT_ALERT_INTERVAL_MS 500u
/* Battery saving: the screen goes dark after this long untouched (no tap, no
 * button). Never while the timer runs. Either button wakes it. */
#define LT_SLEEP_IDLE_MS (2u * 60000u)    /* Pick your time / Ready */
#define LT_SLEEP_LONG_MS (10u * 60000u)   /* Paused / All done */
static lv_obj_t *lt_lock, *lt_lock_dots[4], *lt_info_label, *lt_debug_label;
static u8 lt_lock_step;
static u32 lt_lock_since, lt_info_since;
static lv_obj_t *lt_sound_label;
#include "timer_buzzer.inc"
#include "timer_diag.inc"   /* Grown-ups -> Debug: on/off */

static void lt_backlight_set(u8 percent)
{
    if (lt_backlight != percent) {
        lcd_drv_backlight_ctrl(percent);
        lt_backlight = percent;
    }
}

static void lt_display_set(u8 on)
{
    extern int lcd_drv_backlight_ctrl(u8 percent);
    extern void badge_touch_set_enable(u8 en);
    /* Enabling an already-live AXS5106L schedules a costly hardware reset. */
    if (lt_screen_off != (u8)!on) badge_touch_set_enable(on);
    if (on) lv_disp_trig_activity(NULL); /* restart the sleep countdown */
    lt_screen_off = !on;
    lt_backlight_set(on ? (get_charge_online_flag() ? 10 : 30) : 0);
    if (on) lv_obj_invalidate(lv_scr_act());
    /* Keep the panel/CPU running: no unverified power-off or LCD re-init path. */
}
static u8 lt_prev_key = NO_KEY, lt_raw_key = NO_KEY;
static u32 lt_raw_since;
static const u32 lt_tiles[5] = {0xf5d181, 0xbdd9aa, 0xb6d9db, 0xc9bee1, 0xedb4a1};
static const u32 lt_rings[5] = {0xc38b28, 0x78a359, 0x539da4, 0x9580b9, 0xcf8971};

static void lt_style_screen(lv_obj_t *o)
{
    lv_obj_clear_flag(o, LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_set_style_bg_color(o, lv_color_hex(0xfffaf0), 0);
    lv_obj_set_style_bg_opa(o, LV_OPA_COVER, 0);
    lv_obj_set_style_text_color(o, lv_color_hex(0x263d36), 0);
    lv_obj_set_style_pad_all(o, 0, 0);
}

static lv_obj_t *lt_label(lv_obj_t *parent, const char *text, int x, int y,
                          int width, const lv_font_t *font)
{
    lv_obj_t *label = lv_label_create(parent);
    lv_label_set_text(label, text);
    lv_obj_set_width(label, width);
    lv_obj_set_pos(label, x, y);
    lv_obj_set_style_text_align(label, LV_TEXT_ALIGN_CENTER, 0);
    lv_obj_set_style_text_font(label, font, 0);
    return label;
}

static lv_obj_t *lt_button(lv_obj_t *parent, const char *text, int x, int y,
                           int width, int height, u32 color, lv_event_cb_t cb)
{
    lv_obj_t *b = lv_btn_create(parent);
    lv_obj_set_pos(b, x, y);
    lv_obj_set_size(b, width, height);
    lv_obj_set_style_bg_color(b, lv_color_hex(color), 0);
    lv_obj_set_style_radius(b, 24, 0);
    lv_obj_set_style_shadow_width(b, 0, 0);
    lv_obj_set_style_pad_all(b, 0, 0);
    lv_obj_set_ext_click_area(b, 6); /* a near miss still counts */
    /* The default theme's button text is dark grey: use white on dark colours. */
    u32 luma = ((color >> 16 & 0xff) * 299 + (color >> 8 & 0xff) * 587 + (color & 0xff) * 114) / 1000;
    lv_obj_set_style_text_color(b, luma < 160 ? lv_color_white() : lv_color_hex(0x263d36), 0);
    lv_obj_t *label = lv_label_create(b);
    lv_label_set_text(label, text);
    lv_obj_set_style_text_font(label, &lt_font_ro_28, 0);
    lv_obj_center(label);
    /* CLICKED, not SHORT_CLICKED: a press held past LVGL's 400 ms long-press
     * time (a firm or slow press, or the port's simulated slide after a tap that
     * moved a little) sent no SHORT_CLICKED, so the tap seemed ignored. */
    if (cb) lv_obj_add_event_cb(b, cb, LV_EVENT_CLICKED, NULL);
    return b;
}

/* Play / pause / stop picture before a button's text, for a child who can't
 * read yet. Drawn from plain shapes: the large font has no symbol glyphs. */
enum { LT_PIC_PLAY, LT_PIC_PAUSE, LT_PIC_STOP };
static lv_obj_t *lt_pic_box(lv_obj_t *parent, int x, int y, int w, int h)
{
    lv_obj_t *o = lv_obj_create(parent);
    lv_obj_remove_style_all(o);
    lv_obj_set_pos(o, x, y);
    lv_obj_set_size(o, w, h);
    lv_obj_clear_flag(o, LV_OBJ_FLAG_CLICKABLE);
    return o;
}
static void lt_button_pic(lv_obj_t *b, int pic)
{
    /* Filled triangle: one thick zigzag line across it. */
    static const lv_point_t play[] = {{2,1},{2,19},{5,17},{5,3},{8,4},{8,16},{11,14},
                                      {11,6},{14,8},{14,12},{17,10}};
    lv_color_t ink = lv_obj_get_style_text_color(b, LV_PART_MAIN); /* match the text */
    lv_obj_t *box = lt_pic_box(b, 0, 0, 20, 20);
    if (pic == LT_PIC_PLAY) {
        lv_obj_t *line = lv_line_create(box);
        lv_line_set_points(line, play, sizeof(play) / sizeof(play[0]));
        lv_obj_set_style_line_width(line, 3, 0);
        lv_obj_set_style_line_color(line, ink, 0);
        lv_obj_clear_flag(line, LV_OBJ_FLAG_CLICKABLE);
    } else {
        for (int n = 0; n < (pic == LT_PIC_PAUSE ? 2 : 1); n++) {
            lv_obj_t *r = pic == LT_PIC_PAUSE ? lt_pic_box(box, 3 + n * 9, 1, 6, 18)
                                              : lt_pic_box(box, 1, 1, 18, 18);
            lv_obj_set_style_bg_color(r, ink, 0);
            lv_obj_set_style_bg_opa(r, LV_OPA_COVER, 0);
            lv_obj_set_style_radius(r, 2, 0);
        }
    }
    lv_obj_move_to_index(box, 0); /* picture first, then the text */
    lv_obj_set_flex_flow(b, LV_FLEX_FLOW_ROW);
    lv_obj_set_flex_align(b, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER, LV_FLEX_ALIGN_CENTER);
    lv_obj_set_style_pad_column(b, 10, 0);
}

/* Tiny vector pictures: no flash assets and no font-dependent emoji. */
static void lt_line(lv_obj_t *parent, const lv_point_t *points, int count,
                    int x, int y)
{
    lv_obj_t *line = lv_line_create(parent);
    lv_line_set_points(line, points, count);
    lv_obj_set_pos(line, x, y);
    lv_obj_set_style_line_width(line, 2, 0);
    lv_obj_set_style_line_color(line, lv_color_hex(0x263d36), 0);
    lv_obj_clear_flag(line, LV_OBJ_FLAG_CLICKABLE);
}

static void lt_icon(lv_obj_t *parent, int icon, int x, int y)
{
    static const lv_point_t sun[] = {{12,5},{17,7},{19,12},{17,17},{12,19},{7,17},{5,12},{7,7},{12,5}};
    static const lv_point_t rays[][2] = {{{12,0},{12,3}},{{12,21},{12,24}},{{0,12},{3,12}},{{21,12},{24,12}}};
    static const lv_point_t sprout[] = {{12,24},{12,12},{4,11},{1,3},{9,4},{12,12},{14,3},{23,0},{22,9},{12,12}};
    static const lv_point_t fish[] = {{1,12},{7,6},{15,6},{19,9},{24,4},{24,20},{19,15},{15,18},{7,18},{1,12}};
    static const lv_point_t moon[] = {{17,1},{7,3},{2,10},{3,18},{10,23},{19,21},{23,16},{15,16},{10,10},{11,4},{17,1}};
    static const lv_point_t star[] = {{12,0},{16,8},{24,9},{18,15},{20,24},{12,19},{4,24},{6,15},{0,9},{8,8},{12,0}};
    switch (icon) {
    case 0: lt_line(parent, sun, 9, x, y); for(int i=0;i<4;i++) lt_line(parent, rays[i], 2, x, y); break;
    case 1: lt_line(parent, sprout, 10, x, y); break;
    case 2: lt_line(parent, fish, 10, x, y); break;
    case 3: lt_line(parent, moon, 11, x, y); break;
    default: lt_line(parent, star, 11, x, y); break;
    }
}

static void lt_action_cb(lv_event_t *e) { (void)e; if (!lt_screen_off) lt_action(timer_get_ms()); }
static void lt_back_cb(lv_event_t *e) { (void)e; if (!lt_screen_off) lt_back(); }
static void lt_select_cb(lv_event_t *e)
{
    if (!lt_screen_off) lt_select((int)(uintptr_t)lv_event_get_user_data(e));
}
/* Stop: a big, separate "Oprim acum?" screen instead of a small double
 * tap. The countdown keeps running underneath; Keep going, the bottom button,
 * switching the screen off or 6 s without an answer all return to it. */
static void lt_cancel_cb(lv_event_t *e)
{
    (void)e;
    int p = lt_phase_get();
    if (lt_screen_off || (p != LT_RUNNING && p != LT_PAUSED)) return;
    lt_confirm_since = timer_get_ms();
    lv_scr_load(lt_confirm);
}
static void lt_confirm_keep_cb(lv_event_t *e)
{
    (void)e;
    if (lv_scr_act() == lt_confirm) lv_scr_load(lt_root);
}
static void lt_confirm_stop_cb(lv_event_t *e)
{
    (void)e;
    if (lt_screen_off || lv_scr_act() != lt_confirm) return;
    int p = lt_phase_get();
    if (p == LT_RUNNING || p == LT_PAUSED) lt_reset();
    lv_scr_load(lt_root);
}
/* All done: Again = the same time, back on Ready; Done = Pick your time. */
static void lt_again_cb(lv_event_t *e)
{
    (void)e;
    if (lt_screen_off) return;
    int i = lt_selection();
    if (lt_phase_get() == LT_FINISHED && lt_action(timer_get_ms()) && lt_phase_get() == LT_CHOOSE)
        lt_select(i);
}
static void lt_info_refresh(u32 now)
{
    extern u8 get_vbat_percent(void);
    lt_info_since = now;
    lv_label_set_text_fmt(lt_info_label, "Battery %u%%  |  %s",
                          (unsigned)get_vbat_percent(), LT_VERSION);
}

static void lt_parent_open(void)
{
    lt_restart_confirm = 0;
    lv_label_set_text(lt_restart_label, "Restart");
    lt_info_refresh(timer_get_ms());
    if (!lt_screen_off) lv_scr_load(lt_parent);
}

/* Secret pattern: which edge zone a tap is in. 0 top, 1 right, 2 bottom,
 * 3 left; -1 for the middle of the screen (always a wrong tap). */
static int lt_lock_zone(int x, int y)
{
    int dx = x - 180, dy = y - 180;
    int ax = dx < 0 ? -dx : dx, ay = dy < 0 ? -dy : dy;
    if (dx * dx + dy * dy < 90 * 90) return -1;
    if (ay >= ax) return dy < 0 ? 0 : 2;
    return dx > 0 ? 1 : 3;
}

static void lt_lock_progress(void)
{
    for (int n = 0; n < 4; n++)
        lv_obj_set_style_bg_color(lt_lock_dots[n],
            lv_color_hex(n < lt_lock_step ? 0x347c64 : 0xe8e8d9), 0);
}

static void lt_lock_close(void)
{
    lt_lock_step = 0;
    if (lv_scr_act() == lt_lock) lv_scr_load(lt_root);
}

static void lt_lock_open(void)
{
    if (g_on_update_scr || timer_update_controls_locked()) return;
    u32 now = timer_get_ms();
    lt_hold_end(now);
    lt_alert_enabled = 0; /* a grown-up is here: silence a finished alert */
    if (g_warn_active) badge_warn_dismiss();
    if (g_charge_active) { badge_charge_screen_exit(); lt_backlight = -1; }
    lt_display_set(1);
    lt_lock_step = 0;
    lt_lock_since = now;
    lt_lock_progress();
    lv_scr_load(lt_lock);
}

static void lt_lock_tap_cb(lv_event_t *e)
{
    (void)e;
    lv_indev_t *in = lv_indev_get_act();
    if (lt_screen_off || !in || lv_scr_act() != lt_lock) return;
    lv_point_t p;
    lv_indev_get_point(in, &p);
    if (lt_lock_zone(p.x, p.y) != lt_lock_step) { lt_lock_close(); return; }
    lt_lock_since = timer_get_ms();
    if (++lt_lock_step < 4) { lt_lock_progress(); return; }
    lt_lock_step = 0;
    lt_parent_open();
}
static void lt_update_open_cb(lv_event_t *e)
{
    /* Update entry must not depend on a touchscreen hold. Never restart a live
     * transfer: upstream update_open_cb resets its active flag on entry. */
    if ((e && lt_screen_off) || g_on_update_scr || timer_update_controls_locked()) return;
    u32 now = timer_get_ms();
    if (lt_phase_get() == LT_RUNNING) lt_action(now);
    lt_hold_end(now);
    if (g_warn_active) badge_warn_dismiss();
    if (g_charge_active) { badge_charge_screen_exit(); lt_backlight = -1; }
    lt_restart_confirm = 0;
    lt_display_set(1); /* charge-exit restores brightness: override it afterwards */
    lt_update_state = -1; /* upstream entry replaces the label on every visit */
    update_open_cb(e);
}
static void lt_parent_back_cb(lv_event_t *e)
{
    (void)e;
    lt_restart_confirm = 0;
    lv_label_set_text(lt_restart_label, "Restart");
    lv_scr_load(lt_root);
}

static void lt_sound_cb(lv_event_t *e)
{
    (void)e;
    if (lt_screen_off || timer_update_controls_locked()) return;
    /* loud -> quiet -> off -> loud; choosing loud or quiet plays a sample */
    if (!lt_sound_on) { lt_sound_on = 1; lt_buzz_quiet = 0; }
    else if (!lt_buzz_quiet) lt_buzz_quiet = 1;
    else lt_sound_on = 0;
    lv_label_set_text(lt_sound_label, !lt_sound_on ? "Sound: off" :
                      (lt_buzz_quiet ? "Sound: quiet" : "Sound: loud"));
    lt_buzz_testing = 0;
    if (lt_sound_on) lt_buzz_test(timer_get_ms());
}

static void lt_debug_cb(lv_event_t *e)
{
    (void)e;
    if (lt_screen_off) return;
    lt_diag_set(!lt_diag_on);
    lv_label_set_text(lt_debug_label, lt_diag_on ? "Debug: on" : "Debug: off");
}

static void lt_restart_cb(lv_event_t *e)
{
    extern int timer_request_restart(void);
    (void)e;
    if (lt_screen_off || timer_update_controls_locked()) return;
    u32 now = timer_get_ms();
    if (!lt_restart_confirm || (u32)(now - lt_restart_since) >= 3000u) {
        lt_restart_confirm = 1;
        lt_restart_since = now;
        lv_label_set_text(lt_restart_label, "Restart now?");
        return;
    }
    lt_restart_confirm = 0;
    lv_label_set_text(lt_restart_label,
        timer_request_restart() ? "Restarting..." : "Busy: try later");
}

static void lt_star_bob(void *object, int32_t y)
{
    lv_obj_set_y((lv_obj_t *)object, y);
}

static void lt_ui_render(void)
{
    int p = lt_phase_get(), i = lt_selection();
    if (p != lt_drawn_phase || i != lt_drawn_selection) {
        lt_drawn_phase = p;
        lt_drawn_selection = i;
            lv_obj_set_style_bg_color(lt_root, lv_color_hex(0xfffaf0), 0);
        lv_obj_clean(lt_root);
        lt_time_label = lt_arc = NULL;
        lt_shown_seconds = lt_shown_progress = 0xffffffffu;
        if (p == LT_CHOOSE) {
            static const int positions[5][2] = {{141,68},{232,135},{195,226},{87,226},{50,135}};
            /* No visible way into Grown-ups: both buttons + secret taps. */
            lt_label(lt_root, "Alege timpul", 50, 31, 260, &lt_font_ro_28);
            for (int n=0; n<5; n++) {
                lv_obj_t *b = lt_button(lt_root, "", positions[n][0], positions[n][1], 78, 78, lt_tiles[n], NULL);
                lv_obj_set_style_text_color(b, lv_color_hex(0x263d36), 0);
                lv_obj_add_event_cb(b, lt_select_cb, LV_EVENT_CLICKED, (void *)(uintptr_t)n);
                lt_icon(b, n, 27, 5);
                char number[4]; sprintf(number, "%u", (unsigned)lt_preset_minutes(n));
                lt_label(b, number, 0, 28, 78, &lt_font_ro_28);
                lt_label(b, "min", 0, 59, 78, &lt_font_ro_14);
            }
        } else if (p == LT_READY) {
            lv_obj_set_style_bg_color(lt_root, lv_color_hex(lt_tiles[i]), 0); /* her tile's colour */
            lt_label(lt_root, "Ești gata?", 50, 40, 260, &lt_font_ro_28);
            lt_icon(lt_root, i, 168, 88);
            char text[16]; sprintf(text, "%u min", (unsigned)lt_preset_minutes(i));
            lt_label(lt_root, text, 40, 120, 280, &lv_font_montserrat_48);
            lt_button_pic(lt_button(lt_root, "Pornește", 70, 186, 220, 70, 0x347c64, lt_action_cb), LT_PIC_PLAY);
            lv_obj_t *b = lt_button(lt_root, "Înapoi", 100, 266, 160, 52, 0xfffaf0, lt_back_cb);
            lv_obj_set_style_text_color(b, lv_color_hex(0x263d36), 0);
        } else if (p == LT_RUNNING || p == LT_PAUSED) {
            lt_arc = lv_arc_create(lt_root);
            lv_obj_set_size(lt_arc, 306, 306);
            lv_obj_set_pos(lt_arc, 27, 27);
            lv_arc_set_rotation(lt_arc, 270);
            lv_arc_set_bg_angles(lt_arc, 0, 360);
            lv_arc_set_range(lt_arc, 0, 1000);
            lv_obj_remove_style(lt_arc, NULL, LV_PART_KNOB);
            lv_obj_clear_flag(lt_arc, LV_OBJ_FLAG_CLICKABLE);
            lv_obj_set_style_arc_color(lt_arc, lv_color_hex(0xe8e8d9), LV_PART_MAIN);
            lv_obj_set_style_arc_width(lt_arc, 13, LV_PART_MAIN);
            lv_obj_set_style_arc_color(lt_arc, lv_color_hex(lt_rings[i]), LV_PART_INDICATOR);
            lv_obj_set_style_arc_width(lt_arc, 13, LV_PART_INDICATOR);
            lv_obj_set_style_arc_opa(lt_arc, p == LT_PAUSED ? LV_OPA_50 : LV_OPA_COVER, LV_PART_INDICATOR);
            lt_label(lt_root, p == LT_RUNNING ? "Timpul trece" : "Facem o pauză", 70, 56, 220, &lt_font_ro_14);
            lt_icon(lt_root, i, 168, 82);
            lt_time_label = lt_label(lt_root, "", 40, 112, 280, &lv_font_montserrat_48);
            lt_button_pic(lt_button(lt_root, p == LT_RUNNING ? "Pauză" : "Continuă", 85, 178, 190, 58,
                                    0x347c64, lt_action_cb), p == LT_RUNNING ? LT_PIC_PAUSE : LT_PIC_PLAY);
            lt_button_pic(lt_button(lt_root, "Oprește", 97, 248, 166, 48, 0xc9705a, lt_cancel_cb), LT_PIC_STOP);

        } else {
            lt_label(lt_root, "Gata!", 50, 64, 260, &lt_font_ro_28);
            lv_obj_t *star = lv_obj_create(lt_root);
            lv_obj_remove_style_all(star);
            lv_obj_set_size(star, 28, 28);
            lv_obj_set_pos(star, 166, 132);
            lt_icon(star, 4, 1, 1);
            lv_anim_t animation;
            lv_anim_init(&animation);
            lv_anim_set_var(&animation, star);
            lv_anim_set_exec_cb(&animation, lt_star_bob);
            lv_anim_set_values(&animation, 132, 123);
            lv_anim_set_time(&animation, 900);
            lv_anim_set_playback_time(&animation, 900);
            lv_anim_set_repeat_count(&animation, LV_ANIM_REPEAT_INFINITE);
            lv_anim_start(&animation);
            lt_label(lt_root, "Bravo!", 50, 166, 260, &lt_font_ro_28);
            lt_button(lt_root, "Am terminat", 80, 208, 200, 58, 0x347c64, lt_action_cb);
            char again[16]; sprintf(again, "Încă %u min", (unsigned)lt_preset_minutes(i));
            lv_obj_t *b = lt_button(lt_root, again, 105, 276, 150, 44, 0xfffaf0, lt_again_cb);
            lv_obj_set_style_text_color(b, lv_color_hex(0x263d36), 0);
            lv_obj_set_style_text_font(lv_obj_get_child(b, 0), &lt_font_ro_14, 0);
        }
    }
    if (lt_time_label) {
        unsigned s = lt_seconds_left(), progress = lt_progress();
        if (s != lt_shown_seconds) {
            char text[12];
            sprintf(text, "%u:%02u", s/60, s%60);
            lv_label_set_text(lt_time_label, text);
            lt_shown_seconds = s;
        }
        if (progress != lt_shown_progress) {
            /* The disappearing edge advances clockwise from twelve o'clock. */
            lv_arc_set_angles(lt_arc, (1000u - progress) * 360u / 1000u, 360);
            lt_shown_progress = progress;
        }
    }
}

static void lt_ui_init(void)
{
    extern int lcd_drv_backlight_ctrl(u8 percent);
    extern void badge_touch_set_enable(u8 en);
    lt_reset();
    lt_buzz_init();
    lt_screen_off = lt_alert_enabled = 0;
    lt_observed_phase = LT_CHOOSE;
    g_bright_idx = 1; /* Upstream charge/wake helpers also restore 30%. */
    lt_root = lv_obj_create(NULL);
    lt_style_screen(lt_root);
    /* Upstream exit/warning/charging helpers return here. No tool menus are built.
     * No keypad group is allocated: raw ADKEY edges below own both keys. */
    g_menu_scr = g_settings_scr = lt_root;
    lt_parent = lv_obj_create(NULL);
    lt_style_screen(lt_parent);
    lt_label(lt_parent, "Grown-ups", 50, 20, 260, &lt_font_ro_28);
    lt_info_label = lt_label(lt_parent, "", 50, 56, 260, &lt_font_ro_14);
    lv_obj_set_style_text_color(lt_info_label, lv_color_hex(0x627468), 0);
    lv_obj_t *b = lt_button(lt_parent, "Update", 80, 80, 200, 44, 0x347c64, lt_update_open_cb);
    b = lt_button(lt_parent, "Sound: loud", 80, 130, 200, 44, 0x4f6f8f, lt_sound_cb);
    lt_sound_label = lv_obj_get_child(b, 0);
    b = lt_button(lt_parent, "Debug: off", 80, 180, 200, 44, 0x6f6f8f, lt_debug_cb);
    lt_debug_label = lv_obj_get_child(b, 0);
    b = lt_button(lt_parent, "Restart", 80, 230, 200, 44, 0x866244, lt_restart_cb);
    lt_restart_label = lv_obj_get_child(b, 0);
    lt_button(lt_parent, "Back", 100, 282, 160, 40, 0x627468, lt_parent_back_cb);
    /* Lock screen: the whole screen takes taps; dots show pattern progress. */
    lt_lock = lv_obj_create(NULL);
    lt_style_screen(lt_lock);
    lv_obj_add_flag(lt_lock, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_add_event_cb(lt_lock, lt_lock_tap_cb, LV_EVENT_PRESSED, NULL);
    lt_label(lt_lock, "Doar pentru adulți", 40, 132, 280, &lt_font_ro_28);
    for (int n = 0; n < 4; n++) {
        lt_lock_dots[n] = lv_obj_create(lt_lock);
        lv_obj_remove_style_all(lt_lock_dots[n]);
        lv_obj_set_size(lt_lock_dots[n], 14, 14);
        lv_obj_set_pos(lt_lock_dots[n], 129 + n * 28, 190);
        lv_obj_set_style_radius(lt_lock_dots[n], LV_RADIUS_CIRCLE, 0);
        lv_obj_set_style_bg_opa(lt_lock_dots[n], LV_OPA_COVER, 0);
        lv_obj_clear_flag(lt_lock_dots[n], LV_OBJ_FLAG_CLICKABLE);
    }
    lt_confirm = lv_obj_create(NULL);
    lt_style_screen(lt_confirm);
    lt_label(lt_confirm, "Oprim acum?", 30, 74, 300, &lt_font_ro_28);
    lt_button_pic(lt_button(lt_confirm, "Continuăm", 70, 128, 220, 66, 0x347c64, lt_confirm_keep_cb), LT_PIC_PLAY);
    lt_button_pic(lt_button(lt_confirm, "Oprim", 105, 214, 150, 54, 0xc9705a, lt_confirm_stop_cb), LT_PIC_STOP);
    g_update_scr = lv_obj_create(NULL);
    lt_style_screen(g_update_scr);
    g_update_lbl = lt_label(g_update_scr, "UPDATE", 35, 100, 290, &lt_font_ro_14);
    lv_obj_set_style_text_color(g_update_lbl, lv_color_white(), 0);
    g_update_keytgt = lt_button(g_update_scr, "Back", 100, 250, 160, 48, 0x627468, update_back_cb);
    lt_ui_render();
    lv_scr_load(lt_root);
    lt_backlight = -1;
    lt_backlight_set(30);
    badge_touch_set_enable(1);
}

/* Normal physical actions belong to this loop; restart has its own task.
 * The charge helper is intentionally
 * not called: it consumes the producer-owned key and can wait for release. */
static void lt_ui_tick_body(void)
{
    extern volatile u8 g_timer_key_now;
    extern u8 get_charge_online_flag(void);
    u32 now = timer_get_ms();
    if (lt_restart_confirm && (u32)(now - lt_restart_since) >= 3000u) {
        lt_restart_confirm = 0;
        lv_label_set_text(lt_restart_label, "Restart");
    }
    int before = lt_observed_phase;
    lt_tick(now);
    lt_observed_phase = lt_phase_get();
    if (before != LT_FINISHED && lt_phase_get() == LT_FINISHED) {
        lt_alert_enabled = 1;
        lt_alert_start = now;
        lt_alert_color = -1;
        if (g_charge_active) { badge_charge_screen_exit(); lt_backlight = -1; }
        if (!g_on_update_scr) {
            lv_scr_load(lt_root);
            lt_display_set(1);
        }
        /* A release of a key already held at expiry must not dismiss the alert. */
        lt_single_key = NO_KEY;
    }
    if (lt_phase_get() != LT_FINISHED) lt_alert_enabled = 0;
    lt_buzz_update(now, lt_alert_enabled, lt_alert_start);
    if (lv_scr_act() == lt_confirm &&
        (lt_screen_off || (u32)(now - lt_confirm_since) >= LT_CONFIRM_MS ||
         (lt_phase_get() != LT_RUNNING && lt_phase_get() != LT_PAUSED)))
        lv_scr_load(lt_root);
    lt_ui_render();

    u8 raw = g_timer_key_now;
    u8 changed = 0;
    if (raw != lt_raw_key) { lt_raw_key = raw; lt_raw_since = now; }
    if ((u32)(now - lt_raw_since) >= 25 && raw != lt_prev_key) {
        lt_prev_key = raw;
        changed = 1;
        lv_disp_trig_activity(NULL); /* buttons count as activity for sleep */
    }
    if (timer_update_controls_locked()) {
        lt_single_key = NO_KEY;
        lt_chord_seen = 1; /* require full release before accepting another action */
        lt_chord_timing = 0;
        lt_hold_end(now);
    } else {
        if (changed && raw == KEY_AD_NUM2) {
            lt_chord_seen = 1;
            lt_single_key = NO_KEY;
            lt_hold_end(now);
        }
        /* Current ADC classification feeds the 25 ms debounce: tolerate a brief
         * glitch, but reset after a stable partial release. Never fire during an
         * unconfirmed release at the deadline, even if the held state is BOTH. */
        if (lt_prev_key != KEY_AD_NUM2) lt_chord_timing = 0;
        else if (lt_chord_fired < 2) {
            if (!lt_chord_timing) { lt_chord_timing = 1; lt_chord_since = now; }
            u32 held = now - lt_chord_since;
            if (raw == KEY_AD_NUM2 && held >= LT_UPDATE_HOLD_MS) {
                lt_chord_fired = 2;
                lt_update_open_cb(NULL); /* touch-free route to Update */
            } else if (raw == KEY_AD_NUM2 && !lt_chord_fired && held >= LT_BOTH_HOLD_MS) {
                lt_chord_fired = 1;
                lt_lock_open();
            }
        }
        if (changed && raw == NO_KEY) {
            if (!lt_chord_seen) {
                if (lt_single_key == LT_TOP_KEY) {
                    lt_hold_end(now);
                                    if (!lt_screen_off) lt_alert_enabled = 0;
                    lt_display_set(lt_screen_off);
                } else if (lt_single_key == LT_BOTTOM_KEY && lt_screen_off) {
                    /* Dark screen: the bottom button only wakes it. */
                    if (g_charge_active) badge_charge_render();
                    lt_display_set(1);
                } else if (lt_single_key == LT_BOTTOM_KEY && !lt_screen_off) {
                    lt_hold_end(now);
                    if (g_on_update_scr) update_back_cb(NULL);
                    else if (g_warn_active) badge_warn_dismiss();
                    else if (g_charge_active) { badge_charge_render(); lt_display_set(1); }
                    else if (lv_scr_act() == lt_parent) lt_parent_back_cb(NULL);
                    else if (lv_scr_act() == lt_lock) lt_lock_close();
                    else if (lv_scr_act() == lt_confirm) lt_confirm_keep_cb(NULL);
                    else if (lt_press_phase < LT_RUNNING) lt_next();
                    else if (lt_phase_get() >= LT_RUNNING) lt_action(now);
                    /* If the long cancel already reset the model, do nothing. */
                }
            }
            lt_single_key = NO_KEY;
            lt_chord_seen = lt_chord_fired = lt_chord_timing = 0;
        } else if (changed && raw != NO_KEY && raw != KEY_AD_NUM2 && !lt_chord_seen) {
            lt_single_key = raw;
            lt_press_phase = lt_phase_get();
            if (raw == LT_BOTTOM_KEY && !lt_screen_off && !g_on_update_scr &&
                !g_charge_active && !g_warn_active && lv_scr_act() == lt_root)
                lt_hold_begin(now);
        }
        /* A read-only connection can end with both keys already released. */
        if (!changed && raw == NO_KEY && lt_prev_key == NO_KEY) {
            lt_chord_seen = lt_chord_fired = lt_chord_timing = 0;
            lt_single_key = NO_KEY;
        }
    }

    /* Grown-up screens close themselves: lock after 15 s without the next
     * correct tap, the menu after a minute untouched, both when the screen
     * is switched off. */
    if (lv_scr_act() == lt_lock &&
        (lt_screen_off || (u32)(now - lt_lock_since) >= LT_LOCK_TIMEOUT_MS))
        lt_lock_close();
    if (lv_scr_act() == lt_parent) {
        if (lt_screen_off || lv_disp_get_inactive_time(NULL) >= LT_PARENT_IDLE_MS)
            lt_parent_back_cb(NULL);
        else if ((u32)(now - lt_info_since) >= 2000u)
            lt_info_refresh(now);
    }

    u8 charging = get_charge_online_flag();
    /* Also handles plug/unplug while the finished alert owns the display. */
    lt_backlight_set(lt_screen_off ? 0 : (charging ? 10 : 30));
    /* Charging takes over the display, except from an open grown-up screen. */
    if (charging && !g_charge_active && !g_on_update_scr &&
        lv_scr_act() != lt_parent && lv_scr_act() != lt_lock && lv_scr_act() != lt_confirm &&
        !timer_update_controls_locked() && lt_phase_get() != LT_FINISHED) {
        badge_charge_screen_enter();
        lt_backlight = -1; /* inherited helper wrote backlight directly */
        lt_display_set(0);
    }
    if (g_charge_active) {
        if (!charging) { badge_charge_screen_exit(); lt_backlight = -1; lt_display_set(1); }
        else {
            static u32 charge_refresh;
            if ((u32)(now - charge_refresh) >= 1000u) { charge_refresh = now; badge_charge_render(); }
            lt_hold_end(now);
            return;
        }
    }
    if (g_warn_active) {
        if ((u32)(now - g_warn_show_ms) > BADGE_WARN_TIMEOUT_MS) badge_warn_dismiss();
        return;
    }
    if (g_on_update_scr) {
        int busy = timer_update_controls_locked();
        int state = timer_update_is_locked() ? 2 : (busy ? 1 : 0);
        if (lt_update_state != state) {
            lt_update_state = state;
            lv_label_set_text(g_update_lbl, state == 2 ? "UPDATE LOCKED\nDo not power off\nIf failed: restart before retry" :
                (state == 1 ? "CONNECTED\nControls locked" : "UPDATE MODE\nWaiting for connection\nBottom button = back"));
        }
        if (busy) lv_obj_add_state(g_update_keytgt, LV_STATE_DISABLED);
        else lv_obj_clear_state(g_update_keytgt, LV_STATE_DISABLED);
        if (busy && lt_screen_off) lt_display_set(1);
        /* Reconcile charger transitions as well as charge-screen exit. */
        lt_backlight_set(lt_screen_off ? 0 : (charging ? 10 : 30));
        return;
    }
    if (lt_alert_enabled && !lt_screen_off && lv_scr_act() == lt_root) {
        static const u32 colors[] = {0xf5d181, 0x75d9cb, 0xe99aca, 0x96c8f0, 0xbdd970};
        int color = ((u32)(now - lt_alert_start) / LT_ALERT_INTERVAL_MS) % 5;
        if (color != lt_alert_color) {
            lt_alert_color = color;
            lv_obj_set_style_bg_color(lt_root, lv_color_hex(colors[color]), 0);
        }
    }
    /* Battery saving on the timer screens. */
    static int sleep_phase = -1;
    int phase = lt_phase_get();
    if (phase != sleep_phase) { sleep_phase = phase; lv_disp_trig_activity(NULL); }
    u32 limit = phase == LT_RUNNING ? 0 :
                (phase == LT_CHOOSE || phase == LT_READY ? LT_SLEEP_IDLE_MS : LT_SLEEP_LONG_MS);
    if (limit && !lt_screen_off && lv_scr_act() == lt_root &&
        lv_disp_get_inactive_time(NULL) >= limit) {
        lt_hold_end(now);
            if (lt_alert_enabled) {
            lt_alert_enabled = 0; /* nobody came: stop the colour alert */
            lv_obj_set_style_bg_color(lt_root, lv_color_hex(0xfffaf0), 0);
        }
        lt_display_set(0);
    }
}
static void lt_ui_tick(void)
{
    lt_diag_begin(); /* both return at once while Debug is off */
    lt_ui_tick_body();
    lt_diag_end();
}
