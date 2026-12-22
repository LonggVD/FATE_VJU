# -*- coding: utf-8 -*-
"""KIEM TRA "HE THONG CHI TU XEP TRONG KHUNG TIET CUA CO SO" tren du lieu THAT dang
co (manual_state_snapshot.json).

Chay:  py kiem_tra_khung_co_so.py            (tu thu muc webapp/)
       py kiem_tra_khung_co_so.py --giay 60  (noi gioi han thoi gian moi pha)

Luat (scheduler_core.KHOI_CA_HOC + TIET_CUOI_HE_THONG_CHON): buoi do HE THONG chon
gio thi
  - o Hoa Lac nam gon trong tiet 2-5 hoac 6-9 (khong tiet 1, khong sau tiet 9);
  - o My Dinh khong bat dau tiet 1.
Gio con nguoi chot (file, ghim tay) khong bi dung toi.

Giai HAI LAN tren cung du lieu - mot lan voi luat CU (My Dinh tu tiet 1, Hoa Lac
duoc xep toi tiet 13), mot lan voi luat hien tai - roi so:

  1. Luat hien tai: KHONG buoi nao he thong chon o Hoa Lac keo qua tiet 9.
  2. Luat hien tai: KHONG buoi nao he thong chon o Hoa Lac / My Dinh bat dau tiet 1.
  3. KHONG duoc mat buoi nao so voi luat cu.
  4. KHONG duoc them cap (giang vien, ngay) dinh hai co so.

va mot muc BAO CAO, khong tinh dat/khong dat: so vu trung lich sinh vien truoc va
sau. Con so nay CO THE tang, va do la dung y: lop Hoa Lac truoc day duoc giau vao
tiet 10-13 (gio khoa khong day) nay phai nam ban ngay; tuan cua khoa do da kin thi
no de len mot lop khac va hop thu van de bao "Trung lich sinh vien" - giao vu thay
va tu go (doi lop khac, hoc Thu 7), thay vi nhan mot lich trong sach ma khong day
duoc.

Buoi DAI HON moi khoi cua co so (vd 5 tiet o Hoa Lac) khong tinh vao muc 1-2:
loc_theo_khoi_buoi ha canh mem cho chung, xem chu thich o do.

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

LUAT_CU = {
    "KHOI_CA_HOC": {"hoa lac": ((2, 5), (6, 13)), "my dinh": ((1, 5), (6, 13))},
    "TIET_CUOI_HE_THONG_CHON": {},
}


def _giai(data, giay, luat=None):
    """Giai ca hai pha tren mot ban sao. luat=None: luat hien tai trong scheduler_core."""
    data = copy.deepcopy(data)
    goc = {k: getattr(sc, k) for k in LUAT_CU}
    for k, v in (luat or {}).items():
        setattr(sc, k, v)
    try:
        cap = nsv.cac_cap_can_ne(data)
        g = sc.solve_guest_phase(data, time_limit_s=giay, cap_can_ne=cap)
        r = sc.solve_resident_phase(data, g["lessons"], time_limit_s=giay, cap_can_ne=cap,
                                    gio_lop_pha_khac=nsv.gio_lop_khong_xep(data))
    finally:
        for k, v in goc.items():
            setattr(sc, k, v)
    return data, g["lessons"] + r["lessons"]


def _vu_trung(data, lessons):
    vi_tri = dict(nsv.gio_lop_khong_xep(data))
    vi_tri.update({l["id"]: l["slot"] for l in lessons})
    return nsv.cac_vu_trung(data, vi_tri)


def ngoai_khung(data, lessons):
    """(qua tiet 9 o Hoa Lac, bat dau tiet 1) trong cac buoi HE THONG chon gio,
    xet theo luat HIEN TAI. Bo qua buoi dai hon moi khoi cua co so."""
    spd = data["params"]["slotsPerDay"]
    muon, tiet_1 = [], []
    for l in lessons:
        if _bi_ghim(data, l["id"]):
            continue
        s = data["sections"][l["id"]]
        khoi = sc.khoi_he_thong_chon(s)
        if not khoi or all(b - a + 1 < l["duration"] for a, b in khoi):
            continue
        tiet_dau = l["slot"] % spd + 1
        cuoi = sc.TIET_CUOI_HE_THONG_CHON.get(sc.khu_vuc(s))
        if cuoi is not None and tiet_dau + l["duration"] - 1 > cuoi:
            muon.append(l)
        if tiet_dau < min(a for a, _ in khoi):
            tiet_1.append(l)
    return muon, tiet_1


def _in(data, ds):
    spd = data["params"]["slotsPerDay"]
    for l in ds:
        s = data["sections"][l["id"]]
        ngay, tiet = divmod(l["slot"], spd)
        print(f"      {(s.get('class_code') or '-'):<12} {' '.join(str(s.get('course_name')).split())[:32]:<32}"
              f" {str(s.get('cohort') or ''):<9} {str(s.get('location') or '')[:10]:<10}"
              f" {NGAY[ngay]} tiet {tiet + 1}-{tiet + l['duration']}")


def chay(giay=30):
    from app import app  # noqa: F401  - nap app => nap snapshot vao STATE

    data = STATE["data"]
    if data is None:
        print("Chua co du lieu (manual_state_snapshot.json) - nap file Excel truoc.")
        return 1

    d_cu, cu = _giai(data, giay, LUAT_CU)
    d_moi, moi = _giai(data, giay)

    muon_cu, t1_cu = ngoai_khung(d_cu, cu)
    muon_moi, t1_moi = ngoai_khung(d_moi, moi)
    sv_cu, sv_moi = _vu_trung(d_cu, cu), _vu_trung(d_moi, moi)
    kv_cu, kv_moi = vi_pham_hai_co_so(chuyen_di(d_cu, cu)), vi_pham_hai_co_so(chuyen_di(d_moi, moi))
    tu_chon = sum(1 for l in moi if not _bi_ghim(d_moi, l["id"]))

    print(f"{len(moi)} buoi da xep, trong do he thong chon gio {tu_chon} buoi")
    print()
    print(f"[1] He thong xep Hoa Lac qua tiet 9   : {len(muon_cu)} -> {len(muon_moi)}")
    _in(d_moi, muon_moi)
    print(f"[2] He thong xep bat dau tiet 1       : {len(t1_cu)} -> {len(t1_moi)}")
    _in(d_moi, t1_moi)
    print(f"[3] Buoi bi mat                       : {max(0, len(cu) - len(moi))}"
          f"   ({len(cu)} -> {len(moi)})")
    print(f"[4] Vi pham 2 co so tang them         : {max(0, len(kv_moi) - len(kv_cu))}"
          f"   ({len(kv_cu)} -> {len(kv_moi)})")
    print(f"[bao cao] Vu trung lich sinh vien     : {len(sv_cu)} -> {len(sv_moi)}")

    hong = bool(muon_moi or t1_moi) or len(moi) < len(cu) or len(kv_moi) > len(kv_cu)
    print()
    print("KHONG DAT - xem muc khac 0 o tren." if hong else "DAT ca bon.")
    return 1 if hong else 0


if __name__ == "__main__":
    giay = 30
    if "--giay" in sys.argv:
        giay = int(sys.argv[sys.argv.index("--giay") + 1])
    sys.exit(chay(giay))
