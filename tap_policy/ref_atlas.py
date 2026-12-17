"""North-up reference sheets. Only the compressed result lives on the World."""
import math
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont

from .world import CAMPUS

INDOOR = ("lab", "desks", "vestibule", "suite door", "corridor", "lift landing", "gallery", "stair top")
OUTDOOR = ("Go2", "plaza axis", "glass doors", "hedges", "rotary", "entry drive", "gate view", "plaza north")
ROOMS = (("indoor_lab", "Lab"), ("indoor_corridor", "Corridor"),
         ("atrium", "Atrium / spiral stair"), ("indoor_lobby", "Lobby"))
LANDMARKS = (("research_bldg", "Research building"), ("go2_pov", "Go2 POV"),
             ("hall", "Oval hall"), ("gate", "North gate"))
DARK = "#122334"


def _font(size):
    for name in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def _render(key, size):
    with Image.open(CAMPUS / f"render_{key}.png") as im:
        return im.convert("RGB").resize(size)


def _map(world, indoor):
    # Sample inverse ENU -> raster coordinates, accounting for floor rotation.
    if indoor:
        f = world.floor
        raster = Image.frombytes("L", (f.width, f.height), f.base_grid)
        raster = raster.point([35]*4 + [227]*252).convert("RGB")
        left, north, scale = 30, 77, 16

        def source(e, n):
            x, y = f.local(e, n)
            return (x-f.min_e)/f.res, (y-f.min_n)/f.res
    else:
        spec = world.manifest["frame"]["ortho"]
        cx, cy = spec["center_m"]
        raster = _render("ortho_amap", (1280, 1280))
        left, north, scale = -60, 150, 6

        def source(e, n):
            return (640+(e-cx)/spec["meters_per_pixel"], 640+(cy-n)/spec["meters_per_pixel"])

    a, b = source(left, north)
    c, d = source(left+1/scale, north)
    e, g = source(left, north-1/scale)
    tile = raster.transform((640, 800), 0, (c-a, e-a, a, d-b, g-b, b), fillcolor=DARK)
    if not indoor:
        pen = ImageDraw.Draw(tile)
        for t in range(0, 640, 120):
            pen.text((t+3, 2), str(left+t//scale), "white", _font(18), stroke_width=2, stroke_fill=DARK)
            pen.line((t, 0, t, 30), "white", 2)
        for t in range(60, 800, 120):
            pen.text((3, t), str(north-t//scale), "white", _font(18), stroke_width=2, stroke_fill=DARK)
            pen.line((0, t, 30, t), "white", 2)
    return tile, lambda x, y: (round((x-left)*scale), round((north-y)*scale))


def _sheet(world, indoor):
    attr = "_indoor_atlas" if indoor else "_outdoor_atlas"
    if hasattr(world, attr):
        return getattr(world, attr)
    page = Image.new("RGB", (2160, 900), DARK)
    pen = ImageDraw.Draw(page)
    title, label, small = map(_font, (28, 23, 19))
    tile, pixel = _map(world, indoor)
    page.paste(tile, (20, 76))
    pen.text((20, 20), "3F  /  5 cm clearance map" if indoor else "Campus  /  ENU metres", "white", title)
    pen.text((410, 24), "+X East   /   +Y North", "#72e6fa", label)
    pen.text((1090, 20), "Camera ENU (m)    /    yaw in degrees CCW from East", "white", title)

    def dot(x, y, i):
        color = "#ff5757" if i % 2 else "#37e4ff"
        pen.ellipse((x-13, y-13, x+13, y+13), color, DARK, 2)
        pen.text((x-6, y-11), str(i), DARK, small)

    for i, name in enumerate(INDOOR if indoor else OUTDOOR, 1):
        xyz = world.nodes[name]
        x, y = pixel(*xyz[:2])
        dot(x+20, y+76, i)
        row = 112+(i-1)*98
        dot(696, row, i)
        pen.text((722, row-15), name, "white", label)
        pen.text((722, row+17), _coords(xyz if indoor else xyz[:2]), "#c2d7e9", small)
    for i, (key, name) in enumerate(ROOMS if indoor else LANDMARKS):
        x, y = 1090+i%2*535, 76+i//2*408
        page.paste(_render(key, (520, 293)), (x, y))
        camera = world.manifest["cameras"][key]
        eye, target = camera["eye"], camera["target"]
        yaw = math.degrees(math.atan2(target[1]-eye[1], target[0]-eye[0]))
        if indoor:
            name += "   1F z=0.42" if key == "indoor_lobby" else "   3F z=8.82"
        pen.text((x, y+304), name, "white", label)
        pen.text((x, y+342), f"{_coords(eye)}   yaw {yaw:+.2f}", "#72e6fa", small)
    out = BytesIO()
    page.save(out, "JPEG", quality=86 if indoor else 80, optimize=True)
    data = out.getvalue()
    setattr(world, attr, data)
    return data


def _coords(values):
    return "(" + ", ".join(f"{v:.3f}" for v in values) + ")"


def indoor_sheet_jpeg(world):
    return _sheet(world, True)


def outdoor_sheet_jpeg(world):
    return _sheet(world, False)


def reference_jpegs(world, hint, include_both=False):
    is_indoor = hint.z > 2 or (hint.z >= .25 and hint.x >= 32)
    try:
        return [(name+"_atlas.jpg", make(world)) for name, make in
                (("indoor", indoor_sheet_jpeg), ("outdoor", outdoor_sheet_jpeg))
                if include_both or (name == "indoor") == is_indoor]
    except FileNotFoundError:
        return []
