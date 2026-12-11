# -*- coding: utf-8 -*-
"""定位典籍语料目录。

知识库的唯一权威来源是 Git 仓库：
  https://github.com/bansheng-dotcom/yaohu-tuzhi/tree/main/国学czhengli
运行技能需要典籍/案例原文时，直接去该仓库取（脚本自动稀疏克隆到本地缓存后检索）。

获取顺序：
1. 环境变量 YAOHU_CORPUS（显式指定语料目录，优先级最高，用于离线/自定义）
2. **云端稀疏克隆缓存**（只取 国学czhengli/txt）——默认唯一权威来源，
   超过同步间隔会自动 fetch 到云端最新提交，无需人工刷新或改路径
3. 云端不可达且无缓存时，才回退到技能目录 / 上级目录 / 当前目录下的 国学czhengli/txt

环境变量：
- YAOHU_REPO       仓库地址（默认上述 GitHub 仓库）
- YAOHU_CACHE      克隆缓存目录（默认 ~/.cache/yaohu-tuzhi）
- YAOHU_OFFLINE=1  跳过联网，只用现有缓存/本地副本
- YAOHU_REFRESH=1  强制重新克隆（忽略缓存）
- YAOHU_SYNC_TTL   自动同步间隔秒数，默认 1800；0=每次检查，-1=关闭自动同步

直接运行本脚本会打印解析到的语料目录，便于排查：
  python scripts/libs/util/corpus.py
"""
import os
import shutil
import subprocess
import sys
import time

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
    """离线解析语料目录（不联网）：YAOHU_CORPUS → **云端克隆缓存** → 技能/上级/当前目录副本 → None。

    缓存优先，确保断卦引文、gate 回查、回归测试读的是同一份**云端权威语料**；
    本地副本只在云端缓存缺失时兜底。与 `get()` 的区别：本函数**绝不联网**。
    """
    env = os.environ.get("YAOHU_CORPUS", "").strip()
    if env:
        for c in (os.path.join(env, "国学czhengli", "txt"), env):
            if os.path.isdir(c):
                return c
    cached = cache_dir()
    if _has_corpus(cached):
        return cached
    return _local_corpus()


def cache_dir():
    """云端稀疏克隆的本地缓存语料目录（可能不存在）。"""
    return os.path.join(_CACHE, "corpus", "国学czhengli", "txt")


def _refresh_cache(target):
    """云端有更新时重建缓存：新目录克隆完成后整体换入，旧缓存留作 .bak 备份。

    不使用 reset/checkout 改动现有工作区，避免覆盖缓存里可能存在的本地文件；
    换入失败时旧缓存原样保留，断卦不受影响。
    """
    tmp = target + ".tmp"
    if os.path.isdir(tmp):
        shutil.rmtree(tmp)
    subprocess.run(
        ["git", "clone", "--depth", "1", "--filter=blob:none", "--sparse", _REPO, tmp],
        check=True, timeout=300, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    subprocess.run(
        ["git", "-C", tmp, "sparse-checkout", "set", "国学czhengli/txt"],
        check=True, timeout=120, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if not _has_corpus(os.path.join(tmp, "国学czhengli", "txt")):
        shutil.rmtree(tmp, ignore_errors=True)
        raise SystemExit(f"仓库拉取完成但未找到国学czhengli/txt：{tmp}")
    bak = target + ".bak"
    if os.path.isdir(bak):
        shutil.rmtree(bak, ignore_errors=True)
    if os.path.isdir(target):
        os.replace(target, bak)
    os.replace(tmp, target)


def _sync_cache(corpus):
    """让缓存与云端默认分支保持一致（YAOHU_SYNC_TTL 内不重复联网）。

    断卦始终读云端权威副本；任何失败都静默保留旧缓存，不因网络抖动中断断卦。
    """
    try:
        ttl = int(os.environ.get("YAOHU_SYNC_TTL", "1800"))
    except ValueError:
        ttl = 1800
    if ttl < 0:  # 显式关闭自动同步
        return
    stamp = os.path.join(_CACHE, ".last_sync")
    if ttl:
        try:
            if os.path.exists(stamp) and time.time() - os.path.getmtime(stamp) < ttl:
                return
        except OSError:
            pass
    repo = os.path.join(_CACHE, "corpus")
    try:
        subprocess.run(["git", "-C", repo, "fetch", "--depth", "1", "origin"],
                       check=True, timeout=15,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        head = subprocess.run(["git", "-C", repo, "rev-parse", "FETCH_HEAD"],
                              check=True, timeout=10,
                              capture_output=True, text=True).stdout.strip()
        cur = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"],
                             check=True, timeout=10,
                             capture_output=True, text=True).stdout.strip()
        if head and head != cur:
            _refresh_cache(repo)
            print(f"[语料] 已同步云端知识库到 {head[:8]}", file=sys.stderr)
    except (OSError, subprocess.SubprocessError, SystemExit):
        pass  # 保留旧缓存，断卦照常
    finally:
        try:
            with open(stamp, "w", encoding="utf-8") as f:
                f.write(str(int(time.time())))
        except OSError:
            pass


def _clone_repo():
    """从 Git 仓库稀疏克隆（只取 国学czhengli/txt），返回语料目录。"""
    target = os.path.join(_CACHE, "corpus")
    corpus = cache_dir()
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

    cached = cache_dir()
    has_cache = _has_corpus(cached)
    if has_cache and os.environ.get("YAOHU_REFRESH") != "1":
        if os.environ.get("YAOHU_OFFLINE") != "1":
            _sync_cache(cached)
        return cached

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
