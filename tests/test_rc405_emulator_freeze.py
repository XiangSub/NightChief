"""rc405：模拟器老死机（12/29）。三个毛病：

1. 关录屏时电脑这头没收好尾，模拟器里「一段接一段录」的循环没人管；输出断了 screenrecord 照样回报 0（成功），
   循环就每秒重开约 9 次，每次漏 32 KB，一小时一个多 GB，直到模拟器黑屏、卡死。
2. 画面全黑时录屏流照样给「一张图」，「两分钟截不到就重开」每次都被它清零，00:28 起黑着等了半小时。
3. 歇完回来村子一直蒙着暗层：村里在飘雪，每张图都不一样，「画面一动不动」永远不成立，空转了 8 个多小时。
"""
from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from types import SimpleNamespace as NS

import numpy as np
import pytest

import 任务流程  # noqa: F401  # 登记页面识别端口
from tests.test_rc388_restart_emulator import _人, _看
from tests.test_rc401_game_not_responding import _登录, 主页
from 任务流程 import 检测游戏登录状态 as 登录
from 模块.实体手机录屏流 import 录屏流截图器

黑 = np.zeros((600, 800, 3), np.uint8)
_随机 = np.random.default_rng(7)
村子 = np.repeat(np.repeat(_随机.integers(20, 90, (30, 40, 3), np.uint8), 20, 0), 20, 1)


def 飘雪(次: int) -> np.ndarray:
    """同一个蒙着暗层的村子，每次雪花落在不同地方。"""
    图, 点 = 村子.copy(), np.random.default_rng(次)
    图[点.integers(0, 600, 400), 点.integers(0, 800, 400)] = 200
    return 图


# ------------------------------------------------------------ 1. 录屏循环
def _跑循环(tmp_path, 假录屏: str, 秒: float, *, 关: bool):
    """用真的 shell 跑模拟器里那段命令，``screenrecord`` 换成假的；返回 (开了几次, 还有没有剩下的)。"""
    夹, 记 = tmp_path / "bin", tmp_path / "次.txt"
    夹.mkdir()
    (夹 / "screenrecord").write_text(f"#!/bin/bash\necho $$ >> '{记}'\n{假录屏}\n")
    (夹 / "screenrecord").chmod(0o755)
    命令 = 录屏流截图器(["adb"], 1280, 720, 缩放=1.0, 每段秒=180).构造命令()[-1]
    进程 = subprocess.Popen(["bash", "-c", 命令], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
                          env={**os.environ, "PATH": f"{夹}:{os.environ['PATH']}"})
    try:
        time.sleep(秒)
        if 关:
            进程.stdin.close()
            进程.wait(5)
            time.sleep(0.3)
        号们 = [int(行) for 行 in 记.read_text().split()]
        return len(号们), [号 for 号 in 号们 if _还在(号)]
    finally:
        try:
            os.killpg(进程.pid, signal.SIGKILL)      # 循环没停住的话，别留在这台电脑上
        except ProcessLookupError:
            pass


def _还在(号: int) -> bool:
    try:
        os.kill(号, 0)
        return True
    except OSError:
        return False


@pytest.mark.skipif(sys.platform == "win32", reason="要有 bash")
def test_录屏一开就完_不再一直重开(tmp_path):
    次, _ = _跑循环(tmp_path, "exit 0", 1.5, 关=False)
    assert 次 == 1


@pytest.mark.skipif(sys.platform == "win32", reason="要有 bash")
def test_正常关掉_只收自己开的那一个(tmp_path):
    别人 = subprocess.Popen(["bash", "-c", "exec -a screenrecord sleep 20"])
    try:
        # 真的 screenrecord 自己接 SIGINT；后台开的 sleep 会不理它
        假 = f"exec '{sys.executable}' -c 'import signal, time; signal.signal(signal.SIGINT, lambda *a: exit(0)); time.sleep(20)'"
        次, 剩 = _跑循环(tmp_path, 假, 1.5, 关=True)
        assert 次 == 1 and 剩 == [] and 别人.poll() is None        # 新开的那条流不能被旧的顺手关掉
    finally:
        别人.kill()
        别人.wait()


def test_模拟器的流关掉时_不去关别的录屏(monkeypatch):
    from 模块 import 实体手机录屏流 as 流模

    跑过 = []
    monkeypatch.setattr(流模.subprocess, "run", lambda 令, **k: 跑过.append(令))
    录屏流截图器(["adb"], 1280, 720, 缩放=1.0, 每段秒=180).关闭()
    assert 跑过 == []
    录屏流截图器(["adb"], 2700, 1224).关闭()                       # 实体手机照旧收一次尾
    assert len(跑过) == 1


# ------------------------------------------------------------ 2. 全黑
def test_待命时全黑两分钟_重开模拟器(monkeypatch):
    人, 上, _, 做, 说, 钟 = _人(monkeypatch)
    上.op = NS(上次截到时间=900.0)
    assert _看(人, 上, 钟, 20, 画=lambda 次: 黑 if 次 % 2 else None) == 12       # 一次截不到、一次全黑，轮着来
    assert "开" in 做 and any("全黑" in 话 for 话 in 说)


def test_截到全黑不算截到():
    from 核心.ADB屏幕 import ADB屏幕

    图 = [村子]
    屏 = ADB屏幕(NS(参考宽度=800, 参考高度=600, 获取屏幕图像cv=lambda *a: 图[0]))
    屏._检查帧来源 = lambda: None
    屏.获取屏幕图像cv(强制刷新=True)
    截到 = 屏.上次截到时间
    assert 截到 > 0
    图[0] = 黑
    time.sleep(0.01)
    assert 屏.获取屏幕图像cv(强制刷新=True).max() == 0 and 屏.上次截到时间 == 截到


# ------------------------------------------------------------ 3. 蒙着暗层、只有雪在飘
def test_登录等在同一个画面_飘着雪也算不动_重开一次就好(monkeypatch):
    果, 点, 重, _ = _登录(monkeypatch, lambda 次, 点过, 重开过: 主页 if 重开过 else 飘雪(次))
    assert 果 == "到主页" and 点 == [] and len(重) == 1


def test_载入条慢慢走_不算不动():
    任, 停 = 登录.检测游戏登录状态任务.__new__(登录.检测游戏登录状态任务), []
    for 次 in range(12):
        图 = 村子.copy()
        图[480:600, : 次 * 60] = 255                                 # 每 20 秒长一截：跟开头比，总会差够多
        停.append(任._画面停了多久(图, "未知", 次 * 20.0))
    assert max(停) < 120.0
