// Indoor cutaway and ray tests adapted from ZhiminWangSS/twin-as-policy @8b91238.
// Keep shared GLB materials outside the research building intact.
import * as THREE from './vendor/three.js';

export function campusSection(manifest, camera, pickMeshes) {
  let cutawayActive = false,labHeight = 11.945;
  const researchFootprints = manifest.buildings.filter(b => b.name.startsWith('科研楼 • ')).map(b => {
    const bounds = new THREE.Box2().setFromPoints(b.footprint_m.map(([x, y]) => new THREE.Vector2(x, y)));
    return { polygon: b.footprint_m, bounds };
  });

  const lobbyNode = 'L01 • marble lobby, runners, lift cabin';
  const labNode = 'L03 • lab suite and corridor';
  const galleryNode = 'Atrium • galleries and helical stair';
  const glazingNode = 'Atrium • spider glazing and layered threshold';
  const sectionNodes = new Set([
    '科研楼 • north bar and east return', '科研楼 • 东翼', '科研楼 • 南翼',
    'Steel canopy • laminated panes', 'Granite portal • 力合展厅',
    lobbyNode, labNode, galleryNode, glazingNode,
    'Sign • 1', 'Sign • 3', 'Sign • AI-IoT Ecosystem Hall', 'Sign • 力合数智物联生态馆',
    'Sign • FOUNDATION MODEL AI ECO-HUB', 'Sign • 深圳湾  大模型AI生态社区',
    'Sign • Leaguer', 'Sign • 力合'
  ]);
  const sectionPlane = new THREE.Plane(new THREE.Vector3(0, -1, 0), 0);
  const sectionPlanes = [sectionPlane];
  const floorPlanes = [sectionPlane.clone()];
  const routePlanes = [sectionPlane.clone()];
  const stairPlanes = [sectionPlane.clone()];
  const ceilingPlanes = [sectionPlane.clone()];
  const sectionMeshes = [];
  const occluders = new Map();
  const sightRay = new THREE.Raycaster();
  const sightBounds = new THREE.Box3();
  const sightHits = [];
  const focus = new THREE.Vector3();

  function isIndoors(pose) {
    if (pose.z > 4) return true;
    return researchFootprints.some(({ polygon, bounds }) => {
      if (!bounds.containsPoint(pose)) return false;
      if (pose.z > 0.38) return true;
      // Even-odd test in the manifest's ENU frame, including the projecting glass atrium.
      let inside = false;
      for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
        const [xi, yi] = polygon[i], [xj, yj] = polygon[j];
        if ((yi > pose.y) !== (yj > pose.y) &&
            pose.x < xi + (pose.y - yi) * (xj - xi) / (yj - yi)) inside = !inside;
      }
      return inside;
    });
  }

  // Draco batches the entire facade by material. Use small spatial groups of
  // triangle indices for LOS tests, sharing the original vertex data and draw mesh.
  function sightMeshes(mesh) {
    const { index, attributes: { position } } = mesh.geometry;
    if (!index || index.count <= 1500) return [mesh];
    const cells = new Map();
    const vertex = new THREE.Vector3();
    for (let i = 0; i < index.count; i += 3) {
      vertex.fromBufferAttribute(position, index.getX(i));
      const key = [vertex.x, vertex.y, vertex.z].map(v => Math.floor(v / 5)).join(',');
      if (!cells.has(key)) cells.set(key, { indices: [], box: new THREE.Box3() });
      const { indices, box } = cells.get(key);
      for (let j = i; j < i + 3; j++) {
        const id = index.getX(j);
        indices.push(id);
        box.expandByPoint(vertex.fromBufferAttribute(position, id));
      }
    }
    return Array.from(cells.values(), ({ indices, box }) => {
      const geometry = new THREE.BufferGeometry().setAttribute('position', position).setIndex(indices);
      geometry.boundingBox = box;
      geometry.boundingSphere = box.getBoundingSphere(new THREE.Sphere());
      const proxy = new THREE.Mesh(geometry, mesh.material);
      proxy.userData.original = mesh;
      proxy.matrixWorld.copy(mesh.matrixWorld);
      return proxy;
    });
  }

  function registerCampusMeshes(root) {
    root.updateMatrixWorld(true);
    // Expose the door opening and desk aisles of the unmodified GitHub model.
    if(!root.children.some(n=>(n.userData.name||n.name).startsWith('Fusion_')))labHeight=10.78;
    // GLTFLoader sanitizes .name and splits each node into material primitives.
    // The original Blender name is on the parent node's userData.
    for (const node of root.children) {
      const name = node.userData.name || node.name || '';
      node.traverse(mesh => {
        if (!mesh.isMesh) return;
        mesh.castShadow = mesh.receiveShadow = true;
        const sign = name.startsWith('Sign • ');
        if (!sign && !name.startsWith('Foliage • ')) pickMeshes.push(mesh);
        const fused = name.startsWith('Fusion_');
        if (!fused && !sectionNodes.has(name)) return;

        // GLB materials are shared with unrelated campus buildings and ground.
        const material = mesh.material = mesh.material.clone();
        material.clipShadows = true;
        const part = material.name;
        const galleryFloor = name === galleryNode && part === 'marble';
        const stair = name === galleryNode && ['stone', 'black', 'trim', 'clear', 'silver', 'steel'].includes(part);
        const ceiling = name === labNode && ['steel', 'silver', 'halo'].includes(part);
        const liftLid = (name === lobbyNode && part === 'halo') || ['Fusion_Roof','Fusion_HallRoof','Fusion_Baffles'].includes(name);
        const foreground = ['Fusion_Cut','Fusion_Blinds','Fusion_South'].includes(name);
        const planes = galleryFloor ? floorPlanes : stair ? stairPlanes : ceiling ? ceilingPlanes : sectionPlanes;
        sectionMeshes.push({ mesh, planes, liftLid, foreground });
        if (fused && !foreground && !['Fusion_Shell','Fusion_Entrance','Fusion_Suite','Fusion_Threshold','Fusion_Hall'].includes(name)) return;

        // Preserve stair treads, runners, floor slabs and landscaping at full opacity.
        if (liftLid || part === 'mat' || part === 'marble' || /^(leaf|soil|bark)/.test(part)) return;
        if (name === labNode && ['mortar', 'portal', 'timber'].includes(part)) return;
        occluders.set(mesh, {
          bounds: new THREE.Box3().setFromObject(mesh),
          tests: sightMeshes(mesh),
          tread: stair && ['stone', 'black', 'trim'].includes(part),
          opacity: material.opacity, transparent: material.transparent, depthWrite: material.depthWrite,
          fade: 0, blocked: false
        });
      });
    }
  }

  function setClipping(material, planes) {
    if (material.clippingPlanes === planes) return;
    material.clippingPlanes = planes;
    material.needsUpdate = true;
  }

  function updateOcclusion(dt, fpv, cameraMode, pose) {
    stairPlanes[0].constant = sectionPlane.constant;
    if (!fpv && (cutawayActive || cameraMode === 'follow')) {
      const { origin, direction } = sightRay.ray;
      origin.copy(camera.position);
      direction.subVectors(focus, origin).normalize();
      // Restrict the broad phase to the visible portion of the camera–body segment.
      if (cutawayActive && origin.y > sectionPlane.constant && direction.y < 0) {
        origin.addScaledVector(direction, (sectionPlane.constant - origin.y) / direction.y);
      }
      sightRay.far = origin.distanceTo(focus);
      sightBounds.makeEmpty().expandByPoint(origin).expandByPoint(focus);
      for (const [mesh, state] of occluders) {
        if (!sightBounds.intersectsBox(state.bounds)) continue;
        sightHits.length = 0;
        for (const test of state.tests) test.raycast(sightRay, sightHits);
        if (!sightHits.some(visibleHit)) continue;
        if (state.tread) {
          // The 1F route passes underneath the helix. Lower just the stair
          // section while overhead treads obstruct Go2, keeping steps opaque.
          if (cutawayActive) stairPlanes[0].constant = Math.min(sectionPlane.constant, pose.z + 0.8);
        } else {
          state.blocked = true;
        }
      }
    }
    for (const [mesh, state] of occluders) {
      if (!state.blocked && !state.fade) continue;
      const m = mesh.material;
      const target = state.blocked ? 1 : 0;
      const reset = fpv || (!cutawayActive && cameraMode !== 'follow');
      state.fade = reset ? 0 : THREE.MathUtils.damp(state.fade, target, target ? 22 : 9, dt);
      if (Math.abs(state.fade - target) < 0.002) state.fade = target;
      state.blocked = false;
      m.opacity = THREE.MathUtils.lerp(state.opacity, 0.18, state.fade);
      m.depthWrite = state.fade ? false : state.depthWrite;
      const transparent = state.fade > 0 || state.transparent;
      if (m.transparent !== transparent) {
        m.transparent = transparent;
        m.needsUpdate = true;
      }
    }
  }

  function visibleHit({ object, point }) {
    return (object.userData.original || object).visible && (!cutawayActive ||
      point.y <= (object.material.clippingPlanes?.[0] || sectionPlane).constant);
  }


  const light = new THREE.PointLight(0xffdfbc, 0, 9);
  function update(pose, cameraMode, mode, route, trace, dt) {
    const {x,y,z} = pose;
    const labView = cameraMode === 'labv2';
    const indoors = labView || isIndoors(pose);
    const fpv = cameraMode === 'fpv';
    const exterior = cameraMode === 'building' || cameraMode === 'orbit';
    const active = !fpv && (mode === 'on' || (mode === 'auto' && indoors && !exterior));
    const cutY = labView ? labHeight : z + 3.1;
    sectionPlane.constant = active && cutawayActive
      ? THREE.MathUtils.damp(sectionPlane.constant, cutY, 12, dt) : cutY;
    cutawayActive = active;
    // The gallery's 2F and 3F slabs share one mesh. Expose the current
    // landing during the lift ride. Corridor baffles start just below +3.1 m.
    floorPlanes[0].constant = Math.min(sectionPlane.constant, z + 0.35);
    ceilingPlanes[0].constant = Math.min(sectionPlane.constant, 11.55);
    for (const { mesh, planes, liftLid, foreground } of sectionMeshes) {
      setClipping(mesh.material, active ? planes : null);
      if (liftLid || foreground) mesh.visible = !(active && (liftLid || labView));
    }
    routePlanes[0].constant = Math.min(sectionPlane.constant, z + 0.78);
    if (route) setClipping(route.material, active ? routePlanes : null);
    if (trace) setClipping(trace.material, active ? sectionPlanes : null);
    focus.set(x, z + 0.28, -y);
    light.position.set(x, z + 2.35, -y);
    light.intensity = THREE.MathUtils.damp(light.intensity, indoors && !exterior ? 7 : 0, 8, dt);
    updateOcclusion(dt, fpv, cameraMode, pose);
    return active;
  }
  return {
    register: registerCampusMeshes, light, update, visibleHit,
    pickable: hit => visibleHit(hit) && !occluders.get(hit.object)?.fade,
    get active() { return cutawayActive; }
  };
}
