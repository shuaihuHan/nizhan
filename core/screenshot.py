# -*- coding: utf-8 -*-
"""
截图模块
负责获取游戏窗口截图
"""

import numpy as np
import cv2
from typing import Optional, Tuple, Union
from pathlib import Path
import logging
import os

logger = logging.getLogger(__name__)

# 检查是否有可用的显示环境
_display_available = os.environ.get('DISPLAY') or os.name == 'nt'

# 尝试导入平台相关库
MSS_AVAILABLE = False
PYAUTOGUI_AVAILABLE = False

try:
    import mss
    MSS_AVAILABLE = True
except ImportError:
    logger.warning("mss 未安装，将无法使用高速截图功能")

# pyautogui 导入需要特殊处理（它会检查 DISPLAY）
if _display_available:
    try:
        import pyautogui
        PYAUTOGUI_AVAILABLE = True
    except ImportError:
        logger.warning("pyautogui 未安装，将无法使用屏幕截图功能")
    except Exception as e:
        logger.warning(f"pyautogui 初始化失败: {e}")
else:
    logger.info("无显示环境 (DISPLAY未设置)，pyautogui 将不可用")


class Screenshot:
    """截图管理类"""

    def __init__(self, config_manager=None):
        """
        初始化截图管理器

        Args:
            config_manager: 配置管理器实例
        """
        self.config = config_manager
        self._mss_instance = None
        self._last_screenshot_time = 0

        # 从配置获取参数
        self.region = None
        self.save_debug = False
        self.debug_folder = "debug_screenshots"
        self.quality = 95

        if self.config:
            self.region = self.config.get('screenshot.region')
            self.save_debug = self.config.get('screenshot.save_debug', False)
            self.debug_folder = self.config.get('screenshot.debug_folder', 'debug_screenshots')
            self.quality = self.config.get('advanced.screenshot_quality', 95)

    def _get_mss_instance(self):
        """获取 mss 实例"""
        if not MSS_AVAILABLE:
            return None

        if self._mss_instance is None:
            self._mss_instance = mss.mss()
        return self._mss_instance

    def capture_screen(
        self,
        region: Tuple[int, int, int, int] = None
    ) -> Optional[np.ndarray]:
        """
        捕获屏幕截图

        Args:
            region: 截图区域 (left, top, width, height)，None表示全屏

        Returns:
            BGR格式的numpy数组图像
        """
        if region is None:
            region = self.region

        # 优先使用 mss（更快）
        if MSS_AVAILABLE:
            return self._capture_with_mss(region)
        elif PYAUTOGUI_AVAILABLE:
            return self._capture_with_pyautogui(region)
        else:
            logger.error("没有可用的截图库")
            return None

    def _capture_with_mss(
        self,
        region: Tuple[int, int, int, int] = None
    ) -> Optional[np.ndarray]:
        """使用 mss 库截图"""
        try:
            mss_instance = self._get_mss_instance()
            if mss_instance is None:
                return None

            if region is None:
                monitor = mss_instance.monitors[1]  # 主显示器
            else:
                left, top, width, height = region
                monitor = {
                    "left": left,
                    "top": top,
                    "width": width,
                    "height": height
                }

            screenshot = mss_instance.grab(monitor)

            # 转换为 numpy 数组 (BGRA -> BGR)
            img = np.array(screenshot)
            img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

            return img

        except Exception as e:
            logger.error(f"mss截图失败: {e}")
            return None

    def _capture_with_pyautogui(
        self,
        region: Tuple[int, int, int, int] = None
    ) -> Optional[np.ndarray]:
        """使用 pyautogui 截图"""
        try:
            if region is None:
                img = pyautogui.screenshot()
            else:
                left, top, width, height = region
                img = pyautogui.screenshot(region=(left, top, width, height))

            # 转换为 numpy 数组
            img_array = np.array(img)
            # RGB -> BGR
            img_bgr = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)

            return img_bgr

        except Exception as e:
            logger.error(f"pyautogui截图失败: {e}")
            return None

    def capture_window(
        self,
        hwnd: int,
        region: Tuple[int, int, int, int] = None
    ) -> Optional[np.ndarray]:
        """
        捕获指定窗口截图

        Args:
            hwnd: 窗口句柄
            region: 相对窗口的区域 (x, y, width, height)

        Returns:
            BGR格式的numpy数组图像
        """
        try:
            import win32gui
            import win32ui
            from ctypes import windll

            # 获取窗口位置
            left, top, right, bottom = win32gui.GetWindowRect(hwnd)

            # 窗口尺寸
            width = right - left
            height = bottom - top

            # 创建设备上下文
            hwndDC = win32gui.GetWindowDC(hwnd)
            mfcDC = win32ui.CreateDCFromHandle(hwndDC)
            saveDC = mfcDC.CreateCompatibleDC()

            # 创建位图
            saveBitMap = win32ui.CreateBitmap()
            saveBitMap.CreateCompatibleBitmap(mfcDC, width, height)
            saveDC.SelectObject(saveBitMap)

            # 截图
            result = windll.user32.PrintWindow(hwnd, saveDC.GetSafeHdc(), 2)

            if result == 1:
                # 转换为 numpy 数组
                bmpinfo = saveBitMap.GetInfo()
                bmpstr = saveBitMap.GetBitmapBits(True)
                img = np.frombuffer(bmpstr, dtype=np.uint8)
                img = img.reshape((height, width, 4))
                img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

                # 应用区域裁剪
                if region is not None:
                    x, y, w, h = region
                    img = img[y:y+h, x:x+w]

                return img

            return None

        except Exception as e:
            logger.error(f"窗口截图失败: {e}")
            return None

    def save_screenshot(
        self,
        image: np.ndarray,
        filename: str = None,
        folder: str = None
    ) -> str:
        """
        保存截图

        Args:
            image: 图像数组
            filename: 文件名，None则使用时间戳
            folder: 保存目录

        Returns:
            保存的文件路径
        """
        if folder is None:
            folder = self.debug_folder

        save_dir = Path(folder)
        save_dir.mkdir(parents=True, exist_ok=True)

        if filename is None:
            from datetime import datetime
            filename = datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".png"

        filepath = save_dir / filename

        try:
            cv2.imwrite(str(filepath), image, [cv2.IMWRITE_PNG_COMPRESSION, 0])
            logger.debug(f"截图已保存: {filepath}")
        except Exception as e:
            logger.error(f"保存截图失败: {e}")

        return str(filepath)

    def get_game_screenshot(
        self,
        window_handle=None,
        offset_x: int = 0,
        offset_y: int = 0,
        width: int = None,
        height: int = None
    ) -> Optional[np.ndarray]:
        """
        获取游戏窗口截图（带偏移和尺寸调整）

        Args:
            window_handle: 窗口句柄
            offset_x: X偏移
            offset_y: Y偏移
            width: 宽度，None则使用配置
            height: 高度，None则使用配置

        Returns:
            BGR格式的numpy数组图像
        """
        if self.config:
            if width is None:
                width = self.config.get('window.win_width', 1920)
            if height is None:
                height = self.config.get('window.win_height', 1080)
            offset_x = self.config.get('window.offset_x', 0)
            offset_y = self.config.get('window.offset_y', 0)

        if window_handle:
            return self.capture_window(window_handle)

        # 使用区域截图
        if width and height:
            region = (offset_x, offset_y, width, height)
            return self.capture_screen(region)

        return self.capture_screen()


# 全局截图实例
_screenshot_instance: Optional[Screenshot] = None


def get_screenshot(config_manager=None) -> Screenshot:
    """
    获取截图管理器实例

    Args:
        config_manager: 配置管理器实例

    Returns:
        Screenshot实例
    """
    global _screenshot_instance
    if _screenshot_instance is None:
        _screenshot_instance = Screenshot(config_manager)
    return _screenshot_instance
