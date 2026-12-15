# 实验9 评测资产：Harness 可靠性与迭代优化

本目录保存番茄钟 AI 效率系统的可重复评测资产：测试集、数据夹具、评测脚本、三版本结果与运行说明。
评测对象是个人软件**真实运行的 HTTP AI 接口**（`/api/ai/*`），不是离线 mock。

## 1. 目录结构

```
eval/
├── README.md                     本说明
├── cases/cases.json             20 条用例（正常/异常/边界/鉴权，含断言规则与人工复核要点）
├── scripts/
│   ├── seed_data.sql             评测账号固定夹具（幂等，相对执行日生成同一快照）
│   ├── run_eval.py               零依赖评测器：登录→执行→判定→逐条 Trace→汇总
│   └── compare_versions.py       读取三版本结果，生成基线-第一轮-第二轮对比表
├── config/
│   ├── eval.config.example.json  配置样例（入库；复制为 eval.config.json 后填写本机账号）
│   └── eval.config.json          本机真实配置（已 gitignore，不入库，仅含本地评测测试账号）
└── results/
    ├── baseline/                 实验8集成版本（Commit 0993540）结果
    ├── v1/                       第一轮迭代结果
    └── v2/                       第二轮迭代结果
```

## 2. 环境要求

- 后端 `pomodoro-server` 已启动并连接 MySQL（库 `pomodoro`），健康检查 `GET /actuator/health` 为 `UP`。
- 后端进程环境注入模型 Key 与数据库密码（Key 只在进程环境变量中，不写入仓库）：

```powershell
$env:DEEPSEEK_API_KEY = "你的 DeepSeek Key"
$env:MYSQL_PASSWORD   = "你的 MySQL root 密码"
# 本机已验证的启动方式（JDK 25，classpath 由 app.argfile 提供）
cd C:\Users\夏\Documents\deepseek-harness\default-workspace\runtime-build
D:\develop\bin\java.exe -XX:TieredStopAtLevel=1 -cp '@app.argfile' com.pomodoro.PomodoroApplication
```

- Python 3.10+（评测器仅用标准库，无需 pip 安装）。
- 评测账号 `test_ai_001` 已在 `sys_user` 中（密码 `test123456`）；不存在时先调用 `POST /api/auth/register` 创建。

## 3. 执行步骤

### 3.1 初始化固定数据快照（每轮评测前执行，保证三版本同一数据）

```powershell
& "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -uroot -p123456 `
  --default-character-set=utf8mb4 pomodoro `
  -e "source C:/Users/夏/Doubao/chats/2026-11-24/new-chat-2/pomodoro-ai-assistant/eval/scripts/seed_data.sql"
```

脚本只清理并重建 `user_id=391` 评测账号的 `pomodoro_record / daily_stat / energy_log / goal / task`
五张表，不影响其他用户；日期相对 `CURDATE()` 动态生成，任意日期重跑都得到同一组统计口径
（本周 5 完成 / 1 中断 / 135 分钟，T-8 固定 2 完成 / 50 分钟，近 30 天时段集中在 9-11、14-16、20-21 点）。

### 3.2 运行某一版本完整测试集

```powershell
python eval/scripts/run_eval.py --version baseline
python eval/scripts/run_eval.py --version v1
python eval/scripts/run_eval.py --version v2
```

每次运行在 `eval/results/<version>/` 下生成：

- `results.json`：逐条完整 Trace（输入、HTTP 状态、业务 code、输出摘要、断言明细、耗时、模型调用次数、错误信息、人工复核要点）；
- `results.csv`：扁平结果表，便于表格软件打开；
- `summary.json`：通过/未通过数量、通过率、平均耗时（全部用例与 AI 调用分别统计）、模型调用次数、按任务/类别分组、失败用例编号。

### 3.3 稳定性重复（关键样例基线与最终版各 ≥3 次）

```powershell
python eval/scripts/run_eval.py --version baseline --only A01,A02,S01,R01 --repeat 3
python eval/scripts/run_eval.py --version v2       --only A01,A02,S01,R01 --repeat 3
```

重复结果写入 `eval/results/<version>/stability.json`，记录每次通过情况、耗时与关键结果摘要。

### 3.4 三版本对比

```powershell
python eval/scripts/compare_versions.py
```

生成 `eval/results/comparison.csv` 与控制台 Markdown 对比表，按用例编号列出基线/v1/v2 的通过情况、
耗时与变化（新增通过、仍未通过、由通过变未通过）。

## 4. 判定规则与人工复核

- **自动判定**：HTTP 状态与业务 `code`、字段存在性/类型/长度、数值相等、关键词包含、子任务条数与编号残留等，
  规则写在 `cases.json` 的 `expect.asserts` 中，评测器逐条执行并保留实际值。
- **开放式回答**（ask、周报/日报/月报 AI 分析、黄金建议）：除结构与关键词硬断言外，`manual_check`
  字段写明必须包含的要点与不应出现的内容，由人工对照 `results.json` 的 `response_excerpt` 复核；
  人工结论可回填到 `results.json` 的 `manual_verdict` 字段。
- **错误输入与未登录**：空问题、超长、缺标题等期望业务 `code=400`；无令牌期望 `401`（HTTP 或业务码任一匹配）。
- 正确拒绝无效请求同样判为通过。

## 5. 数据初始化、缓存与隔离说明

- 评测器直连后端 HTTP 接口，**绕过前端浏览器离线缓存**；后端 AI 回答、会话历史、检索片段均不落库，
  每次请求实时取数、实时检索、实时调用模型，因此不存在旧 AI 结果缓存干扰。
- ask 为单轮问答，后端不维护多轮会话历史，评测用例之间不共享上下文；每条用例独立请求。
- 每轮评测前重新执行 `seed_data.sql`，清空评测账号旧业务数据并重建同一快照，避免重复写入与历史数据干扰。
- 评测只使用专用账号 `test_ai_001`（user_id=391），后端按 `UserContext.userId` 做数据隔离，不接受前端传入 userId。
- 模型 `temperature=0.7` 存在生成随机性，因此关键样例用重复 3 次评估稳定性，而非只看单次结果。

## 6. Token 与费用

- 评测器经 HTTP 可稳定获取**模型调用次数**（成功触发生成的用例各计 1 次）与每用例耗时；
  基线版本 `DeepSeekClient` 未解析响应 `usage`，故基线只记录调用次数。
- 第一轮迭代起客户端解析 DeepSeek 响应中的 `prompt_tokens / completion_tokens / total_tokens`
  并写入后端日志，Token 用量以后端日志与 DeepSeek 平台账单为准；收费金额以平台实际计费为准，本仓库不臆造费用。

## 7. 版本与 Commit

- 基线：实验8集成版本，`main` 分支 Commit `0993540`（AI 七端点、BM25 RAG、降级与可观测均已具备）。
- 第一轮 v1、第二轮 v2 的代码改动与对应 Commit 见 `results/<version>/summary.json` 与 Git 提交记录；
  三版本使用同一测试集、同一判定规则、同一数据快照与同一模型别名，保证可比。
