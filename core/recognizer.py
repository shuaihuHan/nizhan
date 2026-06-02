# -*- coding: utf-8 -*-
"""
OpenCV 图像识别模块
使用模板匹配进行UI元素识别
"""

import cv2
import numpy as np
from pathlib import Path
from typing import List, Tuple, Optional, Union
import logging
import time

logger = logging.getLogger(__name__)


class ImageRecognizer:
    """图像识别器类"""

    def __init__(self, template_dir: str = None, config_manager=None):
        """
        初始化图像识别器

        Args:
            template_dir: 模板图片目录
            config_manager: 配置管理器实例
        """
        if template_dir is None:
            project_root = Path(__file__).parent.parent
            template_dir = project_root / "templates"

        self.template_dir = Path(template_dir)
        self.config = config_manager
        self._template_cache = {}
        self._debug_screenshot_count = 0

        # 从配置获取参数
        self.threshold = 0.8
        self.multi_scale_enabled = False
        self.scale_range = [0.9, 1.1]
        self.scale_steps = 5

        if self.config:
            self.threshold = self.config.get('recognition.template_matching_threshold', 0.8)
            self.multi_scale_enabled = self.config.get('recognition.multi_scale_match', False)
            self.scale_range = self.config.get('recognition.scale_range', [0.9, 1.1])
            self.scale_steps = self.config.get('recognition.scale_steps', 5)

    def load_template(self, template_name: str) -> Optional[np.ndarray]:
        """
        加载模板图片

        Args:
            template_name: 模板文件名

        Returns:
            模板图片数组，失败返回None
        """
        if template_name in self._template_cache:
            return self._template_cache[template_name]

        template_path = self.template_dir / template_name
        if not template_path.exists():
            # 尝试查找任何包含该名称的文件
            for ext in ['.png', '.jpg', '.jpeg', '.bmp']:
                potential_path = self.template_dir / f"{template_name}{ext}"
                if potential_path.exists():
                    template_path = potential_path
                    break

        if not template_path.exists():
            logger.warning(f"模板文件不存在: {template_name}")
            return None

        try:
            template = cv2.imread(str(template_path))
            if template is not None:
                self._template_cache[template_name] = template
                logger.debug(f"模板已加载: {template_name}")
            return template
        except Exception as e:
            logger.error(f"加载模板失败 {template_name}: {e}")
            return None

    def find_template(
        self,
        screenshot: np.ndarray,
        template_name: str,
        threshold: float = None,
        multi_scale: bool = None
    ) -> Optional[Tuple[int, int, int, int]]:
        """
        在截图中查找模板位置

        Args:
            screenshot: 截图数组
            template_name: 模板文件名
            threshold: 匹配阈值，覆盖默认值
            multi_scale: 是否使用多尺度匹配

        Returns:
            (x, y, width, height) 或 None
        """
        if threshold is None:
            threshold = self.threshold
        if multi_scale is None:
            multi_scale = self.multi_scale_enabled

        template = self.load_template(template_name)
        if template is None:
            return None

        if multi_scale:
            return self._multi_scale_match(screenshot, template, threshold)
        else:
            return self._single_scale_match(screenshot, template, threshold)

    def _single_scale_match(
        self,
        screenshot: np.ndarray,
        template: np.ndarray,
        threshold: float
    ) -> Optional[Tuple[int, int, int, int]]:
        """单尺度模板匹配"""
        try:
            result = cv2.matchTemplate(screenshot, template, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(result)

            if max_val >= threshold:
                h, w = template.shape[:2]
                logger.debug(f"模板匹配成功，相似度: {max_val:.3f}")
                return (max_loc[0], max_loc[1], w, h)
            else:
                logger.debug(f"模板匹配失败，相似度: {max_val:.3f} < {threshold}")
                return None
        except Exception as e:
            logger.error(f"模板匹配出错: {e}")
            return None

    def _multi_scale_match(
        self,
        screenshot: np.ndarray,
        template: np.ndarray,
        threshold: float
    ) -> Optional[Tuple[int, int, int, int]]:
        """多尺度模板匹配"""
        best_match = None
        best_val = 0

        h, w = template.shape[:2]

        scales = np.linspace(
            self.scale_range[0],
            self.scale_range[1],
            self.scale_steps
        )

        for scale in scales:
            # 缩放模板
            new_w = int(w * scale)
            new_h = int(h * scale)

            if new_w <= 0 or new_h <= 0:
                continue

            resized = cv2.resize(template, (new_w, new_h))

            try:
                result = cv2.matchTemplate(screenshot, resized, cv2.TM_CCOEFF_NORMED)
                _, max_val, _, max_loc = cv2.minMaxLoc(result)

                if max_val > best_val:
                    best_val = max_val
                    best_match = (max_loc[0], max_loc[1], new_w, new_h)
            except cv2.error:
                continue

        if best_val >= threshold and best_match is not None:
            logger.debug(f"多尺度匹配成功，相似度: {best_val:.3f}, 缩放: {best_match[2]/w:.2f}")
            return best_match
        else:
            logger.debug(f"多尺度匹配失败，最佳相似度: {best_val:.3f}")
            return None

    def find_all_templates(
        self,
        screenshot: np.ndarray,
        template_name: str,
        threshold: float = None
    ) -> List[Tuple[int, int, int, int]]:
        """
        查找所有匹配的模板位置

        Args:
            screenshot: 截图数组
            template_name: 模板文件名
            threshold: 匹配阈值

        Returns:
            [(x, y, w, h), ...] 所有匹配位置列表
        """
        if threshold is None:
            threshold = self.threshold

        template = self.load_template(template_name)
        if template is None:
            return []

        try:
            result = cv2.matchTemplate(screenshot, template, cv2.TM_CCOEFF_NORMED)
            h, w = template.shape[:2]

            locations = np.where(result >= threshold)
            matches = []

            for pt in zip(*locations[::-1]):
                matches.append((pt[0], pt[1], w, h))

            logger.debug(f"找到 {len(matches)} 个匹配位置")
            return matches
        except Exception as e:
            logger.error(f"批量模板匹配出错: {e}")
            return []

    def get_center(self, position: Tuple[int, int, int, int]) -> Tuple[int, int]:
        """
        获取匹配位置的中心点

        Args:
            position: (x, y, width, height)

        Returns:
            (center_x, center_y)
        """
        x, y, w, h = position
        return (x + w // 2, y + h // 2)

    def wait_for_template(
        self,
        get_screenshot_func,
        template_name: str,
        timeout: float = 10.0,
        check_interval: float = 0.5,
        threshold: float = None
    ) -> Optional[Tuple[int, int]]:
        """
        等待模板出现

        Args:
            get_screenshot_func: 获取截图的函数
            template_name: 模板文件名
            timeout: 超时时间（秒）
            check_interval: 检查间隔（秒）
            threshold: 匹配阈值

        Returns:
            中心点坐标 (x, y) 或 None
        """
        start_time = time.time()

        while time.time() - start_time < timeout:
            screenshot = get_screenshot_func()
            if screenshot is None:
                time.sleep(check_interval)
                continue

            position = self.find_template(screenshot, template_name, threshold)
            if position is not None:
                logger.info(f"找到模板: {template_name}")
                return self.get_center(position)

            time.sleep(check_interval)

        logger.warning(f"等待模板超时: {template_name}")
        return None

    def is_template_visible(
        self,
        screenshot: np.ndarray,
        template_name: str,
        threshold: float = None
    ) -> bool:
        """
        检查模板是否可见

        Args:
            screenshot: 截图数组
            template_name: 模板文件名
            threshold: 匹配阈值

        Returns:
            是否可见
        """
        return self.find_template(screenshot, template_name, threshold) is not None

    def save_debug_screenshot(
        self,
        screenshot: np.ndarray,
        name: str = None,
        position: Tuple[int, int, int, int] = None
    ) -> str:
        """
        保存调试截图

        Args:
            screenshot: 截图数组
            name: 文件名
            position: 匹配位置，用于绘制框

        Returns:
            保存的文件路径
        """
        debug_dir = Path("debug_screenshots")
        debug_dir.mkdir(exist_ok=True)

        self._debug_screenshot_count += 1
        if name is None:
            name = f"debug_{self._debug_screenshot_count}"

        filepath = debug_dir / f"{name}.png"

        debug_img = screenshot.copy()
        if position is not None:
            x, y, w, h = position
            cv2.rectangle(debug_img, (x, y), (x + w, y + h), (0, 255, 0), 2)

        cv2.imwrite(str(filepath), debug_img)
        logger.debug(f"调试截图已保存: {filepath}")

        return str(filepath)

    def clear_cache(self) -> None:
        """清除模板缓存"""
        self._template_cache.clear()
        logger.debug("模板缓存已清除")


# 全局识别器实例
_recognizer: Optional[ImageRecognizer] = None


def get_recognizer(config_manager=None) -> ImageRecognizer:
    """
    获取图像识别器实例

    Args:
        config_manager: 配置管理器实例

    Returns:
        ImageRecognizer实例
    """
    global _recognizer
    if _recognizer is None:
        _recognizer = ImageRecognizer(config_manager=config_manager)
    return _recognizer
