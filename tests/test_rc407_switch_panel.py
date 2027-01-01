"""rc407：Windows 上「切换ID」只是右边一条小窗，照样认得、点得对、关得掉。图里的名字是编的。"""
from pathlib import Path
from types import SimpleNamespace as NS

import cv2
import numpy as np
import pytest

from 任务流程.日常 import 切换账号 as 换
from 模块 import 多账号隔离 as 隔
from 模块.检测 import 切换ID页 as 页
from 模块.检测.OCR识别器 import 安全OCR引擎

夹 = Path(__file__).parent / "fixtures" / "rc407"
甲标 = "#2PP0LQ9YR"


def _图(名):
    return cv2.imdecode(np.fromfile(str(夹 / f"{名}.jpg"), np.uint8), cv2.IMREAD_COLOR)


@pytest.fixture(scope="module")
def 引擎():
    return 安全OCR引擎()


@pytest.mark.parametrize("名, 小窗, 叉在右", [("换号_小窗_1080p_240", True, True), ("换号_整页_720p_240", False, False)])
def test_两种版式都认得_名字本数位置都对(引擎, 名, 小窗, 叉在右):
    图 = _图(名)
    果 = 页.认(图, 引擎)
    assert 果 is not None and 果.小窗 is 小窗
    assert [(卡["名"], 卡["大本营"]) for 卡 in 果.名单] == [("AlphaKing", 16), ("BetaAlt", 19)]
    assert all(果.名单区[0] < 卡["点"][0] < 800 and 果.名单区[1] < 卡["点"][1] < 480 for 卡 in 果.名单), "点要落在卡片上，不能碰到登录"
    assert 果.关 is not None and (果.关[0] > 700) is 叉在右 and 果.关[1] < 70
    推 = 页.叉大概在(果, 图.shape)
    assert max(abs(推[0] - 果.关[0]), abs(推[1] - 果.关[1])) <= 6, "✕ 没认出来时照版式推的位置也要对"


def test_缩小成800x600照样找得到面板和叉():
    for 名 in ("换号_小窗_1080p_240", "换号_整页_720p_240"):
        果 = 页.找面板(cv2.resize(_图(名), (800, 600), interpolation=cv2.INTER_AREA))
        assert 果 is not None and 果.关 is not None


def test_别的画面不当成换号页():
    反 = [图 for 路 in (夹.parent).rglob("*") if 路.suffix in (".png", ".jpg") and "换号_" not in 路.name
         and (图 := cv2.imdecode(np.fromfile(str(路), np.uint8), cv2.IMREAD_COLOR)) is not None and 图.shape[0] >= 400 and 图.shape[1] > 图.shape[0]]
    assert len(反) > 100 and not any(页.找面板(图) is not None for 图 in 反)


def test_繁体和英文的本数也读得懂_登录以下不要():
    项们 = [("AlphaKing", 100, 50, 60, 12), ("16級大本營", 100, 72, 50, 11), ("BetaAlt", 100, 150, 60, 12), ("Town Hall: 19", 100, 172, 50, 11),
          ("Other IDs", 100, 220, 50, 11), ("Nobody", 100, 250, 60, 12), ("18级大本营", 100, 272, 50, 11)]
    assert [(卡["名"], 卡["大本营"]) for 卡 in 页.解析名单(项们)] == [("AlphaKing", 16), ("BetaAlt", 19)]


class _假机:
    """照点的位置换画面：设置页 → 换号页 → 点 ✕ 回设置页。"""

    def __init__(self, 换号图, 点叉有用=True):
        self.设置页, self.换号图, self.在换号页, self.点们, self.点叉有用 = np.full((600, 800, 3), 90, np.uint8), 换号图, False, [], 点叉有用

    def 获取原图cv(self, **_):
        return (self.换号图 if self.在换号页 else self.设置页).copy()

    def 点(self, x, y, **_):
        self.点们.append((x, y))
        if (x, y) == 换.换号按钮:
            self.在换号页 = True
        elif self.在换号页 and self.点叉有用 and y < 70:
            self.在换号页 = False
        return True


def _上下文(机, 引擎, 说):
    return NS(op=机, 获取OCR引擎=lambda: 引擎, 点击已确认安全按钮=机.点, 脚本延时=lambda *_: None, 置脚本状态=lambda 话, *_: 说.append(话),
              数据库=None, 设置=None, 鼠标=NS(_设备=NS(滑动=lambda *_: 机.点们.append("滑"))))


@pytest.fixture
def 设置好(monkeypatch, tmp_path):
    monkeypatch.setenv("COCAUTO_DATA_ROOT", str(tmp_path))
    隔.重置内存状态()
    monkeypatch.setattr(换, "_打开设置", lambda _: {"名": "AlphaKing", "标签": 甲标})
    monkeypatch.setattr(换, "核对", lambda *_: {})
    monkeypatch.setattr(换, "_关闭", lambda _: None)
    yield
    隔.重置内存状态()


@pytest.mark.parametrize("名", ["换号_小窗_1080p_240", "换号_整页_720p_240"])
def test_点到另一个号_点在那张卡上(设置好, 引擎, 名):
    机, 说 = _假机(_图(名)), []
    assert 换.点到(_上下文(机, 引擎, 说), {"显示名": "BetaAlt", "大本营": 19}) == "点了"
    卡 = next(卡 for 卡 in 页.认(_图(名), 引擎).名单 if 卡["名"] == "BetaAlt")
    assert 机.点们 == [换.换号按钮, 卡["点"]]


def test_没有那个号_看得到其他账号那条线就不用翻_关掉小窗再说没找到(设置好, 引擎):
    机, 说 = _假机(_图("换号_小窗_1080p_240")), []
    assert 换.点到(_上下文(机, 引擎, 说), {"显示名": "没有的号", "大本营": 3}) == "没找到"
    assert "滑" not in 机.点们 and not 机.在换号页


def test_名单读不出来_也一定关掉_不停在这一页(设置好):
    机, 说 = _假机(_图("换号_小窗_1080p_240")), []
    assert 换.点到(_上下文(机, lambda _: [], 说), {"显示名": "BetaAlt"}) == "打不开"
    assert not 机.在换号页 and any("先关掉" in 话 for 话 in 说)


def test_点叉没反应_试几次就放手_不会一直点(引擎):
    机 = _假机(_图("换号_小窗_1080p_240"), 点叉有用=False)
    机.在换号页 = True
    assert 换._关名单(_上下文(机, 引擎, [])) is False and len(机.点们) == 4


def test_看名单_看完关掉(设置好, 引擎):
    机 = _假机(_图("换号_小窗_1080p_240"))
    assert [卡["大本营"] for 卡 in 换.看名单(_上下文(机, 引擎, []))] == [16, 19] and not 机.在换号页
