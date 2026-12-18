"""Tạo hình và bảng số liệu cho Chương 4 từ thư mục results/.

Cách dùng: python make_figures.py   (chạy sau experiments.py)
Đầu ra: figures/*.png và tables/*.csv, tables/*.md
"""
import os
from multiprocessing import Pool

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from stats_lite import t_ppf, ttest_rel_p

from sim import run, PKT_BITS
from trace import StarlinkTrace
from metrics import inst_throughput
from experiments import CongestedTrace, CONFIGS, label, SEEDS, T_FROM

RES, FIG, TAB = 'results', 'figures', 'tables'
CFG = ['CUBIC', 'CUBIC+Freeze', 'BBR', 'BBR+Freeze']
COL = {'CUBIC': '#257de0', 'CUBIC+Freeze': '#00b894', 'BBR': '#ec4647', 'BBR+Freeze': '#f2a600'}
LS = {'CUBIC': '-', 'CUBIC+Freeze': '--', 'BBR': '-', 'BBR+Freeze': '--'}
GRID = dict(color='#dddddd', lw=0.6)
plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.edgecolor': '#666666', 'savefig.dpi': 200, 'lines.linewidth': 1.2,
                     'legend.frameon': False})


def marks_lines(ax, marks, lo=0, hi=1e9):
    for m in marks:
        if lo <= m <= hi:
            ax.axvline(m, color='#999999', lw=0.6, ls=':', zorder=0)


def top_legend(fig, handles, top=0.95):
    """Chú thích chung đặt phía trên các đồ thị con."""
    fig.legend(handles=handles, loc='upper center', ncol=len(handles), bbox_to_anchor=(0.5, 1.0),
               fontsize=9, handlelength=2.2)
    fig.tight_layout(rect=(0, 0, 1, top))


def h_line(c, lab=None):
    return plt.Line2D([], [], color=COL.get(c, c), ls=LS.get(c, '-'), label=lab or c)


def ci95(x):
    x = np.asarray(x, float)
    x = x[~np.isnan(x)]
    if len(x) < 2:
        return np.nan
    return t_ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))


def fmt(m, c, d=2):
    return ('%.' + str(d) + 'f ± %.' + str(d) + 'f') % (m, c)


def to_md(df, path):
    cols = list(df.columns)
    lines = ['| ' + ' | '.join(map(str, cols)) + ' |', '|' + '---|' * len(cols)]
    for _, r in df.iterrows():
        lines.append('| ' + ' | '.join(str(r[c]) for c in cols) + ' |')
    open(path, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')


def save_tab(df, name):
    df.to_csv(os.path.join(TAB, name + '.csv'), index=False, encoding='utf-8-sig')
    to_md(df, os.path.join(TAB, name + '.md'))


def paired_gain(df, base, frz, key='R_bar', by=None):
    a = df[df.cfg == base].set_index('seed')[key]
    b = df[df.cfg == frz].set_index('seed')[key]
    g = 100 * (b - a) / a
    p = ttest_rel_p(b, a) if len(g) > 1 else np.nan
    return g, p


# ---------------------------------------------------------------- bảng
def table_validate():
    v = pd.read_csv(os.path.join(RES, 'validate.csv'), encoding='utf-8-sig')
    wq = 1500 * PKT_BITS / 120e6 * 1e3
    rows = []
    for _, r in v.iterrows():
        rows.append({'Thuật toán': r.cfg, 'Kịch bản': r.tag, 'R̄ (Mbps)': round(r.R_bar, 2),
                     'U (%)': round(r.U, 2), 'RTT trung bình (ms)': round(r.rtt_mean, 1),
                     'RTT P95 (ms)': round(r.rtt_p95, 1), 'Gói mất ở hàng đợi': int(r.drops_q),
                     'Gói mất nền': int(r.drops_bg)})
    save_tab(pd.DataFrame(rows), 'T4_1_kiem_tra_mo_hinh')
    # băng thông trung bình chuỗi vết so với (3.6)
    cb = []
    for s in SEEDS:
        tr = StarlinkTrace(seed=s)
        ts = np.arange(0, 120, 0.001)
        cb.append(np.mean([tr.capacity(t) for t in ts]) / 1e6)
    theo = 120 * (1 - (0.115 + 0.3) / 15)
    d = pd.DataFrame([{'Đại lượng': 'C̄ của chuỗi vết, trung bình 30 seed (Mbps)',
                       'Mô phỏng': fmt(np.mean(cb), ci95(cb)), 'Lý thuyết (3.6)': round(theo, 1)},
                      {'Đại lượng': 'w_q,max tại C = 120 Mbps, RTT_base = 45 ms (ms)',
                       'Mô phỏng': '%.1f (RTT cực đại - RTT_base)' % (
                           v[(v.cfg == 'CUBIC') & (v.tag == 'const120_pbg0')].rtt_p95.iloc[0] - 45),
                       'Lý thuyết (3.9)': round(wq, 1)}])
    save_tab(d, 'T4_1b_doi_chieu_ly_thuyet')
    return np.mean(cb), theo


def table_main():
    m = pd.read_csv(os.path.join(RES, 'main.csv'), encoding='utf-8-sig')
    keys = [('R_bar', 'R̄ (Mbps)', 2), ('U', 'U (%)', 2), ('sigma_W', 'σ_W (gói)', 1),
            ('rho', 'ρ̄', 3), ('T_rec', 'T̄_rec (s)', 3), ('rtt_mean', 'RTT TB (ms)', 1),
            ('rtt_p95', 'RTT P95 (ms)', 1), ('drops_q', 'Mất ở hàng đợi (gói)', 1),
            ('drops_bg', 'Mất nền (gói)', 1), ('cuts', 'Số lần giảm CWND', 1),
            ('cuts_near', 'Giảm CWND quanh mốc', 1)]
    rows = []
    for c in CFG:
        d = m[m.cfg == c]
        r = {'Cấu hình': c}
        for k, n, dd in keys:
            r[n] = '-' if d[k].isna().all() else fmt(d[k].mean(), ci95(d[k]), dd)
        rows.append(r)
    save_tab(pd.DataFrame(rows), 'T4_2_ket_qua_30_seed')
    g_rows = []
    for alg in ('CUBIC', 'BBR'):
        for key, nm in (('R_bar', 'thông lượng R̄'), ('U', 'tỷ lệ tận dụng U')):
            g, p = paired_gain(m, alg, alg + '+Freeze', key)
            g_rows.append({'Thuật toán': alg, 'Chỉ số': nm, 'Ḡ (%)': round(g.mean(), 2),
                           'CI 95% (%)': '[%.2f; %.2f]' % (g.mean() - ci95(g), g.mean() + ci95(g)),
                           'Min; max (%)': '%.2f; %.2f' % (g.min(), g.max()),
                           'Số seed G > 0': '%d/%d' % ((g > 0).sum(), len(g)),
                           'p (t-test cặp)': '%.2g' % p})
    save_tab(pd.DataFrame(g_rows), 'T4_3_muc_cai_thien_freeze')
    return m


def table_fct():
    f = pd.read_csv(os.path.join(RES, 'fct.csv'), encoding='utf-8-sig')
    rows = []
    for S in (50, 200):
        for c in CFG:
            d = f[(f.S_MB == S) & (f.cfg == c)].FCT
            rows.append({'Kích thước tệp': '%d MB' % S, 'Cấu hình': c,
                         'FCT TB (s)': fmt(d.mean(), ci95(d)), 'Trung vị (s)': round(d.median(), 2),
                         'P95 (s)': round(np.percentile(d, 95), 2), 'Max (s)': round(d.max(), 2),
                         'Số lần chưa xong': int(d.isna().sum())})
        for alg in ('CUBIC', 'BBR'):
            a = f[(f.S_MB == S) & (f.cfg == alg)].set_index('seed').FCT
            b = f[(f.S_MB == S) & (f.cfg == alg + '+Freeze')].set_index('seed').FCT
            g = 100 * (b - a) / a
            rows.append({'Kích thước tệp': '%d MB' % S, 'Cấu hình': alg + ': ΔFCT Freeze so với gốc',
                         'FCT TB (s)': fmt(g.mean(), ci95(g)) + ' %',
                         'Trung vị (s)': '%.2f %%' % g.median(), 'P95 (s)': '',
                         'Max (s)': '', 'Số lần chưa xong': ''})
    save_tab(pd.DataFrame(rows), 'T4_4_fct')
    return f


def sens(m, name, xname, base_tag, base_x):
    s = pd.read_csv(os.path.join(RES, name + '.csv'), encoding='utf-8-sig')
    rows = []
    for alg in ('CUBIC', 'BBR'):
        b = m[m.cfg == alg].set_index('seed').R_bar
        f0 = m[m.cfg == alg + '+Freeze'].set_index('seed').R_bar
        pts = [(base_x, f0)]
        for t, d in s[s.cfg == alg + '+Freeze'].groupby('tag'):
            pts.append((float(t), d.set_index('seed').R_bar))
        for x, fr in sorted(pts, key=lambda z: z[0]):
            g = 100 * (fr - b) / b
            rows.append({'Thuật toán': alg, xname: x, 'R̄ Freeze (Mbps)': round(fr.mean(), 2),
                         'Ḡ (%)': round(g.mean(), 2), 'CI95 (%)': round(ci95(g), 2)})
    return pd.DataFrame(rows)


def table_pbg(m):
    s = pd.read_csv(os.path.join(RES, 'pbg.csv'), encoding='utf-8-sig')
    s = pd.concat([s, m.assign(tag=3e-4)])
    rows = []
    for p, d in s.groupby('tag'):
        for alg in ('CUBIC', 'BBR'):
            g, pv = paired_gain(d, alg, alg + '+Freeze')
            rows.append({'p_bg': '%g' % p, 'Thuật toán': alg,
                         'R̄ gốc (Mbps)': fmt(d[d.cfg == alg].R_bar.mean(), ci95(d[d.cfg == alg].R_bar)),
                         'R̄ Freeze (Mbps)': fmt(d[d.cfg == alg + '+Freeze'].R_bar.mean(),
                                                ci95(d[d.cfg == alg + '+Freeze'].R_bar)),
                         'U gốc (%)': round(d[d.cfg == alg].U.mean(), 1),
                         'Ḡ (%)': fmt(g.mean(), ci95(g)), 'Số seed G > 0': '%d/%d' % ((g > 0).sum(), len(g)),
                         'Giảm CWND quanh mốc (gốc)': round(d[d.cfg == alg].cuts_near.mean(), 1)
                         if alg == 'CUBIC' else '-',
                         'Mất ở hàng đợi quanh mốc (gốc; Freeze)': '%.0f; %.0f' % (
                             d[d.cfg == alg].drops_q_near.mean(), d[d.cfg == alg + '+Freeze'].drops_q_near.mean())})
    df = pd.DataFrame(rows)
    save_tab(df, 'T4_7_do_nhay_pbg')
    return s


def table_genuine():
    s = pd.read_csv(os.path.join(RES, 'genuine.csv'), encoding='utf-8-sig')
    rows = []
    for (tc, p), _ in s.groupby(['tc', 'p_bg'], sort=False):
        for c in CFG:
            d = s[(s.tc == tc) & (s.p_bg == p) & (s.cfg == c)]
            rows.append({'p_bg': '%g' % p,
                         'Thời điểm nghẽn': '%g s (%s)' % (tc, 'trùng mốc' if tc == 42 else 'ngoài mốc'),
                         'Cấu hình': c, 'Gói mất trong 8 s (gói)': fmt(d.drops_event.mean(), ci95(d.drops_event), 0),
                         'RTT cực đại (ms)': fmt(d.rtt_max_event.mean(), ci95(d.rtt_max_event), 0),
                         'Q cực đại (gói)': fmt(d.q_max_event.mean(), ci95(d.q_max_event), 0),
                         'R̄ 120 s (Mbps)': fmt(d.R_bar.mean(), ci95(d.R_bar))})
    save_tab(pd.DataFrame(rows), 'T4_8_nghen_thuc_su')
    return s


# ---------------------------------------------------------------- hình
def fig_timeseries():
    R = {label(a, f): run(a, f, seed=1) for a, f in CONFIGS}
    marks = R['CUBIC']['trace'].marks
    t = np.arange(120000) * 1e-3
    # H4_1: CWND(t)
    fig, ax = plt.subplots(2, 1, figsize=(9, 5.2), sharex=True)
    for i, pair in enumerate((('CUBIC', 'CUBIC+Freeze'), ('BBR', 'BBR+Freeze'))):
        for c in pair:
            ax[i].plot(t[::10], R[c]['log'][::10, 0], color=COL[c], ls=LS[c], label=c, lw=1.0)
        marks_lines(ax[i], marks)
        ax[i].set_ylabel('CWND (gói)')
        ax[i].legend(loc='lower right', bbox_to_anchor=(1, 1), ncol=2)
        ax[i].grid(axis='y', **GRID)
    pk = R['CUBIC']['log'][:, 0].max()
    ax[0].set_ylim(0, 220)
    ax[0].annotate('slow start: CWND đỉnh ≈ %.0f gói (ngoài trục)' % pk, xy=(0.6, 220), xytext=(14, 195),
                   fontsize=8.5, color='#666666', arrowprops=dict(arrowstyle='->', color='#999999'))
    ax[1].set_xlabel('Thời gian t (s)')
    ax[0].set_title('(a) CUBIC', loc='left', fontsize=10)
    ax[1].set_title('(b) BBR', loc='left', fontsize=10)
    fig.tight_layout(); fig.savefig(os.path.join(FIG, 'H4_1_cwnd_seed1.png')); plt.close(fig)
    # H4_4: R(t) và C(t)
    tr = R['CUBIC']['trace']
    tc = np.arange(0.05, 120, 0.1)
    cap = np.array([np.mean([tr.capacity(x) for x in np.arange(s - 0.05, s + 0.05, 0.001)]) for s in tc]) / 1e6
    fig, ax = plt.subplots(4, 1, figsize=(9, 8), sharex=True, sharey=True)
    for i, c in enumerate(CFG):
        r = inst_throughput(R[c])
        ax[i].plot(tc, cap, color='#999999', lw=0.9)
        ax[i].plot(np.arange(1, len(r) + 1) * 0.1 - 0.05, r, color=COL[c], lw=0.9)
        marks_lines(ax[i], marks)
        ax[i].set_title('(%s) %s' % ('abcd'[i], c), loc='left', fontsize=10)
        ax[i].set_ylabel('Mbps'); ax[i].set_ylim(0, 195); ax[i].grid(axis='y', **GRID)
    ax[-1].set_xlabel('Thời gian t (s)')
    top_legend(fig, [h_line('#999999', 'C(t)')] + [plt.Line2D([], [], color=COL[c], label='R(t) ' + c)
                                                    for c in CFG], top=0.965)
    fig.savefig(os.path.join(FIG, 'H4_4_thong_luong_seed1.png')); plt.close(fig)
    return R


def fig_zoom_cubic():
    """H4_2: CUBIC quanh mốc 42 s, p_bg mặc định và p_bg = 0."""
    m0 = 42.0
    fig, ax = plt.subplots(4, 2, figsize=(10, 8), sharex=True)
    for j, p in enumerate((3e-4, 0.0)):
        for f in (False, True):
            c = label('cubic', f)
            r = run('cubic', f, seed=1, p_bg=p)
            L = r['log']; t = np.arange(len(L)) * 1e-3
            a, b = int((m0 - 2) * 1000), int((m0 + 6) * 1000)
            ax[0, j].plot(t[a:b], L[a:b, 0], color=COL[c], ls=LS[c])
            ax[1, j].plot(t[a:b], L[a:b, 4] * 1e3, color=COL[c], ls=LS[c])
            ax[2, j].plot(t[a:b], L[a:b, 2], color=COL[c], ls=LS[c])
            th = inst_throughput(r)
            tt = np.arange(1, len(th) + 1) * 0.1 - 0.05
            k = (tt >= m0 - 2) & (tt <= m0 + 6)
            ax[3, j].plot(tt[k], th[k], color=COL[c], ls=LS[c])
            dtq = r['drop_t']; dd = dtq[(dtq >= m0 - 2) & (dtq <= m0 + 6)]
            if f is False and len(dd):
                ax[2, j].plot(dd, np.full(len(dd), 1500), '|', color='#191919', ms=9, mew=1.2)
                ax[2, j].annotate('%d gói bị loại (drop-front), CUBIC' % len(dd), xy=(dd.mean() + 0.05, 1500),
                                  xytext=(43.0, 1280), fontsize=8.5, color='#666666',
                                  arrowprops=dict(arrowstyle='->', color='#999999'))
        for i in range(4):
            ax[i, j].axvspan(m0 - 0.1, m0 + 0.3, color='#cccccc', alpha=0.4, lw=0)
            ax[i, j].axvline(m0, color='#999999', lw=0.6, ls=':')
            ax[i, j].grid(axis='y', **GRID)
        ax[0, j].set_title('(%s) p_bg = %s' % ('ab'[j], '3×10⁻⁴' if p else '0'), loc='left', fontsize=10)
        ax[3, j].set_xlabel('Thời gian t (s)')
    for i, n in enumerate(('CWND (gói)', 'RTT (ms)', 'Q (gói)', 'R(t) (Mbps)')):
        ax[i, 0].set_ylabel(n)
    top_legend(fig, [h_line('CUBIC'), h_line('CUBIC+Freeze'),
                     Patch(facecolor='#cccccc', alpha=0.4, label='Khoảng đóng băng')], top=0.955)
    fig.savefig(os.path.join(FIG, 'H4_2_cubic_quanh_moc_42s.png')); plt.close(fig)


def fig_zoom_bbr():
    """H4_3: BBR quanh mốc 12 s (seed 28): BtlBw ước lượng, CWND, R(t)."""
    import cc
    rec = {}
    orig_ack, orig_init = cc.BBR.on_ack, cc.BBR.__init__
    tag = [None]

    def ack(self, now, n, rtt, rate=None, inflight=0):
        orig_ack(self, now, n, rtt, rate, inflight)
        rec.setdefault(self._tag, []).append((now, self.btl_bw * PKT_BITS / 1e6, self.cwnd))

    def init(self):
        orig_init(self); self._tag = tag[0]
    cc.BBR.on_ack, cc.BBR.__init__ = ack, init
    out = {}
    for f in (False, True):
        tag[0] = f
        out[f] = run('bbr', f, seed=28)
    cc.BBR.on_ack, cc.BBR.__init__ = orig_ack, orig_init
    m0, lo, hi = 12.0, 11.5, 14.0
    fig, ax = plt.subplots(3, 1, figsize=(8, 6.5), sharex=True)
    tr = out[False]['trace']
    tt = np.arange(lo, hi, 0.001)
    ax[0].plot(tt, [tr.capacity(x) / 1e6 for x in tt], color='#999999')
    for f in (False, True):
        c = label('bbr', f)
        a = np.array(rec[f]); k = (a[:, 0] >= lo) & (a[:, 0] <= hi)
        ax[0].step(a[k, 0], a[k, 1], where='post', color=COL[c], ls=LS[c])
        L = out[f]['log']; t = np.arange(len(L)) * 1e-3; s = slice(int(lo * 1000), int(hi * 1000))
        ax[1].plot(t[s], L[s, 0], color=COL[c], ls=LS[c])
        th = inst_throughput(out[f]); t2 = np.arange(1, len(th) + 1) * 0.1 - 0.05
        k2 = (t2 >= lo) & (t2 <= hi)
        ax[2].plot(t2[k2], th[k2], color=COL[c], ls=LS[c], marker='o', ms=3)
    for i in range(3):
        ax[i].axvspan(m0 - 0.1, m0 + 0.3, color='#cccccc', alpha=0.4, lw=0)
        ax[i].axvline(m0, color='#999999', lw=0.6, ls=':'); ax[i].grid(axis='y', **GRID)
    ax[0].set_ylabel('C(t), BtlBw ước lượng\n(Mbps)'); ax[1].set_ylabel('CWND (gói)')
    ax[2].set_ylabel('R(t) (Mbps)'); ax[2].set_xlabel('Thời gian t (s)')
    top_legend(fig, [h_line('#999999', 'C(t)'), h_line('BBR'), h_line('BBR+Freeze'),
                     Patch(facecolor='#cccccc', alpha=0.4, label='Khoảng đóng băng')], top=0.95)
    fig.savefig(os.path.join(FIG, 'H4_3_bbr_quanh_moc_12s_seed28.png')); plt.close(fig)


def _thr(args):
    a, f, s = args
    r = run(a, f, seed=s)
    return label(a, f), s, inst_throughput(r)[int(T_FROM / 0.1):]


def fig_cdf_and_bars(m):
    with Pool(max(1, (os.cpu_count() or 2) - 1)) as p:
        out = p.map(_thr, [(a, f, s) for a, f in CONFIGS for s in SEEDS], chunksize=1)
    fig, ax = plt.subplots(figsize=(7, 4.2))
    rows = []
    for c in CFG:
        x = np.sort(np.concatenate([o[2] for o in out if o[0] == c]))
        ax.plot(x, np.arange(1, len(x) + 1) / len(x), color=COL[c], ls=LS[c], label=c)
        rows.append({'Cấu hình': c, 'P5 (Mbps)': round(np.percentile(x, 5), 1),
                     'P25': round(np.percentile(x, 25), 1), 'Trung vị': round(np.median(x), 1),
                     'P75': round(np.percentile(x, 75), 1), 'P95': round(np.percentile(x, 95), 1),
                     'Tỷ lệ mẫu R(t) < 10 Mbps (%)': round(100 * np.mean(x < 10), 2)})
    save_tab(pd.DataFrame(rows), 'T4_5_phan_vi_thong_luong_tuc_thoi')
    ax.set_xlabel('Thông lượng tức thời R(t) (Mbps), cửa sổ 100 ms')
    ax.set_ylabel('CDF'); ax.grid(**GRID); ax.legend(loc='lower right')
    fig.tight_layout(); fig.savefig(os.path.join(FIG, 'H4_5_cdf_thong_luong.png')); plt.close(fig)
    # H4_7: R̄ và U theo cấu hình (trung bình ± CI95)
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.6))
    for j, (k, n) in enumerate((('R_bar', 'R̄ (Mbps)'), ('U', 'U (%)'))):
        mu = [m[m.cfg == c][k].mean() for c in CFG]
        ci = [ci95(m[m.cfg == c][k]) for c in CFG]
        ax[j].bar(range(4), mu, yerr=ci, color=[COL[c] for c in CFG], width=0.6, capsize=4,
                  edgecolor='white', linewidth=2)
        for i, v in enumerate(mu):
            ax[j].text(i, v + max(mu) * 0.02 + ci[i], '%.1f' % v, ha='center', fontsize=9)
        ax[j].set_xticks(range(4)); ax[j].set_xticklabels(CFG, fontsize=8.5)
        ax[j].set_ylabel(n); ax[j].grid(axis='y', **GRID); ax[j].set_axisbelow(True)
    fig.tight_layout(); fig.savefig(os.path.join(FIG, 'H4_7_thong_luong_trung_binh.png')); plt.close(fig)


def fig_fct(f):
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.8))
    for j, S in enumerate((50, 200)):
        data = [f[(f.S_MB == S) & (f.cfg == c)].FCT.dropna().values for c in CFG]
        bp = ax[j].boxplot(data, widths=0.55, patch_artist=True, showfliers=True)
        for pa, c in zip(bp['boxes'], CFG):
            pa.set_facecolor(COL[c]); pa.set_alpha(0.75); pa.set_edgecolor('#444444')
        for md in bp['medians']:
            md.set_color('#191919')
        ax[j].set_xticks(range(1, 5)); ax[j].set_xticklabels(CFG, fontsize=8.5)
        ax[j].set_title('(%s) S = %d MB' % ('ab'[j], S), loc='left', fontsize=10)
        ax[j].set_ylabel('FCT (s)'); ax[j].set_yscale('log'); ax[j].grid(axis='y', which='both', **GRID)
    fig.tight_layout(); fig.savefig(os.path.join(FIG, 'H4_6_fct.png')); plt.close(fig)


def fig_sens(df, xname, xlabel, fname, zero_line=True):
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    for alg, c in (('CUBIC', 'CUBIC+Freeze'), ('BBR', 'BBR+Freeze')):
        d = df[df['Thuật toán'] == alg]
        ax.errorbar(d[xname], d['Ḡ (%)'], yerr=d['CI95 (%)'], color=COL[c], marker='o', ms=5,
                    capsize=3, label=alg + ': Freeze so với gốc')
    if zero_line:
        ax.axhline(0, color='#666666', lw=0.8)
    ax.set_xlabel(xlabel); ax.set_ylabel('Mức thay đổi thông lượng Ḡ (%)')
    ax.grid(**GRID); ax.legend()
    fig.tight_layout(); fig.savefig(os.path.join(FIG, fname)); plt.close(fig)


def fig_pbg(s):
    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    ps = sorted(s.tag.unique())
    xs = [max(p, 3e-5) for p in ps]
    for c in CFG:
        mu = [s[(s.tag == p) & (s.cfg == c)].U.mean() for p in ps]
        ci = [ci95(s[(s.tag == p) & (s.cfg == c)].U) for p in ps]
        ax.errorbar(xs, mu, yerr=ci, color=COL[c], ls=LS[c], marker='o', ms=5, capsize=3, label=c)
    ax.set_xscale('log'); ax.set_xticks(xs); ax.set_xticklabels(['0'] + ['%g' % p for p in ps[1:]])
    ax.set_xlabel('Xác suất mất gói nền p_bg'); ax.set_ylabel('Tỷ lệ tận dụng băng thông U (%)')
    ax.grid(**GRID); ax.legend()
    fig.tight_layout(); fig.savefig(os.path.join(FIG, 'H4_10_do_nhay_pbg.png')); plt.close(fig)


def fig_genuine():
    tc, lo, hi = 42.0, 40.0, 50.0
    fig, ax = plt.subplots(2, 3, figsize=(13, 5.5), sharex=True)
    for j, (alg, p) in enumerate((('cubic', 3e-4), ('cubic', 0.0), ('bbr', 3e-4))):
        for f in (False, True):
            c = label(alg, f)
            tr = CongestedTrace(StarlinkTrace(seed=1, p_bg=p), tc)
            r = run(alg, f, seed=1, trace=tr)
            L = r['log']; t = np.arange(len(L)) * 1e-3; s = slice(int(lo * 1000), int(hi * 1000))
            ax[0, j].plot(t[s], L[s, 2], color=COL[c], ls=LS[c])
            ax[1, j].plot(t[s], L[s, 4] * 1e3, color=COL[c], ls=LS[c])
        for i in range(2):
            ax[i, j].axvspan(tc, tc + 5, color='#f2a600', alpha=0.12, lw=0)
            ax[i, j].axvspan(tc - 0.1, tc + 0.3, color='#999999', alpha=0.35, lw=0)
            ax[i, j].grid(axis='y', **GRID)
        ax[0, j].set_title('(%s) %s, p_bg = %s' % ('abc'[j], alg.upper(), '3×10⁻⁴' if p else '0'),
                           loc='left', fontsize=10)
        ax[1, j].set_xlabel('Thời gian t (s)')
    ax[0, 0].set_ylabel('Q (gói)'); ax[1, 0].set_ylabel('RTT (ms)')
    top_legend(fig, [h_line(c) for c in CFG] + [Patch(facecolor='#999999', alpha=0.35, label='Khoảng đóng băng'),
                                               Patch(facecolor='#f2a600', alpha=0.12, label='Nghẽn thực sự (5 s)')],
               top=0.92)
    fig.savefig(os.path.join(FIG, 'H4_11_nghen_thuc_su_seed1.png')); plt.close(fig)


if __name__ == '__main__':
    for d in (FIG, TAB):
        os.makedirs(d, exist_ok=True)
    have = lambda n: os.path.exists(os.path.join(RES, n + '.csv'))
    if not have('main'):
        raise SystemExit('Chưa có results/main.csv: hãy chạy experiments.py trước.')
    print('Đang vẽ hình và lập bảng...', flush=True)
    if have('validate'):
        table_validate()
    m = table_main()
    fig_timeseries(); fig_zoom_cubic(); fig_zoom_bbr(); fig_cdf_and_bars(m)
    if have('fct'):
        fig_fct(table_fct())
    if have('eps'):
        e = sens(m, 'eps', 'ε (ms)', '0', 0.0); save_tab(e, 'T4_6a_do_nhay_eps')
        fig_sens(e, 'ε (ms)', 'Sai số dự đoán mốc ε (ms)', 'H4_8_do_nhay_eps.png')
    if have('d2'):
        d2 = sens(m, 'd2', 'Δt2 (ms)', '300', 300.0); save_tab(d2, 'T4_6b_do_nhay_dt2')
        fig_sens(d2, 'Δt2 (ms)', 'Độ dài phần sau mốc của khoảng đóng băng Δt2 (ms)', 'H4_9_do_nhay_dt2.png')
    if have('pbg'):
        fig_pbg(table_pbg(m))
    if have('genuine'):
        table_genuine(); fig_genuine()
    print('Xong. Hình ở thư mục figures, bảng ở thư mục tables.')
