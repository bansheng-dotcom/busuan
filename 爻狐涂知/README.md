# 爻狐涂知技能（yaohu-tuzhi）

> 这是**技能本体**。仓库根目录还有 README / LICENSE / CHANGELOG / 安装脚本，那些属项目层，不随技能分发。

## 这是什么

传统术数占卜的确定性工程：**起盘用脚本算**（`scripts/cast.py`，12 术），**断卦引典籍原文**（`国学czhengli/` 语料 + `references/` 速查），
每条判断都必须落到「典籍原句 / 规则编号 / 盘面字段」三类证据之一，并由 `gate/` 复核。

## 30 秒上手

```bash
python scripts/cast.py xiaoliuren --time "2026-10-07 10:00"   # 小六壬（最快）
python scripts/cast.py liuyao --json                           # 六爻（自动摇卦）
python scripts/cast.py bazi 2001 9 22 4 0 0 1 --lon 119        # 八字
python scripts/cast.py qimen --time "2026-10-07 10:00"        # 奇门
python scripts/cast.py events 2001 9 22 4 1 --future 2       # 命理三术·事件级前事反推+后事预测(八字/紫微/七政三通道独立)
```

输出结构：盘面事实 → **分段推理**（课体→三传→类神 等三段）→ 一眼摘要；末尾 stderr 有一行 `[gate]` 标注审校状态。

## 产出双格式报告

```bash
python scripts/libs/util/report.py --payload draft.json --method 梅花 --chain --embed-pan --out report
# → report.md + report.html（自包含，盘图内联，可离线打开/截图/打印）
```

同一份 `duan-v1` 断语同时渲染 Markdown 与 HTML，内容同源；渲染前自动降噪（去规则编号、脚本名、
`文件:行号`，证据只留书名）。加 `--strict` 会先过结构化质检，不过就不出报告；
`--embed-pan` 把盘图内联进 HTML（7 术可用：梅花/六爻 SVG 卦象，六壬/奇门/太乙/紫微/八字 结构图）。
示例：`cases/reports/demo_梅花.html`。

### 报告产线（唯一出口，全术通用）

报告不是某个术法的私产：所有对外交付的 md/html 都走上面这条产线，术法侧只负责把「盘面事实 + 断语」
喂进 payload。三档装配，结构完全一致：

| 装配档 | 术法 | 装配器 | 内容 |
|---|---|---|---|
| 专用 | 投资占验 | `util/touzi_report.py` | 五窗矩阵、逐窗断语、时家五术分工、适配持有期 |
| 半通用 | 有 `pan_json()` 的术法（逐个升级） | 该术 judge + `util/report.py` | 结构化盘面 + 断法证据 |
| 通用兜底 | **其余全部术法** | `util/report_adapter.py` | 终端摘要排版版：键值行做事实、断语行做 claims |

```bash
python scripts/cast.py touzi 018734 --market etf --multi --with-data --out <前缀>  # 专用装配
python scripts/cast.py liuyao 求财 --out <前缀>                                  # 通用兜底
python scripts/cast.py meihua-time --out <前缀>
python scripts/cast.py xiaoliuren --out <前缀>
```

`--out <前缀>` 是所有术法的统一开关；通用兜底不伪造盘面字段（取不到就少写），
要考据层（原句 + 可回查出处）请把该术升级成专用装配器。

### 报告读得下去的三个块

只有「盘面事实 + 一句结论」的报告等于没给。产线统一支持三个可选块，缺了就只剩骨架：

- **三句话看懂**（`highlights`）：一句结论、一条最关键的断语、应期。给不读长文的人一个入口。
- **术语小抄**（`terms`）：只解释本盘**真出现**的词，并给出「本盘取值」——「旬空」不是词典释义，是「这一爻现在落空」。
- **分段推理**（`segments`）：段名（吉/凶/中）：说明，直接取推理链，不改写。

通用兜底会自动从终端摘要里提取这三块（过滤 `seed`、命令行、爻表行等程序性噪声）；
投资占验的专用装配器另配「白话版」章节与时间窗矩阵。

### 手机端排版约定（改报告样式前先读）

HTML 报告要能被手机直接看，排版遵守四条硬约定：

1. **结构不拆**：梅花盘三卦始终横排、紫微/奇门仍多列。**禁止**在窄屏把盘图改成竖排单列——竖排会把页面拉长数倍，读起来又长又空。
2. **图元流体缩放**：爻线 SVG 用 `viewBox` + `width:100%`（上限 126px）跟着列宽自动变窄；盘内表格用 `table-layout:fixed` + 百分比列宽（16/35/35/14），爻线 SVG 随单元格缩放。图随屏宽变，但**不引入 `transform/zoom`、不引 JS**——报告保持自包含静态页（回归测试守护「无 script 标签」）。
3. **文字保可读**：只收敛盘图内部单格尺寸（爻线、体用标签、内边距、盘内字号），不整体缩小，正文也不改字号层级；整块缩到蚂蚁字视为不合格。
4. **不横滑、不撑破**：任何元素都不得超出 `body` 宽度；表格宁可压缩列宽与字号，也不要 `display:block` 横向滚动（手机上横滑和「长」一样难用）。

> 投资占验的「时间窗矩阵」是 5 列表格（档位/方向/评级·强度/置信/节点）：宽屏出表格，≤760px 时表格隐藏、
> 改用**两行式清单**（第一行「档位＋方向标签」，第二行「评级·强度　置信　节点」）——5 列硬塞进 320px 会把表头
> 竖排断字、把节点数字拆行，所以窄屏换形态而不是压字号；「逐窗解读」整宽卡片，卡内术断与白话不折叠。

断点只有两档：`≤760px`（手机/平板竖屏）与 `≤360px`（超窄屏）；「结论」指标卡在 2 列时横跨整行。打印时（`@media print`）保持 A4 原版式。

## 语料放哪

`国学czhengli/` 不随技能分发（体积大）。**云端仓库是唯一权威来源**，按下面顺序找：

1. 环境变量 `YAOHU_CORPUS` 指向语料目录（离线/自定义场景才需要）；
2. 云端稀疏克隆缓存 `~/.cache/yaohu-tuzhi/corpus`（默认走这条）：首次自动克隆，
   之后超过 `YAOHU_SYNC_TTL`（默认 1800 秒）自动 fetch 到云端最新提交，
   断卦引文、gate 回查、回归测试读的是同一份副本；
3. 云端不可达且无缓存时，才回退技能目录上一级的 `国学czhengli/`。

都没有时，断卦会明说「知识库未就位」，不会编造经文。

## 目录

| 路径 | 内容 |
|---|---|
| `SKILL.md` | 总纲：路由 → 选术 → 起盘 → 分层断卦 → 质检 |
| `SKILL.en.md` | 英文路由与输出契约 |
| `docs/` | 16 术分文档 + 跨术能力文档（如 `前事反推事件级升级方案.md`）+ `RULE_SPEC_*.md` 规则表 |
| `references/` | 结构化速查（用神表 / 格局 / 取象 / 术语） |
| `scripts/` | `cast.py` 起盘入口、`libs/pan` 排盘、`libs/judge` 断语规则、`libs/gate` 质检 |
| `schemas/` | 盘面事实与断语的 JSON 契约 |
| `cases/` | 案例库、错因库、后验闭环（`outcome.py`） |
| `tests/` | 全部回归（金标 / 对抗 / 规则 / 契约 / 后验 / 推理链） |

## 自检

```bash
python tests/regression_test.py            # 全量回归
python tests/reasoning_chain_regression.py # 12 术分段推理链
python tests/gold_regression.py            # 20 例冻结金标
```

## 边界

- 只断方向与趋势，不作医学诊断、法律意见、投资指令；
- 断语质量尚**未用真实结果检验**；`cases/outcome.py` 是为此准备的回填闭环，
  样本不足 30 条时统计会明确写「不给结论」。

完整说明与许可见仓库根目录 `README.md` / `LICENSE`。
