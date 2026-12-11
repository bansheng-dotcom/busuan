# -*- coding: utf-8 -*-
"""定位典籍语料目录。

知识库的唯一权威来源是 Git 仓库：
  https://github.com/bansheng-dotcom/yaohu-tuzhi/tree/main/国学czhengli
运行技能需要典籍/案例原文时，直接去该仓库取（脚本自动稀疏克隆到本地缓存后检索）。

获取顺序：
1. 环境变量 YAOHU_CORPUS（显式指定已下载的语料目录，优先级最高）
2. 从 Git 仓库稀疏克隆（只取 国学czhengli/txt，缓存复用）
3. 仓库不可达时，回退到技能目录 / 上级目录 / 当前工作目录下的 国学czhengli/txt

环境变量：
- YAOHU_REPO    仓库地址（默认上述 GitHub 仓库）
- YAOHU_CACHE   克隆缓存目录（默认 ~/.cache/yaohu-tuzhi）
- YAOHU_OFFLINE 设为 1 时跳过联网，只用本地副本
- YAOHU_REFRESH 设为 1 时强制重新拉取仓库

直接运行本脚本会打印解析到的语料目录，便于排查：
  python scripts/libs/util/corpus.py
"""
import os
import shutil
import subprocess
import sys

_MARKER = "三命通会"
_REPO = os.environ.get("YAOHU_REPO", "https://github.com/bansheng-dotcom/yaohu-tuzhi.git")
_CACHE = os.environ.get("YAOHU_CACHE") or os.path.join(
    os.path.expanduser("~"), ".cache", "yaohu-tuzhi")


def _has_corpus(path):
    try:
        return any(_MARKER in f and f.endswith(".txt") for f in os.listdir(path))
    except OSError:
        return False


def _local_corpus():
    """本地已有的语料副本（仅作回退/离线使用）。"""
    skill = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    candidates = [
        os.path.join(skill, "国学czhengli", "txt"),
        os.path.join(os.path.dirname(skill), "国学czhengli", "txt"),
        os.path.join(os.path.dirname(os.path.dirname(skill)), "国学czhengli", "txt"),
        os.path.join(os.getcwd(), "国学czhengli", "txt"),
        os.path.join(skill, "国学czhengli"),
    ]
    for c in candidates:
        if os.path.isdir(c) and _has_corpus(c):
            return c
        nested = os.path.join(c, "txt")
        if os.path.isdir(nested) and _has_corpus(nested):
            return nested
    return None


def resolve():
    """离线解析语料目录（不联网）：YAOHU_CORPUS → 技能/上级/当前目录副本 → 本地缓存副本 → None。

    与 `get()` 的区别：本函数**绝不触发 git clone**，供回归测试与 gate 使用，
    避免测试因为「知识库未就位」就去拉网络。技能被单独安装时（语料不在旁边），
    会回退到 `~/.cache/yaohu-tuzhi/corpus/国学czhengli/txt` 这份已克隆缓存。
    """
    env = os.environ.get("YAOHU_CORPUS", "").strip()
    if env:
        for c in (os.path.join(env, "国学czhengli", "txt"), env):
            if os.path.isdir(c):
                return c
    local = _local_corpus()
    if local:
        return local
    cached = os.path.join(_CACHE, "corpus", "国学czhengli", "txt")
    if os.path.isdir(cached) and _has_corpus(cached):
        return cached
    return None


def _clone_repo():
    """从 Git 仓库稀疏克隆（只取 国学czhengli/txt），返回语料目录。"""
    target = os.path.join(_CACHE, "corpus")
    corpus = os.path.join(target, "国学czhengli", "txt")
    if _has_corpus(corpus) and os.environ.get("YAOHU_REFRESH") != "1":
        return corpus

    tmp = target + ".tmp"
    try:
        print(f"[语料] 正在从 Git 仓库获取知识库：{_REPO}", file=sys.stderr)
        os.makedirs(_CACHE, exist_ok=True)
        if os.path.isdir(tmp):
            shutil.rmtree(tmp)
        subprocess.run(
            ["git", "clone", "--depth", "1", "--filter=blob:none", "--sparse", _REPO, tmp],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        subprocess.run(
            ["git", "-C", tmp, "sparse-checkout", "set", "国学czhengli/txt"],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    except FileNotFoundError:
        raise SystemExit("未找到 git 命令，无法从仓库获取知识库；请先安装 git 或设置 YAOHU_CORPUS 指向已下载的语料目录")
    except subprocess.CalledProcessError as e:
        detail = (e.stderr or b"").decode("utf-8", "ignore").strip()[-300:]
        raise SystemExit(f"从 Git 仓库获取知识库失败（{_REPO}）：{detail}")

    if os.path.isdir(target):
        shutil.rmtree(target)
    os.replace(tmp, target)
    if not _has_corpus(corpus):
        raise SystemExit(f"仓库拉取完成但未找到国学czhengli/txt：{corpus}")
    print(f"[语料] 已缓存到 {target}", file=sys.stderr)
    return corpus


def txt_dir():
    env = os.environ.get("YAOHU_CORPUS", "").strip()
    if env:
        p = os.path.abspath(env)
        if os.path.isdir(os.path.join(p, "国学czhengli", "txt")):
            return os.path.join(p, "国学czhengli", "txt")
        return p

    if os.environ.get("YAOHU_OFFLINE") == "1":
        local = _local_corpus()
        if local:
            return local
        raise SystemExit("YAOHU_OFFLINE=1 但本地没有知识库副本；请取消离线或先克隆 yaohu-tuzhi 仓库")

    try:
        return _clone_repo()
    except SystemExit:
        local = _local_corpus()
        if local:
            print("[语料] 仓库不可达，改用本地副本", file=sys.stderr)
            return local
        raise


def case_dir():
    return os.path.join(txt_dir(), "案例库")


if __name__ == "__main__":
    print(txt_dir())
