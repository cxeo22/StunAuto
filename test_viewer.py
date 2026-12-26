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
        self.assertIn("Reston area",w.city)
        feed("8.8.8.8")
        feed("8.8.8.8")
        self.assertIsNone(w.leader)
        w.reset()
        feed("108.90.168.1")
        feed("108.90.168.1")
        self.assertIn("Elgin area, Illinois",w.city)
        self.assertIsNone(w.point)
        self.assertEqual(w.target[2],5)
        from unittest.mock import patch
        with patch.object(s,"db") as db:
            db.get_with_prefix_len.return_value=({"country":{"names":{"en":"Canada"}}},24)
            w.reset()
            feed("8.8.8.8")
            feed("8.8.8.8")
            self.assertEqual(w.city,"Canada")
            self.assertIsNone(w.focus_area)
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

    def test_wheel_and_animation(self):
        app=s.QApplication.instance() or s.QApplication([])
        w=s.Window()
        class Wheel:
            def position(self): return s.QPointF(520,310)
            def angleDelta(self): return s.QPoint(0,self.delta)
            def accept(self): pass
        event=Wheel()
        event.delta=120
        w.wheelEvent(event)
        self.assertTrue(w.manual)
        self.assertGreater(w.target[2],1)
        w.running=True
        w.last_frame-=.02
        w.frame()
        w.grab()
        self.assertGreater(w.view[2],1)
        event.delta=-120
        w.wheelEvent(event)
        self.assertAlmostEqual(w.target[0],0)
        self.assertAlmostEqual(w.target[1],-8)
        w.center()
        self.assertFalse(w.manual)
        w.close()
