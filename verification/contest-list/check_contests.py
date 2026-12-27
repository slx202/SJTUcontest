"""Regression checks for admin contest selection. No HTTP request leaves Playwright."""
import argparse
import math
from pathlib import Path

from playwright.sync_api import expect
from offline import offline_page, ORIGIN


def run(args):
    rows, requests, deleted = [], [], []
    fail = set()

    def api(route, path):
        if path == "/api/matches/" and route.request.method == "POST":
            body = route.request.post_data_json
            n, size = body["page_index"], body["page_size"]
            requests.append(n)
            batch = rows[(n - 1) * size:n * size]
            if n > 1 and not batch:
                return route.fulfill(status=404, json={"success": False, "data": {
                    "page_index": n, "total_pages": max(1, math.ceil(len(rows) / size))
                }})
            return route.fulfill(json={"success": True, "data": {
                "matches": batch, "page_index": n, "total_matches": len(rows),
                "match_num": len(batch), "total_pages": max(1, math.ceil(len(rows) / size)),
            }})
        if path.endswith("/delete/") and route.request.method == "DELETE":
            target = path.split("/")[-3]
            deleted.append(target)
            if target in fail:
                return route.fulfill(status=500, json={"success": False})
            rows[:] = [row for row in rows if row["id"] != target]
            return route.fulfill(status=204)
        raise AssertionError(path)

    with offline_page(args.dist, api, engine=args.engine) as page:
        def load(count):
            rows[:] = [dict(id=str(i), name=f"模拟赛事 {i:02d}", description="虚构数据", year=2027)
                       for i in range(1, count + 1)]
            requests.clear()
            deleted.clear()
            fail.clear()
            page.goto(ORIGIN + "/admin/view-contests")
            page.locator(".MuiDataGrid-footerContainer").wait_for()
            expect(page.locator(".MuiDataGrid-row")).to_have_count(min(count, 10))
            expect(remove).to_be_disabled()

        def remove_selected(confirm=True):
            remove.click()
            dialog = page.get_by_role("dialog")
            dialog.get_by_role("button", name="删除" if confirm else "取消", exact=True).click()
            expect(dialog).not_to_be_visible()
            if confirm:
                page.locator(".MuiDataGrid-footerContainer").wait_for()

        def snap(name):
            if args.output:
                args.output.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=args.output / f"{name}.png", animations="disabled")

        remove = page.get_by_role("button", name="批量删除", exact=True)
        select_all = page.locator('.MuiDataGrid-columnHeaders input[type="checkbox"]').first
        checkboxes = page.locator('.MuiDataGrid-row input[type="checkbox"]')
        previous = page.locator(".MuiTablePagination-actions button").first
        following = page.locator(".MuiTablePagination-actions button").last
        footer = page.locator(".MuiDataGrid-footerContainer")

        load(11)
        print("11 contests:", " ".join(footer.inner_text().split()), "next enabled:", following.is_enabled())
        snap("first-page")
        load(2)
        select_all.click()
        print("Select all: delete enabled:", remove.is_enabled())
        checkboxes.nth(1).click()
        expect(checkboxes.first).to_be_checked()
        expect(checkboxes.nth(1)).not_to_be_checked()
        snap("selection")
        remove_selected()
        print("Selected 1, unchecked 2. Intercepted DELETE targets:", deleted)
        assert deleted == ["1"], deleted
        expect(remove).to_be_disabled()
        assert [r["id"] for r in rows] == ["2"]
        snap("result")

        load(3)
        checkboxes.first.click()
        remove_selected(False)
        assert not deleted
        expect(checkboxes.first).to_be_checked()
        checkboxes.last.click()
        remove_selected()
        assert sorted(deleted) == ["1", "3"]
        expect(footer).to_contain_text("1–1 共 1")

        for n in (0, 1, 10, 11, 21):
            load(n)
            expect(footer).to_contain_text(f"{int(n > 0)}–{min(n, 10)} 共 {n}")
            assert following.is_enabled() == (n > 10)
            if n > 10:
                checkboxes.first.click()
                following.click()
                expect(footer).to_contain_text(f"11–{min(n, 20)} 共 {n}")
                expect(remove).to_be_disabled()
                previous.click()
                expect(footer).to_contain_text(f"1–10 共 {n}")
                expect(checkboxes.first).not_to_be_checked()
                assert requests == [1, 2, 1]

        # Another admin has removed the last contest after we viewed page one.
        load(11)
        rows.pop()
        following.click()
        expect(footer).to_contain_text("1–10 共 10")
        assert requests == [1, 2, 1] and not deleted

        load(11)
        following.click()
        expect(footer).to_contain_text("11–11 共 11")
        snap("last-page")
        select_all.click()
        remove_selected()
        assert deleted == ["11"] and requests == [1, 2, 1]
        expect(footer).to_contain_text("1–10 共 10")

        load(21)
        select_all.click()
        remove_selected()
        assert set(deleted) == {str(i) for i in range(1, 11)} and len(deleted) == 10
        expect(footer).to_contain_text("1–10 共 11")
        expect(page.locator(".MuiDataGrid-row").first).to_contain_text("模拟赛事 11")

        load(2)
        fail.add("2")
        select_all.click()
        remove_selected()
        assert sorted(deleted) == ["1", "2"]
        expect(remove).to_be_disabled()
        expect(page.get_by_text("已删除 1 个比赛，1 个删除失败")).to_be_visible()
        expect(page.locator(".MuiDataGrid-row")).to_have_count(1)
        expect(checkboxes.first).not_to_be_checked()
        fail.clear()
        checkboxes.first.click()
        remove_selected()
        expect(footer).to_contain_text("0–0 共 0")
        assert not rows and deleted.count("1") == 1
        print("Selection, cancellation, pagination, concurrent removal, refill and partial failure passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dist", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--engine", default="chromium", choices=["chromium", "firefox", "webkit"])
    run(parser.parse_args())
