# -*- coding: utf-8 -*-
"""
防检测模块
提供人类行为模拟和反检测机制
"""

import time
import random
from typing import Tuple, Callable
import math
import logging

logger = logging.getLogger(__name__)


class HumanBehaviorSimulator:
    """
    人类行为模拟器
    用于模拟人类的操作行为，避免被检测为机器人
    """

    def __init__(self, config_manager=None):
        """
        初始化行为模拟器

        Args:
            config_manager: 配置管理器
        """
        self.config = config_manager

        # 从配置获取参数
        self.min_delay = 0.1
        self.max_delay = 0.3
        self.min_offset = 5
        self.max_offset = 15

        if config_manager:
            delay_range = config_manager.get('control.random_delay_range', [0.1, 0.3])
            offset_range = config_manager.get('control.random_offset_range', [5, 15])
            self.min_delay = delay_range[0]
            self.max_delay = delay_range[1]
            self.min_offset = offset_range[0]
            self.max_offset = offset_range[1]

        # 鼠标移动历史
        self._move_history = []

    def random_delay(self, base: float = 0.0) -> float:
        """
        生成随机延迟

        Args:
            base: 基础延迟

        Returns:
            总延迟时间（秒）
        """
        random_delay = random.uniform(self.min_delay, self.max_delay)
        return base + random_delay

    def random_offset(self, x: int, y: int) -> Tuple[int, int]:
        """
        添加随机偏移

        Args:
            x: X坐标
            y: Y坐标

        Returns:
            (新X, 新Y)
        """
        offset_x = random.randint(self.min_offset, self.max_offset)
        offset_y = random.randint(self.min_offset, self.max_offset)

        # 随机方向
        if random.random() > 0.5:
            offset_x = -offset_x
        if random.random() > 0.5:
            offset_y = -offset_y

        return (x + offset_x, y + offset_y)

    def bezier_curve_point(
        self,
        p0: Tuple[float, float],
        p1: Tuple[float, float],
        p2: Tuple[float, float],
        t: float
    ) -> Tuple[float, float]:
        """
        计算贝塞尔曲线上的一点

        Args:
            p0: 起点
            p1: 控制点
            p2: 终点
            t: 参数 [0, 1]

        Returns:
            (x, y) 坐标
        """
        # 二次贝塞尔曲线
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t ** 2 * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t ** 2 * p2[1]
        return (x, y)

    def get_human_mouse_path(
        self,
        start: Tuple[int, int],
        end: Tuple[int, int],
        steps: int = None
    ) -> list:
        """
        生成人类化的鼠标移动路径

        Args:
            start: 起点
            end: 终点
            steps: 步数，自动计算

        Returns:
            [(x, y), ...] 路径点列表
        """
        if steps is None:
            # 根据距离计算步数
            distance = math.sqrt((end[0] - start[0]) ** 2 + (end[1] - start[1]) ** 2)
            steps = max(5, min(int(distance / 20), 30))

        # 添加随机控制点偏移
        mid_x = (start[0] + end[0]) / 2
        mid_y = (start[1] + end[1]) / 2

        # 控制点稍微偏移中心
        control_offset_x = random.uniform(-50, 50)
        control_offset_y = random.uniform(-50, 50)
        control = (mid_x + control_offset_x, mid_y + control_offset_y)

        # 生成贝塞尔曲线点
        path = []
        for i in range(steps + 1):
            t = i / steps
            point = self.bezier_curve_point(start, control, end, t)
            # 添加轻微抖动
            jitter_x = random.uniform(-1, 1)
            jitter_y = random.uniform(-1, 1)
            path.append((int(point[0] + jitter_x), int(point[1] + jitter_y)))

        return path

    def human_click(
        self,
        click_func: Callable,
        x: int,
        y: int
    ) -> bool:
        """
        执行人类化的点击

        Args:
            click_func: 点击函数 (x, y) -> None
            x: X坐标
            y: Y坐标

        Returns:
            是否成功
        """
        # 添加延迟
        time.sleep(self.random_delay(0.1))

        # 添加偏移
        final_x, final_y = self.random_offset(x, y)

        # 执行点击
        try:
            click_func(final_x, final_y)
            return True
        except Exception as e:
            logger.error(f"点击失败: {e}")
            return False

    def human_double_click(
        self,
        click_func: Callable,
        x: int,
        y: int,
        interval: float = None
    ) -> bool:
        """
        执行人类化的双击

        Args:
            click_func: 点击函数
            x: X坐标
            y: Y坐标
            interval: 点击间隔

        Returns:
            是否成功
        """
        if interval is None:
            interval = random.uniform(0.08, 0.15)

        # 添加随机延迟
        time.sleep(self.random_delay(0.05))

        # 第一次点击（稍微偏移）
        x1, y1 = self.random_offset(x, y)
        click_func(x1, y1)

        # 短暂延迟
        time.sleep(interval)

        # 第二次点击（主目标位置）
        x2, y2 = self.random_offset(x, y)
        click_func(x2, y2)

        return True

    def human_drag(
        self,
        drag_func: Callable,
        start: Tuple[int, int],
        end: Tuple[int, int],
        duration: float = None
    ) -> bool:
        """
        执行人类化的拖拽

        Args:
            drag_func: 拖拽函数 (start_x, start_y, end_x, end_y, duration) -> None
            start: 起点
            end: 终点
            duration: 持续时间

        Returns:
            是否成功
        """
        if duration is None:
            duration = random.uniform(0.3, 0.8)

        # 添加随机延迟
        time.sleep(self.random_delay(0.1))

        # 添加偏移
        start_x, start_y = self.random_offset(*start)
        end_x, end_y = self.random_offset(*end)

        # 执行拖拽
        try:
            drag_func(start_x, start_y, end_x, end_y, duration)
            return True
        except Exception as e:
            logger.error(f"拖拽失败: {e}")
            return False

    def think_time(self, min_time: float = 0.5, max_time: float = 2.0) -> float:
        """
        模拟思考时间

        Args:
            min_time: 最小时间（秒）
            max_time: 最大时间（秒）

        Returns:
            思考时间（秒）
        """
        # 使用正态分布，产生更自然的延迟
        mean = (min_time + max_time) / 2
        std = (max_time - min_time) / 4

        think_time = random.gauss(mean, std)

        # 限制在范围内
        think_time = max(min_time, min(max_time, think_time))

        return think_time

    def random_action_delay(self) -> float:
        """
        生成随机操作间隔

        Returns:
            延迟时间（秒）
        """
        # 操作间隔使用长尾分布
        base_delay = random.expovariate(1.0)
        return min(base_delay, 5.0)  # 最大5秒


# 全局实例
_behavior_simulator = None


def get_behavior_simulator(config_manager=None) -> HumanBehaviorSimulator:
    """获取行为模拟器实例"""
    global _behavior_simulator
    if _behavior_simulator is None:
        _behavior_simulator = HumanBehaviorSimulator(config_manager)
    return _behavior_simulator
