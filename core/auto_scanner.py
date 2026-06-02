# -*- coding: utf-8 -*-
"""
自动扫描模块
无需模板图片，自动扫描游戏内容
使用颜色检测、边缘检测、形状识别等方法
"""

import cv2
import numpy as np
from typing import List, Tuple, Optional, Dict, Any
from enum import Enum
import logging
import time

logger = logging.getLogger(__name__)


class GameState(Enum):
    """游戏状态枚举"""
    UNKNOWN = "unknown"
    NOT_RUNNING = "not_running"       # 游戏未运行
    MAIN_MENU = "main_menu"           # 主菜单
    MAP_SELECT = "map_select"          # 地图选择
    IN_BATTLE = "in_battle"           # 战斗中
    PREPARING = "preparing"           # 准备阶段
    BATTLE_ENDED = "battle_ended"     # 战斗结束
    RESULT_SCREEN = "result_screen"   # 结算界面


class MapElement:
    """地图元素"""

    def __init__(
        self,
        element_type: str,
        position: Tuple[int, int],
        size: Tuple[int, int],
        confidence: float,
        extra_info: Dict = None
    ):
        self.type = element_type
        self.position = position  # (x, y)
        self.size = size          # (width, height)
        self.confidence = confidence
        self.extra_info = extra_info or {}

    def __repr__(self):
        return f"MapElement({self.type}, pos={self.position}, conf={self.confidence:.2f})"


class AutoScanner:
    """自动扫描器 - 无需模板图片"""

    # 游戏界面颜色特征（可根据实际游戏调整）
    GAME_COLOR_FEATURES = {
        # 游戏主色调
        'game_primary_color': (50, 100, 150),    # 蓝色调
        'game_secondary_color': (200, 150, 50),  # 金色/橙色
        'ui_background': (30, 30, 40),           # 深色背景
        'button_color': (100, 180, 255),         # 按钮蓝色
        'health_bar_green': (0, 200, 0),         # 生命条绿色
        'health_bar_red': (200, 0, 0),           # 生命条红色
        'enemy_color': (255, 100, 100),          # 敌人红色标记
        'turret_slot_color': (150, 150, 200),    # 炮塔槽位
    }

    def __init__(self, config_manager=None):
        """
        初始化自动扫描器

        Args:
            config_manager: 配置管理器
        """
        self.config = config_manager
        self._last_scan_time = 0
        self._cached_state = GameState.UNKNOWN
        self._cached_elements: List[MapElement] = []

        # 扫描参数
        self.scan_interval = 0.5
        self.color_tolerance = 30  # 颜色匹配容差

        if config_manager:
            self.scan_interval = config_manager.get('game.check_interval', 0.5)

    def scan_game_state(self, screenshot: np.ndarray) -> GameState:
        """
        自动扫描识别游戏状态

        Args:
            screenshot: 游戏截图

        Returns:
            游戏状态
        """
        if screenshot is None:
            return GameState.NOT_RUNNING

        try:
            # 1. 检测是否是游戏界面
            if not self._is_game_screen(screenshot):
                return GameState.NOT_RUNNING

            # 2. 检测主菜单特征
            if self._detect_main_menu(screenshot):
                return GameState.MAIN_MENU

            # 3. 检测地图选择界面
            if self._detect_map_select(screenshot):
                return GameState.MAP_SELECT

            # 4. 检测战斗结束/结算界面
            if self._detect_result_screen(screenshot):
                return GameState.RESULT_SCREEN

            # 5. 检测准备阶段（有炮塔菜单但无敌人）
            if self._detect_preparing_phase(screenshot):
                return GameState.PREPARING

            # 6. 检测战斗中（有敌人、生命条等）
            if self._detect_in_battle(screenshot):
                return GameState.IN_BATTLE

            return GameState.UNKNOWN

        except Exception as e:
            logger.error(f"扫描游戏状态失败: {e}")
            return GameState.UNKNOWN

    def _is_game_screen(self, screenshot: np.ndarray) -> bool:
        """检测是否是游戏界面"""
        # 方法1: 检测游戏主色调占比
        h, w = screenshot.shape[:2]

        # 转换为HSV便于颜色检测
        hsv = cv2.cvtColor(screenshot, cv2.COLOR_BGR2HSV)

        # 检测游戏特有的颜色范围
        # 蓝色范围 (游戏UI常见)
        lower_blue = np.array([100, 50, 50])
        upper_blue = np.array([130, 255, 255])
        blue_mask = cv2.inRange(hsv, lower_blue, upper_blue)
        blue_ratio = np.sum(blue_mask > 0) / (h * w)

        # 检测深色背景（游戏常见）
        gray = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)
        dark_ratio = np.sum(gray < 50) / (h * w)

        # 游戏界面特征：有一定比例的UI颜色和深色背景
        is_game = blue_ratio > 0.01 or dark_ratio > 0.3

        logger.debug(f"游戏界面检测: 蓝色占比={blue_ratio:.3f}, 深色占比={dark_ratio:.3f}, 结果={is_game}")

        return is_game

    def _detect_main_menu(self, screenshot: np.ndarray) -> bool:
        """检测主菜单界面"""
        # 主菜单特征：
        # 1. 大面积深色背景
        # 2. 中央有明显的按钮区域
        # 3. 边缘检测发现大矩形区域

        h, w = screenshot.shape[:2]
        gray = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)

        # 检测深色背景占比
        dark_ratio = np.sum(gray < 80) / (h * w)

        # 检测中央区域的亮度变化（按钮特征）
        center_region = screenshot[h//3:2*h//3, w//3:2*w//3]
        center_gray = cv2.cvtColor(center_region, cv2.COLOR_BGR2GRAY)
        center_variance = np.var(center_gray)

        # 边缘检测
        edges = cv2.Canny(gray, 50, 150)
        edge_density = np.sum(edges > 0) / (h * w)

        # 主菜单判断：深色背景 + 中央有按钮 + 边缘密度适中
        is_main_menu = (
            dark_ratio > 0.5 and
            center_variance > 500 and
            edge_density < 0.1
        )

        logger.debug(f"主菜单检测: 深色占比={dark_ratio:.3f}, 中央方差={center_variance:.1f}, 边缘密度={edge_density:.3f}")

        return is_main_menu

    def _detect_map_select(self, screenshot: np.ndarray) -> bool:
        """检测地图选择界面"""
        # 地图选择特征：
        # 1. 多个小矩形区域（地图卡片）
        # 2. 有明显的网格状布局

        gray = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)

        # 检测矩形轮廓
        edges = cv2.Canny(gray, 50, 150)
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        # 统计中等大小的矩形数量（地图卡片）
        card_count = 0
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            # 地图卡片大小范围
            if 100 < w < 300 and 100 < h < 200:
                card_count += 1

        # 地图选择界面判断：有多个地图卡片
        is_map_select = card_count >= 3

        logger.debug(f"地图选择检测: 地图卡片数量={card_count}")

        return is_map_select

    def _detect_result_screen(self, screenshot: np.ndarray) -> bool:
        """检测结算界面"""
        h, w = screenshot.shape[:2]

        # 结算界面特征：
        # 1. 中央有大面积的高亮区域（结算框）
        # 2. 有明显的"胜利"或"失败"颜色特征

        # 检测中央区域亮度
        center = screenshot[h//3:2*h//3, w//3:2*w//3]
        center_gray = cv2.cvtColor(center, cv2.COLOR_BGR2GRAY)
        avg_brightness = np.mean(center_gray)

        # 检测金色/黄色（胜利特征）
        hsv = cv2.cvtColor(screenshot, cv2.COLOR_BGR2HSV)
        lower_gold = np.array([20, 100, 100])
        upper_gold = np.array([40, 255, 255])
        gold_mask = cv2.inRange(hsv, lower_gold, upper_gold)
        gold_ratio = np.sum(gold_mask > 0) / (h * w)

        # 检测红色（失败特征）
        lower_red = np.array([0, 100, 100])
        upper_red = np.array([10, 255, 255])
        red_mask = cv2.inRange(hsv, lower_red, upper_red)
        red_ratio = np.sum(red_mask > 0) / (h * w)

        # 结算界面判断：中央亮度高 + 有金色或红色
        is_result = (
            avg_brightness > 100 or
            gold_ratio > 0.02 or
            red_ratio > 0.02
        )

        logger.debug(f"结算界面检测: 中央亮度={avg_brightness:.1f}, 金色占比={gold_ratio:.3f}, 红色占比={red_ratio:.3f}")

        return is_result

    def _detect_preparing_phase(self, screenshot: np.ndarray) -> bool:
        """检测准备阶段"""
        # 准备阶段特征：
        # 1. 有炮塔菜单/UI
        # 2. 没有敌人
        # 3. 有"开始"按钮特征

        # 检测炮塔菜单区域（通常在左侧或底部）
        h, w = screenshot.shape[:2]
        hsv = cv2.cvtColor(screenshot, cv2.COLOR_BGR2HSV)

        # 检测UI按钮颜色
        lower_ui = np.array([90, 50, 100])
        upper_ui = np.array([130, 255, 255])
        ui_mask = cv2.inRange(hsv, lower_ui, upper_ui)

        # 左侧区域检测（炮塔菜单常见位置）
        left_region = ui_mask[:, :w//4]
        left_ui_ratio = np.sum(left_region > 0) / (h * w//4)

        # 底部区域检测
        bottom_region = ui_mask[3*h//4:, :]
        bottom_ui_ratio = np.sum(bottom_region > 0) / (h//4 * w)

        # 检测是否有敌人（红色标记）
        enemy_detected = self._detect_enemies(screenshot)
        has_enemies = len(enemy_detected) > 0

        # 准备阶段判断：有UI但无敌人
        is_preparing = (
            (left_ui_ratio > 0.05 or bottom_ui_ratio > 0.05) and
            not has_enemies
        )

        logger.debug(f"准备阶段检测: 左侧UI占比={left_ui_ratio:.3f}, 底部UI占比={bottom_ui_ratio:.3f}, 有敌人={has_enemies}")

        return is_preparing

    def _detect_in_battle(self, screenshot: np.ndarray) -> bool:
        """检测战斗中状态"""
        # 战斗中特征：
        # 1. 有敌人标记
        # 2. 有生命条
        # 3. 有技能按钮

        enemies = self._detect_enemies(screenshot)
        health_bars = self._detect_health_bars(screenshot)
        skill_buttons = self._detect_skill_buttons(screenshot)

        # 战斗中判断：有敌人或有生命条变化
        is_battle = len(enemies) > 0 or len(health_bars) > 0

        logger.debug(f"战斗检测: 敌人={len(enemies)}, 生命条={len(health_bars)}, 技能按钮={len(skill_buttons)}")

        return is_battle

    def scan_map_content(self, screenshot: np.ndarray) -> List[MapElement]:
        """
        自动扫描地图内容

        Args:
            screenshot: 游戏截图

        Returns:
            地图元素列表
        """
        elements = []

        if screenshot is None:
            return elements

        try:
            # 扫描敌人
            enemies = self._detect_enemies(screenshot)
            for pos, size, conf in enemies:
                elements.append(MapElement('enemy', pos, size, conf))

            # 扫描炮塔槽位
            slots = self._detect_turret_slots(screenshot)
            for pos, size, conf in slots:
                elements.append(MapElement('turret_slot', pos, size, conf))

            # 扫描已放置的炮塔
            turrets = self._detect_placed_turrets(screenshot)
            for pos, size, conf, turret_type in turrets:
                elements.append(MapElement(
                    'placed_turret', pos, size, conf,
                    {'turret_type': turret_type}
                ))

            # 扫描可建造区域
            buildable = self._detect_buildable_areas(screenshot)
            for pos, size, conf in buildable:
                elements.append(MapElement('buildable_area', pos, size, conf))

            # 扫描Boss
            bosses = self._detect_boss(screenshot)
            for pos, size, conf in bosses:
                elements.append(MapElement('boss', pos, size, conf))

            # 扫描敌人出生点
            spawns = self._detect_spawn_points(screenshot)
            for pos, size, conf in spawns:
                elements.append(MapElement('spawn_point', pos, size, conf))

            logger.info(f"地图扫描完成: {len(elements)} 个元素")

        except Exception as e:
            logger.error(f"地图扫描失败: {e}")

        return elements

    def _detect_enemies(self, screenshot: np.ndarray) -> List[Tuple[Tuple[int, int], Tuple[int, int], float]]:
        """
        检测敌人位置

        Returns:
            [(position, size, confidence), ...]
        """
        enemies = []
        h, w = screenshot.shape[:2]

        # 方法1: 颜色检测（敌人通常有红色标记）
        hsv = cv2.cvtColor(screenshot, cv2.COLOR_BGR2HSV)

        # 红色范围
        lower_red1 = np.array([0, 100, 100])
        upper_red1 = np.array([10, 255, 255])
        lower_red2 = np.array([160, 100, 100])
        upper_red2 = np.array([180, 255, 255])

        red_mask1 = cv2.inRange(hsv, lower_red1, upper_red1)
        red_mask2 = cv2.inRange(hsv, lower_red2, upper_red2)
        red_mask = cv2.bitwise_or(red_mask1, red_mask2)

        # 方法2: 运动检测（如果有连续帧）
        # 这里使用轮廓检测

        # 形态学操作增强
        kernel = np.ones((5, 5), np.uint8)
        red_mask = cv2.morphologyEx(red_mask, cv2.MORPH_OPEN, kernel)
        red_mask = cv2.morphologyEx(red_mask, cv2.MORPH_CLOSE, kernel)

        # 查找轮廓
        contours, _ = cv2.findContours(red_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        for contour in contours:
            area = cv2.contourArea(contour)
            if area > 100:  # 过滤小噪点
                x, y, w, h = cv2.boundingRect(contour)
                # 敌人大小范围
                if 10 < w < 100 and 10 < h < 100:
                    confidence = min(area / 1000, 1.0)
                    enemies.append(((x + w//2, y + h//2), (w, h), confidence))

        logger.debug(f"检测到 {len(enemies)} 个敌人")

        return enemies

    def _detect_turret_slots(self, screenshot: np.ndarray) -> List[Tuple[Tuple[int, int], Tuple[int, int], float]]:
        """
        检测炮塔槽位

        Returns:
            [(position, size, confidence), ...]
        """
        slots = []
        gray = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)

        # 炮塔槽位特征：圆形或方形，有边框
        # 使用边缘检测
        edges = cv2.Canny(gray, 30, 100)

        # 查找轮廓
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        for contour in contours:
            area = cv2.contourArea(contour)
            perimeter = cv2.arcLength(contour, True)

            # 圆形检测
            circularity = 4 * np.pi * area / (perimeter ** 2) if perimeter > 0 else 0

            x, y, w, h = cv2.boundingRect(contour)

            # 炮塔槽位大小和形状判断
            if 30 < w < 80 and 30 < h < 80:
                # 接近圆形或方形
                if circularity > 0.7 or (0.8 < w/h < 1.2):
                    confidence = circularity if circularity > 0.5 else 0.5
                    slots.append(((x + w//2, y + h//2), (w, h), confidence))

        logger.debug(f"检测到 {len(slots)} 个炮塔槽位")

        return slots

    def _detect_placed_turrets(self, screenshot: np.ndarray) -> List[Tuple[Tuple[int, int], Tuple[int, int], float, str]]:
        """
        检测已放置的炮塔

        Returns:
            [(position, size, confidence, turret_type), ...]
        """
        turrets = []
        hsv = cv2.cvtColor(screenshot, cv2.COLOR_BGR2HSV)

        # 不同炮塔类型的颜色特征
        turret_colors = {
            'laser': ([90, 100, 100], [110, 255, 255]),      # 蓝色 - 激光
            'missile': ([0, 100, 100], [20, 255, 255]),      # 红色/橙色 - 导弹
            'flame': ([15, 100, 100], [35, 255, 255]),       # 黄色/橙色 - 火焰
            'lightning': ([130, 100, 100], [150, 255, 255]), # 紫色 - 闪电
            'frost': ([80, 50, 150], [100, 150, 255]),       # 浅蓝 - 冰霜
        }

        for turret_type, (lower, upper) in turret_colors.items():
            lower = np.array(lower)
            upper = np.array(upper)
            mask = cv2.inRange(hsv, lower, upper)

            # 形态学操作
            kernel = np.ones((3, 3), np.uint8)
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            for contour in contours:
                area = cv2.contourArea(contour)
                if area > 200:
                    x, y, w, h = cv2.boundingRect(contour)
                    if 20 < w < 60 and 20 < h < 60:
                        confidence = min(area / 500, 1.0)
                        turrets.append(((x + w//2, y + h//2), (w, h), confidence, turret_type))

        logger.debug(f"检测到 {len(turrets)} 个已放置炮塔")

        return turrets

    def _detect_buildable_areas(self, screenshot: np.ndarray) -> List[Tuple[Tuple[int, int], Tuple[int, int], float]]:
        """
        检测可建造区域

        Returns:
            [(position, size, confidence), ...]
        """
        areas = []
        gray = cv2.cvtColor(screenshot, cv2.COLOR_BGR2GRAY)

        # 可建造区域特征：亮度适中，有边框
        # 使用自适应阈值
        thresh = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY, 11, 2
        )

        # 查找轮廓
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            area = w * h

            # 可建造区域大小判断
            if 50 < w < 150 and 50 < h < 150:
                # 检查区域内的平均亮度
                region = gray[y:y+h, x:x+w]
                avg_brightness = np.mean(region)

                # 可建造区域亮度适中
                if 80 < avg_brightness < 180:
                    confidence = 0.6
                    areas.append(((x + w//2, y + h//2), (w, h), confidence))

        logger.debug(f"检测到 {len(areas)} 个可建造区域")

        return areas

    def _detect_boss(self, screenshot: np.ndarray) -> List[Tuple[Tuple[int, int], Tuple[int, int], float]]:
        """
        检测Boss

        Returns:
            [(position, size, confidence), ...]
        """
        bosses = []
        h, w = screenshot.shape[:2]

        # Boss特征：更大的敌人标记，特殊颜色
        hsv = cv2.cvtColor(screenshot, cv2.COLOR_BGR2HSV)

        # 金色/紫色（Boss常见颜色）
        lower_gold = np.array([20, 100, 100])
        upper_gold = np.array([40, 255, 255])
        gold_mask = cv2.inRange(hsv, lower_gold, upper_gold)

        # 查找轮廓
        contours, _ = cv2.findContours(gold_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        for contour in contours:
            area = cv2.contourArea(contour)
            if area > 500:  # Boss更大
                x, y, bw, bh = cv2.boundingRect(contour)
                if 50 < bw < 150 and 50 < bh < 150:
                    confidence = min(area / 2000, 1.0)
                    bosses.append(((x + bw//2, y + bh//2), (bw, bh), confidence))

        logger.debug(f"检测到 {len(bosses)} 个Boss")

        return bosses

    def _detect_spawn_points(self, screenshot: np.ndarray) -> List[Tuple[Tuple[int, int], Tuple[int, int], float]]:
        """
        检测敌人出生点

        Returns:
            [(position, size, confidence), ...]
        """
        spawns = []
        h, w = screenshot.shape[:2]

        # 出生点特征：边缘区域，有特殊标记
        # 检测边缘区域
        edge_width = w // 6
        edge_height = h // 6

        # 左边缘
        left_edge = screenshot[:, :edge_width]
        # 右边缘
        right_edge = screenshot[:, -edge_width:]
        # 上边缘
        top_edge = screenshot[:edge_height, :]
        # 下边缘
        bottom_edge = screenshot[-edge_height:, :]

        edges_to_check = [
            ('left', left_edge, (0, h//2)),
            ('right', right_edge, (w - edge_width, h//2)),
            ('top', top_edge, (w//2, 0)),
            ('bottom', bottom_edge, (w//2, h - edge_height)),
        ]

        for name, edge, offset in edges_to_check:
            hsv = cv2.cvtColor(edge, cv2.COLOR_BGR2HSV)

            # 检测出生点标记颜色（通常是绿色或蓝色）
            lower_spawn = np.array([60, 50, 50])
            upper_spawn = np.array([100, 255, 255])
            spawn_mask = cv2.inRange(hsv, lower_spawn, upper_spawn)

            contours, _ = cv2.findContours(spawn_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            for contour in contours:
                area = cv2.contourArea(contour)
                if area > 100:
                    x, y, sw, sh = cv2.boundingRect(contour)
                    # 转换为全局坐标
                    global_x = x + offset[0]
                    global_y = y + offset[1]
                    confidence = min(area / 500, 1.0)
                    spawns.append(((global_x + sw//2, global_y + sh//2), (sw, sh), confidence))

        logger.debug(f"检测到 {len(spawns)} 个出生点")

        return spawns

    def _detect_health_bars(self, screenshot: np.ndarray) -> List[Tuple[Tuple[int, int], Tuple[int, int], float]]:
        """检测生命条"""
        health_bars = []
        hsv = cv2.cvtColor(screenshot, cv2.COLOR_BGR2HSV)

        # 绿色生命条
        lower_green = np.array([40, 100, 100])
        upper_green = np.array([80, 255, 255])
        green_mask = cv2.inRange(hsv, lower_green, upper_green)

        # 红色生命条
        lower_red = np.array([0, 100, 100])
        upper_red = np.array([10, 255, 255])
        red_mask = cv2.inRange(hsv, lower_red, upper_red)

        # 合并
        health_mask = cv2.bitwise_or(green_mask, red_mask)

        # 查找轮廓（生命条是横向的长条）
        contours, _ = cv2.findContours(health_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            # 生命条特征：宽度大于高度
            if w > 20 and h < 15 and w > h * 2:
                confidence = min(w / 100, 1.0)
                health_bars.append(((x + w//2, y + h//2), (w, h), confidence))

        return health_bars

    def _detect_skill_buttons(self, screenshot: np.ndarray) -> List[Tuple[Tuple[int, int], Tuple[int, int], float]]:
        """检测技能按钮"""
        skill_buttons = []
        h, w = screenshot.shape[:2]

        # 技能按钮通常在底部
        bottom_region = screenshot[3*h//4:, :]
        hsv = cv2.cvtColor(bottom_region, cv2.COLOR_BGR2HSV)

        # 检测按钮颜色
        lower_btn = np.array([90, 50, 100])
        upper_btn = np.array([130, 255, 255])
        btn_mask = cv2.inRange(hsv, lower_btn, upper_btn)

        contours, _ = cv2.findContours(btn_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        for contour in contours:
            x, y, bw, bh = cv2.boundingRect(contour)
            # 技能按钮大小
            if 30 < bw < 80 and 30 < bh < 80:
                # 转换为全局坐标
                global_y = y + 3*h//4
                confidence = 0.7
                skill_buttons.append(((x + bw//2, global_y + bh//2), (bw, bh), confidence))

        return skill_buttons

    def get_optimal_placement_positions(
        self,
        elements: List[MapElement],
        strategy: str = 'defensive'
    ) -> List[Tuple[int, int]]:
        """
        获取最佳炮塔放置位置

        Args:
            elements: 地图元素列表
            strategy: 策略 ('defensive', 'aggressive', 'balanced')

        Returns:
            最佳位置列表 [(x, y), ...]
        """
        positions = []

        # 获取出生点
        spawn_points = [e for e in elements if e.type == 'spawn_point']

        # 获取敌人路径（基于敌人位置推断）
        enemies = [e for e in elements if e.type == 'enemy']

        # 获取可建造区域
        buildable_areas = [e for e in elements if e.type == 'buildable_area']

        # 获取炮塔槽位
        turret_slots = [e for e in elements if e.type == 'turret_slot']

        # 策略1: 防御型 - 在出生点附近放置
        if strategy == 'defensive':
            for spawn in spawn_points[:3]:  # 前3个出生点
                # 在出生点前方放置
                x, y = spawn.position
                # 推断敌人前进方向
                if x < 200:  # 左侧出生点
                    positions.append((x + 100, y))
                elif x > 1500:  # 右侧出生点
                    positions.append((x - 100, y))
                elif y < 200:  # 上方出生点
                    positions.append((x, y + 100))
                else:  # 下方出生点
                    positions.append((x, y - 100))

        # 策略2: 进攻型 - 在敌人密集区域放置
        elif strategy == 'aggressive':
            if enemies:
                # 计算敌人中心
                enemy_positions = [e.position for e in enemies]
                avg_x = sum(p[0] for p in enemy_positions) / len(enemy_positions)
                avg_y = sum(p[1] for p in enemy_positions) / len(enemy_positions)
                positions.append((int(avg_x), int(avg_y)))

        # 策略3: 平衡型 - 使用炮塔槽位
        elif strategy == 'balanced':
            for slot in turret_slots[:5]:
                positions.append(slot.position)

        # 补充：使用可建造区域
        if len(positions) < 5 and buildable_areas:
            for area in buildable_areas[:5 - len(positions)]:
                positions.append(area.position)

        # 过滤已放置炮塔的位置
        placed_turrets = [e for e in elements if e.type == 'placed_turret']
        placed_positions = [t.position for t in placed_turrets]

        final_positions = []
        for pos in positions:
            # 检查是否与已放置炮塔重叠
            is_valid = True
            for placed in placed_positions:
                dist = np.sqrt((pos[0] - placed[0])**2 + (pos[1] - placed[1])**2)
                if dist < 50:  # 距离太近
                    is_valid = False
                    break
            if is_valid:
                final_positions.append(pos)

        logger.info(f"计算最佳放置位置: {len(final_positions)} 个")

        return final_positions

    def is_game_ready_to_start(self, screenshot: np.ndarray) -> Tuple[bool, Optional[Tuple[int, int]]]:
        """
        检测游戏是否准备好开始，并返回开始按钮位置

        Args:
            screenshot: 游戏截图

        Returns:
            (是否准备好, 开始按钮位置)
        """
        state = self.scan_game_state(screenshot)

        if state == GameState.PREPARING:
            # 查找开始按钮
            start_btn_pos = self._find_start_button(screenshot)
            return True, start_btn_pos

        return False, None

    def _find_start_button(self, screenshot: np.ndarray) -> Optional[Tuple[int, int]]:
        """查找开始按钮位置"""
        h, w = screenshot.shape[:2]
        hsv = cv2.cvtColor(screenshot, cv2.COLOR_BGR2HSV)

        # 开始按钮特征：绿色或蓝色，通常在右下角
        # 检测右下角区域
        right_bottom = screenshot[2*h//3:, 2*w//3:]
        hsv_rb = cv2.cvtColor(right_bottom, cv2.COLOR_BGR2HSV)

        # 绿色按钮
        lower_green = np.array([40, 100, 100])
        upper_green = np.array([80, 255, 255])
        green_mask = cv2.inRange(hsv_rb, lower_green, upper_green)

        contours, _ = cv2.findContours(green_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        for contour in contours:
            x, y, bw, bh = cv2.boundingRect(contour)
            area = bw * bh
            if area > 1000:  # 按钮大小
                # 转换为全局坐标
                global_x = x + 2*w//3 + bw//2
                global_y = y + 2*h//3 + bh//2
                return (global_x, global_y)

        # 如果没找到，返回默认位置（右下角）
        return (w - 100, h - 100)

    def get_scan_summary(self) -> Dict[str, Any]:
        """获取扫描摘要"""
        return {
            'last_scan_time': self._last_scan_time,
            'cached_state': self._cached_state.value,
            'cached_elements_count': len(self._cached_elements),
        }


# 全局实例
_auto_scanner: Optional[AutoScanner] = None


def get_auto_scanner(config_manager=None) -> AutoScanner:
    """获取自动扫描器实例"""
    global _auto_scanner
    if _auto_scanner is None:
        _auto_scanner = AutoScanner(config_manager)
    return _auto_scanner