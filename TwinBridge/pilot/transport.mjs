import {requireGo2} from '../target.mjs';
import {spawn} from 'node:child_process';
import {readFileSync} from 'node:fs';
import {createInterface} from 'node:readline';
const read=p=>readFileSync(new URL(p,import.meta.url));
function remote(command,onLine,onClose){
  const p=spawn('ssh',['-T','-o','StrictHostKeyChecking=yes','-o','BatchMode=yes','-o','ConnectTimeout=5','-o','ServerAliveInterval=2','-o','ServerAliveCountMax=2',requireGo2(),command],{stdio:['pipe','pipe','pipe']});
  p.stdin.on('error',()=>{});
  p.on('error',e=>console.error(e.message));
  p.stderr.on('data',x=>console.error(x.toString().trim().slice(0,300)));
  createInterface({input:p.stdout}).on('line',onLine);
  p.once('close',onClose);
  return p;
}
export function agent(inspect,onData,onClose){
  const base='cd /home/unitree/astra-go2 && export LD_LIBRARY_PATH=/home/unitree/cyclonedds_ws/install/cyclonedds/lib:$LD_LIBRARY_PATH PYTHONPATH=/home/unitree/astra-go2:/home/unitree/astra-go2-deps:/home/unitree/lightnav_ws:/home/unitree/tmp_repos/LightNav-0/robot_deploy/src/vln_mpc:$PYTHONPATH OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 && ';
  const cmd=base+'exec python3 -Bu -c "import base64;exec(base64.b64decode(\''+read('agent.py').toString('base64')+'\'))" '+(inspect?'inspect':'supervised');
  const p=remote(cmd,line=>{
    if(!line.startsWith('TB '))return;
    try{onData(JSON.parse(line.slice(3)))}catch(e){console.error(e.message);p.stdin.end()}
  },onClose);
  return {send(m){if(p.stdin.writable&&!p.stdin.writableEnded)p.stdin.write(JSON.stringify(m)+'\n')},close(){p.stdin.end()}};
}
export function cloud(onData,onClose){
  const p=remote('. /opt/ros/foxy/setup.sh && . /home/unitree/cyclonedds_ws/install/setup.sh && export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp CYCLONEDDS_URI=/home/unitree/cyclonedds_ws/cyclonedds.xml LD_LIBRARY_PATH=/usr/local/lib:$LD_LIBRARY_PATH OPENBLAS_NUM_THREADS=1 && exec /usr/bin/python3 -B -u - 180',line=>{
    if(!/^([\[]\d|\{"epoch")/.test(line))return;
    try{onData(JSON.parse(line))}catch(e){console.error(e.message);p.kill('SIGTERM')}
  },onClose);
  p.stdin.end(read('../cloud_reader.py'));
  return {close(){if(p.exitCode===null)p.kill('SIGTERM')}};
}
