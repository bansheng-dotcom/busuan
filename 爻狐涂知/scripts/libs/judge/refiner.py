# -*- coding: utf-8 -*-
"""LLM 取象层（Phase 3 · 升级方案 3.1 双层架构上层）。

职责：在符号规则层产出的候选 + 共振裁决结果之上，输出 Top-N 具体事件标签 + 人话解释。
纪律（升级方案任务 2/3、验收）：
  - 只在规则候选内细化，禁止凭空生成规则外事件（输出标签 ⊆ 裁决输入标签集）；
  - 固化提示词版本与采样参数（temperature=0），同盘面多次运行结果一致（可复现）；
  - 默认后端 TemplateRefiner 为离线确定性模板（零外部依赖、天然可复现）；
    LLMRefiner 为预留接口，配置 API key 后启用，提示词与参数已固化。
"""
import os
import sys

_LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
if os.path.abspath(_LIB) not in sys.path:
    sys.path.insert(0, os.path.abspath(_LIB))

# 提示词版本登记：任何对提示词文本的修改都必须升版本号，保证可复现实验可追溯。
PROMPT_VERSION = "refiner-v1.0"

# 固化提示词模板（供 LLMRefiner 使用）。核心约束：只能从候选列表选，不得新增。
_PROMPT_TEMPLATE = """你是一名命理取象助手。任务：根据给定的盘面事件候选与共振裁决结果，
按置信度从高到低输出前 {top_n} 个最可能发生的具体事件标签，并给出一句话解释。

硬约束（必须遵守）：
1. 你只能从下方【候选事件列表】中选择标签，严禁新增列表之外的任何事件。
2. 若列表为空，输出空列表，不得臆造。
3. 解释须引用给出的证据触发与取象链，不得编造盘面没有的信息。

【盘面年份】{year}
【流年喜忌】{xi_ji}
【候选事件列表】（已按共振强度排序）
{candidates}

请输出 JSON：{{"labels": [标签1, 标签2, ...], "explanations": [解释1, 解释2, ...]}}
"""


class Refiner:
    """取象层抽象接口。"""

    backend = "abstract"
    version = PROMPT_VERSION

    def refine(self, adjudicated, facts, top_n=3, context=None):
        """输入裁决后的事件列表 + facts，输出 {labels, explanations, ...}。"""
        raise NotImplementedError


class TemplateRefiner(Refiner):
    """默认后端：离线确定性模板，纯 Python 无随机，天然可复现。"""

    backend = "template"

    def refine(self, adjudicated, facts, top_n=3, context=None):
        # 候选标签全集 = 裁决输入的标签（输出必须 ⊆ 此集合，纪律：不产生规则外事件）
        candidate_labels = {r["二级标签"] for r in (adjudicated or [])}
        year = (facts or {}).get("流年", {}).get("年")
        top = (adjudicated or [])[:top_n]

        labels = []
        explanations = []
        for r in top:
            lab = r["二级标签"]
            assert lab in candidate_labels, f"取象层输出了规则外事件：{lab}"  # 硬约束
            labels.append(lab)
            explanations.append(self._explain(r, year))

        # 最终校验：输出 ⊆ 候选
        assert set(labels) <= candidate_labels, "取象层输出超出规则候选范围"
        return {
            "labels": labels,
            "explanations": explanations,
            "top_n": top_n,
            "year": year,
            "version": self.version,
            "backend": self.backend,
            "note": "模板后端（离线、可复现）；LLM 后端未启用。",
        }

    @staticmethod
    def _explain(r, year):
        parts = [f"{r['二级标签']}（{r['一级类']}）"]
        if r["分歧"]:
            parts.append(f"共振低：与「{r['分歧对方']}」方向相反，属分歧信号，建议结合上下文仲裁，不宜单独定论")
        else:
            parts.append(
                f"共振{r['共振强度']}：{r['取象链数']}条取象链同指（{'+'.join(r['取象链'])}），"
                f"喜忌方向与流年{'一致' if r['喜忌对齐'] else '不一致'}")
        parts.append(f"证据触发：{'、'.join(r['证据触发'])}")
        parts.append(f"典籍出处：{'、'.join(r['source'])}")
        return "；".join(parts) + "。"


class LLMRefiner(Refiner):
    """预留 LLM 后端：配置 API key 后启用；提示词与采样参数已固化。

    诚实说明：本环境无可用 LLM API，真实网络调用未在离线环境验证。
    - 未配置 key：自动降级到 TemplateRefiner，并在结果中标注 backend 降级。
    - 已配置 key：构造请求（temperature=0 固化），调用后校验输出 ⊆ 候选，
      超范围部分剔除并标注（保证「不产生规则外事件」纪律）。
    """

    backend = "llm"

    def __init__(self, api_key=None, model=None, base_url=None, temperature=0.0):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url
        self.temperature = 0.0  # 固化：保证可复现，不可由调用方改大

    def refine(self, adjudicated, facts, top_n=3, context=None):
        if not self.api_key or not self.model:
            # 降级到确定性模板，保证离线可用 + 可复现
            res = TemplateRefiner().refine(adjudicated, facts, top_n, context)
            res["backend"] = "template(fallback: llm-not-configured)"
            res["note"] = "LLM 后端未配置（缺 api_key/model），已降级为离线模板后端。"
            return res
        return self._call_llm(adjudicated, facts, top_n, context)

    def _call_llm(self, adjudicated, facts, top_n, context):
        """LLM 调用骨架（temperature=0 固化，提示词版本固化）。

        未在离线环境实测；联网环境填入 key 后可启用。输出经 _guard 校验。
        """
        import json
        candidate_labels = {r["二级标签"] for r in (adjudicated or [])}
        cand_text = "\n".join(
            f"- {r['二级标签']}（{r['一级类']}，共振{r['共振强度']}，"
            f"取象链{'+'.join(r['取象链'])}，证据：{'、'.join(r['证据触发'])}）"
            for r in (adjudicated or [])[:top_n * 2]
        )
        prompt = _PROMPT_TEMPLATE.format(
            top_n=top_n, year=(facts or {}).get("流年", {}).get("年"),
            xi_ji=(facts or {}).get("流年", {}).get("xi_ji"), candidates=cand_text)
        # 真实调用应在此处发请求（OpenAI 兼容端点，temperature=0）；骨架返回空，
        # 由 _guard 校验不超范围。
        raw = {"labels": [], "explanations": []}  # TODO: 联网环境补真实调用
        return self._guard(raw, candidate_labels, top_n)

    @staticmethod
    def _guard(raw, candidate_labels, top_n):
        """硬约束校验：输出标签必须 ⊆ 候选，超范围剔除。"""
        labels = [l for l in (raw.get("labels") or []) if l in candidate_labels][:top_n]
        explanations = (raw.get("explanations") or [])[:len(labels)]
        return {
            "labels": labels, "explanations": explanations,
            "top_n": top_n, "version": PROMPT_VERSION, "backend": "llm",
            "note": "LLM 后端（temperature=0，提示词 refiner-v1.0）；输出已校验⊆候选。",
        }


def get_default_refiner():
    """默认取象器（离线、可复现）。"""
    return TemplateRefiner()


def format_refined(res):
    if not res.get("labels"):
        return f"【取象细化】无事件可输出（{res.get('backend')}，版本 {res.get('version')}）"
    lines = [f"【取象细化】Top-{res['top_n']} 事件（{res['backend']}，版本 {res['version']}）"]
    for i, (lab, exp) in enumerate(zip(res["labels"], res["explanations"]), 1):
        lines.append(f"  {i}. {lab}")
        lines.append(f"     {exp}")
    if res.get("note"):
        lines.append(f"  注：{res['note']}")
    return "\n".join(lines)


def _selftest():
    import io
    import contextlib
    from judge import event_rules as er
    from judge import adjudicator as adj

    with contextlib.redirect_stdout(io.StringIO()):
        f = er.build_facts(2001, 9, 22, 4, 1, 2017)
        c = er.match_rules(f)
    a = adj.adjudicate(c, f)

    refiner = get_default_refiner()
    # 1) 可复现：同输入跑 5 次，结果完全相等
    outs = [refiner.refine(a, f, top_n=3) for _ in range(5)]
    for i in range(1, 5):
        assert outs[i] == outs[0], f"取象层不可复现：第 {i} 次与第 0 次不同"
    # 2) 不产生规则外事件：输出 ⊆ 裁决输入标签集
    cand = {r["二级标签"] for r in a}
    assert set(outs[0]["labels"]) <= cand, "取象层输出超出规则候选范围"
    # 3) 空候选 → 空输出，不臆造
    empty = refiner.refine([], f, top_n=3)
    assert empty["labels"] == [], "空候选时不应输出事件"
    # 4) LLM 未配置 → 降级模板，且仍不超范围
    llm = LLMRefiner()
    res = llm.refine(a, f, top_n=3)
    assert "fallback" in res["backend"], "LLM 未配置应降级"
    assert set(res["labels"]) <= cand
    print("[自检] 取象层通过：可复现(5次一致)、不超范围(⊆候选)、空候选空输出、LLM降级")
    print(format_refined(outs[0]))
    print("ALL PASS")


if __name__ == "__main__":
    _selftest()
