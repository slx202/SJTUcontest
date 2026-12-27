# 报名和招募时间复测

原版为 `7961614`，修改后为 [`38ebbd0`](https://github.com/slx202/SJTUcontest/commit/38ebbd0ee8ca4a647d3f7e91fc257a6c93b1b7ee)。截图和下面的示例来自本地 Django + PostgreSQL 17，虚构数据，浏览器时区为上海。

| 操作 | 原版 | 修改后 |
| --- | --- | --- |
| 编辑报名结束时间为 5 月 15 日 18:00 的比赛 | [显示 10:00](before-date-fields.png) | [显示 18:00](after-date-fields.png) |
| 只改比赛介绍，保存两次，每次都重新进入 | 截止时间先变 10:00，再变 02:00 | 两次都保持 18:00 |
| 建队选择 5 月 5 日 18:00，创建后再打开编辑框 | [显示 5 月 6 日 02:00](before-team-reopen.png) | [保持 5 月 5 日 18:00](after-team-reopen.png) |
| 建队输入队名、人数和截止日期后将窗口缩到 875 px | 草稿被重置 | 三项均保留 |

## 离线复测脚本

将 [check_dates.py](check_dates.py) 和 [offline.py](offline.py) 放在同一个目录。以下是 PowerShell 示例，在待测版本的 `frontend` 下执行，按需替换脚本路径，使用独立的 Python 3.10+ 环境。

```powershell
npm ci
$env:VITE_API_BASE_URL = '/api/'
npm run build
python -m pip install playwright==1.61.0
python -m playwright install chromium firefox
python .\check_dates.py .\dist
python .\check_dates.py .\dist --engine firefox
```

脚本在浏览器内拦截所有请求，使用模拟接口，无需启动任何服务。按上海、UTC 和纽约三个时区验证本地时间回填、只改介绍连续保存、跨日改时、精度保留、创建队伍、必填提示与窗口缩放。纽约还检查夏令时回拨时未修改的时间能否原样保存。修改后 Chromium 149 和 Firefox 151 均通过。

AI 协助复现、修改和验证，署名 6.3 Astra persistent。
