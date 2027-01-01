"""游戏上面有没有盖着它自己的安卓面板（Supercell ID 的「切换ID」窗就是）：直接问安卓，不看图，跟分辨率、DPI、长什么样都没关系。

2027-01-02 实机（BlueStacks、安卓 13）：换号窗开着时焦点窗口叫 ``Panel:com.supercell.clashofclans/…``，关着时没有前面那截，
返回键能把它关掉。窗里的字是 Flutter 自己画的，``uiautomator`` 报不出来，名单还是要看图认（``模块.检测.切换ID页``）。

问 ``dumpsys input``，不问 ``dumpsys window``：后者在 MuMu 安卓 15 上会让系统崩溃。
"""
from __future__ import annotations

import re

from 工具包.异常记录 import 记录当前异常

_焦点那段 = re.compile(r"^[ \t]*FocusedWindows?:.*(?:\n[ \t]+displayId\s*=.*)*", re.M)
_窗口名 = re.compile(r"name\s*=\s*['\"]([^'\"]*)")


def 面板开着(设备) -> bool | None:
    """游戏的安卓面板开着没有。None＝问不出来（没有这台设备、焦点不在游戏上、命令出错）。"""
    执行, 包名 = getattr(设备, "执行", None), str(getattr(设备, "_目标包名", "") or "")
    if not callable(执行) or not 包名:
        return None
    try:
        出 = 执行(["shell", "dumpsys", "input"], timeout=8)
    except Exception:
        记录当前异常()
        return None
    文 = 出.decode("utf-8", errors="replace") if isinstance(出, (bytes, bytearray)) else str(出 or "")
    段 = _焦点那段.search(文.replace("\r", ""))             # 只看第一段，后面还会有上次没响应时的旧记录
    窗们 = [名 for 名 in _窗口名.findall(段.group(0)) if f"{包名}/" in 名] if 段 else []
    return any(f"Panel:{包名}/" in 名 for 名 in 窗们) if 窗们 else None
