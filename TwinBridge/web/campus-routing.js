import { Raster } from './raster.js';

// Both consoles use ENU at their boundaries. The private operator model has
// its own registration and must never use the public simulation floor mask.
export function campusRouting(manifest, travMeta, floorGrid, stairsEnabled) {
  const waypoints = manifest.navigation.waypoints_m;
  const adj = {};
  const travGrid = Uint8Array.from(atob(travMeta.data_b64), c => c.charCodeAt(0));
  if (travGrid.length !== travMeta.width * travMeta.height) throw Error('Invalid campus raster');
  for (const node of Object.keys(waypoints)) adj[node] = [];
  for (const e of manifest.navigation.edges) {
    adj[e.start].push({ to: e.end, len: e.length_m, mode: e.mode });
    if (!adj[e.end].some(x => x.to === e.start)) {
      adj[e.end].push({ to: e.start, len: e.length_m, mode: e.mode });
    }
  }

  function enuToGcj(e, n) {
    const f = manifest.frame;
    const cal = f.calibration;
    const [u0, v0] = f.origin_pixel_z18;
    const mpp = cal.meters_per_pixel;
    const u = u0 + e / mpp;
    const v = v0 - n / mpp;
    const tileX = cal.tile_x_range[0] + u / 256.0;
    const tileY = cal.tile_y_range[0] + v / 256.0;
    const nTiles = Math.pow(2, cal.zoom);
    const lng = (tileX / nTiles) * 360.0 - 180.0;
    const lat = (Math.atan(Math.sinh(Math.PI * (1 - (2 * tileY) / nTiles))) * 180.0) / Math.PI;
    return [lng, lat];
  }

  function gcjToEnu(lng, lat) {
    const f = manifest.frame;
    const cal = f.calibration;
    const [u0, v0] = f.origin_pixel_z18;
    const mpp = cal.meters_per_pixel;
    const nTiles = Math.pow(2, cal.zoom);
    const tileX = ((lng + 180.0) / 360.0) * nTiles;
    const latRad = (lat * Math.PI) / 180.0;
    const tileY = ((1.0 - Math.log(Math.tan(latRad) + 1 / Math.cos(latRad)) / Math.PI) / 2.0) * nTiles;
    const u = (tileX - cal.tile_x_range[0]) * 256.0;
    const v = (tileY - cal.tile_y_range[0]) * 256.0;
    return [(u - u0) * mpp, (v0 - v) * mpp];
  }

  function enuToGrid(e, n) {
    return [
      Math.floor((e - travMeta.min_e) / travMeta.resolution_m),
      Math.floor((n - travMeta.min_n) / travMeta.resolution_m)
    ];
  }

  function gridToEnu(gx, gy) {
    return [
      travMeta.min_e + (gx + 0.5) * travMeta.resolution_m,
      travMeta.min_n + (gy + 0.5) * travMeta.resolution_m
    ];
  }

  function getTravCell(gx, gy) {
    if (gx < 0 || gx >= travMeta.width || gy < 0 || gy >= travMeta.height) return 2;
    return travGrid[gy * travMeta.width + gx];
  }

  function isCellPassable(val) {
    return val === 0 || (stairsEnabled() && val === 1);
  }

  function snapToNearestWalkable(e, n) {
    const [gx0, gy0] = enuToGrid(e, n);
    if (isCellPassable(getTravCell(gx0, gy0))) {
      return { e, n, snapped: false, distM: 0, origVal: getTravCell(gx0, gy0) };
    }
    let best = null, distM = Infinity;
    for (let r = 1; r < Math.max(travMeta.width,travMeta.height); r++) {
      for (let k = -r; k <= r; k++) {
        for (const [dx,dy] of [[k,-r],[k,r],[-r,k],[r,k]]) {
          const i = gx0+dx, j = gy0+dy;
          if (!isCellPassable(getTravCell(i,j))) continue;
          const [x,y] = gridToEnu(i,j);
          const distance = Math.hypot(e-x,n-y);
          if (distance < distM) { best = { e:x, n:y }; distM = distance; }
        }
      }
      if (distM <= (r+.5)*travMeta.resolution_m) break;
    }
    return best ? {...best, snapped:true, distM} : {e,n,snapped:false};
  }

  class CampusGrid extends Raster {
    constructor() {
      super();
      this.w = travMeta.width;
      this.h = travMeta.height;
      this.origin = [travMeta.min_e, travMeta.min_n];
      this.cell = travMeta.resolution_m;
      this.base = travGrid;
      this.radius = .45;
      this.rotation = 0;
    }
    open(i) { return isCellPassable(this.base[i]); }
    weight(i) { return this.base[i] === 1 ? 2.6 : 1; }
  }

  function computeGraphShortestPath(src, dst) {
    if (!waypoints[src] || !waypoints[dst]) return [];
    const dist = {}, prev = {};
    const unvisited = new Set(Object.keys(waypoints));
    for (const k of unvisited) dist[k] = Infinity;
    dist[src] = 0;
    while (unvisited.size > 0) {
      let u = null, best = Infinity;
      for (const k of unvisited) if (dist[k] < best) { best = dist[k]; u = k; }
      if (u === null || best === Infinity) break;
      unvisited.delete(u);
      if (u === dst) break;
      for (const edge of (adj[u] || [])) {
        if (!unvisited.has(edge.to)) continue;
        if (!stairsEnabled() && edge.mode === 'stair') continue;
        const alt = dist[u] + edge.len;
        if (alt < dist[edge.to]) { dist[edge.to] = alt; prev[edge.to] = u; }
      }
    }
    if (dist[dst] === Infinity) return [];
    const out = [];
    let cur = dst;
    while (cur) { out.push(cur); cur = prev[cur]; }
    return out.reverse();
  }

  function waypoint(node) {
    const [x, y, z] = waypoints[node];
    return { x, y, z, node, label: node };
  }

  function rasterRoute(grid, a, b) {
    const path = grid.find(a, b);
    if (!path) return [];
    return path.map((p, i) => ({ ...p, z: i === path.length-1 ? b.z : a.z }));
  }

  function transfer(upper, lower) {
    // Restrict graph use to the inter-floor link and disconnected lobby.
    const options = [['cab 3', 'cab 1', 'mat']];
    if (stairsEnabled()) options.push(['stair top', 'stair foot', 'lobby']);
    let best = [], length = Infinity;
    for (const [top, bottom, exit] of options) {
      const lead = rasterRoute(floorGrid, upper, waypoint(top));
      if (!lead.length) continue;
      for (const portal of [bottom, exit]) {
        const tail = rasterRoute(campusGrid, waypoint(portal), lower);
        const middle = computeGraphShortestPath(top, portal).map(waypoint);
        if (!tail.length || !middle.some(p => p.node === bottom)) continue;
        const path = [...lead.slice(0,-1), ...middle, ...tail.slice(1)].filter((p,i,pts) =>
          !i || p.x !== pts[i-1].x || p.y !== pts[i-1].y || p.z !== pts[i-1].z);
        let d = 0;
        for (let i = 1; i < path.length; i++) {
          const a = path[i-1], b = path[i];
          d += Math.hypot(a.x-b.x, a.y-b.y, a.z-b.z);
        }
        if (d < length) { best = path; length = d; }
        break;
      }
    }
    return best;
  }

  function planAnyPointToAnyPoint(a, b) {
    const up = a.z > 4.5, goalUp = b.z > 4.5;
    if (!floorGrid && (up || goalUp)) {
      // V2 operator reference has no public-floor calibration. Keep named links.
      return computeGraphShortestPath(a.node, b.node).map(waypoint);
    }
    const pts = up === goalUp ? rasterRoute(up ? floorGrid : campusGrid, a, b)
      : up ? transfer(a, b) : transfer(b, a).reverse();
    if (pts.length) {
      pts[0].node = a.label;
      pts.at(-1).node = b.label;
    }
    return pts;
  }

  function getTravGcjBounds() {
    const [swLng, swLat] = enuToGcj(travMeta.min_e, travMeta.min_n);
    const [neLng, neLat] = enuToGcj(travMeta.max_e, travMeta.max_n);
    return { swLng, swLat, neLng, neLat };
  }

  const campusGrid = new CampusGrid();
  return { campusGrid, enuToGcj, gcjToEnu, getTravGcjBounds, enuToGrid, getTravCell,
      isCellPassable, snapToNearestWalkable, waypoint, computeGraphShortestPath, planAnyPointToAnyPoint };
}
