/* Validate TE measurements before the vendor draw scheduler uses them.
 * The first edge establishes an epoch, not a frame period since boot.
 * Reject missing/noisy edges; retain the initialized 16 ms fallback. */
#ifndef TIMER_TE_TIMING_H
#define TIMER_TE_TIMING_H
struct timer_te_sampler { u32 last; u8 have_last, accepted; };
static int timer_te_sample(struct timer_te_sampler *s, u32 now, u32 height,
                           u32 *frame_us, u8 *line_us)
{
    u32 delta, line;
    if (s->accepted >= 8) return 0;
    delta = now - s->last;
    s->last = now;
    if (!s->have_last) { s->have_last = 1; return 0; }
    /* 20 to 125 Hz is intentionally broad. A minute-long interrupt gap is not a
     * display frame. Prevent zero/truncated u8 line periods as well. */
    if (!height || delta < 8000u || delta > 50000u) return 0;
    line = delta / (height + 10u);
    if (!line || line > 255u) return 0;
    *frame_us = delta;
    *line_us = (u8)line;
    s->accepted++;
    return 1;
}
#endif
