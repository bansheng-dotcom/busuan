# -*- coding: utf-8 -*-
"""
bushu 起盘统一入口 —— 确定性排盘，避免手工算错。

用法:
  python cast.py meihua-time                         梅花易数·时间起卦
  python cast.py meihua-num <a> [<b> [<c>]]          梅花易数·数字起卦
  python cast.py meihua-guanwu <物数>                 梅花易数·物数占(后天触机)
  python cast.py meihua-shengyin <声数>               梅花易数·声音占(后天触机)
  python cast.py meihua-zishu <字数>                  梅花易数·字占(后天触机)
  python cast.py meihua-duanfa <物卦> <方位卦>         梅花易数·端法后天起卦(物+方位)
  python cast.py xiaoliuren                          小六壬·月日时
  python cast.py touzi <标的> [--market a|etf|gold] [--window 1d|1w|1m] [--windows 3d,1w,2w,1m,3m | --multi] [--mode auto|coin] [--seed N] [--sector 行业] [--with-data] [--register] [--out 报告前缀]
                                                     投资占验(A股/基金/黄金): 六爻+梅花交叉, 只断方向/时间窗/风险; --multi 一档一卦(3日/1周/2周/1月/3月)+时家四术, --with-data 接入真实行情交叉验证, --register 登记后验预测, --out 出 md/html 报告
  python cast.py touzi-check                         投资后验: 扫描到期预测, 自动拉行情回填四态裁决(命中/部分命中/未命中/未知)
  python cast.py liuyao [求财|婚姻|...] [--seed N]      六爻·铜钱摇卦(含纳甲装卦; --seed 固定摇卦可重放)
  python cast.py bazi [年 月 日 时 分 秒 性别]        八字(默认当前, 性别1男0女, --zishi same|next 子时换日, --qianshi 追加前事反推段)
  python cast.py liuren                              大六壬
  python cast.py jinkoujue [地分/方位]                大六壬·金口诀(四位:人元/贵神/将神/地分)
  python cast.py qimen                               奇门遁甲
  python cast.py taiyi [--ji 0-5] [--method 0-3] [--game] [--full]  太乙神数(计式×积年法, --full全字段)
  python cast.py zhiwei <年 月 日 时 [性别]>           紫微斗数(公历, 性别1男0女, --qianshi 追加前事反推段)
  python cast.py zhiwei-liunian <年 月 日 时 性别 流年>  紫微·流年化忌叠冲扫描(压力热力表)
  python cast.py zhiwei-yanqian <年 月 日 时 性别 "年:事,年:事">  紫微·验前事校验(婚/子/升/财/破财/病/灾)
  python cast.py qianshi <年 月 日 时 性别> [经度]        命理三术·主动反推前事(盲扫过去流年, 按信号强度排序; 经度可用 --lon 或第7参数)
  python cast.py events <年 月 日 时 性别> [经度]         命理三术·事件级前事反推+后事预测(八字/紫微/七政三通道独立不融合; 经度可用 --lon 或第7参数; 可 --future N 后事年数)
  python cast.py qizheng                             七政四余·果老星宗(可 --time; --qianshi 需配 --birth "YYYY-MM-DD HH:MM" [--gender 1])
  python cast.py qizheng-liunian <出生年> <命宫地支> [流年年份]  七政四余·流年大限小限
  python cast.py fengshui [出生年] [坐向] [性别]       风水·八宅/玄空飞星
  python cast.py zeri [事项]                          择日·建除黄道神煞(可 --time)
  python cast.py zeri-month 2026-10 婚嫁 [数量]       择日·按月推荐吉日(月份 事项)
  python cast.py hehun 1990 5 15 1992 8 20          八字合婚(男女各年 月 日, 可加 [男时 女时])
  python cast.py bazi-liunian 2000 1 1 1 2026 10    八字·流年深度(出生年 月 日 性别 起始年 年数; 合冲刑害+岁运+喜忌+评分)
  python cast.py liuyue 2000 1 1 1 2026             八字·流月深度(出生年 月 日 性别 流年; 同上)
  python cast.py mingli-eval [--cat 类别]           MingLi-Bench 本地评测(分品类命中率+随机/众数基线)
  python cast.py yuanqu <年 月 日 时 性别> [经度]        命理·原局取象(Phase1 底座; 事件裁决底层, --json 输出事实层)
  python cast.py event-rules <年 月 日 时 性别> <流年>  命理·事件规则匹配(原局取象→候选→裁决→细化; 单条命中=候选)
  python cast.py liuyao-knowledge [查询词]              六爻·理法知识包(王虎应体系; MCP 未连时离线 RAG 回退, 无参打印说明)
  python cast.py shefu <liuren|meihua|miaogong> <信号...>  射覆·画像速断(大六壬/梅花/苗公射覆)
  python cast.py shiwu <xiaoliuren|liuyao|jinkoujue> <信号...>  失物·寻人(小六壬落宫/六爻财官子孙/金口诀地支生克)

  所有时间起盘的方法均可加 --time "YYYY-MM-DD HH:MM" 指定占时，缺省用当前系统时间。

  报告产出:
  --out <前缀>          跑一遍术法, 直接出 md/html 报告(不落中间文件)
  --report-from <文件>  不重跑术法, 直接读一份按 docs 写好的文案出报告(需与 --out 同用, 首参写术法名)
  --manifest <文件.md>  跑一遍术法, 从盘面 JSON 生成「盘面骨架」(盘图 + 八列总表 + 附录五件)
"""
import os
import sys
import json
import datetime as _dt

# Windows 控制台默认 GBK，遇到 ·•→ 等符号会 UnicodeEncodeError；统一转 UTF-8 输出
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except Exception:
        pass

# 让 libs/ 下的模块(sxtwl 垫片、engines 引擎、各排盘方法)可导入
LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "libs")
sys.path.insert(0, LIB)

from pan import meihua
from pan import xiaoliuren
from pan import touzi
from judge import touzi as touzi_judge
try:
    from data import backtest as touzi_backtest  # 行情数据层可选
except Exception:  # noqa: BLE001 — 数据层未安装时不影响起盘
    touzi_backtest = None
from pan import liuyao
from util import liuyao_knowledge
from pan import bazi
from pan import liuren
from regress import liuren_regress
from pan import jinkoujue
from pan import qimen
from pan import taiyi
from pan import zhiwei
from judge import ziwei_geju
from pan import ziwei_liunian
from judge import ziwei_yanqian
from pan import qizheng
from pan import liunian
from pan import fengshui
from pan import zeri
from pan import hehun
from util import htmlpan
from lifa import almanac
from pan import ziwei_horoscope
from judge import trend
from pan import bazi_liunian
from pan import bazi_json
from util import mingli_eval
from judge import shefu_portrait
from judge import rules
from judge import miaogong_shefu
from judge import shiwu_xunren
from judge import bazi_chain
from judge import liuyao_duanyu
from judge import liuren_zhanshi
from judge import qianshi
from judge import yuanqu
from judge import event_rules
from judge import adjudicator
from judge import refiner
from judge import channel
def _parse_time(args):
    """提取 --time/-t 占时、--lon 经度、--dst 夏令时回拨、--html 可视化、--ref 校验、--zishi 子时换日、--json 结构化双轨、--range 时间不确定枚举、--future 后事年数、--seed 铜钱摇卦种子"""
    dt, lon, dst, html, ref, zishi, json_out, time_range, future, seed = \
        None, None, False, False, False, "same", False, None, 10, None
    out = []
    i = 0
    while i < len(args):
        if args[i] in ("--time", "-t") and i + 1 < len(args):
            s = args[i + 1]
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
                try:
                    dt = _dt.datetime.strptime(s, fmt)
                    break
                except ValueError:
                    continue
            i += 2
        elif args[i] == "--seed" and i + 1 < len(args):
            try:
                seed = int(args[i + 1])
            except ValueError:
                pass
            i += 2
        elif args[i] == "--lon" and i + 1 < len(args):
            try:
                lon = float(args[i + 1])
            except ValueError:
                pass
            i += 2
        elif args[i] in ("--dst", "-dst"):
            dst = True
            i += 1
        elif args[i] == "--html":
            html = True
            i += 1
        elif args[i] == "--ref":
            ref = True
            i += 1
        elif args[i] == "--zishi" and i + 1 < len(args):
            zishi = args[i + 1]
            i += 2
        elif args[i] == "--json":
            json_out = True
            i += 1
        elif args[i] == "--range" and i + 1 < len(args):
            time_range = args[i + 1]
            i += 2
        elif args[i] == "--future" and i + 1 < len(args):
            try:
                future = max(1, int(args[i + 1]))
            except ValueError:
                pass
            i += 2
        else:
            out.append(args[i])
            i += 1
    return out, dt, lon, dst, html, ref, zishi, json_out, time_range, future, seed


def _chain(shufa, pan):
    """打印分段推理链（12 术）。只增不减：不替换、不删减任何原有输出。"""
    try:
        from judge import reasoning_chain
        print()
        print(reasoning_chain.format_chain(reasoning_chain.run(shufa, pan)))
    except Exception as e:  # noqa: BLE001
        print(f"\n【分段推理】{shufa} 链路不可用：{e}")


def main():
    a, dt, lon, dst, html, ref, zishi, json_out, time_range, future, seed = \
        _parse_time(sys.argv[1:])
    cmd = a[0] if a else "meihua-time"
    if cmd in ("meihua-time", "meihua"):
        r = meihua.cast_time(dt)
        print()
        print(meihua.summary(r))
        _chain("梅花", meihua.pan_json(r))
        print()
        print("【取象画像】（本卦/互卦/变卦 三卦合成）")
        print(shefu_portrait._fmt(shefu_portrait.portrait_meihua_pan(r)))
        if json_out:
            print()
            print("【盘面事实层 JSON】schema=meihua-panfact-v1（机读，与上方散文并存）")
            print(json.dumps(meihua.pan_json(r), ensure_ascii=False, indent=2))
        if html:
            htmlpan.meihua_html(r, f"梅花易数_{_dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.html")
    elif cmd == "meihua-num":
        r = meihua.cast_num(a[1:])
        print()
        print(meihua.summary(r))
        _chain("梅花", meihua.pan_json(r))
        if json_out:
            print()
            print("【盘面事实层 JSON】schema=meihua-panfact-v1（机读，与上方散文并存）")
            print(json.dumps(meihua.pan_json(r), ensure_ascii=False, indent=2))
        if html:
            htmlpan.meihua_html(r, f"梅花易数_{_dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.html")
    elif cmd == "meihua-guanwu":
        r = meihua.cast_guanwu(a[1], dt)
        if html:
            htmlpan.meihua_html(r, f"梅花易数_{_dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.html")
    elif cmd == "meihua-shengyin":
        r = meihua.cast_shengyin(a[1], dt)
        if html:
            htmlpan.meihua_html(r, f"梅花易数_{_dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.html")
    elif cmd == "meihua-zishu":
        r = meihua.cast_zishu(a[1], dt)
        if html:
            htmlpan.meihua_html(r, f"梅花易数_{_dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.html")
    elif cmd == "meihua-duanfa":
        r = meihua.cast_duanfa(a[1], a[2] if len(a) > 2 else "南", dt)
        if html:
            htmlpan.meihua_html(r, f"梅花易数_{_dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.html")
    elif cmd == "xiaoliuren":
        detail = xiaoliuren.cast(dt, full=True)
        gong = detail["落宫"]
        print()
        print(xiaoliuren.summary(gong))
        _chain("小六壬", xiaoliuren.pan_json(gong, detail))
        if json_out:
            print()
            print("【盘面事实层 JSON】schema=xiaoliuren-panfact-v1（机读，与上方散文并存）")
            print(json.dumps(xiaoliuren.pan_json(gong, detail), ensure_ascii=False, indent=2))
        if html:
            htmlpan.xiaoliuren_html(
                xiaoliuren.pan_json(gong, detail),
                f"小六壬_{_dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.html")
    elif cmd == "liuyao":
        q = a[1] if len(a) > 1 else "通用"
        ben, bian, dong, r = liuyao.cast(dt, question=q, seed=seed)
        # 一眼摘要卡 + 结构化双轨（借鉴八字/紫微升级）
        print()
        print(liuyao.summary(ben, bian, dong, r, q))
        _chain("六爻", liuyao.pan_json(ben, bian, dong, r, q))
        # 13 类用神断语编译（断语→JSON规则→判定条件→命中/跳过）
        if q != "通用":
            print()
            print("【用神断语编译】典籍断语逐条判定（能判的判、判不了的标 skip）")
            hits, skipped = liuyao_duanyu.find_liuyao(r, q)
            for h in hits:
                print(f"  [{h['verdict']}] {h['text']}（{h['src']}）")
            if not hits:
                print("  （无命中断语）")
        if json_out:
            print()
            print("【盘面事实层 JSON】schema=liuyao-panfact-v1（机读，与上方散文并存）")
            print(json.dumps(liuyao.pan_json(ben, bian, dong, r, q), ensure_ascii=False, indent=2))
        if html:
            htmlpan.liuyao_html(r, ben, bian, dong,
                                f"六爻卦图_{_dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.html")
    elif cmd == "touzi":
        args = a[1:]
        opts, code, i = {}, "", 0
        with_data = False
        register = False
        multi = False
        while i < len(args):
            x = args[i]
            if x in ("--market", "--window", "--windows", "--mode", "--sector",
                     "--out") and i + 1 < len(args):
                opts[x[2:]] = args[i + 1]
                i += 2
            elif x == "--multi":
                multi = True
                i += 1
            elif x == "--with-data":
                with_data = True
                i += 1
            elif x == "--register":
                register = True
                i += 1
            else:
                code = code or x
                i += 1
        if not code:
            print("用法: cast.py touzi <标的> [--market a|etf|gold|crypto|overseas] "
                  "[--window 1d|3d|1w|2w|1m|3m] [--windows 3d,1w,2w,1m,3m | --multi] "
                  "[--mode auto|coin] [--seed N] [--sector 行业] [--with-data] [--register] "
                  "[--out 报告前缀]")
            print("      --multi/--windows：一窗一卦（默认五分档 3日/1周/2周/1月/3月），"
                  "并接入时家四术作横向印证")
            raise SystemExit(2)
        spec = opts.get("windows") or ("3d,1w,2w,1m,3m" if multi else None)
        if spec:
            try:
                mpan = touzi.cast_multi(code, market=opts.get("market", "a"),
                                        windows=spec, dt=dt,
                                        mode=opts.get("mode", "auto"),
                                        seed=seed,
                                        with_data=with_data)
            except ValueError as e:
                print(f"[投资占验] {e}")
                raise SystemExit(2)
            mres = touzi_judge.judge_multi(mpan)
            print()
            print(touzi_judge.summary_multi(mpan, mres, sector=opts.get("sector", "")))
            if register:
                if touzi_backtest is None:
                    print("  后验登记：数据层未安装，跳过")
                else:
                    for pan, row in zip(mpan["窗口"], mres["窗口"]):
                        sub = touzi_judge.judge(pan)
                        _, msg = touzi_backtest.register_prediction(pan, sub)
                        print(f"  后验登记（{row['窗名']}）：{msg}")
            if json_out:
                print()
                print("【多窗盘面事实层 JSON】schema=touzi-multi-panfact-v1（机读，与上方散文并存）")
                out = touzi_judge.pan_fact_multi(mpan)
                out["判定"] = {
                    "窗口": [{k: v for k, v in r.items() if k not in ("术法", "交叉")}
                              for r in mres["窗口"]],
                    "时家": mres["时家"],
                    "风险汇总": mres["风险汇总"],
                    "适配持有期": mres["适配持有期"],
                    "该不该买": mres["该不该买"],
                }
                print(json.dumps(out, ensure_ascii=False, indent=2, default=str))
            if opts.get("out"):
                from util import touzi_report
                md_p, html_p, hits = touzi_report.emit(
                    mpan, mres, opts.get("sector", ""), opts["out"])
                print(f"\n【报告】已生成：\n  {md_p}\n  {html_p}")
                if hits:
                    print("  ⚠ 正文仍有内部标识：" + "；".join(hits[:3]))
            return
        try:
            pan = touzi.cast(code, market=opts.get("market", "a"),
                             window=opts.get("window", "1w"), dt=dt,
                             mode=opts.get("mode", "auto"),
                             seed=seed,
                             with_data=with_data)
        except ValueError as e:
            print(f"[投资占验] {e}")
            raise SystemExit(2)
        res = touzi_judge.judge(pan)
        print()
        print(touzi_judge.summary(pan, res, sector=opts.get("sector", "")))
        if register:
            if touzi_backtest is None:
                print("  后验登记：数据层未安装，跳过")
            else:
                _, msg = touzi_backtest.register_prediction(pan, res)
                print(f"  后验登记：{msg}")
        if json_out:
            print()
            print("【盘面事实层 JSON】schema=touzi-panfact-v1（机读，与上方散文并存）")
            out = touzi_judge.pan_fact(pan)
            if "数据侧" in res:
                out["数据侧"] = res["数据侧"]
            if "数据交叉验证" in res:
                out["数据交叉验证"] = res["数据交叉验证"]
            print(json.dumps(out, ensure_ascii=False, indent=2))
    elif cmd == "touzi-check":
        # 投资后验：扫描到期预测，自动拉行情回填四态裁决
        if touzi_backtest is None:
            print("[投资后验] 数据层未安装，无法回填")
            raise SystemExit(2)
        report = touzi_backtest.auto_check()
        print(f"【投资后验自动回填】扫描 {report['scanned']} 条待裁决："
              f"回填 {report['filled']}，未到期跳过 {report['skipped']}，失败 {report['failed']}")
        for d in report["details"]:
            print(f"  · {d}")
    elif cmd == "bazi":
        a, _qs = _strip_flag(a, "--qianshi")
        args = [int(x) for x in a[1:]]
        gender = args[6] if len(args) > 6 else 1
        # 时间不确定：逐分钟枚举候选（--range "HH:MM-HH:MM"），标稳定柱/变化柱
        if time_range and len(args) >= 3:
            print(bazi_json._fmt_range(bazi_json.enumerate_range(
                args[0], args[1], args[2], time_range,
                args[3] if len(args) > 3 else 1, lon=lon, dst=dst)))
        else:
            if args:
                b = bazi.cast(*args, lon=lon, dst=dst, zishi=zishi)
            else:
                b = bazi.cast(lon=lon, dst=dst, zishi=zishi)
            # 一眼摘要卡（五行统计/宫位/大运地势吉凶，借鉴卜易居/元亨利贞的「看得懂」层）
            if len(args) >= 3:
                print()
                print(bazi_json._fmt_summary(bazi_json.summary_card(
                    args[0], args[1], args[2],
                    args[3] if len(args) > 3 else 12,
                    args[4] if len(args) > 4 else 0,
                    args[5] if len(args) > 5 else 0,
                    gender, lon=lon, dst=dst)))
            # P1：旺衰量化得分 + 格局成破救应 + 干支合化判断
            if len(args) >= 3:
                print()
                bazi_liunian.mingli_analysis(args[0], args[1], args[2],
                                             args[3] if len(args) > 3 else 12,
                                             args[4] if len(args) > 4 else 0,
                                             args[5] if len(args) > 5 else 0,
                                             gender)
            # 推演链（推演链）：五行力量量化 → 旺衰五档 → 用神五法
            # 与上方「四指标加权」互补：本链是权威推演链，四指标作交叉印证
            if args:
                print()
                print(bazi_chain.print_chain_report(bazi_chain.quad_from_eightchar(b)))
                _chain("八字", bazi_json.cast_json(
                    args[0], args[1], args[2],
                    args[3] if len(args) > 3 else 12,
                    args[4] if len(args) > 4 else 0,
                    args[5] if len(args) > 5 else 0,
                    gender, lon=lon, dst=dst))
            # 前事反推（命理文案第 8 段「时间节奏」的回溯半段；三术各走各的通道）
            if _qs and args:
                _print_qianshi("八字", args[0], args[1], args[2],
                               args[3] if len(args) > 3 else 12, gender, lon)
            # 结构化双轨：盘面事实层 JSON（--json，与散文并存，机读可校验）
            if json_out and len(args) >= 3:
                print()
                print("【盘面事实层 JSON】schema=bazi-panfact-v1（机读，与上方散文并存）")
                print(bazi_json._fmt_json(bazi_json.cast_json(
                    args[0], args[1], args[2],
                    args[3] if len(args) > 3 else 12,
                    args[4] if len(args) > 4 else 0,
                    args[5] if len(args) > 5 else 0,
                    gender, lon=lon, dst=dst)))
            if html:
                htmlpan.bazi_html(b, gender, f"八字命盘_{_dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.html")
    elif cmd == "liuren":
        q = a[1] if len(a) > 1 else ""
        r = liuren.cast(dt)
        print()
        print(liuren.summary(r))
        _chain("大六壬", liuren.pan_json(r))
        # 11 类类神分类占断（取类神→专条→三传始终→急迟应期）
        if q in liuren_zhanshi.SHI:
            print()
            res = liuren_zhanshi.zhanshi_from_dt(dt, r, q)
            print(f"【分类占断】问事={q} 总分{res['score']:+d} 趋势={res['trend']}")
            _ls = "、".join(f"{x['name']}({x['where']},{x['qi']})" for x in res["leishen"])
            print(f"  类神：{_ls}")
            for f in res["facts"]:
                print(f"    [{f['tone']:+d}] {f['code']}（{f['src']}）")
            for c in res["course"]:
                print(f"    [{c['tone']:+d}] {c['code']} {c['args'].get('shape','')}（{c['src']}）")
            if res["pace"]:
                print(f"    急迟：{res['pace']['code']}")
            if res["timing"]:
                print(f"    应期：{'、'.join(t['code'] for t in res['timing'])}")
        print()
        print("【取象画像】（三传地支+天将 合成）")
        print(shefu_portrait._fmt(shefu_portrait.portrait_liuren_sanchuan(r.get("三傳", {}))))
        if json_out:
            print()
            print("【盘面事实层 JSON】schema=liuren-panfact-v1（机读，与上方散文并存）")
            print(json.dumps(liuren.pan_json(r), ensure_ascii=False, indent=2))
        if html:
            htmlpan.liuren_html(r, f"大六壬_{_dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.html")
        if ref:
            print()
            print("【交叉校验 · 独立九宗门实现 vs 引擎】")
            print(liuren_regress.format_cross_check(liuren_regress.cross_check_ref(dt)))
    elif cmd == "jinkoujue":
        # 大六壬·金口诀：jinkoujue [地分/方位]（地分缺省取时支，可传子/午/北/南等）
        difen = a[1] if len(a) > 1 else None
        r = jinkoujue.cast(dt, difen)
        jinkoujue.print_pan(r)
        print()
        print(jinkoujue.summary(r))
        _chain("金口诀", jinkoujue.pan_json(r))
        if html:
            htmlpan.jinkoujue_html(
                jinkoujue.pan_json(r),
                f"金口诀_{_dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.html")
        # 射覆门（测物/来意，不押物名；断卦以用爻为准，此处按地分/贵神/人元干展示原始信号）
        _four = r["四位"]
        _df_zhi = _four["地分"]["符号"]
        _gs_name = _four["贵神"]["名"]
        _ry_gan = _four["人元"]["符号"]
        print()
        print("【射覆门】（测物/来意，不押物名）")
        print(f"  地支类象：{rules.jinkoujue_shefu_zhilei(_df_zhi)['result'] or '—'}")
        print(f"  贵神类象：{rules.jinkoujue_shefu_guishen(_gs_name)['result'] or '—'}")
        print(f"  颜色/数目/所在：{rules.jinkoujue_shefu_yanse_shumu(_ry_gan, _df_zhi, _four['将神']['五行'])['result']}")
        _ly = shefu_portrait.jinkoujue_laiyi(_four["人元"]["五行"], _four["将神"]["五行"])
        print(f"  占来意：{_ly['来意']} [出处：{_ly['出处']}]")
        print()
        print("【多象合成画像】（四位三象源聚合：贵神+将神+地分）")
        print(shefu_portrait._fmt(shefu_portrait.portrait_jinkoujue(_four)))
        if json_out:
            print()
            print("【盘面事实层 JSON】schema=jinkoujue-panfact-v1（机读，与上方散文并存）")
            print(json.dumps(jinkoujue.pan_json(r), ensure_ascii=False, indent=2))
    elif cmd == "qimen":
        r = qimen.cast(dt)
        print()
        print(qimen.summary(r))
        _chain("奇门", qimen.pan_json(r))
        if json_out:
            print()
            print("【盘面事实层 JSON】schema=qimen-panfact-v1（机读，与上方散文并存）")
            print(json.dumps(qimen.pan_json(r), ensure_ascii=False, indent=2))
        if html:
            htmlpan.qimen_html(r.get("時家奇門", {}), f"奇门遁甲_{_dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.html")
    elif cmd == "taiyi":
        # 太乙神数：--ji 0-5(计式) --method 0-3(积年法) --game(运筹博弈) --full(全字段JSON)
        ji_style, method, game, full = 0, 0, False, False
        i = 1
        while i < len(a):
            if a[i] == "--ji" and i + 1 < len(a):
                ji_style = int(a[i + 1]); i += 2
            elif a[i] == "--method" and i + 1 < len(a):
                method = int(a[i + 1]); i += 2
            elif a[i] == "--game":
                game = True; i += 1
            elif a[i] == "--full":
                full = True; i += 1
            else:
                i += 1
        r = taiyi.cast(dt, ji_style=ji_style, method=method, game=game, full=full)
        print()
        print(taiyi.summary(r))
        _chain("太乙", taiyi.pan_json(r))
        if json_out:
            print()
            print("【盘面事实层 JSON】schema=taiyi-panfact-v1（机读，与上方散文并存）")
            print(json.dumps(taiyi.pan_json(r), ensure_ascii=False, indent=2))
        if html and r:
            htmlpan.taiyi_html(r, f"太乙神数_{_dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.html")
    elif cmd == "zhiwei":
        a, _qs = _strip_flag(a, "--qianshi")
        args = [int(x) for x in a[1:]]
        r = zhiwei.cast(args[0], args[1], args[2], args[3], args[4] if len(args) > 4 else 1, lon=lon, dst=dst)
        zhiwei.print_pan(r)
        # 一眼摘要卡（命宫/身宫/四化/三方四正，借鉴八字升级的「一眼看懂」层）
        print()
        print(zhiwei.summary(r))
        _chain("紫微", {"schema": "ziwei-panfact-v1", **r})
        # 飞星四化全景（循环忌/忌冲）
        print()
        print(zhiwei.format_feixing(zhiwei.feixing_panorama(r)))
        # 结构化双轨：盘面事实层 JSON（--json，机读可校验，与散文并存）
        if json_out:
            print()
            print("【盘面事实层 JSON】schema=ziwei-panfact-v1（机读，与上方散文并存）")
            print(json.dumps({"schema": "ziwei-panfact-v1", **r}, ensure_ascii=False, indent=2))
        # 格局判定（结构化规则，出处《紫微斗数全书》，断卦按格局名 Grep 原文佐证）
        _hits = ziwei_geju.judge_patterns(r)
        print()
        print("[紫微格局] " + ziwei_geju.format_patterns(_hits))
        # 运限（大限已随命盘输出；此处补流年/流月/流日/流时四化+流曜）
        _target = dt.strftime("%Y-%m-%d") if dt else None
        _gender = args[4] if len(args) > 4 else 1
        print()
        print(ziwei_horoscope.format_horoscope(
            ziwei_horoscope.horoscope(args[0], args[1], args[2], args[3], _gender, target=_target)))
        if _qs:
            _print_qianshi("紫微", args[0], args[1], args[2], args[3],
                           args[4] if len(args) > 4 else 1, lon)
        if html:
            htmlpan.zhiwei_html(r, f"紫微斗数命盘_{_dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.html")
    elif cmd == "zhiwei-liunian":
        args = [int(x) for x in a[1:]]
        _target_year = args[5] if len(args) > 5 else (dt.year if dt else _dt.datetime.now().year)
        _r = ziwei_liunian.diji_scan(args[0], args[1], args[2], args[3], args[4], _target_year)
        print(ziwei_liunian.format_scan(_r))
    elif cmd == "zhiwei-yanqian":
        args = [int(x) for x in a[1:6]]
        evs = a[6] if len(a) > 6 else ""
        events = [(int(y), t.strip()) for y, t in (p.split(":", 1) for p in evs.split(",") if ":" in p)]
        if not events:
            print("用法: zhiwei-yanqian 年 月 日 时 性别 \"年份:类型,年份:类型\"（类型: 婚/子/升/财/破财/病/灾）")
        else:
            _r = ziwei_yanqian.validate_events(args[0], args[1], args[2], args[3], args[4], events)
            print(ziwei_yanqian.format_validate(_r))
    elif cmd == "qianshi":
        # 命理三术·主动反推前事：qianshi <年 月 日 时 性别> [经度]（经度也可用 --lon）
        args = [int(x) for x in a[1:6]]
        qlon = float(a[6]) if len(a) > 6 else lon
        m = qianshi.all_qianshi(*args, lon=qlon)
        print(qianshi.format_qianshi(m))
        if json_out:
            print()
            print("【前事反推 JSON】")
            print(json.dumps(m, ensure_ascii=False, indent=2, default=str))
    elif cmd == "yuanqu":
        # 原局取象抽取（Phase1 底座）：yuanqu <年 月 日 时 性别> [经度]
        args = [int(x) for x in a[1:6]]
        ylon = float(a[6]) if len(a) > 6 else lon
        m = yuanqu.yuanqu(*args, lon=ylon)
        print(yuanqu.format_yuanqu(m, short=False))
        if json_out:
            print()
            print("【原局取象 JSON】")
            print(json.dumps(m, ensure_ascii=False, indent=2, default=str))
    elif cmd == "event-rules":
        # 事件标签候选（Phase2 规则库）：event-rules <年 月 日 时 性别> <流年>
        import io as _io
        import contextlib as _cl
        args = [int(x) for x in a[1:6]]
        year = int(a[6]) if len(a) > 6 else None
        if year is None:
            print("用法：event-rules <年 月 日 时 性别> <流年>  （单条命中=候选，共振裁决见 Phase 3）")
        else:
            y, mo, d, hour, gender = args
            m = yuanqu.yuanqu(y, mo, d, hour, gender)
            print(yuanqu.format_yuanqu(m, short=True))
            print()
            with _cl.redirect_stdout(_io.StringIO()):
                facts = event_rules.build_facts(y, mo, d, hour, gender, year)
                cands = event_rules.match_rules(facts)
            print(event_rules.format_candidates(cands, year))
            # Phase 3：共振裁决 + 取象细化（完整链路：原局→候选→裁决→细化）
            adj = adjudicator.adjudicate(cands, facts)
            print()
            print(adjudicator.format_adjudicated(adj, year))
            ref = refiner.get_default_refiner().refine(adj, facts, top_n=3)
            print()
            print(refiner.format_refined(ref))
            if json_out:
                print()
                print("【事件候选 JSON】")
                print(json.dumps(cands, ensure_ascii=False, indent=2, default=str))
                print("【共振裁决 JSON】")
                print(json.dumps(adj, ensure_ascii=False, indent=2, default=str))
                print("【取象细化 JSON】")
                print(json.dumps(ref, ensure_ascii=False, indent=2, default=str))
    elif cmd == "events":
        # 命理三术·事件级前事反推 + 后事预测：events <年 月 日 时 性别> [经度]
        # 八字/紫微/七政 三通道独立、不融合（Phase 4 批次 4B）；--future N 控后事年数
        args = [int(x) for x in a[1:6]]
        elon = float(a[6]) if len(a) > 6 else lon
        y, mo, d, hour, gender = args
        m = channel.all_channels(y, mo, d, hour, gender, lon=elon, future_years=future)
        print(channel.format_channels(m))
        if json_out:
            print()
            print("【三术事件通道 JSON】")
            print(json.dumps(m, ensure_ascii=False, indent=2, default=str))
    elif cmd == "qizheng":
        # 七政四余·果老星宗（可 --time 指定占时；--qianshi 需配 --birth）
        a, _qs = _strip_flag(a, "--qianshi")
        s = dt.strftime("%Y-%m-%d %H:%M") if dt else None
        r = qizheng.qizheng_pan(s, lon=lon) if lon is not None else qizheng.qizheng_pan(s)
        print(qizheng.format_output(r))
        # 一眼摘要卡 + 结构化双轨（借鉴八字/紫微升级）
        print()
        print(qizheng.summary(r))
        _chain("七政四余", {"schema": "qizheng-panfact-v1", **r})
        if _qs:
            _b = _birth_of(a)
            if not _b:
                print("\n【前事反推】七政四余需要出生资料："
                      "--qianshi --birth \"1990-05-15 10:00\" [--gender 1]")
            else:
                _print_qianshi("七政", *_b, lon=lon, label="七政四余")
        if html:
            htmlpan.qizheng_html(
                {"schema": "qizheng-panfact-v1", **r},
                f"七政四余_{_dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.html")
        if json_out:
            print()
            print("【盘面事实层 JSON】schema=qizheng-panfact-v1（机读，与上方散文并存）")
            print(json.dumps({"schema": "qizheng-panfact-v1", **r}, ensure_ascii=False, indent=2))
    elif cmd == "qizheng-liunian":
        # 七政四余·流年大限小限：<出生年> <命宫地支> [流年年份]
        birth_year = int(a[1]) if len(a) > 1 else _dt.datetime.now().year
        ming_gong = a[2] if len(a) > 2 else "子"
        ln_year = int(a[3]) if len(a) > 3 else _dt.datetime.now().year
        calc = liunian.LiuNianCalculator()
        birth_data = {"出生年份": birth_year, "命宫地支": ming_gong, "星曜位置": {}}
        print(json.dumps(calc.analyze_liu_nian(birth_data, ln_year), ensure_ascii=False, indent=2))
    elif cmd == "fengshui":
        # 风水·八宅/玄空飞星：<出生年> [坐向] [性别男/女]
        year = int(a[1]) if len(a) > 1 else _dt.datetime.now().year
        direction = a[2] if len(a) > 2 else None
        gender = a[3] if len(a) > 3 else "男"
        r = fengshui.fengshui_pan(year, direction, gender)
        print(fengshui.format_output(r))
        print()
        print(fengshui.summary(r))
        _chain("风水", fengshui.pan_json(r))
        if json_out:
            print()
            print("【盘面事实层 JSON】schema=fengshui-panfact-v1（机读，与上方散文并存）")
            print(json.dumps(fengshui.pan_json(r), ensure_ascii=False, indent=2))
        if html:
            htmlpan.fengshui_html(
                r, f"风水_{_dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.html")
    elif cmd == "zeri":
        # 择日·建除黄道神煞（可 --time 指定查询日；[事项] 婚嫁/开业/动土/出行/搬家/考试/求医/祭祀）
        event = a[1] if len(a) > 1 else "general"
        if dt:
            y, m, d, h = dt.year, dt.month, dt.day, dt.hour
        else:
            now = _dt.datetime.now()
            y, m, d, h = now.year, now.month, now.day, now.hour
        r = zeri.get_day_summary(y, m, d, event, h)
        print(zeri.format_output(r, event))
        print()
        print(zeri.summary(r))
        _chain("择日", zeri.pan_json(r))
        if html:
            htmlpan.zeri_html(
                zeri.pan_json(r),
                f"择日_{_dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.html")
        if json_out:
            print()
            print("【盘面事实层 JSON】schema=zeri-panfact-v1（机读，与上方散文并存）")
            print(json.dumps(zeri.pan_json(r), ensure_ascii=False, indent=2))
        # 老黄历补全（彭祖百忌/值神/吉神方位/胎神/冲煞/宜忌，出处《协纪辨方书》）
        print()
        print(almanac.format_almanac(almanac.almanac(y, m, d)))
    elif cmd == "zeri-month":
        # 择日·按月推荐吉日：zeri-month <YYYY-MM> [事项] [数量]
        if dt:
            y, m = dt.year, dt.month
            event = a[1] if len(a) > 1 else "general"
            limit = int(a[2]) if len(a) > 2 else 10
        else:
            y, m = map(int, a[1].split("-")) if len(a) > 1 else (_dt.datetime.now().year, _dt.datetime.now().month)
            event = a[2] if len(a) > 2 else "general"
            limit = int(a[3]) if len(a) > 3 else 10
        ji = zeri.tui_jian_ji_ri(y, m, event, limit)
        print(f"【{y}年{m}月吉日推荐】（{event}）")
        for i, jr in enumerate(ji, 1):
            print(f"  {i}. {jr['日期']}  评分 {jr['综合评分']}/100（{jr['等级']}）建除:{jr['建除']} 黄道:{jr['黄道']}")
        if not ji:
            print("  本月无吉日推荐")
    elif cmd == "hehun":
        # 八字合婚：hehun <男年 男月 男日 女年 女月 女日> [男时 女时]（时可选，缺省按午时+降级）
        args = [int(x) for x in a[1:]]
        if len(args) < 6:
            print("用法: hehun <男年 男月 男日 女年 女月 女日> [男时 女时]")
        else:
            h1 = args[6] if len(args) > 6 else None
            h2 = args[7] if len(args) > 7 else None
            _hh = hehun.cast(args[0], args[1], args[2], args[3], args[4], args[5], h1, h2)
            if json_out:
                print()
                print("【盘面事实层 JSON】schema=hehun-panfact-v1（机读，与上方散文并存）")
                print(json.dumps(hehun.pan_json(_hh), ensure_ascii=False, indent=2))
    elif cmd == "bazi-liunian":
        # 八字·流年深度：bazi-liunian <出生年 月 日 性别> [起始年] [年数]（合冲刑害+岁运+喜忌+评分）
        args = [int(x) for x in a[1:]]
        y = args[0] if len(args) > 0 else None
        mo = args[1] if len(args) > 1 else None
        d = args[2] if len(args) > 2 else None
        gender = args[3] if len(args) > 3 else 1
        start = args[4] if len(args) > 4 else None
        n = args[5] if len(args) > 5 else 10
        bazi_liunian.liunian_deep(y, mo, d, gender, start, n)
        if html and y is not None:
            t = trend.liunian_trend(y, mo, d, gender, start, n)
            htmlpan.liunian_trend_html(t, f"八字流年趋势_{_dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.html")
    elif cmd == "liuyue":
        # 八字·流月深度：liuyue <出生年 月 日 性别> [流年]（合冲刑害+岁运+喜忌+评分）
        args = [int(x) for x in a[1:]]
        y = args[0] if len(args) > 0 else None
        mo = args[1] if len(args) > 1 else None
        d = args[2] if len(args) > 2 else None
        gender = args[3] if len(args) > 3 else 1
        year = args[4] if len(args) > 4 else None
        bazi_liunian.liuyue_deep(y, mo, d, gender, year)
    elif cmd == "mingli-eval":
        # MingLi-Bench 本地评测：mingli-eval [--cat 类别]（分品类/总体命中率 + 随机/众数基线）
        _filter = None
        if "--cat" in a:
            _i = a.index("--cat")
            if _i + 1 < len(a):
                _filter = a[_i + 1]
        mingli_eval.analyze(cat_filter=_filter)
    elif cmd == "liuyao-knowledge":
        # 六爻理法知识包（王虎应体系，MCP 未连接时离线 RAG 回退）
        q = a[1] if len(a) > 1 else ""
        if not q:
            print(liuyao_knowledge.__doc__)
        else:
            print(f"[六爻理法知识包] 检索「{q}」\n")
            for r in liuyao_knowledge.search(q):
                jx = f"（{r['吉凶']}）" if r["吉凶"] != "—" else ""
                print(f"[{r['score']:.1f}] ({r['类型']}) {r['名称']}{jx}")
                print(f"    {r['断语']}")
                print(f"    〔原文〕{r['原文']}  — {r['出处']}")
    elif cmd == "shefu":
        # 射覆：shefu liuren <天将...> / shefu meihua <卦...> / shefu miaogong <日干> <发用支> <发用天将> [课体] [旺相] [五行]
        sub = a[1] if len(a) > 1 else ""
        sig = a[2:]
        _sf = None
        if sub == "liuren":
            _sf = shefu_portrait.portrait_liuren(sig)
            print(shefu_portrait._fmt(_sf))
        elif sub == "meihua":
            _sf = shefu_portrait.portrait_meihua(sig)
            print(shefu_portrait._fmt(_sf))
        elif sub == "miaogong":
            # 苗公射覆画像（大六壬：天将临辰物类 + 课体物性 + 形状/颜色/新旧/五行物类）
            if len(sig) < 3:
                print("用法：shefu miaogong <日干> <发用支> <发用天将> [课体] [旺相] [五行]")
            else:
                keti = sig[3] if len(sig) > 3 else ""
                ws = sig[4] if len(sig) > 4 else ""
                wx = sig[5] if len(sig) > 5 else ""
                print(miaogong_shefu._fmt(miaogong_shefu.portrait_liuren(sig[0], sig[1], sig[2], keti, ws, wx)))
        else:
            _sf = shefu_portrait.portrait([(x, 1.0) for x in sig])
            print(shefu_portrait._fmt(_sf))
        if json_out and _sf is not None:
            print()
            print("【盘面事实层 JSON】schema=shefu-panfact-v1（机读，与上方散文并存）")
            print(json.dumps(shefu_portrait.pan_json(sub or "通用", _sf), ensure_ascii=False, indent=2))
    elif cmd == "shiwu":
        # 失物·寻人：shiwu xiaoliuren <落宫> / shiwu liuyao <卦宫> <财爻状态> <官鬼状态> [子孙状态] [财爻五行] / shiwu jinkoujue <地支> [生克]
        sub = a[1] if len(a) > 1 else ""
        sig = a[2:]
        _sw = None
        if sub == "xiaoliuren":
            _sw = shiwu_xunren.portrait_shiwu("xiaoliuren", 落宫=sig[0] if sig else "")
            print(shiwu_xunren._fmt(_sw))
        elif sub == "jinkoujue":
            _sw = shiwu_xunren.portrait_shiwu(
                "jinkoujue", 地支=sig[0] if sig else "", 生克=sig[1] if len(sig) > 1 else "")
            print(shiwu_xunren._fmt(_sw))
        elif sub == "liuyao":
            gong = sig[0] if sig else ""
            cai = sig[1] if len(sig) > 1 else ""
            gui = sig[2] if len(sig) > 2 else ""
            zisun = sig[3] if len(sig) > 3 else ""
            cai_wx = sig[4] if len(sig) > 4 else ""
            _sw = {
                "综合断": shiwu_xunren.liuyao_shiwu_duan(cai, gui, zisun, gong),
                "方位": shiwu_xunren.liuyao_shiwu_fangwei(gong) if gong else None,
                "藏处": shiwu_xunren.liuyao_shiwu_cangchu(cai_wx) if cai_wx else None,
            }
            print(shiwu_xunren._fmt(_sw))
        else:
            print("用法：shiwu xiaoliuren <落宫> / shiwu liuyao <卦宫> <财爻状态> <官鬼状态> [子孙状态] [财爻五行] / shiwu jinkoujue <地支> [生克]")
        if json_out and _sw is not None:
            print()
            print("【盘面事实层 JSON】schema=shiwu-panfact-v1（机读，与上方散文并存）")
            print(json.dumps(shiwu_xunren.pan_json(sub, _sw), ensure_ascii=False, indent=2))
    else:
        print(__doc__)


def _cmd_of(argv):
    """命令名：第一个非选项参数（与 __main__ 的判定口径一致）。"""
    return next((x for x in argv if not x.startswith("-")), "meihua-time")


def _strip_flag(args, name):
    """摘掉布尔开关，返回（剩余参数, 是否出现）。"""
    return [x for x in args if x != name], name in args


def _opt_value(args, name):
    """取 `--flag value` 的值；缺省 None。"""
    if name not in args:
        return None
    i = args.index(name)
    return args[i + 1] if i + 1 < len(args) else None


def _birth_of(args, default_gender=1):
    """`--birth "YYYY-MM-DD HH:MM"`（可配 `--gender 1|0`）→ (年, 月, 日, 时, 性别)。"""
    s = _opt_value(args, "--birth")
    if not s:
        return None
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            d = _dt.datetime.strptime(s, fmt)
        except ValueError:
            continue
        g = _opt_value(args, "--gender")
        try:
            return d.year, d.month, d.day, d.hour, int(g) if g is not None else default_gender
        except ValueError:
            return d.year, d.month, d.day, d.hour, default_gender
    return None


def _print_qianshi(art, y, mo, d, hour, gender, lon=None, label=None):
    """命理文案的「前事反推」段：单术独立通道，前事回溯 + 后事观察刻度。

    三术各走各的通道、不融合；前事只用于回溯验证断法，不当成事实陈述；
    后事是观察刻度，不是承诺日期。
    """
    try:
        from judge import channel
        ch = channel.run_channel(art, y, mo, d, hour, gender, lon=lon)
    except Exception as e:  # noqa: BLE001 — 前事不可用不阻断原局输出
        print(f"\n【前事反推】{label or art}通道不可用：{e}")
        return
    print()
    print(f"【前事反推】{label or art}通道（出生 {y}-{mo:02d}-{d:02d} {hour}时，"
          f"性别{'男' if gender else '女'}）")
    print("  事件级：单条命中=候选，按共振裁决排序（★高 ☆中 ·低）；只按盘面信号排序，"
          "不知实际发生了什么，请对照事实验证。")
    print(channel.format_channel(ch, y))
    print("  说明：前事用于验证断法，不当事实陈述；后事是观察刻度，不是承诺日期。")


def _capture(argv):
    """跑一遍命令并旁路捕获 stdout（照常打印），作为报告的唯一数据源。"""
    import io as _io

    old_argv, old_stdout, argv0 = sys.argv, sys.stdout, sys.argv[:1]
    buf = _io.StringIO()

    class _Tee(_io.TextIOBase):
        def write(self, s):
            buf.write(s)
            return old_stdout.write(s)

        def flush(self):
            old_stdout.flush()

    try:
        sys.argv = argv0 + list(argv)
        sys.stdout = _Tee()
        from util import gatewrap
        gatewrap.run(main)
    finally:
        sys.stdout = old_stdout
        sys.argv = old_argv
    return buf.getvalue()


def _take_opt(argv, name):
    """取出 `--flag value`，返回（其余参数, 值）；缺值返回 None。"""
    if name not in argv:
        return argv, None
    i = argv.index(name)
    if i + 1 >= len(argv):
        return argv[:i], None
    return argv[:i] + argv[i + 2:], argv[i + 1]


def _run_with_report(argv, out):
    """跑一遍术法，把终端输出直接交给报告产线（不落中间文件）。"""
    from util import report_adapter

    cmd = _cmd_of(argv)
    shufa = report_adapter.shufa_of(cmd)
    md_p, html_p = report_adapter.emit(shufa, _capture(argv), out)
    print(f"\n【报告】已生成（{shufa}）：\n  {md_p}\n  {html_p}")


def _report_from_source(cmd, src, out):
    """只读一份按 docs 写好的文案文件，装配报告（不重跑术法）。"""
    from util import report_adapter

    shufa = report_adapter.shufa_of(cmd)
    md_p, html_p = report_adapter.emit_from_source(shufa, src, out)
    print(f"【报告】已由文案装配（{shufa}·未重跑术法）：\n  {src}\n  {md_p}\n  {html_p}")


def _run_with_manifest(argv, out_md):
    """跑一遍术法，从盘面 JSON 生成底账骨架（盘图 + 八列总表 + 附录五件）。"""
    from util import report_adapter

    cmd = _cmd_of(argv)
    shufa = report_adapter.shufa_of(cmd)
    if "--json" not in argv:          # 骨架只认盘面 JSON，故强制打开结构化输出
        argv = list(argv) + ["--json"]
    path = report_adapter.manifest_doc(shufa, _capture(argv), out_md)
    print(f"\n【盘面骨架】已生成（{shufa}）：\n  {path}")
    print("  下一步：逐行判通道／程度／落段／说明，再跑 tests/fcfv_test.py 验收五率。")


if __name__ == "__main__":
    from util import gatewrap

    _argv = sys.argv[1:]
    _cmd = _cmd_of(_argv)
    if "--manifest" in _argv:
        _rest, _md = _take_opt(_argv, "--manifest")
        if not _md:
            print("用法：cast.py <术法> --manifest <骨架.md>（如 d:/work/六爻_骨架.md）")
            raise SystemExit(2)
        _run_with_manifest(_rest, _md)
        raise SystemExit(0)
    if "--report-from" in _argv:
        _rest, _src = _take_opt(_argv, "--report-from")
        _, _out = _take_opt(_rest, "--out")
        if not _src or not _out or _cmd.endswith((".md", ".txt")):
            print("用法：cast.py <术法> --report-from <文案文件> --out <报告前缀>")
            raise SystemExit(2)
        _report_from_source(_cmd, _src, _out)
        raise SystemExit(0)
    if _cmd != "touzi" and "--out" in _argv:
        _rest, _out = _take_opt(_argv, "--out")
        if _out:
            _run_with_report(_rest, _out)
        else:
            print("用法：--out <报告前缀>（如 d:/work/test_report）")
        raise SystemExit(0)
    gatewrap.run(main)
