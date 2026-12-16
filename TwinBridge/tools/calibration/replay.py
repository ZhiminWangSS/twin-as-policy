from round import *
from pathlib import Path
# Preserve the lidar origin. The UI applies exactly the same lever arm to live and saved poses.
r=[]
for z in rows:
 if not 38<=z[1]-T[0]<=60: continue
 if z[0]=='S':
  r.append(z+[None])
 else:
  q=L@R(np.array(z[6:10]))@L.T
  r.append(['O',z[2],*(L@np.array(z[3:6])),math.atan2(q[1,0],q[0,0]),(z[1]-z[2])*1000])
r.sort(key=lambda x:x[1])
Path("work/replay.json").write_text(json.dumps(r,separators=(',',':')))
