# -*- coding: utf-8 -*-
"""原局取象抽取器（Phase 1 · 修底座）。

职责：只抽取「原局里有哪些象」的硬事实，供后续「原局有象 + 岁运引动」叠加使用。
纪律：本模块不做任何事件映射、不输出吉凶铁断——那是 Phase 2 的事件标签规则层。
      所有结论必须可由盘面复算，确定性优先。

输出（yuanqu 主函数）：
  {八字: {...}, 紫微: {...}, 七政: {...}}
- 八字原局象：四柱干支+十神+藏干、日主、身强弱(score/ratio)、喜忌调候、格局成破、
  原局合化、原局柱间刑冲合害、空亡、命宫身宫。
- 紫微原局象：命宫支、五行局、十二宫主辅星+四化（每宫事实）。
- 七政原局象：命宫、七政四余星曜黄经（best-effort，失败降级不影响八字）。
"""
import datetime
import os
import sys

# 让本模块可独立运行（直接 python yuanqu.py 时把 scripts/libs 加入 path）
_LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
if os.path.abspath(_LIB) not in sys.path:
    sys.path.insert(0, os.path.abspath(_LIB))

from lunar_python import Solar
from pan import bazi_liunian, zhiwei, qizheng
from judge import tiaohou
import xingchong

_PILLAR_NAMES = ["年", "月", "日", "时"]


# ---------- 八字原局象 ----------
def bazi_yuanqu(y, mo, d, hour=12, gender=1):
    ec = Solar.fromYmdHms(y, mo, d, hour, 0, 0).getLunar().getEightChar()
    gans = [ec.getYearGan(), ec.getMonthGan(), ec.getDayGan(), ec.getTimeGan()]
    zhis = [ec.getYearZhi(), ec.getMonthZhi(), ec.getDayZhi(), ec.getTimeZhi()]
    hide = [ec.getYearHideGan(), ec.getMonthHideGan(), ec.getDayHideGan(), ec.getTimeHideGan()]
    hide_ss = [ec.getYearShiShenZhi(), ec.getMonthShiShenZhi(),
               ec.getDayShiShenZhi(), ec.getTimeShiShenZhi()]
    gan_ss = [ec.getYearShiShenGan(), ec.getMonthShiShenGan(),
              ec.getDayShiShenGan(), ec.getTimeShiShenGan()]
    nayin = [ec.getYearNaYin(), ec.getMonthNaYin(), ec.getDayNaYin(), ec.getTimeNaYin()]

    pillars = []
    for i, name in enumerate(_PILLAR_NAMES):
        pillars.append({
            "柱": name, "干支": gans[i] + zhis[i],
            "天干": gans[i], "天干十神": gan_ss[i],
            "地支": zhis[i], "藏干": hide[i], "藏干十神": hide_ss[i],
            "纳音": nayin[i],
        })

    base = bazi_liunian._base(y, mo, d, gender, hour)
    ws = base["wscore"]
    wsr = bazi_liunian.wangshuai_ratio(ec)
    xi, ji = base["xi"], base["ji"]
    ge = tiaohou.ding_ge(y, mo, d, hour, gender)
    cj = bazi_liunian.geju_chengjiu(ec, ge["格局"])
    hehua = bazi_liunian.hehua_report(ec)

    # 原局柱间刑冲合害（6 对），只保留非平
    relations = []
    idx = {"年": 0, "月": 1, "日": 2, "时": 3}
    for a, b in [("年", "月"), ("年", "日"), ("年", "时"),
                 ("月", "日"), ("月", "时"), ("日", "时")]:
        gr = xingchong.gan_relation(gans[idx[a]], gans[idx[b]])
        zr = xingchong.zhi_relation(zhis[idx[a]], zhis[idx[b]])
        if gr["关系"] == "平" and zr["主关系"] == "平":
            continue
        relations.append({
            "柱对": f"{a}-{b}",
            "干": {"关系": gr["关系"], "吉凶": gr["吉凶"]},
            "支": {"主关系": zr["主关系"], "吉凶": zr["吉凶"],
                   "关系列表": [r["关系"] for r in zr["关系列表"]]},
        })

    # 空亡（日柱旬空）
    try:
        xun = ec.getDayXun()
        kong = ec.getDayXunKong()
        kong_list = list(kong) if isinstance(kong, (list, tuple)) else [kong]
    except Exception:
        xun, kong_list = None, []

    # 命宫 / 身宫
    def _gz_pair(fn):
        try:
            v = fn()
            return "".join(v) if isinstance(v, (list, tuple)) else str(v)
        except Exception:
            return None

    return {
        "四柱": pillars,
        "日主": {"干": base["ri_gan"], "支": ec.getDayZhi(), "五行": base["ri_wx"]},
        "身强弱": {
            "得分": ws["得分"], "档次": ws["档次"], "得令": base["deling"],
            "冲突降级": base["conflict"],
            "ratio": wsr["ratio"], "ratio档次": wsr["档次"],
            "有根": wsr["有根"], "同党": wsr["同党"], "异党": wsr["异党"], "净值": wsr["净值"],
        },
        "喜忌": {"喜": sorted(xi), "忌": sorted(ji), "调候": base["tiao"]},
        "格局": {"格局": ge["格局"], "依据": ge["依据"],
                 "成破": cj["判定"], "成破依据": cj["依据"]},
        "原局合化": hehua,
        "原局柱间关系": relations,
        "空亡": {"日柱旬": xun, "空亡": kong_list},
        "命宫": _gz_pair(ec.getMingGong),
        "身宫": _gz_pair(ec.getShenGong),
        "hour": hour,
    }


# ---------- 紫微原局象 ----------
def ziwei_yuanqu(y, mo, d, hour=12, gender=1):
    try:
        c = zhiwei.cast(y, mo, d, hour, gender)
    except Exception as e:
        return {"错误": str(e)}
    palaces = []
    for p in c.get("十二宫", []):
        palaces.append({
            "宫": p["宫"], "干": p.get("干"), "支": p.get("支"),
            "主星": [{"星": s[0], "亮度": s[1], "四化": s[2]} for s in p.get("主星", [])],
            "辅星": list(p.get("辅星", [])),
            "空宫": p.get("空宫", False),
            "命宫": p.get("命", False), "身宫": p.get("身", False),
        })
    return {
        "命宫": c.get("命宫"), "身宫": c.get("身宫"),
        "五行局": c.get("五行局"), "空亡": c.get("空亡"),
        "四化": c.get("四化"),
        "十二宫": palaces,
    }


# ---------- 七政原局象（best-effort） ----------
def qizheng_yuanqu(y, mo, d, hour=12, gender=1, lon=None):
    date_str = f"{y}-{mo:02d}-{d:02d} {hour:02d}:00"
    try:
        q = qizheng.qizheng_pan(date_str) if lon is None else qizheng.qizheng_pan(date_str, lon=lon)
    except Exception as e:
        return {"错误": str(e)}
    stars = {}
    for k in ("七政", "四余"):
        for name, info in (q.get(k) or {}).items():
            if isinstance(info, dict):
                stars[name] = {"黄经": info.get("黄经") or info.get("经度"),
                               "星座": info.get("星座") or info.get("宫")}
    palaces = []
    for p in q.get("十二宫", []) or []:
        palaces.append({"宫名": p.get("宫名"), "地支": p.get("地支"), "星座": p.get("星座")})
    mg = q.get("命宫") or {}
    return {
        "命宫": {"宫名": mg.get("宫名"), "地支": mg.get("地支"), "星座": mg.get("星座")},
        "星曜": stars,
        "十二宫": palaces,
    }


def yuanqu(y, mo, d, hour=12, gender=1, lon=None):
    return {
        "出生": f"{y}-{mo:02d}-{d:02d} {hour:02d}时",
        "性别": "男" if gender else "女",
        "八字": bazi_yuanqu(y, mo, d, hour, gender),
        "紫微": ziwei_yuanqu(y, mo, d, hour, gender),
        "七政": qizheng_yuanqu(y, mo, d, hour, gender, lon),
    }


def format_yuanqu(m, short=True):
    L = []
    bz = m["八字"]
    L.append(f"原局取象  {m['出生']}（{m['性别']}）")
    L.append("八字：" + " ".join(
        f"{p['柱']}{p['干支']}({p['天干十神']})" for p in bz["四柱"]))
    ss = bz["身强弱"]
    L.append(f"日主 {bz['日主']['干']}{bz['日主']['支']}({bz['日主']['五行']})  "
             f"身{ss['档次']}(得分{ss['得分']}, ratio {ss['ratio']:.3f})  "
             f"喜{''.join(bz['喜忌']['喜'])} 忌{''.join(bz['喜忌']['忌'])}  "
             f"调候{''.join(bz['喜忌']['调候']) or '无'}")
    L.append(f"格局 {bz['格局']['格局']} → {bz['格局']['成破']}（{bz['格局']['成破依据']}）")
    if bz["原局合化"]:
        L.append("原局合化：" + "；".join(
            f"{h['类型']}{h['组合']}化{h['化神']}({h['判定']})" for h in bz["原局合化"]))
    if bz["原局柱间关系"]:
        L.append("原局柱间：" + "；".join(
            f"{r['柱对']} {r['支']['主关系']}" + (f"/{r['干']['关系']}" if r['干']['关系'] != '平' else '')
            for r in bz["原局柱间关系"]))
    L.append(f"空亡：日柱{bz['空亡']['日柱旬']}旬 空{''.join(bz['空亡']['空亡'])}  "
             f"命宫{bz['命宫']} 身宫{bz['身宫']}")
    zw = m.get("紫微") or {}
    if "错误" not in zw:
        L.append(f"紫微：命宫{zw.get('命宫')} 五行局{zw.get('五行局')}  "
                 f"四化{zw.get('四化')}")
    qz = m.get("七政") or {}
    if "错误" not in qz:
        L.append(f"七政：命宫{qz['命宫'].get('地支')}({qz['命宫'].get('星座')})")
    if not short:
        # 展开紫微十二宫
        for p in zw.get("十二宫", []):
            stars = " ".join(s["星"] + ("(" + s["四化"] + ")" if s["四化"] else "") for s in p["主星"])
            fu = " ".join(p["辅星"])
            L.append(f"  {p['宫']}({p['支']})：主{stars} 辅{fu}")
    return "\n".join(L)


if __name__ == "__main__":
    samples = [
        (2001, 9, 22, 4, 1, "用户盘·寅时"),
        (2001, 9, 22, 12, 1, "用户盘·午时(对照)"),
        (1990, 1, 1, 8, 1, "样本1"),
        (1985, 6, 15, 14, 0, "样本2"),
        (2000, 1, 1, 0, 1, "样本3"),
        (1976, 3, 8, 18, 0, "样本4"),
    ]
    for y, mo, d, h, g, tag in samples:
        m = yuanqu(y, mo, d, h, g)
        print(f"--- {tag} ---")
        print(format_yuanqu(m))
        print()
    # 自动校验：换时辰时柱必须变化
    a = bazi_yuanqu(2001, 9, 22, 4, 1)["四柱"][3]["干支"]
    b = bazi_yuanqu(2001, 9, 22, 12, 1)["四柱"][3]["干支"]
    assert a != b, f"换时辰时柱未变：{a} vs {b}"
    print(f"[校验通过] 寅时时柱={a} 午时时柱={b}（换时辰时柱变化）")
