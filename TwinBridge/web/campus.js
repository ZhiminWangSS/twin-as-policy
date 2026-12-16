// Local Shadow edition. Campus functions adapted from ZhiminWangSS/twin-as-policy interactive.html @6275eb2 + @8b91238.
import * as THREE from 'three';
import {CAMPUS,NAV,REVISION,REFERENCE,verifyMap,checkProjection} from './official.js';
import {drawOfficialFloor} from './floor-map.js';
import {FloorGrid} from './floor-grid.js';
import {drawFloor,floorFrame} from './lab.js';
import {createScan} from './scan.js';
import {validateScan,labStance} from './scene-math.js';
import {campusSection} from './section.js';
import {validMatch,registeredPose,snapshot,reference} from './fusion.js';
import {go2} from './model.js';
import {nearestRoute} from './distance.js';
    import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
    import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
    import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
    import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

    /* =====================================================================
       1. State & Real 3D BVH Traversability Grid
    ===================================================================== */
    let manifest = null;
    let travMeta = null;
    let travGrid = null; // Uint8Array(W*H): 0=walkable, 1=stairs/curb, 2=non-traversable
    let showTravOverlay = false;
    let allowStairs = false;

    let waypoints = {};
    let adj = {};
    let activePathPoints = [];

    let pickMode = 'pan';
    let startPoint = null;
    let goalPoint = null;

    let cameraMode = 'orbit', section;
    const navigationVisuals = new THREE.Group();

    let totalMeters = 0;
    let realTrailENU = [], realPose=null;
    // Map engines
    let leafletMap, leafletLayers={}, leafletOverlays={};
    // Three.js High-Res GLB Engine
    let scene, camera, renderer, controls, floorPlanner;
    let campusGlbGroup = null, campusBytes, fusion=null, measuredPoints, measuredPlan;
    let overlayRequested=new URLSearchParams(location.search).get('points')==='1';
    const localTime=t=>new Date(t*1000).toLocaleTimeString('zh-CN',{timeZone:'Asia/Shanghai',hour12:false});
    const operator=location.origin==='http://127.0.0.1:8766'&&new URLSearchParams(location.search).get('mode')==='operator';
    const asset=operator?'fusion/campus.glb':CAMPUS;
    let floorSpec;
    async function sha(bytes){
      const hash=await crypto.subtle.digest('SHA-256',bytes);
      return Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,'0')).join('');
    }
    async function readAsset(path){
      const res=await fetch(path,{cache:'no-store'});
      if(!res.ok)throw Error('无法读取场景资源 '+path);
      return res.arrayBuffer();
    }
    async function loadCampus(){
      const [model,grid]=await Promise.all([readAsset(asset),operator?null:readAsset(NAV)]);
      campusBytes=model;
      const digest=await sha(model);
      if(!operator){
        floorSpec=JSON.parse(new TextDecoder().decode(grid));
        verifyMap(floorSpec,digest,await sha(grid));
      }
      try{
        const status=await (await fetch('/api/status',{cache:'no-store'})).json();
        if(!status.hasRegistration)return;
        const m=await (await fetch('fusion/match.json',{cache:'no-store'})).json();
        if(!operator)checkProjection(floorSpec,m);
        if(!validMatch(m,operator?digest:REFERENCE))throw Error('模型或配准记录不一致');
        fusion=m;
      }catch(e){console.warn('已停用雷达配准',e.message)}
    }
    function planCloud(xyz){
      // Leaflet's Mercator pixels and the model EN axes differ by translation and scale here.
      const r=13,[x,y]=fusion.latest.pose,pixels=1560,scale=pixels/(2*r);
      const canvas=document.createElement('canvas');canvas.width=canvas.height=pixels;
      const ctx=canvas.getContext('2d');
      ctx.fillStyle='rgba(0,145,165,.54)';
      for(let i=0;i<xyz.length;i+=3){
        ctx.fillRect((xyz[i]/1000-x+r)*scale-1.2,(y+r-xyz[i+1]/1000)*scale-1.2,2.4,2.4);
      }
      const bounds=[latLng({x:x-r,y:y-r}),latLng({x:x+r,y:y+r})];
      return L.imageOverlay(canvas.toDataURL(),bounds,{interactive:false,opacity:.85,zIndex:260});
    }
    function updatePoints(){
      const show=!!(fusion&&cameraMode==='labv2'&&realPose?.anchor_type==='fusion');
      $('labTag').hidden=!show;
      if(measuredPoints)measuredPoints.visible=show&&overlayRequested;
      if(measuredPlan){
        if(show&&overlayRequested&&inside&&!scan)measuredPlan.addTo(leafletMap);
        else measuredPlan.remove();
      }
      if(!show)return;
      const on=!!measuredPoints?.visible;
      $('labTag').setAttribute('aria-pressed',String(on));
      write('labTag',(on?'隐藏点云':'叠加点云')+' · '+localTime(fusion.latest.summary.last));
    }
    async function togglePoints(enabled){
      overlayRequested=enabled;
      if(enabled&&!measuredPoints&&fusion&&renderer){
        const button=$('labTag');
        if(button.disabled)return;
        button.disabled=true;
        try{
          const cloud=await (await fetch('fusion/'+fusion.points,{cache:'no-store'})).json();
          if(cloud.capture!==fusion.latest.capture||!Array.isArray(cloud.xyz)||!cloud.xyz.length||
            cloud.xyz.length>450000||cloud.xyz.length%3||!cloud.xyz.every(v=>Number.isSafeInteger(v)&&Math.abs(v)<2000000))
            throw Error('点云与配准记录不一致');
          const xyz=cloud.xyz,points=new Float32Array(xyz.length);
          for(let i=0;i<xyz.length;i+=3){
            points[i]=xyz[i]/1000;points[i+1]=xyz[i+2]/1000;points[i+2]=-xyz[i+1]/1000;
          }
          measuredPlan=planCloud(xyz);
          const g=new THREE.BufferGeometry();
          g.setAttribute('position',new THREE.BufferAttribute(points,3));
          measuredPoints=new THREE.Points(g,new THREE.PointsMaterial({size:.035,color:0x00b7cb,
            opacity:.73,transparent:true,depthTest:false,depthWrite:false,toneMapped:false}));
          measuredPoints.renderOrder=30;scene.add(measuredPoints);
        }catch(e){overlayRequested=false;hint('无法叠加点云 · '+e.message)}
        finally{button.disabled=false}
      }
      updatePoints();
    }
    let campusPickMeshes = [];
    let threeTravOverlay = null;
    let threePathLine = null;
    let threeGo2Real = null;



    let threeNodeMeshes = [];

    const raycaster = new THREE.Raycaster();
    const pointerNDC = new THREE.Vector2();

    let ws = null;


    /* Exact Web Mercator GCJ-02 <-> Twin ENU Transform */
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

    /* =====================================================================
       2. Boot: Load campus_manifest.json + Real 3D traversability_grid.json
    ===================================================================== */
    async function boot() {
      const [mResp, tResp] = await Promise.all([
        fetch('blender_tsinghua_harbor/campus_manifest.json'),
        fetch('blender_tsinghua_harbor/traversability_grid.json')
      ]);
      manifest = await mResp.json();
      travMeta = await tResp.json();

      // Decode base64 uint8 traversability grid (353 x 353 @ 1.0m)
      const bin = atob(travMeta.data_b64);
      travGrid = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) travGrid[i] = bin.charCodeAt(i);

      waypoints = manifest.navigation.waypoints_m;
      Object.keys(waypoints).forEach(k => adj[k] = []);
      for (const e of manifest.navigation.edges) {
        if (!adj[e.start]) adj[e.start] = [];
        if (!adj[e.end]) adj[e.end] = [];
        adj[e.start].push({ to: e.end, len: e.length_m, mode: e.mode });
        if (!adj[e.end].some(x => x.to === e.start)) {
          adj[e.end].push({ to: e.start, len: e.length_m, mode: e.mode });
        }
      }


      await loadCampus();
      initLeafletAmap();
      let glOK=true;
      try {await initThreeHighResTwin();}catch(e){
        glOK=false;renderer=null;console.warn(e);
        document.getElementById('glbLoaderBadge').textContent='当前设备无 3D 渲染，二维地图可用';
        document.querySelectorAll('[data-view],#cutaway').forEach(b=>b.disabled=true);
      }
      await initBridge(glOK);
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
      return val === 0 || (allowStairs && val === 1);
    }

    function getSurfaceLabel(e, n, z) {
      if (e<travMeta.min_e||n<travMeta.min_n||e>=travMeta.max_e||n>=travMeta.max_n) return '超出模型范围';
      if (z > 7) return '模型 · 3F';
      if (z > 3) return '模型 · 2F';
      const [gx, gy] = enuToGrid(e, n);
      const v = getTravCell(gx, gy);
      if (v === 0) return '模型 · 路面';
      if (v === 1) return allowStairs ? '⚠ 台阶/坡道 (允许)' : '⚠ 台阶/道牙 (禁行)';
      return '✕ 建筑/绿化/障碍';
    }

    function snapToNearestWalkable(e, n) {
      const [gx0, gy0] = enuToGrid(e, n);
      if (isCellPassable(getTravCell(gx0, gy0))) {
        return { e, n, snapped: false, distM: 0, origVal: getTravCell(gx0, gy0) };
      }
      const origVal = getTravCell(gx0, gy0);
      let best = null, bestD2 = Infinity;
      for (let r = 1; r <= 35; r++) {
        for (let dy = -r; dy <= r; dy++) {
          for (let dx = -r; dx <= r; dx++) {
            if (Math.abs(dx) !== r && Math.abs(dy) !== r) continue;
            const nx = gx0 + dx, ny = gy0 + dy;
            if (isCellPassable(getTravCell(nx, ny))) {
              const d2 = dx * dx + dy * dy;
              if (d2 < bestD2) { bestD2 = d2; best = [nx, ny]; }
            }
          }
        }
        if (best) break;
      }
      if (!best) return { e, n, snapped: false, distM: 0, origVal };
      const [se, sn] = gridToEnu(best[0], best[1]);
      return { e: se, n: sn, snapped: true, distM: Math.hypot(se - e, sn - n), origVal };
    }

    function isLinePassable(x1, y1, x2, y2) {
      const dist = Math.hypot(x2 - x1, y2 - y1);
      const steps = Math.max(2, Math.ceil(dist / 0.45));
      for (let i = 1; i < steps; i++) {
        const t = i / steps;
        const [gx, gy] = enuToGrid(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t);
        if (!isCellPassable(getTravCell(gx, gy))) return false;
      }
      return true;
    }

    function planTraversabilityAStar(x1, y1, x2, y2, zVal = 0) {
      if (!isCellPassable(getTravCell(...enuToGrid(x1,y1))) || !isCellPassable(getTravCell(...enuToGrid(x2,y2)))) return [];
      if (isLinePassable(x1, y1, x2, y2)) {
        return [{ x: x1, y: y1, z: zVal, node: 'start' }, { x: x2, y: y2, z: zVal, node: 'goal' }];
      }
      const W = travMeta.width, H = travMeta.height;
      const sSnap = snapToNearestWalkable(x1, y1);
      const gSnap = snapToNearestWalkable(x2, y2);
      const [sx, sy] = enuToGrid(sSnap.e, sSnap.n);
      const [ex, ey] = enuToGrid(gSnap.e, gSnap.n);
      if (sx < 0 || sx >= W || sy < 0 || sy >= H || ex < 0 || ex >= W || ey < 0 || ey >= H) return [];

      const startId = sy * W + sx;
      const endId = ey * W + ex;
      const gScore = new Float32Array(W * H).fill(Infinity);
      const cameFrom = new Int32Array(W * H).fill(-1);
      const closed = new Uint8Array(W * H);

      const heapN = [startId], heapF = [Math.hypot(ex - sx, ey - sy)];
      gScore[startId] = 0;

      const push = (id, f) => {
        heapN.push(id); heapF.push(f);
        let i = heapN.length - 1;
        while (i > 0) {
          const p = (i - 1) >> 1;
          if (heapF[p] <= heapF[i]) break;
          [heapN[p], heapN[i]] = [heapN[i], heapN[p]];
          [heapF[p], heapF[i]] = [heapF[i], heapF[p]];
          i = p;
        }
      };
      const pop = () => {
        const top = heapN[0];
        const ln = heapN.pop(), lf = heapF.pop();
        if (heapN.length > 0) {
          heapN[0] = ln; heapF[0] = lf;
          let i = 0;
          while (true) {
            let l = 2 * i + 1, r = 2 * i + 2, s = i;
            if (l < heapN.length && heapF[l] < heapF[s]) s = l;
            if (r < heapN.length && heapF[r] < heapF[s]) s = r;
            if (s === i) break;
            [heapN[i], heapN[s]] = [heapN[s], heapN[i]];
            [heapF[i], heapF[s]] = [heapF[s], heapF[i]];
            i = s;
          }
        }
        return top;
      };

      const dirs = [[1,0,1],[-1,0,1],[0,1,1],[0,-1,1],[1,1,1.414],[1,-1,1.414],[-1,1,1.414],[-1,-1,1.414]];
      let found = false;
      while (heapN.length > 0) {
        const cur = pop();
        if (cur === endId) { found = true; break; }
        if (closed[cur]) continue;
        closed[cur] = 1;
        const cx = cur % W, cy = (cur / W) | 0;
        const cg = gScore[cur];
        for (const [dx, dy, baseCost] of dirs) {
          const nx = cx + dx, ny = cy + dy;
          if (nx < 0 || nx >= W || ny < 0 || ny >= H) continue;
          const nid = ny * W + nx;
          if (closed[nid]) continue;
          const tv = travGrid[nid];
          if (!isCellPassable(tv)) continue;
          // Penalize stairs/curbs slightly & prefer center of walkways over 1-cell wall hugs
          let mult = tv === 1 ? 2.6 : 1.0;
          if (dx !== 0 && dy !== 0) {
            // Prevent diagonal corner cutting through blocked cells
            if (!isCellPassable(travGrid[cy * W + nx]) || !isCellPassable(travGrid[ny * W + cx])) continue;
          }
          const tg = cg + baseCost * mult;
          if (tg < gScore[nid]) {
            gScore[nid] = tg;
            cameFrom[nid] = cur;
            push(nid, tg + Math.hypot(ex - nx, ey - ny));
          }
        }
      }
      if (!found) return [];

      const raw = [];
      let cur = endId;
      while (cur !== -1) {
        const [e, n] = gridToEnu(cur % W, (cur / W) | 0);
        raw.push({ x: e, y: n, z: zVal, node: 'walkable' });
        cur = cameFrom[cur];
      }
      raw.reverse();
      raw[0] = { x: sSnap.e, y: sSnap.n, z: zVal, node: 'start' };
      raw[raw.length - 1] = { x: gSnap.e, y: gSnap.n, z: zVal, node: 'goal' };

      // Line-of-sight string-pulling strictly verified against traversability grid!
      const smooth = [raw[0]];
      let anchor = 0;
      while (anchor < raw.length - 1) {
        let farthest = anchor + 1;
        for (let j = raw.length - 1; j > anchor + 1; j--) {
          if (isLinePassable(raw[anchor].x, raw[anchor].y, raw[j].x, raw[j].y)) {
            farthest = j;
            break;
          }
        }
        smooth.push(raw[farthest]);
        anchor = farthest;
      }
      return smooth;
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
          if (!allowStairs && edge.mode === 'stair') continue;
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

    function nearestWaypoint(x, y, maxZ = 5, minZ = -Infinity) {
      let best = null, bestD = Infinity;
      for (const [name, [e, n, u]] of Object.entries(waypoints)) {
        if (u < minZ || u > maxZ) continue;
        const d = Math.hypot(e - x, n - y);
        if (d < bestD) { bestD = d; best = name; }
      }
      return best;
    }

    function planAnyPointToAnyPoint(pStart, pGoal) {
      const bothOutdoor = pStart.z <= 2 && pGoal.z <= 2;
      if (!bothOutdoor) {
        const sNode = pStart.node || nearestWaypoint(pStart.x, pStart.y, 2);
        const gNode = pGoal.node || nearestWaypoint(pGoal.x, pGoal.y, 2);
        // Allow stairs/elevator automatically if crossing 3F <-> 1F
        const prevStair = allowStairs;
        allowStairs = true;
        const coreNodes = computeGraphShortestPath(sNode, gNode);
        allowStairs = prevStair;
        if (coreNodes.length >= 2) {
          const core = coreNodes.map(n => { const [x, y, z] = waypoints[n]; return { x, y, z, node: n }; });
          const pts = [];
          if (!pStart.node) {
            const lead = planTraversabilityAStar(pStart.x, pStart.y, core[0].x, core[0].y, pStart.z);
            if (lead.length < 2) return [];
            pts.push(...lead.slice(0, -1));
          }
          pts.push(...core);
          if (!pGoal.node) {
            const tail = planTraversabilityAStar(core[core.length - 1].x, core[core.length - 1].y, pGoal.x, pGoal.y, pGoal.z);
            if (tail.length < 2) return [];
            pts.push(...tail.slice(1));
          }
          pts[0].node = pStart.label;
          pts[pts.length - 1].node = pGoal.label;
          return pts;
        }
        return [];
      }

      const travPts = planTraversabilityAStar(pStart.x, pStart.y, pGoal.x, pGoal.y, 0);
      if (travPts.length >= 2) {
        travPts[0].node = pStart.label;
        travPts[travPts.length - 1].node = pGoal.label;
        return travPts;
      }
      return [];
    }

    function setActivePointPath(points, modeTag = '3D 可通行规划') {
      if (!points || points.length < 2) return;
      activePathPoints = points;
      startPoint = { x: points[0].x, y: points[0].y, z: points[0].z, label: points[0].node || 'Start', node: waypoints[points[0].node] ? points[0].node : null };
      const last = points[points.length - 1];
      goalPoint = { x: last.x, y: last.y, z: last.z, label: last.node || 'Goal', node: waypoints[last.node] ? last.node : null };

      let acc = 0;
      for (let i = 1; i < points.length; i++) {
        acc += Math.hypot(points[i].x - points[i - 1].x, points[i].y - points[i - 1].y, points[i].z - points[i - 1].z);
      }
      totalMeters = acc;
      document.getElementById('routeDistTag').textContent = `${totalMeters.toFixed(1)} m (${modeTag})`;

      renderRouteOnMaps();
      if(renderer)renderRouteOnThree();
      routeChanged();
    }

    /* =====================================================================
       4. Left Pane — Amap GCJ-02 (Leaflet Zero-Key + Official JS API v2.0)
    ===================================================================== */
    function getTravGcjBounds() {
      const [swLng, swLat] = enuToGcj(travMeta.min_e, travMeta.min_n);
      const [neLng, neLat] = enuToGcj(travMeta.max_e, travMeta.max_n);
      return { swLng, swLat, neLng, neLat };
    }

    function initLeafletAmap() {
      const [cLng, cLat] = enuToGcj(-4, 51);
      leafletMap = L.map('leafletHost', {
        center: [cLat, cLng],
        zoom: 19,
        maxZoom: 23,zoomSnap:.25,
        minZoom: 17,
        zoomControl: false
      });

      const satTile = L.tileLayer('https://webst0{s}.is.autonavi.com/appmaptile?style=6&x={x}&y={y}&z={z}', {
        subdomains: ['1', '2', '3', '4'], maxNativeZoom: 18, maxZoom: 23, attribution: '© 高德地图 Amap (GCJ-02)'
      });
      const roadTile = L.tileLayer('https://webst0{s}.is.autonavi.com/appmaptile?style=8&x={x}&y={y}&z={z}', {
        subdomains: ['1', '2', '3', '4'], maxNativeZoom: 18, maxZoom: 20
      });
      leafletLayers.satellite = L.layerGroup([satTile,roadTile]);
      const ortho = manifest.frame.ortho;
      const [e,n]=ortho.center_m,d=ortho.width_m/2;
      leafletLayers.plan = L.imageOverlay('blender_tsinghua_harbor/render_ortho_amap.png',
        [enuToGcj(e-d,n-d).reverse(),enuToGcj(e+d,n+d).reverse()],{zIndex:0,pane:'tilePane'}).addTo(leafletMap);
      L.control.zoom({position:'topleft'}).addTo(leafletMap);
      L.control.scale({imperial:false,position:'bottomleft'}).addTo(leafletMap);
      let warned=false;
      satTile.on('tileerror',()=>{if(!warned&&leafletMap.hasLayer(satTile)){warned=true;changeLayer(false);hint('高德瓦片不可用，已切回本地正射图。')}});
      // Exact 1:1 3D-Raycast Traversability Overlay on Amap!
      const b = getTravGcjBounds();
      leafletOverlays.travOverlay = L.imageOverlay(
        'blender_tsinghua_harbor/traversability_overlay.png',
        [[b.swLat, b.swLng], [b.neLat, b.neLng]],
        { opacity: 0.32, interactive: false }
      );

      // Subtle 124 calibrated waypoints
      leafletOverlays.nodes = L.layerGroup().addTo(leafletMap);
      for (const [name, [e, n, u]] of Object.entries(waypoints)) {
        const [lng, lat] = enuToGcj(e, n);
        const is3F = u > 5;
        const m = L.circleMarker([lat, lng], {
          radius: 3.5, color: '#FFFFFF', weight: 1,
          fillColor: is3F ? '#8B5CF6' : '#0E7490', fillOpacity: 0.85
        }).bindTooltip(`${name} (${is3F ? '3F 室内' : '1F'} · z=${u.toFixed(1)}m)`).addTo(leafletOverlays.nodes);
        m.on('click', (ev) => { L.DomEvent.stopPropagation(ev); handleWaypointPick(name); });
      }

      leafletMap.on('click', (ev) => {
        const [e, n] = gcjToEnu(ev.latlng.lng, ev.latlng.lat);
        handleAnyPointPick(e,n,0,'地图');
      });

      leafletOverlays.path = L.polyline([], { color: '#06B6D4', weight: 4.5, opacity: 0.96 }).addTo(leafletMap);
      leafletOverlays.trail = L.polyline([], { color: '#C2410C', weight: 3.2, opacity: 0.9 }).addTo(leafletMap);
      leafletOverlays.startPin = L.circleMarker([cLat, cLng], { radius: 8, color: '#FFFFFF', weight: 2.4, fillColor: '#16A34A', fillOpacity: 1, interactive:false });
      leafletOverlays.goalPin = L.circleMarker([cLat, cLng], { radius: 8.5, color: '#FFFFFF', weight: 2.4, fillColor: '#E11D48', fillOpacity: 1, interactive:false });
      leafletOverlays.go2Real=L.marker([cLat,cLng],{interactive:false,zIndexOffset:999,icon:L.divIcon({
        className:'arrow-marker',iconSize:[36,36],iconAnchor:[18,18],
        html:'<svg id="arrow" viewBox="0 0 36 36"><circle cx="18" cy="18" r="17" fill="#fe6735" opacity=".27"/><path d="M18 2 30 30 18 25 6 30Z" stroke="#fff" stroke-width="2" fill="#dd5119"/></svg>'})});
    }

    function renderRouteOnMaps() {
      const gcjCoords = activePathPoints.map(p => enuToGcj(p.x, p.y));
      const latlngs = gcjCoords.map(([lng, lat]) => [lat, lng]);
      leafletOverlays.path.setLatLngs(latlngs);
      for(const [pin,point] of [[leafletOverlays.startPin,startPoint],[leafletOverlays.goalPin,goalPoint]]){
        if(point)pin.setLatLng(latLng(point)).addTo(leafletMap).bringToFront();
        else pin.remove();
      }
    }
    async function initThreeHighResTwin() {
      const host = document.getElementById('threeHost');
      scene = new THREE.Scene();
      scene.background = new THREE.Color(0xC8DDF2);
      scene.fog = new THREE.Fog(0xD8E6F4, 280, 780);

      camera = new THREE.PerspectiveCamera(45, host.clientWidth / host.clientHeight, 0.05, 1500);
      camera.position.set(125, 118, -142);

      renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
      renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.6));
      renderer.setSize(host.clientWidth, host.clientHeight);
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 1.05;
      renderer.shadowMap.enabled = false;
      renderer.localClippingEnabled = true;
      section = campusSection(manifest, camera, campusPickMeshes);
      scene.add(section.light, navigationVisuals);
      renderer.shadowMap.type = THREE.PCFSoftShadowMap;
      host.appendChild(renderer.domElement);

      // Subtle PMREM environment for crisp glass & metal reflections
      const pmrem = new THREE.PMREMGenerator(renderer);
      scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
      scene.environmentIntensity = 0.55;

      controls = new OrbitControls(camera, renderer.domElement);
      controls.enableDamping = true;
      controls.maxPolarAngle = Math.PI * 0.492;
      controls.target.set(-6, 4, -52);

      // Shenzhen daylight rig
      const hemi = new THREE.HemisphereLight(0xEAF4FF, 0x8C9684, 0.85);
      scene.add(hemi);
      const sun = new THREE.DirectionalLight(0xFFF9EC, 2.2);
      sun.position.set(150, 220, 110);
      sun.castShadow = true;
      sun.shadow.mapSize.set(2048, 2048);
      sun.shadow.bias = -0.0004;
      sun.shadow.camera.left = -210;
      sun.shadow.camera.right = 210;
      sun.shadow.camera.top = 210;
      sun.shadow.camera.bottom = -210;
      scene.add(sun);

      // 3D Traversability Heatmap Overlay synced 1:1 on the campus ground (toggleable)
      const texLoader = new THREE.TextureLoader();
      const travTex = texLoader.load('blender_tsinghua_harbor/traversability_overlay.png');
      travTex.colorSpace = THREE.SRGBColorSpace;
      travTex.magFilter = THREE.NearestFilter;
      const wM = travMeta.max_e - travMeta.min_e;
      const hM = travMeta.max_n - travMeta.min_n;
      const cE = (travMeta.min_e + travMeta.max_e) / 2;
      const cN = (travMeta.min_n + travMeta.max_n) / 2;
      threeTravOverlay = new THREE.Mesh(
        new THREE.PlaneGeometry(wM, hM),
        new THREE.MeshBasicMaterial({
          map: travTex, transparent: true, opacity: 0.30, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2
        })
      );
      threeTravOverlay.rotation.x = -Math.PI / 2;
      threeTravOverlay.position.set(cE, 0.22, -cN);
      threeTravOverlay.visible = showTravOverlay;
      navigationVisuals.add(threeTravOverlay);

      // One world-space asset for the building, modified suite, hall and detailed room.
      const draco=new DRACOLoader();
      draco.setDecoderPath('./vendor/jsm/libs/draco/gltf/');
      const loader=new GLTFLoader().setDRACOLoader(draco);
      write('glbLoaderText','加载园区与三层实验室…');
      try{
        const gltf=await loader.parseAsync(campusBytes,asset.slice(0,asset.lastIndexOf('/')+1));
        campusGlbGroup=gltf.scene;
        section.register(campusGlbGroup);
        scene.add(campusGlbGroup);
        host.dataset.loaded='true';
        host.dataset.asset=asset;host.dataset.revision=operator?'V2':REVISION;
        $('glbLoaderBadge').classList.add('hidden');
      }finally{draco.dispose();campusBytes=null}

      // Subtle 124 Waypoint Spheres (clickable)
      const nodeGeo = new THREE.SphereGeometry(0.15, 10, 10);
      const mat1F = new THREE.MeshStandardMaterial({ color: 0x06B6D4, emissive: 0x0E7490, emissiveIntensity: 0.35 });
      const mat3F = new THREE.MeshStandardMaterial({ color: 0x8B5CF6, emissive: 0x6D28D9, emissiveIntensity: 0.4 });
      for (const [name, [e, n, u]] of Object.entries(waypoints)) {
        const sp = new THREE.Mesh(nodeGeo, u > 5 ? mat3F : mat1F);
        sp.position.set(e, u + 0.55, -n);
        sp.userData.waypointName = name;
        navigationVisuals.add(sp);
        threeNodeMeshes.push(sp);
      }

      // Dynamic Go2 Robot + Start/Goal Beacons
      threeGo2Real=go2();
      const heading=new THREE.Mesh(new THREE.RingGeometry(.45,.49,64),new THREE.MeshBasicMaterial({color:0xf45314,side:THREE.DoubleSide}));
      heading.rotation.x=-Math.PI/2;heading.position.y=.05;threeGo2Real.add(heading);
      const arrow=new THREE.Mesh(new THREE.ConeGeometry(.10,.26,12),heading.material);
      arrow.position.set(.61,.08,0);arrow.rotation.z=-Math.PI/2;threeGo2Real.add(arrow);
      navigationVisuals.add(threeGo2Real);threeGo2Real.visible=false;
      threeNodeMeshes.forEach(o=>o.visible=false);
      initTrace();

      // Click Picking directly on High-Res 3D Twin Meshes!
      let downPos = null;
      renderer.domElement.addEventListener('pointerdown', e => { downPos = { x: e.clientX, y: e.clientY }; });
      renderer.domElement.addEventListener('pointerup', e => {
        if (!downPos || Math.hypot(e.clientX - downPos.x, e.clientY - downPos.y) > 5) return;
        if(pickMode==="pan"&&!floorPlanner)return;
        if(cameraMode==='cloud')return hint('点云仅供对照，请切换到三楼平面或模型后选点。');
        const rect = renderer.domElement.getBoundingClientRect();
        pointerNDC.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
        pointerNDC.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
        raycaster.setFromCamera(pointerNDC, camera);

        if (!campusPickMeshes.length) return hint('请等三维模型加载完成后再选点。');
        const nodeHit = navigationVisuals.visible && raycaster.intersectObjects(threeNodeMeshes).find(section.visibleHit);
        const hit = raycaster.intersectObjects(campusPickMeshes, false).find(section.pickable);
        if(floorPlanner)return floorPlanner.click(hit);
        // A node on the floor below must not steal a click on an exposed slab.
        if (nodeHit && (!hit || nodeHit.distance < hit.distance)) {
          return handleWaypointPick(nodeHit.object.userData.waypointName);
        }
        if (!hit) return hint('此处未命中模型，请重新选点。');
        const pt = hit.point;
        if (cameraMode==='labv2'&&pt.y>8.7&&pt.y<12)return pickUpperFloor(pt.x,-pt.z);
        if (Math.abs(pt.y - 8.82) < 0.08 &&
            ['marble', 'mortar', 'portal'].includes(hit.object.material.name)) {
          return pickUpperFloor(pt.x, -pt.z);
        }
        handleAnyPointPick(pt.x, -pt.z, pt.y > 2 ? pt.y : 0, '高精 3D 孪生');
      });

      window.addEventListener('resize', onResize);
    }

    function onResize() {
      const host = document.getElementById('threeHost');
      if (renderer && camera && host) {
        camera.aspect = host.clientWidth / host.clientHeight;
        camera.updateProjectionMatrix();
        renderer.setSize(host.clientWidth, host.clientHeight);
      }
      if(cameraMode==='labv2')frameLab();
      if (leafletMap){
        leafletMap.invalidateSize();
        if(inside&&!scan&&pickMode==='pan'&&cameraMode==='labv2')focusFloor();
      }
      scan?.fit();
    }

    window.applyPreset = function(key) {
      if(key==='lab'){
        setActivePointPath(['lab','desks','vestibule','suite door'].map(node=>{
          const [x,y,z]=waypoints[node];return {x,y,z,node};
        }),'室内示意');
      } else if (key === 'planned') {
        const pts = manifest.navigation.planned_path.map(n => { const [x, y, z] = waypoints[n]; return { x, y, z, node: n }; });
        setActivePointPath(pts, '预设路线');
      } else if (key === 'indoor_outdoor') {
        const prev = allowStairs; allowStairs = true;
        const nodes = computeGraphShortestPath('lab', 'gate view');
        allowStairs = prev;
        setActivePointPath(nodes.map(n => { const [x, y, z] = waypoints[n]; return { x, y, z, node: n }; }), '3F → 1F');
      } else if (key === 'research_hall') {
        // This named comparison includes a stair edge. Never change the custom ground planner.
        const prev=allowStairs; allowStairs=true;
        const nodes=computeGraphShortestPath('glass doors','oval hall view');
        allowStairs=prev;
        setActivePointPath(nodes.map(n => { const [x, y, z] = waypoints[n]; return { x, y, z, node: n }; }), '含台阶');
      } else if (key === 'walkthrough') {
        const wt = manifest.navigation.walkthrough || [];
        setActivePointPath(wt.map(w => { const [x, y, z] = waypoints[w.node]; return { x, y, z, node: w.node, video_s: w.video_s }; }), '实拍路线');
      }
    };


// TwinBridge Shadow console. No movement or relocalization publisher.
const $ = id => document.getElementById(id);
const deg = rad => rad * 180 / Math.PI;
const rad = angle => angle * Math.PI / 180;
const write = (id, value) => { if ($(id).textContent !== value) $(id).textContent = value; };
const mark = (button,on) => {
  button.classList.toggle('active',on);
  button.setAttribute('aria-pressed', String(on));
};
const hint = text => write('mapHint',text);
const latLng = p => enuToGcj(p.x,p.y).reverse();
let inside=false, locateStage=null, locatePin, liveOverride=null, replayOverride=null;
let trace, overhead, settings, anchor, first, source, lastFrame, samples=[], hzWindow=[];
let lastDraw=0, currentRoute=0;
const limit=18000, maxTrace=2400;

function initTrace(){
  const geom=new THREE.BufferGeometry();
  geom.setAttribute('position', new THREE.BufferAttribute(new Float32Array(maxTrace*6),3).setUsage(THREE.DynamicDrawUsage));
  geom.setDrawRange(0,0);
  const indices=[];
  for(let i=0;i<maxTrace-1;i++)indices.push(2*i,2*i+1,2*i+2,2*i+2,2*i+1,2*i+3);
  geom.setIndex(indices);
  trace=new THREE.Mesh(geom,new THREE.MeshBasicMaterial({color:0xed5319,side:THREE.DoubleSide,toneMapped:false,depthWrite:false}));
  trace.frustumCulled=false;
  trace.renderOrder=20;
  navigationVisuals.add(trace);
  const icon=document.createElement('canvas');icon.width=icon.height=96;
  const ctx=icon.getContext('2d');
  ctx.beginPath();ctx.moveTo(48,5);ctx.lineTo(81,84);ctx.lineTo(48,70);ctx.lineTo(15,84);ctx.closePath();
  ctx.fillStyle='#de551d';ctx.fill();ctx.lineJoin='round';ctx.lineWidth=6;ctx.strokeStyle='white';ctx.stroke();
  const tex=new THREE.CanvasTexture(icon);tex.colorSpace=THREE.SRGBColorSpace;
  overhead=new THREE.Sprite(new THREE.SpriteMaterial({map:tex,toneMapped:false,depthTest:false,depthWrite:false}));
  overhead.visible=false;overhead.renderOrder=100;
  navigationVisuals.add(overhead);
}
function renderRouteOnThree(){
  if(threePathLine){
    navigationVisuals.remove(threePathLine);
    threePathLine.geometry.dispose();
    threePathLine.material.dispose();
  }
  const line=new THREE.CurvePath();
  const v=p=>new THREE.Vector3(p.x,p.z+.035,-p.y);
  for(let i=1;i<activePathPoints.length;i++){
    const a=v(activePathPoints[i-1]),b=v(activePathPoints[i]);
    if(a.distanceTo(b)>1e-5)line.add(new THREE.LineCurve3(a,b));
  }
  if(!line.curves.length){threePathLine=null;return;}
  threePathLine=new THREE.Mesh(
    new THREE.TubeGeometry(line,Math.max(8,Math.ceil(totalMeters*3)),.045,6,false),
    new THREE.MeshBasicMaterial({color:0x08b3cb,toneMapped:false}));
  navigationVisuals.add(threePathLine);
}
const forward=new THREE.Vector3(), target=new THREE.Vector3(), offset=new THREE.Vector3();
const indoorViews=['indoor_lab','indoor_corridor','lift_hall'];
function roomCamera(key){
  return !operator&&indoorViews.includes(key)?manifest.cameras?.[key]:null;
}
function frameLab(){
  const [x,y]=floorFrame(waypoints).enu(...(operator?[89.05,18.85]:[88.65,22.15]));
  controls.target.set(x,9.50,-y);
  if(!operator)return camera.position.copy(controls.target).add(offset.set(1.7,21.65,13.85).multiplyScalar(Math.max(1,1.04/camera.aspect)));
  camera.position.copy(controls.target).add(offset.set(4.9,13.0,9.4).multiplyScalar(Math.max(1,1.15/camera.aspect)));
}
function setView(view){
  if(!renderer)return;
  const useRoom=view==='labv2',indoor=roomCamera(view);
  $('roomView').value=indoor?view:'';
  $('roomView').classList.toggle('active',!!indoor);
  controls.minDistance=0;controls.maxPolarAngle=Math.PI*.492;
  const cloud=view==='cloud'&&!!scan;
  if(campusGlbGroup)campusGlbGroup.visible=!cloud;
  if(scan)scan.group.visible=cloud;
  scene.background.set(cloud?0x102531:0xc8ddf2);
  $('cloudTag').hidden=!cloud;
  cameraMode=view;updatePoints();
  const p=realPose||anchor;
  if(!p)return;
  const fpv=view==='fpv';
  controls.enabled=!fpv;
  $('cutaway').disabled=fpv||cloud;
  $('cutaway').hidden=fpv||cloud;
  $('fpvTag').hidden=!fpv;
  // Blender horizontal sensor fit. Keep the original horizontal field in a wide pane.
  camera.fov=indoor?THREE.MathUtils.radToDeg(2*Math.atan(18/(indoor.lens_mm*Math.max(1,camera.aspect)))):fpv?62:45;
  camera.near=fpv ? .08 : .05;
  camera.updateProjectionMatrix();
  controls.target.set(p.x,p.z+.25,-p.y);
  if(indoor){
    const [x,y,z]=indoor.eye,[a,b,c]=indoor.target;
    controls.target.set(a,c,-b);
    camera.position.set(x,z,-y);
    $('cutaway').value='auto';
  }
  if(useRoom){
    $('cutaway').value='auto';
    frameLab();
  }
  if(view==='close')camera.position.copy(controls.target).add(offset.set(-1.68,1.14,2.06));
  if(view==='follow')camera.position.copy(controls.target).add(offset.set(-3.5*Math.cos(p.yaw),2.3,3.5*Math.sin(p.yaw)));
  if(view==='top')camera.position.copy(controls.target).add(offset.set(0,p.z>5?12:32,.001));
  if(cloud){
    controls.target.add(offset.set(1,.25,1.4));
    camera.position.copy(controls.target).add(offset.set(-4,8,8));
  }
  if(view==='building'){
    // Show the entire facade even when entered from a manually forced section.
    $('cutaway').value='auto';
    controls.target.set(55,17,-46);
    camera.position.copy(controls.target).add(offset.set(-86,51,56));
  }
  if(view==='orbit'){
    controls.target.set(-12,1,-53);
    camera.position.set(89,128,54);
  }
  if(!fpv)controls.update();
  document.querySelectorAll('[data-view]').forEach(b=>mark(b,b.dataset.view===view));
}
function animate(ts){
  requestAnimationFrame(animate);
  if(ts-lastDraw<32||document.hidden)return;
  const dt=Math.min(.12,(ts-lastDraw)/1000);
  lastDraw=ts;
  const simulated=floorPlanner?.pose();
  const p=simulated&&['follow','fpv','close'].includes(cameraMode)?simulated:realPose||anchor;
  const fpv=cameraMode==='fpv';
  forward.set(Math.cos(p.yaw),0,-Math.sin(p.yaw));
  target.set(p.x,p.z+.25,-p.y);
  if(fpv){
    camera.position.set(p.x,p.z+.55,-p.y).addScaledVector(forward,.45);
    controls.target.copy(camera.position).addScaledVector(forward,8);
    camera.lookAt(controls.target);
  }else{
    if(cameraMode==='follow'){
      offset.copy(target).addScaledVector(forward,-3.5);offset.y+=2.3;
      camera.position.lerp(offset,1-Math.exp(-6*dt));
      controls.target.copy(target);
    }else if(cameraMode==='close'){
      camera.position.add(offset.copy(target).sub(controls.target));
      controls.target.copy(target);
    }
    controls.update();
  }
  navigationVisuals.visible=!fpv;
  const sectionMode=$('cutaway').value;
  const hideSection=cameraMode==='cloud'||(roomCamera(cameraMode)&&sectionMode==='auto');
  const active=section.update(p,cameraMode,hideSection?'off':sectionMode,threePathLine,trace,dt);
  const picking=pickMode==='start'||pickMode==='goal';
  for(const m of threeNodeMeshes){
    const sameSlab=!active||Math.abs(m.position.y-.55-p.z)<1.6;
    m.visible=picking && !fpv && cameraMode!=='cloud' && sameSlab;
  }
  const dist=realPose?camera.position.distanceTo(threeGo2Real.position):0;
  overhead.visible=dist>12&&!roomCamera(cameraMode)&&!['cloud','labv2'].includes(cameraMode);
  if(overhead.visible){
    overhead.position.copy(threeGo2Real.position);
    overhead.scale.setScalar(dist*26/Math.max(200,$('threeHost').clientHeight));
    const right=offset.set(1,0,0).applyQuaternion(camera.quaternion);
    const up=target.set(0,1,0).applyQuaternion(camera.quaternion);
    forward.set(Math.cos(realPose.yaw),0,-Math.sin(realPose.yaw));
    overhead.material.rotation=Math.atan2(-forward.dot(right),forward.dot(up));
  }
  const host=$('threeHost');
  if(host.dataset.cut!==String(active)){
    host.dataset.cut=String(active);
    $('cutaway').classList.toggle('cut-active',active);
    $('cutaway').options[0].textContent=active?'自动 · 已剖切':'自动 · 全景';
  }
  renderer.render(scene,camera);
}
function roomCenter(){
  const [x,y]=floorFrame(waypoints).enu(...(operator?[89.55,19.05]:[89,22.65]));
  return {x,y};
}
let scan=null,scanRequest=0;
let initialView=new URLSearchParams(location.search).get('view');
function leaveScan(){
  scanRequest++;
  if(!scan)return;
  if(cameraMode==='cloud')setView('close');
  scan.dispose();scan=null;
  $('scanLegend').hidden=true;
  $('leafletHost').classList.remove('scan-map');
  mark($('scan'),false);
}
async function showScan(){
  if(!realPose||source!=='live')return hint('请先接入本轮真机位姿。');
  const request=++scanRequest;
  hint('正在读取本机雷达快照…');
  try{
    const response=await fetch('./survey-latest.json',{cache:'no-store'});
    if(!response.ok)throw Error('未找到快照。请在本机运行「采集雷达快照」。');
    const data=await response.json();
    if(request!==scanRequest)return;
    validateScan(data,realPose);
    pick('pan');
    showRoom(false);
    leafletLayers.room.remove();
    try{scan=createScan(data,realPose,leafletMap,latLng,scene)}
    catch(err){showRoom();hint(err.message);return}
    $('leafletHost').classList.add('scan-map');
    $('scanLegend').hidden=false;
    mark($('indoor'),false);mark($('scan'),true);
    write('mapTitle','MID360S');
    setView('cloud');
    hint(scan.date+' · '+scan.count.toLocaleString('en-US')+' 点 · 局部快照，锚点待标定');
  }catch(err){if(request===scanRequest)hint(err.message)}
}
function showRoom(focus=true){
  leaveScan();
  inside=true;
  leafletLayers.satellite.remove();leafletLayers.plan.remove();
  leafletOverlays.nodes.remove();leafletOverlays.travOverlay.remove();
  showTravOverlay=false;
  if(threeTravOverlay)threeTravOverlay.visible=false;
  mark($('grid'),false);$('grid').hidden=true;
  $('leafletHost').classList.add('inside');
  leafletLayers.room.addTo(leafletMap);
  leafletOverlays.path.bringToFront();leafletOverlays.trail.bringToFront();
  renderRouteOnMaps();
  mark($('indoor'),true);mark($('plan'),false);mark($('sat'),false);
  write('mapTitle','科研楼');
  if(focus)focusFloor();
  updatePoints();
  hint(operator?'三层平面 · V2 参考图':'GitHub 三层平面 · 浅绿为模型通行区 · '+(source==='replay'?'合成回放':fusion?'参考图投影':'参考位置'));
}
function focusFloor(){
    const size=leafletMap.getSize();
    if(!operator){
      const available=Math.max(1,Math.min((size.x-38)/18.5,(size.y-100)/19.5));
      const zoom=Math.max(20,Math.min(23,22+Math.floor(4*Math.log2(available/29))/4));
      leafletMap.setView(latLng(roomCenter()),zoom,{animate:false});
      return;
    }
    const center=roomCenter(),[e,n]=floorFrame(waypoints).enu(88.35,18.72);
    const available=Math.max(1,Math.min((size.x-50)/14.5,(size.y-118)/10.5));
    const zoom=Math.max(21.75,Math.min(23,22+Math.floor(4*Math.log2(available/29))/4));
    leafletMap.setView(latLng(size.x<480?{x:e,y:n}:center),size.x<480?Math.min(22,zoom):zoom,{animate:false});
}
function changeLayer(satellite){
  leaveScan();
  if(inside){
    inside=false;updatePoints();
    leafletLayers.room.remove();leafletLayers.plan.addTo(leafletMap);
    leafletOverlays.nodes.addTo(leafletMap);
    $('leafletHost').classList.remove('inside');$('grid').hidden=false;
    leafletMap.setView(latLng(realPose||anchor),19,{animate:false});
    hint('园区视图为楼顶正射投影。查看室内位置请选「3F 平面」。');
  }
  write('mapTitle','园区地图');mark($('indoor'),false);
  const tiles=leafletLayers.satellite;
  if(satellite)tiles.addTo(leafletMap);
  else tiles.remove();
  mark($('plan'),!satellite);
  mark($('sat'),satellite);
}
function gap(p){return nearestRoute(p,floorPlanner?.route()||activePathPoints)?.dist??null}
function routeChanged(){
  const hasRoute=activePathPoints.length>1;
  if(hasRoute)currentRoute++;
  $('saveRoute').disabled=$('route').disabled=!hasRoute;
  $('clearRoute').disabled=!(startPoint||goalPoint);
  $('routeLegend').hidden=!hasRoute;
  write('gap',realPose?gap(realPose)?.toFixed(2)??'—':'—');
}
function clearRoute(){
  scanRequest++;
  pick('pan');
  startPoint=goalPoint=null;
  activePathPoints=[];
  totalMeters=0;
  $('preset').value='none';
  write('routeDistTag','未规划');
  renderRouteOnMaps();
  if(renderer)renderRouteOnThree();
  routeChanged();
  hint('未规划路线。点选起终点或选择一条预设路线。');
}
function pickUpperFloor(x,y){
  const node=nearestWaypoint(x,y,9,8.8);
  if(!node)return hint('三楼航点不可用。');
  const [e,n]=waypoints[node];
  if(Math.hypot(e-x,n-y)>3)return hint('请靠近三楼过道、室门或走廊航点选取。');
  return handleWaypointPick(node);
}
function pick(mode){
  if(mode!=='pan'){
    scanRequest++;
    if(scan)showRoom();
  }
  locateStage=null;locatePin?.remove();locatePin=null;
  pickMode=mode;
  mark($('pickStart'),mode==='start');mark($('pickGoal'),mode==='goal');
  $('leafletHost').style.cursor=mode==='pan'?'':'crosshair';
  $('threeHost').style.cursor=['goal','start'].includes(mode)?'crosshair':'';
  hint(mode==='pan'?'选择起点或终点后，点击地图或模型重新规划。':
    '点击地图或模型选择'+(mode==='start'?'起点':'终点')+'，按 Esc 取消。');
}
function handleWaypointPick(node){
  const [x,y,z]=waypoints[node];
  handleAnyPointPick(x,y,z,'航点',node);
}
function handleAnyPointPick(x,y,z,label,node=null){
  if(pickMode==='pan')return;
  if(pickMode==='pose'){
    if(label!=='地图')return hint('请在左侧三楼平面上点选。按 Esc 取消。');
    if(!locateStage){
      const [u,v]=floorFrame(waypoints).local(x,y);
      if(u<81.4||u>97.6||v<2||v>36||(u<95&&(v<14||v>32)))return hint('请点在实验室或走廊范围内。');
      locateStage={x,y,z:u<95?waypoints.lab[2]:waypoints['suite door'][2]};
      locatePin=L.circleMarker(latLng(locateStage),{radius:6,weight:2,color:'#fff',fillColor:'#0b7280',fillOpacity:1,interactive:false}).addTo(leafletMap);
      return hint('再点狗头前方的一个点以指定方向，按 Esc 取消。');
    }
    const dx=x-locateStage.x,dy=y-locateStage.y;
    if(Math.hypot(dx,dy)<.3)return hint('两点太近，请沿狗头方向点到 0.3 米以外。');
    const picked={...locateStage,yaw:Math.atan2(dy,dx)};
    pick('pan');showAnchor(picked);return;
  }
  if(inside&&label==='地图'&&!node)return pickUpperFloor(x,y);
  if(z>2&&!node)return hint('楼内请从地图选择紫色的 3F 航点。');
  if(!node&&!isCellPassable(getTravCell(...enuToGrid(x,y)))){
    return hint('此处为模型障碍或越界。请开启通行栅格，重新选点。');
  }
  const pt={x,y,z,label:node||label,node};
  const a=pickMode==='start'?pt:startPoint,b=pickMode==='goal'?pt:goalPoint;
  if(!a||!b){
    startPoint=a;goalPoint=b;
    $('preset').value='custom';
    renderRouteOnMaps();
    routeChanged();
    write('routeDistTag',a?'待选终点':'待选起点');
    pick(a?'goal':'start');
    return hint((a?'起点':'终点')+'已选 · '+pt.label+'，再点选'+(a?'终点':'起点')+'。');
  }
  if(Math.hypot(a.x-b.x,a.y-b.y,a.z-b.z)<.05)return hint('起终点过近，请重新选择。');
  const path=planAnyPointToAnyPoint(a,b);
  if(path.length<2)return hint('未找到连通路径，请重新选点。');
  setActivePointPath(path,'自选路线');
  $('preset').value='custom';
  pick('pan');
  hint('路线已更新，锚点保持不变。');
}
function download(name,text,type){
  const url=URL.createObjectURL(new Blob([text],{type}));
  const link=document.createElement('a');
  link.href=url;link.download='TwinBridge-'+name;
  link.click();
  setTimeout(()=>URL.revokeObjectURL(url),5000);
}
function routeControls(){
  leafletLayers.room=operator?drawFloor(L,waypoints,enuToGcj):drawOfficialFloor(L,new FloorGrid(floorSpec,floorSpec.glb),enuToGcj);
  leafletMap.on('zoomend',()=>$('leafletHost').classList.toggle('distant',leafletMap.getZoom()<(operator?21.7:21.0)));
  $('scan').onclick=showScan;
  $('indoor').onclick=()=>{pick('pan');showRoom()};
  $('clearRoute').onclick=clearRoute;
  $('preset').onchange=()=>{
    if($('preset').value==='none')return clearRoute();
    pick('pan');
    scanRequest++;
    const old=currentRoute;
    applyPreset($('preset').value);
    if(old===currentRoute){$('preset').value='custom';return hint('预设路线不可用，已保留原路线。')}
    if($('preset').value==='lab'){
      showRoom();leafletMap.fitBounds(leafletOverlays.path.getBounds(),{padding:[55,80],maxZoom:22,animate:false});
      hint('原航点仅供对照，未按新家具复核。');return;
    }
    if(inside)changeLayer(false);
    leafletMap.fitBounds(leafletOverlays.path.getBounds(),{padding:[60,80],maxZoom:21,animate:false});
    hint('已显示预设路线，锚点保持不变。');
  };
  $('pickStart').onclick=()=>pick(pickMode==='start'?'pan':'start');
  $('pickGoal').onclick=()=>pick(pickMode==='goal'?'pan':'goal');
  window.addEventListener('keydown',e=>{if(e.key==='Escape'&&pickMode!=='pan')pick('pan')});
  $('saveRoute').onclick=()=>download('route-'+currentRoute+'.json',JSON.stringify({
    frame:'campus_ENU_m',shadow:true,route_revision:currentRoute,preset:$('preset').value,
    length_m:totalMeters,points:activePathPoints
  },null,2),'application/json');
  $('plan').onclick=()=>{pick('pan');changeLayer(false)};
  $('sat').onclick=()=>{pick('pan');changeLayer(true)};
  $('grid').onclick=()=>{
    showTravOverlay=!showTravOverlay;
    if(showTravOverlay)leafletOverlays.travOverlay.addTo(leafletMap);
    else leafletOverlays.travOverlay.remove();
    if(threeTravOverlay)threeTravOverlay.visible=showTravOverlay;
    mark($('grid'),showTravOverlay);
    hint(showTravOverlay?'1 m 模型栅格仅用于路线对照，请勿据此判断现场路况。':'已隐藏通行栅格。');
  };
  $('locate').onclick=()=>{
    leafletMap.setView(latLng(realPose||anchor),23);
    setView(scan?'cloud':'close');
    if(!realPose)hint('等待位姿，当前仅显示模型。');
  };
  $('roomView').hidden=!renderer||!indoorViews.every(roomCamera);
  $('roomView').onchange=e=>setView(e.target.value);
  document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>setView(b.dataset.view));
}
let lastViewTime=null;
function clearFront(){
  lastViewTime=null;
  $('monitorWarning').hidden=true;
  $('front').hidden=true;
  $('frontImage').hidden=true;
  $('frontImage').removeAttribute('src');
}
function showFront(p){
  const v=p.vision||{},fresh=p.camera==='fresh';
  const states={starting:'正在连接',stale:'画面超时',unavailable:'取图失败',duplicate:'重复帧',
    low_texture:'特征不足',unsynced:'时间未对齐',syncing:'正在同步',moving:'移动中 · 等待停稳',
    searching:'未匹配',created:'已建立参考',ambiguous:'多个候选 · 暂不校正',rejected:'观测不符 · 暂不校正',
    matched:'视角匹配',confirming:'正在核对 '+(v.hits||0)+'/3',revisited:'已回到参考视角',
    adjusted:'已修正 '+Math.round(100*(v.applied_m||0))+' cm'};
  const label=states[v.state]||'等待画面';
  $('front').hidden=false;
  $('front').classList.toggle('active',fresh);
  const img=$('frontImage');
  if(!fresh){
    lastViewTime=null;img.hidden=true;img.removeAttribute('src');
  }else if(lastViewTime!==v.stamp){
    lastViewTime=v.stamp;
    img.onload=()=>{if(lastViewTime===v.stamp)img.hidden=false};
    img.onerror=()=>{img.hidden=true};
    img.src='/api/front.jpg?t='+encodeURIComponent(v.stamp);
  }
  const fitted=p.anchor_type==='fusion';
  write('viewStatus',fitted?'前视参考 · '+(v.state==='adjusted'?'已匹配':label):(v.key?v.key+' · ':'')+label);
  write('viewStats',v.inliers?v.inliers+' 内点 · '+v.keyframes+' 个参考位':
    v.features?v.features+' 特征 · '+v.keyframes+' 个参考位':'仅里程计更新');
  const paired=['matched','confirming','adjusted','revisited'].includes(v.state);
  write('sourceTag',fitted?(operator?'雷达配准 + 里程计':'参考图投影 + 里程计'):paired?'FAST-LIO + 前视匹配':'FAST-LIO · 只读');
  const shift=100*Math.hypot(v.east_shift_m||0,v.north_shift_m||0);
  const detail=Number.isFinite(v.sync_ms)?'，最近里程计与取图时间差 '+v.sync_ms+' ms':'';
  $('monitorWarning').hidden=p.remote_state!=='FAULT';
  if(fitted)return write('health','前视仅供对照，图像平移未叠加。遥控监视器 '+(p.remote_state||'UNKNOWN')+'。');
  write('health','Go2 前视 · '+label+detail+'。当前参考系的视觉平移量 '+shift.toFixed(1)+
    ' cm。独立遥控监视器 '+(p.remote_state||'UNKNOWN')+'，状态不代表控制授权。');
}
function displayPose(p){
  $('scan').hidden=source!=='live';
  scan?.update(p);
  const pt=latLng(p);
  leafletOverlays.go2Real.setLatLng(pt).addTo(leafletMap);
  $('arrow').style.transform='rotate('+(90-deg(p.yaw))+'deg)';
  const stance=labStance(p,anchor);
  if(threeGo2Real){
    threeGo2Real.position.set(p.x,stance.floor,-p.y);
    threeGo2Real.pose(stance.feet);
    $('stanceTag').hidden=!stance.estimated;
    threeGo2Real.rotation.y=p.yaw;
    threeGo2Real.visible=true;
  }
  const prev=realTrailENU.at(-1);
  if(!prev||Math.hypot(p.x-prev.x,p.y-prev.y,p.z-prev.z)>.01){
    realTrailENU.push({...p,displayFloor:stance.floor});
    if(realTrailENU.length>maxTrace)realTrailENU.shift();
    leafletOverlays.trail.setLatLngs(realTrailENU.map(latLng));
    if(trace){
      const g=trace.geometry;
      realTrailENU.forEach((q,i,points)=>{
        const a=points[i-1]||q,b=points[i+1]||q;
        const angle=Math.atan2(b.y-a.y,b.x-a.x);
        const dx=.018*Math.sin(angle),dy=.018*Math.cos(angle);
        g.attributes.position.setXYZ(i*2,q.x+dx,q.displayFloor+.092,-q.y+dy);
        g.attributes.position.setXYZ(i*2+1,q.x-dx,q.displayFloor+.092,-q.y-dy);
      });
      g.attributes.position.needsUpdate=true;
      g.setDrawRange(0,6*(realTrailENU.length-1));
    }
  }
  write('east',p.x.toFixed(3));write('north',p.y.toFixed(3));write('yaw',deg(p.yaw).toFixed(1));
  write('up',p.z.toFixed(3)+' m');write('dyaw',deg(p.delta_yaw).toFixed(1)+'°');
  write('geo',pt.reverse().map(x=>x.toFixed(7)).join(', '));
  write('floor',p.z>7?'3F':p.z>3?'2F':'1F');
  write('surface',getSurfaceLabel(p.x,p.y,p.z));
  write('net',source==='match'?'—':Math.hypot(p.x-first.x,p.y-first.y).toFixed(3));
  write('age',p.age_onboard_ms?.toFixed(0)??'—');
  const distance=gap(p);
  write('gap',distance?.toFixed(2)??'—');
  samples.push([source,p.seq,p.stamp,p.anchor_type,anchor.x,anchor.y,anchor.z,deg(anchor.yaw),
    p.x,p.y,p.z,p.yaw,deg(p.delta_yaw),p.offset_m,p.level_calibration,p.age_onboard_ms,floorPlanner?.routeId()||(activePathPoints.length?currentRoute:''),distance,
    p.W_T_O.x,p.W_T_O.y,p.W_T_O.z,p.W_T_O.yaw,p.vision?.stamp,p.vision?.state,p.vision?.key,
    p.vision?.inliers,p.vision?.sync_ms,p.vision?.east_shift_m,p.vision?.north_shift_m,
    p.capture,p.bodyZ,p.odom_epoch,p.anchor_type==='fusion'?0:''].join(','));
  if(samples.length>limit)samples.shift();
  hzWindow.push(p.stamp);
  if(hzWindow.length>30)hzWindow.shift();
  if(hzWindow.length>1)write('hz',((hzWindow.length-1)/(p.stamp-hzWindow[0])).toFixed(1)+' Hz');
  if(source==='replay')$('timeline').firstElementChild.style.width=(100*p.seq/settings.replay_frames)+'%';
}
function status(message,bad=false){
  write('state',message);
  $('state').classList.toggle('bad',bad);
}
let reconnectLive=false;
function endSession(label,bad=false){
  reconnectLive=bad&&source==='live'&&!liveOverride;
  clearFront();
  if(!realPose&&source==='live'&&!liveOverride&&fusion)write('accuracy','真机未定位');
  const old=ws;ws=null;
  if(old&&old.readyState<2)old.close(1000);
  write('connect',source==='replay'?'重新回放':'重新连接');
  write('sourceTag',realPose?(source==='live'?'真机 · 已冻结':'回放 · 已暂停'):'无位姿');
  write('hz','— Hz');
  status(label,bad);
}
function expireRegistration(){
  realPose=null;updatePoints();
  if(scan)showRoom();
  leafletOverlays.go2Real.remove();
  leafletOverlays.trail.setLatLngs([]);
  if(trace)trace.geometry.setDrawRange(0,0);
  if(threeGo2Real)threeGo2Real.visible=false;
  $('stanceTag').hidden=$('scan').hidden=true;
  for(const id of ['east','north','up','yaw','dyaw','floor','age','geo','net','surface','gap'])write(id,'—');
  write('transform','');write('originLabel','无有效真机定位');
  write('location','FAST-LIO 已重启，正在等待本次开机的三楼定位。');
  endSession('周期不一致',true);
}
function trackBoot(pilot){
  if(settings.offline||!settings.localization)return;
  const operator=pilot&&new URLSearchParams(location.search).get('mode')==='operator';
  let pending=false;
  async function update(){
    if(pending||source!=='live'||liveOverride||(!reconnectLive&&first&&ws))return;
    pending=true;
    try{
      const res=await fetch('/api/status',{cache:'no-store',signal:AbortSignal.timeout(4500)});
      const a=(await res.json()).localization;
      if(!a||source!=='live'||liveOverride||(!reconnectLive&&first&&ws))return;
      if(a.state==='ready'){
        const changed=a.epoch!==fusion?.epoch||a.capture!==fusion?.latest.capture;
        if(changed||reconnectLive){
          if(operator){status('已定位 · 请刷新后重新预检');return}
          if(!changed&&!pilot){startSession('live');return}
          const key='tb.retry.'+location.port;
          if(Date.now()-Number(sessionStorage.getItem(key)||0)<12000)return;
          sessionStorage.setItem(key,String(Date.now()));
          location.reload();
        }
        return;
      }
      if(a.epoch&&fusion&&a.epoch!==fusion.epoch&&realPose)expireRegistration();
      const labels={waiting_clock:'等待系统校时',waiting_hardware:'等待雷达上线',waiting_sensors:'等待雷达与 IMU 稳定',
        starting_driver:'正在启动雷达',initializing:'正在验证里程计',loading:'正在加载三楼模型',
        collecting:'正在采集点云',matching:'正在匹配三楼模型',retry:'配准未通过，准备重试',
        unmatched:'尚未匹配三楼实验室，将自动重试',degraded:'里程计异常',recovering:'正在恢复里程计',
        unreachable:'等待 Go2 连接',invalid:'配准记录校验失败'};
      const label=(labels[a.state]||'等待机载定位')+(a.step?' · '+a.step+'/2':'');
      status(label);write('location','自动定位 · '+label);
      if(pilot&&!operator){write('pPhase','等待真机定位');write('pWhy',label)}
    }catch{}finally{pending=false}
  }
  setInterval(update,3000);
  update();
}
function labelAnchor(mode){
  if(mode==='fusion'||mode==='pending'){
    const r=fusion.latest,d=r.direct.best;
    if(!operator){
      write('originLabel','科研楼 3F · 机器人实验室');
      write('location','GitHub '+REVISION+' · V2 雷达参考图 · '+localTime(r.summary.last));
      write('accuracy',mode==='pending'?'待核对里程计周期':'ENU 投影 · 新图未配准');
      return;
    }
    write('originLabel','科研楼 3F · 控制预检 V2');
    write('location',new Date(r.summary.last*1000).toLocaleDateString('zh-CN',{timeZone:'Asia/Shanghai',month:'numeric',day:'numeric'})+' '+localTime(r.summary.last)+' 配准 · 18 cm 内 '+(d.inlier*100).toFixed(2)+'% · 中位残差 '+(d.median_m*100).toFixed(2)+' cm');
    write('accuracy',mode==='pending'?'待核对里程计周期':'模型 ENU · 未实地标定');
    return;
  }
  const replay=source==='replay',room=mode==='room_prior';
  write('originLabel',room?'科研楼 3F · 实验室':replay?'合成回放 · 虚拟位置':'手动对齐 · 模型参考');
  write('location',room?'按房间定位，工位和绝对朝向待标定':
    '参考点 E '+anchor.x.toFixed(2)+' m　N '+anchor.y.toFixed(2)+' m　U '+anchor.z.toFixed(2)+' m');
  write('accuracy',room?'仅反映相对运动':replay?'非实时位置':'未经现场复核');
}
function startSession(mode){
  reconnectLive=false;
  leaveScan();
  $('scan').hidden=true;
  $('stanceTag').hidden=true;
  if(ws)endSession('切换中');
  clearFront();
  const switchMode=mode!==source;
  source=mode;
  pick('pan');
  const replay=mode==='replay',saved=mode==='match',custom=replay?replayOverride:saved?null:liveOverride;
  const useFit=!!(!replay&&!custom&&fusion);
  $('connect').hidden=$('anchorBtn').hidden=saved;
  $('useFusion').hidden=!fusion||replay||!custom;
  $('match').disabled=!fusion;
  anchor=useFit?reference(fusion):custom??(replay?settings.replay_anchor:settings.anchor);
  if(switchMode){
    clearRoute();
  }
  realPose=first=null;updatePoints();write('hz','— Hz');
  samples=[];realTrailENU=[];hzWindow=[];
  $('download').disabled=true;
  leafletOverlays.go2Real.remove();
  leafletOverlays.trail.setLatLngs([]);
  if(trace)trace.geometry.setDrawRange(0,0);
  if(threeGo2Real)threeGo2Real.visible=false;
  for(const id of ['east','north','up','yaw','dyaw','floor','age','geo','net','surface','gap'])write(id,'—');
  write('level','前向偏移 29.5 cm');
  $('level').classList.remove('warn');
  write('transform','');
  write('health',mode==='live'?'等待状态更新':'回放不含遥控器状态和相机画面。');
  labelAnchor(useFit?saved?'fusion':'pending':replay?'virtual':custom?'manual':'room_prior');
  $('timeline').hidden=!replay;$('timeline').firstElementChild.style.width='0';
  for(const id of ['live','match','replay'])mark($(id),mode===id);
  write('sourceTag',replay?'加载合成轨迹':'等待真机位姿');
  write('connect',replay?'停止回放':'断开');
  status(replay?'正在加载记录':'正在连接 Go2');
  if(anchor.z>7)showRoom();
  else{
    changeLayer(false);
    leafletMap.setView(latLng(anchor),19,{animate:false});
    hint('当前为室外模型参考。点击「3F 平面」可看实验室示意图。');
  }
  if(useFit||initialView==='labv2')setView('labv2');
  else setView('close');
  if(initialView==='labv2')initialView=null;
  if(saved){
    if(!useFit){
      write('originLabel','配准快照不可用');write('location','模型与记录不一致');
      write('sourceTag','无位姿');return status('未定位',true);
    }
    realPose=first=snapshot(fusion);
    write('health','两次独立采集的配准结果投影至同一机身位姿，平面差 '+(fusion.repeat.distance_m*100).toFixed(2)+' cm，航向差 '+fusion.repeat.angle_deg.toFixed(3)+'°。');
    write('endpoint','本地配准记录 · '+fusion.latest.capture);
    write('sourceTag','采集末帧 · 非实时');
    $('level').classList.toggle('warn',realPose.level_calibration==='previous');
    write('level','偏移 29.5 cm · '+(realPose.level_calibration==='previous'?'沿用上次整平':'本次整平'));
    status('快照 · '+new Date(realPose.stamp*1000).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',hour12:false}));
    $('download').disabled=false;
    displayPose(realPose);togglePoints(overlayRequested);
    if(roomCamera(initialView)||['building','top','fpv','orbit','follow','close'].includes(initialView))setView(initialView);
    initialView=null;return;
  }
  if(!replay&&!custom&&!useFit){
    write('originLabel','配准不可用');write('location','请检查模型与配准记录或改用手动锚点。');
    write('sourceTag','无位姿');write('connect','刷新重试');return status('未定位',true);
  }
  const url=new URL('ws://'+location.host+(replay?'/replay':'/go2_odom'));
  if(custom){
    url.search=new URLSearchParams({e:anchor.x,n:anchor.y,u:anchor.z,deg:deg(anchor.yaw)});
    if(!replay)url.searchParams.set('ref',custom.ref);
  }
  write('endpoint',url.href);
  const conn=ws=new WebSocket(url);
  conn.onmessage=event=>{
    if(conn!==ws)return;
    let p;
    try{p=JSON.parse(event.data)}catch{return endSession('消息解析失败',true)}
    if(p.source!==mode||!p.shadow||!(replay?['virtual']:['room_prior','manual']).includes(p.anchor_type)||p.frame!=='ENU'||
      ![p.x,p.y,p.z,p.yaw,p.stamp,p.delta_yaw,p.age_onboard_ms,p.W_T_O?.x,p.W_T_O?.y,p.W_T_O?.z,p.W_T_O?.yaw].every(Number.isFinite)||
      p.seq!==(realPose?.seq??0)+1)return endSession('收到异常数据，已停止',true);
    if(useFit){
      const q=registeredPose(p,fusion);
      if(!q){
        const expired=p.odom_epoch!==fusion.epoch;
        if(expired)return expireRegistration();
        write('accuracy','匹配已停用');write('originLabel','无有效真机定位');
        write('location','位姿异常或超时，已停止更新');
        return endSession('数据不可用',true);
      }
      p=q;
    }
    lastFrame=performance.now();
    if(!first){
      first=p;
      if(!replay){
        anchor=p.anchor;labelAnchor(p.anchor_type);
        settings.anchor=p.anchor_type==='room_prior'?p.anchor:settings.anchor;
      }
      const padBounds=leafletMap.getBounds().pad(-.12);
      if(!padBounds.contains(latLng(p)))leafletMap.panTo(latLng(p),{animate:false});
      $('download').disabled=false;
      status(replay?'合成轨迹 · 回放中':useFit?'真机 · 里程计跟踪':'真机 · 正在接收');
      write('sourceTag',replay?'合成回放 · 1×':'FAST-LIO · 只读');
    }
    write('level','偏移 29.5 cm · '+({previous:'沿用上次整平',current:'本次整平',recorded:'合成示例'})[p.level_calibration]);
    $('level').classList.toggle('warn',p.level_calibration==='previous');
    if(!replay)showFront(p);
    const t=p.W_T_O;
    write('transform','当前 W_T_O 平移 ('+[t.x,t.y,t.z].map(v=>v.toFixed(3)).join(', ')+') m，航向旋转 '+deg(t.yaw).toFixed(2)+'°。');
    realPose=p;
    displayPose(p);
    if(p.seq===1&&useFit)togglePoints(overlayRequested);
    if(initialView){
      const view=initialView;initialView=null;
      if(view==='scan'&&!replay)showScan();
      else if(roomCamera(view)||['building','top','fpv','orbit','follow','close'].includes(view))setView(view);
    }
  };
  conn.onclose=ev=>{
    if(conn!==ws)return;
    if(replay&&ev.code===1000&&realPose?.seq===settings.replay_frames){
      endSession('合成轨迹 · 回放结束');
      write('sourceTag','回放 · 最后一帧');
      return;
    }
    if(useFit&&ev.reason==='FAST-LIO restarted')return expireRegistration();
    const why=({'FAST-LIO restarted':'FAST-LIO 重启','invalid sample or reset':'位姿异常',
      'odometry gap':'时间戳不连续','stale odometry':'里程计超时','no odometry':'未收到里程计',
      'reader disconnected':'订阅中断','slow receiver':'接收积压'})[ev.reason]||'连接中断';
    endSession(why+(realPose?' · 已冻结':' · 请重连'),true);
  };
}
let showAnchor;
function anchorControls(){
  function fill(p){
    for(const [id,v] of Object.entries({e:p.x,n:p.y,u:p.z,deg:deg(p.yaw)}))$(id).value=v;
    write('formError','');
  }
  showAnchor=p=>{fill(p);$('anchorDialog').showModal()};
  $('anchorBtn').onclick=()=>{pick('pan');showAnchor(realPose||anchor)};
  function place(node){
    const [x,y,z]=waypoints[node];fill({x,y,z,yaw:realPose?.yaw??anchor.yaw});
  }
  $('default').onclick=()=>place('lab');
  $('useFusion').onclick=()=>{
    liveOverride=null;
    try{sessionStorage.removeItem('tb.manual')}catch{}
    $('anchorDialog').close();startSession('live');
  };
  document.querySelectorAll('[data-site]').forEach(b=>b.onclick=()=>place(b.dataset.site));
  $('pickPose').onclick=()=>{
    $('anchorDialog').close();showRoom();pick('pose');
    hint('先在左图点击机身中心，再点击狗头前方。按 Esc 取消。');
  };
  $('route').onclick=()=>{
    if(activePathPoints.length<2)return;
    const a=activePathPoints[0],b=activePathPoints.find(q=>Math.hypot(q.x-a.x,q.y-a.y)>.01);
    if(!b)return write('formError','未找到水平首段，请手动填写。');
    fill({...a,yaw:Math.atan2(b.y-a.y,b.x-a.x)});
  };
  $('config').onsubmit=ev=>{
    ev.preventDefault();
    const [x,y,z,d]=['e','n','u','deg'].map(id=>$(id).valueAsNumber);
    if(x<travMeta.min_e||x>=travMeta.max_e||y<travMeta.min_n||y>=travMeta.max_n)
      return write('formError','超出园区范围。东向 '+travMeta.min_e.toFixed(1)+' 至 '+travMeta.max_e.toFixed(1)+' m，北向 '+travMeta.min_n.toFixed(1)+' 至 '+travMeta.max_n.toFixed(1)+' m。');
    anchor={x,y,z,yaw:Math.atan2(Math.sin(rad(d)),Math.cos(rad(d)))};
    if(source==='replay')replayOverride=anchor;
    else{
      liveOverride={...anchor,ref:crypto.randomUUID()};
      try{sessionStorage.setItem('tb.manual',JSON.stringify(liveOverride))}catch{}
    }
    $('anchorDialog').close();
    startSession(source);
  };
  $('cancel').onclick=()=>$('anchorDialog').close();
  $('about').onclick=()=>$('guide').showModal();
  $('close').onclick=()=>$('guide').close();
}
async function initBridge(glOK){
  const pilot=location.origin==='http://127.0.0.1:8766';
  if(pilot)document.body.classList.add('navMode');
  settings=await (await fetch('/api/status')).json();
  anchor=settings.anchor;
  if(!pilot&&!settings.hasRegistration)$('pilotLink').hidden=true;
  if(!settings.measured)$('labMeasured').hidden=true;
  if(settings.offline){
    $('pilotLink').hidden=true;
    if(!initialView)initialView='labv2';
  }
  try{
    const a=JSON.parse(sessionStorage.getItem('tb.manual'));
    if(a&&[a.x,a.y,a.z,a.yaw].every(Number.isFinite)&&/^[a-f0-9-]{36}$/.test(a.ref))liveOverride=a;
  }catch{}
  routeControls();anchorControls();
  if(glOK)requestAnimationFrame(animate);
  else window.addEventListener('resize',onResize);
  $('download').onclick=()=>download(source+'-'+Date.now()+'.csv',
    'source,seq,stamp_s,anchor_type,anchor_e,anchor_n,anchor_u,anchor_deg,e_m,n_m,u_m,yaw_rad,delta_deg,offset_m,level_calibration,age_onboard_ms,route_revision,gap_m,w_t_o_e,w_t_o_n,w_t_o_u,w_t_o_yaw_rad,view_stamp_s,view_state,view_id,view_inliers,sync_ms,view_shift_e_m,view_shift_n_m,fusion_capture,registered_reference_z_m,odom_epoch,vision_used_in_fusion\r\n'+samples.join('\r\n')+'\r\n','text/csv');
  $('live').disabled=settings.offline;
  $('labTag').onclick=()=>{
    if(!overlayRequested&&(!inside||scan))showRoom();
    togglePoints(!overlayRequested);
  };
  for(const mode of ['live','match','replay'])$(mode).onclick=()=>{if(source!==mode||!ws)startSession(mode)};
  $('connect').onclick=()=>!fusion&&source==='live'&&!liveOverride?location.reload():ws?endSession(source==='live'?'已断开':'已停止回放'):startSession(source);
  if(pilot){
    liveOverride=null;initialView='close';
    if(settings.offline||!glOK||!fusion){
      status('真机导航不可用，请检查实时服务和三维模型',true);
      $('pilotLink').href='http://127.0.0.1:8765/';$('pilotLink').textContent='返回只读';return;
    }
    const mode=new URLSearchParams(location.search).get('mode');
    if(mode==='operator'){
      const {initPilot}=await import('./pilot.js');
      initPilot({getPose:()=>realPose,scene,live:()=>!!(source==='live'&&ws?.readyState===1&&first&&performance.now()-lastFrame<320)});
    }else{
      if(!roomCamera(initialView))initialView='labv2';
      const {initFloor}=await import('./floor-ui.js');
      floorPlanner=await initFloor({scene,match:fusion,spec:floorSpec,getPose:()=>realPose,setView,download});
    }
  }
  const requested=pilot?'live':new URLSearchParams(location.search).get('source');
  startSession(requested==='match'||(settings.offline&&fusion&&requested!=='replay')?'match':settings.offline||requested==='replay'?'replay':'live');
  trackBoot(pilot);
  setInterval(()=>{
    if(ws&&first&&source==='live'&&performance.now()-lastFrame>1600)endSession('数据超时 · 已冻结',true);
  },250);
  window.addEventListener('pagehide',()=>{if(ws)endSession('已断开')});
}
boot().catch(err=>{console.error(err);status('加载失败，请检查本地服务',true)});
