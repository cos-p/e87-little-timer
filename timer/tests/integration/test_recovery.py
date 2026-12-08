"""Run actual recovery task logic without invoking any UI loop or hardware reset."""
from pathlib import Path
import subprocess, unittest
root=Path(__file__).resolve().parents[3]
out=root/'timer/build/integration'
sdk=root/'vendor/jieli-ble-badge-research/tools/community-re/jieli-sdks/e_badge_707_sdk_200/SDK'
source=r'''
#include <stdint.h>
#include <stdio.h>
#include <assert.h>
typedef uint8_t u8;typedef uint32_t u32;
#define NO_KEY 255
#define KEY_AD_NUM1 1
volatile u8 g_timer_key_now=NO_KEY,g_badge_update_active,g_ble_want_on,g_timer_key_released;
volatile u32 g_timer_key_sample_ms;
static int locked,connected,resets,irq,lock_on_irq;
int timer_update_is_locked(void){return locked;}
u8 bt_rcsp_ble_conn_num(void){assert(!irq);return connected;}
static void local_irq_disable(void){assert(!irq);irq=1;if(lock_on_irq)locked=1;}
static void local_irq_enable(void){assert(irq);irq=0;}
static void cpu_reset(void){assert(irq&&!locked&&!connected&&!g_badge_update_active);resets++;}
static u32 timer_get_ms(void){return 0;}
static void os_time_dly(int x){(void)x;}
#include "timer_recovery.inc"
static u32 now=1000;
static void step(u8 key,u32 dt){now+=dt;g_timer_key_now=key;g_timer_key_released=key==NO_KEY;g_timer_key_sample_ms=now;timer_recovery_step(now);}
static void release(void){for(int i=0;i<6;i++)step(NO_KEY,50);}
int main(void){
 (void)timer_recovery_task;
 /* Starting with a held/stuck key is not a reboot request. */
 step(1,50);step(1,11000);assert(!resets);
 release();step(1,50);step(1,9999);assert(!resets);step(1,1);assert(resets==1);
 step(1,12000);assert(resets==1);
 /* Both-button Update gesture and partial release do not reuse hold time. */
 release();step(1,50);step(1,9000);step(2,50);step(1,50);step(1,9999);assert(resets==1);
 release();
 /* Stale producer value fails closed, even though UI never ran in this test. */
 step(1,50);now+=11000;timer_recovery_step(now);assert(resets==1);
 step(1,50);step(1,11000);assert(resets==1);
 release();step(1,50);connected=1;step(1,10000);connected=0;step(1,11000);assert(resets==1);
 g_ble_want_on=1;assert(!timer_request_restart());release();step(1,11000);assert(resets==1);g_ble_want_on=0;
 release();assert(timer_request_restart());locked=1;release();assert(resets==1);
 assert(!timer_request_restart());locked=0;
 assert(timer_request_restart());lock_on_irq=1;release();assert(resets==1);locked=lock_on_irq=0;
 g_badge_update_active=1;assert(!timer_request_restart());g_badge_update_active=0;
 assert(timer_request_restart());release();assert(resets==2);
 /* Deadline arithmetic across u32 timer wrap. */
 now=0xfffff000u;release();step(1,1);step(1,10000);assert(resets==3);
 assert(!irq);puts("PASS: independent restart hold, fresh ADC, release arming, wrap, UI request and final OTA/connection exclusion");
}
'''

# Compose the actual generated ADC reader with the recovery consumer. Direct
# synthetic key values above cannot reproduce its initial press-debounce gap.
integrated_head=r'''
#include <stdint.h>
#include <assert.h>
#include <stdio.h>
typedef uint8_t u8;typedef uint16_t u16;typedef uint32_t u32;
#define CONFIG_BADGE_MENU 1
#define CONFIG_ADKEY_MAX_NUM 3
#define NO_KEY 255
#define KEY_AD_NUM0 0
#define KEY_AD_NUM1 1
#define KEY_AD_NUM2 2
#define P3_WKUP_LEVEL0 0
static u16 adc=4090;
static int low, resets, irq;
static u32 now;
#define P33_CON_GET(x) (low ? 0 : 2)
static u16 adc_get_value(int ch){(void)ch;return adc;}
static struct {int enable,ad_channel;u16 ad_value[3];u8 key_value[3];} config={1,0,{342,571,1500},{2,0,1}}, *__this=&config;
volatile u8 g_timer_key_now=NO_KEY,g_badge_adkey_kv=NO_KEY;
volatile u8 g_timer_key_released,g_badge_update_active,g_ble_want_on;
volatile u32 g_timer_key_sample_ms;
u32 timer_get_ms(void){return now;}
static void os_time_dly(int x){(void)x;}
int timer_update_is_locked(void){return 0;}
u8 bt_rcsp_ble_conn_num(void){assert(!irq);return 0;}
static void local_irq_disable(void){irq=1;}
static void local_irq_enable(void){irq=0;}
static void cpu_reset(void){assert(irq);resets++;}
#include "timer_recovery.inc"
'''
integrated_tail=r'''
static void sample(u16 value,int digital_low,int ms){
 adc=value;low=digital_low;
 for(int i=0;i<ms;i+=10){now+=10;ad_get_key_value();if(now%50==0)timer_recovery_step(now);}
}
int main(int argc,char **argv){
 (void)argv;(void)timer_recovery_task;
 /* Default timestamp/key before the first producer sample must not arm. */
 timer_recovery_step(0);timer_recovery_step(40);
 int fast=argc==1;
 sample(737,fast,11500);assert(!resets&&!g_timer_key_released);
 /* Still pressed, or zero/invalid ADC, must not create a released window. */
 sample(0,1,500);sample(737,fast,11500);assert(!resets);
 sample(4090,0,600);assert(g_timer_key_released);
 sample(737,fast,9000);assert(!resets);
 sample(737,fast,1500);assert(resets==1);
 sample(737,fast,11000);assert(resets==1);
 puts(fast ? "PASS: real ADC+recovery fast-debounce held-at-boot, invalid ADC, qualified release and deliberate hold" : "PASS: real ADC+recovery fallback-debounce held-at-boot, invalid ADC, qualified release and deliberate hold");
}
'''

class RecoveryTest(unittest.TestCase):
    def test_recovery_logic(self):
        out.mkdir(parents=True,exist_ok=True)
        (out/'recovery.c').write_text(source)
        subprocess.run(['cc','-std=c99','-Wall','-Wextra','-Werror','-I'+str(root/'timer/firmware'),str(out/'recovery.c'),'-o',str(out/'recovery-test')],check=True)
        subprocess.run([str(out/'recovery-test')],check=True)

    @unittest.skipUnless(sdk.is_dir(),'vendor SDK not found at %s; run timer/scripts/setup.sh first' % sdk)
    def test_recovery_with_real_adc_reader(self):
        ad=(sdk/'apps/common/device/key/adkey.c').read_text()
        start=ad.index('u8 ad_get_key_value(void)',ad.index('u8 ad_get_key_value(void)')+1)
        ad=ad[start:ad.index('#endif  /* TCFG_LCD_SPI_BADGE2_ENABLE */',start)]
        out.mkdir(parents=True,exist_ok=True)
        (out/'recovery-adc.c').write_text(integrated_head+ad+integrated_tail)
        subprocess.run(['cc','-std=c99','-Wall','-Wextra','-Werror','-I'+str(root/'timer/firmware'),str(out/'recovery-adc.c'),'-o',str(out/'recovery-adc-test')],check=True)
        for args in ([],['fallback']):
            subprocess.run([str(out/'recovery-adc-test'),*args],check=True)

if __name__=='__main__':
    unittest.main()
