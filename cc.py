"""Bộ điều khiển nghẽn: CUBIC, BBR và lớp Freeze (mục 3.3)."""
from collections import deque


class Cubic:
    C, BETA = 0.4, 0.7  # RFC 9438 [21]

    def __init__(self):
        self.cwnd, self.ssthresh = 10.0, float('inf')
        self.w_max, self.k, self.epoch, self.w_est = 0.0, 0.0, None, 0.0
        self.srtt = 0.1

    def on_ack(self, now, n, rtt, rate=None, inflight=0):
        self.srtt = 0.875 * self.srtt + 0.125 * rtt
        if self.cwnd < self.ssthresh:  # slow start
            self.cwnd += n
            return
        if self.epoch is None:  # bắt đầu epoch mới
            self.epoch = now
            self.w_max = max(self.w_max, self.cwnd)
            self.k = ((self.w_max - self.cwnd) / self.C) ** (1 / 3)  # (3.11)
            self.w_est = self.cwnd
        t = now - self.epoch + self.srtt
        w_cubic = self.C * (t - self.k) ** 3 + self.w_max  # (2.19)
        alpha = 3 * (1 - self.BETA) / (1 + self.BETA)  # (2.21)
        self.w_est += alpha * n / self.cwnd
        target = min(max(w_cubic, self.cwnd + 1e-3), 1.5 * self.cwnd)
        inc = n * (target - self.cwnd) / self.cwnd  # (3.12)
        if w_cubic < self.w_est:  # vùng Reno-friendly
            self.cwnd = max(self.cwnd + inc, self.w_est)
        else:
            self.cwnd += inc

    def on_loss(self, now, n):
        if self.cwnd < self.w_max:  # fast convergence
            self.w_max = self.cwnd * (1 + self.BETA) / 2
        else:
            self.w_max = self.cwnd
        self.cwnd = self.ssthresh = max(2.0, self.cwnd * self.BETA)
        self.epoch = None

    def pacing_rate(self):  # gói/s
        ratio = 2.0 if self.cwnd < self.ssthresh else 1.2
        return ratio * self.cwnd / self.srtt


class BBR:
    HIGH_GAIN = 2.89  # 2/ln2 [3]
    PROBE_GAINS = (1.25, 0.75, 1, 1, 1, 1, 1, 1)

    def __init__(self):
        self.state, self.rt_prop, self.rt_stamp = 'STARTUP', 0.1, 0.0
        self.bw_win = deque()  # (thời điểm, mẫu)
        self.btl_bw, self.full_bw, self.full_cnt = 1e3, 0.0, 0
        self.pacing_gain = self.cwnd_gain = self.HIGH_GAIN
        self.cwnd, self.cycle_idx, self.cycle_t = 10.0, 0, 0.0
        self.round_t, self.probe_end = 0.0, None

    def _update_model(self, now, rtt, rate):
        if rate:  # max trong 10 RTT
            self.bw_win.append((now, rate))
            while now - self.bw_win[0][0] > 10 * self.rt_prop:
                self.bw_win.popleft()
            self.btl_bw = max(b for _, b in self.bw_win)  # (2.29)
        expired = now - self.rt_stamp > 10.0
        if rtt < self.rt_prop or expired:  # min trong 10 s
            self.rt_prop, self.rt_stamp = rtt, now  # (2.29)
            if expired and self.state != 'PROBE_RTT':
                self.state, self.probe_end = 'PROBE_RTT', now + 0.2

    def _next_state(self, now, inflight, bdp):
        if self.state == 'STARTUP' and now - self.round_t >= self.rt_prop:
            self.round_t = now  # mỗi vòng RTT
            grew = self.btl_bw >= 1.25 * self.full_bw
            self.full_bw, self.full_cnt = (
                (self.btl_bw, 0) if grew else (self.full_bw, self.full_cnt + 1))
            if self.full_cnt >= 3:  # băng thông đã đầy
                self.state, self.pacing_gain = 'DRAIN', 1 / self.HIGH_GAIN
        elif self.state == 'DRAIN' and inflight <= bdp:
            self._enter_probe_bw(now)
        elif self.state == 'PROBE_BW' and now - self.cycle_t >= self.rt_prop:
            self.cycle_idx = (self.cycle_idx + 1) % 8
            self.cycle_t = now
            self.pacing_gain = self.PROBE_GAINS[self.cycle_idx]
        elif self.state == 'PROBE_RTT' and now >= self.probe_end:
            self._enter_probe_bw(now)

    def _enter_probe_bw(self, now):
        self.state, self.cycle_t = 'PROBE_BW', now
        self.pacing_gain, self.cwnd_gain = 1.0, 2.0

    def on_ack(self, now, n, rtt, rate=None, inflight=0):
        self._update_model(now, rtt, rate)
        bdp = self.btl_bw * self.rt_prop
        self._next_state(now, inflight, bdp)
        if self.state == 'PROBE_RTT':
            self.pacing_gain, self.cwnd = 1.0, 4.0
        else:
            self.cwnd = max(4.0, self.cwnd_gain * bdp)  # (2.31)

    def on_loss(self, now, n):  # BBR không giảm cwnd
        pass

    def pacing_rate(self):
        return self.pacing_gain * self.btl_bw  # (2.31)


class Freeze:
    """Bỏ qua ACK và mất gói trong [t_k + eps - d1, t_k + eps + d2]."""

    def __init__(self, cc, marks, d1=0.1, d2=0.3, err=0.0):
        self.cc = cc
        self.win = [(m + err - d1, m + err + d2) for m in marks]  # (2.33)

    def frozen(self, now):
        return any(a <= now <= b for a, b in self.win)

    def on_ack(self, now, n, rtt, rate=None, inflight=0):
        if not self.frozen(now):
            self.cc.on_ack(now, n, rtt, rate, inflight)

    def on_loss(self, now, n):
        if not self.frozen(now):
            self.cc.on_loss(now, n)

    @property
    def cwnd(self):
        return self.cc.cwnd

    def pacing_rate(self):
        return self.cc.pacing_rate()
