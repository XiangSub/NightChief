"""rc404：COCauto 改名 NightChief 夜班首领。看得见的都换；旧版照样收得到更新，资料夹不搬。"""
import re
import subprocess
import sys
from pathlib import Path

import pytest

from 工具包 import 名字, 更新检查器
from 应用 import 应用内更新

根 = Path(__file__).resolve().parents[1]
读 = lambda 名: (根 / 名).read_text(encoding="utf-8")  # noqa: E731


def test_名字只写在一个地方():
    assert (名字.英文名, 名字.中文名, 名字.旧名, 名字.仓库) == ("NightChief", "夜班首领", "COCauto", "XiangSub/NightChief")
    assert 更新检查器._仓库 == 名字.仓库 and "/NightChief/" in 应用内更新._Windows脚本远端地址


def test_资料夹还是原来那个_设置和记录不会不见():
    from 工具包 import 运行路径

    assert 运行路径.MACOS_应用目录名 == "COCauto"
    assert 'QSettings("COCauto", "城控")' in 读("界面/主窗口.py")


@pytest.mark.parametrize("平台, 前缀", [("darwin", "NightChief-macOS-"), ("win32", "NightChief-Windows-")])
def test_新版找新名字的包(平台, 前缀):
    资产 = [{"name": f"COCauto-{前缀.split('-')[1]}-2026-12-28-rc404.zip", "browser_download_url": "旧"},
          {"name": f"{前缀}2026-12-28-rc404.zip", "browser_download_url": "新"}]
    assert 更新检查器._从资产匹配完整包(资产, "v2026.12.28-rc404", 平台)[:2] == (f"{前缀}2026-12-28-rc404.zip", "新")


def _假包(目录: Path, 包名: str, 主程序: str) -> Path:
    包 = 目录 / 包名
    (包 / "Contents/MacOS").mkdir(parents=True)
    (包 / "Contents/Resources").mkdir()
    (包 / "Contents/MacOS" / 主程序).write_text("x")
    (包 / "Contents/Resources/版本号.txt").write_text("rc405", encoding="utf-8")
    return 包


@pytest.mark.parametrize("包名, 主程序", [("NightChief.app", "NightChief"), ("COCauto.app", "COCauto")])
def test_新旧两种包都装得上(tmp_path, 包名, 主程序):
    包 = _假包(tmp_path, 包名, 主程序)
    assert 应用内更新.校验解压载荷(tmp_path, "rc405", 平台="darwin") == 包


@pytest.mark.skipif(sys.platform != "darwin", reason="要用 macOS 的 ditto")
@pytest.mark.parametrize("现在叫", ["COCauto.app", "NightChief.app"])
def test_更新后程序换成新名字_旧的收进回滚(tmp_path, 现在叫):
    装, 新 = tmp_path / "Applications", tmp_path / "stage"
    旧包, 新包 = _假包(装, 现在叫, 现在叫[:-4]), _假包(新, "NightChief.app", "NightChief")
    (旧包 / "Contents/Resources/版本号.txt").write_text("rc404", encoding="utf-8")
    脚 = 应用内更新.生成Mac替换脚本(旧包, 新包, 999_999, tmp_path / "回滚", tmp_path / "换.sh", 日志文件=tmp_path / "换.log")
    文 = 脚.read_text(encoding="utf-8").replace("open -n", "true").replace("codesign --force", "true")
    脚.write_text(文, encoding="utf-8")
    subprocess.run(["/bin/sh", str(脚)], check=True, timeout=30)
    assert [项.name for 项 in 装.iterdir()] == ["NightChief.app"]
    assert (装 / "NightChief.app/Contents/Resources/版本号.txt").read_text(encoding="utf-8") == "rc405"
    assert [项.name for 项 in (tmp_path / "回滚").iterdir()] == ["NightChief_rc404.app"]


# ------------------------------------------------------------ rc406：搬到新账号，旧版找不过来，不再多放一份旧名字的
def test_发布只放新名字的包_传到新地址():
    发 = 读("发布Mac.sh")
    assert re.search(r'WANTS=\(.*NightChief-macOS-', 发) and "-R XiangSub/NightChief" in 发
    assert "COCauto-macOS" not in 发 and "COCauto-Windows" not in 发 and not (根 / "COCauto-Windows.cmd").exists()
    assert 'ln -sf NightChief "${APP_PATH}/Contents/MacOS/COCauto"' in 读("打包Mac应用.sh")      # 旧版会检查包里有没有这个文件


def test_给人下载和更新用的地方_没有旧账号了():
    for 文件 in ("README.md", "README.en.md", "NightChief-Windows.cmd", "发布Mac.sh", "工具包/名字.py", "docs/使用说明.md", "docs/更新日志.md"):
        assert "xiang0825" not in 读(文件), 文件


def test_Windows脚本用新地址_安装位置不搬():
    新 = 读("NightChief-Windows.cmd")
    assert "$Repo = 'XiangSub/NightChief'" in 新 and "Join-Path $env:LOCALAPPDATA 'COCauto'" in 新      # 安装位置不搬


# ------------------------------------------------------------ 看得见的地方不再出现旧名字
def test_界面上看不到旧名字():
    for 文件 in [根 / "UI入口.py", *sorted((根 / "界面").glob("*.py")), 根 / "应用/过夜早报.py", 根 / "应用/问题包.py"]:
        for 行 in 文件.read_text(encoding="utf-8").splitlines():
            if re.search(r'QSettings|城控\.ico|setOrganizationName|AppUserModelID|LAST|Application Support|^\s*#', 行):
                continue
            assert not re.search(r'["\'][^"\']*(COCauto|城控)', 行), f"{文件.name}: {行.strip()}"


def test_说明页用新名字_也写着以前叫什么():
    文 = 读("README.md")
    assert 文.count("NightChief") > 8 and "原名 COCauto" in 文 and len(re.findall("COCauto", 文)) <= 3
