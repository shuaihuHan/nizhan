# -*- coding: utf-8 -*-
"""
窗口管理模块
负责获取游戏窗口大小、位置，支持多平台
"""

import os
import time
import logging
from typing import Optional, Tuple, List
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# 平台检测
IS_WINDOWS = os.name == 'nt'
IS_LINUX = os.name == 'posix'
IS_MACOS = os.uname().sysname == 'Darwin' if IS_LINUX else False


@dataclass
class WindowInfo:
    """窗口信息"""
    hwnd: int = 0                # 窗口句柄
    title: str = ""              # 窗口标题
    x: int = 0                   # 左上角X
    y: int = 0                   # 左上角Y
    width: int = 0               # 窗口宽度
    height: int = 0              # 窗口高度
    client_width: int = 0        # 客户区宽度
    client_height: int = 0       # 客户区高度
    is_active: bool = False      # 是否激活
    is_visible: bool = False      # 是否可见

    @property
    def center(self) -> Tuple[int, int]:
        """窗口中心坐标"""
        return (self.x + self.width // 2, self.y + self.height // 2)

    @property
    def rect(self) -> Tuple[int, int, int, int]:
        """窗口矩形 (x, y, width, height)"""
        return (self.x, self.y, self.width, self.height)

    def __repr__(self):
        return (f"WindowInfo(title='{self.title}', "
                f"pos=({self.x},{self.y}), "
                f"size={self.width}x{self.height})")


class WindowManager:
    """窗口管理器"""

    # 基准分辨率（所有坐标基于此分辨率设计）
    BASE_WIDTH = 1920
    BASE_HEIGHT = 1080

    def __init__(self, config_manager=None):
        """
        初始化窗口管理器

        Args:
            config_manager: 配置管理器
        """
        self.config = config_manager
        self._cached_window: Optional[WindowInfo] = None
        self._cache_time = 0
        self._cache_duration = 1.0  # 缓存1秒

        # 从配置获取目标窗口标题和进程名
        self.target_title = "逆战"
        self.target_titles = []
        self.process_names = []
        if config_manager:
            self.target_title = config_manager.get('game.game_title', '逆战')
            self.target_titles = config_manager.get('game.window_title_keywords', []) or []
            if not self.target_titles:
                self.target_titles.append(self.target_title)
                alt_title = config_manager.get('game.game_window_title', '')
                if alt_title:
                    self.target_titles.append(alt_title)
            self.process_names = config_manager.get('game.process_names', []) or []

        if not self.target_titles:
            self.target_titles = [self.target_title]
        if not self.process_names:
            self.process_names = ['nzm.exe', 'nzs.exe', 'NZClient.exe', 'NetSafe.exe', '逆战', 'nz_auto']

        # 初始化平台相关功能
        self._init_platform()

    def _init_platform(self) -> None:
        """初始化平台相关功能"""
        self._win32_available = False

        if IS_WINDOWS:
            try:
                import win32gui
                import win32con
                import win32process
                self._win32_available = True
                self._win32gui = win32gui
                self._win32con = win32con
                self._win32process = win32process
                logger.debug("Windows API 可用")
            except ImportError:
                logger.warning("win32api 未安装，将使用备用方案")

    def find_game_window(self, title_keyword=None) -> Optional[WindowInfo]:
        """
        查找游戏窗口

        Args:
            title_keyword: 标题关键词或关键词列表，None则使用配置

        Returns:
            窗口信息，未找到返回None
        """
        keywords = title_keyword or self.target_titles
        if isinstance(keywords, str):
            keywords = [keywords]

        if IS_WINDOWS and self._win32_available:
            return self._find_window_win32(keywords)
        else:
            return self._find_window_fallback(keywords)

    def _find_window_win32(self, keyword_list: List[str]) -> Optional[WindowInfo]:
        """使用 Windows API 查找窗口"""
        try:
            def callback(hwnd, results):
                if self._win32gui.IsWindowVisible(hwnd):
                    title = self._win32gui.GetWindowText(hwnd)
                    if any(k.lower() in title.lower() for k in keyword_list):
                        results.append((hwnd, title))

            results = []
            self._win32gui.EnumWindows(callback, results)

            if not results:
                logger.debug(f"未找到包含 {keyword_list} 的窗口")
                return None

            # 优先选择前台窗口
            hwnd, title = results[0]

            # 获取窗口信息
            rect = self._win32gui.GetWindowRect(hwnd)
            x, y, right, bottom = rect

            # 获取客户区大小
            client_rect = self._win32gui.GetClientRect(hwnd)
            client_w = client_rect[2] - client_rect[0]
            client_h = client_rect[3] - client_rect[1]

            # 检查是否激活
            is_active = (self._win32gui.GetForegroundWindow() == hwnd)

            window = WindowInfo(
                hwnd=hwnd,
                title=title,
                x=x, y=y,
                width=right - x,
                height=bottom - y,
                client_width=client_w,
                client_height=client_h,
                is_active=is_active,
                is_visible=True
            )

            logger.info(f"找到游戏窗口: {window}")
            return window

        except Exception as e:
            logger.error(f"查找窗口失败: {e}")
            return None

    def _find_window_fallback(self, keyword_list: List[str]) -> Optional[WindowInfo]:
        """备用方案：使用屏幕尺寸作为窗口"""
        try:
            import mss

            monitor = mss.mss().monitors[1]  # 主显示器
            width = monitor['width']
            height = monitor['height']
            title = keyword_list[0] if isinstance(keyword_list, list) and keyword_list else self.target_title

            window = WindowInfo(
                title=f"Screen({title})",
                x=monitor['left'],
                y=monitor['top'],
                width=width,
                height=height,
                client_width=width,
                client_height=height,
                is_active=True,
                is_visible=True
            )

            logger.info(f"使用屏幕作为窗口: {window}")
            return window

        except Exception as e:
            logger.error(f"获取屏幕信息失败: {e}")
            return None

    def get_window_info(self, force_refresh: bool = False) -> Optional[WindowInfo]:
        """
        获取窗口信息（带缓存）

        Args:
            force_refresh: 强制刷新

        Returns:
            窗口信息
        """
        current_time = time.time()

        # 检查缓存
        if (not force_refresh and
            self._cached_window is not None and
            current_time - self._cache_time < self._cache_duration):
            return self._cached_window

        # 查找窗口
        window = self.find_game_window()

        if window:
            self._cached_window = window
            self._cache_time = current_time

        return window

    def get_window_size(self) -> Tuple[int, int]:
        """
        获取窗口大小

        Returns:
            (width, height)
        """
        window = self.get_window_info()

        if window:
            return (window.client_width, window.client_height)

        # 从配置获取
        if self.config:
            width = self.config.get('window.win_width', self.BASE_WIDTH)
            height = self.config.get('window.win_height', self.BASE_HEIGHT)
            return (width, height)

        return (self.BASE_WIDTH, self.BASE_HEIGHT)

    def get_window_position(self) -> Tuple[int, int]:
        """
        获取窗口位置

        Returns:
            (x, y)
        """
        window = self.get_window_info()

        if window:
            return (window.x, window.y)

        return (0, 0)

    def is_game_running(self) -> bool:
        """检查游戏是否正在运行"""
        window = self.get_window_info(force_refresh=True)
        return window is not None

    def bring_to_front(self) -> bool:
        """将游戏窗口置于前台"""
        if IS_WINDOWS and self._win32_available:
            window = self.get_window_info()
            if window and window.hwnd:
                try:
                    self._win32gui.ShowWindow(window.hwnd, self._win32con.SW_RESTORE)
                    self._win32gui.SetForegroundWindow(window.hwnd)
                    time.sleep(0.3)
                    logger.info("窗口已置于前台")
                    return True
                except Exception as e:
                    logger.error(f"置前窗口失败: {e}")
        return False

    def get_scale_factors(self) -> Tuple[float, float]:
        """
        获取缩放因子（相对于基准分辨率）

        Returns:
            (scale_x, scale_y)
        """
        width, height = self.get_window_size()

        scale_x = width / self.BASE_WIDTH
        scale_y = height / self.BASE_HEIGHT

        return (scale_x, scale_y)

    def get_all_windows(self, keyword: str = None) -> List[WindowInfo]:
        """
        获取所有匹配的窗口

        Args:
            keyword: 标题关键词

        Returns:
            窗口信息列表
        """
        keywords = keyword or self.target_titles
        if isinstance(keywords, str):
            keywords = [keywords]
        windows = []

        if IS_WINDOWS and self._win32_available:
            try:
                def callback(hwnd, results):
                    if self._win32gui.IsWindowVisible(hwnd):
                        title = self._win32gui.GetWindowText(hwnd)
                        if any(k.lower() in title.lower() for k in keywords):
                            rect = self._win32gui.GetWindowRect(hwnd)
                            results.append(WindowInfo(
                                hwnd=hwnd,
                                title=title,
                                x=rect[0], y=rect[1],
                                width=rect[2] - rect[0],
                                height=rect[3] - rect[1],
                                is_visible=True
                            ))

                self._win32gui.EnumWindows(callback, windows)
            except Exception as e:
                logger.error(f"枚举窗口失败: {e}")

        return windows

    def is_process_running(self, process_names: List[str] = None) -> bool:
        """
        检查游戏进程是否在运行

        Args:
            process_names: 进程名列表（如 ['nzs.exe', 'NZClient.exe']）
                        None则使用配置或默认值

        Returns:
            是否有匹配进程在运行
        """
        if process_names is None:
            # 从配置获取或使用默认值
            if self.config:
                process_names = self.config.get('game.process_names', [])
            if not process_names:
                process_names = ['nzs.exe', 'NZClient.exe', 'NetSafe.exe',
                                 '逆战', 'nz_auto']

        found = []

        if IS_WINDOWS:
            found = self._check_processes_win32(process_names)
        elif IS_LINUX or IS_MACOS:
            found = self._check_processes_unix(process_names)

        if found:
            logger.info(f"检测到游戏进程: {found}")
            return True

        logger.debug(f"未检测到游戏进程 (搜索: {process_names})")
        return False

    def _check_processes_win32(self, process_names: List[str]) -> List[str]:
        """Windows 平台进程检测"""
        found = []
        try:
            import subprocess
            # 使用 tasklist 命令
            result = subprocess.run(
                ['tasklist', '/FI', 'STATUS eq RUNNING', '/FO', 'CSV', '/NH'],
                capture_output=True, text=True, timeout=5
            )
            output = result.stdout.lower()

            for name in process_names:
                name_lower = name.lower()
                # 去掉 .exe 后缀也匹配
                name_no_ext = name_lower.replace('.exe', '')
                if name_lower in output or name_no_ext in output:
                    found.append(name)

        except FileNotFoundError:
            # tasklist 不可用，尝试 psutil
            try:
                import psutil
                for proc in psutil.process_iter(['name']):
                    proc_name = proc.info['name'].lower()
                    for name in process_names:
                        if name.lower() in proc_name:
                            found.append(name)
            except ImportError:
                logger.warning("tasklist 和 psutil 均不可用")
        except Exception as e:
            logger.error(f"进程检测失败: {e}")

        return found

    def _check_processes_unix(self, process_names: List[str]) -> List[str]:
        """Linux/macOS 平台进程检测"""
        found = []
        try:
            import subprocess
            result = subprocess.run(
                ['ps', 'aux'], capture_output=True, text=True, timeout=5
            )
            output = result.stdout.lower()

            for name in process_names:
                if name.lower() in output:
                    found.append(name)

        except Exception as e:
            logger.error(f"进程检测失败: {e}")

        return found

    def get_game_pid(self) -> Optional[int]:
        """
        获取游戏进程PID

        Returns:
            PID 或 None
        """
        if IS_WINDOWS:
            try:
                import subprocess
                result = subprocess.run(
                    ['tasklist', '/FI', 'STATUS eq RUNNING', '/FO', 'CSV', '/NH'],
                    capture_output=True, text=True, timeout=5
                )
                for line in result.stdout.strip().split('\n'):
                    normalized = line.lower()
                    if any(name.lower() in normalized for name in self.process_names):
                        parts = line.strip('"').split('","')
                        if len(parts) >= 2:
                            try:
                                return int(parts[1])
                            except ValueError:
                                continue
            except Exception as e:
                logger.debug(f"获取游戏PID失败: {e}")

        return None


# 全局实例
_window_manager: Optional[WindowManager] = None


def get_window_manager(config_manager=None) -> WindowManager:
    """获取窗口管理器实例"""
    global _window_manager
    if _window_manager is None:
        _window_manager = WindowManager(config_manager)
    return _window_manager
