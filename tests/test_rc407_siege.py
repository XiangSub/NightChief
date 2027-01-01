"""rc407：攻城机器真的带得上、认得出、放得下；什么时候放自己学。列表截图是 2027-01-01 实机（只留卡片那一条）。"""
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import MagicMock

import cv2
import numpy as np
import pytest

from 任务流程.主世界打鱼.进攻 import 进攻任务
from 任务流程.军队配置 import 兵种资料
from 任务流程.军队配置 import 编辑军队 as 编
from 任务流程.军队配置 import 军队格 as 格
from 模块.公共 import 阵容预设 as 预设
from 模块.学习 import 战斗学习

夹 = Path(__file__).parent / "fixtures" / "rc407"


def _列表(名):
    整 = np.zeros((600, 800, 3), np.uint8)
    整[:] = (40, 60, 90)
    条 = cv2.imdecode(np.fromfile(str(夹 / f"{名}.jpg"), np.uint8), cv2.IMREAD_COLOR)
    整[600 - 条.shape[0]:] = 条
    return 整


第一页 = ["攻城战车", "攻城飞艇", "攻城气球", "攻城训练营", "攻城滚木车"]


@pytest.mark.parametrize("名, 有", [("攻城列表_彩色", 第一页), ("攻城列表_带满变灰", 第一页),
                                 ("攻城列表_第二页", ["攻城滚木车", "攻城烈焰车", "攻城钻机", "部队发射器"])])
def test_攻城列表打开了_彩色变灰都认得每一台(名, 有):
    图 = _列表(名)
    assert 编.列表已打开(图, "攻城")
    认到 = {名: 编.查找兵种卡片(图, 名) for 名 in 兵种资料.攻城列表}
    assert sorted(名 for 名, 果 in 认到.items() if 果) == sorted(有)
    xs = [认到[名][0][0] for 名 in 有]
    assert xs == sorted(xs) and len({认到[名][0][1] for 名 in 有}) == 1, "从左到右排着，高低一样"


def test_没解锁的不算能用_没打开的不说打开了():
    图 = _列表("攻城列表_彩色")
    图[536:560, 64:120] = 120                     # 卡片底下的「1」没了＝没解锁
    assert 编.查找攻城大卡(图, "攻城战车") is None and 编.查找攻城大卡(图, "攻城战车", 要解锁的=False)
    assert not 编.列表已打开(np.full((600, 800, 3), 60, np.uint8), "攻城")


def _任务(monkeypatch, 列表上有, 容量, 想带, 空军=True):
    """假的编辑页：列表上有哪几台、点一下多一台。"""
    现 = list(容量)
    任 = 编.编辑军队任务(MagicMock(_攻城列表认不出=False))
    加了 = []
    for 名, 做 in {"_读取人口": lambda 区: tuple(现), "_打开列表": lambda 区="攻城": True, "_收起列表": lambda: None,
                 "_逐页": lambda 最多页数=8: iter([(0, "图")]), "_清空分区": lambda 区: 现.__setitem__(0, 0) or True,
                 "_读取分区阵容": lambda 区: (None, ""), "_这套是空军": lambda: 空军,
                 "_逐个添加": lambda 区, 计划: [加了.extend([名] * 数) or 现.__setitem__(0, 现[0] + 数) for 名, 数 in 计划.items()]}.items():
        monkeypatch.setattr(任, 名, 做)
    monkeypatch.setattr(编, "查找兵种卡片", lambda 图, 名: ((1, 1), 1.0) if 名 in 列表上有 else None)
    果 = 任._配置分区("攻城", {想带: 1} if 想带 else {}, ())
    return 果, 加了


def test_想带的有就带满(monkeypatch):
    果, 加了 = _任务(monkeypatch, {"攻城气球", "攻城飞艇"}, (0, 3), "攻城气球")
    assert 加了 == ["攻城气球"] * 3 and 果 == ({"攻城气球": 3}, (3, 3))


@pytest.mark.parametrize("空军, 有, 带了", [(True, {"攻城飞艇", "攻城战车"}, "攻城飞艇"), (False, {"攻城训练营"}, "攻城训练营")])
def test_想带的没解锁_换同一路的_不空手(monkeypatch, 空军, 有, 带了):
    _, 加了 = _任务(monkeypatch, 有, (0, 1), "攻城气球" if 空军 else "攻城战车", 空军)
    assert 加了 == [带了]


def test_一台都没解锁_保持不动(monkeypatch):
    果, 加了 = _任务(monkeypatch, set(), (0, 1), "攻城气球")
    assert 果 is None and 加了 == []


def test_每套高本阵容都写了带哪台_空军带攻城气球():
    for 方案 in 预设.预设列表:
        if 方案.最高本 < 12:
            assert not 方案.攻城
            continue
        assert 方案.攻城 in 兵种资料.攻城列表, 方案.名称
        if 格.是空军({名: 值 for 名, 值 in 方案.兵种权重.items()}):
            assert 方案.攻城 == "攻城气球", 方案.名称


def test_整套导入_想带的没解锁也换一台():
    解锁 = {格.编号(名) for 名 in ("飞龙", "气球兵", "闪电法术", "冰冻法术", "攻城飞艇")}
    配 = {"兵种": {"飞龙": 8, "气球兵": 2}, "法术": {"闪电法术": 9, "冰冻法术": 2}, "攻城": {"攻城气球": 1}}
    容量 = {"兵种": (0, 300), "法术": (0, 11), "攻城": (0, 1)}
    from 任务流程.军队配置.编辑军队 import 编辑军队任务

    计划 = 格.算计划(配, 容量, ("飞龙",), 解锁, 编辑军队任务._按个数分配)
    assert 计划["攻城"] == {"攻城飞艇": 1}
    assert "攻城" not in 格.算计划(配, {**容量, "攻城": (0, 0)}, ("飞龙",), 解锁, 编辑军队任务._按个数分配), "没有工坊就不带"


# ------------------------------------------------------------ 什么时候放
def _项(类别, 名):
    return {"类别": 类别, "名称": 名, "数量": 1}


清单 = [_项("英雄", "英雄_大守护者"), _项("攻城器械", "兵种_攻城气球"), _项("兵种", "兵种_气球兵"), _项("兵种", "兵种_飞龙")]


@pytest.mark.parametrize("攻城先, 顺序", [(False, ["气球兵", "飞龙", "攻城气球", "大守护者"]), (True, ["攻城气球", "气球兵", "飞龙", "大守护者"])])
def test_攻城先下还是跟着下(攻城先, 顺序):
    排 = sorted(清单, key=lambda 项: 进攻任务.空军先后(项, (0, 0), 攻城先))
    assert [项["名称"].split("_")[1] for 项 in 排] == 顺序


def test_没开学习_照原来跟着下_也记下带的哪台():
    上 = NS(设置=NS(自动试打法=False))
    assert 进攻任务._学着挑攻城先后(上, 清单) is False and (上.本场攻城机器, 上.本场攻城先后) == ("攻城气球", "攻城跟着")
    assert 进攻任务._学着挑攻城先后(上, 清单[2:]) is False and (上.本场攻城机器, 上.本场攻城先后) == ("", "")


def test_攻城先后放进学习里_旧记录都算跟着下():
    assert 战斗学习.记录的做法({})["攻城先"] == 0.0 and 战斗学习.记录的做法({"攻城先后": "攻城先下"})["攻城先"] == 1.0
    换 = 战斗学习.能换的({"攻城先后": "攻城跟着", "阵容": "飞龙x10"})
    assert "攻城先下" in 换 and 换["攻城先下"][1]["攻城先"] == 1.0
    assert "攻城先下" not in 战斗学习.能换的({"阵容": "飞龙x10"}), "没带攻城的场次，不叫它改攻城"
