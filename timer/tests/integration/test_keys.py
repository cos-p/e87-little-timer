"""Exercise the actual generated E87 ADC key reader with synthetic ADC samples."""
from pathlib import Path
import re,subprocess,unittest
root=Path(__file__).resolve().parents[3]
sdk=root/'vendor/jieli-ble-badge-research/tools/community-re/jieli-sdks/e_badge_707_sdk_200/SDK'
prefix='''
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
static int low;
#define P33_CON_GET(x) (low ? 0 : 2)
static u16 adc_get_value(int ch){(void)ch;return adc;}
static struct {int enable,ad_channel;u16 ad_value[3];u8 key_value[3];} config={1,0,{342,571,1500},{2,0,1}}, *__this=&config;
volatile u8 g_timer_key_now=NO_KEY,g_badge_adkey_kv=NO_KEY;
volatile u32 g_timer_key_sample_ms;
volatile u8 g_timer_key_released;
static u32 timer_get_ms(void){static u32 now;return now+=10;}
'''
tests='''
static void sample(u16 a,int n){adc=a;low=a<1000;while(n--)ad_get_key_value();}
int main(void){
sample(4090,10);assert(g_timer_key_now==NO_KEY&&g_timer_key_sample_ms==100&&g_timer_key_released);
sample(405,30);assert(g_timer_key_now==KEY_AD_NUM0);
sample(279,400);assert(g_timer_key_now==KEY_AD_NUM2);
sample(405,1);assert(g_timer_key_now==KEY_AD_NUM0&&g_badge_adkey_kv==KEY_AD_NUM2);
sample(737,1);assert(g_timer_key_now==KEY_AD_NUM1);
sample(4090,10);assert(g_timer_key_now==NO_KEY&&g_badge_adkey_kv==NO_KEY);
sample(737,30);assert(g_timer_key_now==KEY_AD_NUM1);
sample(0,1);assert(g_timer_key_now==NO_KEY&&!g_timer_key_released);
puts("PASS: actual ADC reader classification, both-key hold and partial release despite upstream minimum latch; ADC/GPIO simulated, physical mapping still needs verification.");}
'''
out=root/'timer/build/integration'

@unittest.skipUnless(sdk.is_dir(),'vendor SDK not found at %s; run timer/scripts/setup.sh first' % sdk)
class AdcKeyTest(unittest.TestCase):
    def test_adc_key_reader(self):
        s=(sdk/'apps/common/device/key/adkey.c').read_text()
        start=s.index('u8 ad_get_key_value(void)',s.index('u8 ad_get_key_value(void)')+1)
        end=s.index('#endif  /* TCFG_LCD_SPI_BADGE2_ENABLE */',start)
        fn=s[start:end]
        out.mkdir(parents=True,exist_ok=True)
        (out/'keys.c').write_text(prefix+fn+tests)
        subprocess.run(['cc','-std=c99','-Wall','-Wextra','-Werror',str(out/'keys.c'),'-o',str(out/'keys-test')],check=True)
        subprocess.run([str(out/'keys-test')],check=True)

if __name__=='__main__':
    unittest.main()
