# measure residual jitter of given video files (same metric as analyze.py)
import sys
sys.path.insert(0, 'D:/agro-work/commercial/09_WORK')
from analyze import one
for p in sys.argv[1:]:
    r = one(p)
    print(f"{p.split('/')[-1]:30s} shake {r['shake']:.3f}  p90 {r['shake_p90']:.3f}  per-s {[round(x['shake'],2) for x in r['per_s']]}")
