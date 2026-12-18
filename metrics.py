"""Các chỉ số đánh giá hiệu năng (mục 3.4)."""
import numpy as np
from sim import PKT_BITS


def inst_throughput(res, win=0.1):
    """R(t) theo (3.18): dữ liệu nhận trong mỗi cửa sổ 100 ms (Mbps)."""
    d, k = res['log'][:, 3], int(round(win / res['dt']))
    return np.diff(d[::k]) * PKT_BITS / win / 1e6


def mean_throughput(res, t_from=0.0):
    """Thông lượng trung bình (3.19) (Mbps)."""
    d, dt = res['log'][:, 3], res['dt']
    i = int(t_from / dt)
    return (d[-1] - d[i]) * PKT_BITS / (len(d) * dt - t_from) / 1e6


def utilization(res, t_from=0.0):
    """Tỷ lệ tận dụng băng thông (3.21)."""
    tr, dt = res['trace'], res['dt']
    ts = np.arange(t_from, len(res['log']) * dt, 0.01)
    c_bar = np.mean([tr.capacity(t) for t in ts]) / 1e6
    return mean_throughput(res, t_from) / c_bar


def cwnd_metrics(res, d1=0.1, span=5.0, t_from=10.0):
    """sigma_W (3.15); độ sụt rho (3.16); thời gian hồi phục (3.17)."""
    w, dt = res['log'][:, 0], res['dt']
    sigma = w[int(t_from / dt):].std()
    drops, recs = [], []
    for m in res['trace'].marks:
        i = int((m - d1) / dt)
        seg, pre = w[i:i + int(span / dt)], w[i]
        j = seg.argmin()
        drops.append(1 - seg[j] / pre)
        ok = np.nonzero(seg[j:] >= 0.9 * pre)[0]
        recs.append(ok[0] * dt if len(ok) else np.nan)
    return sigma, float(np.mean(drops)), float(np.nanmean(recs))
