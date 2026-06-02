# -*- coding: utf-8 -*-
"""
智能场景识别模块
自动识别游戏当前场景并适配功能
"""

import cv2
import numpy as np
from typing import Dict, List, Optional, Tuple, Callable
from enum import Enum
import logging
import time
from pathlib import Path

logger = logging.getLogger(__name__)


class GameScene(Enum):
    """游戏场景枚举"""
    UNKNOWN = "unknown"
    MAIN_MENU = "main_menu"           # 主菜单
    MAP_SELECT = "map_select"          # 地图选择
    TOWER_DEFENSE_READY = "tower_defense_ready"  # 塔防准备阶段
    TOWER_DEFENSE_BATTLE = "tower_defense_battle"  # 塔防战斗中
    TOWER_DEFENSE_RESULT = "tower_defense_result"  # 塔防结算
    SHOP = "shop"                     # 商店
    SETTINGS = "settings"             # 设置
    LOADING = "loading"              # 加载中


class SceneElement:
    """场景元素"""

    def __init__(
        self,
        name: str,
        template_name: str,
        region: Tuple[int, int, int, int] = None,
        threshold: float = 0.75,
        priority: int = 0
    ):
        self.name = name
        self.template_name = template_name
        self.region = region
        self.threshold = threshold
        self.priority = priority


class SceneRecognizer:
    """智能场景识别器"""

    # 场景特征定义
    SCENE_FEATURES = {
        GameScene.MAIN_MENU: [
            SceneElement("开始游戏", "btn_start.png", priority=10),
            SceneElement("主菜单背景", "main_menu_bg.png", priority=5),
        ],
        GameScene.MAP_SELECT: [
            SceneElement("地图列表", "map_list.png", priority=10),
            SceneElement("关卡选择", "level_select.png", priority=8),
        ],
        GameScene.TOWER_DEFENSE_READY: [
            SceneElement("炮塔菜单", "turret_menu.png", priority=10),
            SceneElement("波次显示", "wave_indicator.png", priority=8),
            SceneElement("金币显示", "gold_display.png", priority=7),
            SceneElement("开始按钮", "battle_start_btn.png", priority=9),
        ],
        GameScene.TOWER_DEFENSE_BATTLE: [
            SceneElement("敌人标记", "enemy_marker.png", priority=10),
            SceneElement("生命条", "health_bar.png", priority=8),
            SceneElement("暂停按钮", "pause_btn.png", priority=7),
            SceneElement("技能按钮", "skill_btn.png", priority=9),
        ],
        GameScene.TOWER_DEFENSE_RESULT: [
            SceneElement("胜利", "victory.png", priority=10),
            SceneElement("失败", "defeat.png", priority=10),
            SceneElement("奖励领取", "reward_claim.png", priority=9),
        ],
        GameScene.SHOP: [
            SceneElement("商店图标", "shop_icon.png", priority=10),
            SceneElement("购买按钮", "buy_btn.png", priority=8),
        ],
    }

    def __init__(self, recognizer, screenshot, config_manager):
        """
        初始化场景识别器

        Args:
            recognizer: 图像识别器
            screenshot: 截图器
            config_manager: 配置管理器
        """
        self.recognizer = recognizer
        self.screenshot = screenshot
        self.config = config_manager

        # 场景状态
        self.current_scene = GameScene.UNKNOWN
        self.scene_confidence = 0.0
        self.last_scene_change_time = 0

        # 场景切换回调
        self.on_scene_changed: Optional[Callable[[GameScene, GameScene], None]] = None

        # 历史记录
        self._scene_history: List[Tuple[GameScene, float, float]] = []

        # 缓存
        self._element_cache: Dict[str, Optional[Tuple[int, int, int, int]]] = {}

    def get_screenshot(self):
        """获取当前截图"""
        time.sleep(self.config.get('game.screenshot_delay', 0.1))
        return self.screenshot.capture_screen()

    def analyze_scene(self, screenshot: np.ndarray = None) -> Tuple[GameScene, float]:
        """
        分析当前场景

        Args:
            screenshot: 截图，None则自动截取

        Returns:
            (场景类型, 置信度)
        """
        if screenshot is None:
            screenshot = self.get_screenshot()

        if screenshot is None:
            return GameScene.UNKNOWN, 0.0

        scene_scores: Dict[GameScene, float] = {}

        for scene, elements in self.SCENE_FEATURES.items():
            score = self._calculate_scene_score(screenshot, elements)
            if score > 0:
                scene_scores[scene] = score

        if not scene_scores:
            return GameScene.UNKNOWN, 0.0

        # 选择得分最高的场景
        best_scene = max(scene_scores.items(), key=lambda x: x[1])
        return best_scene[0], best_scene[1]

    def _calculate_scene_score(
        self,
        screenshot: np.ndarray,
        elements: List[SceneElement]
    ) -> float:
        """
        计算场景匹配得分

        Args:
            screenshot: 截图
            elements: 场景元素列表

        Returns:
            得分 (0-1)
        """
        if not elements:
            return 0.0

        total_score = 0.0
        matched_count = 0
        max_possible_score = 0.0

        for element in elements:
            # 计算元素权重
            weight = element.priority / 10.0
            max_possible_score += weight

            # 查找元素
            position = self._find_element(screenshot, element)

            if position:
                # 根据匹配质量计算得分
                match_quality = self._evaluate_match_quality(screenshot, element, position)
                total_score += weight * match_quality
                matched_count += 1

        if max_possible_score == 0:
            return 0.0

        # 综合得分：匹配比例 * 平均质量
        match_ratio = matched_count / len(elements)
        avg_quality = total_score / max_possible_score if max_possible_score > 0 else 0

        final_score = (match_ratio * 0.4 + avg_quality * 0.6)
        return min(final_score, 1.0)

    def _find_element(
        self,
        screenshot: np.ndarray,
        element: SceneElement
    ) -> Optional[Tuple[int, int, int, int]]:
        """
        查找场景元素

        Args:
            screenshot: 截图
            element: 场景元素

        Returns:
            元素位置 (x, y, w, h) 或 None
        """
        # 使用缓存
        cache_key = f"{element.template_name}_{element.threshold}"
        if cache_key in self._element_cache:
            cached = self._element_cache[cache_key]
            if cached is not None:
                return cached

        # 在指定区域搜索
        if element.region:
            x, y, w, h = element.region
            region_screenshot = screenshot[y:y+h, x:x+w]
        else:
            region_screenshot = screenshot

        position = self.recognizer.find_template(
            region_screenshot,
            element.template_name,
            threshold=element.threshold
        )

        if position and element.region:
            # 添加区域偏移
            px, py, pw, ph = position
            px += element.region[0]
            py += element.region[1]
            position = (px, py, pw, ph)

        # 更新缓存
        self._element_cache[cache_key] = position
        return position

    def _evaluate_match_quality(
        self,
        screenshot: np.ndarray,
        element: SceneElement,
        position: Tuple[int, int, int, int]
    ) -> float:
        """
        评估匹配质量

        Args:
            screenshot: 截图
            element: 场景元素
            position: 位置

        Returns:
            质量分数 (0-1)
        """
        try:
            template = self.recognizer.load_template(element.template_name)
            if template is None:
                return 0.5

            x, y, w, h = position

            # 提取匹配区域
            roi = screenshot[y:y+h, x:x+w]

            # 计算颜色相似度
            if template.shape == roi.shape:
                diff = cv2.absdiff(template, roi)
                color_similarity = 1.0 - (np.mean(diff) / 255.0)
                return color_similarity

            return 0.7  # 默认质量

        except Exception:
            return 0.5

    def detect_scene_change(self, force_check: bool = False) -> bool:
        """
        检测场景是否变化

        Args:
            force_check: 强制检查

        Returns:
            是否发生变化
        """
        old_scene = self.current_scene
        screenshot = self.get_screenshot()

        if screenshot is None:
            return False

        new_scene, confidence = self.analyze_scene(screenshot)

        # 置信度阈值
        confidence_threshold = 0.6

        # 判断场景变化
        scene_changed = (
            new_scene != old_scene or
            confidence < confidence_threshold or
            force_check
        )

        if scene_changed and new_scene != GameScene.UNKNOWN:
            self.current_scene = new_scene
            self.scene_confidence = confidence
            self.last_scene_change_time = time.time()

            # 记录历史
            self._scene_history.append((new_scene, confidence, time.time()))

            # 保持历史记录不超过100条
            if len(self._scene_history) > 100:
                self._scene_history = self._scene_history[-100:]

            # 清除缓存
            self._element_cache.clear()

            # 触发回调
            if self.on_scene_changed and old_scene != GameScene.UNKNOWN:
                self.on_scene_changed(old_scene, new_scene)

            logger.info(f"场景变化: {old_scene.value} -> {new_scene.value} (置信度: {confidence:.2f})")
            return True

        return False

    def wait_for_scene(
        self,
        target_scene: GameScene,
        timeout: float = 30.0,
        check_interval: float = 0.5
    ) -> bool:
        """
        等待进入目标场景

        Args:
            target_scene: 目标场景
            timeout: 超时时间（秒）
            check_interval: 检查间隔

        Returns:
            是否成功进入目标场景
        """
        start_time = time.time()

        while time.time() - start_time < timeout:
            screenshot = self.get_screenshot()
            if screenshot is None:
                time.sleep(check_interval)
                continue

            current_scene, confidence = self.analyze_scene(screenshot)

            if current_scene == target_scene and confidence > 0.6:
                self.current_scene = current_scene
                self.scene_confidence = confidence
                logger.info(f"已进入目标场景: {target_scene.value}")
                return True

            time.sleep(check_interval)

        logger.warning(f"等待场景超时: {target_scene.value}")
        return False

    def get_current_scene_info(self) -> Dict:
        """
        获取当前场景信息

        Returns:
            场景信息字典
        """
        return {
            'scene': self.current_scene.value,
            'confidence': self.scene_confidence,
            'last_change': self.last_scene_change_time,
            'element_cache_size': len(self._element_cache),
        }

    def clear_cache(self) -> None:
        """清除缓存"""
        self._element_cache.clear()
        logger.debug("场景识别缓存已清除")


class MapContentRecognizer:
    """地图内容识别器 - 识别地图上的具体内容"""

    # 地图元素类型
    class ElementType(Enum):
        ENEMY_SPAWN = "enemy_spawn"       # 敌人出生点
        ENEMY_PATH = "enemy_path"          # 敌人路径
        TURRET_SLOT = "turret_slot"        # 炮塔槽位
        BUILDABLE_AREA = "buildable_area"  # 可建造区域
        RESOURCE_POINT = "resource_point"  # 资源点
        ENEMY = "enemy"                   # 敌人
        BOSS = "boss"                     # Boss

    def __init__(self, recognizer, screenshot, config_manager):
        """
        初始化地图内容识别器

        Args:
            recognizer: 图像识别器
            screenshot: 截图器
            config_manager: 配置管理器
        """
        self.recognizer = recognizer
        self.screenshot = screenshot
        self.config = config_manager

        # 识别结果缓存
        self._detected_elements: Dict[self.ElementType, List[Tuple]] = {}
        self._map_layout: Optional[np.ndarray] = None
        self._last_scan_time = 0

    def get_screenshot(self):
        """获取当前截图"""
        time.sleep(self.config.get('game.screenshot_delay', 0.1))
        return self.screenshot.capture_screen()

    def scan_map(self, force_rescan: bool = False) -> Dict[ElementType, List[Tuple]]:
        """
        扫描地图内容

        Args:
            force_rescan: 强制重新扫描

        Returns:
            {元素类型: [(x, y, w, h), ...]}
        """
        current_time = time.time()

        # 缓存检查
        if not force_rescan and current_time - self._last_scan_time < 2.0:
            return self._detected_elements

        screenshot = self.get_screenshot()
        if screenshot is None:
            return {}

        self._detected_elements = {}

        # 扫描各种元素
        self._detected_elements[self.ElementType.ENEMY_SPAWN] = self._find_enemy_spawns(screenshot)
        self._detected_elements[self.ElementType.TURRET_SLOT] = self._find_turret_slots(screenshot)
        self._detected_elements[self.ElementType.BUILDABLE_AREA] = self._find_buildable_areas(screenshot)
        self._detected_elements[self.ElementType.ENEMY] = self._find_enemies(screenshot)
        self._detected_elements[self.ElementType.BOSS] = self._find_bosses(screenshot)

        self._map_layout = screenshot
        self._last_scan_time = current_time

        logger.debug(f"地图扫描完成: {sum(len(v) for v in self._detected_elements.values())} 个元素")
        return self._detected_elements

    def _find_enemy_spawns(self, screenshot: np.ndarray) -> List[Tuple]:
        """查找敌人出生点"""
        positions = self.recognizer.find_all_templates(
            screenshot,
            'enemy_spawn.png',
            threshold=0.7
        )
        return positions

    def _find_turret_slots(self, screenshot: np.ndarray) -> List[Tuple]:
        """查找炮塔槽位"""
        positions = self.recognizer.find_all_templates(
            screenshot,
            'turret_slot.png',
            threshold=0.75
        )
        return positions

    def _find_buildable_areas(self, screenshot: np.ndarray) -> List[Tuple]:
        """查找可建造区域"""
        # 基于颜色或形状检测
        positions = self.recognizer.find_all_templates(
            screenshot,
            'buildable_area.png',
            threshold=0.8
        )
        return positions

    def _find_enemies(self, screenshot: np.ndarray) -> List[Tuple]:
        """查找敌人"""
        positions = self.recognizer.find_all_templates(
            screenshot,
            'enemy_marker.png',
            threshold=0.7
        )
        return positions

    def _find_bosses(self, screenshot: np.ndarray) -> List[Tuple]:
        """查找Boss"""
        positions = self.recognizer.find_all_templates(
            screenshot,
            'boss_marker.png',
            threshold=0.8
        )
        return positions

    def get_enemy_count(self) -> int:
        """获取当前敌人数"""
        elements = self.scan_map()
        return len(elements.get(self.ElementType.ENEMY, []))

    def get_boss_count(self) -> int:
        """获取当前Boss数"""
        elements = self.scan_map()
        return len(elements.get(self.ElementType.BOSS, []))

    def get_optimal_turret_positions(self) -> List[Tuple[int, int]]:
        """
        获取最佳炮塔放置位置

        Returns:
            [(x, y), ...] 位置列表
        """
        elements = self.scan_map()

        positions = []

        # 从槽位获取
        for slot in elements.get(self.ElementType.TURRET_SLOT, []):
            center = self.recognizer.get_center(slot)
            positions.append(center)

        # 从可建造区域获取
        for area in elements.get(self.ElementType.BUILDABLE_AREA, []):
            center = self.recognizer.get_center(area)
            positions.append(center)

        return positions

    def is_boss_wave(self) -> bool:
        """是否是Boss波次"""
        return self.get_boss_count() > 0

    def get_map_summary(self) -> Dict:
        """
        获取地图摘要

        Returns:
            地图信息字典
        """
        elements = self.scan_map()

        return {
            'enemy_count': len(elements.get(self.ElementType.ENEMY, [])),
            'boss_count': len(elements.get(self.ElementType.BOSS, [])),
            'turret_slot_count': len(elements.get(self.ElementType.TURRET_SLOT, [])),
            'buildable_area_count': len(elements.get(self.ElementType.BUILDABLE_AREA, [])),
            'spawn_point_count': len(elements.get(self.ElementType.ENEMY_SPAWN, [])),
            'is_boss_wave': self.is_boss_wave(),
        }


# 全局实例
_scene_recognizer: Optional[SceneRecognizer] = None
_map_recognizer: Optional[MapContentRecognizer] = None


def get_scene_recognizer(recognizer, screenshot, config_manager) -> SceneRecognizer:
    """获取场景识别器"""
    global _scene_recognizer
    if _scene_recognizer is None:
        _scene_recognizer = SceneRecognizer(recognizer, screenshot, config_manager)
    return _scene_recognizer


def get_map_recognizer(recognizer, screenshot, config_manager) -> MapContentRecognizer:
    """获取地图内容识别器"""
    global _map_recognizer
    if _map_recognizer is None:
        _map_recognizer = MapContentRecognizer(recognizer, screenshot, config_manager)
    return _map_recognizer
