#!/usr/bin/env python3
"""Tests of colour_model.py and its data. No camera, photos or firmware needed.  usage: test_colour_model.py"""
import json, re, tempfile, unittest
from pathlib import Path
import numpy as np
import colour_model as m
from sector_edges import CIRCLE

NAMED = {n: i for i, n in enumerate(m.NAMES)}


def steps(**kw):
    out = [0] * 12
    for name, v in kw.items():
        out[NAMED[name.replace('_', '-')]] = v
    return out


class Areas(unittest.TestCase):
    def test_each_ring_covers_the_circle_once(self):
        for ring in (0, 1):
            slots = sorted(range(ring, 12, 2), key=lambda s: m.START[s])
            for s, after in zip(slots, slots[1:] + slots[:1]):
                gap = (m.START[after] - m.START[s] - m.LENGTH[s]) % CIRCLE
                self.assertLess(m.deg(gap), 1.1)

    def test_at_a_peak_only_that_colour_acts(self):
        for s in m.SLOTS:
            w = m.weights([m.peak_angle(s)])[0]
            self.assertAlmostEqual(w[s], 1)
            self.assertLess(np.delete(w, s).max(), 0.1)


class Camera(unittest.TestCase):
    def test_hue_matches_photos_not_used_in_the_fit(self):
        err, change = m.errors('chart', 'hue')
        self.assertLess(m.rms(err), 1.0)
        self.assertLess(m.rms(err[np.abs(change) >= 1]), 2.0)

    def test_fit_errors(self):
        for name, axis, limit in (('camera', 'hue', 1.0), ('camera', 'sat', 0.02), ('camera', 'lum', 1.0),
                                  ('levels', 'hue', 1.5), ('levels', 'sat', 0.05), ('levels', 'lum', 2.5)):
            self.assertLess(m.rms(m.errors(name, axis)[0]), limit, (name, axis))

    def test_a_pale_colour_turns_less(self):
        full = m.camera_change('hue', steps(Yellow=5), [m.peak_angle(0)])[0]
        half = m.camera_change('hue', steps(Yellow=5), [m.peak_angle(0)], m.hue_full() / 2)[0]
        self.assertAlmostEqual(half, full / 2)

    def test_the_photos_used_the_saturation_and_lightness_tables_of_today(self):
        # Hue: each photo keeps the raw of the hue_tab it was taken with (v0.42-beta's for these), which the fit uses
        for name in ('camera', 'chart', 'levels'):
            for c in m.load(name):
                for axis in ('sat', 'lum'):
                    self.assertEqual(c['raw'][axis], m.raw_for(axis, c['steps'][axis]), (c['file'], axis))

    def test_red_hue_leaves_the_chart_red_alone(self):
        red = next(p for p in m.load('chart')[0]['patches'] if p[0] == 'Red')
        self.assertEqual(m.camera_change('hue', steps(Red=5), [m.angle(red[2:])])[0], 0)

    def test_hue_and_saturation_keep_the_luma(self):
        self.assertLess(m.rms([dy for axis, _, _, dy in m.luma_readings() if axis != 'lum']), 0.002)

    def test_lightness_adds_luma_by_chroma(self):
        left = [dy - m.light_strength() * raw * c for axis, raw, c, dy in m.luma_readings() if axis == 'lum']
        self.assertLess(m.rms(left), 0.005)


class Generated(unittest.TestCase):
    """The files made from the firmware source and the photos are up to date: LookLab and the camera's bars
    (card/mkhbar.py) read measured_colour.json."""
    def test_measured_colour_json_is_a_fresh_export(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / 'm.json'
            m.export(out)
            self.assertEqual(json.loads(out.read_text()), json.loads((m.ROOT / 'webapp/src/data/measured_colour.json').read_text()),
                             'run colour_model.py export')

    def test_looklab_hue_step_is_the_firmwares(self):
        even = float(re.search(r'OM3_HUE_EVEN = ([\d.]+)', (m.ROOT / 'webapp/src/preview.ts').read_text())[1])
        for s in m.SLOTS:
            self.assertEqual([m.raw_value('hue', s, k) for k in (-1, 1)], [even, -even], m.NAMES[s])


class Lightroom(unittest.TestCase):
    def test_measured_value_comes_back(self):
        _, points = m.lightroom_points('hue', 'hue')
        np.testing.assert_allclose(m.lightroom_change('hue', {'orange': 40}), points['orange', 40])

    def test_strength_by_chroma_is_one_at_the_chart(self):
        got = m.lightroom_strength()
        for axis in m.AXES:
            self.assertEqual(got[axis][m.LR_CHART_ROW], 1, axis)
        self.assertLess(got['hue'][0], 1)

    def test_value_outside_the_measured_range_is_refused(self):
        with self.assertRaises(ValueError):
            m.lightroom_change('hue', {'orange': 120})


if __name__ == '__main__':
    unittest.main()
