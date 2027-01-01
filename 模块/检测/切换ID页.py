"""认 Supercell ID 的「切换ID」页：整页的、右侧小窗的都认，照内容找位置，不写死坐标。

这一页不是游戏画的，是安卓面板，大小跟着模拟器的 DPI 走，不跟着游戏画面缩放。2027-01-01 五种设置实机：

- 屏幕短边不到 600dp（Mac 的 720p/320DPI、1080p/320DPI、720p/240DPI）：铺满整页，左边 45% 蓝色、✕ 在左上角；
- 短边满 600dp（Windows 常见的 1080p/240DPI、900p/240DPI、720p/160DPI）：只是右边一条 400dp 宽的小窗，
  上面三分之一是蓝色、✕ 在右上角，左边还露着压暗的游戏。

以前照第一种量死了位置，第二种标题在中间就认不出；认不出又不去点 ✕，整个程序停在这一页
（用户 2027-01-01：「window的换号页面不一样 他只是小侧窗 在右侧而已」）。

小窗里的字在 1080p 上只有 16 个像素高，缩到 800×600 就糊了，所以收原尺寸的截图，返回的点换算成 800×600。
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import cv2
import numpy as np

参考宽, 参考高 = 800, 600
_看宽, _看高 = 400, 225                # 找面板用的小图
_认字宽 = 1000                         # 名单那一条放大到这么宽再认字
_本数 = re.compile(r"(\d{1,2})\s*[级級及]?\s*大本[营營宫宮管萱]?|大本[营營宫宮]\D{0,4}(\d{1,2})|town\s*hall\D{0,3}(\d{1,2})", re.I)
# 要认整句：ID 名里带 Other、Login 的号也有
_界线 = re.compile(r"^\W*其他\s*(账号|帳號|id)|^\W*other\s+(ids?|accounts?)\W*$|(登录|登入|登錄|log\s*in(\s+to)?)\s*supercell", re.I)


@dataclass(frozen=True)
class 切换页:
    名单区: tuple[int, int, int, int]        # 左上右下，800×600
    小窗: bool                               # True＝右侧小窗，False＝整页
    关: tuple[int, int] | None               # ✕ 在哪，800×600
    名单: tuple[dict, ...] = ()              # {名, 大本营, 点, y}，从上到下
    到底: bool = False                       # 看得到「其他账号」那条线，下面没有别的号了

    @property
    def 往下翻(self) -> tuple[tuple[int, int], tuple[int, int]]:
        左, 上, 右, 下 = self.名单区
        x, 高 = (左 + 右) // 2, 下 - 上
        return (x, 上 + round(高 * 0.78)), (x, 上 + round(高 * 0.34))


# ---------------------------------------------------------------- 找面板
def _连着的一段(够: np.ndarray, 从: int, 最多缺: int) -> int:
    """从末尾往前数，中间最多断 ``最多缺`` 格；返回这一段的起点。"""
    起, 缺 = 从, 0
    for 序 in range(从, -1, -1):
        if 够[序]:
            起, 缺 = 序, 0
        else:
            缺 += 1
            if 缺 > 最多缺:
                break
    return 起


def _找名单区(小: np.ndarray) -> tuple[int, int] | None:
    """浅灰底的名单贴着右边和下边；返回小图里的（左, 上）。"""
    亮, 暗 = 小.max(axis=2).astype(np.int16), 小.min(axis=2).astype(np.int16)
    浅 = (暗 >= 225) & (亮 - 暗 <= 14)
    列 = 浅[int(_看高 * 0.62):, :].mean(axis=0) >= 0.5
    if not 列[-4:].all():
        return None
    左 = _连着的一段(列, _看宽 - 1, 40)          # 头像叠成一列时那几列不够亮，最宽约 30 格
    if not 0.10 <= (_看宽 - 左) / _看宽 <= 0.80:            # 小窗宽 400dp：2560×1440、160 DPI 只占 16%，800×600 占一半
        return None
    行 = 浅[:, 左 + 3:_看宽 - 2].mean(axis=1) >= 0.42
    上 = _连着的一段(行, _看高 - 1, 8)
    return (左, 上) if _看高 - 上 >= _看高 * 0.35 else None


def _蓝占多少(块: np.ndarray) -> float:
    if 块.size == 0:
        return 0.0
    色 = cv2.cvtColor(块, cv2.COLOR_BGR2HSV)
    return float(((色[..., 0] >= 92) & (色[..., 0] <= 122) & (色[..., 1] >= 110)).mean())


def _找叉(图: np.ndarray, 区: tuple[int, int, int, int]) -> tuple[float, float] | None:
    """蓝底上那个白色的 ✕；返回原图坐标。"""
    from 模块.找关窗钮 import _像叉

    左, 上, 右, 下 = 区
    块 = 图[上:下, 左:右]
    白 = (块.min(axis=2) >= 205).astype(np.uint8)
    数, 标, 态, 心 = cv2.connectedComponentsWithStats(白, connectivity=8)
    高 = 图.shape[0]
    for 序 in range(1, 数):
        x, y, 宽, 长, 面 = (int(值) for 值 in 态[序])
        if not (高 * 0.010 <= 宽 <= 高 * 0.09 and 0.75 <= 宽 / max(1, 长) <= 1.33 and 0.10 <= 面 / (宽 * 长) <= 0.62):
            continue
        if _像叉(标[y:y + 长, x:x + 宽] == 序):
            return 左 + float(心[序][0]), 上 + float(心[序][1])
    return None


def 叉大概在(页: 切换页, 形状) -> tuple[int, int]:
    """✕ 没认出来时照版式推：小窗宽 400dp，✕ 离右边 37dp、离上边 36dp；整页的在左上角 (28, 32) dp。"""
    高, 宽 = int(形状[0]), int(形状[1])
    if not 页.小窗:
        return 26, 39
    每dp = (参考宽 - 页.名单区[0]) * 宽 / 参考宽 / 400
    return round(参考宽 - 37 * 每dp * 参考宽 / 宽), round(36 * 每dp * 参考高 / 高)


def 找面板(图: np.ndarray) -> 切换页 | None:
    """只看样子：浅灰名单贴右边，旁边或上面是 Supercell 的蓝。认字另外做，所以很快。"""
    if not isinstance(图, np.ndarray) or 图.ndim != 3 or 图.shape[0] < 200 or 图.shape[1] <= 图.shape[0]:
        return None
    高, 宽 = 图.shape[:2]
    小 = cv2.resize(图, (_看宽, _看高), interpolation=cv2.INTER_AREA)
    找到 = _找名单区(小)
    if 找到 is None:
        return None
    左, 上 = 找到
    整页 = _蓝占多少(小[:, :max(1, 左 - 3)]) >= 0.80
    小窗 = not 整页 and 上 >= _看高 * 0.15 and _蓝占多少(小[:max(1, int(上 * 0.72)), 左 + 2:]) >= 0.60
    if not 整页 and not 小窗:
        return None
    倍x, 倍y = 宽 / _看宽, 高 / _看高
    原左, 原上 = int(左 * 倍x), int(上 * 倍y)
    叉 = _找叉(图, (原左, 0, 宽, int(高 * 0.2)) if 小窗 else (0, 0, int(原左 * 0.5), int(高 * 0.2)))
    缩 = lambda x, y: (round(x * 参考宽 / 宽), round(y * 参考高 / 高))      # noqa: E731
    return 切换页((*缩(原左, 原上), 参考宽, 参考高), 小窗, 缩(*叉) if 叉 else None)


# ---------------------------------------------------------------- 认名单
def 解析名单(项们, 参考=lambda x, y: (round(x), round(y))) -> list[dict]:
    """``项们``：[(字, 中心x, 中心y, 左边x, 字高)]。每张卡三行：ID 名、村庄名、N 级大本营；只认最下面那行和它上面最近的一行。

    「其他账号」「登录Supercell ID」和它们下面的一律不要。距离都用字高来量，不管面板多大。
    """
    界 = min((y for 文, _, y, _, _ in 项们 if _界线.search(文)), default=float("inf"))
    结果 = []
    for 文, x, y, 左, 高 in 项们:
        中 = _本数.search(文)
        if 中 is None or y >= 界:
            continue
        上面 = [(y - 名y, 名, 名x, 名y) for 名, 名x, 名y, 名左, _ in 项们
              if 0.7 * 高 <= y - 名y <= 3.2 * 高 and -2.5 * 高 <= 名左 - 左 <= 4.5 * 高 and not _本数.search(名)]
        if 上面:
            _, 名, 名x, 名y = min(上面, key=lambda 项: 项[0])
            点 = 参考(名x, (名y + y) / 2)
            结果.append({"名": 名, "大本营": int(next(值 for 值 in 中.groups() if 值)), "点": 点, "y": 点[1]})
    return sorted(结果, key=lambda 项: 项["y"])


def _认字(引擎, 块: np.ndarray, 倍: float) -> list[tuple[str, float, float, float, float]]:
    大 = cv2.resize(块, None, fx=倍, fy=倍, interpolation=cv2.INTER_CUBIC if 倍 > 1 else cv2.INTER_AREA)
    返回 = 引擎(大)
    出 = []
    for 项 in (返回[0] if isinstance(返回, tuple) else 返回) or []:
        try:
            框, 文 = 项[0], str(项[1] or "").strip()
            xs, ys = [float(点[0]) / 倍 for 点 in 框], [float(点[1]) / 倍 for 点 in 框]
        except (TypeError, ValueError, IndexError):
            continue
        if 文:
            出.append((文, sum(xs) / len(xs), sum(ys) / len(ys), min(xs), max(ys) - min(ys)))
    return 出


def 认(图: np.ndarray, 引擎) -> 切换页 | None:
    """是切换ID页就返回面板、✕ 和名单（名单可能还没载入，是空的）；不是返回 None。"""
    页 = 找面板(图)
    if 页 is None:
        return None
    高, 宽 = 图.shape[:2]
    左, 上 = round(页.名单区[0] * 宽 / 参考宽), round(页.名单区[1] * 高 / 参考高)
    块 = 图[上:, 左:]
    项们 = _认字(引擎, 块, min(4.0, _认字宽 / max(1, 块.shape[1])))
    名单 = 解析名单(项们, lambda x, y: (round((x + 左) * 参考宽 / 宽), round((y + 上) * 参考高 / 高)))
    return 切换页(页.名单区, 页.小窗, 页.关, tuple(名单), any(_界线.search(项[0]) for 项 in 项们))
