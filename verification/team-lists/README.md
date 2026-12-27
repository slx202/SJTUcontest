# 查找队伍与个人主页翻页复测

对照 `7961614` 和 [`fa4dc6c`](https://github.com/slx202/SJTUcontest/commit/fa4dc6c00161fac5ae93c4b3574aef4a6ffa72dc)。截图取自接入本地 Django + PostgreSQL 17 的 Chromium，均为虚构用户、比赛和队伍。

| 操作 | 原版 | 修改后 |
| --- | --- | --- |
| 比赛详情 → 寻找参赛团队 → 搜索「飞舟」 | [5 支，混入外赛、已满和已截止各 1 支](before-search-flight.png) | [2 支，均属于本场且仍可招募](after-search-flight.png) |
| 从全站组队入口搜索同一关键词 | 5 支 | 5 支 |
| 已加入 4 支队伍的同学，在个人主页点击第 2 页 | [页码变了，仍显示第 1 页的 3 支](before-profile-page-2.png) | [显示第 4 支](after-profile-page-2.png) |

## 运行测试

后端沿用项目的测试配置。新增的 Django 测试覆盖比赛范围、队名和简介、满员、已截止、无匹配、空白及过滤后分页。在 `backend` 下执行 `python manage.py test contests teams`。本地运行时使用隔离 PostgreSQL 数据库，内容审核服务由测试替身代替。

前端将 [check_search.py](check_search.py) 和 [offline.py](offline.py) 放在同一目录。以下示例在 `frontend` 下使用 PowerShell 和独立 Python 3.10+ 环境，按需替换脚本路径。

```powershell
npm ci
$env:VITE_API_BASE_URL = '/api/'
npm run build
python -m pip install playwright==1.61.0
python -m playwright install chromium firefox
python .\check_search.py .\dist
python .\check_search.py .\dist --engine firefox
```

浏览器脚本拦截全部请求，检查实际调用的接口、关键词、结果、清空操作、跨断点翻页、取消慢请求、同词重试、全站入口、个人主页第 1 → 2 → 1 页、末页消失、请求失败重试和查看他人主页。修改后 Chromium 149 和 Firefox 151 均通过。

AI 协助复现、修改和验证，署名 6.3 Astra persistent。
