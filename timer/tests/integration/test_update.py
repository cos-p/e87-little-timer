"""Compile actual generated Qix dispatcher/Back guard with flash and radio seams.
No hardware access. Includes actual stream reassembly; not a flash-driver or bootloader emulator.
"""
from pathlib import Path
import re, subprocess, unittest
root=Path(__file__).resolve().parents[3]
sdk=root/'vendor/jieli-ble-badge-research/tools/community-re/jieli-sdks/e_badge_707_sdk_200/SDK'
rcsp=sdk/'apps/common/third_party_profile/jieli/rcsp'
def function(text,name):
    m=re.search(r'^(?:static )?(?:void|int) '+name+r'\([^\n]*\)\n\{',text,re.M)
    assert m,name
    depth=0
    for token in re.finditer(r'"(?:\\.|[^"\\])*"|/\*.*?\*/|//[^\n]*|[{}]',text[m.start():],re.S):
        if token[0]=='{': depth+=1
        if token[0]=='}':
            depth-=1
            if not depth:return text[m.start():m.start()+token.end()]+'\n'
    raise AssertionError(name)
prefix=r'''
#include <stdint.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>
typedef uint8_t u8;typedef uint16_t u16;typedef uint32_t u32;
typedef void lv_event_t;
#define CONFIG_BADGE_MENU 1
#define QIX_OTA_APPLY 1
#define QIX_OTA_STAGE_SINGLE_BANK 1
#define QIX_OTA_COMMIT 1
#define QIX_STAGE_BASE 0x17E000u
#define QIX_STAGE_END 0x3BE000u
#define QIX_ERASE_SECTOR_CMD 200
#define QIX_MAX_PKT 1024
#define QIX_ALLOW_LEN 1024
#define QIX_CMD_REQ_UPDATE 0xC0
#define QIX_CMD_SEND_UPDATE_DATA 0xC2
#define QIX_CMD_RET_UPDATE_RESULT 0xC5
#define qix_log(...) ((void)0)
static u8 qix_ota_active,qix_apply_inited;
static u32 qix_ota_total,qix_ota_offset;
static u16 qix_rx_len;
static u8 qix_rx_buf[1100];
static int frames;
static int connected,g_on_update_scr,g_ble_want_on;
volatile u8 g_badge_update_active;
static void *g_settings_scr;
static int erased,written,radio_off,applied,erase_fail,write_fail,apply_fail,reply;
'''
seams=r'''
u8 bt_rcsp_ble_conn_num(void){return connected;}

u8 get_vbat_percent(void){return 80;}
void set_ota_status(u8 x){(void)x;}
void dual_bank_passive_update_exit(void*x){(void)x;}
void wdt_clear(void){}
void sm_set_authentication_requirements(u8 x){(void)x;}
void ble_off(void){radio_off++;}
void lv_scr_load(void*x){(void)x;}
void kp_set_settings(void){}
void qix_send_frame(u8 c,const u8*p,u16 n){(void)c;(void)p;(void)n;frames++;}
void qix_send_ret_update(u8 x){reply=x;}
void qix_send_ret_data(u8 x,u32 off){(void)off;reply=x;}
int tzflash_ioctl(u32 c,u32 a){(void)c;(void)a;assert(timer_update_is_locked());erased++;return erase_fail;}
int tzflash_write(const void*p,u32 n,u32 off){(void)p;(void)n;(void)off;assert(timer_update_is_locked());written++;return write_fail?-1:0;}
int qix_stage_apply(u32 a,u32 n){(void)a;(void)n;assert(timer_update_is_locked());applied++;return apply_fail;}
'''
raw_seams=r'''
#define TCFG_COMPELTE_UFW_LC_EN 1
#define RAW_FLASH_END 0x400000u
#define RAW_CODE_PROTECT_END 0x17E000u
#define RAW_CONFIG_PROTECT_START 0x3BE000u
#define raw_log(...) ((void)0)
static int reboot_scheduled,rebooted;
static void (*reboot_callback)(void*);
void cpu_reset(void){rebooted++;}
int sys_timeout_add(void*p,void(*cb)(void*),int ms){(void)p;assert(ms==500);reboot_callback=cb;reboot_scheduled++;return 1;}
void raw_send(u8 c,const u8*p,u16 n){(void)c;(void)p;(void)n;}
u8 raw_erase(u32 a,u32 n){(void)a;(void)n;return 0;}
int tzflash_read(void*p,u32 n,u32 off){(void)p;(void)n;(void)off;return 0;}
int raw_apply_staged(u32 a,u32 n){(void)a;(void)n;return 0;}
'''
tests=r'''
static void reboot(void){timer_update_latched=0;g_badge_update_active=0;connected=0;erased=written=radio_off=applied=0;erase_fail=write_fail=apply_fail=0;qix_ota_server_on_connect();g_on_update_scr=1;}
static void request(u32 size){u8 p[27]={0};p[13]=size;p[14]=size>>8;p[15]=size>>16;p[16]=size>>24;qix_handle_frame(0xc0,p,27);}
static void back_locked(void){update_back_cb(NULL);assert(g_on_update_scr&&radio_off==0);}
int main(void){
/* Real RX reassembly: fragmented and joined frames, checksum failure, bounds,
 * invalid declared length/wrap, and resync after a rejected fragment. */
reboot();u8 info[6]={0x9e,0xc6,0,0xc6,0,0};
qix_ota_server_rx_feed(info,3);assert(!frames&&qix_rx_len==3);
qix_ota_server_rx_feed(info+3,3);assert(frames==1&&!qix_rx_len);
u8 joined[12];memcpy(joined,info,6);memcpy(joined+6,info,6);
qix_ota_server_rx_feed(joined,12);assert(frames==3&&!qix_rx_len);
info[1]++;qix_ota_server_rx_feed(info,6);assert(frames==3);info[1]--;
u8 oversized[1101]={0};qix_ota_server_rx_feed(info,3);
qix_ota_server_rx_feed(oversized,sizeof oversized);assert(!qix_rx_len&&frames==3);
u8 malformed[12]={0x9e,0,0,0xc6,0xff,0xff};memcpy(malformed+6,info,6);
qix_ota_server_rx_feed(malformed,sizeof malformed);assert(frames==4&&!qix_rx_len);
qix_ota_server_rx_feed(info,6);assert(frames==5&&!qix_rx_len);

reboot();connected=1;back_locked();connected=0;update_back_cb(NULL);assert(radio_off==1&&!g_on_update_scr);
reboot();request(4);assert(timer_update_is_locked()&&qix_ota_active&&erased==1&&reply==1);back_locked();int old=erased;request(4);assert(erased==old&&reply==0&&qix_ota_active);
u8 data[12]={4,0,0,0,0,0,0,0,1,2,3,4};qix_handle_frame(0xc2,data,sizeof data);assert(written==1&&applied==1&&!qix_ota_active);back_locked();qix_ota_server_on_disconnect();g_badge_update_active=0;back_locked();qix_ota_server_on_connect();back_locked();
reboot();erase_fail=1;request(4);assert(!qix_ota_active&&timer_update_is_locked());back_locked();
/* Confirmed failure before apply: the real raw handler still provides a host reset. */
qix_ota_server_on_disconnect();qix_ota_server_on_connect();qix_handle_frame(0xd3,NULL,0);assert(reboot_scheduled==1&&timer_update_is_locked());reboot_callback(NULL);assert(rebooted==1);
reboot();request(0xffffffff);assert(!erased&&!qix_ota_active&&timer_update_is_locked());back_locked();
reboot();request(3);qix_handle_frame(0xc2,data,sizeof data);assert(!written&&!qix_ota_active&&timer_update_is_locked());back_locked();
reboot();request(4);write_fail=1;qix_handle_frame(0xc2,data,sizeof data);assert(!applied&&!qix_ota_active);back_locked();
reboot();request(4);apply_fail=1;qix_handle_frame(0xc2,data,sizeof data);assert(applied==1&&!qix_ota_active);back_locked();
puts("PASS: actual Qix RX bounds/fragmentation/resync, dispatcher + Back guard: lock before erase, connection lock, duplicate request, success/asynchronous apply, disconnect, reconnect, erase/write/apply failures, overflow, chunk overrun and real host-reboot dispatch after confirmed staging failure. Hardware seams stubbed.");}
'''
out=root/'timer/build/integration'

@unittest.skipUnless(sdk.is_dir(),'vendor SDK not found at %s; run timer/scripts/setup.sh first' % sdk)
class UpdateGuardTest(unittest.TestCase):
    def test_dispatcher_and_back_guard(self):
        ui=(sdk/'apps/common/ui/lvgl_v8/lvgl_main.c').read_text()
        ota=(rcsp/'qix_ota_server.c').read_text()
        raw=(rcsp/'qix_raw_flash.c').read_text()
        guard=(root/'timer/firmware/timer_update_guard.inc').read_text()
        raw_macros='\n'.join(line for line in raw.splitlines() if line.startswith('#define QIX_CMD_RAW'))+'\n'
        # Source-level check: the firmware's real controls no longer call the legacy
        # charge-key consumer and the actual radio-off helper also respects the guard.
        assert 'badge_charge_tick();' not in (root/'timer/firmware/little_timer_ui.h').read_text()
        assert 'if (g_on_update_scr && timer_update_controls_locked()) return;' in function(ui,'ble_off')
        assert 'timer_update_latch();' in (rcsp/'qix_raw_flash.c').read_text()
        code=prefix+guard+seams+raw_macros+raw_seams+function(raw,'raw_reboot_cb')+function(raw,'qix_raw_flash_handle')+function(ui,'timer_update_controls_locked')+function(ui,'update_back_cb')
        for name in ('qix_apply_cleanup','qix_ota_server_on_connect','qix_ota_server_on_disconnect','qix_handle_frame','qix_ota_server_rx_feed'):code+=function(ota,name)
        code+=tests
        out.mkdir(parents=True,exist_ok=True)
        (out/'update.c').write_text(code)
        subprocess.run(['cc','-std=c99','-Wall','-Wextra','-Werror','-Wno-unused-parameter',str(out/'update.c'),'-o',str(out/'update-test')],check=True)
        subprocess.run([str(out/'update-test')],check=True)

if __name__=='__main__':
    unittest.main()
