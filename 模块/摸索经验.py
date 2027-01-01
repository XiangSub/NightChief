"""没见过的画面怎么过去：试过什么、哪一下管用，记在本机，下次碰到直接照做。

用户 2027-01-01：「新活动来了脚本不会做，死机了，活动是点三下。我不是之前有交代要放尝试加记录学习的吗」。

每种办法记两笔账：在这张画面上成过几次、没成几次；在这个场合（打完仗、登录……）成过几次、没成几次。
见过的画面照它自己的账挑，没见过的先照这个场合的账，都没有就照 ``先验`` 的先后。
只记画面缩到很小以后的明暗和点了哪里，不记字、不记名字；试的当下怎么点在 ``任务流程/没见过的画面.py``。
"""
from __future__ import annotations

import base64
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from 工具包.异常记录 import 记录当前异常
from 工具包.运行路径 import 解析数据子路径

指纹宽, 指纹高 = 24, 18
算离开了 = 0.80                       # 最后那张跟点之前这张比，低过它就是走到别的画面去了
算同一张 = 0.90                       # 两张指纹的相关系数；同一页光效在动也有 0.95 以上
最多记几张 = 200
先验份量 = 2.0                        # 一种办法试过两次以后，自己的账就跟先验一样重
够把握 = 0.5
# 还没试过时的先后：能关就关，有明说「继续」的就点它，再来才是点中间
先验 = {"红叉": 0.9, "取消": 0.8, "按钮": 0.7, "点中间": 0.6, "点下面": 0.35}


@dataclass(frozen=True)
class 一步:
    纹: np.ndarray                    # 点之前那张画面的指纹
    招: str                           # 先验 里的一种；按钮写成「按钮:继续」
    点: tuple[int, int]
    动了: bool                        # 点了以后画面有没有变


def 空账() -> dict:
    return {"版本": 1, "画面": [], "场合": {}}


def 指纹(图: np.ndarray) -> np.ndarray:
    """缩到 24×18 的灰度，去掉整体明暗；认的是大块的样子，粒子和小字不影响。"""
    灰 = cv2.cvtColor(图, cv2.COLOR_BGR2GRAY) if 图.ndim == 3 else 图
    小 = cv2.resize(灰, (指纹宽, 指纹高), interpolation=cv2.INTER_AREA).astype(np.float32)
    小 = 小 - float(小.mean())
    散 = float(小.std())
    return 小 / 散 if 散 > 1e-3 else 小


def 多像(甲: np.ndarray, 乙: np.ndarray) -> float:
    return float((甲 * 乙).mean()) if 甲.shape == 乙.shape else 0.0


def _编(纹: np.ndarray) -> str:
    return base64.b64encode(np.clip(np.round(纹 * 24), -127, 127).astype(np.int8).tobytes()).decode("ascii")


def _解(文: str) -> np.ndarray | None:
    try:
        数 = np.frombuffer(base64.b64decode(文), np.int8)
        return (数.astype(np.float32) / 24).reshape(指纹高, 指纹宽)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- 存在哪
def 目录() -> Path:
    return 解析数据子路径("数据集", "没见过的画面")


def 读(路径: Path | None = None) -> dict:
    """读不到、坏了、格式不对都当作还没学过，不影响挂机。"""
    路 = 路径 or 目录() / "经验.json"
    try:
        账 = json.loads(路.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return 空账()
    except (OSError, ValueError):
        记录当前异常()
        return 空账()
    if not isinstance(账, dict):
        return 空账()
    画面 = [项 for 项 in 账.get("画面") or [] if isinstance(项, dict) and isinstance(项.get("招"), dict)
            and _解(项.get("纹")) is not None] if isinstance(账.get("画面"), list) else []
    场合 = {str(键): 值 for 键, 值 in 账["场合"].items() if isinstance(值, dict)} if isinstance(账.get("场合"), dict) else {}
    return {"版本": 1, "画面": 画面, "场合": 场合}


def 存(账: dict, 路径: Path | None = None) -> bool:
    路 = 路径 or 目录() / "经验.json"
    try:
        路.parent.mkdir(parents=True, exist_ok=True)
        临时 = 路.with_suffix(".tmp")
        临时.write_text(json.dumps(账, ensure_ascii=False), encoding="utf-8")
        os.replace(临时, 路)
        return True
    except OSError:
        记录当前异常()
        return False


# ---------------------------------------------------------------- 照账挑
def 找画面(账: dict, 纹: np.ndarray) -> dict | None:
    """以前见过的、最像的那张；不够像返回 None。"""
    最像 = max(((多像(_解(项["纹"]), 纹), 序) for 序, 项 in enumerate(账["画面"])), default=(0.0, -1))
    return 账["画面"][最像[1]] if 最像[0] >= 算同一张 else None


def _成败(表: dict | None, 招: str) -> tuple[int, int]:
    值 = (表 or {}).get(招)
    try:
        return max(0, int(值[0])), max(0, int(值[1]))
    except (TypeError, ValueError, IndexError):
        return 0, 0


def 成算(账: dict, 场合: str, 画面: dict | None, 招: str) -> float:
    """这一招能过去的把握：先验 → 这个场合的账 → 这张画面自己的账，一层压一层。"""
    底 = 先验.get(招.split(":")[0], 0.3)
    for 表 in (账["场合"].get(场合), (画面 or {}).get("招")):
        成, 败 = _成败(表, 招)
        底 = (成 + 底 * 先验份量) / (成 + 败 + 先验份量)
    return 底


def 先后(账: dict, 场合: str, 纹: np.ndarray, 招们: list[str]) -> list[str]:
    画面 = 找画面(账, 纹)
    return sorted(招们, key=lambda 招: -成算(账, 场合, 画面, 招))


def 会了(账: dict, 场合: str, 纹: np.ndarray) -> bool:
    """这张画面以前靠自己过去过，而且多半管用；会了就不用再等着看它会不会自己消失。"""
    画面 = 找画面(账, 纹)
    if 画面 is None:
        return False
    return any(成 > 0 and 成 / (成 + 败) >= 够把握 for 成, 败 in (_成败(画面["招"], 招) for 招 in 画面["招"]))


# ---------------------------------------------------------------- 记一趟
def _加(表: dict | None, 招: str, 成了: bool) -> dict:
    成, 败 = _成败(表, 招)
    return {**(表 or {}), 招: [成 + 成了, 败 + (not 成了)]}


def 离开了(步: 一步, 最后: np.ndarray | None) -> bool:
    return 最后 is not None and 多像(步.纹, 最后) < 算离开了


def 记一趟(账: dict, 场合: str, 步们: list[一步], 过去了: bool, 现在: float | None = None, 最后: np.ndarray | None = None) -> dict:
    """走完一趟再记：过去了，或者离开了这张画面（后面又跳出别的没见过的），画面有动的那几步都算功劳；
    还停在原来那张、或点了没反应的，算没成。``最后``：走完时那张的指纹。返回新的账。"""
    现在 = time.time() if 现在 is None else 现在
    画面们, 场合账 = list(账["画面"]), 账["场合"].get(场合)
    for 步 in 步们:
        成了 = bool(步.动了 and (过去了 or 离开了(步, 最后)))
        场合账 = _加(场合账, 步.招, 成了)
        旧 = 找画面({"画面": 画面们}, 步.纹)
        新 = {
            "纹": 旧["纹"] if 旧 else _编(步.纹), "场合": 场合, "招": _加((旧 or {}).get("招"), 步.招, 成了),
            "点": {**((旧 or {}).get("点") or {}), 步.招: [int(步.点[0]), int(步.点[1])]},
            "见过": int((旧 or {}).get("见过") or 0) + 1, "最近": 现在,
        }
        画面们 = [项 for 项 in 画面们 if 项 is not 旧] + [新]
    画面们 = sorted(画面们, key=lambda 项: float(项.get("最近") or 0))[-最多记几张:]
    return {"版本": 1, "画面": 画面们, "场合": {**账["场合"], 场合: 场合账 or {}}}


def 摘要(账: dict | None = None) -> tuple[int, int]:
    """（学会了几张，还不会几张）。"""
    账 = 读() if 账 is None else 账
    会 = sum(any(_成败(项["招"], 招)[0] > 0 for 招 in 项["招"]) for 项 in 账["画面"])
    return 会, len(账["画面"]) - 会
