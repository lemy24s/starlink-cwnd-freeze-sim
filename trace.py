"""Mô hình kênh trace-driven của liên kết Starlink (mục 3.1)."""
import bisect
import numpy as np


class StarlinkTrace:
    def __init__(self, seed=1, t_sim=120.0, rtt_base=0.045,
                 c_range=(60e6, 180e6), out_range=(0.03, 0.20),
                 t_rec=0.6, p_bg=3e-4, t0=12.0, t_ho=15.0, const_cap=None):
        rng = np.random.default_rng(seed)
        n = int((t_sim - t0) // t_ho) + 1
        self.marks = [t0 + t_ho * k for k in range(n)]  # (3.1)
        self.cap_k = rng.uniform(*c_range, size=n + 1)  # C_k, (3.2)
        self.out_k = rng.uniform(*out_range, size=n)  # d_k, (3.2)
        self.t_rec, self.p_bg, self.rtt_base = t_rec, p_bg, rtt_base
        self.const_cap = const_cap

    def capacity(self, t):
        """C(t) theo (3.3)-(3.4), đơn vị bit/s."""
        if self.const_cap is not None:
            return self.const_cap
        k = bisect.bisect_right(self.marks, t) - 1  # mốc gần nhất
        if k < 0:
            return self.cap_k[0]
        tau = t - self.marks[k]
        if tau < self.out_k[k]:  # gián đoạn
            return 0.0
        ramp = min(1.0, (tau - self.out_k[k]) / self.t_rec)
        return self.cap_k[k + 1] * ramp  # phục hồi tuyến tính
