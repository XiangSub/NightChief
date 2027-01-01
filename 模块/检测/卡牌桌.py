"""卡牌活动（Clash of Cards）开卡包的画面：木桌上一个卡包，下面三把小剑＝还能点几下。只看图，不点。

2027-01-01 实机（4 本号，第二季第一天）：

- 卡包页：木桌、八角石台、红色卡包，上面写「点击！」，下面深色小条里三把剑；点一下，左边那把变暗，卡包裂开一点；
- 第三下以后约 1.5 秒翻出卡来：桌子变暗，卡下面一颗绿色「继续」。以前这一页被认成「战斗结算」（0.92），
  结算页不准乱点，于是整个程序停在这里；
- 点「继续」回到村子。

每打一场、砸掉藏着卡包的建筑就来一次（第一天每个号 10 包，以后每天 2 包），所以一认出来就要点过去。
"""
from __future__ import annotations

import cv2
import numpy as np

剑条区域 = (332, 488, 492, 557)        # 左上右下，800×600
剑槽x = (27, 73, 122)                 # 三把剑在小条里的左边界
剑槽容差 = 7
继续键区域 = (360, 508, 475, 540)
卡包点 = (400, 290)
木桌最少 = 0.72
卡片竖边 = ((300, 329), (496, 525))      # 卡片左右两条边在哪几列
竖边最少 = 0.95                        # 130～430 行里多少行有这条边：长好的卡 ≥0.99，还在冒出来的 ≤0.2，别的画面两边都有的最高 0.90


def _参考图(图) -> np.ndarray | None:
    if not isinstance(图, np.ndarray) or 图.ndim != 3 or 图.shape[2] < 3 or 图.size == 0:
        return None
    return 图 if 图.shape[:2] == (600, 800) else cv2.resize(图, (800, 600), interpolation=cv2.INTER_AREA)


def 木桌占多少(图: np.ndarray) -> float:
    """卡包两边那两条是不是木桌的棕色；翻出卡以后会变暗，颜色还在。"""
    两边 = np.hstack([图[:, 120:250], 图[:, 560:690]])
    色 = cv2.cvtColor(两边, cv2.COLOR_BGR2HSV)
    return float(((色[..., 0] >= 4) & (色[..., 0] <= 23) & (色[..., 1] >= 70)).mean())


def 剩几把剑(图) -> int | None:
    """还能点几下（1–3）；不是卡包页返回 None。用掉的总是左边先暗，剩下的必须是连着的右边几把。"""
    图 = _参考图(图)
    if 图 is None:
        return None
    左, 上, 右, 下 = 剑条区域
    色 = cv2.cvtColor(图[上:下, 左:右], cv2.COLOR_BGR2HSV)
    刃 = ((色[..., 2] >= 175) & (色[..., 1] <= 95)).astype(np.uint8)
    数, _, 态, _ = cv2.connectedComponentsWithStats(刃, connectivity=8)
    亮着 = set()
    for 序 in range(1, 数):
        x, y, 宽, 高, 面 = (int(值) for 值 in 态[序])
        if 14 <= 宽 <= 26 and 20 <= 高 <= 33 and 140 <= 面 <= 360 and 4 <= y <= 20:
            槽 = next((号 for 号, 槽x in enumerate(剑槽x) if abs(x - 槽x) <= 剑槽容差), None)
            if 槽 is not None:
                亮着.add(槽)
    if not 亮着 or 亮着 != set(range(3 - len(亮着), 3)) or 木桌占多少(图) < 木桌最少:
        return None
    return len(亮着)


def _有两条竖边(图: np.ndarray) -> bool:
    """卡片左右两条直边。夜世界结算页也是棕底加绿按钮，只看颜色会认错。"""
    灰 = cv2.cvtColor(图, cv2.COLOR_BGR2GRAY)[130:430].astype(np.int16)
    有边 = (np.abs(灰[:, 3:] - 灰[:, :-3]) > 22).mean(axis=0)
    return all(float(有边[左:右 - 3].max()) >= 竖边最少 for 左, 右 in 卡片竖边)


def 翻开了(图) -> tuple[int, int] | None:
    """翻出卡来、下面有绿色「继续」：返回按钮中心。按钮上写的是不是「继续」由调用方再读一次。"""
    图 = _参考图(图)
    if 图 is None or 木桌占多少(图) < 木桌最少:
        return None
    左, 上, 右, 下 = 继续键区域
    色 = cv2.cvtColor(图[上:下, 左:右], cv2.COLOR_BGR2HSV)
    绿 = (色[..., 0] >= 30) & (色[..., 0] <= 75) & (色[..., 1] > 90) & (色[..., 2] > 120)
    return ((左 + 右) // 2, (上 + 下) // 2) if float(绿.mean()) >= 0.60 and _有两条竖边(图) else None


def 哪一步(图) -> str:
    """「点」＝卡包还没开完；「翻开」＝要按继续；空字串＝不是这两页。"""
    if 剩几把剑(图) is not None:
        return "点"
    return "翻开" if 翻开了(图) is not None else ""
