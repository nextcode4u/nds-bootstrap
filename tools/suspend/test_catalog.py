"""Host checks using a synthetic metadata fixture, no ROM or save needed."""
import ctypes as c
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
ARM9 = ROOT / 'retail/arm9'

class Session(c.Structure):
    _fields_ = [('turn', c.c_uint32), ('refusal', c.c_uint32),
                ('game', c.c_char * 256), ('save', c.c_char * 256)]

def fixture():
    data = bytearray(7 * 512)
    struct.pack_into('<4I', data, 0, 0x35504f48, 42, 12472, 1)
    # Independent vector from Porchlight e2ac2264 hoprule.h sealOf,
    # all-zero table and other paths. offsetof(HopHead, refused) == 228.
    struct.pack_into('<2I', data, 40, 0x12bcef60, 0x8607650f)
    struct.pack_into('256s256s', data, 5*512, b'sd:/game.nds', b'sd:/save.sav')
    return data

class Catalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = tempfile.TemporaryDirectory(dir=ROOT)
        cls.addClassCleanup(d.cleanup)
        cls.tmp = Path(d.name)
        lib = cls.tmp/'catalog.so'
        subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-shared',
                        '-fPIC', '-I', ARM9/'include', ARM9/'source/suspend_catalog.c',
                        '-o', lib], env=dict(os.environ, TMPDIR=d.name), check=True)
        cls.api = c.CDLL(str(lib))
        cls.api.ndsbsStateName.restype = c.c_char_p
        cls.api.ndsbsInspect.argtypes = [c.c_char_p, c.POINTER(Session)]
        cls.api.ndsbsSlot.argtypes = [c.c_uint, c.POINTER(Session)]

    def check(self, data, expected, length=13568*512):
        p = self.tmp/'wait1.bin'
        with p.open('wb') as f:
            f.write(data)
            f.truncate(length)
        before = p.stat()
        item = Session(1, 2, b'stale', b'stale')
        result = self.api.ndsbsInspect(bytes(p), c.byref(item))
        self.assertEqual(self.api.ndsbsStateName(result).decode(), expected)
        self.assertEqual(p.stat().st_mtime_ns, before.st_mtime_ns)
        if expected in ('waiting', 'refused'):
            self.assertEqual((item.turn,item.game,item.save),(42,b'sd:/game.nds',b'sd:/save.sav'))
        else:
            self.assertEqual(bytes(item),bytes(Session()))
        return item

    def test_waiting(self):
        self.assertEqual(self.check(fixture(),'waiting').refusal,0)

    def test_refused(self):
        data = fixture()
        struct.pack_into('<I',data,228,7)
        self.assertEqual(self.check(data,'refused').refusal,7)

    def test_incomplete(self):
        self.check(fixture(),'invalid',3584)
        self.check(fixture(),'invalid',13568*512+1)
        self.check(bytes(512),'empty')
        data = fixture()
        data[12] = 2
        self.check(data,'running')

    def test_invalid(self):
        for offset in [0,8,12,40,44,512,5*512,6*512]:
            with self.subTest(offset=offset):
                data = fixture()
                data[offset] ^= 1
                self.check(data,'invalid')
        data = fixture()
        data[2560:2816] = b'x'*256
        self.check(data,'invalid')

    def test_slots(self):
        old = Path.cwd()
        self.addCleanup(os.chdir,old)
        os.chdir(self.tmp)
        folder = Path('sd:/_nds/nds-bootstrap/home')
        folder.mkdir(parents=True)
        with (folder/'wait7.bin').open('wb') as f:
            f.write(fixture())
            f.truncate(13568*512)
        for n, name in [(0,b'invalid'),(1,b'missing'),(7,b'waiting'),(8,b'invalid')]:
            result = self.api.ndsbsSlot(n,c.byref(Session()))
            self.assertEqual(self.api.ndsbsStateName(result),name)

if __name__ == '__main__':
    unittest.main()
