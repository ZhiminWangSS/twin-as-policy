"""Ephemeral Go2 front-camera worker. Only VideoClient reads, no file output."""
import base64
import hashlib
import json
import select
import sys
import time
import cv2
import numpy as np

cv2.setNumThreads(1)
detector = cv2.ORB_create(nfeatures=800, fastThreshold=14)
matcher = cv2.BFMatcher(cv2.NORM_HAMMING)
WIDTH, HEIGHT = 640, 360


def extract(view):
    gray = cv2.cvtColor(view, cv2.COLOR_BGR2GRAY)
    points, desc = detector.detectAndCompute(gray, None)
    xy = np.float32([p.pt for p in points]).reshape(-1, 2)
    return xy, desc


def distributed(xy):
    if len(xy) < 40:
        return False
    # Avoid accepting a single moving object or a thin edge as the entire scene.
    cells = (xy[:, 0] // (WIDTH/4) + 4*(xy[:, 1] // (HEIGHT/3))).astype(int)
    return bool(len(np.unique(cells)) >= 5 and
                cv2.contourArea(cv2.convexHull(xy)) > .12*WIDTH*HEIGHT)


def pairs(a, b):
    return {m.queryIdx: m.trainIdx for m, n in matcher.knnMatch(a, b, k=2)
            if m.distance < .75*n.distance and m.distance < 54}


def compare(reference, sample):
    a, da = reference
    b, db = sample
    if min(len(a), len(b)) < 40:
        return None
    forward = pairs(da, db)
    if len(forward) < 40:
        return None
    reverse = pairs(db, da)
    both = [(i, j) for i, j in forward.items() if reverse.get(j) == i]
    if len(both) < 40:
        return None
    i, j = np.asarray(both).T
    src, dst = a[i], b[j]
    _, mask = cv2.findHomography(src, dst, cv2.RANSAC, 2.5)
    if mask is None:
        return None
    ok = mask.ravel().astype(bool)
    # Check *unwarped* displacements too. A wall that matches after a large
    # homography is not proof that the camera revisited the same viewpoint.
    if ok.mean() < .72 or not distributed(src[ok]) or not distributed(dst[ok]):
        return None
    flow = np.linalg.norm(src[ok]-dst[ok], axis=1)
    median, p90 = np.percentile(flow, [50, 90])
    if median > 3 or p90 > 6:
        return None
    return dict(inliers=int(ok.sum()), ratio=round(float(ok.mean()), 3),
                median_px=round(float(median), 2), p90_px=round(float(p90), 2))


def run():
    from unitree_sdk2py.core.channel import ChannelFactoryInitialize
    from unitree_sdk2py.go2.video.video_client import VideoClient
    ChannelFactoryInitialize(0, 'eth0')
    client = VideoClient()
    client.SetTimeout(1.8)
    client.Init()
    time.sleep(.45)
    bank = {}
    previous = digest = None
    seq = 0
    # The bridge acknowledges only frames with a stationary, synchronized pose.
    # No client-provided commands, paths or arbitrary SDK calls are accepted.
    while select.select([sys.stdin], [], [], 8)[0]:
        line = sys.stdin.readline().strip()
        if line not in ('next', 'keep'):
            return
        if line == 'keep' and previous is not None and len(bank) < 24:
            bank[seq] = previous
        previous = None
        seq += 1
        try:
            start = time.time()
            code, data = client.GetImageSample()
            end = time.time()
            if code != 0 or not data:
                print(json.dumps(dict(error='unavailable', code=int(code))), flush=True)
                continue
            raw = bytes(data)
            current = hashlib.sha256(raw).digest()
            if current == digest:
                print('{"error":"duplicate"}', flush=True)
                continue
            digest = current
            img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_REDUCED_COLOR_2)
            if img is None:
                raise ValueError('decode')
            view = cv2.resize(img, (WIDTH, HEIGHT), interpolation=cv2.INTER_AREA)
            previous = extract(view)
            matches = []
            useful = distributed(previous[0]) and len(previous[0]) >= 100
            if useful:
                for key, ref in bank.items():
                    match = compare(ref, previous)
                    if match:
                        matches.append(dict(key=key, **match))
            success, jpg = cv2.imencode('.jpg', view, [cv2.IMWRITE_JPEG_QUALITY, 76])
            if not success:
                raise ValueError('preview')
            print(json.dumps(dict(seq=seq, stamp=(start+end)/2, fetch_ms=round(1000*(end-start), 1),
                                  features=len(previous[0]), useful=useful, matches=matches,
                                  jpeg=base64.b64encode(jpg).decode('ascii'))), flush=True)
        except Exception as exc:
            print(json.dumps(dict(error='capture', detail=type(exc).__name__)), flush=True)


if __name__ == '__main__':
    run()
