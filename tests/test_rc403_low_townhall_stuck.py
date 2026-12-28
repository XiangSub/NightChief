"""rc403：12/27～12/28 新号升到 4 本后刷墙一块都没成、教程对话框没人点、兵一次只放两三个；主号换对手时云层久一点就放弃。"""
import subprocess
import sys
import threading
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

import cv2
import numpy as np
import pytest

from 任务流程.主世界打鱼.搜索敌人 import 搜索目标敌人任务, 搜索页面识别器
from 任务流程.主世界打鱼.进攻 import 进攻任务
from 任务流程.剧情引导识别 import 箭头点击最大y, 识别剧情引导
from 任务流程.升级城墙 import 城墙升级任务
from 模块 import 名称识别

夹 = Path(__file__).parent / "fixtures"


# ------------------------------------------------------------ 4 本的墙一块 5000
def 框(字, x, y):
    return [[[x, y], [x + 60, y], [x + 60, y + 20], [x, y + 20]], 字, 0.95]


def 低本面板(价="5000"):
    return [框("500000", 640, 30), 框("城墙", 349, 387), 框(价, 542, 423), 框("1/2", 376, 20), 框("信息", 215, 489),
            框("选择整行", 291, 488), 框("升级更多", 375, 487), 框("升级", 560, 488)]


def 墙任务(monkeypatch, 几本):
    任务 = 城墙升级任务.__new__(城墙升级任务)
    monkeypatch.setattr(城墙升级任务, "_几本", staticmethod(lambda: 几本))
    任务._选中墙等级 = None
    return 任务


@pytest.mark.parametrize("几本", [4, 5, 6])
def test_等级读不到_五千一块的墙照样读到价钱(monkeypatch, 几本):
    任务 = 墙任务(monkeypatch, 几本)
    状态 = 任务.解析城墙状态(低本面板(), 500_000, 500_000)
    assert 状态["金币费用"] == 5_000 and 状态["圣水费用"] is None
    assert 任务._没等级也确定是城墙(低本面板(), 状态, 500_000, 500_000)


@pytest.mark.parametrize("几本", [0, 9, 16, 19])
def test_高本或不知道几本_小数目还是当没读全(monkeypatch, 几本):
    assert 墙任务(monkeypatch, 几本).解析城墙升级费用(低本面板()) == (None, None)


def test_读到高级墙_小数目还是当没读全(monkeypatch):
    任务 = 墙任务(monkeypatch, 5)
    任务._选中墙等级 = 5
    assert 任务.解析城墙升级费用(低本面板()) == (None, None)


# ------------------------------------------------------------ 教程对话框偏下
def test_解锁野蛮人之王的对话框_点框里靠上的地方():
    图 = cv2.imdecode(np.fromfile(str(夹 / "tutorial_dialog_first_hero_rc403.jpg"), np.uint8), cv2.IMREAD_COLOR)
    结果 = 识别剧情引导(图)
    assert 结果 and 结果["类型"] == "剧情对话"
    (x, y), (左, 上, 宽, 高) = 结果["点击点"], 结果["区域"]
    assert 左 + 20 < x < 左 + 宽 - 20 and 上 + 20 < y < 上 + 高 - 20 and y <= 箭头点击最大y


# ------------------------------------------------------------ 换对手时云层久
def 搜索台(页面们, 按钮们):
    任务 = 搜索目标敌人任务.__new__(搜索目标敌人任务)
    任务.模板识别, 任务._等待下一场画面变化 = None, Mock(return_value=True)
    页 = iter(页面们)
    上 = NS(op=NS(获取屏幕图像cv=Mock(return_value=np.zeros((600, 800, 3), np.uint8))), 停止事件=threading.Event(),
           脚本延时=Mock(), 置脚本状态=Mock(), 点击已确认搜索按钮=Mock(return_value=True), 推进剧情引导=Mock(return_value=False),
           识别点击画面=Mock(side_effect=lambda **_: NS(页面=next(页, "未知"), 世界="", 可信度=0.9)))
    return 任务, 上, patch.object(搜索页面识别器, "查找下一个按钮", side_effect=按钮们)


没有, 有 = (False, (0, 0), "没有", 0.0), (True, (732, 414), "模板下一个.bmp", 0.64)


def test_云层里不算次数_出来的是新对手先看不跳过():
    任务, 上, 换 = 搜索台(["搜索对手中"] * 20 + ["未知"], [没有] * 21 + [有])
    with 换:
        assert 任务.点击下一个按钮(上) is True
    上.点击已确认搜索按钮.assert_not_called()


def test_一直在云层里_等够了照旧停手():
    任务, 上, 换 = 搜索台(["搜索对手中"] * 5000, [没有] * 5000)
    with 换:
        assert 任务.点击下一个按钮(上) is False
    assert 60 < 上.脚本延时.call_count < 400


def test_没进过云层_照旧八次就停():
    任务, 上, 换 = 搜索台(["未知"] * 50, [没有] * 50)
    with 换:
        assert 任务.点击下一个按钮(上) is False
    assert 上.脚本延时.call_count == 7


# ------------------------------------------------------------ 低本的兵一批放完
def _批次(地面打法):
    任务 = 进攻任务.__new__(进攻任务)
    上 = NS(设置=NS(是否启用高速下兵=True, 是否开启账号托管=True), 本场阵容策略类型="死鱼速刷", 本场地面打法=地面打法)
    return 任务.取高速下兵批次(上, {"类别": "兵种", "名称": "兵种_哥布林", "数量": 40}, 40)


def test_低本学着铺开下兵_一批放完不再两三个两三个地送():
    assert _批次({"铺开": "铺一整边"}) == 进攻任务.高速连点批量上限


def test_高本外围点采集器_照旧定额():
    assert _批次(None) == 3


# ------------------------------------------------------------ 这种墙只剩一块
def test_升级更多点了不变_就升这一块(monkeypatch):
    任务 = 墙任务(monkeypatch, 4)
    任务._批内延迟复位视距, 任务._本批剩余块数 = True, None
    任务.执行OCR识别 = Mock(return_value=低本面板())
    上 = NS(脚本延时=Mock(), 置脚本状态=Mock(), 点击=Mock(return_value=True))
    状态 = {"等级": 2, "状态": "可升级", "金币费用": 5_000, "圣水费用": None}
    assert 任务._尝试加选多块(上, 低本面板(), 状态, 500_000, 500_000) is None
    assert 上._本批禁用加选 is False and 上.点击.call_count == 1 and 任务.执行OCR识别.call_count == 2


# ------------------------------------------------------------ 菜单里漏读的名字
菜单行 = [([[743, 84], [785, 84], [785, 98], [743, 98]], "40 000", 0.95), ([[679, 46], [720, 46], [720, 58], [679, 58]], "建议升级", 0.95)]


def _补(引擎, 高清, 行=菜单行, 预期=("巨人",)):
    from 模块 import 菜单重读

    任务 = NS(上下文=NS(), _最近建造菜单高清ROI=高清, _允许重读=lambda 文: "宝石" not in str(文))
    return [(项[1], 菜单重读.行中心(项[0])) for 项 in 菜单重读.补漏掉的名字(任务, np.zeros((540, 215, 3), np.uint8), 行, set(预期), 引擎)]


大图 = np.zeros((648, 344, 3), np.uint8)


def test_有价钱没名字的行_用高清图补读():
    引擎 = Mock(return_value=([[[], "巨人", 0.99]], None), spec=[])
    assert _补(引擎, 大图) == [("巨人", (640, 79))]
    assert 引擎.call_args[0][0].shape[0] >= 40          # 送去读的是放大的名字那一格


@pytest.mark.parametrize("读到", [[], [[[], "巨人", 0.7]], [[[], "弓箭手", 0.99]], [[[], "购买宝石", 0.99]], [[[], "巨人", 0.99], [[], "弓", 0.99]]])
def test_读不准或不是要找的_不补(读到):
    assert _补(Mock(return_value=(读到, None), spec=[]), 大图) == []


def test_有名字的行和没有高清图时_不多读():
    引擎 = Mock(spec=[])
    有名 = [*菜单行, ([[624, 72], [650, 72], [650, 86], [624, 86]], "弓箭手", 0.95)]
    assert _补(引擎, 大图, 有名) == [] and _补(引擎, None) == []
    引擎.assert_not_called()


# ------------------------------------------------------------ 夜世界要 6 本
@pytest.mark.parametrize("几本, 要", [(4, 6), (5, 6), (6, 0), (16, 0)])
def test_夜世界要六本才修得好船(monkeypatch, 几本, 要):
    from 模块 import 账号档案

    monkeypatch.setattr(账号档案, "自己几本", lambda *a, **k: 几本)
    for 键 in ("night_star_bonus", "night_resource", "night_develop_upgrade", "night_lab_research"):
        assert 账号档案.还没解锁(键) == 要


# ------------------------------------------------------------ 被请退时收拾好再走
@pytest.mark.skipif(sys.platform == "win32", reason="Windows 没有 SIGTERM 这一套")
@pytest.mark.parametrize("会退", [True, False])
def test_收到请退信号_收拾好才走(会退):
    码 = ("import threading,time\nfrom 工具包.崩溃看护 import 被请退就收拾好再走\n完 = threading.Event()\n"
         f"被请退就收拾好再走({'完.set' if 会退 else 'lambda: None'}, lambda: print('收尾', flush=True), 最多等=0.5)\nprint('好了', flush=True)\n"
         "while not 完.wait(0.05): pass\nprint('正常走完', flush=True)")
    进程 = subprocess.Popen([sys.executable, "-c", 码], cwd=夹.parents[1], stdout=subprocess.PIPE, text=True, encoding="utf-8")
    assert 进程.stdout.readline().strip() == "好了"
    进程.terminate()
    出, _ = 进程.communicate(timeout=10)
    assert 进程.returncode == 0 and 出.strip() == ("正常走完" if 会退 else "收尾")


# ------------------------------------------------------------ 夜世界研究：工期读花、分成两格
def _字(文, x, y, 宽=70):
    return [[[x, y], [x + 宽, y], [x + 宽, y + 16], [x, y + 16]], 文, 0.95]


# 12/28 09:35 主号真机读到的原字
夜研菜单 = [_字("狂暴野蛮人", 621, 105, 40), _字("S天12小时", 749, 102, 40), _字("3200 000", 730, 118, 50)]
夜研窗 = [_字("确定升至16级吗？", 340, 33, 120), _字("升级时间", 475, 445, 40), _字("5天12小时", 520, 442, 50),
        _字("在部署后的16秒内狂暴，移动速度和伤", 175, 470, 200), _字("3200000", 539, 507, 60), _字("0/1", 736, 567, 20)]


def test_工期的五读成S_标题和时间分两格_两边对得上():
    五天半 = 5 * 86400 + 12 * 3600
    assert 名称识别.菜单行价格工期(夜研菜单, 113.0) == (3_200_000, 五天半)
    assert 名称识别.窗内价格工期(夜研窗) == (3_200_000, 五天半)


@pytest.mark.parametrize("文, 秒", [("S天12小时", 475200), ("l天6小时", 108000), ("1O小时", 36000), ("5天12小时", 475200), ("45分", 2700),
                                ("天12小时", None), ("今天", None), ("升级时间2天", 172800), ("LVS天", None)])
def test_工期换算(文, 秒):
    assert 名称识别._工期秒(文) == 秒


def test_窗里别处的时间不当成工期():
    窗 = [_字("升级时间", 475, 445, 40), _字("16秒内狂暴", 175, 442, 60), _字("3200000", 539, 507, 60)]
    assert 名称识别.窗内价格工期(窗) == (3_200_000, None)
