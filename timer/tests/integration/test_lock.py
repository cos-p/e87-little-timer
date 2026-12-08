"""Compile the real secret-pattern zone classifier from little_timer_ui.h."""
from pathlib import Path
import re, subprocess, unittest
root = Path(__file__).resolve().parents[3]
TESTS = r'''
int main(void){
    /* centre and near-centre taps are always wrong */
    assert(lt_lock_zone(180,180)==-1 && lt_lock_zone(240,200)==-1);
    /* edges of the 360x360 round screen: top, right, bottom, left */
    assert(lt_lock_zone(180,20)==0 && lt_lock_zone(340,180)==1);
    assert(lt_lock_zone(180,340)==2 && lt_lock_zone(20,180)==3);
    /* a sloppy adult tap near an edge still counts */
    assert(lt_lock_zone(230,60)==0 && lt_lock_zone(300,230)==1);
    assert(lt_lock_zone(130,300)==2 && lt_lock_zone(70,120)==3);
    puts("PASS: secret-pattern zones (top/right/bottom/left, centre rejected).");
}
'''
out = root / 'timer/build/integration'


class LockZoneTest(unittest.TestCase):
    def test_lock_zones(self):
        ui = (root / 'timer/firmware/little_timer_ui.h').read_text()
        m = re.search(r'static int lt_lock_zone\(int x, int y\)\n\{.*?\n\}\n', ui, re.S)
        self.assertTrue(m, 'lt_lock_zone not found')
        out.mkdir(parents=True, exist_ok=True)
        (out / 'lock.c').write_text('#include <assert.h>\n#include <stdio.h>\n' + m.group(0) + TESTS)
        subprocess.run(['cc','-std=c99','-Wall','-Wextra','-Werror',str(out/'lock.c'),'-o',str(out/'lock-test')], check=True)
        subprocess.run([str(out/'lock-test')], check=True)


if __name__ == '__main__':
    unittest.main()
