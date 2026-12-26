import os
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
import unittest
import StunGlass as s
from streets import visible,project,inverse

class TestViewer(unittest.TestCase):
    def test_display(self):
        app=s.QApplication.instance() or s.QApplication([])
        w=s.Window()
        def feed(ip):
            s.events.put({s.ipaddress.ip_address(ip)})
            w.receive()
        feed("135.148.150.1")
        self.assertIn("First packet",w.city)
        feed("135.148.150.1")
        self.assertIsNone(w.point)
        self.assertIn("Virginia",w.city)
        self.assertNotIn("Reston",w.city)
        feed("8.8.8.8")
        feed("8.8.8.8")
        self.assertIsNone(w.leader)
        w.grab()
        w.view=w.target=[179.99,0,1000]
        w.drag=s.QPointF()
        w.grab()
        w.close()
    def test_wrap(self):
        self.assertAlmostEqual(inverse(project(68.5)),68.5)
        tiles=list(visible(179.99,0,2220,296,505))
        self.assertTrue(any(k[1]==0 for k,r in tiles))
        self.assertTrue(all(0<=x<2**z and 0<=y<2**z for (z,x,y),r in tiles))

