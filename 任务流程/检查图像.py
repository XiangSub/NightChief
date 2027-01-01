import time

from 工具包.异常记录 import 记录当前异常
from 核心.ADB屏幕 import 检查分辨率比例告警
from 任务流程.基础任务框架 import 基础任务


class 检查图像任务(基础任务):
    """检查模拟器图像是否可以正常获取"""

    等载入秒 = 60.0

    def _取图(self):
        """程序自己打开游戏以后，头几秒整个画面是黑的；那是在载入，等一等，不是截图坏了（2027-01-02 实机）。"""
        上下文, 截止, 说过 = self.上下文, time.monotonic() + self.等载入秒, False
        while True:
            try:
                return 上下文.op.获取屏幕图像cv(0, 0, 2000, 2000)
            except Exception as 异常:
                if "画面全黑" not in str(异常) or time.monotonic() >= 截止:
                    raise
            if not 说过:
                说过 = True
                上下文.置脚本状态("画面还是黑的，等游戏载入", 60)
            上下文.脚本延时(1500)

    def 执行(self) -> bool:
        try:
            上下文 = self.上下文
            图像 = self._取图()
            高度, 宽度 = 图像.shape[:2]
            if 宽度 <= 0 or 高度 <= 0:
                raise RuntimeError("ADB 返回了空的模拟器截图。")

            上下文.置脚本状态(
                f"模拟器图像获取正常，已自动识别 {宽度}×{高度}；"
                "任务坐标会自动映射到当前显示尺寸"
            )
            告警 = 检查分辨率比例告警(宽度, 高度)
            if 告警:
                上下文.置脚本状态(告警)
            return True

        except Exception as e:
            记录当前异常()
            self.异常处理(e, 是否重启游戏=False)
            return False
