/* Included once by the real Qix server. Latch before any staging erase.
 * Deliberately survives disconnect, failure and asynchronous commit; only a
 * reboot clears it. A failed attempt needs a restart before another attempt.
 * Both protocol dispatchers execute on the same BLE task. */
static volatile u8 timer_update_latched;
int timer_update_is_locked(void) { return timer_update_latched != 0; }
int timer_update_begin(void)
{
    if (timer_update_latched) return 0;
    timer_update_latched = 1;
    return 1;
}
void timer_update_latch(void) { timer_update_latched = 1; }
