"""Run with NumPy and OpenCV. Does not import DDS or open a camera."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from camera import compare, extract, distributed, cv2, np
rng = np.random.RandomState(711)
img = rng.randint(0, 256, (360, 640, 3), np.uint8)
a = extract(img)
assert distributed(a[0])
assert compare(a, extract(np.roll(img, 1, axis=1)))['inliers'] > 65
assert compare(a, extract(np.roll(img, 12, axis=1))) is None
assert compare(a, extract(rng.randint(0, 256, img.shape, np.uint8))) is None
assert compare(a, extract(np.zeros_like(img))) is None
patch = np.zeros_like(img)
patch[100:200, 100:200] = img[100:200, 100:200]
assert compare(extract(patch), extract(patch)) is None
print('PASS: small offset, shifted viewpoint, unrelated view, blank view, small patch')
