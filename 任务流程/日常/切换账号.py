"""在游戏里认清现在是哪个号，和换到另一个已经登录的号。

2026-12-22 实机：头像 → 设置，最上面 SUPERCELL ID 那一条写着名字和 #标签 → 右边的双箭头 →
「切换ID」页，已登录的每个号一张卡（ID 名、村庄名、N级大本营）→ 点卡片，没有确认窗，黑屏约
10 秒就进到另一个号。

2027-01-01：这一页是安卓面板，跟着模拟器的 DPI 排版。Mac 上铺满整页，Windows 上常常只是右边一条小窗，
✕ 也在另一头。位置改由 ``模块.检测.切换ID页`` 照内容找；读不到号也一定把它关掉，不能停在这一页。

只在已经登录的号之间换：「其他账号」下面的「登录Supercell ID」绝不点，不退出登录、不输入任何东西。
同一个号在别的设备上开着时，两边会互相挤下线（弹「连接中断」），由 ``模块.轮流换号`` 判断让开。
"""
from __future__ import annotations

import cv2
import numpy as np

from 任务流程.日常.战斗糕点 import _截图, _是主世界主页, _读文字
from 任务流程.日常.更新账号档案 import _关闭, 头像, 找文字, 标签栏区域
from 工具包.异常记录 import 记录当前异常
from 模块 import 多账号隔离, 安卓界面, 异常留证
from 模块.检测 import 切换ID页

SCID条区域 = (345, 88, 515, 136)
简介标签区域 = (125, 172, 260, 206)
换号按钮 = (527, 114)
名单等几次 = 14              # 每次一秒多；Windows 上开模拟器以后第一次开这个窗，要载入好几秒
没开再点 = (3, 7)            # 等到第几次还没开，就再点一次
最多翻几屏 = 6
返回键 = 4


def _原文(上下文, 图像, 区域, 倍: float = 1.5) -> list[tuple[str, tuple[int, int]]]:
    """名字要原样读，不做繁简和符号的规整。"""
    左, 上, 右, 下 = 区域
    小 = cv2.resize(图像[上:下, 左:右], None, fx=倍, fy=倍, interpolation=cv2.INTER_CUBIC)
    返回 = 上下文.获取OCR引擎()(小)
    结果 = []
    for 项 in (返回[0] if isinstance(返回, tuple) else 返回) or []:
        try:
            框, 文 = 项[0], str(项[1] or "").strip()
            x, y = (sum(float(点[轴]) for 点 in 框) / len(框) / 倍 for 轴 in (0, 1))
        except (TypeError, ValueError, IndexError):
            continue
        if 文:
            结果.append((文, (int(x) + 左, int(y) + 上)))
    return 结果


def 解析名片(项们) -> dict | None:
    """「名字」在上、「#标签」在下；标签读不像就算没读到。"""
    for 文, (x, y) in 项们:
        标签 = 多账号隔离.规范标签(文)
        if not 标签 or not (文.startswith("#") or 文.upper().replace(" ", "") == 标签[1:]):
            continue
        上面 = [(y - 名y, 名) for 名, (_, 名y) in 项们 if 6 <= y - 名y <= 30]
        return {"名": min(上面)[1] if 上面 else "", "标签": 标签, "在": (x, y)}
    return None


def _Q尾巴(图像, 标签: str, 在: tuple[int, int]) -> dict[int, float] | None:
    """每个「0 / Q」右下角比左下角多伸出去几格（放大 4 倍后）。实测 Q 在 1.8 以上，0 不到 0.6。"""
    倍, 半宽 = 4, round(3.7 * len(标签))      # 这个字体每个字约 6.5 像素宽，字挨着字，切不开，只能按宽度均分
    灰 = cv2.cvtColor(图像[在[1] - 9:在[1] + 10, 在[0] - 半宽:在[0] + 半宽], cv2.COLOR_BGR2GRAY)
    灰 = cv2.resize(灰, None, fx=倍, fy=倍, interpolation=cv2.INTER_CUBIC).astype(float)
    暗, 亮 = np.percentile(灰, 10), np.percentile(灰, 95)
    字 = 灰 > 暗 + 0.5 * (亮 - 暗)
    列 = np.flatnonzero(字.sum(axis=0) >= 6)
    if 亮 - 暗 < 40 or not 4.5 * 倍 <= (列[-1] + 1 - 列[0]) / len(标签) <= 8.5 * 倍:
        return None
    左, 宽 = 列[0], (列[-1] + 1 - 列[0]) / len(标签)
    顶 = [int(np.flatnonzero(字[:, x])[0]) if 字[:, x].any() else 999 for x in range(字.shape[1])]
    底 = [int(np.flatnonzero(字[:, x])[-1]) if 字[:, x].any() else 0 for x in range(字.shape[1])]
    结果 = {}
    for 序 in (序 for 序, 字母 in enumerate(标签) if 字母 in "0Q"):
        # 字宽不完全一样，均分会偏几格；0 和 Q 的顶都是圆的，圆顶正中就是字的正中
        估 = round(左 + (序 + 0.5) * 宽)
        窗 = range(max(0, 估 - 9), min(len(顶), 估 + 10))
        最高 = min(顶[x] for x in 窗)
        中 = round(np.mean([x for x in 窗 if 顶[x] <= 最高 + 1]))
        对 = [(中 + 离, 中 - 离) for 离 in (3, 4, 5, 6)]
        if max(max(双) for 双 in 对) >= len(底):
            return None
        结果[序] = float(np.mean([底[右] - 底[左侧] for 右, 左侧 in 对]))
    return 结果


def 分清0和Q(图像, 标签: str, 在: tuple[int, int]) -> str:
    """识字常把 UID 里的 Q 读成 0（实机两个号都是）。Q 右下角有条尾巴，0 左右对称，量一下就分得出。"""
    if not set(标签) & {"0", "Q"}:
        return 标签
    尾巴 = _Q尾巴(图像, 标签, 在)
    if 尾巴 is None:
        return 标签
    return "".join(("Q" if 尾巴[序] >= 1.2 else "0") if 序 in 尾巴 else 字 for 序, 字 in enumerate(标签))


def 挑卡片(名单: list[dict], 目标: dict) -> dict | None:
    """名字对得上的那张；重名的再看大本营等级，还分不出来就不点。"""
    名们 = [str(名) for 名 in (目标.get("显示名"), 目标.get("名"), *(目标.get("规范名们") or [])) if 名]
    对的 = [卡 for 卡 in 名单 if any(
        多账号隔离.规范玩家名(卡["名"]) == 多账号隔离.规范玩家名(名) or 多账号隔离.名称相似(卡["名"], 名) for 名 in 名们)]
    本 = int(目标.get("大本营") or 0)
    if len(对的) > 1 and 本:
        对的 = [卡 for 卡 in 对的 if 卡["大本营"] == 本] or 对的
    if not 对的 and 本:
        # 名字没读准：只有一个号是这个本，也认得出来
        对的 = [卡 for 卡 in 名单 if 卡["大本营"] == 本]
    return 对的[0] if len(对的) == 1 else None


def _打开设置(上下文) -> dict | None:
    """停在「设置」标签；返回最上面那条写着的 {名, 标签}，没绑 Supercell ID 的返回空字典。"""
    if not _是主世界主页(上下文, _截图(上下文)):
        return None
    上下文.点击已确认安全按钮(*头像)
    上下文.脚本延时(1400)
    for _ in range(3):
        标签点 = 找文字(_读文字(上下文, _截图(上下文), 标签栏区域), "设置")
        if 标签点 is not None:
            break
        上下文.脚本延时(900)
    else:
        return None
    上下文.点击已确认安全按钮(*标签点)
    for _ in range(3):
        上下文.脚本延时(1100)
        图像 = _截图(上下文)
        片 = 解析名片(_原文(上下文, 图像, SCID条区域, 3.0))
        if 片:
            return {**片, "标签": 分清0和Q(图像, 片["标签"], 片["在"])}
    return {}


def 读名片(上下文) -> dict | None:
    """现在这个号的 {名, 标签}；读完回到主页。读不到返回 None。"""
    try:
        片 = _打开设置(上下文)
        return 片 or None
    except Exception:
        记录当前异常()
        return None
    finally:
        try:
            _关闭(上下文)
        except Exception:
            记录当前异常()


def _原图(上下文):
    """小窗里的字很小，要没缩过的截图；拿不到就用平常那张。"""
    取 = getattr(getattr(上下文, "op", None), "获取原图cv", None)
    return 取() if callable(取) else _截图(上下文)


def _看换号页(上下文) -> 切换ID页.切换页 | None:
    return 切换ID页.认(_原图(上下文), 上下文.获取OCR引擎())


def _窗开着(上下文) -> bool | None:
    """换号窗开着没有，问安卓，跟分辨率、DPI、长什么样都没关系。问不出来返回 None。"""
    return 安卓界面.面板开着(getattr(上下文, "设备", None))


def _打开名单(上下文) -> 切换ID页.切换页 | None:
    """在设置页点双箭头，等名单出来。打开了却一个号都读不到，就关掉它再说打不开。"""
    上下文.点击已确认安全按钮(*换号按钮)
    for 次 in range(名单等几次):
        上下文.脚本延时(1200)
        页 = _看换号页(上下文)
        if 页 is not None and 页.名单:
            return 页
        if 页 is None and 次 in 没开再点 and _窗开着(上下文) is False:
            上下文.点击已确认安全按钮(*换号按钮)      # 安卓说窗没开，刚才那一下没点到
    图 = _原图(上下文)
    if 切换ID页.找面板(图) is not None or _窗开着(上下文):
        留了 = 异常留证.留待命开头(图, "换号窗没读出来")
        上下文.置脚本状态("「切换ID」窗打开了，但里面的号没读出来，先关掉" + (f"；截图在 数据集/待命开头/{留了.name}" if 留了 else ""))
    _关名单(上下文)
    return None


def _关名单(上下文) -> bool:
    """点 ✕，看到它真的关了才算。认不出 ✕ 在哪、点了没关的，安卓说窗还开着就按返回键。"""
    for 次 in range(4):
        图 = _原图(上下文)
        页, 开着 = 切换ID页.找面板(图), _窗开着(上下文)
        if 开着 is False or (页 is None and 开着 is None):
            return True
        if 开着 and (页 is None or 次 >= 2):
            上下文.设备.按键(返回键)          # 只在窗开着时按：返回键给的是它；没开时按，会跳出「退出游戏？」
        else:
            上下文.点击已确认安全按钮(*(页.关 or 切换ID页.叉大概在(页, 图.shape)))
        上下文.脚本延时(1200)
    return not _窗开着(上下文) and 切换ID页.找面板(_原图(上下文)) is None


def _往下翻一屏(上下文, 页: 切换ID页.切换页) -> 切换ID页.切换页 | None:
    """号多、一屏放不下时往下翻。没有新的号了（到底、滑不动）返回 None。"""
    if 页.到底:
        return None
    上下文.鼠标._设备.滑动(*页.往下翻, 700)
    上下文.脚本延时(1000)
    新 = _看换号页(上下文)
    return 新 if 新 is not None and any(not _见过(卡, 页.名单) for 卡 in 新.名单) else None


def _见过(卡: dict, 名单) -> bool:
    """同一张卡翻页前后各认一次，字可能差一点。"""
    return any(卡["大本营"] == 旧["大本营"] and (
        多账号隔离.规范玩家名(卡["名"]) == 多账号隔离.规范玩家名(旧["名"]) or 多账号隔离.名称相似(卡["名"], 旧["名"])) for 旧 in 名单)


def 看名单(上下文) -> list[dict] | None:
    """看一眼这台电脑上登录了哪几个号，顺便核对现在是谁；只看不换。"""
    名单 = None
    try:
        片 = _打开设置(上下文)
        if 片:
            核对(上下文, 片)
            页 = _打开名单(上下文)
            if 页 is not None:
                名单 = [dict(卡) for 卡 in 页.名单]
                for _ in range(最多翻几屏):
                    if (页 := _往下翻一屏(上下文, 页)) is None:
                        break
                    名单 += [dict(卡) for 卡 in 页.名单 if not _见过(卡, 名单)]
                _关名单(上下文)
        if 名单 is not None:
            多账号隔离.记切换名单(名单)
        else:
            原因 = "设置页没打开" if 片 is None else "「切换ID」页没读出来" if 片 else "设置页上没读到名字和标签（没绑 Supercell ID 也会这样）"
            多账号隔离.记没看成(原因)
            上下文.置脚本状态(f"看登录了哪几个号：{原因}，过一阵再看")
    except Exception:
        记录当前异常()
    finally:
        try:
            _关闭(上下文)
        except Exception:
            记录当前异常()
    return 名单


def 核对(上下文, 片: dict) -> dict:
    return 多账号隔离.按标签绑定(
        片["标签"], 片.get("名") or "", 数据库=getattr(上下文, "数据库", None),
        设置=getattr(上下文, "设置", None), 上下文=上下文)


def 点到(上下文, 目标: dict) -> str:
    """点目标那张卡。返回「点了」「已经是了」「没找到」「打不开」；没点成的都已回到主页。"""
    结果 = "打不开"
    try:
        片 = _打开设置(上下文)
        if not 片:
            return 结果
        核对(上下文, 片)             # 先认清现在是谁，数据别存错地方
        if 目标.get("标签") and 多账号隔离.标签相同(片["标签"], 目标["标签"]):
            结果 = "已经是了"
            return 结果
        页 = _打开名单(上下文)
        if 页 is None:
            return 结果
        if 页.到底:
            多账号隔离.记切换名单(list(页.名单))      # 一屏放得下才是全部，翻着找的不记
        卡 = 挑卡片(页.名单, 目标)
        for _ in range(最多翻几屏):       # 号多，要往下翻才看得到
            if 卡 is not None or (页 := _往下翻一屏(上下文, 页)) is None:
                break
            卡 = 挑卡片(页.名单, 目标)
        if 卡 is None:
            结果 = "没找到"
            _关名单(上下文)
            return 结果
        多账号隔离.清断线()
        结果 = "点了"      # 先记下再点：点的时候断线报错，也可能已经点到了，要重新进村核对是谁，不能接着用旧号的账本
        上下文.点击已确认安全按钮(*卡["点"])
        上下文.脚本延时(4000)
        return 结果
    except Exception:
        记录当前异常()
        return 结果
    finally:
        if 结果 != "点了":
            try:
                _关闭(上下文)
            except Exception:
                记录当前异常()


def 到了核对(上下文, 目标: dict) -> bool:
    """重新进村以后读 UID，把账本、战绩、设置换成这个号的。返回是不是目标那个号。"""
    片 = 读名片(上下文) or 读名片(上下文)
    上下文._读到UID = bool(片)
    if not 片:
        上下文.置脚本状态("换号：进来了，但 UID 没读出来，先照主页名字认")
        多账号隔离.检测并自动切换主页账号(上下文, 强制单帧=True)
    else:
        核对(上下文, 片)
    现 = 多账号隔离.当前账号信息()
    if 目标.get("标签"):
        return 多账号隔离.标签相同(现.get("标签"), 目标["标签"])
    if 目标.get("槽键"):
        return 现["槽键"] == 目标["槽键"]
    return 多账号隔离.名称相似(现["显示名"], str(目标.get("名") or ""))
