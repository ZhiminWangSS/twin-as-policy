"""Two short read-only observations. Never send a pose to a robot or a planner."""
from pathlib import Path
import argparse, fcntl, json, subprocess
from fusion import run, read, dump, OUT, INDEX, APP, ROOT, sha

def observe(index):
    print(f'采集第 {index}/2 组，只读 12 秒。',flush=True)
    result=subprocess.run(['node','survey.mjs','12'],cwd=APP,check=True,text=True,stdout=subprocess.PIPE,timeout=58)
    info=json.loads(result.stdout[result.stdout.index('{'):])
    d=Path(info['directory']).resolve()
    if d.parent!=APP/'surveys' or not d.name.isdigit() or info['images'] or not info['shadow']:
        raise ValueError('采集记录不符合预期。')
    print(f"已配对 {info['paired']}/{info['scans']} 帧，保留 {info['points']} 点。",flush=True)
    return d

def main(verify=False):
    with (ROOT/'.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        geometry=read(INDEX/'geometry.json')
        if sha(OUT/'campus.glb')!=geometry['glb_sha256'] or sha(INDEX/'floor.npz')!=geometry['index_sha256']:
            raise ValueError('模型与点云索引不一致。')
        if verify:
            baseline=read(OUT/'match.json')
            pair=[APP/'surveys'/baseline[k]['capture'] for k in ('first','latest')]
        else:
            pair=[observe(i) for i in (1,2)]
        print('正在合并场景中搜索三楼位置和航向…',flush=True)
        if verify:
            report=run(*pair,multistart=baseline.get('multistart',False))
            if not report['accepted'] or report['epoch']!=baseline['epoch'] or any(
                max(abs(x-y) for x,y in zip(report[k]['pose'],baseline[k]['pose']))>.0001 for k in ('first','latest')):
                raise ValueError('复算未能重现保存的结果。')
        else:
            old=OUT/'match.json'
            if old.exists():
                previous=read(old)
                dump(INDEX/('match-'+previous['latest']['capture']+'.json'),previous)
            report=run(*pair,publish=True)
        b=report['latest']['direct']['best']
        print(f"通过。18 cm 内的特征点占 {b['inlier']*100:.2f}%，中位残差 {b['median_m']*100:.2f} cm。")
        print('已复现现有配准，未连接真机或发布新记录。' if verify else
              '仅更新本机 Shadow 记录。保存当前轨迹后刷新工作台，选择「真机定位」。')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--verify',action='store_true',help='复算上次的两段采集，不连接真机')
    try:
        main(parser.parse_args().verify)
    except BlockingIOError:
        raise SystemExit('另一个建图或配准任务正在运行。')
    except (OSError,ValueError,KeyError,subprocess.SubprocessError,AssertionError) as error:
        raise SystemExit('未通过，未更新定位记录。'+str(error))
