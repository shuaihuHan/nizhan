# -*- coding: utf-8 -*-
"""
炮塔管理模块
负责炮塔的放置和升级
"""

import time
from typing import List, Tuple, Optional, Dict, Any
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class TurretType(Enum):
    """炮塔类型枚举"""
    LASER = "laser"           # 激光炮塔
    MISSILE = "missile"       # 导弹炮塔
    FLAME = "flame"           # 火焰炮塔
    LIGHTNING = "lightning"    # 闪电炮塔
    FROST = "frost"           # 冰霜炮塔
    UNKNOWN = "unknown"        # 未知类型


class Turret:
    """炮塔类"""

    def __init__(
        self,
        turret_id: str,
        turret_type: TurretType,
        position: Tuple[int, int],
        level: int = 1,
        max_level: int = 3
    ):
        """
        初始化炮塔

        Args:
            turret_id: 炮塔唯一标识
            turret_type: 炮塔类型
            position: 位置坐标 (x, y)
            level: 当前等级
            max_level: 最大等级
        """
        self.id = turret_id
        self.type = turret_type
        self.position = position
        self.level = level
        self.max_level = max_level
        self.is_selected = False
        self.is_placing = False

    @property
    def can_upgrade(self) -> bool:
        """是否可以升级"""
        return self.level < self.max_level

    def __repr__(self) -> str:
        return f"Turret({self.type.value}, Lv.{self.level}, {self.position})"


class TurretManager:
    """炮塔管理器"""

    def __init__(self, config_manager, recognizer, controller, screenshot):
        """
        初始化炮塔管理器

        Args:
            config_manager: 配置管理器
            recognizer: 图像识别器
            controller: 控制器
            screenshot: 截图器
        """
        self.config = config_manager
        self.recognizer = recognizer
        self.controller = controller
        self.screenshot = screenshot

        # 从配置获取参数
        self.preferred_order = config_manager.get('turrets.preferred_order', [])
        self.placement_strategy = config_manager.get('turrets.placement_strategy', 'optimal')
        self.upgrade_priority = config_manager.get('turrets.upgrade_priority', [])

        # 炮塔位置缓存
        self._placed_turrets: Dict[str, Turret] = {}
        self._turret_id_counter = 0

        # 最佳放置位置（需要根据实际游戏调整）
        self._optimal_positions = [
            (400, 300),
            (500, 400),
            (600, 300),
            (700, 400),
            (800, 300),
            (900, 400),
            (1000, 300),
        ]

    def get_next_turret_id(self) -> str:
        """获取下一个炮塔ID"""
        self._turret_id_counter += 1
        return f"turret_{self._turret_id_counter}"

    def get_screenshot(self):
        """获取当前截图"""
        time.sleep(self.config.get('game.screenshot_delay', 0.1))
        return self.screenshot.capture_screen()

    def is_turret_menu_open(self) -> bool:
        """检查炮塔菜单是否打开"""
        screenshot = self.get_screenshot()
        if screenshot is None:
            return False

        # 查找炮塔菜单图标
        return self.recognizer.is_template_visible(screenshot, 'turret_menu.png')

    def open_turret_menu(self) -> bool:
        """打开炮塔菜单"""
        if self.is_turret_menu_open():
            logger.debug("炮塔菜单已打开")
            return True

        logger.info("尝试打开炮塔菜单")
        # 需要根据实际游戏调整位置
        turret_menu_pos = (100, 500)  # 示例位置

        self.controller.click(*turret_menu_pos)
        time.sleep(0.5)

        return self.is_turret_menu_open()

    def select_turret_type(self, turret_type: TurretType) -> bool:
        """
        选择炮塔类型

        Args:
            turret_type: 炮塔类型

        Returns:
            是否成功
        """
        logger.info(f"选择炮塔类型: {turret_type.value}")

        screenshot = self.get_screenshot()
        if screenshot is None:
            return False

        # 查找对应类型的按钮
        template_name = f"turret_{turret_type.value}.png"

        position = self.recognizer.find_template(screenshot, template_name)
        if position:
            center = self.recognizer.get_center(position)
            self.controller.click(*center)
            logger.debug(f"已点击炮塔类型: {turret_type.value}")
            time.sleep(0.3)
            return True

        logger.warning(f"未找到炮塔类型: {turret_type.value}")
        return False

    def place_turret(
        self,
        turret_type: TurretType,
        position: Tuple[int, int] = None
    ) -> Optional[Turret]:
        """
        放置炮塔

        Args:
            turret_type: 炮塔类型
            position: 放置位置，None则使用最佳位置

        Returns:
            放置的炮塔对象，失败返回None
        """
        logger.info(f"放置炮塔: {turret_type.value}")

        # 确保炮塔菜单打开
        if not self.open_turret_menu():
            logger.error("无法打开炮塔菜单")
            return None

        # 选择炮塔类型
        if not self.select_turret_type(turret_type):
            logger.error(f"无法选择炮塔类型: {turret_type.value}")
            return None

        # 获取放置位置
        if position is None:
            position = self._get_next_placement_position()

        # 点击放置
        self.controller.click(*position)
        time.sleep(0.3)

        # 检查是否放置成功（可能需要确认）
        screenshot = self.get_screenshot()
        if screenshot and self._check_placement_success(screenshot):
            turret = Turret(
                turret_id=self.get_next_turret_id(),
                turret_type=turret_type,
                position=position,
                level=1
            )
            self._placed_turrets[turret.id] = turret
            logger.info(f"炮塔放置成功: {turret}")
            return turret

        logger.warning(f"炮塔放置可能失败")
        return None

    def _get_next_placement_position(self) -> Tuple[int, int]:
        """获取下一个放置位置"""
        # 使用策略获取位置
        if self.placement_strategy == 'optimal':
            # 使用预定义的最佳位置
            for pos in self._optimal_positions:
                if not self._is_position_occupied(pos):
                    return pos

        # 默认返回列表中的下一个位置
        if self._placed_turrets:
            used_positions = [t.position for t in self._placed_turrets.values()]
            for pos in self._optimal_positions:
                if pos not in used_positions:
                    return pos

        return self._optimal_positions[0]

    def _is_position_occupied(self, position: Tuple[int, int], threshold: int = 50) -> bool:
        """检查位置是否已被占用"""
        for turret in self._placed_turrets.values():
            dx = abs(turret.position[0] - position[0])
            dy = abs(turret.position[1] - position[1])
            if dx < threshold and dy < threshold:
                return True
        return False

    def _check_placement_success(self, screenshot) -> bool:
        """检查放置是否成功"""
        # 检查是否有错误提示（如金币不足）
        error_templates = ['insufficient_gold.png', 'placement_failed.png']
        for template in error_templates:
            if self.recognizer.is_template_visible(screenshot, template):
                logger.warning(f"放置失败: {template}")
                return False

        return True

    def select_turret(self, turret_id: str) -> bool:
        """
        选择已放置的炮塔

        Args:
            turret_id: 炮塔ID

        Returns:
            是否成功
        """
        if turret_id not in self._placed_turrets:
            logger.warning(f"炮塔不存在: {turret_id}")
            return False

        turret = self._placed_turrets[turret_id]
        logger.info(f"选择炮塔: {turret}")

        # 点击炮塔位置
        self.controller.click(*turret.position)
        time.sleep(0.3)

        turret.is_selected = True
        return True

    def upgrade_turret(self, turret_id: str = None) -> bool:
        """
        升级炮塔

        Args:
            turret_id: 炮塔ID，None则升级所有可升级的炮塔

        Returns:
            是否成功
        """
        if turret_id:
            # 升级指定炮塔
            return self._upgrade_single_turret(turret_id)
        else:
            # 升级所有可升级的炮塔
            success = True
            for tid, turret in list(self._placed_turrets.items()):
                if turret.can_upgrade:
                    if not self._upgrade_single_turret(tid):
                        success = False
            return success

    def _upgrade_single_turret(self, turret_id: str) -> bool:
        """升级单个炮塔"""
        if turret_id not in self._placed_turrets:
            return False

        turret = self._placed_turrets[turret_id]

        if not turret.can_upgrade:
            logger.debug(f"炮塔已达最大等级: {turret_id}")
            return True

        logger.info(f"升级炮塔: {turret_id}")

        # 选择炮塔
        if not self.select_turret(turret_id):
            return False

        # 点击升级按钮
        screenshot = self.get_screenshot()
        upgrade_btn = self.recognizer.find_template(screenshot, 'upgrade_btn.png')

        if upgrade_btn:
            center = self.recognizer.get_center(upgrade_btn)
            self.controller.click(*center)
            time.sleep(0.3)

            # 检查升级是否成功
            turret.level += 1
            logger.info(f"炮塔升级成功: {turret}")
            return True

        logger.warning("未找到升级按钮")
        return False

    def sell_turret(self, turret_id: str) -> bool:
        """
        出售炮塔

        Args:
            turret_id: 炮塔ID

        Returns:
            是否成功
        """
        if turret_id not in self._placed_turrets:
            return False

        logger.info(f"出售炮塔: {turret_id}")

        # 选择炮塔
        if not self.select_turret(turret_id):
            return False

        # 点击出售按钮
        screenshot = self.get_screenshot()
        sell_btn = self.recognizer.find_template(screenshot, 'sell_btn.png')

        if sell_btn:
            center = self.recognizer.get_center(sell_btn)
            self.controller.click(*center)
            time.sleep(0.3)

            # 确认出售
            confirm_btn = self.recognizer.find_template(screenshot, 'confirm_sell.png')
            if confirm_btn:
                center = self.recognizer.get_center(confirm_btn)
                self.controller.click(*center)

            del self._placed_turrets[turret_id]
            logger.info(f"炮塔已出售: {turret_id}")
            return True

        return False

    def auto_place_turrets(self) -> List[Turret]:
        """
        自动放置炮塔

        Returns:
            放置的炮塔列表
        """
        placed = []

        for turret_type_name in self.preferred_order:
            try:
                turret_type = TurretType(turret_type_name)
            except ValueError:
                logger.warning(f"未知的炮塔类型: {turret_type_name}")
                continue

            turret = self.place_turret(turret_type)
            if turret:
                placed.append(turret)
                time.sleep(0.5)

        return placed

    def get_placed_turrets(self) -> List[Turret]:
        """获取所有已放置的炮塔"""
        return list(self._placed_turrets.values())

    def clear_turrets(self) -> None:
        """清空炮塔记录（用于重新开始时）"""
        self._placed_turrets.clear()
        logger.debug("炮塔记录已清空")

    def auto_upgrade_all(self) -> int:
        """
        自动升级所有可升级的炮塔

        Returns:
            升级的炮塔数量
        """
        upgrade_count = 0

        for turret in self._placed_turrets.values():
            if turret.can_upgrade:
                if self._upgrade_single_turret(turret.id):
                    upgrade_count += 1
                    time.sleep(0.3)

        logger.info(f"自动升级完成，共升级 {upgrade_count} 个炮塔")
        return upgrade_count
