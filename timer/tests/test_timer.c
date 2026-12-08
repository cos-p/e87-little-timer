#include "little_timer.h"
#include <assert.h>
#include <stdio.h>

static void start(int index, uint32_t now)
{
    lt_reset();
    assert(lt_select(index));
    assert(lt_phase_get() == LT_READY);
    assert(lt_action(now));
    assert(lt_phase_get() == LT_RUNNING);
}

int main(void)
{
    const uint32_t expected[] = {60000, 120000, 300000, 600000, 1200000};
    for (int i = 0; i < LT_PRESET_COUNT; ++i) {
        start(i, 12345);
        assert(lt_duration_ms() == expected[i]);
        assert(lt_progress() == 1000);
        lt_tick(12345 + expected[i] / 2);
        assert(lt_progress() == 500);
        lt_tick(12345 + expected[i] - 1);
        assert(lt_seconds_left() == 1);
        assert(lt_phase_get() == LT_RUNNING);
        lt_tick(12345 + expected[i]);
        assert(lt_phase_get() == LT_FINISHED);
        assert(lt_seconds_left() == 0);
        lt_tick(9000000);
        assert(lt_phase_get() == LT_FINISHED);
        assert(lt_action(9000000));
        assert(lt_phase_get() == LT_CHOOSE);
    }

    /* Pause captures time since the last redraw; a long pause is not counted. */
    start(2, 100);
    lt_action(10100);
    assert(lt_phase_get() == LT_PAUSED);
    assert(lt_remaining_ms() == 290000);
    lt_tick(1000000);
    assert(lt_remaining_ms() == 290000);
    lt_action(2000000);
    lt_tick(2290000);
    assert(lt_phase_get() == LT_FINISHED);

    /* Unsigned wrap: start 500 ms before UINT32_MAX, expire after wrap. */
    start(0, UINT32_MAX - 499u);
    lt_tick(500);
    assert(lt_remaining_ms() == 59000);
    lt_tick(59500);
    assert(lt_phase_get() == LT_FINISHED);

    /* A late frame expires accurately without replaying every second. */
    start(4, 0);
    lt_tick(4000000);
    assert(lt_phase_get() == LT_FINISHED);

    /* Invalid actions must not alter an active countdown. */
    start(0, 0);
    assert(!lt_select(4));
    assert(!lt_next());
    assert(!lt_back());
    assert(lt_duration_ms() == 60000);
    lt_reset();
    assert(!lt_select(-1) && !lt_select(5));
    assert(!lt_action(0) && !lt_hold_begin(0));
    for (int i = 0; i < 11; ++i) {
        assert(lt_next());
        assert(lt_selection() == i % 5);
    }
    assert(lt_back());

    /* Cancellation threshold, early release and repeated press events. */
    start(1, 0);
    assert(lt_hold_begin(1000));
    lt_tick(2999);
    assert(lt_phase_get() == LT_RUNNING);
    lt_hold_end(2999);
    lt_tick(4000);
    assert(lt_phase_get() == LT_RUNNING);
    assert(lt_hold_progress() == 0);
    lt_hold_begin(4000);
    lt_hold_begin(4500);
    lt_tick(6000);
    assert(lt_phase_get() == LT_CHOOSE);

    start(0, 0);
    lt_action(1000);
    lt_hold_begin(UINT32_MAX - 499u);
    lt_tick(1500);
    assert(lt_phase_get() == LT_CHOOSE);

    /* Completion wins over a cancel hold that overlaps expiry. */
    start(0, 0);
    lt_hold_begin(59000);
    lt_tick(61000);
    assert(lt_phase_get() == LT_FINISHED);
    assert(lt_hold_progress() == 0);

    start(0, 0);
    lt_action(60000);
    assert(lt_phase_get() == LT_FINISHED);

    /* Dense, irregular polling has the same result as one elapsed interval. */
    start(4, 400);
    for (uint32_t now = 417; now < 1200400; now += 17) lt_tick(now);
    lt_tick(1200400);
    assert(lt_phase_get() == LT_FINISHED);
    puts("PASS: 5 presets, expiry, pause/resume, wrap, late polling, invalid actions, hold cancellation");
    return 0;
}
