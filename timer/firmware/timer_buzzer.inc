/* Piezo beeper on the SPK+ / -SPK pads (the chip's class-D audio output).
 * Included from little_timer_ui.h.
 *
 * The UI task only decides WHEN to beep (lt_buzz_update); a small dedicated
 * task ("timer_beep") feeds a generated 3.6 kHz square wave to the DAC, so a
 * slow screen refresh cannot starve the audio FIFO (50 ms). No tone files
 * from flash are used. The DAC session is opened when an alert/test starts and
 * closed afterwards, following the SDK's audio_dac_demo.c sequence.
 *
 * Wiring: bare passive piezo disc across SPK+ and -SPK (beep confirmed audible
 * 15 Nov 2026); ~1 kOhm in series recommended for the class-D carrier.
 * Grown-ups -> Sound: loud / quiet / off; choosing loud or quiet plays one
 * alert cycle (three beeps). Quiet is the same tone at ~0.29 amplitude (-11 dB).
 */
struct audio_dac_hdl;
extern struct audio_dac_hdl dac_hdl;
extern int audio_dac_set_sample_rate(struct audio_dac_hdl *dac, int sample_rate);
extern int audio_dac_set_volume(struct audio_dac_hdl *dac, u8 gain);
extern int audio_dac_start(struct audio_dac_hdl *dac);
extern void audio_dac_channel_start(void *private_data);
extern int audio_dac_write(struct audio_dac_hdl *dac, void *buf, int len);
extern int audio_dac_stop(struct audio_dac_hdl *dac);
extern int audio_dac_close(struct audio_dac_hdl *dac);
extern void app_audio_state_switch(u8 state, s16 max_volume, void *dvol_hdl);
extern void app_audio_state_exit(u8 state);
extern s16 app_audio_volume_max_query(int index);
extern int get_dac_channel_num(void);
extern int audio_general_out_dev_bit_width();
extern int tone_player_runing();
extern int audio_dac_set_analog_vol(struct audio_dac_hdl *dac, u16 vol);

#define LT_BUZZ_RATE        48000
#define LT_BUZZ_STEP_PER_HZ 89478u   /* 2^32 / 48000: phase-accumulator step */
#define LT_BUZZ_ALERT_HZ    3600u    /* owner pitch test: 3500/3750 Hz loudest */
#define LT_BUZZ_FRAMES      96       /* 2 ms generated per DAC write */
#define LT_BUZZ_TEST_MS     1500u    /* choosing a level plays one alert cycle */
#define LT_BUZZ_AMP_LOUD    0x7000
#define LT_BUZZ_AMP_QUIET   0x2000   /* ~-11 dB; on the device 0x2800 was ok but could be quieter */
#define LT_BUZZ_ALERT_MS    30000u   /* then the colour alert continues silently */
#define LT_BUZZ_CYCLE_MS    1500u
#define LT_BUZZ_AUDIO_STATE 1        /* APP_AUDIO_STATE_MUSIC, as the SDK demo */
#define LT_BUZZ_VOL_INDEX   0        /* AppVol_BT_MUSIC */

static u8 lt_sound_on = 1, lt_buzz_testing;
static volatile u8 lt_buzz_quiet;               /* UI -> beep task */
static u32 lt_buzz_test_start;
static volatile u8 lt_buzz_session, lt_buzz_tone; /* UI -> beep task */
static volatile u16 lt_buzz_hz = LT_BUZZ_ALERT_HZ;
static s32 lt_buzz_buf[LT_BUZZ_FRAMES * 2];        /* worst case: 2 ch x 32-bit */
static int lt_buzz_ch = 1, lt_buzz_wide;
static u32 lt_buzz_phase;

static void lt_buzz_open(void)
{
    lt_buzz_ch = get_dac_channel_num() == 2 ? 2 : 1;
    lt_buzz_wide = audio_general_out_dev_bit_width() ? 1 : 0;
    lt_buzz_phase = 0;
    s16 max = app_audio_volume_max_query(LT_BUZZ_VOL_INDEX);
    app_audio_state_switch(LT_BUZZ_AUDIO_STATE, max, NULL);
    audio_dac_set_volume(&dac_hdl, (u8)max);
    audio_dac_set_sample_rate(&dac_hdl, LT_BUZZ_RATE);
    audio_dac_start(&dac_hdl);
    audio_dac_channel_start(NULL);
    audio_dac_set_analog_vol(&dac_hdl, 3); /* MAX_ANA_VOL; audio init leaves 0 */
#ifdef JL_APA
    JL_APA->APA_VL0 = 0x40004000; /* class-D digital gain 0 dB, as the demo */
#endif
}

/* Square wave (or silence) at lt_buzz_hz into lt_buzz_buf; returns bytes. */
static int lt_buzz_fill(u8 tone)
{
    u32 step = tone ? (u32)lt_buzz_hz * LT_BUZZ_STEP_PER_HZ : 0;
    s32 amp = lt_buzz_quiet ? LT_BUZZ_AMP_QUIET : LT_BUZZ_AMP_LOUD;
    s16 *w16 = (s16 *)lt_buzz_buf;
    for (int i = 0; i < LT_BUZZ_FRAMES; i++) {
        s32 v = 0;
        if (tone) {
            lt_buzz_phase += step;
            v = (lt_buzz_phase & 0x80000000u) ? -1 : 1;
        }
        for (int c = 0; c < lt_buzz_ch; c++) {
            if (lt_buzz_wide) lt_buzz_buf[i * lt_buzz_ch + c] = v * amp * 256;
            else w16[i * lt_buzz_ch + c] = (s16)(v * amp);
        }
    }
    return LT_BUZZ_FRAMES * lt_buzz_ch * (lt_buzz_wide ? 4 : 2);
}

static void lt_buzz_close(void)
{
    audio_dac_set_analog_vol(&dac_hdl, 0); /* restore the audio-init value */
    audio_dac_stop(&dac_hdl);
    audio_dac_close(&dac_hdl);
    app_audio_state_exit(LT_BUZZ_AUDIO_STATE);
}

static void lt_buzz_task(void *priv)
{
    (void)priv;
    u8 open = 0;
    int bytes = 0, off = 0;
    for (;;) {
        if (!lt_buzz_session) {
            if (open) { lt_buzz_close(); open = 0; }
            bytes = off = 0;
            os_time_dly(2);
            continue;
        }
        if (!open) {
            /* Leave the DAC to a vendor tone (e.g. low battery) already playing. */
            if (tone_player_runing()) { os_time_dly(2); continue; }
            lt_buzz_open();
            open = 1;
        }
        if (off >= bytes) { bytes = lt_buzz_fill(lt_buzz_tone); off = 0; }
        int wrote = audio_dac_write(&dac_hdl, (u8 *)lt_buzz_buf + off, bytes - off);
        if (wrote > 0) off += wrote;
        if (off < bytes) os_time_dly(1); /* FIFO full: wait 10 ms */
    }
}

static void lt_buzz_init(void)
{
    extern int task_create(void (*task)(void *p), void *p, const char *name);
    lt_buzz_session = lt_buzz_tone = 0;
    task_create(lt_buzz_task, NULL, "timer_beep");
}

/* Three short beeps per 1.5 s: on 0-120, 200-320, 400-520 ms. */
static u8 lt_buzz_pattern(u32 t)
{
    u32 p = t % LT_BUZZ_CYCLE_MS;
    return p < 520u && (p % 200u) < 120u;
}

static void lt_buzz_test(u32 now)
{
    lt_buzz_testing = 1;
    lt_buzz_test_start = now;
}

/* Called once per UI pass, before any early return in lt_ui_tick. */
static void lt_buzz_update(u32 now, u8 alert, u32 alert_start)
{
    u8 session = 0, tone = 0;
    if (lt_buzz_testing && (u32)(now - lt_buzz_test_start) >= LT_BUZZ_TEST_MS)
        lt_buzz_testing = 0;
    if (lt_buzz_testing) {
        session = 1;
        tone = lt_buzz_pattern(now - lt_buzz_test_start);
    } else if (alert && lt_sound_on && (u32)(now - alert_start) < LT_BUZZ_ALERT_MS) {
        session = 1;
        tone = lt_buzz_pattern(now - alert_start);
    }
    /* Never beep while an update screen or connection owns the badge. */
    if (g_on_update_scr || timer_update_controls_locked()) session = tone = lt_buzz_testing = 0;
    lt_buzz_tone = tone;
    lt_buzz_session = session;
}
