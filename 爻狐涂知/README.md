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
