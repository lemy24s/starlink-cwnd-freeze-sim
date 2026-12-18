"""Bộ mô phỏng hướng sự kiện một luồng, bước thời gian 1 ms (mục 3.2)."""
from collections import deque
import numpy as np
from trace import StarlinkTrace
from cc import Cubic, BBR, Freeze

MSS = 1448
PKT_BITS = MSS * 8  # L trong (3.7)


def run(alg='cubic', freeze=False, seed=1, t_sim=120.0, dt=1e-3,
        queue_pkts=1500, trace=None, size_pkts=None, t0=0.0,
        d1=0.1, d2=0.3, err=0.0, **kw):
    tr = trace or StarlinkTrace(seed=seed, t_sim=t_sim, **kw)
    rng = np.random.default_rng(seed + 1000)
    cc = Cubic() if alg == 'cubic' else BBR()
    if freeze:
        cc = Freeze(cc, tr.marks, d1, d2, err)
    one_way = tr.rtt_base / 2
    fwd, queue, acks = deque(), deque(), deque()
    nxt = inflight = delivered = expected = 0
    recov, credit, serv, t_prev = -1, 0.0, 0.0, 0.0
    steps = int(t_sim / dt)
    log = np.zeros((steps, 5))  # cwnd, inflight, Q, D, RTT
    drops_q = drops_bg = 0
    drop_t = []  # thời điểm loại bỏ gói ở hàng đợi (phục vụ phân tích)
    last_rtt, fct = tr.rtt_base, None
    for i in range(steps):
        now = i * dt
        # 1) ACK đến hạn; khoảng trống số thứ tự = gói bị loại bỏ
        n_ack, rate = 0, None
        while acks and acks[0][0] <= now:
            _, seq, ts, d0, td = acks.popleft()
            if seq > expected:
                nl = seq - expected
                inflight -= nl
                if seq - 1 >= recov:  # một lần giảm cửa sổ mỗi đợt mất gói
                    cc.on_loss(now, nl)
                    recov = nxt
            expected = seq + 1
            inflight -= 1
            delivered += 1
            n_ack += 1
            last_rtt = now - ts  # (3.8)
            if now > td:
                rate = (delivered - d0) / (now - td)  # (3.13)
        if n_ack:
            cc.on_ack(now, n_ack, last_rtt, rate, inflight)
        if size_pkts and fct is None and delivered >= size_pkts:
            fct = now - t0
            break
        # 2) bên gửi: giới hạn bởi cwnd và tốc độ pacing
        credit = min(credit + cc.pacing_rate() * dt, 20.0)
        while now >= t0 and inflight < cc.cwnd and credit >= 1.0:
            fwd.append((now + one_way, nxt, now, delivered, t_prev))
            nxt += 1
            inflight += 1
            credit -= 1.0
        # 3) gói đến nút thắt: mất gói nền, hàng đợi drop-front
        while fwd and fwd[0][0] <= now:
            _, seq, ts, d0, td = fwd.popleft()
            if rng.random() < tr.p_bg:
                drops_bg += 1
                continue
            queue.append((seq, ts, d0, td))
            if len(queue) > queue_pkts:
                queue.popleft()  # drop-front
                drops_q += 1
                drop_t.append(now)
        # 4) phục vụ hàng đợi theo dung lượng C(t)
        serv += tr.capacity(now) * dt
        while queue and serv >= PKT_BITS:
            seq, ts, d0, td = queue.popleft()
            serv -= PKT_BITS
            acks.append((now + one_way, seq, ts, d0, td))
        if not queue:
            serv = min(serv, PKT_BITS)
        t_prev = now
        log[i] = (cc.cwnd, inflight, len(queue), delivered, last_rtt)
    return dict(log=log, trace=tr, dt=dt, fct=fct,
                drops_q=drops_q, drops_bg=drops_bg, sent=nxt,
                drop_t=np.array(drop_t))
