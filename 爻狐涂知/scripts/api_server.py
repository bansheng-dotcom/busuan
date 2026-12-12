# -*- coding: utf-8 -*-
"""爻狐涂知 HTTP 服务（P2）：把起盘与质检包成可访问 API。

依赖：fastapi + uvicorn（`pip install yaohu-tuzhi[api]` 或 pip install fastapi uvicorn）
  未安装时本脚本会明确报错退出，不静默降级。

端点：
  GET  /health                     健康检查
  GET  /api/methods                支持的术法清单
  POST /api/cast                   起盘（返回盘面事实层 JSON）
  POST /api/review                 断语结构化质检
  GET  /                           极简排盘页（表单 → /api/cast）

启动：
  uvicorn scripts.api_server:app --reload --port 8000
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "libs"))

try:
    from fastapi import FastAPI, HTTPException
    from fastapi.responses import HTMLResponse
    from pydantic import BaseModel
except ImportError:  # pragma: no cover
    sys.stderr.write("未安装 fastapi/uvicorn：pip install fastapi uvicorn\n")
    raise SystemExit(2)

app = FastAPI(title="爻狐涂知 API", version="0.2.0",
              description="确定性起盘 + 断语质检。仅供传统文化研究，不构成决策依据。")

METHODS = ["bazi", "ziwei", "liuyao", "qimen", "liuren", "meihua", "xiaoliuren",
           "jinkoujue", "taiyi", "qizheng", "fengshui", "zeri"]


class CastReq(BaseModel):
    method: str
    time: str | None = None
    question: str | None = None
    seed: int | None = None
    y: int | None = None
    m: int | None = None
    d: int | None = None
    h: int | None = None
    gender: int | None = 1
    lon: float | None = None
    nums: list[int] | None = None


class ReviewReq(BaseModel):
    payload: dict
    pan_json: dict | None = None


def _dt(s):
    import datetime as dt
    if not s:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(s, fmt)
        except ValueError:
            continue
    raise HTTPException(400, f"时间格式不支持：{s}")


def _cast(req):
    import contextlib
    import io
    m = req.method
    if m == "bazi":
        if not (req.y and req.m and req.d):
            raise HTTPException(400, "bazi 需要 y/m/d")
        from pan import bazi_json
        return bazi_json.cast_json(req.y, req.m, req.d, req.h or 12, 0, 0,
                                   req.gender or 1, lon=req.lon)
    if m == "ziwei":
        if not (req.y and req.m and req.d and req.h is not None):
            raise HTTPException(400, "ziwei 需要 y/m/d/h")
        from pan import zhiwei
        with contextlib.redirect_stdout(io.StringIO()):
            return {"schema": "ziwei-panfact-v1",
                    **zhiwei.cast(req.y, req.m, req.d, req.h, req.gender or 1)}
    if m == "liuyao":
        from pan import liuyao
        q = req.question or "通用"
        with contextlib.redirect_stdout(io.StringIO()):
            ben, bian, dong, r = liuyao.cast(_dt(req.time), question=q, seed=req.seed)
        return liuyao.pan_json(ben, bian, dong, r, q)
    if m == "qimen":
        from pan import qimen
        with contextlib.redirect_stdout(io.StringIO()):
            return qimen.pan_json(qimen.cast(_dt(req.time)))
    if m == "liuren":
        from pan import liuren
        with contextlib.redirect_stdout(io.StringIO()):
            return liuren.pan_json(liuren.cast(_dt(req.time)))
    if m == "meihua":
        from pan import meihua
        with contextlib.redirect_stdout(io.StringIO()):
            r = meihua.cast_num(req.nums) if req.nums else meihua.cast_time(_dt(req.time))
        return meihua.pan_json(r)
    if m == "xiaoliuren":
        from pan import xiaoliuren
        with contextlib.redirect_stdout(io.StringIO()):
            d = xiaoliuren.cast(_dt(req.time), full=True)
        return xiaoliuren.pan_json(d["落宫"], d)
    if m == "jinkoujue":
        from pan import jinkoujue
        with contextlib.redirect_stdout(io.StringIO()):
            return jinkoujue.pan_json(jinkoujue.cast(_dt(req.time)))
    if m == "taiyi":
        from pan import taiyi
        with contextlib.redirect_stdout(io.StringIO()):
            return taiyi.pan_json(taiyi.cast(_dt(req.time)))
    if m == "qizheng":
        from pan import qizheng
        with contextlib.redirect_stdout(io.StringIO()):
            return {"schema": "qizheng-panfact-v1", **qizheng.qizheng_pan(req.time)}
    if m == "fengshui":
        from pan import fengshui
        return fengshui.pan_json(fengshui.fengshui_pan(req.y or 1990, req.question, "男"))
    if m == "zeri":
        from pan import zeri
        d = _dt(req.time)
        if d:
            return zeri.pan_json(zeri.get_day_summary(d.year, d.month, d.day,
                                                      req.question or "general", d.hour))
        import datetime as _now
        n = _now.datetime.now()
        return zeri.pan_json(zeri.get_day_summary(n.year, n.month, n.day,
                                                  req.question or "general", n.hour))
    raise HTTPException(400, f"未支持的方法：{m}")


@app.get("/health")
def health():
    return {"status": "ok", "version": app.version}


@app.get("/api/methods")
def methods():
    return {"methods": METHODS}


@app.post("/api/cast")
def cast_api(req: CastReq):
    if req.method not in METHODS:
        raise HTTPException(400, f"method 必须是 {METHODS}")
    return _cast(req)


@app.post("/api/review")
def review_api(req: ReviewReq):
    from gate import review
    return review.review_structured(req.payload, pan_json=req.pan_json)


@app.get("/", response_class=HTMLResponse)
def index():
    opts = "".join(f"<option value='{m}'>{m}</option>" for m in METHODS)
    return f"""<!doctype html><html lang="zh"><meta charset="utf-8">
<title>爻狐涂知 API</title>
<style>body{{font:15px/1.6 system-ui;max-width:720px;margin:40px auto;padding:0 16px;
background:#faf8f4;color:#2b2b2b}}select,input,button{{padding:6px 10px;font-size:15px}}
pre{{background:#fff;border:1px solid #e5e0d8;padding:12px;overflow:auto;max-height:60vh}}</style>
<h2>爻狐涂知 · 确定性起盘</h2>
<p>仅供传统文化研究，不构成任何决策依据。</p>
<select id="m">{opts}</select>
<input id="t" placeholder="2026-10-07 10:00（可空）">
<button onclick="go()">起盘</button>
<pre id="out">（结果）</pre>
<script>
async function go(){{
  const m=document.getElementById('m').value, t=document.getElementById('t').value;
  const r=await fetch('/api/cast',{{method:'POST',headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{method:m,time:t||null}})}});
  document.getElementById('out').textContent=JSON.stringify(await r.json(),null,2);
}}
</script></html>"""
