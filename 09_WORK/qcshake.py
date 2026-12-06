import sys, glob
sys.path.insert(0, 'D:/agro-work/commercial/09_WORK')
from analyze import one
from concurrent.futures import ProcessPoolExecutor
if __name__ == '__main__':
    fs = sorted(glob.glob(f'D:/agro-work/commercial/09_WORK/render_{sys.argv[1]}/shot_*.mp4'))
    with ProcessPoolExecutor(6) as ex:
        res = list(ex.map(one, fs))
    worst = sorted(((max(p['shake'] for p in r['per_s']), r['path'][-12:]) for r in res), reverse=True)
    print(sys.argv[1], 'worst per-second jitter:', [(round(a, 2), b) for a, b in worst[:8]])
