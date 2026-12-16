// Same campus frame. Two distinct geometry hashes: simulation and scan registration.
export const SOURCE='ffbf2adc507dac741a60a309b7c8039c73db38d7';
export const REVISION='fe525df';
export const CAMPUS='blender_tsinghua_harbor/tsinghua_info_harbor_web.glb';
export const NAV='blender_tsinghua_harbor/navigation.json';
export const MODEL='e4f1ef74cf2ab65b83da1500905e205e597ac516196d758e05d4f2cce5263604';
export const BLEND='e0cfb53244466224bac9ef76792ed6b90d1f3eba93325053902500ade7802d25';
export const GRID='32ccfaacf5190040982f69b2c6465b3ba89482877d00b0e42096bfb29439d9f3';
export const REFERENCE='b2b700d56c0fac02c3b269d612d5a87219159b7d9af15547600782eb8327da32';
export function verifyMap(spec,assetHash,gridHash){
  if(assetHash!==MODEL || gridHash!==GRID || spec.glb!==MODEL || spec.commit!==SOURCE ||
    spec.reference!==REFERENCE || spec.blend!==BLEND || spec.simulationOnly!==true || spec.floor!=='3F')
    throw Error('新版三楼的几何和导航图版本不一致');
}
export function checkProjection(spec,m){
  if(m.glb_sha256!==REFERENCE||spec.reference!==REFERENCE||
    JSON.stringify(m.model_enu_from_v2)!==JSON.stringify(spec.matrix))
    throw Error('雷达参考图与仿真图坐标不一致');
}
