/* Debug readout, switched on from Grown-ups -> Debug (off at every boot).
 * Included from little_timer_ui.h. While off, lt_diag_begin/end return at once
 * and nothing is drawn. While on: three small lines on LVGL's top layer,
 * refreshed once per second, so
 * lag can be measured from a photo of the screen. No logging, no radio, no
 * flash writes. Times are measured with get_system_us() (u32 differences are
 * valid for gaps under ~71 minutes).
 *
 *   top line     "<uptime>m r<n>"           r = recovery-task loops in the last second (~20 normal)
 *   second line  "n<n> g<ms>/<ms> t<ms> b<us>"
 *                n = UI loop passes in the last second (~60-100 normal)
 *                g = longest gap between UI passes this second / since boot
 *                    (lv_timer_handler + 10 ms sleep; ~10-20 normal)
 *                t = longest lt_ui_tick() this second, ms
 *                b = longest timer_update_controls_locked() (BLE mutex getter) this second, us
 *   third line   "h<ms>/<ms> s<ms>/<ms>"
 *                h = longest lv_timer_handler() (render/flush/touch read) this second / since on
 *                s = longest os_time_dly(1) (should be ~10; long = UI task starved) this second / since on
 *   fifth line   "e<n> x<n> f<ms> w<ms>" over the same window (longer than 1 s when slow):
 *                e = display TE sync edges (~60/s normal; 0 = panel sync lost)
 *                x = flush_cb calls (frame chunks sent), f = longest flush_cb call, ms
 *                w = longest LVGL spin waiting for a chunk's transfer to finish, ms
 *   bottom line  "k<KB free> f<frag %> c<charger> v<battery %>"
 */
extern int64_t get_system_us(void);
extern volatile u32 g_timer_recover_loops;

static lv_obj_t *lt_diag_l1, *lt_diag_l2, *lt_diag_l3, *lt_diag_l4, *lt_diag_l5;
/* Display path. TE edges are counted by the patched SDK display driver's GPIO
 * interrupt. The flush hooks wrap LVGL's (precompiled) flush_cb and use wait_cb,
 * which LVGL calls repeatedly while it spins waiting for a flush to finish. */
extern volatile u32 g_timer_te_edges;
static u32 lt_diag_te_e, lt_diag_fl_n, lt_diag_fl_max, lt_diag_spin_max;
static u32 lt_diag_spin_first, lt_diag_spin_last;
static void (*lt_diag_flush_orig)(lv_disp_drv_t *, const lv_area_t *, lv_color_t *);
static void lt_diag_spin_end(void)
{
    if (lt_diag_spin_first) {
        u32 spin = lt_diag_spin_last - lt_diag_spin_first;
        if (spin > lt_diag_spin_max) lt_diag_spin_max = spin;
        lt_diag_spin_first = 0;
    }
}
static void lt_diag_flush(lv_disp_drv_t *drv, const lv_area_t *area, lv_color_t *px)
{
    lt_diag_spin_end();
    u32 a = (u32)get_system_us();
    lt_diag_flush_orig(drv, area, px);
    u32 d = (u32)get_system_us() - a;
    if (d > lt_diag_fl_max) lt_diag_fl_max = d;
    lt_diag_fl_n++;
}
static void lt_diag_wait(lv_disp_drv_t *drv)
{
    (void)drv;
    u32 now = (u32)get_system_us();
    if (!lt_diag_spin_first) lt_diag_spin_first = now ? now : 1;
    lt_diag_spin_last = now;
}
static u32 lt_diag_lv_us, lt_diag_lv_max, lt_diag_lv_peak, lt_diag_sl_max, lt_diag_sl_peak;
static u32 lt_diag_end_us, lt_diag_begin_us, lt_diag_win_ms;
static u32 lt_diag_loops, lt_diag_gap_max, lt_diag_gap_peak, lt_diag_tick_max, lt_diag_lock_max;
static u32 lt_diag_rec_last;
static u8 lt_diag_on;

static lv_obj_t *lt_diag_label(int y, int w)
{
    lv_obj_t *l = lv_label_create(lv_layer_top());
    lv_obj_set_width(l, w);
    lv_obj_set_pos(l, (360 - w) / 2, y);
    lv_obj_set_style_text_align(l, LV_TEXT_ALIGN_CENTER, 0);
    lv_obj_set_style_text_font(l, &lv_font_montserrat_14, 0);
    lv_obj_set_style_text_color(l, lv_color_hex(0xc0392b), 0);
    lv_obj_clear_flag(l, LV_OBJ_FLAG_CLICKABLE);
    lv_label_set_text(l, "");
    return l;
}

static void lt_diag_set(u8 on)
{
    if (!lt_diag_l1) {
        lt_diag_l1 = lt_diag_label(4, 110);
        lt_diag_l2 = lt_diag_label(19, 190);
        lt_diag_l3 = lt_diag_label(326, 170);
        lt_diag_l4 = lt_diag_label(34, 190);
        lt_diag_l5 = lt_diag_label(49, 220);
        lv_disp_t *disp = lv_disp_get_default();
        if (disp && disp->driver && disp->driver->flush_cb && !disp->driver->wait_cb) {
            lt_diag_flush_orig = disp->driver->flush_cb;
            disp->driver->flush_cb = lt_diag_flush;
            disp->driver->wait_cb = lt_diag_wait;
        }
    }
    lv_obj_t *labels[5] = {lt_diag_l1, lt_diag_l2, lt_diag_l3, lt_diag_l4, lt_diag_l5};
    for (int n = 0; n < 5; n++) {
        lv_label_set_text(labels[n], "");
        if (on) lv_obj_clear_flag(labels[n], LV_OBJ_FLAG_HIDDEN);
        else lv_obj_add_flag(labels[n], LV_OBJ_FLAG_HIDDEN);
    }
    /* Fresh measurement window; no stale gap from the time it was off. */
    lt_diag_end_us = lt_diag_lv_us = 0;
    lt_diag_lv_max = lt_diag_lv_peak = lt_diag_sl_max = lt_diag_sl_peak = 0;
    lt_diag_loops = lt_diag_gap_max = lt_diag_gap_peak = lt_diag_tick_max = lt_diag_lock_max = 0;
    lt_diag_win_ms = timer_get_ms();
    lt_diag_rec_last = g_timer_recover_loops;
    lt_diag_te_e = g_timer_te_edges;
    lt_diag_fl_n = lt_diag_fl_max = lt_diag_spin_max = lt_diag_spin_first = 0;
    lt_diag_on = on;
}

static void lt_diag_begin(void)
{
    if (!lt_diag_on) return;
    u32 now = (u32)get_system_us();
    if (lt_diag_end_us) {
        u32 gap = now - lt_diag_end_us;
        if (gap > lt_diag_gap_max) lt_diag_gap_max = gap;
        if (gap > lt_diag_gap_peak) lt_diag_gap_peak = gap;
    }
    if (lt_diag_lv_us) {
        u32 sl = now - lt_diag_lv_us;
        if (sl > lt_diag_sl_max) lt_diag_sl_max = sl;
        if (sl > lt_diag_sl_peak) lt_diag_sl_peak = sl;
    }
    /* Time one extra call of the per-tick guard: it reaches a vendor BLE getter. */
    u32 a = (u32)get_system_us();
    (void)timer_update_controls_locked();
    u32 lock = (u32)get_system_us() - a;
    if (lock > lt_diag_lock_max) lt_diag_lock_max = lock;
    lt_diag_begin_us = (u32)get_system_us();
}

/* Called by the UI loop right after lv_timer_handler(), before the sleep. */
static void lt_diag_after_lv(void)
{
    if (!lt_diag_on || !lt_diag_end_us) return;
    u32 now = (u32)get_system_us();
    u32 lv = now - lt_diag_end_us;
    if (lv > lt_diag_lv_max) lt_diag_lv_max = lv;
    if (lv > lt_diag_lv_peak) lt_diag_lv_peak = lv;
    lt_diag_lv_us = now;
}

static void lt_diag_end(void)
{
    if (!lt_diag_on) return;
    u32 end = (u32)get_system_us();
    u32 tick = end - lt_diag_begin_us;
    if (tick > lt_diag_tick_max) lt_diag_tick_max = tick;
    lt_diag_loops++;

    u32 now = timer_get_ms();
    if ((u32)(now - lt_diag_win_ms) >= 1000u && lt_diag_l1) {
        u32 rec = g_timer_recover_loops;
        lv_mem_monitor_t mon;
        lv_mem_monitor(&mon);
        lv_label_set_text_fmt(lt_diag_l1, "%lum r%lu",
            (unsigned long)(now / 60000u), (unsigned long)(rec - lt_diag_rec_last));
        lv_label_set_text_fmt(lt_diag_l2, "n%lu g%lu/%lu t%lu b%lu",
            (unsigned long)lt_diag_loops,
            (unsigned long)(lt_diag_gap_max / 1000u), (unsigned long)(lt_diag_gap_peak / 1000u),
            (unsigned long)(lt_diag_tick_max / 1000u), (unsigned long)lt_diag_lock_max);
        extern u8 get_vbat_percent(void);
        extern u8 get_charge_online_flag(void);
        lv_label_set_text_fmt(lt_diag_l4, "h%lu/%lu s%lu/%lu",
            (unsigned long)(lt_diag_lv_max / 1000u), (unsigned long)(lt_diag_lv_peak / 1000u),
            (unsigned long)(lt_diag_sl_max / 1000u), (unsigned long)(lt_diag_sl_peak / 1000u));
        lv_label_set_text_fmt(lt_diag_l3, "k%lu f%u c%u v%u",
            (unsigned long)(mon.free_size / 1024u), (unsigned)mon.frag_pct,
            (unsigned)get_charge_online_flag(), (unsigned)get_vbat_percent());
        {
            u32 e = g_timer_te_edges;
            lv_label_set_text_fmt(lt_diag_l5, "e%lu x%lu f%lu w%lu",
                (unsigned long)(e - lt_diag_te_e), (unsigned long)lt_diag_fl_n,
                (unsigned long)(lt_diag_fl_max / 1000u), (unsigned long)(lt_diag_spin_max / 1000u));
            lt_diag_te_e = e;
            lt_diag_fl_n = lt_diag_fl_max = lt_diag_spin_max = 0;
        }
        lt_diag_lv_max = lt_diag_sl_max = 0;
        lt_diag_rec_last = rec;
        lt_diag_loops = lt_diag_gap_max = lt_diag_tick_max = lt_diag_lock_max = 0;
        lt_diag_win_ms = now;
    }
    lt_diag_end_us = (u32)get_system_us();
}
