# -*- coding: utf-8 -*-
"""
智能布放策略模块
根据地图扫描结果自动计算最佳炮塔布放方案
"""

import numpy as np
from typing import List, Tuple, Dict, Optional
from enum import Enum
import logging
import time

logger = logging.getLogger(__name__)


class TurretPriority(Enum):
    """炮塔优先级"""
    HIGH = 3
    MEDIUM = 2
    LOW = 1


class PlacementStrategy(Enum):
    """布放策略"""
    DEFENSIVE = "defensive"      # 防御型 - 在出生点附近布放
    AGGRESSIVE = "aggressive"    # 进攻型 - 在敌人密集区布放
    BALANCED = "balanced"        # 平衡型 - 混合策略
    PATH_BASED = "path_based"    # 路径型 - 沿敌人路径布放


class SmartPlacementEngine:
    """智能布放引擎"""

    # 炮塔类型特性
    TURRET_CHARACTERISTICS = {
        'laser': {
            'range': 200,           # 攻击范围
            'damage_type': 'single', # 单体伤害
            'best_vs': 'boss',       # 对Boss效果最好
            'priority': TurretPriority.HIGH,
            'color': 'blue',
        },
        'missile': {
            'range': 300,
            'damage_type': 'area',   # 范围伤害
            'best_vs': 'group',      # 对群体效果最好
            'priority': TurretPriority.HIGH,
            'color': 'red',
        },
        'flame': {
            'range': 150,
            'damage_type': 'area',
            'best_vs': 'fast',       # 对快速敌人效果好
            'priority': TurretPriority.MEDIUM,
            'color': 'orange',
        },
        'lightning': {
            'range': 250,
            'damage_type': 'chain',  # 链式伤害
            'best_vs': 'group',
            'priority': TurretPriority.MEDIUM,
            'color': 'purple',
        },
        'frost': {
            'range': 180,
            'damage_type': 'slow',   # 减速效果
            'best_vs': 'fast',
            'priority': TurretPriority.LOW,
            'color': 'cyan',
        },
    }

    def __init__(self, config_manager=None):
        """
        初始化智能布放引擎

        Args:
            config_manager: 配置管理器
        """
        self.config = config_manager
        self._map_layout = None
        self._enemy_paths = []
        self._hot_zones = []

        # 从配置获取参数
        self.preferred_order = ['laser', 'missile', 'flame', 'lightning', 'frost']
        self.max_turrets = 10

        if config_manager:
            self.preferred_order = config_manager.get(
                'turrets.preferred_order',
                self.preferred_order
            )
            self.max_turrets = 10  # 最大炮塔数量

    def calculate_best_placement(
        self,
        map_elements: List,
        strategy: PlacementStrategy = PlacementStrategy.BALANCED,
        screen_size: Tuple[int, int] = (1920, 1080)
    ) -> List[Dict]:
        """
        计算最佳炮塔布放方案

        Args:
            map_elements: 地图元素列表（来自AutoScanner）
            strategy: 布放策略
            screen_size: 屏幕尺寸

        Returns:
            布放方案列表 [{
                'turret_type': 'laser',
                'position': (x, y),
                'priority': 1,
                'reason': '...'
            }, ...]
        """
        placements = []

        # 分类元素
        spawn_points = [e for e in map_elements if e.type == 'spawn_point']
        enemies = [e for e in map_elements if e.type == 'enemy']
        bosses = [e for e in map_elements if e.type == 'boss']
        turret_slots = [e for e in map_elements if e.type == 'turret_slot']
        buildable_areas = [e for e in map_elements if e.type == 'buildable_area']
        placed_turrets = [e for e in map_elements if e.type == 'placed_turret']

        # 已放置炮塔位置
        placed_positions = [t.position for t in placed_turrets]

        logger.info(f"计算布放方案: 出生点={len(spawn_points)}, 敌人={len(enemies)}, Boss={len(bosses)}, 槽位={len(turret_slots)}")

        # 根据策略计算
        if strategy == PlacementStrategy.DEFENSIVE:
            placements = self._calculate_defensive_placement(
                spawn_points, turret_slots, buildable_areas, placed_positions
            )
        elif strategy == PlacementStrategy.AGGRESSIVE:
            placements = self._calculate_aggressive_placement(
                enemies, bosses, turret_slots, buildable_areas, placed_positions
            )
        elif strategy == PlacementStrategy.PATH_BASED:
            placements = self._calculate_path_based_placement(
                spawn_points, enemies, turret_slots, buildable_areas, placed_positions
            )
        else:  # BALANCED
            placements = self._calculate_balanced_placement(
                spawn_points, enemies, bosses, turret_slots, buildable_areas, placed_positions
            )

        # 按优先级排序
        placements.sort(key=lambda p: p['priority'], reverse=True)

        # 限制数量
        placements = placements[:self.max_turrets]

        logger.info(f"最终布放方案: {len(placements)} 个炮塔")

        return placements

    def _calculate_defensive_placement(
        self,
        spawn_points: List,
        turret_slots: List,
        buildable_areas: List,
        placed_positions: List
    ) -> List[Dict]:
        """
        防御型布放策略
        在出生点附近放置炮塔，拦截敌人
        """
        placements = []

        # 优先使用导弹炮塔（范围伤害，适合拦截）
        turret_type = 'missile'

        for spawn in spawn_points:
            x, y = spawn.position

            # 计算拦截位置（出生点前方）
            intercept_pos = self._calculate_intercept_position(spawn.position)

            # 检查是否与已放置炮塔重叠
            if not self._is_position_occupied(intercept_pos, placed_positions):
                placements.append({
                    'turret_type': turret_type,
                    'position': intercept_pos,
                    'priority': 3,
                    'reason': f'拦截出生点 ({x}, {y})'
                })

        # 补充激光炮塔（对Boss有效）
        if len(spawn_points) > 0:
            for slot in turret_slots[:2]:
                if not self._is_position_occupied(slot.position, placed_positions):
                    placements.append({
                        'turret_type': 'laser',
                        'position': slot.position,
                        'priority': 2,
                        'reason': 'Boss防御'
                    })

        return placements

    def _calculate_aggressive_placement(
        self,
        enemies: List,
        bosses: List,
        turret_slots: List,
        buildable_areas: List,
        placed_positions: List
    ) -> List[Dict]:
        """
        进攻型布放策略
        在敌人密集区域放置炮塔
        """
        placements = []

        if enemies:
            # 计算敌人密集区域
            hot_zones = self._find_enemy_hot_zones(enemies)

            for zone_center, enemy_count in hot_zones:
                # 根据敌人数量选择炮塔类型
                if enemy_count > 5:
                    turret_type = 'missile'  # 范围伤害
                else:
                    turret_type = 'laser'    # 单体伤害

                # 查找最近的槽位或可建造区域
                nearest_slot = self._find_nearest_valid_position(
                    zone_center, turret_slots, buildable_areas, placed_positions
                )

                if nearest_slot:
                    placements.append({
                        'turret_type': turret_type,
                        'position': nearest_slot,
                        'priority': enemy_count,
                        'reason': f'敌人密集区 ({enemy_count} 个敌人)'
                    })

        # Boss优先处理
        for boss in bosses:
            nearest_slot = self._find_nearest_valid_position(
                boss.position, turret_slots, buildable_areas, placed_positions
            )
            if nearest_slot:
                placements.append({
                    'turret_type': 'laser',
                    'position': nearest_slot,
                    'priority': 10,  # 最高优先级
                    'reason': 'Boss攻击'
                })

        return placements

    def _calculate_path_based_placement(
        self,
        spawn_points: List,
        enemies: List,
        turret_slots: List,
        buildable_areas: List,
        placed_positions: List
    ) -> List[Dict]:
        """
        路径型布放策略
        沿敌人移动路径放置炮塔
        """
        placements = []

        # 推断敌人路径
        if spawn_points and enemies:
            paths = self._infer_enemy_paths(spawn_points, enemies)

            for path in paths:
                # 在路径关键点放置炮塔
                key_points = self._find_path_key_points(path)

                for point in key_points:
                    nearest_slot = self._find_nearest_valid_position(
                        point, turret_slots, buildable_areas, placed_positions
                    )

                    if nearest_slot:
                        # 路径起点用减速炮塔，中间用伤害炮塔
                        if self._is_near_spawn(nearest_slot, spawn_points):
                            turret_type = 'frost'  # 减速
                        else:
                            turret_type = 'missile'  # 范围伤害

                        placements.append({
                            'turret_type': turret_type,
                            'position': nearest_slot,
                            'priority': 2,
                            'reason': '路径拦截'
                        })

        return placements

    def _calculate_balanced_placement(
        self,
        spawn_points: List,
        enemies: List,
        bosses: List,
        turret_slots: List,
        buildable_areas: List,
        placed_positions: List
    ) -> List[Dict]:
        """
        平衡型布放策略
        综合考虑多种因素
        """
        placements = []

        # 1. Boss优先
        for boss in bosses:
            nearest_slot = self._find_nearest_valid_position(
                boss.position, turret_slots, buildable_areas, placed_positions
            )
            if nearest_slot:
                placements.append({
                    'turret_type': 'laser',
                    'position': nearest_slot,
                    'priority': 10,
                    'reason': 'Boss攻击'
                })
                placed_positions.append(nearest_slot)

        # 2. 出生点拦截
        for spawn in spawn_points[:3]:
            intercept_pos = self._calculate_intercept_position(spawn.position)

            if not self._is_position_occupied(intercept_pos, placed_positions):
                placements.append({
                    'turret_type': 'missile',
                    'position': intercept_pos,
                    'priority': 5,
                    'reason': '出生点拦截'
                })
                placed_positions.append(intercept_pos)

        # 3. 敌人密集区
        if enemies:
            hot_zones = self._find_enemy_hot_zones(enemies)

            for zone_center, enemy_count in hot_zones[:2]:
                nearest_slot = self._find_nearest_valid_position(
                    zone_center, turret_slots, buildable_areas, placed_positions
                )
                if nearest_slot:
                    placements.append({
                        'turret_type': 'flame',
                        'position': nearest_slot,
                        'priority': enemy_count,
                        'reason': '敌人密集区'
                    })
                    placed_positions.append(nearest_slot)

        # 4. 填补空位
        for slot in turret_slots:
            if not self._is_position_occupied(slot.position, placed_positions):
                # 根据位置选择炮塔类型
                turret_type = self._select_turret_by_position(slot.position, spawn_points)
                placements.append({
                    'turret_type': turret_type,
                    'position': slot.position,
                    'priority': 1,
                    'reason': '填补槽位'
                })

        return placements

    def _calculate_intercept_position(self, spawn_pos: Tuple[int, int]) -> Tuple[int, int]:
        """计算拦截位置"""
        x, y = spawn_pos

        # 假设敌人向屏幕中心移动
        # 在出生点和中心之间放置炮塔
        center_x, center_y = 960, 540  # 1920x1080 的中心

        # 拦截位置 = 出生点 + (中心 - 出生点) * 0.3
        intercept_x = int(x + (center_x - x) * 0.3)
        intercept_y = int(y + (center_y - y) * 0.3)

        return (intercept_x, intercept_y)

    def _is_position_occupied(
        self,
        pos: Tuple[int, int],
        placed_positions: List[Tuple[int, int]],
        threshold: int = 50
    ) -> bool:
        """检查位置是否已被占用"""
        for placed in placed_positions:
            dist = np.sqrt((pos[0] - placed[0])**2 + (pos[1] - placed[1])**2)
            if dist < threshold:
                return True
        return False

    def _find_enemy_hot_zones(
        self,
        enemies: List,
        grid_size: int = 100
    ) -> List[Tuple[Tuple[int, int], int]]:
        """
        找出敌人密集区域

        Returns:
            [(区域中心, 敌人数量), ...]
        """
        if not enemies:
            return []

        # 将敌人位置网格化
        grid_counts = {}

        for enemy in enemies:
            x, y = enemy.position
            grid_x = x // grid_size
            grid_y = y // grid_size
            key = (grid_x, grid_y)

            if key not in grid_counts:
                grid_counts[key] = []
            grid_counts[key].append(enemy.position)

        # 找出密集区域
        hot_zones = []
        for key, positions in grid_counts.items():
            if len(positions) >= 2:
                # 计算区域中心
                avg_x = sum(p[0] for p in positions) // len(positions)
                avg_y = sum(p[1] for p in positions) // len(positions)
                hot_zones.append(((avg_x, avg_y), len(positions)))

        # 按敌人数量排序
        hot_zones.sort(key=lambda z: z[1], reverse=True)

        return hot_zones

    def _find_nearest_valid_position(
        self,
        target_pos: Tuple[int, int],
        turret_slots: List,
        buildable_areas: List,
        placed_positions: List
    ) -> Optional[Tuple[int, int]]:
        """查找最近的有效放置位置"""
        all_positions = []

        for slot in turret_slots:
            if not self._is_position_occupied(slot.position, placed_positions):
                all_positions.append(slot.position)

        for area in buildable_areas:
            if not self._is_position_occupied(area.position, placed_positions):
                all_positions.append(area.position)

        if not all_positions:
            return None

        # 找最近的
        min_dist = float('inf')
        nearest = None

        for pos in all_positions:
            dist = np.sqrt((pos[0] - target_pos[0])**2 + (pos[1] - target_pos[1])**2)
            if dist < min_dist:
                min_dist = dist
                nearest = pos

        return nearest

    def _infer_enemy_paths(
        self,
        spawn_points: List,
        enemies: List
    ) -> List[List[Tuple[int, int]]]:
        """
        推断敌人移动路径

        Returns:
            路径列表 [路径点列表]
        """
        paths = []
        center = (960, 540)  # 假设目标点在中心

        for spawn in spawn_points:
            # 简化路径：出生点 -> 中心
            path = [spawn.position, center]
            paths.append(path)

        return paths

    def _find_path_key_points(self, path: List[Tuple[int, int]]) -> List[Tuple[int, int]]:
        """找出路径上的关键点"""
        if len(path) < 2:
            return path

        key_points = []

        # 起点
        key_points.append(path[0])

        # 中间点
        for i in range(1, len(path)):
            prev = path[i-1]
            curr = path[i]

            # 每隔一定距离添加一个点
            dist = np.sqrt((curr[0] - prev[0])**2 + (curr[1] - prev[1])**2)

            if dist > 200:
                # 添加中间点
                mid_x = (prev[0] + curr[0]) // 2
                mid_y = (prev[1] + curr[1]) // 2
                key_points.append((mid_x, mid_y))

        # 终点
        key_points.append(path[-1])

        return key_points

    def _is_near_spawn(
        self,
        pos: Tuple[int, int],
        spawn_points: List,
        threshold: int = 150
    ) -> bool:
        """检查位置是否靠近出生点"""
        for spawn in spawn_points:
            dist = np.sqrt((pos[0] - spawn.position[0])**2 + (pos[1] - spawn.position[1])**2)
            if dist < threshold:
                return True
        return False

    def _select_turret_by_position(
        self,
        pos: Tuple[int, int],
        spawn_points: List
    ) -> str:
        """根据位置选择炮塔类型"""
        if self._is_near_spawn(pos, spawn_points):
            return 'frost'  # 出生点附近用减速炮塔

        # 默认使用优先级最高的
        return self.preferred_order[0] if self.preferred_order else 'laser'

    def update_strategy_based_on_wave(
        self,
        wave_number: int,
        enemy_types: List[str] = None
    ) -> PlacementStrategy:
        """
        根据波次更新策略

        Args:
            wave_number: 波次编号
            enemy_types: 敌人类型列表

        Returns:
            推荐的策略
        """
        # Boss波次使用进攻策略
        if enemy_types and 'boss' in enemy_types:
            return PlacementStrategy.AGGRESSIVE

        # 后期波次使用路径策略
        if wave_number > 10:
            return PlacementStrategy.PATH_BASED

        # 前期波次使用防御策略
        if wave_number < 5:
            return PlacementStrategy.DEFENSIVE

        # 默认平衡策略
        return PlacementStrategy.BALANCED

    def get_placement_summary(self, placements: List[Dict]) -> Dict:
        """获取布放方案摘要"""
        summary = {
            'total_turrets': len(placements),
            'turret_types': {},
            'avg_priority': 0,
        }

        for p in placements:
            turret_type = p['turret_type']
            if turret_type not in summary['turret_types']:
                summary['turret_types'][turret_type] = 0
            summary['turret_types'][turret_type] += 1
            summary['avg_priority'] += p['priority']

        if placements:
            summary['avg_priority'] /= len(placements)

        return summary


# 全局实例
_smart_placement: Optional[SmartPlacementEngine] = None


def get_smart_placement_engine(config_manager=None) -> SmartPlacementEngine:
    """获取智能布放引擎实例"""
    global _smart_placement
    if _smart_placement is None:
        _smart_placement = SmartPlacementEngine(config_manager)
    return _smart_placement