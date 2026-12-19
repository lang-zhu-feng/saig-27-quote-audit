# 模型与服务说明

本工程使用确定性本地规则，**不使用任何本地或在线模型**。无模型提供方、模型型号、权重文件、权重下载地址、推理服务、模型许可或模型安装目录。无需申请 API 密钥，无须配置 DeepSeek，不联网传送报价。离线时全部业务功能仍可使用，无模型降级步骤。

| 功能 | 实际实现 |
|---|---|
| 计量和税额 | engine.py 使用 Python 标准库 Decimal，按行及整单分别四舍五入到分 |
| 人民币大写 | money.py 以整数分生成大写、解析及规范校验 |
| 清单与价格匹配 | engine.py 以点位、物料、材质、统一规格和计价单位核对，无法确定时由核价员确认 |
| 身份、历史和交接 | accounts.py、handoff.py、server.py 使用 Python 自带 SQLite，服务仅监听本机 |
| 点位查找 | forms.js 依据用户提供的安装位置、点位和物料文字检索，无定位服务、地图 SDK 或 GPS 请求 |

## 软件依赖与许可核对

业务运行仅需 Python 3.12 或以上及本地现代浏览器。使用系统安装的 Python，无需向本题目录复制解释器。可运行 `python -c "import sys,sqlite3; print(sys.version,sqlite3.sqlite_version)"` 查看当前安装版本。Python 官方发行版由 Python Software Foundation 提供，许可及下载见 [Python 许可](https://docs.python.org/3/license.html) 和 [Python 下载](https://www.python.org/downloads/)。SQLite 由 SQLite 项目提供，见 [SQLite 公有领域声明](https://www.sqlite.org/copyright.html)。不随工程分发运行时、浏览器或录制工具。

Node、Playwright 与 Edge 仅用于自动化验收。FFmpeg 只用于录制及检查视频，不参与项目业务运行。
