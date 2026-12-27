"""Build with VITE_API_BASE_URL=/api/ first. Playwright intercepts every request."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

WIDTHS = [320, 360, 390, 414, 480, 599, 600, 601, 720, 768, 820, 875, 899, 900,
          901, 1024, 1197, 1198, 1199, 1200, 1201, 1235, 1280, 1366, 1440, 1920]
ORIGIN = "http://127.0.0.1:5173"
TEAMS = [
    {"id": i, "name": name, "introduction": intro, "existing_members": count,
     "expected_members": limit, "members": [{"id": n} for n in range(count)],
     "recruitment_deadline": date + "T10:00:00Z"}
    for i, (name, intro, count, limit, date) in enumerate([
        ("飞舟设计小组", "希望找到熟悉建模的伙伴。", 2, 4, "2099-01-01"),
        ("模拟电路组", "周末一起讨论方案。", 3, 3, "2099-01-01"),
        ("桥梁建模组", "", 1, 2, "2001-01-01"),
    ])
]
BASE = dict(id=1, username="demo_student", nick_name="测试同学", is_active=True,
            email="demo@example.invalid", date_joined="2026-03-04T02:00:00Z",
            experience="校园创新设计赛，负责原型制作。", advantage="结构设计、建模。", teams=TEAMS)
CASES = {
    "normal": BASE,
    "empty": dict(BASE, email="", experience=None, advantage="", teams=[]),
    "issue": dict(BASE, experience="项目编号：" + "CampusDesignPrototype2027" * 11,
                  teams=[dict(TEAMS[0], introduction="作品链接：https://example.invalid/" +
                              "innovationlab" * 9), *TEAMS[1:]]),
    "chinese": dict(BASE, nick_name="小组成员" * 7, experience="参加科创比赛，负责设计。" * 40,
                    advantage="独立完成方案测试。\n" * 50,
                    teams=[dict(TEAMS[0], name="校园科创队" * 10, introduction="寻找团队伙伴。" * 65)]),
    "english": dict(BASE, nick_name="W" * 30, username="a" * 150,
                    email="m" * 64 + "@" + "n" * 63 + ".example.invalid",
                    experience="A" * 500, advantage="Robotics and embedded design. " * 16,
                    teams=[dict(TEAMS[0], name="W" * 50, introduction="X" * 500)]),
    # Deliberately beyond the API limits to exercise the renderer alone.
    "stress": dict(BASE, experience="E" * 2048, advantage="W" * 2048,
                   teams=[dict(TEAMS[0], introduction="T" * 2048), *TEAMS[1:]]),
}

MEASURE = """() => {
  const main = document.querySelector('main main');
  const cards = [...main.querySelectorAll('.MuiCard-root')];
  const width = document.documentElement.clientWidth;
  const outside = el => {
    const r = el.getBoundingClientRect();
    return r.left < -1 || r.right > width + 1 || r.width <= 0 || r.height <= 0;
  };
  const clipped = [...main.querySelectorAll('.MuiCard-root, .MuiPaper-outlined, .MuiTypography-root, .MuiChip-label, button')]
    .filter(el => outside(el) || el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1);
  const menu = [...document.querySelectorAll('.MuiDrawer-root .MuiListItemButton-root')];
  const rects = cards.map(el => el.getBoundingClientRect());
  const overlap = rects.some((a, i) => rects.slice(i+1).some(b =>
    Math.min(a.right,b.right) > Math.max(a.left,b.left)+1 && Math.min(a.bottom,b.bottom) > Math.max(a.top,b.top)+1));
  return {cards: rects.map(r => [Math.round(r.left), Math.round(r.right)]),
          clipped: clipped.map(el => el.textContent.slice(0, 14)),
          menuOK: menu.length === 6 && menu.every(el => !outside(el)),
          overlap, scroll: document.documentElement.scrollWidth - width};
}"""

def run(args):
    results = {}
    args.output.mkdir(parents=True, exist_ok=True)
    dist = args.dist.resolve()
    assert (dist / "index.html").is_file()
    with sync_playwright() as pw:
        browser = getattr(pw, args.engine).launch()
        page = browser.new_page(locale="zh-CN", service_workers="block")
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.add_init_script("""localStorage.setItem("user", JSON.stringify({
            id: 9, is_staff: true, nick_name: "模拟管理员"}));""")

        def respond(route):
            path = urlsplit(route.request.url).path
            if not route.request.url.startswith(ORIGIN + "/"):
                return route.abort()
            if path == "/api/users/1/info/":
                return route.fulfill(json={"success": True, "data": user})
            if path == "/admin/user-detail/1":
                return route.fulfill(path=dist / "index.html")
            asset = (dist / path.lstrip("/")).resolve()
            if asset.is_relative_to(dist) and asset.is_file():
                return route.fulfill(path=asset)
            return route.abort()

        page.route("**/*", respond)
        for case, user in CASES.items():
            page.goto(ORIGIN + "/admin/user-detail/1")
            for heading in ["基本信息", "个人资料", "参与的队伍"]:
                page.get_by_text(heading, exact=True).wait_for(timeout=5000)
            content = page.locator("main main").text_content()
            if case == "normal":
                actual = page.locator("main main .MuiCard-root").last.locator(".MuiChip-label").all_text_contents()
                expected = ["正在招募", "2 / 4 人", "已满员", "3 / 3 人", "招募已截止", "1 / 2 人"]
                print("Team labels:", actual)
            for value in [user["nick_name"], user["username"], user["email"] or "未设置",
                          user["experience"] or "暂无参赛经历", user["advantage"] or "暂无特长信息"]:
                assert value in content, (case, value[:20])
            if not user["teams"]:
                assert "该用户尚未加入任何队伍" in content
            for team in user["teams"]:
                assert team["name"] in content and (team["introduction"] or "暂无介绍") in content
            for width in WIDTHS:
                page.set_viewport_size({"width": width, "height": 900})
                page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
                result = page.evaluate(MEASURE)
                results[f"{case}-{width}"] = result
                if (case == "issue" and width in [390, 875, 1198, 1199, 1200, 1201, 1235, 1440]) or (
                    case in ("normal", "empty", "chinese", "english") and width == 1198
                ):
                    page.screenshot(path=args.output / f"{case}-{width}.png",
                                    full_page=True, animations="disabled")
        print(f"{args.engine} {browser.version}")
        browser.close()
        assert not errors, errors
    failed = [k for k, v in results.items() if len(v["cards"]) != 3 or v["clipped"]
              or v["overlap"] or v["scroll"] > 1 or not v["menuOK"]]
    (args.output / "measurements.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(results) - len(failed)}/{len(results)} passed")
    for k in ["issue-875", "issue-1198", "issue-1200", "issue-1235"]:
        print(k, results[k]["cards"])
    if actual != expected:
        print("Expected team labels:", expected)
    if failed or actual != expected:
        print("Failed:", ", ".join(failed[:10]))
        raise SystemExit(1)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dist", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--engine", choices=["chromium", "firefox", "webkit"], default="chromium")
    run(parser.parse_args())
