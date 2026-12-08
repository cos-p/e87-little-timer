#include "little_timer.h"

static const uint32_t presets[LT_PRESET_COUNT] = {1, 2, 5, 10, 20};
static enum lt_phase phase;
static int selected = -1;
static uint32_t duration, remaining, last_tick, hold_start, hold_elapsed;
static int holding;

void lt_reset(void)
{
    phase = LT_CHOOSE;
    selected = -1;
    duration = remaining = last_tick = hold_start = hold_elapsed = 0;
    holding = 0;
}

uint32_t lt_preset_minutes(int index)
{
    return index >= 0 && index < LT_PRESET_COUNT ? presets[index] : 0;
}

int lt_select(int index)
{
    if ((phase != LT_CHOOSE && phase != LT_READY) ||
        index < 0 || index >= LT_PRESET_COUNT) return 0;
    selected = index;
    duration = remaining = presets[index] * 60000u;
    phase = LT_READY;
    return 1;
}

int lt_next(void)
{
    return lt_select((selected + 1) % LT_PRESET_COUNT);
}

void lt_tick(uint32_t now)
{
    if (phase == LT_RUNNING) {
        uint32_t elapsed = now - last_tick;
        last_tick = now;
        if (elapsed >= remaining) {
            remaining = 0;
            phase = LT_FINISHED;
            holding = 0;
            hold_elapsed = 0;
        } else {
            remaining -= elapsed;
        }
    }
    if (holding) {
        hold_elapsed = now - hold_start;
        if (hold_elapsed >= LT_CANCEL_HOLD_MS) lt_reset();
    }
}

int lt_action(uint32_t now)
{
    enum lt_phase before = phase;
    lt_tick(now);
    /* A pause press arriving at expiry must show completion, not acknowledge
     * a finished screen the user has not yet seen. */
    if (before == LT_RUNNING && phase == LT_FINISHED) return 1;
    switch (phase) {
    case LT_READY:
    case LT_PAUSED:
        last_tick = now;
        phase = LT_RUNNING;
        break;
    case LT_RUNNING:
        phase = LT_PAUSED;
        break;
    case LT_FINISHED:
        lt_reset();
        break;
    default:
        return 0;
    }
    holding = 0;
    hold_elapsed = 0;
    return 1;
}

int lt_back(void)
{
    if (phase != LT_READY && phase != LT_FINISHED) return 0;
    lt_reset();
    return 1;
}

int lt_hold_begin(uint32_t now)
{
    lt_tick(now);
    if (phase != LT_RUNNING && phase != LT_PAUSED) return 0;
    if (!holding) {
        holding = 1;
        hold_start = now;
        hold_elapsed = 0;
    }
    return 1;
}

void lt_hold_end(uint32_t now)
{
    lt_tick(now);
    holding = 0;
    hold_elapsed = 0;
}

int lt_phase_get(void) { return phase; }
int lt_selection(void) { return selected; }
uint32_t lt_duration_ms(void) { return duration; }
uint32_t lt_remaining_ms(void) { return remaining; }
uint32_t lt_seconds_left(void) { return (remaining + 999u) / 1000u; }
uint32_t lt_progress(void) { return duration ? remaining * 1000u / duration : 0; }
uint32_t lt_hold_progress(void) { return hold_elapsed * 1000u / LT_CANCEL_HOLD_MS; }
