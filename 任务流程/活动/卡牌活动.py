"""卡牌活动（Clash of Cards）：停在开卡包的画面上，就一路点过去。全程免费。

2027-01-01 实机，第二季从今天到 1/31：

- 第一次进村，商人跳出来讲活动 → 「收下这份新手礼包…」，按钮写着「打开礼包！」。「礼包」在全仓库都是
  花真钱的禁词，见到就不准点，所以以前永远停在这个对话框前面。这一颗是教程送的，没有价钱，单独放行；
- 每打一场，砸掉对方村里藏着卡包的建筑，打完「回营」会变成「领取奖励」，进来就是开卡包；
- 点三下打开，翻出一张卡，再点「继续」。

画面怎么认在 ``模块/检测/卡牌桌.py``。这里只点卡包、「继续」和教程那颗「打开礼包！」，
不碰换卡、商店、要宝石的东西。
"""
from __future__ import annotations

import re
import time

import cv2
import numpy as np

from 任务流程.日常 import 面板工具
from 工具包.商店安全词 import 匹配真钱价格
from 模块.检测 import 卡牌桌

教程钮字 = re.compile(r"^(打开|打開)(新手)?(礼包|禮包|卡包)$")
教程话里有 = ("新手", "卡牌", "收下", "收集")
要花钱的字 = re.compile(r"宝石|寶石|钻石|鑽石|购买|購買|充值|儲值|特惠|付费|付費|gem|buy|[¥￥$€£]|myr|usd", re.I)
对话框区域 = (160, 200, 440, 430)
继续字 = ("继续", "繼續", "continue")
点卡包隔毫秒 = 650
点继续后毫秒 = 1600
翻开先等毫秒 = 900                     # 「继续」跟着卡一起冒出来，头一秒点了没反应（2027-01-01 23:17）
动画最多等几次 = 8                     # 第三下到翻出卡约 1.5 秒，电脑慢时更久；每次等半秒


def 教程开包钮(图: np.ndarray, 字们) -> tuple[int, int] | None:
    """教程对话框里那颗绿色「打开礼包！」。整个框里出现价钱、宝石就不是它。"""
    净 = [(re.sub(r"[\s！!。，,]", "", str(文)), 点) for 文, 点 in 字们]
    if any(要花钱的字.search(文) or 匹配真钱价格(文, 严格=True) for 文, _ in 净) or not any(词 in 文 for 文, _ in 净 for 词 in 教程话里有):
        return None
    钮们 = [点 for 文, 点 in 净 if 教程钮字.match(文)]
    if len(钮们) != 1:
        return None
    x, y = (int(值) for 值 in 钮们[0])
    色 = cv2.cvtColor(图[max(0, y - 14):y + 14, max(0, x - 40):x + 40], cv2.COLOR_BGR2HSV)
    绿 = (色[..., 0] >= 30) & (色[..., 0] <= 75) & (色[..., 1] > 90) & (色[..., 2] > 120)
    return (x, y) if 绿.size and float(绿.mean()) >= 0.5 else None


def _下一下(上下文, 图: np.ndarray, 可能是教程: bool) -> tuple[str, tuple[int, int], int] | None:
    """(做什么, 点哪里, 点完等几毫秒)；没有要点的返回 None。"""
    步 = 卡牌桌.哪一步(图)
    if 步 == "点":
        return "点卡包", 卡牌桌.卡包点, 点卡包隔毫秒
    if 步 == "翻开":
        x, y = 卡牌桌.翻开了(图)
        字 = "".join(文 for 文, _ in 面板工具.读文字(上下文, 图, (x - 77, y - 28, x + 77, y + 28))).lower()
        return ("收下卡", (x, y), 点继续后毫秒) if any(词 in 字 for 词 in 继续字) else None
    if 可能是教程:
        点 = 教程开包钮(图, 面板工具.读文字(上下文, 图, 对话框区域))
        return ("打开教程送的卡包", 点, 点继续后毫秒) if 点 else None
    return None


def 一路点开(上下文, 最长秒: float = 45.0) -> int:
    """是卡牌活动的画面就点到它过去，返回点了几下；0＝不是，一下都没点。连着好几包也会一起开完。"""
    置状态 = getattr(上下文, "置脚本状态", lambda *_a, **_k: None)
    停止 = getattr(getattr(上下文, "停止事件", None), "is_set", lambda: False)
    点了 = 收了 = 空看 = 0
    翻着 = False                           # 正停在翻出来的那一页
    截止 = time.monotonic() + 最长秒
    while time.monotonic() < 截止 and not 停止():
        图 = 面板工具.截图(上下文)
        还翻着 = 卡牌桌.哪一步(图) == "翻开"
        收了 += 翻着 and not 还翻着             # 那一页真的没了才算收好一张
        if 还翻着 and not 翻着:
            翻着 = True
            上下文.脚本延时(翻开先等毫秒)
            continue
        翻着 = 还翻着
        要点 = _下一下(上下文, 图, 可能是教程=not 点了)
        if 要点 is None:
            空看 += 1
            if not 点了 or 空看 >= 动画最多等几次:
                break
            上下文.脚本延时(500)
            continue
        空看, (_做什么, 点, 等) = 0, 要点
        if not 点了:
            置状态("卡牌活动：有卡包可以开（免费），点开它")
        if 上下文.点击已确认安全按钮(*点, 延时=等) is False:
            break
        点了 += 1
    if 收了:
        置状态(f"卡牌活动：开出 {收了} 张卡，收好了")
    elif 点了:
        置状态(f"卡牌活动：点了 {点了} 下，还没看到翻出来的卡，继续看画面")
    return 点了
