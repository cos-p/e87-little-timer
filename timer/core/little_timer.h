#ifndef LITTLE_TIMER_H
#define LITTLE_TIMER_H

#include <stdint.h>

/* Single timer; all calls must be made by the UI task. now is a monotonic
 * millisecond counter, polled at least once per 2^32 ms while active.
 * Unsigned subtraction intentionally handles clock wrap. */
enum lt_phase { LT_CHOOSE, LT_READY, LT_RUNNING, LT_PAUSED, LT_FINISHED };
enum { LT_PRESET_COUNT = 5, LT_CANCEL_HOLD_MS = 2000 };

void lt_reset(void);
int lt_select(int index);                 /* Choose/ready only. */
int lt_next(void);                        /* Hardware selection shortcut. */
int lt_action(uint32_t now);              /* Start, pause, resume, acknowledge. */
int lt_back(void);                        /* Ready/finished -> choose only. */
void lt_tick(uint32_t now);
int lt_hold_begin(uint32_t now);          /* Running/paused cancellation. */
void lt_hold_end(uint32_t now);           /* Early release cancels the hold. */
int lt_phase_get(void);
int lt_selection(void);
uint32_t lt_preset_minutes(int index);
uint32_t lt_duration_ms(void);
uint32_t lt_remaining_ms(void);
uint32_t lt_seconds_left(void);           /* Rounded up: never show 0 early. */
uint32_t lt_progress(void);               /* Remaining fraction, 0..1000. */
uint32_t lt_hold_progress(void);          /* Cancel hold fraction, 0..1000. */

#endif
