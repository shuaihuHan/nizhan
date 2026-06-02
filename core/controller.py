# -*- coding: utf-8 -*-
"""
控制模块
负责模拟鼠标点击和键盘操作
"""

import time
import random
from typing import Tuple, Optional, Union
import logging
import os

logger = logging.getLogger(__name__)

# 检查是否有可用的显示环境
_display_available = os.environ.get('DISPLAY') or os.name == 'nt'

# 尝试导入平台相关库
PYAUTOGUI_AVAILABLE = False
WIN32_AVAILABLE = False

if _display_available:
    try:
        import pyautogui
        PYAUTOGUI_AVAILABLE = True
        # 设置 pyautogui 安全区域
        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = 0.05
    except ImportError:
        logger.warning("pyautogui 未安装，将无法使用自动控制功能")
    except Exception as e:
        logger.warning(f"pyautogui 初始化失败: {e}")

try:
    import win32api
    import win32con
    import win32gui
    WIN32_AVAILABLE = True
except ImportError:
    if os.name == 'nt':
        logger.warning("win32api 未安装，将无法使用Windows原生控制")


class Controller:
    """控制器类，负责模拟用户输入"""

    def __init__(self, config_manager=None):
        """
        初始化控制器

        Args:
            config_manager: 配置管理器实例
        """
        self.config = config_manager
        self._use_adb = False
        self._adb_device = None

        # 从配置获取参数
        self.click_delay = 0.3
        self.random_delay_range = [0.1, 0.3]
        self.random_offset_range = [5, 15]
        self.double_click_delay = 0.1
        self.hold_duration = 0.0

        if self.config:
            self.click_delay = self.config.get('control.click_delay', 0.3)
            self.random_delay_range = self.config.get('control.random_delay_range', [0.1, 0.3])
            self.random_offset_range = self.config.get('control.random_offset_range', [5, 15])
            self.double_click_delay = self.config.get('control.double_click_delay', 0.1)
            self.hold_duration = self.config.get('control.hold_duration', 0.0)
            self._use_adb = self.config.get('adb.enabled', False)

    def _add_random_delay(self) -> None:
        """添加随机延迟"""
        delay = random.uniform(*self.random_delay_range)
        time.sleep(delay)

    def _add_random_offset(
        self,
        x: int,
        y: int
    ) -> Tuple[int, int]:
        """
        添加随机偏移

        Args:
            x: X坐标
            y: Y坐标

        Returns:
            (new_x, new_y)
        """
        offset_x = random.randint(self.random_offset_range[0], self.random_offset_range[1])
        offset_y = random.randint(self.random_offset_range[0], self.random_offset_range[1])

        # 随机方向
        if random.random() > 0.5:
            offset_x = -offset_x
        if random.random() > 0.5:
            offset_y = -offset_y

        return (x + offset_x, y + offset_y)

    def click(
        self,
        x: int,
        y: int,
        button: str = 'left',
        clicks: int = 1,
        interval: float = None,
        duration: float = 0.0,
        add_random: bool = True
    ) -> bool:
        """
        执行点击操作

        Args:
            x: X坐标
            y: Y坐标
            button: 鼠标按钮 ('left', 'right', 'middle')
            clicks: 点击次数
            interval: 点击间隔（秒）
            duration: 按住持续时间（秒）
            add_random: 是否添加随机偏移

        Returns:
            是否成功
        """
        if self._use_adb:
            return self._adb_click(x, y, button, clicks)

        if not PYAUTOGUI_AVAILABLE:
            logger.error("pyautogui 不可用")
            return False

        try:
            # 添加随机偏移
            if add_random:
                x, y = self._add_random_offset(x, y)

            # 移动到位置
            pyautogui.moveTo(x, y, duration=0.1)

            if interval is None:
                interval = self.double_click_delay

            # 执行点击
            pyautogui.click(
                x=x,
                y=y,
                clicks=clicks,
                interval=interval,
                button=button,
                duration=duration
            )

            logger.debug(f"点击: ({x}, {y}), 按钮: {button}, 次数: {clicks}")

            # 添加随机延迟
            self._add_random_delay()

            return True

        except Exception as e:
            logger.error(f"点击失败: {e}")
            return False

    def double_click(
        self,
        x: int,
        y: int,
        button: str = 'left',
        add_random: bool = True
    ) -> bool:
        """
        执行双击操作

        Args:
            x: X坐标
            y: Y坐标
            button: 鼠标按钮
            add_random: 是否添加随机偏移

        Returns:
            是否成功
        """
        return self.click(x, y, button=button, clicks=2, interval=self.double_click_delay, add_random=add_random)

    def right_click(
        self,
        x: int,
        y: int,
        add_random: bool = True
    ) -> bool:
        """
        执行右键点击

        Args:
            x: X坐标
            y: Y坐标
            add_random: 是否添加随机偏移

        Returns:
            是否成功
        """
        return self.click(x, y, button='right', add_random=add_random)

    def move_to(
        self,
        x: int,
        y: int,
        duration: float = 0.2,
        add_random: bool = True
    ) -> bool:
        """
        移动鼠标到指定位置

        Args:
            x: X坐标
            y: Y坐标
            duration: 移动持续时间
            add_random: 是否添加随机偏移

        Returns:
            是否成功
        """
        if not PYAUTOGUI_AVAILABLE:
            return False

        try:
            if add_random:
                x, y = self._add_random_offset(x, y)

            pyautogui.moveTo(x, y, duration=duration)
            return True

        except Exception as e:
            logger.error(f"移动鼠标失败: {e}")
            return False

    def drag(
        self,
        start_x: int,
        start_y: int,
        end_x: int,
        end_y: int,
        duration: float = 0.5,
        button: str = 'left'
    ) -> bool:
        """
        拖拽操作

        Args:
            start_x: 起始X
            start_y: 起始Y
            end_x: 结束X
            end_y: 结束Y
            duration: 拖拽持续时间
            button: 鼠标按钮

        Returns:
            是否成功
        """
        if not PYAUTOGUI_AVAILABLE:
            return False

        try:
            # 添加随机偏移
            start_x, start_y = self._add_random_offset(start_x, start_y)
            end_x, end_y = self._add_random_offset(end_x, end_y)

            pyautogui.moveTo(start_x, start_y, duration=0.1)
            pyautogui.drag(end_x - start_x, end_y - start_y, duration=duration, button=button)

            logger.debug(f"拖拽: ({start_x}, {start_y}) -> ({end_x}, {end_y})")

            self._add_random_delay()
            return True

        except Exception as e:
            logger.error(f"拖拽失败: {e}")
            return False

    def scroll(
        self,
        clicks: int,
        x: int = None,
        y: int = None
    ) -> bool:
        """
        滚动操作

        Args:
            clicks: 滚动次数（正数向上，负数向下）
            x: X坐标，None则在当前位置
            y: Y坐标，None则在当前位置

        Returns:
            是否成功
        """
        if not PYAUTOGUI_AVAILABLE:
            return False

        try:
            if x is not None and y is not None:
                pyautogui.moveTo(x, y, duration=0.1)

            pyautogui.scroll(clicks)
            logger.debug(f"滚动: {clicks} 单位")

            return True

        except Exception as e:
            logger.error(f"滚动失败: {e}")
            return False

    def press_key(self, key: str) -> bool:
        """
        按下键盘按键

        Args:
            key: 按键名称（如 'enter', 'escape', 'space'）

        Returns:
            是否成功
        """
        if not PYAUTOGUI_AVAILABLE:
            return False

        try:
            pyautogui.press(key)
            logger.debug(f"按键: {key}")
            self._add_random_delay()
            return True

        except Exception as e:
            logger.error(f"按键失败: {e}")
            return False

    def hold_key(self, key: str, duration: float = None) -> bool:
        """
        按住键盘按键

        Args:
            key: 按键名称
            duration: 持续时间，None则使用配置

        Returns:
            是否成功
        """
        if not PYAUTOGUI_AVAILABLE:
            return False

        if duration is None:
            duration = self.hold_duration

        try:
            pyautogui.keyDown(key)
            time.sleep(duration)
            pyautogui.keyUp(key)
            logger.debug(f"按住按键: {key}, 持续: {duration}秒")
            self._add_random_delay()
            return True

        except Exception as e:
            logger.error(f"按住按键失败: {e}")
            return False

    def type_text(self, text: str, interval: float = 0.05) -> bool:
        """
        输入文本

        Args:
            text: 要输入的文本
            interval: 每个字符的间隔

        Returns:
            是否成功
        """
        if not PYAUTOGUI_AVAILABLE:
            return False

        try:
            pyautogui.write(text, interval=interval)
            logger.debug(f"输入文本: {text}")
            self._add_random_delay()
            return True

        except Exception as e:
            logger.error(f"输入文本失败: {e}")
            return False

    def _adb_click(
        self,
        x: int,
        y: int,
        button: str = 'left',
        clicks: int = 1
    ) -> bool:
        """使用 ADB 执行点击"""
        try:
            import subprocess

            if not self._adb_device:
                device_serial = self.config.get('adb.device_serial')
                if device_serial:
                    self._adb_device = ['-s', device_serial]
                else:
                    self._adb_device = []

            adb_base = [self.config.get('adb.adb_path', 'adb')] + self._adb_device

            for _ in range(clicks):
                cmd = adb_base + ['shell', 'input', 'tap', str(x), str(y)]
                subprocess.run(cmd, check=True, capture_output=True)
                time.sleep(self.double_click_delay)

            logger.debug(f"ADB点击: ({x}, {y}), 次数: {clicks}")
            self._add_random_delay()
            return True

        except Exception as e:
            logger.error(f"ADB点击失败: {e}")
            return False

    def swipe(
        self,
        start_x: int,
        start_y: int,
        end_x: int,
        end_y: int,
        duration: float = 0.5
    ) -> bool:
        """
        滑动操作（移动端）

        Args:
            start_x: 起始X
            start_y: 起始Y
            end_x: 结束X
            end_y: 结束Y
            duration: 滑动持续时间（秒）

        Returns:
            是否成功
        """
        if self._use_adb:
            return self._adb_swipe(start_x, start_y, end_x, end_y, duration)
        else:
            # 桌面端使用拖拽
            return self.drag(start_x, start_y, end_x, end_y, duration)

    def _adb_swipe(
        self,
        start_x: int,
        start_y: int,
        end_x: int,
        end_y: int,
        duration: float
    ) -> bool:
        """使用 ADB 执行滑动"""
        try:
            import subprocess

            duration_ms = int(duration * 1000)

            if not self._adb_device:
                device_serial = self.config.get('adb.device_serial')
                if device_serial:
                    self._adb_device = ['-s', device_serial]
                else:
                    self._adb_device = []

            adb_base = [self.config.get('adb.adb_path', 'adb')] + self._adb_device

            cmd = adb_base + [
                'shell', 'input', 'swipe',
                str(start_x), str(start_y),
                str(end_x), str(end_y),
                str(duration_ms)
            ]

            subprocess.run(cmd, check=True, capture_output=True)
            logger.debug(f"ADB滑动: ({start_x}, {start_y}) -> ({end_x}, {end_y})")
            self._add_random_delay()
            return True

        except Exception as e:
            logger.error(f"ADB滑动失败: {e}")
            return False


# 全局控制器实例
_controller: Optional[Controller] = None


def get_controller(config_manager=None) -> Controller:
    """
    获取控制器实例

    Args:
        config_manager: 配置管理器实例

    Returns:
        Controller实例
    """
    global _controller
    if _controller is None:
        _controller = Controller(config_manager)
    return _controller
