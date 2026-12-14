"""Windows work-area geometry without changing the user's display."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'software'))
from backend.window_layout import fit

SCREENS = [(1366,768), (1920,1080), (2560,1440), (3840,2160)]
DPIS = [96,120,144,168,192]


class LayoutTest(unittest.TestCase):
    def test_all_work_areas(self):
        for width,height in SCREENS:
            for dpi in DPIS:
                taskbar = round(48*dpi/96)
                for area in [(0,0,width,height-taskbar), (-width+taskbar,-90,width-taskbar,height)]:
                    l,t,w,h = area
                    for size,pos in [(None,None), ((1,1),(4050,2900)), ((9000,8000),(-12000,0)),
                                     ((1024,650),(l+18,t+12))]:
                        x,y,a,b,mw,mh = fit(area,dpi,size,pos)
                        self.assertTrue(l<=x<=l+w-a and t<=y<=t+h-b)
                        self.assertTrue(0<mw<=a<=w and 0<mh<=b<=h)
                        self.assertEqual(fit(area,dpi,(a,b),(x,y)),(x,y,a,b,mw,mh))

    def test_small_and_restore(self):
        self.assertEqual(fit((0,0,1920,1008),144)[2:4], (1680,984))
        self.assertEqual(fit((0,0,1366,672),192)[4:], (1366,672))
        self.assertEqual(fit((0,0,3840,2100),144)[2:4], (1680,1140))
        self.assertEqual(fit((-1280,0,1280,720),96,(800,500),(-1180,40))[:4],(-1180,40,800,500))
