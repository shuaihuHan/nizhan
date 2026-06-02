# -*- coding: utf-8 -*-
"""
坐标缩放模块
自动将基准分辨率坐标缩放到实际窗口大小
"""

import logging
from typing import Tuple, List, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class ScaledCoord:
    """缩放后的坐标"""
    x: int
    y: int
    scale_x: float
    scale_y: float

    def as_tuple(self) -> Tuple[int, int]:
        return (self.x, self.y)


class CoordinateScaler:
    """坐标缩放器"""

    # 基准分辨率
    BASE_WIDTH = 1920
    BASE_HEIGHT = 1080

    def __init__(self, window_manager=None):
        """
        初始化坐标缩放器

        Args:
            window_manager: 窗口管理器
        """
        self.window_manager = window_manager
        self._current_scale_x = 1.0
        self._current_scale_y = 1.0
        self._update_scale()

    def _update_scale(self) -> None:
        """更新缩放因子"""
        if self.window_manager:
            sx, sy = self.window_manager.get_scale_factors()
            self._current_scale_x = sx
            self._current_scale_y = sy

    @property
    def scale_x(self) -> float:
        """X轴缩放因子"""
        return self._current_scale_x

    @property
    def scale_y(self) -> float:
        """Y轴缩放因子"""
        return self._current_scale_y

    def refresh(self) -> None:
        """刷新缩放因子"""
        self._update_scale()
        logger.debug(f"缩放因子已刷新: {self._current_scale_x:.3f} x {self._current_scale_y:.3f}")

    def scale_point(
        self,
        x: int,
        y: int,
        base_width: int = None,
        base_height: int = None
    ) -> Tuple[int, int]:
        """
        缩放单个坐标点

        Args:
            x: 基准X坐标
            y: 基准Y坐标
            base_width: 基准宽度，None则使用默认
            base_height: 基准高度，None则使用默认

        Returns:
            缩放后的 (x, y)
        """
        if base_width is None:
            base_width = self.BASE_WIDTH
        if base_height is None:
            base_height = self.BASE_HEIGHT

        # 计算相对于基准的缩放
        scaled_x = int(x * self._current_scale_x)
        scaled_y = int(y * self._current_scale_y)

        return (scaled_x, scaled_y)

    def scale_point_with_offset(
        self,
        x: int,
        y: int,
        offset_x: int = 0,
        offset_y: int = 0
    ) -> Tuple[int, int]:
        """
        缩放坐标并添加窗口偏移

        Args:
            x: 基准X坐标
            y: 基准Y坐标
            offset_x: 窗口X偏移
            offset_y: 窗口Y偏移

        Returns:
            缩放并偏移后的 (x, y)
        """
        scaled_x, scaled_y = self.scale_point(x, y)
        return (scaled_x + offset_x, scaled_y + offset_y)

    def scale_rect(
        self,
        x: int,
        y: int,
        width: int,
        height: int
    ) -> Tuple[int, int, int, int]:
        """
        缩放矩形区域

        Args:
            x: 左上角X
            y: 左上角Y
            width: 宽度
            height: 高度

        Returns:
            (x, y, width, height)
        """
        scaled_x = int(x * self._current_scale_x)
        scaled_y = int(y * self._current_scale_y)
        scaled_w = int(width * self._current_scale_x)
        scaled_h = int(height * self._current_scale_y)

        return (scaled_x, scaled_y, scaled_w, scaled_h)

    def scale_points(self, points: List[Tuple[int, int]]) -> List[Tuple[int, int]]:
        """
        批量缩放坐标点

        Args:
            points: [(x, y), ...]

        Returns:
            缩放后的坐标列表
        """
        return [self.scale_point(x, y) for x, y in points]

    def unscale_point(self, x: int, y: int) -> Tuple[int, int]:
        """
        反向缩放（从实际坐标转为基准坐标）

        Args:
            x: 实际X坐标
            y: 实际Y坐标

        Returns:
            基准 (x, y)
        """
        if self._current_scale_x == 0 or self._current_scale_y == 0:
            return (x, y)

        base_x = int(x / self._current_scale_x)
        base_y = int(y / self._current_scale_y)

        return (base_x, base_y)

    def get_scaled_coord(self, x: int, y: int) -> ScaledCoord:
        """
        获取带缩放信息的坐标

        Args:
            x: 基准X
            y: 基准Y

        Returns:
            ScaledCoord 对象
        """
        sx, sy = self.scale_point(x, y)
        return ScaledCoord(
            x=sx, y=sy,
            scale_x=self._current_scale_x,
            scale_y=self._current_scale_y
        )

    def is_same_resolution(self) -> bool:
        """检查是否与基准分辨率相同"""
        return (
            abs(self._current_scale_x - 1.0) < 0.01 and
            abs(self._current_scale_y - 1.0) < 0.01
        )

    def get_resolution_info(self) -> dict:
        """获取分辨率信息"""
        actual_width, actual_height = (0, 0)
        if self.window_manager:
            actual_width, actual_height = self.window_manager.get_window_size()

        return {
            'base_resolution': f"{self.BASE_WIDTH}x{self.BASE_HEIGHT}",
            'actual_resolution': f"{actual_width}x{actual_height}",
            'scale_x': round(self._current_scale_x, 4),
            'scale_y': round(self._current_scale_y, 4),
            'needs_scaling': not self.is_same_resolution(),
        }


# 全局实例
_coord_scaler: Optional[CoordinateScaler] = None


def get_coord_scaler(window_manager=None) -> CoordinateScaler:
    """获取坐标缩放器实例"""
    global _coord_scaler
    if _coord_scaler is None:
        _coord_scaler = CoordinateScaler(window_manager)
    return _coord_scaler
