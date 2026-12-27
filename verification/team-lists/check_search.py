"""Offline checks for the contest and global team search pages."""
import argparse
from math import ceil
from pathlib import Path

from playwright.sync_api import expect
from offline import offline_page, ORIGIN

CONTEST = "/api/matches/1/teams/"
GLOBAL = "/api/teams/search/"


def team(i, name, intro=""):
    return dict(id=i, name=name, introduction=intro, members=[], existing_members=1,
                expected_members=4, recruitment_deadline="2099-12-01T12:00:00Z")


def run(args):
    local = [team(i, f"飞舟{i}") for i in range(1, 7)] + [team(7, "风帆", "飞舟创意"), team(8, "电机")]
    other = team(9, "飞舟外赛")
    requests, delayed = [], []
    profile_requests = []
    remaining = 4
    fail_page = False

    def api(route, path):
        if path in ["/api/users/demo/", "/api/users/other/"]:
            return route.fulfill(json={"success": True, "data": {
                "nick_name": "虚构队员", "experience": "参赛", "advantage": "建模"
            }})
        if path == "/api/users/my/teams/":
            body = route.request.post_data_json
            n = body["page_index"]
            assert body["page_size"] == 3
            profile_requests.append(n)
            if n == 2 and remaining == 3:
                return route.fulfill(status=404, json={"success": False, "data": {"total_pages": 1}})
            if n == 2 and fail_page:
                return route.fulfill(status=500, json={"success": False})
            return route.fulfill(json={"success": True, "data": {
                "teams": local[:remaining][(n-1)*3:n*3], "page_index": n, "total_pages": ceil(remaining / 3)
            }})
        assert path in [CONTEST, GLOBAL, "/api/teams/"], path
        body = route.request.post_data_json
        n, size = body["page_index"], body["page_size"]
        query = body.get("team_name", "")
        requests.append((path, query, n, size))
        if query == "飞舟1" and sum(item[1] == query for item in requests) == 1:
            return route.fulfill(status=500, json={"success": False})
        if query == "慢请求":
            delayed.append(route)
            return
        rows = local if path == CONTEST else local + [other]
        matches = [r for r in rows if query in r["name"] or query in r["introduction"]]
        pages = max(1, ceil(len(matches) / size))
        if n > pages:
            return route.fulfill(status=404, json={"success": False, "data": {"total_pages": pages}})
        return route.fulfill(json={"success": True, "data": {
            "teams": matches[(n-1)*size:n*size], "page_index": n, "total_pages": pages,
        }})

    with offline_page(args.dist, api, engine=args.engine, admin=False) as page:
        page.goto(ORIGIN + "/contests/1/teams")
        cards = page.locator("a[href^='/teams/'] h6")
        field = page.get_by_label("搜索队伍", exact=True)

        def search(text):
            field.fill(text)
            with page.expect_response(lambda r: r.request.method == "POST" and "/teams/" in r.url):
                field.press("Enter")

        expect(cards).to_have_count(8)
        search("  飞舟  ")
        page.get_by_title("飞舟1", exact=True).wait_for()
        print("Contest query:", requests[-1])
        assert requests[-1] == (CONTEST, "飞舟", 1, 10)
        expect(cards).to_have_count(7)
        expect(page.get_by_title("风帆", exact=True)).to_have_count(1)
        expect(page.get_by_title("飞舟外赛")).to_have_count(0)

        page.set_viewport_size({"width": 875, "height": 900})
        expect(cards).to_have_count(5)
        page.locator("nav button").get_by_text("2", exact=True).click()
        expect(cards).to_have_count(2)
        assert requests[-1] == (CONTEST, "飞舟", 2, 5)
        page.set_viewport_size({"width": 1198, "height": 900})
        expect(cards).to_have_count(7)
        assert requests[-1] == (CONTEST, "飞舟", 1, 10)
        search("无匹配")
        expect(page.get_by_text("没有找到匹配的队伍")).to_be_visible()
        search("")
        expect(cards).to_have_count(8)

        field.fill("慢请求")
        with page.expect_request("**/matches/1/teams/"):
            field.press("Enter")
        with page.expect_event("requestfailed", predicate=lambda req: (
            req.url.endswith(CONTEST) and req.post_data_json.get("team_name") == "慢请求"
        )):
            search("电机")
        expect(cards).to_have_text(["电机"])
        assert delayed
        delayed.pop().fulfill(json={"success": True, "data": {"teams": [], "total_pages": 1}})
        page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
        expect(cards).to_have_text(["电机"])

        search("飞舟1")
        expect(page.get_by_text("网络错误，请稍后重试", exact=True)).to_be_visible()
        search("飞舟1")
        expect(cards).to_have_text(["飞舟1"])

        page.goto(ORIGIN + "/teams")
        expect(cards).to_have_count(9)
        field.fill("飞舟")
        page.get_by_role("button", name="搜索", exact=True).click()
        expect(cards).to_have_count(8)
        assert requests[-1] == (GLOBAL, "飞舟", 1, 10)
        expect(page.get_by_title("飞舟外赛")).to_have_count(1)
        print("Scope, keyword, paging, resize, stale responses, reset and global search passed.")

        page.goto(ORIGIN + "/users/demo")
        expect(cards).to_have_text(["飞舟1", "飞舟2", "飞舟3"])
        page.locator("nav button").get_by_text("2", exact=True).click()
        expect(cards).to_have_text(["飞舟4"])
        page.locator("nav button").get_by_text("1", exact=True).click()
        expect(cards).to_have_text(["飞舟1", "飞舟2", "飞舟3"])
        assert profile_requests == [1, 2, 1]
        fail_page = True
        page.locator("nav button").get_by_text("2", exact=True).click()
        retry = page.get_by_role("button", name="重试", exact=True)
        expect(retry).to_be_visible()
        expect(cards).to_have_count(0)
        fail_page = False
        retry.click()
        expect(cards).to_have_text(["飞舟4"])
        page.locator("nav button").get_by_text("1", exact=True).click()
        expect(cards).to_have_count(3)
        remaining = 3
        page.locator("nav button").get_by_text("2", exact=True).click()
        expect(page.locator("nav button")).to_have_count(0)
        expect(cards).to_have_text(["飞舟1", "飞舟2", "飞舟3"])
        page.goto(ORIGIN + "/users/other", wait_until="networkidle")
        expect(cards).to_have_count(0)
        assert profile_requests == [1, 2, 1, 2, 2, 1, 2, 1]
        print("My teams pagination, retry, missing last page and other profile passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dist", type=Path)
    parser.add_argument("--engine", default="chromium", choices=["chromium", "firefox", "webkit"])
    run(parser.parse_args())
