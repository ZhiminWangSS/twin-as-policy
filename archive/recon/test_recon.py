"""Portable regression tests. No Blender, video or Codex service required."""
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from recon import loop, review, whitebox


def room(ceiling=3., east=8., blocked=False):
    faces = []

    def quad(origin, u, v):
        a = np.array(origin)
        faces.extend([[a, a+u, a+v], [a+u, a+u+v, a+v]])

    for z in (0, ceiling):
        quad([0, 0, z], [8, 0, 0], [0, 6, 0])
    for y in (0, 6):
        quad([0, y, 0], [8, 0, 0], [0, 0, 3])
    quad([0, 0, 0], [0, 6, 0], [0, 0, 3])
    for y in (0, 3.7):
        quad([east, y, 0], [0, 2.3, 0], [0, 0, 3])
    quad([east, 2.3, 2.1], [0, 1.4, 0], [0, 0, .9])
    if blocked:
        quad([east, 2.3, 0], [0, 1.4, 0], [0, 0, 2.1])
    return np.array(faces)


def write_glb(path, triangles):
    # Parent translation, interleaved positions, indexed triangle primitives.
    p = triangles.reshape(-1, 3)[:, [0, 2, 1]]*[1, 1, -1]-[1, 0, 0]
    vertices = np.column_stack((p, np.ones(len(p)))).astype('<f4').tobytes()
    indices = np.arange(len(p), dtype='<u4').tobytes()
    binary = vertices+indices
    doc = dict(asset={'version':'2.0'}, scene=0, scenes=[dict(nodes=[0])],
               nodes=[dict(translation=[1, 0, 0], children=[1]), dict(mesh=0)],
               meshes=[dict(primitives=[dict(attributes=dict(POSITION=0), indices=1)])],
               buffers=[dict(byteLength=len(binary))],
               bufferViews=[dict(buffer=0, byteLength=len(vertices), byteStride=16),
                            dict(buffer=0, byteOffset=len(vertices), byteLength=len(indices))],
               accessors=[dict(bufferView=0, componentType=5126, count=len(p), type='VEC3'),
                          dict(bufferView=1, componentType=5125, count=len(p), type='SCALAR')])
    data = json.dumps(doc).encode()
    data += b' '*(-len(data)%4)
    chunks = struct.pack('<I4s', len(data), b'JSON')+data+struct.pack('<I4s', len(binary), b'BIN\0')+binary
    path.write_bytes(struct.pack('<4sII', b'glTF', 2, 12+len(chunks))+chunks)


class TestRecon(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.scan = cls.root/'demo.ply'
        cls.points = whitebox.make_demo_scan(cls.scan)
        cls.spec = whitebox.extract_whitebox_spec(whitebox.load_scan(cls.scan))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def setUp(self):
        self.out = self.root/self._testMethodName
        self.out.mkdir()
        self.glb = self.out/'scene.glb'

    def test_demo_and_npy(self):
        self.assertGreater(len(self.points), 100000)
        np.testing.assert_allclose(whitebox.load_scan(self.scan), self.points, atol=1e-6)
        path = self.out/'cloud.npy'
        np.save(path, self.points)
        np.testing.assert_array_equal(whitebox.load_scan(path), self.points)

    def test_ascii_ply_and_both_pcd_encodings(self):
        path = self.out/'scan.ply'
        path.write_text('ply\nformat ascii 1.0\nelement vertex 1\nproperty float x\n'
                        'property float y\nproperty float z\nend_header\n1 2 3\n')
        np.testing.assert_array_equal(whitebox.load_scan(path), [[1, 2, 3]])
        path = path.with_suffix('.pcd')
        header = b'FIELDS z i x y\nSIZE 4 4 4 4\nTYPE F F F F\nPOINTS 1\nDATA '
        for payload in (b'ascii\n3 9 1 2\n', b'binary\n'+struct.pack('<4f', 3, 9, 1, 2)):
            path.write_bytes(header+payload)
            np.testing.assert_array_equal(whitebox.load_scan(path), [[1, 2, 3]])

    def test_architecture_and_proxies(self):
        spec = self.spec
        self.assertAlmostEqual(spec['floor_z'], 0, delta=.02)
        self.assertAlmostEqual(spec['ceiling_z'], 3, delta=.02)
        np.testing.assert_allclose(spec['bounds_m'], [0, 8, 0, 6], atol=.02)
        lines = {(i, w['start'][i]) for w in spec['walls'] for i in (0, 1)
                 if w['start'][i] == w['end'][i]}
        self.assertEqual(len(lines), 4)
        self.assertEqual(len(spec['walls']), 5)
        door, = spec['openings']
        np.testing.assert_allclose(door['start'], [8, 2.3], atol=.04)
        np.testing.assert_allclose([door['width'], door['height']], [1.4, 2.1], atol=.04)
        desk, cabinet = spec['proxies']
        for obj, center, size in [(desk, [2, 1.4, .38], [1.6, .8, .76]),
                                  (cabinet, [5.6, 4.3, .95], [1.2, .6, 1.9])]:
            np.testing.assert_allclose(obj['center'], center, atol=.15)
            np.testing.assert_allclose(obj['size'], size, atol=.15)

    def test_skeleton(self):
        skeleton = self.out/'lidar_skeleton.json'
        skeleton.write_text(json.dumps({k:v for k, v in self.spec.items() if k != 'bounds_m'}))
        spec, _ = whitebox.prepare(self.out, skeleton=skeleton)
        self.assertEqual(spec, self.spec)
        script = self.out/'whitebox_builder.py'
        compile(script.read_text(), str(script), 'exec')

    def test_full_wall_skeleton(self):
        pieces = whitebox.split_walls([dict(start=[8, 0], end=[8, 6])],
                                      [dict(start=[8, 2.3], end=[8, 3.7])])
        self.assertEqual(pieces, [dict(start=[8, 0], end=[8, 2.3]),
                                  dict(start=[8, 3.7], end=[8, 6])])

    def test_missing_ceiling(self):
        spec = whitebox.extract_whitebox_spec(self.points[self.points[:, 2] < 2.7])
        self.assertAlmostEqual(spec['ceiling_z']-spec['floor_z'], 3)

    def test_read_only_critic(self):
        sheet = self.out/'sheet.png'
        heatmap = self.out/'map.png'
        heatmap.touch()
        result = dict(passed=True, score_10=9.5, summary='ok', concrete_fixes=[])

        def execute(cmd, **kwargs):
            self.assertEqual(cmd[cmd.index('-s')+1], 'read-only')
            self.assertEqual(cmd.count('-i'), 2)
            self.assertEqual(cmd[-1], '-')
            schema = json.loads(Path(cmd[cmd.index('--output-schema')+1]).read_text())
            self.assertEqual(set(schema['required']), set(result))
            Path(cmd[cmd.index('-o')+1]).write_text(json.dumps(result))

        with patch('subprocess.run', side_effect=execute):
            self.assertEqual(loop.run_visual_critic(sheet, heatmap, {}), result)

    def test_mesh_and_unified_review(self):
        write_glb(self.glb, room())
        np.testing.assert_allclose(review.read_glb(self.glb), room(), atol=1e-6)
        refs = self.out/'refs'
        refs.mkdir()
        Image.new('RGB', (50, 50), 'blue').save(refs/'sample.jpg')
        Image.new('RGB', (100, 50)).save(self.out/'render_persp.png')
        good = review.review(self.glb, self.spec, self.out, self.scan, refs)
        self.assertTrue(good['passed'])
        self.assertGreater(good['lidar']['reverse_coverage'], .98)
        self.assertEqual(len(good['lidar']['worst_cells']), 5)
        self.assertGreater(good['nav']['walkable_area_m2'], 30)
        for name in ('lidar_residual_map', 'nav_clearance_map', 'visual_review_sheet'):
            with Image.open(self.out/(name+'.png')) as image:
                image.verify()
        write_glb(self.glb, room(3.5, 8.5))
        bad = review.review(self.glb, dict(self.spec, ceiling_z=3), self.out, self.scan)
        self.assertFalse(bad['passed'])
        self.assertAlmostEqual(bad['lidar']['ceiling_dz_m'], .5, places=6)
        self.assertAlmostEqual(bad['lidar']['p90_m'], .5, delta=.025)
        self.assertTrue(bad['feedback'])

    def test_blocked_door_without_scan(self):
        write_glb(self.glb, room(blocked=True))
        report = review.review(self.glb, self.spec, self.out)
        self.assertIsNone(report['lidar'])
        self.assertFalse(report['passed'])
        self.assertEqual(report['nav']['blocked_openings'], [0])

    def test_prompt_and_dry_run(self):
        prompt = loop.build_master_prompt(self.out, self.spec, 'walk.mp4', {'feedback':['gap']},
                                          {'concrete_fixes':['wood']}, 3, '/custom/blender')
        for text in ('walk.mp4', 'gap', 'wood', 'scene_detail.py', 'whitebox_builder.py',
                     '/custom/blender --factory-startup -b', 'iteration 3', '100% faithful'):
            self.assertIn(text, prompt)
        write_glb(self.out/'whitebox.glb', room())
        with patch('subprocess.run') as run:
            self.assertEqual(loop.run_loop(self.out, demo=True, dry_run=True), 0)
            run.assert_not_called()
        self.assertIn('worst_cells', (self.out/'iter_01/prompt.txt').read_text())
        self.assertFalse((self.out/'iter_02').exists())

    def test_loop_converges(self):
        def render(*args):
            write_glb(self.glb, room())
            (self.out/'scene.blend').touch()
            for view in ('persp', 'topdown'):
                Image.new('RGB', (50, 50)).save(self.out/f'render_{view}.png')

        with patch.object(loop, 'prepare', return_value=(self.spec, self.scan)), \
             patch.object(loop, 'run_builder') as builder, \
             patch.object(loop, 'run_blender', side_effect=render), \
             patch.object(loop, 'run_visual_critic', side_effect=[
                 dict(passed=False, concrete_fixes=['restore desk']), dict(passed=True)]):
            self.assertEqual(loop.run_loop(self.out, scan=self.scan), 0)
        self.assertEqual(builder.call_count, 2)
        self.assertIn('restore desk', (self.out/'iter_02/prompt.txt').read_text())
        self.assertTrue(json.loads((self.out/'iter_02/summary.json').read_text())['passed'])

    def test_retry_budget(self):
        with patch.object(loop, 'prepare', return_value=(self.spec, self.scan)), \
             patch.object(loop, 'run_builder', side_effect=ValueError('bad script')) as builder:
            self.assertEqual(loop.run_loop(self.out, scan=self.scan, max_iters=2), 1)
        self.assertEqual(builder.call_count, 2)
        self.assertIn('bad script', (self.out/'iter_02/prompt.txt').read_text())


if __name__ == '__main__':
    unittest.main()
