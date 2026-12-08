"""Hàm thuần (không gọi mạng) dùng bởi fetch.py: dòng tiền khối ngoại, tín hiệu kỹ thuật,
chuẩn hoá sự kiện và cổ đông. Có unit test trong tests/test_signals.py."""


def foreign_summary(rows):
    """Tóm tắt giao dịch khối ngoại của một mã từ các dòng theo ngày (API foreigns)."""
    if not rows:
        return {}
    rows = sorted(rows, key=lambda r: r["tradingDate"])
    last = rows[-1]
    net = [r.get("netVal") or 0 for r in rows]
    tot = last.get("totalRoom") or 0
    return {"fnet": last.get("netVal") or 0, "fbuy": last.get("buyVal") or 0, "fsell": last.get("sellVal") or 0,
            "f5": sum(net[-5:]), "f20": sum(net[-20:]),
            "room": (last.get("currentRoom") or 0) / tot * 100 if tot else None}
