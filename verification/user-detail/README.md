# 管理员用户详情页复测

对应 [SJTUcontest #7](https://github.com/Student-Sci-Tech-Assn-of-SJTU-SCS/SJTUcontest/issues/7)。左图为 `7961614`，右图为 [`ac3e3b9`](https://github.com/slx202/SJTUcontest/commit/ac3e3b988a9133c3dbd93b1c4576e6bfae8676a1)。截图来自 Chromium，使用同一份虚构资料，点击可放大。

| 窗口宽度 | 原版 | 修改后 |
| --- | --- | --- |
| 1198 px | ![原版 1198](before-1198.png) | ![修改后 1198](after-1198.png) |
| 1200 px | ![原版 1200](before-1200.png) | ![修改后 1200](after-1200.png) |
| 1235 px | ![原版 1235](before-1235.png) | ![修改后 1235](after-1235.png) |
| 875 px | ![原版 875](before-875.png) | ![修改后 875](after-875.png) |

## 如何复测

在想检查的版本上进入 `frontend`，将本目录的 [user_detail.py](user_detail.py) 下载到本地。用 Python 3.10+ 和独立虚拟环境运行。下面的示例使用 PowerShell，脚本路径按下载位置调整。

```powershell
npm ci
$env:VITE_API_BASE_URL = '/api/'
npm run build
python -m pip install playwright==1.61.0
python -m playwright install chromium firefox
python .\user_detail.py .\dist .\results-chromium
python .\user_detail.py .\dist .\results-firefox --engine firefox
```

不需要启动服务器或登录。脚本拦截所有浏览器请求，直接返回本地构建文件与模拟 API 响应。会输出截图和 `measurements.json`，有失败时退出码为 1。这里的检测范围是管理员菜单、用户详情主体和队伍标签。

| 浏览器 | 原版布局通过数 | 修改后布局通过数 |
| --- | ---: | ---: |
| Chromium 149 | 64 / 156 | 156 / 156 |
| Firefox 151 | 64 / 156 | 156 / 156 |

每个浏览器用 26 个宽度（320–1920 px）各测 6 种资料，覆盖常规、空资料、问题样例、长中文、长英文和超长连续字符串。最后一组刻意超过接口长度限制，只检查渲染。脚本检测三块内容是否越界或重叠、文字是否溢出、菜单能否完整显示，并核对正在招募、已满员和已截止的队伍人数及状态。

另在隔离的 Django 和 PostgreSQL 17 上用虚构数据，从用户列表进入详情、核对实际接口字段并返回。用 12 个窗口宽度核对报名详情页的搜索与清空操作。未连接线上平台。

AI 协助复现、修改和验证，署名 6.3 Astra persistent。
