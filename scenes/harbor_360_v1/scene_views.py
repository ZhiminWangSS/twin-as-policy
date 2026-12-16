"""Seconds, yaw, pitch, field angles, local camera and azimuth CCW from local east."""
from math import *
def view(t,yaw,pitch,fov,pos,az):
    return t,yaw,pitch,fov,degrees(2*atan(tan(radians(fov/2))*600/960)),pos,az
views={
 'entrance':view(183,180,14,96,(-19.72,.65,1.58),-29),
 'go2_pov':view(198,0,-4,90,(-41,0,.46),180),
 'eco':view(389,-90,6,91,(-9.65,6.1,1.6),0),
 'rotary':view(228,0,6,98,(-68,-16.36,1.6),-134),
 'garden':view(345,0,3,92,(-43,38.5,1.6),-45),
 'office':view(15,0,0,95,(9.24,18.64,11.0),180),
 'lab':view(529,77,0,89,(11.99,23.83,11),174),
 'corridor':view(66,0,0,94,(15.51,22.7,11),-98),
 'gallery':view(96,90,8,97,(13.1,-8,11.02),155),
 'lobby':view(418,0,7,106,(5.18,-7.96,2),46),
 'lift':view(430,0,0,94,(16.55,0,1.97),0),
 'stair':view(154,-90,13,102,(4.98,-4.31,2),-83),
}
views.update({
 'parking':view(330,-90,0,99,(-58.45,55.35,1.6),15),
 'motto':view(316,23,-4,97,(-72.7,52.5,1.6),-60),
 'approach':view(177,0,0,100,(-15.5,-.65,1.6),112),
 'workbench':view(0,0,0,98,(11.8,26.35,11),90),
})
