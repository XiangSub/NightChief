"""BlueStacks Air (macOS) 配置辅助（rc180 P7，含 P10/P11 A/B 用到的两个键）。

只修改白名单里的声音/帧率/ASTC 键，**绝不修改分辨率、DPI、CPU 核数、内存、渲染器、vsync**。
BlueStacks 退出时会把内存中的配置写回 ``bluestacks.conf``，所以必须在 BlueStacks
完全退出后修改，再重新启动 BlueStacks 才生效；运行中修改会被覆盖。

用法（命令行）::

    # 查看当前值
    python -m 模块.BlueStacks设置 查看
    # 静音（P7）：关闭所有实例声音与点击音
    python -m 模块.BlueStacks设置 静音
    # 设置单个白名单键（A/B 用）
    python -m 模块.BlueStacks设置 设置 max_fps 30
    # 从备份恢复
    python -m 模块.BlueStacks设置 恢复 <备份路径>

每次写入前都会在同目录生成 ``bluestacks.conf.bak-<时间戳>-cocauto`` 备份。
"""
from __future__ import annotations

from 工具包.异常记录 import 记录当前异常
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

默认配置路径 = Path("/Users/Shared/Library/Application Support/BlueStacks/bluestacks.conf")
默认实例 = "Tiramisu64"

# 全局键（bst.<键>）与实例键（bst.instance.<实例>.<键>）的白名单与允许值。
允许的全局键 = {"mute_all_instances": {"0", "1"}, "enable_adb_access": {"1"}}      # ADB 只准打开，不准关
允许的实例键 = {
    "android_sound_while_tapping": {"0", "1"},
    "max_fps": {"30", "60"},
    "astc_decoding_mode": {"software", "hardware"},
}
# 明确禁止：分辨率/DPI 改动曾导致 HUD 模板失效；核数/内存改动曾导致慢动作。
禁止的键 = {
    "fb_width", "fb_height", "dpi", "cpus", "ram", "graphics_renderer", "enable_vsync",
    "eco_mode_max_fps", "enable_high_fps",
}


class BlueStacks设置错误(RuntimeError):
    pass


def _行键(键: str, 实例: str | None) -> str:
    return f"bst.instance.{实例}.{键}" if 实例 else f"bst.{键}"


def 读取值(文本: str, 键: str, 实例: str | None = None) -> str | None:
    匹配 = re.search(rf'^{re.escape(_行键(键, 实例))}="([^"]*)"\s*$', 文本, re.M)
    return 匹配.group(1) if 匹配 else None


def 校验键(键: str, 值: str, 实例: str | None) -> None:
    if 键 in 禁止的键:
        raise BlueStacks设置错误(f"禁止修改 {键}（分辨率/DPI/核数/内存/渲染器/vsync 一律不动）")
    允许 = 允许的实例键 if 实例 else 允许的全局键
    if 键 not in 允许:
        raise BlueStacks设置错误(f"{键} 不在白名单内")
    if str(值) not in 允许[键]:
        raise BlueStacks设置错误(f"{键} 只允许 {sorted(允许[键])}，收到 {值!r}")


def 替换值(文本: str, 键: str, 值: str, 实例: str | None = None) -> str:
    """只替换一行；键不存在时报错（不追加新键，避免写出 BlueStacks 不认识的配置）。"""
    校验键(键, 值, 实例)
    模式 = re.compile(rf'^({re.escape(_行键(键, 实例))}=)"[^"]*"(\s*)$', re.M)
    新文本, 次数 = 模式.subn(lambda m: f'{m.group(1)}"{值}"{m.group(2)}', 文本)
    if 次数 != 1:
        raise BlueStacks设置错误(f"配置里找到 {次数} 行 {_行键(键, 实例)}，拒绝修改")
    return 新文本


def BlueStacks正在运行() -> bool:
    try:
        结果 = subprocess.run(
            ["pgrep", "-x", "BlueStacks"], capture_output=True, timeout=5, check=False
        )
        return 结果.returncode == 0
    except Exception:
        记录当前异常()
        return True  # 无法确认时按“正在运行”处理，拒绝写入


def 写入(更改: list[tuple[str, str, str | None]], 路径: Path = 默认配置路径, *, 检查运行=True) -> Path:
    """应用一组 (键, 值, 实例或 None) 更改；返回备份路径。"""
    if 检查运行 and BlueStacks正在运行():
        raise BlueStacks设置错误("BlueStacks 仍在运行；请先退出 BlueStacks 再修改（否则退出时会被覆盖）")
    路径 = Path(路径)
    原文 = 路径.read_text(encoding="utf-8")
    新文 = 原文
    for 键, 值, 实例 in 更改:
        新文 = 替换值(新文, 键, 值, 实例)
    备份 = 路径.with_name(f"{路径.name}.bak-{time.strftime('%Y%m%d-%H%M%S')}-cocauto")
    shutil.copy2(路径, 备份)
    if 新文 != 原文:
        # 先写同目录临时文件再 os.replace：中途失败不会留下半截配置。
        临时 = 路径.with_name(f"{路径.name}.tmp-cocauto")
        try:
            临时.write_text(新文, encoding="utf-8")
            shutil.copymode(路径, 临时)
            os.replace(临时, 路径)
        finally:
            if 临时.exists():
                临时.unlink()
    return 备份


def 换帧率(省电: bool, 记着: str = "", 路径: Path = 默认配置路径, *, 检查运行=True) -> str | None:
    """BlueStacks 关着的时候调用。``省电``：降到每秒 30 帧；不省电：改回 ``记着`` 的那个。改了就返回原来的值，没动返回 None。

    程序每秒只看三张左右，录屏流最多也只有 30 张；60 帧画出来的一半没人看，白白多用大半个核。
    """
    文本 = Path(路径).read_text(encoding="utf-8")
    实例们 = re.findall(r'^bst\.instance\.([^.]+)\.max_fps="', 文本, re.M)
    实例 = 默认实例 if 默认实例 in 实例们 else 实例们[0] if len(实例们) == 1 else None
    现 = 读取值(文本, "max_fps", 实例) if 实例 else None
    要 = "30" if 省电 else 记着
    if 现 is None or 现 == 要 or 要 not in 允许的实例键["max_fps"] or (省电 and 现 not in 允许的实例键["max_fps"]):
        return None
    if not 省电 and 现 != "30":                      # 已经不是程序降的 30：你自己改过了，听你的
        return None
    写入([("max_fps", 要, 实例)], 路径, 检查运行=检查运行)
    return 现


def ADB关着(路径: Path = 默认配置路径) -> bool:
    """设置文件写着 ADB 关了。读不到、没有这一行都当作没关。"""
    try:
        return 读取值(Path(路径).read_text(encoding="utf-8"), "enable_adb_access") == "0"
    except OSError:
        return False


def 打开ADB(路径: Path = 默认配置路径, *, 检查运行=True) -> bool:
    """程序自己重开模拟器时调用（BlueStacks 要关着）。返回 True＝刚把它打开。

    BlueStacks 开机超过 90 秒，会自己清一遍桌面和谷歌服务，做完把 ADB 关掉（Player.log 的 checkLauncherReady，
    2026-12-31 和 2027-01-01 两次都是电脑太挤时）。ADB 一关，程序就再也点不到游戏。
    """
    if not ADB关着(路径):
        return False
    写入([("enable_adb_access", "1", None)], 路径, 检查运行=检查运行)
    return True


锁目录 = 默认配置路径.parent / ".locks"


def 放开占着的锁(目录: Path = 锁目录) -> int:
    """BlueStacks 退了以后、再开以前叫；返回结束了几个。

    它开机太慢时会自己拉起 adb，那个 adb 在它退出后还活着、占着它的锁，再开就马上自己退出
    （日志「Another process already running」，2027-01-02）。只结束占着这几把锁的 adb，别的一概不碰。
    """
    锁们 = [str(锁) for 锁 in Path(目录).glob("bst_plr_*.lock")]
    if sys.platform != "darwin" or not 锁们:
        return 0
    几个 = 0
    出 = subprocess.run(["/usr/sbin/lsof", "-t", *锁们], capture_output=True, text=True, timeout=20, check=False).stdout
    for 号 in {int(项) for 项 in 出.split() if 项.isdigit()}:
        命令 = subprocess.run(["/bin/ps", "-p", str(号), "-o", "command="], capture_output=True, text=True, timeout=10, check=False).stdout
        if re.match(r"\s*(\S*/)?(hd-)?adb\s", 命令):
            try:
                os.kill(号, signal.SIGTERM)
                几个 += 1
            except OSError:
                记录当前异常()
    return 几个


应用标识 = "com.now.gg.BlueStacks"


def 别让它打盹() -> bool:
    """macOS 会把窗口没露出来的程序降到最低优先级（App Nap）。模拟器多半压在别的窗口后面，电脑一忙就慢上百倍。

    2027-01-02 实机：同一台、同样在后面，优先级 4 时一条 ``wm size`` 要 20 秒，写了这一条以后优先级 46、0.1 秒。
    写的是 BlueStacks 自己的偏好，下次打开它才生效；已经有这一条的不改。返回 True＝这次刚写上。
    还原：``defaults delete com.now.gg.BlueStacks NSAppSleepDisabled``
    """
    if sys.platform != "darwin":
        return False
    命令 = lambda *参: subprocess.run(      # noqa: E731
        ["/usr/bin/defaults", 参[0], 应用标识, "NSAppSleepDisabled", *参[1:]], capture_output=True, timeout=10, check=False).returncode == 0
    try:
        return not 命令("read") and 命令("write", "-bool", "YES")
    except (OSError, subprocess.SubprocessError):
        记录当前异常()
        return False


def 打开前准备() -> bool:
    """程序自己重开模拟器以前叫一次：放开占着的锁、不让它打盹、ADB 打开（之前一直连得上，说明本来就是开的）。

    哪一样没成都不影响重开。返回 True＝这次改了 ADB。
    """
    if sys.platform != "darwin":
        return False
    别让它打盹()
    try:
        if not BlueStacks正在运行() and 放开占着的锁():
            time.sleep(1.0)
        return 打开ADB()
    except Exception:
        记录当前异常()
        return False


def 静音更改(实例: str = 默认实例) -> list[tuple[str, str, str | None]]:
    return [("mute_all_instances", "1", None), ("android_sound_while_tapping", "0", 实例)]


def 恢复(备份路径: Path, 路径: Path = 默认配置路径, *, 检查运行=True) -> None:
    if 检查运行 and BlueStacks正在运行():
        raise BlueStacks设置错误("BlueStacks 仍在运行；请先退出再恢复")
    shutil.copy2(Path(备份路径), Path(路径))


def 查看(路径: Path = 默认配置路径, 实例: str = 默认实例) -> dict[str, str | None]:
    文本 = Path(路径).read_text(encoding="utf-8")
    结果 = {f"bst.{键}": 读取值(文本, 键) for 键 in 允许的全局键}
    for 键 in list(允许的实例键) + sorted(禁止的键):
        结果[键] = 读取值(文本, 键, 实例)
    return 结果


def main(参数: list[str]) -> int:
    if not 参数 or 参数[0] == "查看":
        for 键, 值 in 查看().items():
            print(f"{键} = {值}")
        return 0
    if 参数[0] == "静音":
        print("备份：", 写入(静音更改()))
        return 0
    if 参数[0] == "设置" and len(参数) == 3:
        print("备份：", 写入([(参数[1], 参数[2], 默认实例)]))
        return 0
    if 参数[0] == "恢复" and len(参数) == 2:
        恢复(Path(参数[1]))
        print("已恢复")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
