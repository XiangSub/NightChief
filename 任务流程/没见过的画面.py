"""停在没见过的画面上：自己一样样试着过去，记下哪一下管用，下次碰到直接照做。

用户 2027-01-01：「新活动来了脚本不会做，死机了。我不是之前有交代要放尝试加记录学习的吗」。以前只会找红叉和
「取消」，整屏的、没有红叉的（开卡包、新活动介绍、送东西的动画）一样都不会，只能干等到超时停机。

- 认得的画面不归这里管；认不出、又停够了 ``第一次等几秒`` 才动手，以前靠自己过去过的只等 ``学会了等几秒``；
- 先后照 ``模块/摸索经验.py`` 的账：能关就关 → 有写「继续」就点它 → 点中间 → 点下面；点了没反应就换一招；
- 走到认得的画面算过去了，每一步记成；都试完还在原地，记没成、留图、歇一阵再试；
- 画面上有登录、付款、更新、条款的字，一下都不点；有宝石、商店、价钱的字，只准点红叉和「取消」。
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

import cv2
import numpy as np

from 任务流程.日常 import 面板工具
from 任务流程.活动 import 卡牌活动
from 工具包.商店安全词 import 免费按钮有价格风险, 匹配商店付费危险词
from 工具包.异常记录 import 记录当前异常
from 模块 import 找关窗钮, 摸索经验
from 模块.检测 import 切换ID页

第一次等几秒 = 4.0
躺着几秒才转 = 8.0
学会了等几秒 = 1.0
隔多久算新的一次 = 45.0                # 电脑慢的时候，登录流程看一次画面要十秒（2027-01-01 副号，存钱罐那一页）
一趟最多几下 = 14
一趟最长秒 = 60.0
歇多久 = (60.0, 180.0, 600.0, 1800.0)
十分钟最多几趟 = 8                     # 几张没见过的画面来回跳时，别一直点下去
最多留几张图 = 120
点了有反应 = 0.012                     # 160×120 灰度里变了的像素占比：实机点了 ≥0.019，自己在动 ≤0.005
点中间, 点下面 = (400, 300), (400, 520)

_别碰 = re.compile(
    r"登录|登入|登錄|supercell ?id|绑定|綁定|密码|密碼|验证码|驗證碼|邮箱|郵箱|删除|刪除|注销|同意|条款|條款|隐私|隱私|年龄|年齡|"
    r"更新|安装|安裝|google|谷歌|没有响应|沒有回應|维护|維護|正在载|正在載|连接中|連接中|断开|中断|重新载入|重试|付款|支付|"
    r"退出部落|离开部落|離開部落|踢出|放弃|放棄|投降", re.I)
_只准关 = re.compile(r"宝石|寶石|商店|购买|購買|充值|儲值|特惠|礼包|禮包|通行证|通行證|黄金令牌|黃金令牌|立即完成|兑换|兌換|奖章|獎章|升级|升級|出售", re.I)
_可以点的字 = frozenset({
    "继续", "点击继续", "轻触继续", "点按继续", "点击任意处继续", "点击任意位置继续", "打开", "点击打开", "翻开", "揭晓", "知道了", "我知道了", "明白了",
    "好的", "太好了", "收下", "关闭", "下一步", "完成", "跳过动画",
    "continue", "taptocontinue", "taptoopen", "open", "gotit", "close", "next", "ok", "okay", "awesome"})


@dataclass
class _记着:
    """挂在上下文上：这张认不出的画面从什么时候开始停着的、歇到几时。"""
    从: float = 0.0
    上次看: float = 0.0
    歇到: float = 0.0
    连着没成: int = 0
    转正过: int = 0
    试过的时刻: tuple = ()
    说过: set = field(default_factory=set)


def _记着的(上下文) -> _记着:
    记 = getattr(上下文, "_没见过的画面", None)
    if not isinstance(记, _记着):
        记 = 上下文._没见过的画面 = _记着()
    return 记


def _不能动手(上下文) -> bool:
    停止 = getattr(getattr(上下文, "停止事件", None), "is_set", lambda: False)
    return bool(停止()) or any(getattr(上下文, 名, False) is True for 名 in (
        "_正在开启奖励宝箱", "_宝石保护已触发", "_内存保护已触发", "_不是游戏画面"))


def _认页(上下文, 图) -> tuple[str, object]:
    识别器 = 上下文._获取点击页面识别器()
    return str(getattr(识别器.识别(图, 战斗中=False), "页面", "") or "未知"), 识别器


# ---------------------------------------------------------------- 有哪几招
def 是颗按钮(图: np.ndarray, 点: tuple[int, int]) -> bool:
    """要盲点的地方正好是绿色、紫色的大按钮：上面写什么没认出来，可能要花钱，不盲点。

    2027-01-01 副号：存钱罐后面跳出黄金令牌的付费页，「点下面」正好落在付费按钮上；那次靠认字拦住了，再加这一道。
    """
    x, y = 点
    色 = cv2.cvtColor(图[y - 14:y + 14, x - 40:x + 40], cv2.COLOR_BGR2HSV)
    绿 = (色[..., 0] >= 30) & (色[..., 0] <= 75)
    紫 = (色[..., 0] >= 130) & (色[..., 0] <= 155)
    return float(((绿 | 紫) & (色[..., 1] > 90) & (色[..., 2] > 120)).mean()) >= 0.35


def 能用的招(图: np.ndarray, 字们) -> list[tuple[str, tuple[int, int]]]:
    """这张画面上能试的：[(招, 点哪里)]；不该碰的画面返回空。"""
    全文 = " ".join(str(文) for 文, _ in 字们)
    if _别碰.search(全文):
        return []
    招们 = []
    叉, 消 = 找关窗钮.找红叉(图), 找关窗钮.找取消(图, 字们)
    if 叉:
        招们.append(("红叉", 叉))
    if 消:
        招们.append(("取消", 消))
    if _只准关.search(全文) or any(免费按钮有价格风险(文) or 匹配商店付费危险词(文) for 文, _ in 字们):
        return 招们
    for 文, 点 in 字们:
        净 = re.sub(r"[\s！!。.,，…~]", "", str(文)).lower()
        if 净 in _可以点的字 and 12 <= 点[1] <= 585:
            招们.append((f"按钮:{净}", (int(点[0]), int(点[1]))))
    return [*招们, *((招, 点) for 招, 点 in (("点中间", 点中间), ("点下面", 点下面)) if not 是颗按钮(图, 点))]


def 是开场(图: np.ndarray) -> bool:
    """全黑，或者黑底正中一块 SUPERCELL 白字：游戏在载入，点了也没用，只能等。

    2027-01-02：电脑忙的时候这张停了四十多秒，被当成没见过的画面点了一下，还把「点中间」当经验记住了。
    最上面那条不看：游戏还没画出来时，安卓的时间和图标还在。
    """
    灰 = cv2.cvtColor(图, cv2.COLOR_BGR2GRAY)[int(图.shape[0] * 0.06):]
    高, 宽 = 灰.shape
    亮 = 灰 >= 150
    中间 = 亮[int(高 * 0.3):int(高 * 0.7), int(宽 * 0.36):int(宽 * 0.64)]
    return float((灰 < 40).mean()) >= 0.88 and int(中间.sum()) >= 0.99 * int(亮.sum())


def _有反应(前: np.ndarray, 后: np.ndarray) -> bool:
    缩 = lambda 图: cv2.cvtColor(cv2.resize(图, (160, 120), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.int16)  # noqa: E731
    return float((np.abs(缩(前) - 缩(后)) > 28).mean()) >= 点了有反应


def _等它动(上下文, 图, 最多秒: float = 2.6):
    """点完等画面变；返回 (新图, 页面, 有没有反应)。"""
    截止, 新图 = time.monotonic() + 最多秒, 图
    while True:
        上下文.脚本延时(350)
        新图 = 面板工具.截图(上下文)
        页面, _ = _认页(上下文, 新图)
        if 页面 != "未知":
            return 新图, 页面, True
        if _有反应(图, 新图):
            return 新图, 页面, True
        if time.monotonic() >= 截止:
            return 新图, 页面, False


# ---------------------------------------------------------------- 走一趟
def _走一趟(上下文, 场合: str, 账: dict, 图) -> tuple[list[摸索经验.一步], str]:
    """一招一招试，直到画面认得出来或没招了。返回 (走过的步, 最后的页面)。"""
    步们, 页面, 没用的, 截止 = [], "未知", set(), time.monotonic() + 一趟最长秒
    while len(步们) < 一趟最多几下 and time.monotonic() < 截止 and not _不能动手(上下文):
        纹 = 摸索经验.指纹(图)
        点们 = {招: 点 for 招, 点 in 能用的招(图, 面板工具.读文字(上下文, 图, 面板工具.全屏)) if 招 not in 没用的}
        if not 点们:
            break
        招 = 摸索经验.先后(账, 场合, 纹, list(点们))[0]
        if 上下文.点击已确认安全按钮(*点们[招], 延时=250) is False:
            break
        新图, 页面, 动了 = _等它动(上下文, 图)
        步们.append(摸索经验.一步(纹, 招, 点们[招], 动了))
        if 页面 != "未知":
            break
        没用的 = set() if 动了 else 没用的 | {招}         # 点了没反应的，这张画面上先别再点
        图 = 新图
    return 步们, 页面


def _留图(图, 名: str) -> None:
    try:
        目 = 摸索经验.目录() / "图"
        目.mkdir(parents=True, exist_ok=True)
        if sum(1 for _ in 目.glob("*.jpg")) < 最多留几张图:
            成, 数据 = cv2.imencode(".jpg", 图, [cv2.IMWRITE_JPEG_QUALITY, 85])
            if 成:
                (目 / f"{time.strftime('%Y%m%d_%H%M%S')}_{名}.jpg").write_bytes(数据.tobytes())
    except OSError:
        记录当前异常()


def 试着过去(上下文, 场合: str, 图) -> bool:
    """走一趟并记账。返回 True＝画面往前走了（外层重新计时、重新看）。"""
    记, 账 = _记着的(上下文), 摸索经验.读()
    记.试过的时刻 = (*(刻 for 刻 in 记.试过的时刻 if time.monotonic() - 刻 < 600), time.monotonic())
    会 = 摸索经验.会了(账, 场合, 摸索经验.指纹(图))
    上下文.置脚本状态(f"{场合}：{'这个画面以前自己过去过，照上次的办法点' if 会 else '碰到没见过的画面，自己试着过去'}")
    上下文._正在摸索 = True
    try:
        步们, 页面 = _走一趟(上下文, 场合, 账, 图)
    finally:
        上下文._正在摸索 = False
    if not 步们:
        记.歇到 = time.monotonic() + 歇多久[0]
        if "不碰" not in 记.说过:
            记.说过 = 记.说过 | {"不碰"}
            上下文.置脚本状态(f"{场合}：画面上有登录、付款、更新这类字，不乱点，等原来的流程处理")
        return False
    过去了, 最后 = 页面 != "未知", 摸索经验.指纹(面板工具.截图(上下文))
    摸索经验.存(摸索经验.记一趟(账, 场合, 步们, 过去了, 最后=最后))
    办法 = "、".join(dict.fromkeys(步.招.replace("按钮:", "点「") + ("」" if 步.招.startswith("按钮:") else "") for 步 in 步们))
    if not 会:
        _留图(图, 场合 + ("_过去了" if 过去了 else "_没过去"))
    if 过去了:
        记.连着没成, 记.歇到 = 0, 0.0
        上下文.置脚本状态(f"{场合}：点了 {len(步们)} 下过去了（{办法}），到了「{页面}」；记住了，下次直接这样点")
        return True
    if any(步.动了 for 步 in 步们) and 摸索经验.离开了(步们[0], 最后) and len(记.试过的时刻) < 十分钟最多几趟:
        记.从 = 0.0                                          # 已经是另一张画面了，重新数，不用歇
        上下文.置脚本状态(f"{场合}：点了 {len(步们)} 下（{办法}），过了这张，后面还有别的，接着看")
        return True
    记.歇到 = time.monotonic() + 歇多久[min(记.连着没成, len(歇多久) - 1)]
    记.连着没成 += 1
    上下文.置脚本状态(f"{场合}：试了 {len(步们)} 下（{办法}）还没过去，截图留下来了，歇 {歇多久[min(记.连着没成 - 1, len(歇多久) - 1)] / 60:.0f} 分钟再试别的")
    return any(步.动了 for 步 in 步们)


def _躺着就转正(上下文, 记: _记着, 场合: str, 现在: float) -> bool:
    """安卓没跟着游戏转成横屏：截图是竖的、游戏躺着画，什么都认不出。锁一下方向再放开，它就转过来。

    2027-01-01：模拟器开机太慢时，系统界面没处理转向，游戏要横屏、屏幕还是 720×1280，挂机只会干等。只对模拟器做，最多三次。
    """
    尺寸 = getattr(上下文, "_原图尺寸", lambda: None)()
    if not (isinstance(尺寸, tuple) and len(尺寸) == 2 and 尺寸[1] > 尺寸[0]) or 现在 - 记.从 < 躺着几秒才转 or 记.转正过 >= 3:
        return False
    设备 = getattr(上下文, "设备", None) or getattr(getattr(上下文, "op", None), "设备", None)
    包名 = str(getattr(getattr(上下文, "设置", None), "部落冲突包名", "") or "")
    if 设备 is None or getattr(设备, "允许实体设备", False) is True or not 包名 or 设备.获取当前前台包名() != 包名:
        return False
    记.转正过 += 1
    上下文.置脚本状态(f"{场合}：游戏躺着（模拟器没转成横屏），把屏幕转过来")
    设备.执行(["shell", "wm user-rotation lock 1; sleep 1; wm user-rotation lock 0"], timeout=15)
    上下文.脚本延时(1500)
    return True


def 看一眼(上下文, 场合: str, 图, 页面: str) -> bool:
    """各个流程每轮看画面时叫一次。返回 True＝动过手，外层重新计时、重新看画面。"""
    记, 现在 = _记着的(上下文), time.monotonic()
    if 页面 not in ("未知", "开卡包"):
        记.从 = 0.0
        return False
    if not 记.从 or 现在 - 记.上次看 > 隔多久算新的一次:
        记.从 = 现在
    记.上次看 = 现在
    try:
        if _躺着就转正(上下文, 记, 场合, 现在):
            return True
    except Exception:
        记录当前异常()
    if 图 is None or _不能动手(上下文) or getattr(上下文, "_正在摸索", False) is True:
        return False
    if 是开场(图):
        记.从 = 0.0
        return False
    try:
        if 页面 == "开卡包" or 现在 - 记.从 >= 学会了等几秒 and _是卡牌教程(上下文, 图):
            return 卡牌活动.一路点开(上下文) > 0
        if 现在 - 记.从 < 学会了等几秒 or 现在 < 记.歇到:
            return False
        if 切换ID页.找面板(图) is not None:
            from 任务流程.日常 import 切换账号

            上下文.置脚本状态(f"{场合}：停在 Supercell ID 的「切换ID」页，关掉它")
            return 切换账号._关名单(上下文)
        if 现在 - 记.从 < 第一次等几秒 and not 摸索经验.会了(摸索经验.读(), 场合, 摸索经验.指纹(图)):
            return False
        # 还在打就别动手。只看左下红色「放弃」：存钱罐那一页顶上的盾牌会被当成倒计时（2027-01-01 副号，0.96）
        if 上下文._获取点击页面识别器()._红色放弃按钮分数(图) >= 0.90:
            return False
        return 试着过去(上下文, 场合, 图)
    except Exception:
        记录当前异常()
        记.歇到 = 现在 + 歇多久[0]
        return False


看没见过的画面 = 看一眼                # 登录流程在下层，从任务端口取


def _是卡牌教程(上下文, 图) -> bool:
    记 = _记着的(上下文)
    if time.monotonic() - getattr(记, "上次看教程", 0.0) < 2.0:
        return False
    记.上次看教程 = time.monotonic()
    return 卡牌活动.教程开包钮(图, 面板工具.读文字(上下文, 图, 卡牌活动.对话框区域)) is not None
