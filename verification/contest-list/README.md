# 管理比赛的勾选和分页复测

在 `7961614` 和 [`71c0316`](https://github.com/slx202/SJTUcontest/commit/71c03164b85799614caa0d1a4ce1347a6c173208) 上使用同一组虚构数据。所有请求都由 Playwright 拦截，删除只作用于脚本里的临时数组。请勿在真实赛事上复现。

| 操作 | 原版 | 修改后 |
| --- | --- | --- |
| 全选比赛 1、2 | 批量删除按钮不可用 | 可用 |
| 再取消 2，只留下 1，确认删除 | 拦截到的目标为 2 | 拦截到的目标为 1 |
| 共 11 场，接口每页 10 条 | [页脚显示 1–20 of 20，下一页禁用](before.png) | [1–10 共 11](after.png)，[第 2 页可查看最后一条](last-page.png) |

## 离线复测

将同目录的 [check_contests.py](check_contests.py) 和 [offline.py](offline.py) 保存在一起。在待测版本的 `frontend` 目录下执行，按需替换脚本路径。下例使用 PowerShell 和独立的 Python 3.10+ 环境。

```powershell
npm ci
$env:VITE_API_BASE_URL = '/api/'
npm run build
python -m pip install playwright==1.61.0
python -m playwright install chromium firefox
python .\check_contests.py .\dist --output .\results
python .\check_contests.py .\dist --engine firefox
```

原版会在目标断言失败，终端显示 `Selected 1, unchecked 2. Intercepted DELETE targets: ['2']`。修改后 Chromium 149、Firefox 151 均通过。覆盖 0、1、10、11、21 场，取消确认、部分失败、换页清空选择、删空末页、补齐列表、另一位管理员已删空末页。列表响应带有新增的 `total_matches`，另用本地 Django 和 PostgreSQL 17 实测总数与末页跳转。

AI 协助复现、修改和验证，署名 6.3 Astra persistent。
