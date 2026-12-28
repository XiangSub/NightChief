"""在同一份 800×600 菜单帧中单独重读名称列。绝不使用上一页坐标。"""

from functools import lru_cache
import re
import time
from 模块.外观记忆 import 图标
import cv2
import numpy as np

from 工具包.异常记录 import 记录当前异常
from 模块.名称识别 import 名录, 标准名, 统计

名字最右x = 716          # 建造菜单里名字那一栏的右边（800×600）
名字比价钱高 = 12        # 价钱写在名字下面那一行
最多补几行 = 3           # 一屏最多补读这么多，免得拖慢


def 行中心(框):
    if len(框) == 2 and isinstance(框[0], (int, float)):
        return int(框[0]), int(框[1])
    return tuple(int(sum(维) / len(维)) for 维 in zip(*框))


@lru_cache(maxsize=1)
def _弓箭手参照():
    """只用已有彩色卡，抠除左下角等级，不把低分文字当作别名。"""
    from 工具包.识别参数 import 资源候选目录

    for 根 in 资源候选目录():
        文件 = 根 / "img" / "军队卡片" / "弓箭手_彩.png"
        if 文件.is_file():
            try:
                原图 = cv2.imdecode(np.fromfile(文件, np.uint8), cv2.IMREAD_COLOR)
                if 原图 is not None:
                    return cv2.resize(原图, (21, 19), interpolation=cv2.INTER_AREA)[
                        1:, 7:
                    ]
            except (OSError, cv2.error):
                记录当前异常()
    return None


def _弓箭手同排分(图, y):
    模板 = _弓箭手参照()
    # 常量模板的归一化相关系数可能恒为 1，必须先拒绝。
    if 模板 is None or max(cv2.meanStdDev(模板)[1].flat) < 12:
        return 0.0
    # 名称左边 37 像素，纵向不越过相邻卡片。
    块 = 图[y - 16 : y + 18, :37]
    原分 = cv2.minMaxLoc(cv2.matchTemplate(块, 模板, cv2.TM_CCOEFF_NORMED))[1]
    if not 0.87 <= 原分 < 0.90:
        return 原分
    # 仅对接近阈值的压缩图，轻微平滑两侧的 JPEG 噪点后复核。仍需达到 0.90。
    平滑块 = cv2.GaussianBlur(块, (3, 3), 0.6)
    平滑模板 = cv2.GaussianBlur(模板, (3, 3), 0.6)
    return cv2.minMaxLoc(cv2.matchTemplate(平滑块, 平滑模板, cv2.TM_CCOEFF_NORMED))[1]


def _漏了名字的行(图, 行) -> list[int]:
    """有价钱、名字那一格却什么都没读到的行，名字应该在的 y。"""
    名们, 价们 = [], []
    for 项 in 行:
        try:
            x, y = 行中心(项[0])
            文 = str(项[1] or "")
        except (ValueError, TypeError, IndexError):
            continue
        if 620 <= x <= 名字最右x and 文.strip():
            名们.append(y)
        elif x > 名字最右x and re.fullmatch(r"\d[\d ,.]{2,}", 文.strip()):
            价们.append(y - 名字比价钱高)
    return [名y for 名y in 价们
            if 12 <= 名y <= 图.shape[0] - 12 and not any(abs(名y - y) <= 名字比价钱高 for y in 名们)]


def 补漏掉的名字(任务, 图, 行, 预期, 引擎) -> list:
    """rc403：12/27～12/28 新号「军队升级」页只有一行「巨人 2小时 40 000」，两个小字整个没读出来，
    查了 28 次都说没有可研究的，实验室白空十几个小时。拿高清原图把名字那一格放大再读
    （800×600 的图把字压扁了：「巨人」读成「目人」；高清的读对，0.99 分）。"""
    高清 = getattr(任务, "_最近建造菜单高清ROI", None)
    if not isinstance(高清, np.ndarray) or 高清.ndim != 3:
        return []
    高, 宽 = 图.shape[:2]
    缩x, 缩y = 高清.shape[1] / 宽, 高清.shape[0] / 高
    读 = getattr(引擎, "读高清", None) or 引擎
    补 = []
    for 名y in _漏了名字的行(图, 行)[:最多补几行]:
        统计(任务.上下文, "菜单", "补读漏掉的名字")
        格 = 高清[int((名y - 10) * 缩y) : int((名y + 10) * 缩y), int(35 * 缩x) : int(142 * 缩x)]
        try:
            返回 = 读(cv2.resize(格, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC))
            字 = 返回[0] if isinstance(返回, tuple) else 返回
            if not 字 or len(字) != 1:
                continue
            名, 分 = 标准名(字[0][-2]), float(字[0][-1])
            if 分 >= 0.90 and 任务._允许重读(字[0][-2]) and 名 in 预期 and 名 in 名录():
                补.append([[[620, 名y - 8], [660, 名y - 8], [660, 名y + 8], [620, 名y + 8]], 名, 分])
        except Exception:
            记录当前异常()
    return 补


def 局部重读(任务, 行, 计划):
    图 = getattr(任务, "_最近建造菜单帧ROI", None)
    引擎 = getattr(任务, "ocr引擎", None)
    if (
        not isinstance(图, np.ndarray)
        or 图.shape != (540, 215, 3)
        or not callable(引擎)
    ):
        return 行
    预期 = {标准名(x) for x in 计划}
    行 = list(行) + 补漏掉的名字(任务, 图, 行, 预期, 引擎)
    结果 = list(行)
    候选 = []
    for i, 项 in enumerate(行):
        try:
            框, 文 = 项[:2]
            x, y = 行中心(框)
            if not (
                620 <= x <= 716
                and 65 <= y <= 510
                and isinstance(文, str)
                and re.search(r"[一-鿿a-zA-Z]", 文)
            ):
                continue
            名 = 标准名(文)
            if not 任务._允许重读(文):
                continue
            可信 = len(项) < 3 or float(项[2]) >= 0.8
            if (
                名 == "写箭手"
                and "弓箭手" in 预期
                and len(项) >= 3
                and 0.55 <= float(项[2]) <= 1
            ):
                分数 = _弓箭手同排分(图, y)
                if 分数 >= 0.9:
                    结果[i] = (框, "弓箭手", 分数)
                    统计(任务.上下文, "菜单", "同排图文核对", "弓箭手")
                    continue
            if 可信 and 名 in 名录():
                continue
            if not 可信:
                结果[i] = (框, "", 0)
            库 = getattr(任务, "_外观库", None)
            if 库 is not None and 库.提示(图标(图, y), time.time()) in 预期:
                统计(任务.上下文, "菜单", "图标提示")
                候选.insert(0, (i, y, 名))
            elif 名 in 预期 or any(
                len(名) == len(t) and sum(a != b for a, b in zip(名, t)) == 1
                for t in 预期
            ):
                候选.append((i, y, 名))
        except (ValueError, TypeError, IndexError):
            continue
    # 当低分误字不是常见的「写箭手」时，必须再读到该字形并通过同排头像。
    for i, y, 旧 in 候选[:2]:
        # 名称在图标右边，价格位于下一行。禁止把多段识别结果拼成新目标。
        统计(任务.上下文, "菜单", "局部重读")
        裁剪 = 图[y - 10 : y + 10, 35:142]
        try:
            for 文本, 分 in _读名称列(裁剪, 引擎):
                新 = 标准名(文本)
                if (
                    新 == "写箭手"
                    and "弓箭手" in 预期
                    and 旧 not in 名录()
                    and 0.65 <= float(分) <= 1
                ):
                    图分 = _弓箭手同排分(图, y)
                    if 图分 >= 0.9:
                        结果[i] = (行[i][0], "弓箭手", 图分)
                        统计(任务.上下文, "菜单", "同排图文核对", "弓箭手")
                        break
                if not 0.90 <= float(分) <= 1 or not 任务._允许重读(文本):
                    continue
                if 新 in 名录() and 新 not in 预期:
                    break
                if 新 in 预期 and 新 in 名录() and (旧 not in 名录() or 新 == 旧):
                    统计(任务.上下文, "菜单", "重读命中", 新)
                    结果[i] = (行[i][0], 新, 分)
                    break
        except Exception:
            记录当前异常()
    return 结果


def _读名称列(图, 引擎):
    放大 = cv2.resize(图, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    返回 = 引擎(放大)
    字 = 返回[0] if isinstance(返回, tuple) else 返回
    if 字 and len(字) == 1:
        yield 字[0][-2], 字[0][-1]
    elif 字:
        return
    # 只在整列右侧为空时去掉尾部空白，不用期望名称长度截断长词。
    灰 = cv2.cvtColor(图, cv2.COLOR_BGR2GRAY)
    字列 = np.flatnonzero(np.ptp(灰, axis=0) > 60)
    if not 字列.size or 字列[-1] >= 图.shape[1] - 2:
        return
    宽 = max(43, int(字列[-1]) + 5)
    返回 = 引擎(np.ascontiguousarray(放大[:, : 宽 * 3]), use_det=False, use_cls=False)
    字 = 返回[0] if isinstance(返回, tuple) else 返回
    if 字 and len(字) == 1:
        yield 字[0][-2], 字[0][-1]
