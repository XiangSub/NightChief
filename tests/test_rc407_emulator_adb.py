"""rc407：BlueStacks 开机太慢会自己关掉 ADB，程序重开模拟器时自己打开；探测超时不当成真手机。"""
import subprocess
import sys

import pytest

from 工具包 import 模拟器重开 as 库
from 模块 import BlueStacks设置 as 设
from 模块.ADB设备操作类 import ADB设备操作类

原文 = 'bst.enable_adb_access="{}"\nbst.instance.Tiramisu64.max_fps="60"\n'


def _配置(tmp_path, 值="0"):
    路 = tmp_path / "bluestacks.conf"
    路.write_text(原文.format(值), encoding="utf-8")
    return 路


def test_关着就打开_别的一个字不动_先留备份(tmp_path):
    路 = _配置(tmp_path)
    assert 设.ADB关着(路) and 设.打开ADB(路, 检查运行=False)
    assert 路.read_text(encoding="utf-8") == 原文.format(1) and len(list(tmp_path.glob("*.bak-*"))) == 1
    assert not 设.打开ADB(路, 检查运行=False), "已经开着就不再写"


def test_没有这个文件_当作没关(tmp_path):
    assert not 设.ADB关着(tmp_path / "没有") and not 设.打开ADB(tmp_path / "没有", 检查运行=False)


def test_只准打开_不准关(tmp_path):
    with pytest.raises(设.BlueStacks设置错误):
        设.写入([("enable_adb_access", "0", None)], _配置(tmp_path, "1"), 检查运行=False)


def _假模拟器(monkeypatch, 开机就关几次):
    态 = {"在跑": False, "ADB": False, "开了": 0, "说": []}

    def 开():
        态["在跑"], 态["开了"] = True, 态["开了"] + 1
        if 态["开了"] <= 开机就关几次:
            态["ADB"] = False
        return True

    monkeypatch.setattr(库.崩溃看护, "模拟器在跑", lambda *_: 态["在跑"])
    monkeypatch.setattr(库.崩溃看护, "打开模拟器", 开)
    态["参"] = {"开ADB": lambda: 态.update(ADB=True), "关了ADB": lambda: 态["在跑"] and not 态["ADB"]}
    monkeypatch.setattr(库, "正常退出", lambda 等秒=0, 睡=None: 态.update(在跑=False) or True)

    def 执行(_):
        if not 态["ADB"]:
            raise OSError("error: closed")
        return b"1\n  mCurrentFocus=Window{1 u0 a/b}"

    return 态, 执行


@pytest.mark.parametrize("开机就关几次, 该开几次, 连得上", [(0, 1, True), (1, 2, True)])
def test_重开后ADB被关_自己再重开一次(monkeypatch, 开机就关几次, 该开几次, 连得上):
    态, 执行 = _假模拟器(monkeypatch, 开机就关几次)
    assert 库.打开并等连上(执行, lambda: False, 睡=lambda _: None, **态["参"]) is 连得上 and 态["开了"] == 该开几次


def test_每次开机都被关_只多试一次_不会没完没了(monkeypatch):
    态, 执行 = _假模拟器(monkeypatch, 99)
    钟 = [0.0]
    monkeypatch.setattr(库.time, "monotonic", lambda: 钟.__setitem__(0, 钟[0] + 5.0) or 钟[0])
    assert 库.打开并等连上(执行, lambda: False, 睡=lambda _: None, **态["参"]) is False and 态["开了"] == 2


描述 = "product:p3sxxx model:SM_G998B device:p3s transport_id:2"
列表 = f"List of devices attached\n127.0.0.1:5555 device {描述}\n".encode()


def _runner(属性):
    def 跑(命令, **_):
        if 命令[-2:] == ["devices", "-l"]:
            return subprocess.CompletedProcess(命令, 0, 列表, b"")
        if isinstance(属性, Exception):
            raise 属性
        return subprocess.CompletedProcess(命令, 0, 属性, b"")
    return 跑


@pytest.fixture
def 清(monkeypatch):
    ADB设备操作类.清除BlueStacks探测缓存()
    yield
    ADB设备操作类.清除BlueStacks探测缓存()


def test_确认过是模拟器_之后探测超时不当成真手机(清, monkeypatch):
    好 = b"[ro.product.brand]: [samsung]\n[ro.bluestacks.version]: [5.21.100]\n"
    assert not ADB设备操作类.扫描设备(sys.executable, runner=_runner(好), 自动检测路径=False)[0].疑似实体设备
    ADB设备操作类._BlueStacks探测缓存.clear()                       # 五分钟过了，要重新问
    超时 = subprocess.TimeoutExpired("adb", 5)
    assert not ADB设备操作类.扫描设备(sys.executable, runner=_runner(超时), 自动检测路径=False)[0].疑似实体设备


def test_从没确认过的_探测超时照样不碰(清):
    超时 = subprocess.TimeoutExpired("adb", 5)
    assert ADB设备操作类.扫描设备(sys.executable, runner=_runner(超时), 自动检测路径=False)[0].疑似实体设备
