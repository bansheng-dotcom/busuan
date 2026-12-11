# -*- coding: utf-8 -*-
"""promptfoo exec provider：把 prompt 交给外部模型命令，输出原样回传。

约定：
- 环境变量 YAOHU_MODEL_CMD 指定模型命令（prompt 从 stdin 进、回答从 stdout 出）；
- 未配置时直接报错退出（**不伪造回答**，避免评测结果虚高）。

promptfoo 协议：exec provider 的 prompt 从 stdin 读入，stdout 即模型输出。
"""
import os
import subprocess
import sys

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass


def main():
    prompt = sys.stdin.read()
    cmd = os.environ.get("YAOHU_MODEL_CMD", "").strip()
    if not cmd:
        sys.stderr.write("未配置 YAOHU_MODEL_CMD，无法评测（不伪造回答）\n")
        print("")
        return 2
    out = subprocess.run(cmd, shell=True, input=prompt, capture_output=True,
                         text=True, encoding="utf-8", errors="ignore")
    sys.stdout.write(out.stdout or "")
    if out.stderr:
        sys.stderr.write(out.stderr)
    return out.returncode


if __name__ == "__main__":
    sys.exit(main())
