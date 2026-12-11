# -*- coding: utf-8 -*-
"""yaohu-tuzhi 命令行入口（pip install . 后可用 `yaohu-tuzhi ...`）。

把 `爻狐涂知/scripts` 与 `爻狐涂知/scripts/libs` 加入 sys.path，再交给 cast.main 处理，
参数与 `python 爻狐涂知/scripts/cast.py ...` 完全一致。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "爻狐涂知", "scripts")


def main():
    if not os.path.isdir(SCRIPTS):
        sys.stderr.write(f"未找到脚本目录：{SCRIPTS}\n请从仓库根目录安装（pip install .）\n")
        return 2
    sys.path.insert(0, SCRIPTS)
    sys.path.insert(0, os.path.join(SCRIPTS, "libs"))
    from cast import main as cast_main
    cast_main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
