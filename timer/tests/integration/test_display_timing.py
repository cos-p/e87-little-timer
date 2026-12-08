"""Reproduce invalid TE boot/gap measurements and test the candidate's bounds."""
from pathlib import Path
import subprocess, unittest
root=Path(__file__).resolve().parents[3]
out=root/'timer/build/integration'
source=r'''
#include <stdint.h>
#include <assert.h>
#include <stdio.h>
typedef uint8_t u8;typedef uint32_t u32;
#include "timer_te_timing.h"
int main(void){
 struct timer_te_sampler s={0};u32 frame=16000;u8 line=44;
 /* Old handler stored (first_edge - 0) as a display-frame interval. */
 u32 first=180000000u;assert(first>50000u);
 assert(!timer_te_sample(&s,first,360,&frame,&line));assert(frame==16000&&line==44);
 assert(timer_te_sample(&s,first+16000,360,&frame,&line));assert(frame==16000&&line==43);
 assert(!timer_te_sample(&s,first+60016000,360,&frame,&line));assert(frame==16000);
 assert(!timer_te_sample(&s,first+60016001,360,&frame,&line));assert(frame==16000);
 assert(timer_te_sample(&s,first+60032001,360,&frame,&line));assert(s.accepted==2);
 for(int i=0;i<6;i++)assert(timer_te_sample(&s,s.last+16666,360,&frame,&line));
 assert(s.accepted==8&&frame==16666&&line==45);
 assert(!timer_te_sample(&s,s.last+300000000u,360,&frame,&line));assert(frame==16666);
 struct timer_te_sampler wrap={0};frame=16000;line=44;
 assert(!timer_te_sample(&wrap,0xfffff000u,360,&frame,&line));
 assert(timer_te_sample(&wrap,0xfffff000u+16000u,360,&frame,&line));
 assert(!timer_te_sample(&wrap,wrap.last+16000,0,&frame,&line));
 puts("PASS: invalid first-edge uptime and long/noisy TE gaps rejected; nominal fallback, valid calibration, saturation and wrap");
}
'''
class DisplayTimingTest(unittest.TestCase):
    def test_te_sampler(self):
        out.mkdir(parents=True,exist_ok=True)
        (out/'display-timing.c').write_text(source)
        subprocess.run(['cc','-std=c99','-Wall','-Wextra','-Werror','-I'+str(root/'timer/firmware'),str(out/'display-timing.c'),'-o',str(out/'display-timing-test')],check=True)
        subprocess.run([str(out/'display-timing-test')],check=True)

if __name__=='__main__':
    unittest.main()
