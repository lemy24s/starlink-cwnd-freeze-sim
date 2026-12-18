# Starlink Transport Simulator

Bộ mô phỏng mức thuật toán (bước thời gian 1 ms) dùng để đánh giá các thuật toán điều khiển nghẽn TCP CUBIC, TCP BBR (BBRv1) và cơ chế đóng băng cửa sổ nghẽn (CWND Freeze) trên liên kết Starlink có tái cấu trúc định kỳ 15 s.

Mô hình, tham số và chỉ số đánh giá được trình bày ở Chương 3 của báo cáo; kết quả mô phỏng được dùng cho Chương 4.


## Cấu trúc thư mục

```
sim/
├── trace.py           Mô hình kênh theo chuỗi vết (mục 3.1)
├── cc.py              CUBIC, BBR và lớp Freeze (mục 3.3)
├── sim.py             Vòng lặp mô phỏng 1 ms, hàng đợi drop-front (mục 3.2)
├── metrics.py         Các chỉ số đánh giá (mục 3.4)
├── stats_lite.py      Phân bố Student t: khoảng tin cậy 95%, t-test theo cặp
├── run_demo.py        Chạy một cấu hình với một seed
├── experiments.py     Chạy các kịch bản Chương 4
├── make_figures.py    Tạo bảng và hình từ kết quả
├── chay_chuong4.py    Chạy experiments.py rồi make_figures.py
├── README.md
│
├── demo/              Đầu ra của run_demo.py
├── results/           Số liệu thô, mỗi dòng là một lần chạy
├── tables/            Bảng tổng hợp T4_*.csv, T4_*.md
└── figures/           Hình H4_*.png
```

Các thư mục `demo/`, `results/`, `tables/`, `figures/` được tạo tự động khi chạy.


## Yêu cầu

- Python 3.10 trở lên (đã kiểm tra với Python 3.13)
- numpy
- matplotlib
- pandas


## Cài đặt

Tại thư mục `sim`, mở PowerShell (hoặc terminal trong VS Code) và chạy:

```
py -m venv .venv
.venv/Scripts/python.exe -m pip install numpy matplotlib pandas
```

Trong VS Code, chọn interpreter `.venv/Scripts/python.exe`
(Ctrl+Shift+P → **Python: Select Interpreter**).

Khi terminal đã hiện `(.venv)` ở đầu dòng, có thể dùng `python` thay cho `.venv/Scripts/python.exe` trong các lệnh bên dưới.


## Sử dụng

### Chạy một cấu hình

```
.venv/Scripts/python.exe run_demo.py <cubic|bbr> [freeze] [seed]
```

Ví dụ:

```
.venv/Scripts/python.exe run_demo.py cubic            # CUBIC, seed 1
.venv/Scripts/python.exe run_demo.py bbr freeze       # BBR + Freeze, seed 1
.venv/Scripts/python.exe run_demo.py bbr freeze 2     # BBR + Freeze, seed 2
```

Chương trình in ra R̄, U, σ_W, ρ, T_rec và lưu vào thư mục `demo/`:

- `trace_<cấu hình>.csv`: t, CWND, inflight, độ dài hàng đợi, RTT (mỗi 10 ms)
- `throughput_<cấu hình>.csv`: thông lượng tức thời R(t) (cửa sổ 100 ms)
- `plot_<cấu hình>.png`: đồ thị CWND(t), RTT(t), R(t) và các mốc tái cấu trúc

Cùng cấu hình và cùng seed luôn cho cùng kết quả; tệp của lần chạy sau ghi đè tệp cùng tên.

### Chạy toàn bộ kịch bản Chương 4

```
.venv/Scripts/python.exe chay_chuong4.py          # đầy đủ, 1.804 lần chạy
.venv/Scripts/python.exe chay_chuong4.py nhanh    # chỉ kiểm tra mô hình và kịch bản chính
.venv/Scripts/python.exe make_figures.py          # chỉ tạo lại bảng, hình từ results/
```

Thời gian tham khảo trên laptop 4 lõi:

- Bản đầy đủ: khoảng 48 phút
- Bản `nhanh`: khoảng 5 đến 10 phút
- `make_figures.py`: khoảng 1 đến 3 phút

Bộ mô phỏng chạy song song trên số lõi CPU trừ một lõi.

### Chạy riêng từng kịch bản

```
.venv/Scripts/python.exe experiments.py <tên kịch bản ...>   # chỉ chạy mô phỏng, ghi vào results/
.venv/Scripts/python.exe make_figures.py                     # tạo bảng và hình từ results/
```

Ví dụ:

```
.venv/Scripts/python.exe experiments.py fct           # một kịch bản
.venv/Scripts/python.exe experiments.py main fct      # nhiều kịch bản, cách nhau bằng dấu cách
.venv/Scripts/python.exe make_figures.py
```

- Tên kịch bản: `validate`, `main`, `fct`, `eps`, `d2`, `pbg`, `genuine`.
- `experiments.py` chỉ ghi số liệu vào `results/<tên kịch bản>.csv`, không tạo bảng hay hình. Muốn có bảng và hình thì chạy tiếp `make_figures.py`.
- `make_figures.py` cần có `results/main.csv`, vì các bảng so sánh đều lấy kịch bản `main` làm mốc.
- Kịch bản nào chưa có tệp trong `results/` thì bảng và hình của kịch bản đó được bỏ qua, chương trình không báo lỗi.
- Mỗi lần chạy, `make_figures.py` vẽ lại toàn bộ bảng và hình từ những tệp đang có trong `results/` và ghi đè tệp cũ cùng tên trong `tables/`, `figures/`.
- `chay_chuong4.py` làm gộp hai bước trên cho tất cả kịch bản.

Để chạy lại từ đầu, xóa các thư mục `results/`, `tables/`, `figures/` rồi chạy `chay_chuong4.py`.


## Kịch bản mô phỏng

Bốn cấu hình được so sánh: CUBIC, CUBIC+Freeze, BBR, BBR+Freeze.

Tham số mặc định (Bảng 3.1, 3.2):

- T_sim = 120 s, Δt = 1 ms
- t_0 = 12 s, T_HO = 15 s
- C_k ~ U(60, 180) Mbps, d_k ~ U(30, 200) ms, t_rec = 0,6 s
- p_bg = 3×10⁻⁴, RTT_base = 45 ms
- Q_max = 1.500 gói (drop-front), MSS = 1.448 byte
- Δt_1 = 100 ms, Δt_2 = 300 ms, ε = 0
- n = 30 seed (seed 1 đến 30)

Các kịch bản trong `experiments.py`:

- `validate`: kênh hằng 120 Mbps, p_bg = 0 và 3×10⁻⁴, seed 1 (4 lần chạy)
- `main`: 4 cấu hình × 30 seed, 120 s (120 lần chạy)
- `fct`: tệp 50 MB và 200 MB, thời điểm bắt đầu t_start ~ U(0, 15) s (240 lần chạy)
- `eps`: sai số dự đoán mốc ε ∈ {-200, -100, -50, +50, +100, +200} ms (360 lần chạy)
- `d2`: Δt_2 ∈ {100, 200, 500, 1000} ms (240 lần chạy)
- `pbg`: p_bg ∈ {0; 10⁻⁴; 10⁻³} (360 lần chạy)
- `genuine`: luồng nền chiếm 50% C(t) trong 5 s tại t_c = 42 s hoặc 35 s, p_bg = 3×10⁻⁴ và 0 (480 lần chạy)

Giá trị mặc định (ε = 0, Δt_2 = 300 ms, p_bg = 3×10⁻⁴) lấy từ kịch bản `main`.


## Kết quả đầu ra

### Bảng (`tables/`)

- `T4_1_kiem_tra_mo_hinh`, `T4_1b_doi_chieu_ly_thuyet`: kiểm tra mô hình, đối chiếu với (3.6) và (3.9)
- `T4_2_ket_qua_30_seed`: R̄, U, σ_W, ρ̄, T̄_rec, RTT và số gói mất của 4 cấu hình
- `T4_3_muc_cai_thien_freeze`: mức cải thiện G của Freeze, khoảng tin cậy 95%, p-value
- `T4_4_fct`: thời gian hoàn thành truyền tệp
- `T4_5_phan_vi_thong_luong_tuc_thoi`: phân vị của R(t)
- `T4_6a_do_nhay_eps`, `T4_6b_do_nhay_dt2`, `T4_7_do_nhay_pbg`: phân tích độ nhạy
- `T4_8_nghen_thuc_su`: phản ứng khi có nghẽn thực sự

Mỗi bảng có hai tệp: `.csv` (mở bằng Excel) và `.md`.

### Hình (`figures/`)

- `H4_1`: CWND(t) trong 120 s (seed 1)
- `H4_2`: CUBIC quanh mốc 42 s (seed 1)
- `H4_3`: BBR quanh mốc 12 s (seed 28)
- `H4_4`: thông lượng R(t) và băng thông C(t) (seed 1)
- `H4_5`: CDF của R(t) (30 seed)
- `H4_6`: phân bố FCT
- `H4_7`: R̄ và U trung bình của 4 cấu hình (30 seed)
- `H4_8`, `H4_9`, `H4_10`: độ nhạy theo ε, Δt_2, p_bg
- `H4_11`: hàng đợi và RTT khi có nghẽn thực sự (seed 1)

Các chỉ số R̄, U, σ_W tính từ t_from = 10 s. Khoảng tin cậy 95% theo phân bố Student với n = 30; so sánh có và không có Freeze theo cặp trên cùng seed (3.22).


## Tính tái lập

Mỗi seed xác định toàn bộ chuỗi vết kênh (C_k, d_k) và dãy mất gói nền, nên cùng seed và cùng tham số cho cùng kết quả trên mọi máy. Kết quả có thể lệch ở chữ số thập phân cuối nếu phiên bản numpy khác. Hình có thể khác nhau về phông chữ giữa các hệ điều hành; số liệu không đổi.


## Lỗi thường gặp

**`ModuleNotFoundError: No module named ...`**
Chưa cài thư viện. Chạy lại lệnh cài đặt ở trên.

**`ImportError: cannot import name 'StarlinkTrace' from 'trace'`**
Lệnh không được chạy tại thư mục `sim`. Python có module chuẩn cùng tên `trace`, nên cần `cd` vào `sim` trước khi chạy.

**`Permission denied` khi ghi tệp `.csv`**
Tệp đang mở trong Excel. Đóng tệp rồi chạy lại.

**`Chưa có results/main.csv`**
Chạy `chay_chuong4.py` hoặc `experiments.py` trước `make_figures.py`.
