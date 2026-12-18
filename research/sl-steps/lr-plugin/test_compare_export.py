#!/usr/bin/env python3
"""The comparison plug-in run in a pretend Lightroom (simulator.lua), with the real presets of LookLab.
Needs Node with webapp's packages, and lupa (pip install lupa). usage: test_compare_export.py"""
import re, subprocess, sys, tempfile, unittest
from pathlib import Path
from lupa.lua51 import LuaRuntime
import make_presets

HERE = Path(__file__).resolve().parent
PLUGIN = HERE / 'compare_export.lrdevplugin'
WEBAPP = HERE.parents[2] / 'webapp'
FOLDER, LOG = 'caduceus-lr-test', 'lightroom-log.txt'
RAW = 'CC170205.ORF'
PER_PHOTO = {'Target': 12, 'Photos': 4, 'Effects': 36}


def settings(text, profiles):
    """What applying a preset file changes: its attributes and curves, and the camera profile behind a colour profile."""
    look = re.search(r'<crs:Look\b.*?crs:Name="([^"]*)"', text, re.S)
    own = text[:look.start()]
    out = {k: float(v) if re.fullmatch(r'[-+]?[\d.]+', v) else v for k, v in re.findall(r'crs:(\w+)="([^"]*)"', own)}
    for name, points in re.findall(r'<crs:(ToneCurve\w+)>(.*?)</crs:\1>', text, re.S):
        out[name] = [float(x) for pair in re.findall(r'<rdf:li>(.*?)</rdf:li>', points) for x in pair.split(',')]
    uuid = re.search(r'<crs:Look>.*?crs:UUID="(\w+)"', text, re.S)
    if uuid:
        name, out['CameraProfile'] = profiles[uuid[1]]
        assert name == look[1]
    return out | {'Look': {'Name': look[1]}}


class Plugin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        folder = Path(cls.dir.name)
        subprocess.run(['node', 'scripts/looklab.mjs', 'lightroom', folder], cwd=WEBAPP, check=True)
        make_presets.main(folder)
        texts = {p.stem: p.read_text() for p in folder.glob('*.xmp')}
        _, adobe_uuid, *_ = make_presets.ADOBE_COLOR
        profiles = {adobe_uuid: ('Adobe Color', 'Adobe Standard')}
        for name, t in texts.items():
            if 'crs:PresetType="Look"' in t:
                profiles[re.search(r'crs:UUID="(\w+)"', t)[1]] = name, re.search(r'crs:CameraProfile="([^"]*)"', t)[1]
        cls.presets = {n: settings(t, profiles) for n, t in texts.items() if 'crs:PresetType="Normal"' in t}
        cls.set = next(n for n in texts if n.startswith('No film SLIDERS'))[len('No film SLIDERS'):]

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def run_menu(self, menu, photos=(RAW,), without=(), also=None, **switches):
        with tempfile.TemporaryDirectory() as desk:
            (Path(desk) / FOLDER).mkdir()
            lua = LuaRuntime()
            g = lua.globals()
            g.DESK, g.PLUG = desk, str(PLUGIN)
            lua.execute((HERE / 'simulator.lua').read_text())
            table = lambda v: lua.table_from({k: table(x) for k, x in v.items()} if isinstance(v, dict) else v) if isinstance(v, (dict, list)) else v
            preset = lua.eval('function(n, s) return { getName = function() return n end, getSetting = function() return s end, s = s } end')
            g.SIM.presets = lua.table_from([preset(n, table(s)) for n, s in {**self.presets, **(also or {})}.items() if n not in without])
            g.SIM.photos = lua.table_from([g.newPhoto(p) for p in photos])
            for k, v in switches.items():
                g.SIM[k] = v
            lua.execute((PLUGIN / f'{menu}.lua').read_text())
            log = Path(desk) / FOLDER / LOG
            self.log = log.read_text() if log.exists() else ''
            self.messages = ' '.join(g.SIM.msgs.values())
            self.asked = bool(g.SIM.asked)
            self.exports = {e.name: e.s for e in g.SIM.exports.values()}
            for p in g.SIM.photos.values():               # whatever happens, the photo's own edit stays as it was
                self.assertEqual((p.s.mine, p.s.Clarity2012, p.s.Look.Name), (1, 33, 'Adobe Color'))
        return self.log.count('ok   '), self.log.count('WRONG')

    def test_every_menu_line_exports_the_right_settings(self):
        for menu, n in PER_PHOTO.items():
            self.assertEqual(self.run_menu(menu), (n, 0), menu + self.log)
            self.assertIn('All settings were right', self.messages)

    def test_each_export_has_its_own_film(self):
        self.run_menu('Target')
        film, plain = self.exports['target-portra400-preset'], self.exports['target-nofilm']
        self.assertNotEqual(film.HueAdjustmentOrange, plain.HueAdjustmentOrange)
        self.assertEqual(self.exports['target-portra400-profile'].Look.Name, 'Portra 400 PROFILE' + self.set)
        self.assertEqual(self.exports['target-portra400-profile'].HueAdjustmentOrange, 0)

    def test_photos_one_by_one(self):
        self.assertEqual(self.run_menu('Photos', ['A.ORF', 'B.ORF']), (2 * PER_PHOTO['Photos'], 0))

    def test_a_lost_change_is_applied_again(self):
        self.assertEqual(self.run_menu('Target', flaky=True), (PER_PHOTO['Target'], 0))

    def test_changes_that_stay_lost_are_reported(self):
        self.assertGreater(self.run_menu('Target', lost=True)[1], 0)
        self.assertIn('did not get the right settings', self.messages)

    def test_stops_with_a_message(self):
        for switches, said in (({'noreset': True}, 'Reset did not work'), ({'failat': 3}, 'export broke'),
                               ({'hidden': True}, 'is hidden'), ({'without': ('Portra 160 SLIDERS' + self.set,)}, 'Portra 160 SLIDERS')):
            self.run_menu('Target', **switches)
            self.assertIn(said, self.messages)

    def test_an_older_set_is_left_alone(self):
        old = {n.replace(self.set, ' #20200101000000'): s | {'HueAdjustmentOrange': 99.} for n, s in self.presets.items() if self.set in n}
        self.assertEqual(self.run_menu('Target', also=old), (PER_PHOTO['Target'], 0))
        self.assertNotEqual(self.exports['target-portra400-preset'].HueAdjustmentOrange, 99)

    def test_finds_a_copy_another_source_hides(self):
        self.assertEqual(self.run_menu('Target', hidden='source'), (PER_PHOTO['Target'], 0))

    def test_another_photo_is_asked_about(self):
        self.assertEqual(self.run_menu('Target', ['X.ORF'], answer='cancel'), (0, 0))
        self.assertTrue(self.asked)

    def test_too_many_photos(self):
        self.assertEqual(self.run_menu('Effects', ['A.ORF', 'B.ORF']), (0, 0))


if __name__ == '__main__':
    unittest.main()
