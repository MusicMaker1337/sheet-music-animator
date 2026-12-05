"""The space between the staves (a Verovio setting) and the automatic camera keeping the whole line in the frame.

Run:  python -m unittest tests.test_staff_spacing
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtWidgets import QApplication            # noqa: E402

from sheet_music_animator.build import build_score    # noqa: E402
from sheet_music_animator.engraver import engrave     # noqa: E402
from sheet_music_animator.project import Project, Settings, auto_camera   # noqa: E402
from test_effects_alignment import make_score_xml     # noqa: E402

_app = QApplication.instance() or QApplication([])

# Three parts: two violins in a bracket and a bass on its own, no cross-staff beams.
TRIO = """<?xml version="1.0" encoding="UTF-8"?><score-partwise version="3.1"><part-list>
<part-group type="start" number="1"><group-symbol>bracket</group-symbol></part-group>
<score-part id="P1"><part-name>Violin 1</part-name></score-part><score-part id="P2"><part-name>Violin 2</part-name></score-part>
<part-group type="stop" number="1"/><score-part id="P3"><part-name>Bass</part-name></score-part></part-list>
""" + "".join(
    f'<part id="P{i}">' + "".join(
        f'<measure number="{m}">' + ('<attributes><divisions>1</divisions><time><beats>4</beats><beat-type>4</beat-type>'
                                    f'</time><clef><sign>{clef}</sign><line>{line}</line></clef></attributes>' if m == 1 else "")
        + "".join(f'<note><pitch><step>{s}</step><octave>{o}</octave></pitch><duration>1</duration><type>quarter</type></note>'
                  for s in "CEGE") + "</measure>" for m in range(1, 9)) + "</part>"
    for i, clef, line, o in ((1, "G", 2, 5), (2, "G", 2, 4), (3, "F", 4, 3))) + "</score-partwise>"


def staves_height(score):
    """From the top line of the first staff to the bottom line of the last, in the first measure."""
    return score.measure_infos[0].rect[3]


class TestStaffSpacing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = Path(tempfile.mkdtemp())
        cls.piano, cls.trio = tmp / "piano.musicxml", tmp / "trio.musicxml"
        cls.piano.write_text(make_score_xml(), encoding="utf8")
        cls.trio.write_text(TRIO, encoding="utf8")
        cls.scores = {(name, f): engrave(str(path), measures_per_line=0, staff_spacing=f)
                      for name, path in (("piano", cls.piano), ("trio", cls.trio)) for f in (1.0, 1.5)}

    def test_more_space_between_the_staves(self):
        for name in ("piano", "trio"):          # a braced grand staff (cross-staff beams), and a bracket + a staff
            with self.subTest(name):
                normal, wide = self.scores[name, 1.0], self.scores[name, 1.5]
                self.assertGreater(staves_height(wide), staves_height(normal) + 400)
                self.assertGreater(wide.systems[0].rect[3], normal.systems[0].rect[3] + 400)

    def test_still_one_line_and_the_music_keeps_its_length(self):
        for name in ("piano", "trio"):
            with self.subTest(name):
                normal, wide = self.scores[name, 1.0], self.scores[name, 1.5]
                self.assertEqual(len(wide.systems), len(normal.systems))
                xs = lambda s: [round(u.rect[0]) for u in s.units if u.kind == "note"]   # noqa: E731
                self.assertEqual(xs(wide), xs(normal))

    def test_the_project_setting_reaches_the_engraver(self):
        p = Project(xml_path=str(self.trio))
        p.settings.measures_per_line, p.settings.layout, p.settings.engraver = 0, "horizontal", "verovio"
        p.settings.staff_spacing = 1.5
        self.assertAlmostEqual(staves_height(build_score(p)), staves_height(self.scores["trio", 1.5]), delta=1)

    def test_older_projects_keep_the_default(self):
        d = Project(xml_path=str(self.trio)).to_dict()
        del d["settings"]["staff_spacing"]
        p = Project()
        p.load_dict(d)
        self.assertEqual(p.settings.staff_spacing, 1.0)


class TestCameraFitsTheLine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = Path(tempfile.mkdtemp())
        xml = tmp / "piano.musicxml"
        xml.write_text(make_score_xml(measures=24), encoding="utf8")
        cls.score = engrave(str(xml), measures_per_line=0, staff_spacing=1.5)

    def test_a_narrow_camera_widens_to_show_the_whole_height(self):
        s = Settings(layout="horizontal", measures_per_line=0, follow_width=2000.0)
        h = self.score.systems[0].rect[3]
        for k in auto_camera(self.score, s)["size"]:
            self.assertGreaterEqual(k.v[0] / s.aspect, h * 1.1 - 1)

    def test_a_wide_enough_camera_is_left_as_set(self):
        s = Settings(layout="horizontal", measures_per_line=0, follow_width=12000.0)
        self.assertLessEqual(self.score.systems[0].rect[3] * 1.1 * s.aspect, 12000.0)
        self.assertEqual({round(k.v[0]) for k in auto_camera(self.score, s)["size"]}, {12000})


if __name__ == "__main__":
    unittest.main()
