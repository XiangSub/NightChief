"""rc408：什么分辨率、什么 DPI 的模拟器都统一成一直在测的那一种；换号窗开没开问安卓；没看成的过一阵再看。全是假数据。"""
import signal
import subprocess
from pathlib import Path
from types import SimpleNamespace as NS

import cv2
import numpy as np
import pytest

from 任务流程.日常 import 切换账号 as 换
from 模块 import BlueStacks设置 as 蓝
from 模块 import 多账号隔离 as 隔
from 模块 import 安卓界面 as 安
from 模块 import 模拟器画面 as 画
from 模块 import 轮流换号 as 轮
from 模块.检测 import 切换ID页 as 页
from 模块.检测.OCR识别器 import 安全OCR引擎

包, 现在 = "com.supercell.clashofclans", 1_800_000_000.0


# ---------------------------------------------------------------- 画面大小和 DPI
@pytest.mark.parametrize("宽, 高, 合适", [
    (1280, 720, True), (1600, 900, True), (1920, 1080, True), (2560, 1440, True), (1366, 768, True), (720, 1280, True),
    (1280, 800, False), (1920, 1200, False), (1024, 768, False), (800, 600, False), (2560, 1080, False),
    (2340, 1080, False), (3840, 2160, False), (3200, 1800, False), (960, 540, False)])
def test_哪些大小能直接用(宽, 高, 合适):
    assert (画.不合适在哪(宽, 高) == "") is 合适


@pytest.mark.parametrize("短边, 密度", [(720, 320), (900, 400), (1080, 480), (1440, 640)])
def test_每种高度该用的DPI_短边都是360dp(短边, 密度):
    assert 画.标准密度(短边) == 密度


class _机:
    """照命令改自己的大小和 DPI。``听话`` 为假时命令不生效。"""
    允许实体设备 = False

    def __init__(self, 宽=1280, 高=720, 密度=320, 听话=True, mumu=False, 实体=False):
        self.本来, self.本密度, self.大小, self.密度 = (宽, 高), 密度, None, None
        self.听话, self.mumu, self.允许实体设备, self.令们, self.关流 = 听话, mumu, 实体, [], 0

    def _是MuMu连接(self):
        return self.mumu

    def 关闭录屏流(self):
        self.关流 += 1

    def 执行(self, 参数, **_):
        assert 参数[0] == "shell"
        出, 令串 = "", 参数[1]
        if 令串.startswith("("):               # 改的命令都放在模拟器后台跑，不等回话
            assert 令串.endswith(") >/dev/null 2>&1 &")
            令串 = 令串[1:令串.index(")")]
        else:
            assert 令串 in ("wm size; wm density", "input keyevent 3"), 令串
        for 令 in 令串.split("; "):
            if 令 == "wm size":
                出 += f"Physical size: {self.本来[0]}x{self.本来[1]}\n" + (f"Override size: {self.大小[0]}x{self.大小[1]}\n" if self.大小 else "")
                continue
            if 令 == "wm density":
                出 += f"Physical density: {self.本密度}\n" + (f"Override density: {self.密度}\n" if self.密度 else "")
                continue
            self.令们.append(令)
            头, _, 值 = 令.rpartition(" ")
            if 头 == "wm size" and (值 == "reset" or self.听话):
                self.大小 = None if 值 == "reset" else tuple(map(int, 值.split("x")))
            if 头 == "wm density" and (值 == "reset" or self.听话):
                self.密度 = None if 值 == "reset" else int(值)
        return 出

    def 获取屏幕图像cv(self, *_):
        宽, 高 = self.大小 or self.本来
        return np.zeros((min(宽, 高), max(宽, 高), 3), np.uint8)


def _换(机, 做=画.换成标准, **参):
    说 = []
    return 做(机, lambda 话, *_: 说.append(话), lambda _: None, **参), 说


@pytest.mark.parametrize("宽, 高, 密度", [(1280, 720, 320), (720, 1280, 320), (1600, 900, 400), (1920, 1080, 480), (1920, 1080, 470)])
def test_本来就是标准的_一样都不动(宽, 高, 密度):
    机 = _机(宽, 高, 密度)
    assert _换(机) == (None, []) and 机.令们 == []


@pytest.mark.parametrize("宽, 高, 密度, 该", [(1920, 1080, 240, 480), (1600, 900, 240, 400), (1280, 720, 160, 320), (1280, 720, 240, 320), (2560, 1440, 320, 640)])
def test_只是DPI不同_只改DPI_分辨率不动(宽, 高, 密度, 该):
    机 = _机(宽, 高, 密度)
    果, 说 = _换(机)
    assert 果 is True and 机.令们 == [f"wm density {该}"] and len(说) == 1 and str(该) in 说[0]
    assert _换(机) == (None, []), "换过以后不再换"


def test_游戏已经开着_可能在打仗_先不改DPI_等进村再补():
    机 = _机(1920, 1080, 240)
    assert _换(机, 游戏开着=True) == (None, []) and 机.令们 == []
    assert _换(机, 画.统一DPI)[0] is True and 机.密度 == 480


@pytest.mark.parametrize("宽, 高, 大小", [(1280, 800, "1280x720"), (1024, 768, "1280x720"), (800, 1280, "720x1280"), (1200, 1920, "720x1280"), (3840, 2160, "1280x720")])
@pytest.mark.parametrize("游戏开着", [False, True])
def test_不是16比9的换成1280x720_游戏开着先回桌面_录屏重开(宽, 高, 大小, 游戏开着):
    机 = _机(宽, 高, 240)
    果, 说 = _换(机, 游戏开着=游戏开着)
    assert 果 is True and 机.令们 == ["input keyevent 3"] * 游戏开着 + [f"wm size {大小}", "wm density 320"] and 机.关流 == 1
    assert f"{max(宽, 高)}×{min(宽, 高)}" in 说[0] and "换好了" in 说[-1] and _换(机) == (None, [])


def test_大小换不成_换回原样_教人怎么设_这次不再试():
    机 = _机(1280, 800, 240, 听话=False)
    果, 说 = _换(机)
    assert 果 is False and 机.令们[-2:] == ["wm size reset", "wm density reset"] and "1280×720" in 说[-1] and "设置" in 说[-1]
    机.令们.clear()
    assert _换(机) == (None, []) and _换(机, 画.统一DPI) == (None, []) and 机.令们 == []


def test_DPI改不成_改回去_照现在的样子认():
    机 = _机(1920, 1080, 240, 听话=False)
    果, 说 = _换(机, 画.统一DPI)
    assert 果 is False and 机.令们 == ["wm density 480", "wm density reset"] and "没改成" in 说[-1]


def test_真手机一条命令都不发():
    机 = _机(1080, 2340, 440, 实体=True)
    机.执行 = lambda *_, **__: pytest.fail("真手机不能动")
    assert _换(机) == (None, []) and _换(机, 画.统一DPI) == (None, [])


@pytest.mark.parametrize("宽, 高", [(1280, 800), (1920, 1080)])
def test_MuMu_一样都不动_大小不对由截图那边提醒(宽, 高):
    from 核心.ADB屏幕 import 检查分辨率比例告警

    机 = _机(宽, 高, 240, mumu=True)
    assert _换(机) == (None, []) and _换(机, 画.统一DPI) == (None, []) and 机.令们 == []
    assert ("1280×720" in (检查分辨率比例告警(宽, 高) or "")) is (宽 * 9 != 高 * 16)


def test_读不到大小_出错_都当作不用换():
    机 = _机()
    机.执行 = lambda *_, **__: b"error: no such service"
    assert _换(机) == (None, [])
    assert _换(None, 画.统一DPI) == (None, [])


@pytest.mark.parametrize("宽, 高, 做", [(1280, 800, 画.换成标准), (1920, 1080, 画.换成标准), (1920, 1080, 画.统一DPI)])
def test_模拟器刚开机在忙_没回应_这次先不换_下次再换(宽, 高, 做):
    机 = _机(宽, 高, 240)
    好的, 机.执行 = 机.执行, lambda *_, **__: (_ for _ in ()).throw(OSError("ADB 命令超时"))
    assert _换(机, 做)[0] is False
    机.执行 = 好的
    assert _换(机, 做)[0] is True


def test_改得慢_多看几次就看到了():
    机, 几次 = _机(1920, 1080, 240), [0]
    真 = 机.执行

    def 慢(参数, **_):
        if 参数[1] == "wm size; wm density":
            几次[0] += 1
            if 1 < 几次[0] < 6:                # 已经下了命令，安卓还没改过来
                return "Physical size: 1920x1080\nPhysical density: 240\n"
        return 真(参数)

    机.执行 = 慢
    assert _换(机)[0] is True and 几次[0] == 6 and 机.密度 == 480


def test_桌面全黑_截图报错_照安卓报的大小算():
    机 = _机(1280, 800, 240)
    机.获取屏幕图像cv = lambda *_: (_ for _ in ()).throw(RuntimeError("截图后端 adb_raw 画面无效：画面全黑"))
    assert _换(机)[0] is True and 机.大小 == (1280, 720)


def test_安卓说换了_截图还是老样子_不算换好():
    机 = _机(1280, 800, 240)
    机.获取屏幕图像cv = lambda *_: np.zeros((800, 1280, 3), np.uint8)
    果, 说 = _换(机)
    assert 果 is False and 机.大小 is None and "1280×720" in 说[-1]


# ---------------------------------------------------------------- 问安卓
def _焦点(窗们, 旧=""):
    """照实机 ``dumpsys input`` 的样子；后面那段是上次没响应时的旧记录，不能算。"""
    段 = lambda 们: "  FocusedWindows:" + ("".join(f"\n    displayId={层}, name='{名}'" for 层, 名 in 们) if 们 else " <none>")      # noqa: E731
    应用 = f"  FocusedApplications:\n    displayId=0, name='ActivityRecord{{1 u0 {包}/com.supercell.titan.GameApp}} t2}}', dispatchingTimeout=5000ms\n"
    return f"INPUT MANAGER\n{应用}{段(窗们)}\n  FocusRequests:\n    displayId=0, name='9 Panel:{包}/x' result='OK'\n{应用}{段([(0, 旧)] if 旧 else [])}\n"


开着的窗, 游戏窗 = f"46c6b25 Panel:{包}/com.supercell.titan.GameApp", f"6ebec79 {包}/com.supercell.titan.GameApp"


@pytest.mark.parametrize("文, 该", [
    (_焦点([(0, 开着的窗)]), True), (_焦点([(0, 游戏窗)]), False),
    (_焦点([(0, "1 com.mumu.launcher/x.Home"), (2, 开着的窗)]), True), (_焦点([(0, "1 com.mumu.launcher/x.Home"), (2, 游戏窗)]), False),
    (_焦点([(0, 游戏窗)], 旧=开着的窗), False), (_焦点([], 旧=开着的窗), None),
    (f"  FocusedWindow: name='Window{{99 u0 Panel:{包}/com.supercell.titan.GameApp}}'\n", True),      # 安卓 7 的写法
    (_焦点([(0, "1 com.uncube.launcher3/com.bluestacks.launcher.activity.HomeActivity")]), None), ("", None)])
def test_换号窗开没开_看焦点在哪个窗口(文, 该):
    assert 安.面板开着(NS(执行=lambda *_, **__: 文, _目标包名=包)) is 该
    assert 安.面板开着(NS(执行=lambda *_, **__: 文.replace("\n", "\r\n").encode(), _目标包名=包)) is 该


@pytest.mark.parametrize("窗", [开着的窗, 游戏窗])
def test_MuMu_换号窗开着也算游戏在前台_不然点号点叉全被自己拦下(窗):
    from 模块.ADB设备操作类 import ADB设备操作类 as 类

    文 = _焦点([(2, 窗)])
    assert 类._解析MuMu输入焦点(文) == ("2", 包) and 类._解析MuMu焦点包名(文, 包) == 包 and 类._解析MuMu逻辑显示ID(文, 包) == "2"


def test_问焦点出错_当作问不出来():
    assert 安.面板开着(NS(执行=lambda *_, **__: (_ for _ in ()).throw(OSError("断了")), _目标包名=包)) is None
    assert 安.面板开着(None) is None and 安.面板开着(NS(执行=lambda *_, **__: pytest.fail("不知道是哪个游戏就不问"))) is None


# ---------------------------------------------------------------- 没看成的名单
@pytest.fixture
def 家(monkeypatch, tmp_path):
    monkeypatch.setenv("COCAUTO_DATA_ROOT", str(tmp_path))
    隔.重置内存状态()
    yield tmp_path
    隔.重置内存状态()


def test_没看成_以前的名单留着_过十分钟再看(家):
    隔.记切换名单([{"名": "AlphaKing", "大本营": 16}, {"名": "BetaAlt", "大本营": 19}], 现在=1000.0)
    隔.记没看成("「切换ID」页没读出来", 现在=2000.0, 版本="rc408")
    索 = 隔.读取索引()
    assert [号["名"] for 号 in 索["切换名单"]["账号"]] == ["AlphaKing", "BetaAlt"]
    assert not 轮.该看名单(索, 2000.0 + 599, "rc408") and 轮.该看名单(索, 2000.0 + 601, "rc408")
    assert 轮.下次看名单(索) == 2600.0


def test_连着没看成_越隔越久_最多六小时(家):
    隔过 = []
    for 次 in range(6):
        隔.记没看成("没读出来", 现在=0.0, 版本="rc408")
        隔过.append(轮.下次看名单(隔.读取索引()) / 60)
    assert 隔过 == [10, 30, 120, 360, 360, 360]


def test_程序更新了_或者刚按开始_马上重看(家):
    隔.记没看成("没读出来", 现在=5000.0, 版本="rc407")
    索 = 隔.读取索引()
    assert 轮.该看名单(索, 5001.0, "rc408") and not 轮.该看名单(索, 5001.0, "rc407")
    assert 轮.该看名单(索, 5001.0, "rc407", 刚开始=True)
    隔.记没看成("没读出来", 现在=5002.0, 版本="rc408")
    assert 隔.读取索引()["名单没看成"]["次数"] == 1, "新版本从头数"


def test_看成了_一天看一次_刚开始也不重复看(家):
    隔.记没看成("没读出来", 现在=1.0, 版本="rc408")
    隔.记切换名单([{"名": "AlphaKing", "大本营": 16}], 现在=100.0)
    索 = 隔.读取索引()
    assert "名单没看成" not in 索 and not 轮.该看名单(索, 200.0, "rc408", 刚开始=True) and 轮.该看名单(索, 100.0 + 24 * 3600, "rc408")


def test_旧版没读出来时记的空名单_不当成没有别的号(家):
    隔.记切换名单([], 现在=100.0)
    索 = 隔.读取索引()
    assert not 轮.该看名单(索, 500.0) and 轮.该看名单(索, 701.0) and 轮.该看名单(索, 101.0, 刚开始=True)
    assert 轮.该看名单({}, 1_800_000_000.0)


# ---------------------------------------------------------------- Mac：占着锁的 adb、被系统降级
@pytest.mark.parametrize("本来有, 平台, 写了", [(False, "darwin", True), (True, "darwin", False), (False, "win32", False)])
def test_Mac不让模拟器打盹_设过的不改_别的系统不碰(monkeypatch, 本来有, 平台, 写了):
    令们 = []
    monkeypatch.setattr(蓝.sys, "platform", 平台)
    monkeypatch.setattr(蓝.subprocess, "run", lambda 令, **_: 令们.append(令) or subprocess.CompletedProcess(
        令, 0 if 本来有 or "write" in 令 else 1))
    assert 蓝.别让它打盹() is 写了 and any("write" in 令 for 令 in 令们) is 写了
    assert all(令[2:4] == ["com.now.gg.BlueStacks", "NSAppSleepDisabled"] for 令 in 令们)


def test_重开模拟器以前_三样都做_一样没成也照样开(monkeypatch):
    做过 = []
    monkeypatch.setattr(蓝.sys, "platform", "darwin")
    monkeypatch.setattr(蓝, "BlueStacks正在运行", lambda: False)
    monkeypatch.setattr(蓝, "放开占着的锁", lambda: 做过.append("锁") or 0)
    monkeypatch.setattr(蓝, "别让它打盹", lambda: 做过.append("盹") or False)
    monkeypatch.setattr(蓝, "打开ADB", lambda: 做过.append("ADB") or True)
    assert 蓝.打开前准备() is True and 做过 == ["盹", "锁", "ADB"]
    monkeypatch.setattr(蓝, "放开占着的锁", lambda: (_ for _ in ()).throw(OSError("没有 lsof")))
    assert 蓝.打开前准备() is False


@pytest.mark.parametrize("宽, 高, 要提醒", [(720, 1280, False), (1080, 1920, False), (1280, 800, True), (800, 1280, True)])
def test_屏幕只是还竖着_不说它不是16比9(宽, 高, 要提醒):
    from 核心.ADB屏幕 import 检查分辨率比例告警

    assert (检查分辨率比例告警(宽, 高) is not None) is 要提醒


def test_只结束占着锁的adb_别的不碰(monkeypatch, tmp_path):
    (tmp_path / "bst_plr_Tiramisu64_takeover_nxt_mac2.lock").touch()
    命令们 = {"11": "/Applications/BlueStacks.app/Contents/MacOS/hd-adb -L tcp:5038 fork-server server", "12": "/Applications/BlueStacks.app/Contents/MacOS/BlueStacks", "13": "adb fork-server", "14": "vim adb notes"}
    停了 = []
    monkeypatch.setattr(蓝.sys, "platform", "darwin")
    monkeypatch.setattr(蓝.subprocess, "run", lambda 令, **_: subprocess.CompletedProcess(
        令, 0, "11\n12\n13\n14\n" if 令[0].endswith("lsof") else 命令们[令[2]], ""))
    monkeypatch.setattr(蓝.os, "kill", lambda 号, 信: 停了.append((号, 信)))
    assert 蓝.放开占着的锁(tmp_path) == 2 and sorted(停了) == [(11, signal.SIGTERM), (13, signal.SIGTERM)]
    assert 蓝.放开占着的锁(tmp_path / "没有") == 0


# ---------------------------------------------------------------- 换号窗：各种屏幕都找得到，开没开、关没关问安卓
def _画窗(宽, 高, 密度):
    """照实机量到的版式画一个换号窗：短边不到 600dp 是整页（左 45% 蓝，✕ 离左上 28、31.5dp），满 600dp 是右边 400dp 的小窗。"""
    倍 = 密度 / 160
    图 = np.full((高, 宽, 3), (60, 80, 70), np.uint8)
    整页 = min(宽, 高) / 倍 < 600
    左 = round(宽 * 0.45) if 整页 else round(宽 - 400 * 倍)
    图[:, 左:] = 241
    if 整页:
        图[:, :左] = (130, 50, 15)
        叉x, 叉y, 卡上 = 28 * 倍, 31.5 * 倍, 76 * 倍
    else:
        图[:高 // 3, 左:] = (130, 50, 15)
        图[高 // 3:高 // 3 + round(88 * 倍), 左:] = 255
        叉x, 叉y, 卡上 = 宽 - 36.5 * 倍, 35.5 * 倍, 高 / 3 + 125 * 倍
    图[round(卡上):round(卡上 + 70 * 倍), round(左 + 17 * 倍):round(宽 - 17 * 倍)] = 255
    半, 粗 = 8 * 倍, max(2, round(3 * 倍))
    for 甲, 乙 in (((-半, -半), (半, 半)), ((-半, 半), (半, -半))):
        cv2.line(图, *((round(叉x + x), round(叉y + y)) for x, y in (甲, 乙)), (255, 255, 255), 粗, cv2.LINE_AA)
    return 图, 整页, (叉x * 800 / 宽, 叉y * 600 / 高)


@pytest.mark.parametrize("宽, 高", [(1280, 720), (1366, 768), (1600, 900), (1920, 1080), (2560, 1440), (1280, 800), (1920, 1200), (1024, 768), (1600, 1200), (2340, 1080), (2560, 1080)])
@pytest.mark.parametrize("密度", [160, 200, 240, 280, 320, 400, 480, 560, 640])
def test_每种分辨率配每种DPI_都分得出整页小窗_找得到叉(宽, 高, 密度):
    if min(宽, 高) * 160 / 密度 < 320:
        pytest.skip("字大到一屏放不下，没有模拟器这样设")
    图, 整页, 叉 = _画窗(宽, 高, 密度)
    果 = 页.找面板(图)
    assert 果 is not None and 果.小窗 is not 整页
    推 = 页.叉大概在(果, 图.shape)
    assert 果.关 is not None and abs(果.关[0] - 叉[0]) <= 2 and abs(果.关[1] - 叉[1]) <= 2
    半宽, 半高 = 24 * 密度 / 160 * 800 / 宽, 24 * 密度 / 160 * 600 / 高       # 按钮是 48dp 见方
    assert abs(推[0] - 叉[0]) <= 半宽 and abs(推[1] - 叉[1]) <= 半高, "没认出来时照版式推的点，也要落在按钮里"


def test_字相对最小的小窗_名字本数照样读得出来():
    图 = cv2.imdecode(np.fromfile(str(Path(__file__).parent / "fixtures" / "rc408" / "换号_小窗_1440p_160.jpg"), np.uint8), cv2.IMREAD_COLOR)
    果 = 页.认(图, 安全OCR引擎())
    assert [(卡["名"], 卡["大本营"]) for 卡 in 果.名单] == [("AlphaKing", 16), ("BetaAlt", 19)] and 果.到底 and 果.关 is not None


class _窗机:
    """换号窗开没开照安卓说；记下点了哪里、按了几次返回。"""
    _目标包名, 允许实体设备 = 包, False

    def __init__(self, 开着=False, 第几下才开=1, 点叉有用=True, 安卓答得出=True, 页们=()):
        self.开着, self.第几下才开, self.点叉有用, self.安卓答得出, self.页们 = 开着, 第几下才开, 点叉有用, 安卓答得出, list(页们)
        self.点们, self.返回, self.翻, self.序 = [], 0, 0, 0

    def 执行(self, 参数, **_):
        return _焦点([(0, 开着的窗 if self.开着 else 游戏窗)]) if self.安卓答得出 else ""

    def 按键(self, 码):
        assert 码 == 4 and self.开着, "窗没开时按返回会跳出「退出游戏？」"
        self.返回, self.开着 = self.返回 + 1, False

    def 点(self, x, y, **_):
        self.点们.append((x, y))
        if (x, y) == 换.换号按钮:
            self.开着 = self.点们.count(换.换号按钮) >= self.第几下才开
        elif self.点叉有用:
            self.开着 = False
        return True

    def 滑动(self, *_):
        self.翻, self.序 = self.翻 + 1, min(self.序 + 1, len(self.页们) - 1)

    def 上下文(self, 说):
        return NS(设备=self, 点击已确认安全按钮=self.点, 脚本延时=lambda *_: None, 置脚本状态=lambda 话, *_: 说.append(话),
                  鼠标=NS(_设备=self), 数据库=None, 设置=None)


def _一页(*号们, 到底=True):
    return 页.切换页((360, 0, 800, 600), False, (35, 53), tuple(
        {"名": 名, "大本营": 本, "点": (540, 200 + 130 * 序), "y": 200 + 130 * 序} for 序, (名, 本) in enumerate(号们)), 到底)


@pytest.fixture
def 接好(monkeypatch, 家):
    def 接(机, 认得出=True):
        monkeypatch.setattr(换, "_原图", lambda _: np.zeros((720, 1280, 3), np.uint8))
        monkeypatch.setattr(换, "_看换号页", lambda _: 机.页们[机.序] if 机.开着 and 认得出 else None)
        monkeypatch.setattr(换.切换ID页, "找面板", lambda _: _一页() if 机.开着 and 认得出 else None)
        monkeypatch.setattr(换, "_打开设置", lambda _: {"名": "AlphaKing", "标签": "#2PP0LQ9YR"})
        monkeypatch.setattr(换, "核对", lambda *_: {})
        monkeypatch.setattr(换, "_关闭", lambda _: None)
        monkeypatch.setattr(换.异常留证, "留待命开头", lambda *_: Path("/Users/某人/资料/一张图.jpg"))
        return 机
    return 接


def test_第一下没点到_安卓说窗没开_再点一次(接好):
    机, 说 = 接好(_窗机(第几下才开=2, 页们=[_一页(("AlphaKing", 16), ("BetaAlt", 19))])), []
    assert 换.点到(机.上下文(说), {"显示名": "BetaAlt", "大本营": 19}) == "点了"
    assert 机.点们 == [换.换号按钮, 换.换号按钮, (540, 330)]


def test_窗开了但样子没见过_不再乱点_留图_用返回键关掉(接好):
    机, 说 = 接好(_窗机(页们=[_一页()]), 认得出=False), []
    assert 换.点到(机.上下文(说), {"显示名": "BetaAlt"}) == "打不开"
    assert 机.点们 == [换.换号按钮] and 机.返回 == 1 and not 机.开着 and "一张图.jpg" in 说[0] and "某人" not in 说[0], "日志可能会贴给别人看，不写电脑用户名"


def test_安卓答不出来_也不会一直点双箭头(接好):
    机 = 接好(_窗机(安卓答得出=False, 页们=[_一页()]), 认得出=False)
    assert 换.点到(机.上下文([]), {"显示名": "BetaAlt"}) == "打不开" and 机.点们 == [换.换号按钮] and 机.返回 == 0


def test_点叉没反应_改用返回键(接好):
    机 = 接好(_窗机(开着=True, 点叉有用=False, 页们=[_一页()]))
    assert 换._关名单(机.上下文([])) is True and 机.点们 == [(35, 53)] * 2 and 机.返回 == 1


def test_号多一屏放不下_翻到看见那条线为止_同一张卡不重复(接好):
    页们 = [_一页(("AlphaKing", 16), ("BetaAlt", 19), 到底=False), _一页(("BetaAlt", 19), ("Gamma", 12), 到底=False), _一页(("Gamma", 12), ("Delta", 4))]
    机 = 接好(_窗机(页们=页们))
    assert [卡["名"] for 卡 in 换.看名单(机.上下文([]))] == ["AlphaKing", "BetaAlt", "Gamma", "Delta"] and 机.翻 == 2 and not 机.开着
    机 = 接好(_窗机(页们=页们))
    assert 换.点到(机.上下文([]), {"显示名": "Delta", "大本营": 4}) == "点了" and 机.点们[-1] == (540, 330)


def test_滑不动就停_不会一直翻(接好):
    机 = 接好(_窗机(页们=[_一页(("AlphaKing", 16), 到底=False)]))
    assert 换.点到(机.上下文([]), {"显示名": "没有的号", "大本营": 3}) == "没找到" and 机.翻 == 1 and not 机.开着


# ---------------------------------------------------------------- 总流程
def test_进村后才补DPI_改了要等它重新进村(monkeypatch):
    from 线程.自动化机器人 import 自动化机器人 as 人

    记 = []
    monkeypatch.setattr(画, "统一DPI", lambda 设备, 说, 睡: 记.append("改") or 设备.该改)
    monkeypatch.setattr("线程.自动化机器人.生命周期.丢弃旧帧", lambda _: 记.append("丢旧帧"))
    登录 = NS(执行=lambda 首次登录: 记.append("等进村") or True)
    上 = lambda 该改: NS(设备=NS(该改=该改), 置脚本状态=lambda *_: None, 脚本延时=lambda *_: None)      # noqa: E731
    assert 人._统一DPI(上(True), 登录) is True and 记 == ["改", "丢旧帧", "等进村"]
    记.clear()
    assert 人._统一DPI(上(None), 登录) is True and 人._统一DPI(上(False), 登录) is True and 记 == ["改", "改"]
    assert 人._统一DPI(上(True), NS(执行=lambda 首次登录: False)) is False


@pytest.mark.parametrize("结果们, 该点几次", [(["打不开", "打不开"], 2), (["打不开", "已经是了"], 2), (["没找到"], 1), (["已经是了"], 1)])
def test_换号窗没打开_马上再试一次_别的结果不重试(monkeypatch, 家, 结果们, 该点几次):
    from 线程.自动化机器人 import 自动化机器人 as 人

    剩, 说 = list(结果们), []
    monkeypatch.setattr(换, "点到", lambda *_: 剩.pop(0))
    人._换到(NS(), NS(置脚本状态=lambda 话, *_: 说.append(话)), {"显示名": "BetaAlt", "大本营": 19, "槽键": "乙"}, "试")
    assert len(结果们) - len(剩) == 该点几次 and "没换成" in 说[-1]


def test_总览写明为什么看不到别的号_几点再看():
    from 界面.账号卡片 import 没看成话

    话 = 没看成话({"次数": 1, "原因": "「切换ID」页没读出来"}, 现在 + 600, 现在)
    assert "「切换ID」页没读出来" in 话 and "再看" in 话 and "停止再开始" in 话
    assert "下一轮再看" in 没看成话({"次数": 2}, 现在 - 5, 现在) and 没看成话(None, 0.0, 现在) == "" == 没看成话({"次数": 0}, 0.0, 现在)


# ---------------------------------------------------------------- 游戏刚打开、还在载入
def _查图(结果们, monkeypatch, 等=60.0):
    from 任务流程.检查图像 import 检查图像任务

    说, 出错, 剩 = [], [], list(结果们)

    def 取(*_):
        项 = 剩.pop(0)
        if isinstance(项, Exception):
            raise 项
        return 项

    任 = 检查图像任务.__new__(检查图像任务)
    任.上下文 = NS(op=NS(获取屏幕图像cv=取), 置脚本状态=lambda 话, *_: 说.append(话), 脚本延时=lambda *_: None)
    monkeypatch.setattr(任, "异常处理", lambda 异常, **_: 出错.append(str(异常)), raising=False)
    monkeypatch.setattr(任, "等载入秒", 等, raising=False)
    return 任.执行(), 说, 出错, len(剩)


黑 = RuntimeError("ADB 截图失败：截图测速未找到可用后端：截图后端 adb_raw 画面无效：画面全黑")
好图 = np.full((720, 1280, 3), 90, np.uint8)


def test_程序自己开的游戏_头几秒全黑_等它载入(monkeypatch):
    成, 说, 出错, _ = _查图([黑, 黑, 黑, 好图], monkeypatch)
    assert 成 is True and not 出错 and [话 for 话 in 说 if "黑的" in 话] == ["画面还是黑的，等游戏载入"]


def test_一直黑着_或者是别的错_照旧停下来(monkeypatch):
    assert _查图([黑, 好图], monkeypatch, 等=0.0)[0] is False
    成, _, 出错, 剩 = _查图([RuntimeError("设备断开"), 好图], monkeypatch)
    assert 成 is False and "设备断开" in 出错[0] and 剩 == 1, "不是全黑的错不等"


def test_开场画面只等_不点也不学(monkeypatch):
    from 任务流程 import 没见过的画面 as 没

    开场 = cv2.imdecode(np.fromfile(str(Path(__file__).parent / "fixtures" / "rc408" / "开场.jpg"), np.uint8), cv2.IMREAD_COLOR)
    状态栏 = np.zeros((600, 800, 3), np.uint8)
    cv2.putText(状态栏, "01:17", (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    assert all(没.是开场(图) for 图 in (开场, 状态栏, np.zeros((600, 800, 3), np.uint8))) and not 没.是开场(cv2.resize(好图, (800, 600)))
    卡包 = Path(__file__).parent / "fixtures" / "rc407"
    assert not any(没.是开场(cv2.imdecode(np.fromfile(str(路), np.uint8), cv2.IMREAD_COLOR)) for 路 in 卡包.glob("*.jpg"))
    钟 = [0.0]
    monkeypatch.setattr(没.time, "monotonic", lambda: 钟[0])
    monkeypatch.setattr(没, "试着过去", lambda *_: pytest.fail("开场画面不该动手"))
    上 = NS(停止事件=None)
    for 秒 in range(0, 90, 3):
        钟[0] = 1000.0 + 秒
        assert 没.看一眼(上, "登录", 开场, "未知") is False
