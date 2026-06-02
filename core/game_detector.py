# -*- coding: utf-8 -*-
"""
游戏检测模块
多维度交叉验证游戏是否真实存在并打开
"""

import time
import logging
from typing import Optional, Dict
from enum import Enum
from dataclasses import dataclass

logger = logging.getLogger(__name__)


class DetectionMethod(Enum):
    """检测方式"""
    PROCESS = "process"       # 进程检测
    WINDOW = "window"         # 窗口检测
    IMAGE = "image"           # 图像指纹验证
    TITLE = "title"           # 标题匹配


@dataclass
class DetectionResult:
    """检测结果"""
    is_running: bool                  # 游戏是否在运行
    confidence: float               # 置信度 (0.0 - 1.0)
    details: Dict[str, bool]         # 各维度检测结果
    method: str = ""                 # 最终判断依据
    window_title: str = ""          # 检测到的窗口标题
    pid: int = 0                    # 进程PID
    window_size: tuple = (0, 0)     # 窗口大小

    def __repr__(self):
        return (f"DetectionResult(running={self.is_running}, "
                f"conf={self.confidence:.2f}, method={self.method})")


class GameDetector:
    """
    游戏检测器
    通过多维度交叉验证判断游戏是否真实存在并打开
    """

    def __init__(self, window_manager=None, screenshot=None, config_manager=None):
        """
        初始化游戏检测器

        Args:
            window_manager: 窗口管理器
            screenshot: 截图器
            config_manager: 配置管理器
        """
        self.wm = window_manager
        self.screenshot = screenshot
        self.config = config_manager

        # 检测权重（置信度计算用）
        self.weights = {
            DetectionMethod.PROCESS: 0.3,
            DetectionMethod.WINDOW: 0.3,
            DetectionMethod.IMAGE: 0.25,
            DetectionMethod.TITLE: 0.15,
        }

        # 图像指纹阈值
        self.image_confidence_threshold = 0.4

        # 缓存
        self._last_result: Optional[DetectionResult] = None
        self._last_check_time = 0
        self._cache_duration = 2.0  # 缓存2秒

    def detect(self, force: bool = False) -> DetectionResult:
        """
        执行游戏检测（多维度交叉验证）

        Args:
            force: 强制检测，忽略缓存

        Returns:
            DetectionResult
        """
        # 检查缓存
        if not force and self._last_result is not None:
            if time.time() - self._last_check_time < self._cache_duration:
                return self._last_result

        logger.debug("开始多维度游戏检测...")

        # 1. 进程检测
        process_ok = self._detect_by_process()

        # 2. 窗口检测
        window_ok, window_info = self._detect_by_window()

        # 3. 图像指纹验证
        image_ok, image_conf = self._detect_by_image()

        # 4. 标题匹配
        title_ok = self._detect_by_title()

        # 汇总结果
        details = {
            'process': process_ok,
            'window': window_ok,
            'image': image_ok,
            'title': title_ok,
        }

        # 计算加权置信度
        confidence = 0.0
        for method, ok in details.items():
            if ok:
                confidence += self.weights.get(DetectionMethod(method), 0.25)

        # 判断最终结果
        # 至少2个维度通过，或进程+窗口同时通过
        pass_count = sum(1 for v in details.values() if v)
        is_running = False
        method = ""

        if pass_count >= 3:
            is_running = True
            method = "多维度确认"
        elif pass_count >= 2:
            is_running = True
            method = "双维度确认"
        elif process_ok and window_ok:
            is_running = True
            method = "进程+窗口"
        elif process_ok and confidence >= 0.3:
            is_running = True
            method = "进程+置信度"
        elif window_ok and image_ok:
            is_running = True
            method = "窗口+图像"
        elif confidence >= 0.5:
            is_running = True
            method = "高置信度"

        # 获取附加信息
        window_title = ""
        pid = 0
        window_size = (0, 0)

        if window_info:
            window_title = window_info.title
            window_size = (window_info.width, window_info.height)

        if self.wm:
            pid = self.wm.get_game_pid() or 0

        result = DetectionResult(
            is_running=is_running,
            confidence=confidence,
            details=details,
            method=method,
            window_title=window_title,
            pid=pid,
            window_size=window_size
        )

        # 更新缓存
        self._last_result = result
        self._last_check_time = time.time()

        if is_running:
            logger.info(f"游戏检测: 运行中 (置信度={confidence:.2f}, "
                        f"方式={method}, 窗口={window_title})")
        else:
            logger.debug(f"游戏检测: 未运行 (置信度={confidence:.2f}, "
                         f"通过={pass_count}/4)")

        return result

    def _detect_by_process(self) -> bool:
        """进程维度检测"""
        if self.wm is None:
            return False

        try:
            return self.wm.is_process_running()
        except Exception as e:
            logger.error(f"进程检测异常: {e}")
            return False

    def _detect_by_window(self) -> tuple:
        """
        窗口维度检测

        Returns:
            (是否检测到, WindowInfo 或 None)
        """
        if self.wm is None:
            return (False, None)

        try:
            window = self.wm.find_game_window()
            if window is not None:
                return (True, window)
        except Exception as e:
            logger.error(f"窗口检测异常: {e}")

        return (False, None)

    def _detect_by_image(self) -> tuple:
        """
        图像指纹维度检测
        通过截图分析判断是否是游戏画面

        Returns:
            (是否是游戏画面, 置信度)
        """
        if self.screenshot is None:
            return (False, 0.0)

        try:
            img = None
            if self.wm is not None:
                window_info = self.wm.get_window_info(force_refresh=True)
                if window_info and window_info.hwnd:
                    img = self.screenshot.capture_window(window_info.hwnd)

            if img is None:
                img = self.screenshot.capture_screen()
            if img is None:
                return (False, 0.0)

            import cv2
            import numpy as np

            h, w = img.shape[:2]

            # 特征1: 游戏UI蓝色占比
            hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
            lower_blue = np.array([90, 50, 50])
            upper_blue = np.array([130, 255, 255])
            blue_mask = cv2.inRange(hsv, lower_blue, upper_blue)
            blue_ratio = np.sum(blue_mask > 0) / (h * w)

            # 特征2: 深色背景占比
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            dark_ratio = np.sum(gray < 60) / (h * w)

            # 特征3: 边缘密度（游戏画面通常有丰富细节）
            edges = cv2.Canny(gray, 50, 150)
            edge_ratio = np.sum(edges > 0) / (h * w)

            # 特征4: 颜色丰富度（游戏画面颜色丰富）
            # 将图像分成小块计算颜色方差
            block_var = self._calculate_color_variance(img)

            # 综合评分
            score = 0.0

            # 蓝色UI特征 (权重0.3)
            if blue_ratio > 0.005:
                score += 0.3 * min(blue_ratio / 0.02, 1.0)

            # 深色背景 (权重0.25)
            if dark_ratio > 0.2:
                score += 0.25 * min(dark_ratio / 0.4, 1.0)

            # 边缘密度 (权重0.25)
            if 0.02 < edge_ratio < 0.15:
                score += 0.25 * min(edge_ratio / 0.08, 1.0)

            # 橙色/能量特效 (权重0.1)
            lower_orange = np.array([10, 120, 120])
            upper_orange = np.array([30, 255, 255])
            orange_mask = cv2.inRange(hsv, lower_orange, upper_orange)
            orange_ratio = np.sum(orange_mask > 0) / (h * w)
            if orange_ratio > 0.005:
                score += 0.1 * min(orange_ratio / 0.04, 1.0)

            # 颜色丰富度 (权重0.2)
            if block_var > 500:
                score += 0.2 * min(block_var / 2000, 1.0)

            is_game = score >= self.image_confidence_threshold

            logger.debug(f"图像指纹: score={score:.3f}, "
                         f"blue={blue_ratio:.4f}, dark={dark_ratio:.4f}, "
                         f"edge={edge_ratio:.4f}, var={block_var:.1f}")

            return (is_game, score)

        except Exception as e:
            logger.error(f"图像检测异常: {e}")
            return (False, 0.0)

    def _calculate_color_variance(self, img) -> float:
        """计算图像颜色方差（衡量画面丰富度）"""
        import cv2
        import numpy as np

        h, w = img.shape[:2]
        # 将图像分成 4x4 块
        block_h = h // 4
        block_w = w // 4

        variances = []
        for i in range(4):
            for j in range(4):
                block = img[i*block_h:(i+1)*block_h, j*block_w:(j+1)*block_w]
                if block.size > 0:
                    var = np.var(block.astype(float))
                    variances.append(var)

        return float(np.mean(variances)) if variances else 0

    def _detect_by_title(self) -> bool:
        """标题维度检测"""
        if self.wm is None:
            return False

        try:
            windows = self.wm.get_all_windows()
            return len(windows) > 0
        except Exception as e:
            logger.error(f"标题检测异常: {e}")
            return False

    def wait_for_game(
        self,
        timeout: float = 60.0,
        check_interval: float = 3.0,
        callback=None
    ) -> bool:
        """
        等待游戏启动

        Args:
            timeout: 超时时间（秒）
            check_interval: 检查间隔
            callback: 每次检测后的回调

        Returns:
            是否检测到游戏
        """
        logger.info(f"等待游戏启动 (超时={timeout}s)...")

        start_time = time.time()

        while time.time() - start_time < timeout:
            result = self.detect(force=True)

            if callback:
                callback(result)

            if result.is_running:
                logger.info(f"游戏已启动! (耗时={time.time()-start_time:.1f}s, "
                            f"方式={result.method})")
                return True

            time.sleep(check_interval)

        logger.warning(f"等待游戏启动超时 ({timeout}s)")
        return False

    def wait_for_game_close(
        self,
        timeout: float = 300.0,
        check_interval: float = 5.0
    ) -> bool:
        """
        等待游戏关闭

        Args:
            timeout: 超时时间
            check_interval: 检查间隔

        Returns:
            游戏是否已关闭
        """
        logger.info("等待游戏关闭...")

        start_time = time.time()

        while time.time() - start_time < timeout:
            result = self.detect(force=True)

            if not result.is_running:
                logger.info(f"游戏已关闭 (耗时={time.time()-start_time:.1f}s)")
                return True

            time.sleep(check_interval)

        logger.warning(f"等待游戏关闭超时 ({timeout}s)")
        return False

    def get_last_result(self) -> Optional[DetectionResult]:
        """获取上次检测结果"""
        return self._last_result

    def get_detection_summary(self) -> Dict:
        """获取检测摘要"""
        result = self._last_result
        if result is None:
            return {'status': '未检测'}

        return {
            'status': '运行中' if result.is_running else '未运行',
            'confidence': round(result.confidence, 3),
            'method': result.method,
            'window_title': result.window_title,
            'pid': result.pid,
            'window_size': result.window_size,
            'details': result.details,
        }


# 全局实例
_game_detector: Optional[GameDetector] = None


def get_game_detector(
    window_manager=None,
    screenshot=None,
    config_manager=None
) -> GameDetector:
    """获取游戏检测器实例"""
    global _game_detector
    if _game_detector is None:
        _game_detector = GameDetector(window_manager, screenshot, config_manager)
    return _game_detector
