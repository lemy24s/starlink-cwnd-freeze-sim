"""Chạy một cấu hình với một seed; tự lưu chuỗi thời gian (CSV) và đồ thị vào demo/.

Cú pháp:  python run_demo.py <cubic|bbr> [freeze] [seed]
Ví dụ:    python run_demo.py bbr freeze 2
Kết quả:  demo/trace_bbr_freeze_seed2.csv, demo/throughput_bbr_freeze_seed2.csv, demo/plot_bbr_freeze_seed2.png
"""
import os
import sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sim import run
from metrics import inst_throughput, mean_throughput, utilization, cwnd_metrics

if __name__ == '__main__':
    alg = sys.argv[1] if len(sys.argv) > 1 else 'bbr'          # cubic | bbr
    freeze = len(sys.argv) > 2 and sys.argv[2] == 'freeze'
    seed = int(sys.argv[-1]) if len(sys.argv) > 2 and sys.argv[-1].isdigit() else 1
    name = '%s%s_seed%d' % (alg, '_freeze' if freeze else '', seed)
    os.makedirs('demo', exist_ok=True)
    res = run(alg, freeze, seed=seed)
    log, dt = res['log'], res['dt']
    t = np.arange(len(log)) * dt
    np.savetxt('demo/trace_%s.csv' % name,
               np.column_stack([t, log[:, 0], log[:, 1], log[:, 2], log[:, 4] * 1e3])[::10],
               delimiter=',', header='t_s,cwnd_pkts,inflight_pkts,queue_pkts,rtt_ms', comments='', fmt='%.4g')
    r = inst_throughput(res)
    tr_ = np.arange(1, len(r) + 1) * 0.1
    np.savetxt('demo/throughput_%s.csv' % name, np.column_stack([tr_, r]),
               delimiter=',', header='t_s,R_mbps', comments='', fmt='%.4g')
    fig, ax = plt.subplots(3, 1, figsize=(10, 7), sharex=True)
    ax[0].plot(t[::10], log[::10, 0]); ax[0].set_ylabel('CWND (gói)')
    ax[1].plot(t[::10], log[::10, 4] * 1e3); ax[1].set_ylabel('RTT (ms)')
    ax[2].plot(tr_, r); ax[2].set_ylabel('R(t) (Mbps)'); ax[2].set_xlabel('t (s)')
    for a in ax:
        for m in res['trace'].marks:
            a.axvline(m, color='r', lw=0.4)                       # các mốc 12, 27, 42, ...
    fig.suptitle(name); fig.tight_layout(); fig.savefig('demo/plot_%s.png' % name, dpi=150)
    sw, rho, trec = cwnd_metrics(res)
    print('Cấu hình: %s' % name)
    print('R_bar = %.1f Mbps, U = %.1f %%  (tính từ t = 10 s)' % (mean_throughput(res, 10.0), 100 * utilization(res, 10.0)))
    print('sigma_W = %.1f gói, rho = %.3f, T_rec = %.3f s' % (sw, rho, trec))
    print('Đã lưu: demo/trace_%s.csv, demo/throughput_%s.csv, demo/plot_%s.png' % (name, name, name))
