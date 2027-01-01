"""rc407：卡牌活动开卡包（点三下）；没见过的画面自己试、记下来、下次照做。截图里的村庄名糊掉了。"""
import threading
from pathlib import Path
from types import SimpleNamespace as NS

import cv2
import numpy as np
import pytest

from 任务流程 import 没见过的画面 as 摸
from 任务流程.活动 import 卡牌活动
from 模块 import 摸索经验 as 经
from 模块.检测 import 卡牌桌
from 模块.检测.OCR识别器 import 安全OCR引擎
from 模块.检测.模板匹配器 import 模板匹配引擎
from 模块.检测.页面识别器 import 页面识别器

夹 = Path(__file__).parent / "fixtures" / "rc407"


def _图(名):
    return cv2.imdecode(np.fromfile(str(夹 / f"{名}.jpg"), np.uint8), cv2.IMREAD_COLOR)


@pytest.fixture(scope="module")
def 引擎():
    return 安全OCR引擎()


@pytest.fixture
def 隔开(monkeypatch, tmp_path):
    monkeypatch.setenv("COCAUTO_DATA_ROOT", str(tmp_path))
    return tmp_path


# ------------------------------------------------------------ 认画面
@pytest.mark.parametrize("名, 步, 几下", [
    ("卡包_三把剑", "点", 3), ("卡包_两把剑", "点", 2), ("卡包_一把剑", "点", 1), ("卡包_翻开", "翻开", None),
    ("卡包_刚进来", "", None), ("教程1_商人讲活动", "", None), ("教程2_打开礼包", "", None)])
def test_认开卡包的每一步(名, 步, 几下):
    assert (卡牌桌.哪一步(_图(名)), 卡牌桌.剩几把剑(_图(名))) == (步, 几下)


def test_页面识别器认得开卡包_不再当成战斗结算():
    识 = 页面识别器(模板匹配引擎())
    for 名 in ("卡包_三把剑", "卡包_一把剑", "卡包_翻开"):
        assert 识.识别(_图(名), 战斗中=False).页面 == "开卡包"


def test_旧截图里没有一张被当成卡包页():
    反 = [(路.name, 图) for 路 in 夹.parent.rglob("*") if 路.suffix in (".png", ".jpg") and 路.parent != 夹 and "活动宝箱" not in 路.name
         and (图 := cv2.imdecode(np.fromfile(str(路), np.uint8), cv2.IMREAD_COLOR)) is not None and 图.shape[0] >= 300 and 图.shape[1] >= 400]
    assert len(反) > 100 and [名 for 名, 图 in 反 if 卡牌桌.哪一步(图)] == []


def test_坏图不出错():
    for 坏 in (None, np.zeros((0, 0, 3), np.uint8), np.zeros((600, 800), np.uint8), "x"):
        assert 卡牌桌.哪一步(坏) == ""


# ------------------------------------------------------------ 假机器：按点的位置往下走
class _机:
    """画面们：[(画面, 点哪里会过去)]；点对了走到下一张，点错了停在原地。"""

    def __init__(self, 画面们, 引擎, 页面=None):
        self.画面们, self.第几, self.点们, self.说 = 画面们, 0, [], []
        识 = 页面识别器(模板匹配引擎())
        self.上 = NS(op=NS(获取屏幕图像cv=lambda *a, **k: self.画面们[self.第几][0].copy()), 获取OCR引擎=lambda: 引擎,
                    点击已确认安全按钮=self._点, 脚本延时=lambda *_: None, 停止事件=threading.Event(),
                    置脚本状态=lambda 话, *_: self.说.append(话),
                    _获取点击页面识别器=lambda: NS(识别=(页面 or (lambda 图, 战斗中=False: 识.识别(图, 战斗中=False))), _红色放弃按钮分数=识._红色放弃按钮分数))

    def _点(self, x, y, 延时=0):
        self.点们.append((x, y))
        该点 = self.画面们[self.第几][1]
        if 该点 is not None and abs(x - 该点[0]) <= 45 and abs(y - 该点[1]) <= 25:
            self.第几 += 1
        return True


def _主页():
    图 = np.zeros((600, 800, 3), np.uint8)
    图[:] = (60, 160, 90)
    return 图


def _认(图, 战斗中=False):
    """假的页面识别：纯色的当主页，别的认不出。"""
    return NS(页面="主世界主页" if 图.std() < 1 or abs(int(图[300, 400, 1]) - 160) < 3 and 图[10:590, 10:790].std() < 60 else "未知")


# ------------------------------------------------------------ 卡牌活动
def test_教程送的卡包_从打开礼包一路点到收下卡(引擎):
    机 = _机([(_图("教程2_打开礼包"), (293, 380)), (_图("卡包_三把剑"), 卡牌桌.卡包点), (_图("卡包_两把剑"), 卡牌桌.卡包点),
             (_图("卡包_一把剑"), 卡牌桌.卡包点), (_图("卡包_翻开"), (417, 524)), (_主页(), None)], 引擎)
    assert 卡牌活动.一路点开(机.上) == 5 and 机.第几 == 5
    assert any("免费" in 话 for 话 in 机.说) and any("开出 1 张卡" in 话 for 话 in 机.说)


def test_继续刚冒出来点了没反应_再点一次_还是只算一张(引擎):
    机 = _机([(_图("卡包_一把剑"), 卡牌桌.卡包点), (_图("卡包_翻开"), None), (_主页(), None)], 引擎)
    原点 = 机._点

    def 第二下才有用(x, y, 延时=0):
        原点(x, y)
        if 机.第几 == 1 and 机.点们.count((417, 524)) == 2:
            机.第几 = 2
        return True

    机.上.点击已确认安全按钮 = 第二下才有用
    assert 卡牌活动.一路点开(机.上) == 3 and any("开出 1 张卡" in 话 for 话 in 机.说)


def test_领取奖励按钮认得出来_在结算页(引擎):
    识 = 页面识别器(模板匹配引擎())
    图 = _图("结算_领取奖励带卡包")
    assert 识.识别(图, 战斗中=False).页面 == "战斗结算"
    x, y = 识.定位结算回营按钮(图)
    assert 340 <= x <= 470 and 490 <= y <= 545


def test_不是卡牌活动的画面_一下都不点(引擎):
    机 = _机([(_主页(), None)], 引擎)
    assert 卡牌活动.一路点开(机.上) == 0 and 机.点们 == []


@pytest.mark.parametrize("多的字", ["MYR 18.90", "¥18", "50 宝石"])
def test_礼包旁边有价钱_就不是教程送的那颗(多的字):
    字们 = [("收下这份新手礼包，助您快速起步", (297, 297)), ("打开礼包！", (293, 380))]
    图 = _图("教程2_打开礼包")
    assert 卡牌活动.教程开包钮(图, 字们) == (293, 380)
    assert 卡牌活动.教程开包钮(图, [*字们, (多的字, (293, 340))]) is None
    assert 卡牌活动.教程开包钮(np.full_like(图, 90), 字们) is None, "按钮不是绿的也不点"


def test_翻出来的那页按钮不是继续_不点(引擎, monkeypatch):
    机 = _机([(_图("卡包_翻开"), (417, 524))], 引擎)
    monkeypatch.setattr(卡牌活动.面板工具, "读文字", lambda *_: [("回营", (417, 524))])
    assert 卡牌活动.一路点开(机.上) == 0


def test_看一眼_认出开卡包马上动手_不用等(引擎, 隔开):
    机 = _机([(_图("卡包_一把剑"), 卡牌桌.卡包点), (_图("卡包_翻开"), (417, 524)), (_主页(), None)], 引擎)
    assert 摸.看一眼(机.上, "打完仗", 机.画面们[0][0], "开卡包") and 机.第几 == 2


# ------------------------------------------------------------ 没见过的画面：试 → 记 → 下次照做
def _活动页(种子, 亮=120):
    """编一张没有红叉、没有字的整屏活动页。"""
    随 = np.random.default_rng(种子)
    块 = np.repeat(随.integers(40, 亮 + 90, (9, 12, 1), dtype=np.uint8), 3, axis=2)      # 灰的：带颜色会像按钮
    return cv2.resize(块, (800, 600), interpolation=cv2.INTER_NEAREST)


@pytest.fixture
def 钟(monkeypatch):
    表 = [1000.0]
    monkeypatch.setattr(摸.time, "monotonic", lambda: 表.__setitem__(0, 表[0] + 0.05) or 表[0])
    return 表


def _停着看(机, 钟, 场合="打完仗", 最多=40):
    """像流程那样每半秒看一次；返回看了多久才动手。"""
    起 = 钟[0]
    for _ in range(最多):
        图 = 机.画面们[机.第几][0]
        if 摸.看一眼(机.上, 场合, 图, _认(图).页面):
            return 钟[0] - 起
        钟[0] += 0.5
    return None


def test_新活动要点三下_自己试出来_第二次直接照做(引擎, 隔开, 钟):
    def 新机():
        return _机([(_活动页(1), 摸.点中间), (_活动页(2), 摸.点中间), (_活动页(3), 摸.点中间), (_主页(), None)], 引擎, 页面=_认)

    机 = 新机()
    头一回 = _停着看(机, 钟)
    assert 机.第几 == 3 and 机.点们 == [摸.点中间] * 3 and 头一回 >= 摸.第一次等几秒
    assert any("没见过的画面" in 话 for 话 in 机.说) and any("记住了" in 话 for 话 in 机.说)
    assert len(list((隔开 / "数据集" / "没见过的画面" / "图").glob("*.jpg"))) == 1
    钟[0] += 600
    机 = 新机()
    第二回 = _停着看(机, 钟)
    assert 机.第几 == 3 and 第二回 < 头一回 - 2 and any("照上次的办法" in 话 for 话 in 机.说)
    assert 经.摘要() == (3, 0)


def test_点中间没用_自己换一招_学会以后先用有用的(引擎, 隔开, 钟):
    机 = _机([(_活动页(7), 摸.点下面), (_主页(), None)], 引擎, 页面=_认)
    _停着看(机, 钟)
    assert 机.点们 == [摸.点中间, 摸.点下面] and 机.第几 == 1
    钟[0] += 600
    机 = _机([(_活动页(7), 摸.点下面), (_主页(), None)], 引擎, 页面=_认)
    _停着看(机, 钟)
    assert 机.点们 == [摸.点下面]


def test_怎么点都不动_记成没成_歇一阵_不会一直点(引擎, 隔开, 钟):
    机 = _机([(_活动页(9), None)], 引擎, 页面=_认)
    assert _停着看(机, 钟, 最多=60) is None
    assert 机.点们 == [摸.点中间, 摸.点下面] and any("歇 1 分钟" in 话 for 话 in 机.说)
    assert 经.摘要() == (0, 1)
    钟[0] += 61
    _停着看(机, 钟, 最多=20)
    assert len(机.点们) == 4 and any("歇 3 分钟" in 话 for 话 in 机.说)


def test_有写继续的就点它(引擎, 隔开):
    图 = _活动页(4)
    assert [招 for 招, _ in 摸.能用的招(图, [("点击继续", (400, 530))])][0] == "按钮:点击继续"


@pytest.mark.parametrize("字", ["登录Supercell ID", "更新游戏", "我同意服务条款", "正在载入", "与服务器断开连接", "放弃"])
def test_登录付款更新载入_一下都不点(字):
    assert 摸.能用的招(_活动页(5), [(字, (400, 300))]) == []


@pytest.mark.parametrize("字", ["宝石 x50", "商店", "特惠礼包", "升级", "兑换", "MYR 18.90", "一键购买 ¥18", "黄金令牌"])
def test_有宝石商店的字_只准关_不准点中间(字):
    assert all(招 in ("红叉", "取消") for 招, _ in 摸.能用的招(_活动页(5), [(字, (400, 300))]))


def test_认得的画面不归这里管_也不算停了多久(引擎, 隔开, 钟):
    机 = _机([(_活动页(1), 摸.点中间), (_主页(), None)], 引擎, 页面=_认)
    for _ in range(30):
        assert not 摸.看一眼(机.上, "登录", _主页(), "主世界主页")
        钟[0] += 0.5
    assert not 摸.看一眼(机.上, "登录", 机.画面们[0][0], "未知") and 机.点们 == []


@pytest.mark.parametrize("名", ["_宝石保护已触发", "_内存保护已触发", "_不是游戏画面", "_正在开启奖励宝箱"])
def test_保护开着或不是游戏_不动手(引擎, 隔开, 钟, 名):
    机 = _机([(_活动页(1), 摸.点中间), (_主页(), None)], 引擎, 页面=_认)
    setattr(机.上, 名, True)
    assert _停着看(机, 钟) is None and 机.点们 == []


def test_停着换号小窗_关掉它(引擎, 隔开, 钟, monkeypatch):
    from 任务流程.日常 import 切换账号

    关 = []
    monkeypatch.setattr(切换账号, "_关名单", lambda _: 关.append(1) or True)
    图 = _图("换号_小窗_1080p_240")
    机 = _机([(图, None)], 引擎, 页面=_认)
    assert _停着看(机, 钟, "待命") is not None and 关 == [1] and 机.点们 == []


# ------------------------------------------------------------ 账本
def test_账本坏了当没学过_不出错(隔开):
    路 = 隔开 / "数据集" / "没见过的画面" / "经验.json"
    路.parent.mkdir(parents=True)
    for 坏 in ("", "{", "[]", '{"画面": 3, "场合": []}', '{"画面": [{"纹": "x", "招": {}}, 5], "场合": {"登录": 1}}'):
        路.write_text(坏, encoding="utf-8")
        账 = 经.读()
        assert 账["画面"] == [] and 账["场合"] == {}
        纹 = 经.指纹(_活动页(1))
        assert 经.先后(账, "登录", 纹, ["点下面", "点中间", "红叉"]) == ["红叉", "点中间", "点下面"]


def test_同一页光效在动算同一张_别的页不算():
    甲, 乙 = _活动页(1), _活动页(2)
    动 = np.clip(甲.astype(int) + np.random.default_rng(0).integers(-18, 18, 甲.shape), 0, 255).astype(np.uint8)
    assert 经.多像(经.指纹(甲), 经.指纹(动)) > 0.97 and 经.多像(经.指纹(甲), 经.指纹(乙)) < 0.6
    账 = 经.记一趟(经.空账(), "登录", [经.一步(经.指纹(甲), "点中间", (400, 300), True)], True, 5.0)
    assert 经.会了(账, "登录", 经.指纹(动)) and not 经.会了(账, "登录", 经.指纹(乙))


def test_记账不改原来那份_最多记两百张():
    原 = 经.空账()
    账 = 原
    for i in range(经.最多记几张 + 15):
        账 = 经.记一趟(账, "登录", [经.一步(经.指纹(_活动页(i)), "点中间", (400, 300), True)], True, float(i))
    assert 原 == 经.空账() and len(账["画面"]) == 经.最多记几张


# ------------------------------------------------------------ 屏幕没转过来
def _躺着的(机, 前台="com.supercell.clashofclans", 实体=False):
    做 = []
    机.上._原图尺寸 = lambda: (720, 1280)
    机.上.设置 = NS(部落冲突包名="com.supercell.clashofclans")
    机.上.设备 = NS(允许实体设备=实体, 获取当前前台包名=lambda: 前台, 执行=lambda 令, timeout=0: 做.append(令[1]))
    return 做


def test_游戏躺着画_把屏幕转正_不乱点(引擎, 隔开, 钟):
    机 = _机([(_活动页(1), 摸.点中间)], 引擎, 页面=_认)
    机.上._不是游戏画面 = True
    做 = _躺着的(机)
    for _ in range(200):
        摸.看一眼(机.上, "登录", 机.画面们[0][0], "未知")
        钟[0] += 0.5
    assert len(做) == 3 and all("user-rotation" in 令 for 令 in 做) and 机.点们 == []


@pytest.mark.parametrize("项", [{"前台": "com.android.vending"}, {"实体": True}])
def test_别的程序在前面_或是真手机_不去转(引擎, 隔开, 钟, 项):
    机 = _机([(_活动页(1), 摸.点中间)], 引擎, 页面=_认)
    机.上._不是游戏画面 = True
    做 = _躺着的(机, **项)
    for _ in range(40):
        摸.看一眼(机.上, "登录", 机.画面们[0][0], "未知")
        钟[0] += 0.5
    assert 做 == []


def test_问学到了什么_说得出学会几种画面(隔开):
    from 应用 import AI管家

    assert not any("没见过的画面" in 行 for 行 in AI管家.学到的几行({}, 1.0))
    账 = 经.记一趟(经.空账(), "登录", [经.一步(经.指纹(_活动页(1)), "点中间", (400, 300), True)], True)
    经.存(经.记一趟(账, "登录", [经.一步(经.指纹(_活动页(2)), "点中间", (400, 300), False)], False))
    行, = [行 for 行 in AI管家.学到的几行({}, 1.0) if "没见过的画面" in 行]
    assert "学会了 1 种" in 行 and "还有 1 种没过去" in 行


def test_过了一张又来一张没见过的_前面那张算学会_不用歇(引擎, 隔开, 钟):
    """副号实机：存钱罐敲开以后跳出别的页面，以前整趟记成没成，下次不敢再敲。"""
    机 = _机([(_活动页(1), 摸.点中间), (_活动页(2), None), (_主页(), None)], 引擎, 页面=_认)
    assert _停着看(机, 钟) is not None and 机.第几 == 1
    账 = 经.读()
    assert 经.会了(账, "打完仗", 经.指纹(_活动页(1))) and not 经.会了(账, "打完仗", 经.指纹(_活动页(2)))
    assert any("后面还有别的" in 话 for 话 in 机.说)


def test_盲点的地方是绿色按钮_不点():
    图 = _活动页(5)
    图[500:540, 330:470] = (60, 200, 110)
    assert [招 for 招, _ in 摸.能用的招(图, [])] == ["点中间"]
    图[280:320, 330:470] = (200, 60, 170)
    assert 摸.能用的招(图, []) == []
