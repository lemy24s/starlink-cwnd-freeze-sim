"""Chạy toàn bộ kịch bản Chương 4 và lưu kết quả thô ra CSV.

Cách dùng: python experiments.py [tên_kịch_bản ...]
Tên kịch bản: validate, main, fct, eps, d2, pbg, genuine (mặc định: tất cả).
Kết quả nằm trong thư mục results/.
"""
import csv
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

from sim import run, PKT_BITS, MSS
from trace import StarlinkTrace
from metrics import mean_throughput, utilization, cwnd_metrics

OUT = 'results'
SEEDS = list(range(1, 31))          # n = 30 (Bảng 3.1)
T_FROM = 10.0                       # t_from (mục 3.4.1, 3.4.2)
CONFIGS = [('cubic', False), ('cubic', True), ('bbr', False), ('bbr', True)]
NEAR = (-0.1, 2.0)                  # vùng "quanh mốc" để phân loại sự kiện mất gói


def label(alg, frz):
    return {'cubic': 'CUBIC', 'bbr': 'BBR'}[alg] + ('+Freeze' if frz else '')


class CongestedTrace:
    """Nghẽn thực sự: luồng nền không phản ứng chiếm tỷ lệ `share` của C(t)
    trong [t_c, t_c + dur]; ngoài khoảng đó giữ nguyên chuỗi vết gốc."""

    def __init__(self, base, t_c, dur=5.0, share=0.5):
        self.base, self.t_c, self.dur, self.share = base, t_c, dur, share
        self.marks, self.rtt_base, self.p_bg = base.marks, base.rtt_base, base.p_bg

    def capacity(self, t):
        c = self.base.capacity(t)
        if self.t_c <= t < self.t_c + self.dur:
            c *= 1.0 - self.share
        return c


def summarize(res, alg):
    """Các chỉ số của một lần chạy (mục 3.4) và một số đại lượng phụ."""
    log, dt, marks = res['log'], res['dt'], res['trace'].marks
    i0 = int(T_FROM / dt)
    sigma, rho, trec = cwnd_metrics(res)
    out = dict(R_bar=mean_throughput(res, T_FROM), U=100 * utilization(res, T_FROM),
               sigma_W=float(sigma), rho=rho, T_rec=trec,
               drops_q=res['drops_q'], drops_bg=res['drops_bg'], sent=res['sent'],
               rtt_mean=1e3 * log[i0:, 4].mean(), rtt_p95=1e3 * np.percentile(log[i0:, 4], 95),
               q_mean=log[i0:, 2].mean(), cwnd_mean=log[i0:, 0].mean())
    near = lambda t: any(m + NEAR[0] <= t <= m + NEAR[1] for m in marks)
    dtq = res['drop_t']
    out['drops_q_near'] = int(sum(near(t) for t in dtq))
    # số lần giảm cửa sổ (chỉ có nghĩa với CUBIC: W giảm theo bậc beta = 0,7)
    if alg == 'cubic':
        w = log[:, 0]
        idx = np.nonzero(w[1:] < 0.95 * w[:-1])[0] + 1
        idx = idx[idx >= i0]
        out['cuts'] = len(idx)
        out['cuts_near'] = int(sum(near(i * dt) for i in idx))
    else:
        out['cuts'] = out['cuts_near'] = np.nan
    return out


def job(spec):
    spec = dict(spec)
    exp = spec.pop('exp')
    alg, frz, seed = spec['alg'], spec['freeze'], spec['seed']
    kw = {k: v for k, v in spec.items() if k not in ('alg', 'freeze', 'seed', 'tag', 'S_MB', 'tc')}
    if exp == 'fct':
        rng = np.random.default_rng(seed + 5000)
        t0 = float(rng.uniform(0, 15.0))          # t_start ~ U(0, T_HO)
        size = int(np.ceil(spec['S_MB'] * 1e6 / MSS))
        res = run(alg, frz, seed=seed, t_sim=400.0, size_pkts=size, t0=t0)
        return dict(exp=exp, cfg=label(alg, frz), seed=seed, S_MB=spec['S_MB'],
                    t_start=t0, FCT=res['fct'] if res['fct'] is not None else np.nan)
    if exp == 'genuine':
        base = StarlinkTrace(seed=seed, t_sim=120.0, p_bg=spec['p_bg'])
        tr = CongestedTrace(base, spec['tc'])
        res = run(alg, frz, seed=seed, trace=tr)
        log, dt = res['log'], res['dt']
        a, b = int((spec['tc'] - 1.0) / dt), int((spec['tc'] + 8.0) / dt)
        q = log[:, 2]
        q_pre = q[int((spec['tc'] - 2.0) / dt):int((spec['tc'] - 0.2) / dt)].mean()
        dtq = res['drop_t']
        nd = int(((dtq >= spec['tc']) & (dtq < spec['tc'] + 8.0)).sum())
        rr = summarize(res, alg)
        return dict(exp=exp, cfg=label(alg, frz), seed=seed, tc=spec['tc'], p_bg=spec['p_bg'],
                    drops_event=nd, rtt_max_event=1e3 * log[a:b, 4].max(),
                    q_max_event=q[a:b].max(), q_pre=q_pre,
                    R_bar=rr['R_bar'], U=rr['U'])
    res = run(alg, frz, seed=seed, **kw)
    out = dict(exp=exp, cfg=label(alg, frz), seed=seed, tag=spec.get('tag', ''))
    out.update(summarize(res, alg))
    return out


def specs(name):
    S = []
    if name == 'validate':
        # (a) kênh hằng 120 Mbps, không mất gói nền, không gián đoạn
        for alg in ('cubic', 'bbr'):
            S.append(dict(exp=name, alg=alg, freeze=False, seed=1, tag='const120_pbg0',
                          const_cap=120e6, p_bg=0.0))
            S.append(dict(exp=name, alg=alg, freeze=False, seed=1, tag='const120_pbg3e-4',
                          const_cap=120e6))
    if name == 'main':
        S = [dict(exp=name, alg=a, freeze=f, seed=s) for a, f in CONFIGS for s in SEEDS]
    if name == 'fct':
        S = [dict(exp=name, alg=a, freeze=f, seed=s, S_MB=m)
             for m in (50, 200) for a, f in CONFIGS for s in SEEDS]
    if name == 'eps':
        S = [dict(exp=name, alg=a, freeze=True, seed=s, err=e, tag='%g' % (1e3 * e))
             for e in (-0.2, -0.1, -0.05, 0.05, 0.1, 0.2) for a in ('cubic', 'bbr') for s in SEEDS]
    if name == 'd2':
        S = [dict(exp=name, alg=a, freeze=True, seed=s, d2=d, tag='%g' % (1e3 * d))
             for d in (0.1, 0.2, 0.5, 1.0) for a in ('cubic', 'bbr') for s in SEEDS]
    if name == 'pbg':
        S = [dict(exp=name, alg=a, freeze=f, seed=s, p_bg=p, tag='%g' % p)
             for p in (0.0, 1e-4, 1e-3) for a, f in CONFIGS for s in SEEDS]
    if name == 'genuine':
        S = [dict(exp=name, alg=a, freeze=f, seed=s, tc=tc, p_bg=p)
             for p in (3e-4, 0.0) for tc in (42.0, 35.0) for a, f in CONFIGS for s in SEEDS]
    return S


def save(rows, path):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(path, 'w', newline='', encoding='utf-8-sig') as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    names = sys.argv[1:] or ['validate', 'main', 'fct', 'eps', 'd2', 'pbg', 'genuine']
    # chừa 1 lõi CPU cho hệ điều hành, để máy vẫn dùng được trong lúc chạy
    with Pool(max(1, (os.cpu_count() or 2) - 1)) as pool:
        for n in names:
            t = time.time()
            print('Đang chạy kịch bản %s (%d lần chạy)...' % (n, len(specs(n))), flush=True)
            # chạy cấu hình chậm (BBR) trước để cân bằng tải
            sp = sorted(specs(n), key=lambda d: d['alg'] != 'bbr')
            rows = pool.map(job, sp, chunksize=1)
            save(rows, os.path.join(OUT, '%s.csv' % n))
            print('  xong %-8s: %4d lần chạy, %.0f s' % (n, len(rows), time.time() - t), flush=True)
