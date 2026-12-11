# -*- coding: utf-8 -*-
"""对抗判别器（GAN 式独立复核）

借鉴 评估参考「独立评估者」：不是 self-eval，而是用**独立规则链**从原始数据重推核心判断，
专门找主判的矛盾（判别器尝试反驳主判）。与「回归自检」（排盘正确性 parity）互补——
回归只查「盘排得对不对」，本模块查「断语下得自不自洽、有无与独立口径分歧」。

用法:
  python libs/adversarial.py 2001 9 22 4 0 0 1     # 八字·对抗复核
  import adversarial; adversarial.bazi(2001, 9, 22, 4, 0, 0, 1)
"""
import sys
import io
import contextlib


def bazi(y, mo, d, hh=12, mi=0, ss=0, gender=1):
    """八字对抗复核：独立「旺相休囚死+得地得生得势」重推 vs 主路径「四指标加权」。

    返回 {矛盾[], verdict, 主判{}, 独立判{}}。有矛盾 → verdict 存疑，断卦须降级并标「信号冲突，仅供参考」。
    """
    from pan import bazi_liunian
    from judge import bazi_evaluator
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        main = bazi_liunian.mingli_analysis(y, mo, d, hh, mi, ss, gender)
    indep = bazi_evaluator.derive_from_solar(y, mo, d, hh, mi, ss, gender)

    ws_m, ws_i = main["旺衰"]["档次"], indep["旺衰"]
    gj_m = main["格局"]["格局"]
    gj_i = indep["格局"].replace("格", "")
    xi_m, xi_i = set(main["喜"]), set(indep["喜"])

    findings = []
    # 旺衰：方向必须一致（弱 vs 强 = 硬矛盾；弱 vs 中和偏弱 = 边界差异）
    same_dir = ("弱" in ws_m and "弱" in ws_i) or ("强" in ws_m and "强" in ws_i)
    if not same_dir:
        findings.append(f"旺衰分歧：主判「{ws_m}」vs 独立判「{ws_i}」（旺相休囚死口径）")
    # 格局
    if gj_m != gj_i:
        findings.append(f"格局分歧：主判「{gj_m}」vs 独立判「{gj_i}」")
    # 喜忌（喜印比 vs 喜财官食伤 自洽性，独立口径独立判定）
    if xi_m != xi_i:
        findings.append(f"喜忌分歧：主判喜{''.join(sorted(xi_m))} vs 独立喜{''.join(sorted(xi_i))}")

    verdict = "存疑（判别器反驳成功，须降级/复核）" if findings else "通过（主判与独立重推一致）"
    return {"术": "八字", "矛盾": findings, "verdict": verdict, "降级": bool(findings),
            "主判": {"旺衰": ws_m, "格局": gj_m, "喜": sorted(xi_m)},
            "独立判": {"旺衰": ws_i, "格局": gj_i, "喜": sorted(xi_i)},
            "替代解释": "或主判「四指标加权」更贴近实际，旺相休囚死口径偏保守" if findings else "",
            "反证条件": "若流年大运印证独立判之喜忌，则主判须修正" if findings else "",
            "还缺证据": "缺调候用神与实际事件回验" if findings else ""}


def format_review(r):
    lines = [f"【对抗判别器·{r.get('术', '八字')}】{r['verdict']}"]
    if "主判" in r and isinstance(r["主判"], dict):
        lines.append("  主判：" + "；".join(f"{k}「{v}」" for k, v in r["主判"].items()))
        lines.append("  独立：" + "；".join(f"{k}「{v}」" for k, v in r["独立判"].items()))
    if r["矛盾"]:
        for f in r["矛盾"]:
            lines.append(f"  ⚠ {f}")
    for k in ("替代解释", "反证条件", "还缺证据"):
        if r.get(k):
            lines.append(f"  {k}：{r[k]}")
    if not r["矛盾"]:
        lines.append("  · 无矛盾，主判稳健")
    return "\n".join(lines)


# ==================== 扩术：六爻 / 奇门 / 大六壬 / 紫微 ====================

def _pack(shufa, findings, main, indep, alt, refute, missing):
    return {"术": shufa,
            "矛盾": findings,
            "verdict": "存疑（判别器反驳成功，须降级/复核）" if findings else "通过（主判与独立重推一致）",
            "主判": main, "独立判": indep,
            "替代解释": alt if findings else "",
            "反证条件": refute if findings else "",
            "还缺证据": missing if findings else "",
            "降级": bool(findings)}


def liuyao(pan):
    """六爻对抗复核：主判「综合评分吉凶」vs 独立「用神旺衰+世应+忌神」符号重算。"""
    a = (pan or {}).get("分析") or {}
    main_jx = a.get("吉凶") or "—"
    fx = a.get("分项") or {}
    try:
        total = sum(int(v) for v in fx.values())
    except (TypeError, ValueError):
        total = None
    findings = []
    if total is None:
        findings.append("分项数值缺失，无法独立重算评分")
        indep_jx = "—"
    else:
        indep_jx = "吉" if total >= 10 else ("凶" if total <= -10 else "中")
        if main_jx != indep_jx:
            findings.append(f"吉凶分歧：主判「{main_jx}」（评分{a.get('评分')}）"
                            f"vs 独立按分项合计 {total} 判「{indep_jx}」")
    grade = (a.get("旺衰") or {}).get("等级") or "—"
    ws_score = fx.get("用神旺衰")
    if grade in ("衰", "休") and isinstance(ws_score, int) and ws_score > 0:
        findings.append(f"旺衰自相矛盾：等级「{grade}」但用神旺衰分为正 {ws_score}")
    return _pack("六爻", findings,
                 {"吉凶": main_jx, "用神旺衰": grade},
                 {"吉凶": indep_jx, "分项合计": total},
                 "或该卦财爻虽衰但世爻持财，可作「守成得财」解",
                 "若再起一卦仍判凶，则主判成立",
                 "缺用神所临月建日辰的完整生克链（仅分项加权）")


def qimen(pan):
    """奇门对抗复核：主判「十干克应格局」vs 独立「门迫+五不遇时」。"""
    from judge import rules
    sj = (pan or {}).get("時家奇門") or (pan or {}).get("时家奇门") or {}
    tp, dp = sj.get("天盤") or {}, sj.get("地盤") or {}
    findings = []
    hits = []
    try:
        for gong, gan in tp.items():
            d = dp.get(gong)
            if not d:
                continue
            r = rules.qimen_geju(gan, d)
            hits.append({"宫": gong, "吉凶": r.get("judgment") or r.get("verdict") or "中"})
    except Exception as e:  # noqa: BLE001
        return _pack("奇门", [f"格局重算失败：{e}"], {"格局": "—"}, {"门迫": "—"},
                     "或该局用神本不入格局，应以门星神落宫取用",
                     "若五不遇时成立，则格局吉亦难用",
                     "缺用神落宫与所占之事对应关系")
    ji = sum(1 for h in hits if "吉" in str(h.get("吉凶", "")))
    xiong = sum(1 for h in hits if "凶" in str(h.get("吉凶", "")))
    menpo = 0
    for gong, men in (sj.get("門") or sj.get("门") or {}).items():
        try:
            if (rules.qimen_menpo(men, gong) or {}).get("judgment") == "凶":
                menpo += 1
        except Exception:  # noqa: BLE001
            continue
    main_jx = "吉" if ji > xiong else ("凶" if xiong > ji else "中")
    indep_jx = "凶" if menpo >= 3 else ("中" if menpo else "吉")
    if main_jx == "吉" and menpo >= 3:
        findings.append(f"格局主吉（吉{ji}/凶{xiong}）但门迫 {menpo} 处，独立判凶")
    if main_jx == "凶" and menpo == 0 and ji == 0:
        findings.append(f"格局无吉（凶{xiong}）但无门迫，独立判不凶，须复核定局")
    return _pack("奇门", findings,
                 {"格局吉凶": main_jx, "吉格": ji, "凶格": xiong},
                 {"门迫数": menpo, "门迫判": indep_jx},
                 "或该局用神本不入格局，应以门星神落宫取用",
                 "若五不遇时成立，则格局吉亦难用",
                 "缺用神落宫与所占之事对应关系")


def liuren(pan):
    """大六壬对抗复核：主判「课体格局」vs 独立「三传天将吉凶」。"""
    from judge import rules
    san = (pan or {}).get("三傳") or (pan or {}).get("三传") or {}
    findings = []
    ji = xiong = 0
    for k, v in san.items():
        if not isinstance(v, list) or len(v) < 2:
            continue
        try:
            r = rules.liuren_tianjiang(v[1]) or {}
        except Exception:  # noqa: BLE001
            continue
        j = str(r.get("judgment") or r.get("吉凶") or "")
        if "吉" in j:
            ji += 1
        elif "凶" in j:
            xiong += 1
    keti = (pan or {}).get("格局") or []
    keti_s = "、".join(keti) if isinstance(keti, list) else str(keti)
    indep_jx = "吉" if ji > xiong else ("凶" if xiong > ji else "中")
    # 课体侧：返吟/伏吟主反复停滞，与三传全吉相悖
    if indep_jx == "吉" and any(k in keti_s for k in ("返吟", "伏吟", "絕嗣", "绝嗣")):
        findings.append(f"三传吉将 {ji} 个判吉，但课体「{keti_s}」主反复/停滞，方向相悖")
    if indep_jx == "凶" and not keti:
        findings.append("三传全凶将但课体缺失，无法确认主判")
    return _pack("大六壬", findings,
                 {"课体": keti_s or "—"},
                 {"三传吉将": ji, "三传凶将": xiong, "吉凶": indep_jx},
                 "或课体虽返吟而末传财旺，可作「反复后得」解",
                 "若 --ref 独立九宗门校验一致，则课体可信、以课体为准",
                 "缺用神（类神）落传位置，无法定何段应验")


def ziwei(pan):
    """紫微对抗复核：主判「三合格局」vs 独立「飞星化忌冲强宫」。"""
    from judge import ziwei_geju
    findings = []
    try:
        hits = ziwei_geju.judge_patterns(pan) or []
    except Exception as e:  # noqa: BLE001
        return _pack("紫微", [f"格局判定失败：{e}"], {"格局": "—"}, {"忌冲": "—"}, "", "", "格局判定异常")
    jxs = [h.get("吉凶") for h in hits]
    main_jx = "吉" if jxs.count("吉") > jxs.count("凶") else ("凶" if jxs.count("凶") else "中")
    feixing = pan.get("四化飞星") or {}
    chong = 0
    for k, v in (feixing.items() if isinstance(feixing, dict) else []):
        if "忌" in str(k) and any(x in str(v) for x in ("命宫", "财帛", "官禄", "夫妻")):
            chong += 1
    if main_jx == "吉" and chong >= 1:
        findings.append(f"三合格局主吉（{len(hits)} 格）但化忌冲强宫 {chong} 处，独立判须降级")
    return _pack("紫微", findings,
                 {"格局吉凶": main_jx, "格数": len(hits)},
                 {"化忌冲强宫": chong},
                 "或化忌所冲之宫非所问之事，可不论",
                 "若大限流年未行至该宫，则化忌暂不发力",
                 "缺大限流年行运位置，无法定时")


_CHAINS = {"六爻": liuyao, "奇门": qimen, "大六壬": liuren, "紫微": ziwei}


def review(shufa, payload):
    """统一入口：按术法调对应对抗链。

    payload 为盘面 JSON（cast --json / pan_json）；八字走原 bazi(出生参数)，此处不收。
    未收录术法返回 降级=False + 说明（不假装复核过）。
    """
    if shufa == "八字":
        return {"术": "八字", "矛盾": [], "verdict": "请改用 adversarial.bazi(出生参数)",
                "主判": {}, "独立判": {}, "降级": False,
                "替代解释": "", "反证条件": "", "还缺证据": ""}
    fn = _CHAINS.get(shufa)
    if not fn:
        return {"术": shufa, "矛盾": [], "verdict": f"{shufa} 未建独立对抗链",
                "主判": {}, "独立判": {}, "降级": False,
                "替代解释": "", "反证条件": "", "还缺证据": ""}
    return fn(payload)


def main():
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    a = [int(x) for x in sys.argv[1:] if not x.startswith("-")]
    if len(a) >= 7:
        print(format_review(bazi(*a[:7])))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()