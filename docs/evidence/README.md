# C 组验收记录

本地开发基线为 dev 的 5d6a727。交付前后端实现对应 Git 树 822381f7919879710a51851eb8695f043dedaafa。后续增加浏览器脚本和材料，未更改业务实现。测试输出已将本机工作目录替换成 <work>。

| 文件 | 检查对象 |
| --- | --- |
| before.txt | 原版重考回退的失败断言，作为修复前对照 |
| sqlite.txt / postgres.txt | 同一套 pytest 在 SQLite 与 PostgreSQL 16.16 上的逐例输出，各含一条依赖弃用警告 |
| checks.txt / build.txt | Ruff 静态和格式检查、Compose 配置解析、TypeScript 与 Vite 构建 |
| browser.txt / 01 至 04 的 PNG | Chrome 实际访问 React、FastAPI 与 SQLite 的页面流程，内容生成使用离线样例 |

## 复跑

按 [部署说明](../../deploy/README.md) 安装依赖。后端目录运行 python -m pytest -v，并执行 ruff check . 和 ruff format --check .。CI 对空的本地 stepwise_test 库设置 STEPWISE_TEST_DATABASE_URL 后复跑。前端目录执行 npm run build。

浏览器验收需要已安装 Chrome 和 frontend 的 npm 依赖。启动前后端，前端关闭 VITE_USE_MOCK，后端使用 AI_MODE=fake。使用独立测试库，脚本会创建一份匿名课程。从仓库根目录运行以下命令。

```powershell
$env:E2E_BASE_URL = "http://localhost:5173"
node deploy/acceptance.cjs test-results
```

使用 Compose 时改用 http://127.0.0.1:8080。此次实际测试使用临时端口 15173。脚本用新上下文隔离匿名用户。仓库原有的六条 Playwright 占位用例不计入通过数。尚未验证容器运行、远端 CI、线上 URL 和真实模型。

## AI 辅助审查

- 前端 client.ts 统一注入 X-User-Id，并在创建课程时记住课程 ID。历史列表 API 已提供，首页只展示最近课程入口。清空浏览器存储会失去匿名身份。
- B 组解析器的缺 END_DOC、全角冒号、问题块未闭合等边界均有测试。生成错误映射为 422，旧版课程保持可读。详见 test_ai_parser.py 和 test_api_delivery.py。
- 发现并修复的缺陷包括完成状态回退、生成等待期间占用连接与并发写覆盖。详见 [协作记录](../acu/C组协作记录.md)。本次未记录人工 PR 审核。
