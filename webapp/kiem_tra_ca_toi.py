# -*- coding: utf-8 -*-
"""KIEM TRA "HE THONG KHONG TU XEP LOP VAO CA TOI" tren du lieu THAT dang co
(manual_state_snapshot.json).

Chay:  py kiem_tra_ca_toi.py            (tu thu muc webapp/)
       py kiem_tra_ca_toi.py --giay 60  (noi gioi han thoi gian moi pha)

Muc 4 cua ham muc tieu (scheduler_core._muc_tieu, TIET_CUOI_BAN_NGAY) hua: lop do
he thong chon gio chi roi vao tiet 10-13 khi ban ngay khong con cho nao sach.
Giai Giai doan 2 HAI LAN tren cung mot ket qua Giai doan 1 - mot lan tat muc 4
(tai hien hanh vi truoc day), mot lan bat - roi so:

  1. Bat muc 4 KHONG duoc lam mat buoi nao (muc 1 dung tren).
  2. KHONG duoc them vu trung lich sinh vien nao (muc 2 dung tren). Day chinh la
     cai bay cua cach lam cung: cat tiet 10-13 khoi mien thi lop het cho ban ngay
     bi day vao o trung lich.
  3. KHONG duoc them cap (giang vien, ngay) dinh hai co so (muc 3 dung tren).
  4. So lop he thong xep vao ca toi phai GIAM (hoac it nhat khong tang).

va mot muc BAO CAO: lop nao VAN o ca toi - do la lop ma tuan cua khoa do da kin.

KHONG ghi gi xuong dia: save_snapshot bi vo hieu ngay dau file.
"""

import copy
import sys

import snapshot
snapshot.save_snapshot = lambda *a, **k: None   # doc-only, khong dung du lieu that

import scheduler_core as sc
from domain import nhom_sinh_vien as nsv
from kiem_tra_chuyen_di import NGAY, _bi_ghim, chuyen_di, vi_pham_hai_co_so
from state import STATE


def _giai_co_huu(data, thinh_giang, cap, bat_muc_4, giay):
    """bat_muc_4=False: day TIET_CUOI_BAN_NGAY ra ngoai ngay hoc -> khong lop nao
    "keo qua" no, solve_resident_phase khong tao bool ca toi nao."""
    data = copy.deepcopy(data)
    goc = sc.TIET_CUOI_BAN_NGAY
    if not bat_muc_4:
        sc.TIET_CUOI_BAN_NGAY = data["params"]["slotsPerDay"]
    try:
        r = sc.solve_resident_phase(data, thinh_giang, time_limit_s=giay, cap_can_ne=cap,
                                    gio_lop_pha_khac=nsv.gio_lop_khong_xep(data))
    finally:
        sc.TIET_CUOI_BAN_NGAY = goc
    return data, r["lessons"]


def ca_toi(data, lessons):
    """Cac buoi HE THONG chon gio ma keo qua TIET_CUOI_BAN_NGAY."""
    spd = data["params"]["slotsPerDay"]
    return [l for l in lessons
            if not _bi_ghim(data, l["id"])
            and l["slot"] % spd + l["duration"] > sc.TIET_CUOI_BAN_NGAY]


def _vu_trung(data, thinh_giang, lessons):
    vi_tri = dict(nsv.gio_lop_khong_xep(data))
    vi_tri.update({l["id"]: l["slot"] for l in thinh_giang + lessons})
    return nsv.cac_vu_trung(data, vi_tri)


def chay(giay=30):
    from app import app  # noqa: F401  - nap app => nap snapshot vao STATE

    data = STATE["data"]
    if data is None:
        print("Chua co du lieu (manual_state_snapshot.json) - nap file Excel truoc.")
        return 1

    cap = nsv.cac_cap_can_ne(data)
    g = sc.solve_guest_phase(copy.deepcopy(data), time_limit_s=giay, cap_can_ne=cap)
    thinh_giang = g["lessons"]
    d_cu, cu = _giai_co_huu(data, thinh_giang, cap, False, giay)
    d_moi, moi = _giai_co_huu(data, thinh_giang, cap, True, giay)

    toi_cu, toi_moi = ca_toi(d_cu, cu), ca_toi(d_moi, moi)
    sv_cu, sv_moi = _vu_trung(d_cu, thinh_giang, cu), _vu_trung(d_moi, thinh_giang, moi)
    kv_cu = vi_pham_hai_co_so(chuyen_di(d_cu, thinh_giang + cu))
    kv_moi = vi_pham_hai_co_so(chuyen_di(d_moi, thinh_giang + moi))
    tu_chon = sum(1 for l in moi if not _bi_ghim(d_moi, l["id"]))

    print(f"Giai doan 2: {len(moi)} buoi co huu, trong do he thong chon gio {tu_chon} buoi")
    print()
    print(f"[1] Buoi bi mat khi bat muc 4        : {max(0, len(cu) - len(moi))}"
          f"   ({len(cu)} -> {len(moi)})")
    print(f"[2] Vu trung lich sinh vien tang them: {max(0, len(sv_moi) - len(sv_cu))}"
          f"   ({len(sv_cu)} -> {len(sv_moi)})")
    print(f"[3] Vi pham 2 co so tang them        : {max(0, len(kv_moi) - len(kv_cu))}"
          f"   ({len(kv_cu)} -> {len(kv_moi)})")
    print(f"[4] Lop he thong xep vao ca toi      : {len(toi_cu)} -> {len(toi_moi)}")
    spd = d_moi["params"]["slotsPerDay"]
    for l in toi_moi:
        s = d_moi["sections"][l["id"]]
        ngay, tiet = divmod(l["slot"], spd)
        print(f"      {(s.get('class_code') or '-'):<12} {' '.join(str(s.get('course_name')).split())[:32]:<32}"
              f" {str(s.get('cohort') or ''):<9} {NGAY[ngay]} tiet {tiet + 1}-{tiet + l['duration']}")

    hong = (len(moi) < len(cu) or len(sv_moi) > len(sv_cu) or len(kv_moi) > len(kv_cu)
            or len(toi_moi) > len(toi_cu))
    print()
    print("KHONG DAT - xem muc khac 0 o tren." if hong else "DAT ca bon.")
    return 1 if hong else 0


if __name__ == "__main__":
    giay = 30
    if "--giay" in sys.argv:
        giay = int(sys.argv[sys.argv.index("--giay") + 1])
    sys.exit(chay(giay))
