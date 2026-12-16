"""Wire types. A pose refers to the body centre, yaw positive east toward north."""
import math
from dataclasses import asdict, dataclass, field
from typing import List, Literal, Optional, Tuple

Point = Tuple[float, float, float]


def number(value, name):
    if type(value) not in (float, int) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return float(value)


def wrap(angle):
    return math.atan2(math.sin(angle), math.cos(angle))


@dataclass(frozen=True)
class Pose:
    x: float
    y: float
    z: float
    yaw: float

    @property
    def xyz(self) -> Point:
        return self.x, self.y, self.z


@dataclass(frozen=True)
class OdomSample(Pose):
    stamp: float

    @classmethod
    def parse(cls, obj):
        if not isinstance(obj, dict):
            raise ValueError("expected odom object")
        return cls(*(number(obj.get(k), k) for k in ("x", "y", "z", "yaw", "stamp")))


@dataclass(frozen=True)
class GoalRequest:
    x: Optional[float] = None
    y: Optional[float] = None
    z: float = 0.0
    lng: Optional[float] = None
    lat: Optional[float] = None
    node: Optional[str] = None

    @classmethod
    def parse(cls, obj):
        if not isinstance(obj, dict) or set(obj) - {"z"} not in (
            {"x", "y"}, {"lng", "lat"}, {"node"}
        ):
            raise ValueError("provide one of x/y, lng/lat or node")
        return cls(**obj)

    def resolve(self, world) -> Point:
        if self.node is not None:
            if not isinstance(self.node, str) or self.node not in world.nodes:
                raise ValueError("unknown waypoint")
            return world.nodes[self.node]
        if self.lng is not None:
            x, y = world.gcj_to_enu(number(self.lng, "lng"), number(self.lat, "lat"))
        else:
            x, y = number(self.x, "x"), number(self.y, "y")
        world.require_inside(x, y)
        return x, y, number(self.z, "z")


@dataclass(frozen=True)
class ObstaclePatch:
    e: float
    n: float
    radius_m: float
    label: str = "obstacle"

    @classmethod
    def parse(cls, obj):
        if not isinstance(obj, dict):
            raise ValueError("expected obstacle object")
        label = obj.get("label", "obstacle")
        if not isinstance(label, str) or len(label) > 128:
            raise ValueError("invalid obstacle label")
        radius = number(obj.get("radius_m"), "radius_m")
        if radius <= 0:
            raise ValueError("radius_m must be positive")
        return cls(number(obj.get("e", obj.get("x")), "e"),
                   number(obj.get("n", obj.get("y")), "n"), radius, label)


@dataclass
class ActionCommand:
    action: Literal["move_to", "arrived", "stop"]
    dx: float = 0.0
    dy: float = 0.0
    dtheta: float = 0.0
    step_m: float = 0.0
    reason: str = ""
    mode: str = ""
    twin_pose: Optional[Pose] = None
    gcj02: Optional[dict] = None
    remaining_m: Optional[float] = None
    relocalized: bool = False
    reloc_confidence: Optional[float] = None
    path_preview_enu: List[Point] = field(default_factory=list)

    def to_dict(self):
        return asdict(self)
