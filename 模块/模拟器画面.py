"""模拟器的画面每台电脑都不一样：把安卓里面的画面统一成一直在测的那一种（1280×720、320 DPI 的样子）。

两件事会让程序认不得、点不准：

- **长宽比和大小**。坐标和图样都是在 16:9 上量的，别的长宽比会被硬拉变形，按钮全歪；3200×1800 以上一张原始截图
  超过 20 MB，会被当成坏数据拒收（用户 2027-01-02：「为什么其他分辨率运行不到」）。这种换成 1280×720。
- **DPI**。「切换ID」窗、断线窗不是游戏画的，样子只看「屏幕短边合多少 dp」：同一个游戏，这台是整页、那台是右边一条小窗
  （同一天：「不同分辨率出来的登录界面都不同，你去跟我适配到完」）。短边统一成 360dp 就每台都一样：
  720p 用 320、900p 用 400、1080p 用 480、1440p 用 640。2027-01-02 实机：1080p 配 480 出来的窗跟 720p 配 320 一模一样。

游戏自己画的东西不受 DPI 影响。游戏开着时改 DPI，它会自己重新载入，约 5 秒回到村庄。

真手机的绝不动。模拟器用安卓自己的 ``wm size``、``wm density``：模拟器的窗口和设置都不变，长宽比不同的多出黑边。
换了以后要核对，不对就换回去，并说清楚在模拟器里该怎么设；``wm size reset; wm density reset`` 随时换得回来。

MuMu 也不动：游戏在它自己的显示层里，``wm size`` 报的、改的都不是那一层。长宽比不对时截图那边会提醒，换号窗照它的样子认。
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Callable

from 工具包.异常记录 import 记录当前异常
from 模块.画面几何 import 是16比9, 模拟器怎么设

标准宽, 标准高 = 1280, 720
标准短边dp = 360
最矮, 最高 = 720, 1440                 # 16:9 里这个范围以内的，大小不用换
密度容差 = 0.04
看几次 = 8                             # 改完隔一会看一次，最多看这么多次


@dataclass(frozen=True)
class 屏幕:
    """方向照安卓报的，竖的横的都有。密度读不到是 0。"""
    本来: tuple[int, int]
    现在: tuple[int, int]
    密度: int


def 不合适在哪(宽: int, 高: int) -> str:
    """长宽比和大小合不合适；合适返回空字串。"""
    宽, 高 = max(宽, 高), min(宽, 高)
    if not 是16比9(宽, 高):
        return f"{宽}×{高} 不是 16:9"
    if 高 > 最高:
        return f"{宽}×{高} 太大，截图慢、会被拒收"
    return f"{宽}×{高} 太小，字看不清" if 高 < 最矮 else ""


def 标准密度(短边: int) -> int:
    return round(短边 * 160 / 标准短边dp)


def 密度不合(屏: 屏幕) -> bool:
    该 = 标准密度(min(屏.现在))
    return 屏.密度 > 0 and abs(屏.密度 - 该) > 该 * 密度容差


def _发(设备, 命令: str) -> str:
    出 = 设备.执行(["shell", 命令], timeout=20)
    return 出.decode("utf-8", errors="replace") if isinstance(出, (bytes, bytearray)) else str(出 or "")


def _改(设备, 命令: str) -> None:
    """让它在模拟器里自己去改，不等它回话，改成没有另外看。

    模拟器刚开机时很忙，``wm size`` 早就生效了，命令却一分多钟才回来，程序会以为断线（2027-01-02 实机）。
    """
    _发(设备, f"({命令}) >/dev/null 2>&1 &")


def 读屏幕(设备) -> 屏幕 | None:
    文 = _发(设备, "wm size; wm density")
    大小 = {键: (int(宽), int(高)) for 键, 宽, 高 in re.findall(r"(Physical|Override) size:\s*(\d+)x(\d+)", 文)}
    密度 = {键: int(值) for 键, 值 in re.findall(r"(Physical|Override) density:\s*(\d+)", 文)}
    if "Physical" not in 大小:
        return None
    return 屏幕(大小["Physical"], 大小.get("Override", 大小["Physical"]), 密度.get("Override", 密度.get("Physical", 0)))


def _大小对了(设备) -> bool:
    屏 = 读屏幕(设备)
    if 屏 is None or 不合适在哪(*屏.现在):
        return False
    try:
        图 = 设备.获取屏幕图像cv(0, 0, 2000, 2000)
    except Exception:                          # 桌面整个是黑的时候截图会报错，照安卓报的大小算
        return True
    return 图 is None or not 不合适在哪(图.shape[1], 图.shape[0])


def _归不归这里管(设备) -> bool:
    """真手机和 MuMu 不动；这一次开程序已经试过、确定换不成的，也不再一直试。"""
    if (not callable(getattr(设备, "执行", None)) or getattr(设备, "允许实体设备", False) is True
            or getattr(设备, "_画面换不成", False) is True):
        return False
    return not 设备._是MuMu连接()


def _换不成(设备, 还原: str, 话: str, 说: Callable[..., object]) -> bool:
    设备._画面换不成 = True
    try:
        _改(设备, 还原)
    except Exception:
        记录当前异常()
    说(话, 60)
    return False


def 统一DPI(设备, 说: Callable[..., object], 睡: Callable[[float], object] = time.sleep) -> bool | None:
    """None＝本来就是标准的，或者不归这里管；True＝换好了（游戏开着的话正在重新载入）；False＝换不成。"""
    if not _归不归这里管(设备):
        return None
    try:
        屏 = 读屏幕(设备)
        if 屏 is None or 不合适在哪(*屏.现在) or not 密度不合(屏):
            return None
        该 = 标准密度(min(屏.现在))
        说(f"模拟器的 DPI 是 {屏.密度}，换号窗会长得不一样；改成 {该}（只影响字和窗口的大小，游戏画面不变）", 90)
        _改(设备, f"wm density {该}")
        for _ in range(看几次):
            睡(1.5)
            后 = 读屏幕(设备)
            if 后 is not None and not 密度不合(后):
                return True
    except Exception as 异常:                  # 多半是模拟器刚开机在忙，下次再换
        记录当前异常()
        说(f"改模拟器的 DPI 时它没回应，先不改：{异常}", 30)
        return False
    return _换不成(设备, "wm density reset", "模拟器的 DPI 没改成，换号窗照它现在的样子去认", 说)


def 换成标准(设备, 说: Callable[..., object], 睡: Callable[[float], object] = time.sleep,
         游戏开着: bool = False) -> bool | None:
    """开游戏以前叫。None＝本来就合适或者不归这里管；True＝换好了；False＝换不成，已经换回去、说了怎么设。

    长宽比不对的一定要换（会先回桌面）；只是 DPI 不同、游戏又已经开着的先不动，可能正在打仗，等要开换号窗时再换。
    """
    if not _归不归这里管(设备):
        return None
    try:
        屏 = 读屏幕(设备)
        因 = 不合适在哪(*屏.现在) if 屏 else ""
        if not 因:
            return None if 屏 is None or 游戏开着 else 统一DPI(设备, 说, 睡)
        大小 = f"{标准高}x{标准宽}" if 屏.本来[0] < 屏.本来[1] else f"{标准宽}x{标准高}"
        说(f"模拟器的画面 {因}，程序点不准；把里面的画面换成 {标准宽}×{标准高}（模拟器的窗口和设置不变）", 90)
        if 游戏开着:
            _发(设备, "input keyevent 3")      # 先回桌面，游戏在最前面时换容易卡住
            睡(1.0)
        _改(设备, f"wm size {大小}; wm density {标准密度(标准高)}")
        if callable(停 := getattr(设备, "关闭录屏流", None)):
            停()                                # 录屏流还是旧的大小，要重开
        for _ in range(看几次):
            睡(2.0)
            if _大小对了(设备):
                说("模拟器里面的画面换好了，不用改它的设置", 30)
                return True
    except Exception as 异常:
        记录当前异常()
        说(f"换画面大小时模拟器没回应，先不换：{异常}", 30)
        return False
    return _换不成(设备, "wm size reset; wm density reset", f"[警告] 模拟器的画面没换成。{模拟器怎么设}", 说)
