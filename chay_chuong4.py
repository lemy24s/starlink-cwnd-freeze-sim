"""Chạy toàn bộ kịch bản mô phỏng Chương 4.

Cách chạy (trong terminal VS Code, đang ở thư mục sim):
    .venv/Scripts/python.exe chay_chuong4.py          -> chạy đầy đủ
    .venv/Scripts/python.exe chay_chuong4.py nhanh    -> chỉ kịch bản chính 30 seed
    .venv/Scripts/python.exe make_figures.py          -> chỉ vẽ lại hình, bảng từ results/ đã có

Kết quả:
    tables/   bảng số liệu (.csv mở bằng Excel, .md)  -> Chương 4
    figures/  hình .png                               -> Chương 4
    results/  số liệu thô từng lần chạy (.csv)
"""
import subprocess
import sys
import time

if __name__ == '__main__':
    nhanh = len(sys.argv) > 1 and sys.argv[1] == 'nhanh'
    kich_ban = ['validate', 'main'] if nhanh else []
    t = time.time()
    print('=== BƯỚC 1/2: chạy mô phỏng ===', flush=True)
    subprocess.run([sys.executable, 'experiments.py'] + kich_ban, check=True)
    print('=== BƯỚC 2/2: vẽ hình và lập bảng ===', flush=True)
    subprocess.run([sys.executable, 'make_figures.py'], check=True)
    print('=== HOÀN TẤT sau %.1f phút ===' % ((time.time() - t) / 60))
