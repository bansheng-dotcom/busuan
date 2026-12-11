# CHANGELOG

## [未发布] - 2026-12-11

### 变更 · 品牌改名（busuan / 卜算 → yaohu-tuzhi / 爻狐涂知）
- 技能名 `busuan` → `yaohu-tuzhi`；技能目录 `卜算/` → `爻狐涂知/`；命令行入口 `busuan` → `yaohu-tuzhi`（模块 `busuan_cli.py` → `yaohu_cli.py`）。
- 环境变量 `BUSUAN_*` → `YAOHU_*`（`CORPUS` / `CACHE` / `REPO` / `REFRESH` / `OFFLINE` / `FTS_DB` / `OUT_DIR` / `MODEL_CMD` / `MEIHUA_SRC`）。
- 缓存目录 `~/.cache/busuan-skill/busuan` → `~/.cache/yaohu-tuzhi/corpus`（去掉双层同名嵌套）。
- schema `$id` 域 `busuan.local` → `yaohu-tuzhi.local`；MCP server 名与安装目标目录同步改名。
- **随本次改名同步**：上游仓库由 `bansheng-dotcom/busuan` 重命名为 `bansheng-dotcom/yaohu-tuzhi`（`YAOHU_REPO` 默认值、SKILL.md 与 CITATION 中的地址同步更新；GitHub 对旧地址保留 301 跳转）。
- **保持不动的外部事实**：工作区路径 `d:/卜算01`、金标冻结 schema 串 `busuan-gold-v1`。

## [0.2.0] - 2026-12-11

### 新增 · 诊断（诊卦）
- `gate/review.py`：`review_structured()` 结构化诊卦（结构必填 → 证据可回查 → 展示层无泄漏），
  新增 `R-RV-08` 拦截对外正文里的规则编号 / Det-Sto-Und / 脚本命令 / 文件名行号。
- `gate/review.py`：`verify_evidence()` 证据链固化，三类证据逐条回查并给回查率。
- `scripts/libs/util/gatewrap.py`：`cast.py` 接入 `--review / --draft / --strict`，输出 `cast-gate-v1` 信封。
- `gate/precheck.py`：`validate()` 盘诊值域校验（11 术 × ≥8 项），字段「在」不等于「对」。

### 新增 · 断卦规则化
- `judge/duanyu_extra.py`：梅花 / 小六壬 / 金口诀 / 太乙 / 择日 / 七政四余 / 风水
  各 10 条规则，共 **70 条**，每条 1 正 1 反；文档 `docs/RULE_SPEC_七术.md`。
- `judge/rules.py`：用神表从 3 术扩到 **11 术**（135 条典籍引用全部可回查）。
- `judge/yingqi.py`：应期规则化（六爻/六壬/奇门/梅花/小六壬/太乙/八字/择日），算不出必须写缘故。
- `judge/xiang.py`：多面取象结构化（每信号 ≥2 面 + 反例条件）。
- `judge/cross.py`：多术互参机器化，吉凶冲突自动降级。
- `judge/adversarial.py`：对抗链扩到六爻 / 奇门 / 大六壬 / 紫微，分歧须给替代解释与反证条件。

### 新增 · 评测与校准
- `cases/outcome.py`：后验闭环——预注册预测 → 回填实际 → 四态裁决 → 转校准。
  两道锁：**预测哈希锁**（篡改预测后回填直接拒绝）、**一次裁决**（不可二次回填）；
  转校准用保守口径（只有「命中」算 hit，部分命中不计，未知排除，多预测需全中）。
- `bench/baseline.py`：MingLi-Bench 无模型基线（fixed-A 20.6% / 众数 30.6% / 随机 25.2%，95% 区间 18.8%–31.9%），
  作为以后跑真实模型的对照锚，明确标注「不代表本技能能力」。
- `tests/outcome_loop_regression.py`：24 项验收（哈希锁 / 一次裁决 / 保守口径 / 样本不足不下结论 / 基线可复现）。
- `cases/outcomes.sim.jsonl`：30 条**模拟**后验记录（每条带 `sim: true`），用于跑通闭环；
  统计输出强制告警「模拟数据不得当作真实成绩」。

### 新增 · 分段推理链（Q2-2）
- `judge/reasoning_chain.py`：把「单条规则命中」升级为分段推演——**12 术全覆盖**，
  每术固定三段（六壬「课体→三传→类神」、紫微「格局→宫位→四化」、梅花「本卦体用→互卦→变卦」、
  六爻「用神→世应→动变」、奇门「值符→值使→三吉门」、小六壬「落宫→快慢→断语」、
  金口诀「贵神→生克→地分」、太乙「主算→客算→落宫」、八字「旺衰→格局→调候」、
  七政四余「命宫→庙旺→格局」、风水「宅命→游年→流年」、择日「建除→黄道→评分」）；
  共 **39 条复合规则**（六壬/紫微/梅花各 4 条，其余各 3 条），跨段条件同时成立，各带正反例。
  缺字段的段标「降级」并写明；未建链的术法如实返回「未建分段推理链」，不冒充。
- `docs/RULE_SPEC_推理链.md`：12 术规则表与验收口径（由代码生成，保持同步）。
- `tests/reasoning_chain_regression.py`：规则数/正反例/分段名/降级/20 例金标真实盘可复现/编号可回查 全过。
- `tests/gold_regression.py` + `cases/_gold/`：20 例金标（12 术）+ 10 对抗 + 10 泄漏，
  题集与 expected **先冻结 sha256 再跑**，跑后不得改题。
- `judge/calibration.py`：置信度校准曲线（样本不足不下结论）+ 案例检索 A/B 可用性基线。
- `bench/mingli_bench.py`：升级为可跑模型的 harness（`--run --provider --cot --astro --shuffle`），
  产出 results / summary / responses 三件套。
- `bench/feedback_stats.py`：按月反馈统计，只告警不改规则。
- `cases/errorlib.py` + `cases/errors.jsonl`：五类错因库，`fixed` 必须挂真实回归。

### 新增 · 分发与工程
- `LICENSE`（MIT）、`install.ps1` / `install.sh`（Windows 绕开 symlink）。
- `.github/workflows/ci.yml`：三系统 × Python 3.11–3.13 跑全部回归。
- `pyproject.toml` + `busuan` 命令行入口；核心依赖仅 `lunar_python`，其余进 extras。
- `scripts/mcp_server.py`：MCP stdio server，8 个工具（起盘 6 + 典籍检索 + 断语质检）。
- `schemas/panfact.schema.json` / `duan.schema.json` + `tests/schema_regression.py` 输出契约。
- `eval/promptfooconfig.yaml`：提示词回归四类用例（路由 / 禁用行为 / 输出契约 / 展示层合规）。
- `scripts/kg_build.py` + `data/kg_seed.jsonl`：知识图谱种子（357 节点 / 477 边，全部带出处）。
- `scripts/libs/util/fts_index.py`：典籍 FTS5 派生索引（424 文件 / 543,288 段落，带 sha256 校验）。
- `scripts/api_server.py`：FastAPI 起盘 API + 极简排盘页。
- `README.en.md`：英文摘要与 quickstart。

### 新增 · 双格式报告（Markdown + 自包含 HTML）
- `util/report.py`：一份 duan-v1 断语 → **同一文档模型**渲染出 `.md` 与 `.html`（含分段推理），
  两版内容不会漂移；HTML 样式内联、无外链无脚本、带打印样式，可离线打开/截图/发人。
- **结构只增不减**：报告固定十段——盘面事实 / **原文依据** / 分段推理 / 断语与依据 / 应期 /
  趋吉避凶 / 白话解读 / 边界 / 今日一小步 / 免责声明；`check_sections()` 硬校验，
  缺任何一段 **拒绝产出**（不写残缺报告）。
- **原文依据段**：evidence 支持 `quote` 字段，报告渲染成「本句 ——《书名》」的 blockquote；
  gate 同时校验该句确实出现在所指行内，**杜撰引文直接判失败**（`review_structured` R-RV-02）。
- 对外降噪内建：渲染前统一剔除规则编号 / Det-Sto-Und / 脚本命令 / `文件:行号`，证据只留书名
  （`火珠林:46` → 《火珠林》）；`report.leakage()` 渲染后复检，非 0 即失败。
- CLI：`python scripts/libs/util/report.py --payload draft.json --method 小六壬 --chain --out report`
  （`--strict` 时先过结构化 gate，不过就拒绝出报告）。
- `--embed-pan`：把盘图内联进 HTML 的「盘面事实」段——已覆盖 **7 术**（梅花/六爻 为 SVG 卦象，
  大六壬/奇门/太乙/紫微/八字 为九宫或表格结构图）；htmlpan 的样式按 `.pan-diagram` 作用域隔离，
  不污染报告自身样式；无盘图的 5 术（小六壬/金口诀/七政四余/风水/择日）如实返回 None 并提示。
- 示例产物：`cases/reports/demo_小六壬.md/.html`、`cases/reports/demo_梅花.md/.html`（含 18 个 SVG 爻线）。
- `tests/report_regression.py`：七段齐全 / HTML 自包含 / 两格式同源 / 0 泄漏 / 书名化 / 12 术可渲染 / strict 拒绝。

### 变更 · gate 默认化与推理链接入输出
- `util/gatewrap.py`：**默认即带 gate**——不带任何参数时，stdout 保持原样（仍可解析盘面 JSON），
  stderr 追加一行 `[gate] id=… status=未终审`；`--no-gate` 才完全透传。模型不加 flag 也看得见「未终审」。
- `scripts/cast.py`：12 术排盘后统一输出**分段推理**块（`judge/reasoning_chain.run`），
  单条规则不再能绕过分段链路（只增不减，不替换任何原有输出）。
- `卜算/README.md`：技能内导航（起盘命令 / 语料定位 / 目录 / 自检 / 边界），不重复许可声明。

### 修复
- `judge/rules.py`：小六壬「留连」吉凶表与 `pan/xiaoliuren.py` 不一致（中 vs 凶），统一为凶。
- 奇门用神出处书名 `《秘笈大全》` → 语料实际书名 `《奇门遁甲秘笈大全》`，证据回查恢复。
- `README.md` / `CLAUDE.md` 死路径 `.claude/skills/卜算` → `卜算`（Windows 下检出为坏链接）。
- `SKILL.md` frontmatter `name: 卜算` → `name: busuan`（官方规范仅允许 a-z0-9-）。

### 变更
- `bench/mingli_bench.py`：`--provider` 前缀 `cmd:` 会被剥掉再执行（原实现把前缀当命令名，返回空）。

## [0.1.0] - 2026-10-07

- 初始版本：12 术起盘引擎、典籍语料接入、案例库、双轨输出、331 项回归。
