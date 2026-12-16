"""Compare private survey windows to the public L03 geometry without publishing a pose."""
import argparse
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from fusion import APP, OUT, build_features, dump, read
from lab import floor_scan
from observations import apply
from register import register, xyz_features


def compare(directory):
    meta, target = build_features(directory, 'L03 • lab suite and corridor')
    reference = read(OUT/'match.json')
    if (meta['reference'] != reference['glb_sha256'] or
            meta['model_enu_from_v2'] != reference['model_enu_from_v2']):
        raise ValueError('Model or campus projection mismatch')
    tree = cKDTree(target)
    report = {}
    for name in ('first', 'latest'):
        row = reference[name]
        capture = row['capture']
        if not capture.isdigit():
            raise ValueError('Invalid capture')
        scan, _, transform, _, _ = floor_scan(APP/'surveys'/capture)
        result = register(scan, target, multistart=True)
        projection = np.array(row['model_from_odom']) @ np.linalg.inv(transform)
        projection[2, 3] = 0
        residual = tree.query(apply(xyz_features(scan, .12), projection))[0]
        report[name] = dict(capture=capture, direct=result, original_pose=row['pose'],
                            projected=dict(inlier=float(np.mean(residual < .18)),
                                           median_m=float(np.median(residual))))
        print(name, 'accepted', result['accepted'], 'inlier', result['best']['inlier'],
              'margin', result['margin'])
    dump(directory/'fit.json', report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    compare(parser.parse_args().directory)
