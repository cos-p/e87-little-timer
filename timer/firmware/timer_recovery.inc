/* Included by app_main.c: a separate task, never an LVGL callback or timer.
 * The SDK's sys_timer callbacks run in the task which registered them; using
 * sys_timer_add from the UI would NOT provide an independent restart path. */
extern volatile u8 g_timer_key_now;
extern volatile u32 g_timer_key_sample_ms;
extern volatile u8 g_timer_key_released;
extern volatile u8 g_badge_update_active;
extern volatile u8 g_ble_want_on;
extern int timer_update_is_locked(void);
extern u8 bt_rcsp_ble_conn_num(void);
extern u32 timer_get_ms(void);

volatile u32 g_timer_ui_heartbeat;
volatile u8 g_timer_ui_stage;
static volatile u8 timer_restart_requested;

static int timer_restart_flags_locked(void)
{
    return timer_update_is_locked() || g_badge_update_active || g_ble_want_on;
}

static int timer_restart_locked(void)
{
    /* The vendor connection getter takes a mutex: call only in task context,
     * outside the final interrupt-disabled check, and only on a reset request. */
    return timer_restart_flags_locked() || bt_rcsp_ble_conn_num();
}

int timer_request_restart(void)
{
    if (timer_restart_locked()) return 0;
    timer_restart_requested = 1;
    return 1;
}

/* Return true only after a fresh release and ten seconds of TOP alone.
 * A stale ADC producer must never look like a button held indefinitely. */
static u8 timer_restart_hold(u32 now, u8 key, u32 sample_ms, u8 released, int locked)
{
    static u8 armed, holding, releasing;
    static u32 since, release_since;
    if (locked || (u32)(now - sample_ms) > 100u) {
        armed = holding = releasing = 0;
        return 0;
    }
    if (key == NO_KEY) {
        holding = 0;
        /* Default/uncommitted NO_KEY does not prove physical release. The ADC
         * producer qualifies idle voltage + GPIO + release debounce first. */
        if (!released) { releasing = 0; return 0; }
        if (!releasing) { releasing = 1; release_since = now; }
        if ((u32)(now - release_since) >= 250u) armed = 1;
        return 0;
    }
    releasing = 0;
    if (!armed || key != KEY_AD_NUM1) { holding = 0; return 0; }
    if (!holding) { holding = 1; since = now; }
    if ((u32)(now - since) < 10000u) return 0;
    armed = holding = 0;
    return 1;
}

static void timer_restart_if_safe(void)
{
    if (timer_restart_locked()) return;
    /* BLE/UI/recovery tasks are pinned to CPU0. The final check only reads
     * volatile flags: never acquire the BLE mutex with interrupts disabled.
     * Conservatively block even idle advertising (Back out of Update first).
     * Any staging write latches the guard before erase/write begins. */
    local_irq_disable();
    if (!timer_restart_flags_locked()) cpu_reset();
    local_irq_enable();
}

/* UI watchdog. Owner photos (v5, v7 Debug): after ~2.5-3 h uptime one
 * lv_timer_handler() pass took 4-11 s, worst ~178 s, while this task and the
 * scheduler were fine. If the UI loop's heartbeat stops changing for ~6 s
 * (counted in this task's own 50 ms OS-tick loops, so a jump in timer_get_ms
 * cannot trigger it), restart. Only after the loop has started (stage >= 2);
 * never during Update/connection (timer_restart_if_safe re-checks). */
#define TIMER_UI_STALL_LOOPS 120u   /* x 50 ms = 6 s; normal pass < 0.1 s */
static void timer_ui_watchdog(void)
{
    static u32 last_beat, still;
    u32 beat = g_timer_ui_heartbeat;
    if (g_timer_ui_stage < 2 || beat != last_beat) { last_beat = beat; still = 0; return; }
    if (++still < TIMER_UI_STALL_LOOPS) return;
    still = 0;
    timer_restart_if_safe();
}

static void timer_recovery_step(u32 now)
{
    timer_ui_watchdog();
    u8 held = timer_restart_hold(now, g_timer_key_now, g_timer_key_sample_ms, g_timer_key_released,
                                timer_restart_flags_locked());
    if (timer_restart_requested || held) {
        timer_restart_requested = 0;
        timer_restart_if_safe();
    }
}

static void timer_recovery_task(void *priv)
{
    (void)priv;
    for (;;) {
        u32 now = timer_get_ms();
        timer_recovery_step(now);
        /* Do not log here: a blocked debug output must not block recovery. */
        os_time_dly(5);
    }
}
