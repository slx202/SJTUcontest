"""Check local time fields against a fully intercepted Vite build."""
import argparse
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import expect
from offline import offline_page, ORIGIN

# Expected display, edited deadline in UTC, and new team's deadline in UTC.
CASES = {
    "Asia/Shanghai": ("2027-05-01T02:15", "2027-05-15T18:00", "2027-05-15T16:30Z", "2027-05-05T10:00Z"),
    "UTC": ("2027-04-30T18:15", "2027-05-15T10:00", "2027-05-16T00:30Z", "2027-05-05T18:00Z"),
    "America/New_York": ("2027-04-30T14:15", "2027-05-15T06:00", "2027-05-16T04:30Z", "2027-05-05T22:00Z"),
}
START = "2027-04-30T18:15:31.456789Z"
END = "2027-05-15T10:00:00Z"


def timestamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def run(args, zone):
    start, end, changed, team_deadline = CASES[zone]
    contest = dict(id="1", name="模拟比赛", description="介绍", year=2027, place="虚构校区",
                   level="local", quality="A_level", months=[5], keywords=["CS"], website="",
                   materials=[], logo="", registration_start=START, registration_end=END)
    created = []
    checks = {}

    def api(route, path):
        if path == "/api/matches/1/":
            data = contest
        elif path == "/api/matches/1/update/":
            contest.update(route.request.post_data_json)
            data = contest
        elif path == "/api/matches/1/teams/":
            data = {"teams": [], "page_index": 1, "total_pages": 1}
        elif path == "/api/teams/create/":
            created.append(route.request.post_data_json)
            data = {"id": "2"}
        elif path == "/api/teams/2/":
            data = dict(created[-1], id="2", existing_members=1, members=[
                dict(id="demo", is_leader=True, nick_name="测试队长", email="demo@example.invalid")
            ])
            # DRF interprets a naive timestamp in the server's configured zone (UTC).
            value = timestamp(data["recruitment_deadline"])
            if value.tzinfo is None:
                data["recruitment_deadline"] = value.replace(tzinfo=timezone.utc).isoformat()
        else:
            raise AssertionError(path)
        return route.fulfill(json={"success": True, "data": data})

    with offline_page(args.dist, api, zone=zone, engine=args.engine) as page:
        fields = page.locator('input[type="datetime-local"]')
        for attempt in range(3):
            page.goto(ORIGIN + "/admin/edit-contest/1")
            expect(fields.nth(1)).not_to_have_value("")
            checks[f"display-{attempt}"] = [fields.nth(i).input_value() for i in (0, 1)] == [start, end]
            page.get_by_label("比赛描述").fill(f"更新介绍 {attempt}")
            if attempt == 2:
                fields.nth(1).fill("2027-05-16T00:30")
            with page.expect_response("**/1/update/"):
                page.get_by_role("button", name="保存修改", exact=True).click()
            checks[f"save-{attempt}"] = (
                timestamp(contest["registration_start"]) == timestamp(START)
                and timestamp(contest["registration_end"]) == timestamp(END if attempt < 2 else changed)
            )

        if zone == "America/New_York":
            # The second occurrence of 01:30 at the end of daylight saving time.
            original = "2027-11-07T06:30:00Z"
            contest["registration_end"] = original
            page.goto(ORIGIN + "/admin/edit-contest/1")
            expect(fields.nth(1)).not_to_have_value("")
            page.get_by_label("比赛描述").fill("修改介绍，保留回拨后的第二个 01:30")
            with page.expect_response("**/1/update/"):
                page.get_by_role("button", name="保存修改", exact=True).click()
            checks["dst"] = timestamp(contest["registration_end"]) == timestamp(original)

        page.goto(ORIGIN + "/contests/1/teams", wait_until="networkidle")
        page.get_by_role("button", name="创建新队伍").click()
        name = page.get_by_label("队伍名称").last
        name.fill("虚构组队")
        checks["no-expired-default"] = fields.input_value() == ""
        if checks["no-expired-default"]:
            page.get_by_role("button", name="创建", exact=True).click()
            expect(page.get_by_text("请选择招募截止日期")).to_be_visible()
            assert not created
        fields.fill("2027-05-05T18:00")
        page.get_by_role("spinbutton").fill("3")
        with page.expect_response("**/1/teams/"):
            page.set_viewport_size({"width": 875, "height": 900})
        page.wait_for_load_state("networkidle")
        page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
        checks["draft"] = (name.input_value(), fields.input_value(), page.get_by_role("spinbutton").input_value()) == (
            "虚构组队", "2027-05-05T18:00", "3"
        )
        name.fill("虚构组队")
        fields.fill("2027-05-05T18:00")
        page.get_by_role("button", name="创建", exact=True).click()
        with page.expect_response("**/teams/create/"):
            page.get_by_role("button", name="保存", exact=True).click()
        page.get_by_role("button", name="编辑", exact=True).click()
        checks["team-utc"] = len(created) == 1 and timestamp(created[0]["recruitment_deadline"]) == timestamp(team_deadline)
        checks["team-reopen"] = fields.input_value() == "2027-05-05T18:00"
    print(zone, checks)
    return all(checks.values())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dist", type=Path)
    parser.add_argument("--engine", default="chromium", choices=["chromium", "firefox", "webkit"])
    args = parser.parse_args()
    results = [run(args, zone) for zone in CASES]
    assert all(results)
