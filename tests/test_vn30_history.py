from datetime import date

from ingest import vn30_history as h

SYMS = [f"S{i:02d}" for i in range(1, 31)]


def page(symbols, title="CÔNG BỐ THÔNG TIN DANH MỤC CỔ PHIẾU THÀNH PHẦN CHỈ SỐ VN30", reserve=("R01", "R02")):
    rows = [f"{i} {s} Company {s} 1,000,000   50% 100%" for i, s in enumerate(symbols, 1)]
    rows += [f"{i} {s} Reserve {s} 1,000,000   50%" for i, s in enumerate(reserve, 1)]
    return "Stt Mã Cổ phiếu Tên Công ty\n" + "\n".join(rows) + "\n" + title


def test_quarters_cover_range():
    q = h.quarters(date(2015, 1, 1), date(2022, 1, 31))
    assert q[0] == (date(2015, 1, 1), date(2015, 3, 31))
    assert q[-1] == (date(2022, 1, 1), date(2022, 1, 31))
    assert len(q) == 29


def test_list_is_first_30_on_a_vn30_page_not_the_reserve():
    pages = [page(["X%02d" % i for i in range(1, 31)], title="VNMidcap"), page(SYMS)]
    assert h.vn30_list_from_pages(pages) == SYMS


def test_list_needs_30_distinct_symbols():
    assert h.vn30_list_from_pages([page(SYMS[:29])]) is None
    assert h.vn30_list_from_pages([page(SYMS[:29] + ["S01"])]) is None


def test_effective_date_from_title_or_summary():
    assert h.effective_date("Danh mục rổ VN30 kỳ 2/2016 (Từ 25/07/2016 đến 20/01/2017)", "") == date(2016, 7, 25)
    assert h.effective_date("HOSE: Danh mục", "... HOSE-Index có hiệu lực vào ngày 03/08/2026, chi tiết") == date(2026, 8, 3)
    assert h.effective_date("HOSE: Danh mục kỳ 1/2015", "như sau:") is None


def test_changes_take_the_last_date_before_the_next_index_row():
    text = ("Chỉ số Cổ phiếu loại bỏ Cổ phiếu thêm vào Lý do Ngày hiệu lực VN30 DGC (CTCP Tập đoàn Hóa chất Đức Giang) "
            "BSR (CTCP Lọc hóa dầu Bình Sơn) Cổ phiếu DGC bị đưa vào diện kiểm soát theo Quyết định số 364/QĐ-SGDHCM "
            "ngày 06/05/2026 của Sở. 13/05/2026 VNMidcap BSR (CTCP Lọc hóa dầu Bình Sơn) BAF (CTCP BAF) lý do 13/05/2026")
    assert [(c["removed"], c["added"], c["effective"]) for c in h.vn30_changes_in_text(text)] == [("DGC", "BSR", date(2026, 5, 13))]


def test_companion_notice_gives_the_effective_date():
    items = {1: {"title": "HOSE: Công bố áp dụng Bộ chỉ số HOSE-Index kỳ 1/2015", "postedDate": 1422230400,  # 2015-01-26
                 "summary": "<p>Ngày 26/01/2015, HOSE chính thức thay đổi định kỳ danh mục ... đã công bố vào ngày 19/01/2015.</p>"}}
    assert h.companion_date(items, date(2015, 1, 19)) == (date(2015, 1, 26), 1)
    assert h.companion_date(items, date(2015, 1, 20)) == (date(2015, 1, 26), 1)  # list re-posted a day later
    assert h.companion_date(items, date(2014, 7, 21)) is None


def snap(nid, posted, eff, members, title="Danh mục"):
    return {"news_id": nid, "title": title, "posted": posted, "effective": eff, "basis": "text", "members": sorted(members)}


def test_history_periods_with_review_and_replacement():
    first = SYMS
    second = SYMS[:-1] + ["NEW"]
    snaps = [snap(1, date(2020, 1, 20), date(2020, 2, 3), first),
             snap(3, date(2020, 7, 20), date(2020, 8, 3), second)]
    changes = [{"news_id": 2, "title": "Loại bỏ và thay thế", "posted": date(2020, 5, 1), "removed": "S05", "added": "RPL",
                "effective": date(2020, 5, 8)}]
    # the July review keeps RPL instead of S05
    snaps[1]["members"] = sorted([s for s in second if s != "S05"] + ["RPL"])
    periods, problems = h.build_history(snaps, changes)
    assert problems == []
    assert h.members_on(periods, date(2020, 5, 7)) == set(first)
    assert "RPL" in h.members_on(periods, date(2020, 5, 8)) and "S05" not in h.members_on(periods, date(2020, 5, 8))
    assert h.members_on(periods, date(2020, 8, 3)) == set(snaps[1]["members"])
    s30 = [p for p in periods if p["symbol"] == "S30"][0]
    assert (s30["valid_from"], s30["valid_to"], s30["removed_by_news"]) == (date(2020, 2, 3), date(2020, 8, 3), 3)
    assert [p for p in periods if p["symbol"] == "NEW"][0]["valid_to"] is None


def test_quarterly_restatement_that_disagrees_is_a_problem():
    snaps = [snap(1, date(2020, 1, 20), date(2020, 2, 3), SYMS),
             snap(2, date(2020, 4, 20), date(2020, 5, 4), SYMS[:-1] + ["ODD"], title="Cập nhật thông tin")]
    _, problems = h.build_history(snaps, [])
    assert any("differs from running list" in p for p in problems)


def test_write_history_roundtrip(tmp_path):
    import pyarrow.parquet as pq

    periods, _ = h.build_history([snap(1, date(2020, 1, 20), date(2020, 2, 3), SYMS)], [])
    from datetime import datetime, timezone

    out = h.write_history(periods, datetime(2026, 12, 22, tzinfo=timezone.utc), root=tmp_path)
    t = pq.read_table(out)
    assert t.num_rows == 30
    assert t.column_names == ["symbol", "valid_from", "valid_to", "added_kind", "added_by_news", "removed_by_news", "built_at"]
