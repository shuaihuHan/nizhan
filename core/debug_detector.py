# -*- coding: utf-8 -*-
"""
调试检测器 - 用于诊断游戏识别问题
帮助用户找到正确的颜色参数和阈值
"""

import cv2
import numpy as np
from typing import Dict, List, Tuple, Optional
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class DebugDetector:
    """
    调试检测器
    用于分析游戏截图并输出诊断信息
    """

    def __init__(self, config_manager=None):
        self.config = config_manager

    def analyze_screenshot(self, image: np.ndarray, save_debug_images: bool = True) -> Dict:
        """
        分析截图，输出详细的诊断信息

        Args:
            image: 游戏截图
            save_debug_images: 是否保存调试图片

        Returns:
            诊断结果字典
        """
        if image is None:
            return {'error': '截图为None'}

        h, w = image.shape[:2]
        results = {
            'image_size': (w, h),
            'channels': image.shape[2] if len(image.shape) > 2 else 1,
            'color_analysis': {},
            'features': {},
            'recommendations': []
        }

        try:
            # 转换为HSV便于颜色分析
            hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

            # ======== 颜色分析 ========
            results['color_analysis'] = self._analyze_colors(image, hsv, gray)

            # ======== 特征分析 ========
            results['features'] = self._analyze_features(image, hsv, gray)

            # ======== 生成建议 ========
            results['recommendations'] = self._generate_recommendations(results)

            # ======== 保存调试图片 ========
            if save_debug_images:
                self._save_debug_images(image, hsv, gray, results)

        except Exception as e:
            logger.error(f"分析失败: {e}")
            results['error'] = str(e)

        return results

    def _analyze_colors(self, image: np.ndarray, hsv: np.ndarray, gray: np.ndarray) -> Dict:
        """分析图像中的颜色分布"""
        h, w = image.shape[:2]

        # 定义常见颜色范围
        color_ranges = {
            'red': ([0, 100, 100], [10, 255, 255]),
            'red_dark': ([160, 100, 100], [180, 255, 255]),
            'orange': ([10, 120, 120], [30, 255, 255]),
            'yellow': ([20, 100, 100], [40, 255, 255]),
            'green': ([40, 100, 100], [80, 255, 255]),
            'cyan': ([80, 50, 50], [100, 255, 255]),
            'blue': ([90, 50, 50], [130, 255, 255]),
            'purple': ([130, 100, 100], [150, 255, 255]),
            'white': ([0, 0, 200], [180, 50, 255]),
            'black': ([0, 0, 0], [180, 255, 50]),
            'gray': ([0, 0, 50], [180, 50, 200]),
        }

        color_ratios = {}

        for color_name, (lower, upper) in color_ranges.items():
            lower = np.array(lower)
            upper = np.array(upper)
            mask = cv2.inRange(hsv, lower, upper)
            ratio = np.sum(mask > 0) / (h * w)
            color_ratios[color_name] = {
                'ratio': float(ratio),
                'percentage': f"{ratio*100:.2f}%",
                'pixel_count': int(np.sum(mask > 0))
            }

        # 亮度分析
        avg_brightness = np.mean(gray)
        dark_ratio = np.sum(gray < 80) / (h * w)
        bright_ratio = np.sum(gray > 180) / (h * w)

        color_analysis = {
            'color_distribution': color_ratios,
            'brightness': {
                'average': float(avg_brightness),
                'dark_ratio': float(dark_ratio),  # < 80
                'bright_ratio': float(bright_ratio),  # > 180
                'mid_ratio': float(1 - dark_ratio - bright_ratio)
            }
        }

        return color_analysis

    def _analyze_features(self, image: np.ndarray, hsv: np.ndarray, gray: np.ndarray) -> Dict:
        """分析图像的特征"""
        h, w = image.shape[:2]

        # 边缘检测
        edges = cv2.Canny(gray, 50, 150)
        edge_ratio = np.sum(edges > 0) / (h * w)

        # 颜色丰富度（方差）
        block_vars = []
        for i in range(4):
            for j in range(4):
                block = image[i*h//4:(i+1)*h//4, j*w//4:(j+1)*w//4]
                if block.size > 0:
                    var = np.var(block.astype(float))
                    block_vars.append(var)

        color_variance = float(np.mean(block_vars)) if block_vars else 0

        # 对比度
        contrast = float(np.std(gray))

        # 直方图均匀性
        hist = cv2.calcHist([gray], [0], None, [256], [0, 256])
        hist_uniformity = float(np.std(hist))

        features = {
            'edge': {
                'ratio': float(edge_ratio),
                'density': f"{edge_ratio*100:.2f}%"
            },
            'color_variance': {
                'value': color_variance,
                'level': 'high' if color_variance > 2000 else 'medium' if color_variance > 500 else 'low'
            },
            'contrast': {
                'value': float(contrast),
                'level': 'high' if contrast > 50 else 'medium' if contrast > 20 else 'low'
            },
            'histogram_uniformity': float(hist_uniformity)
        }

        return features

    def _generate_recommendations(self, analysis: Dict) -> List[str]:
        """生成改进建议"""
        recommendations = []

        colors = analysis['color_analysis']['color_distribution']
        brightness = analysis['color_analysis']['brightness']
        features = analysis['features']

        # 颜色建议
        top_colors = sorted(colors.items(), key=lambda x: x[1]['ratio'], reverse=True)[:3]
        recommendations.append(f"🎨 主要颜色: {', '.join([f'{name}({c[\"percentage\"]})' for name, c in top_colors])}")

        # 亮度建议
        if brightness['dark_ratio'] > 0.5:
            recommendations.append("🌑 图像较暗 - 可能是游戏主菜单或战斗场景")
        elif brightness['bright_ratio'] > 0.3:
            recommendations.append("☀️  图像较亮 - 可能是明亮的UI界面")
        else:
            recommendations.append("⚖️  图像亮度适中 - 正常游戏画面")

        # 边缘建议
        edge_ratio = features['edge']['ratio']
        if edge_ratio < 0.05:
            recommendations.append(f"⚠️  边缘少 ({edge_ratio*100:.2f}%) - 画面可能过于平坦")
        elif edge_ratio > 0.15:
            recommendations.append(f"✅ 边缘适中 ({edge_ratio*100:.2f}%) - 画面细节丰富")
        else:
            recommendations.append(f"📊 边缘密度: {edge_ratio*100:.2f}%")

        # 颜色丰富度
        if features['color_variance']['value'] > 2000:
            recommendations.append(f"✨ 颜色丰富度高 - 游戏画面可能包含丰富细节")
        elif features['color_variance']['value'] > 500:
            recommendations.append(f"📈 颜色丰富度中等 - 可能是游戏UI或主菜单")
        else:
            recommendations.append(f"⚠️  颜色丰富度低 - 可能不是游戏画面")

        return recommendations

    def _save_debug_images(self, image: np.ndarray, hsv: np.ndarray, gray: np.ndarray, analysis: Dict):
        """保存调试图片"""
        debug_dir = Path('debug_screenshots')
        debug_dir.mkdir(exist_ok=True)

        try:
            # 保存原始图片
            cv2.imwrite(str(debug_dir / '00_original.png'), image)

            # 保存灰度图
            cv2.imwrite(str(debug_dir / '01_gray.png'), gray)

            # 保存各颜色通道
            b, g, r = cv2.split(image)
            cv2.imwrite(str(debug_dir / '02_blue_channel.png'), b)
            cv2.imwrite(str(debug_dir / '03_green_channel.png'), g)
            cv2.imwrite(str(debug_dir / '04_red_channel.png'), r)

            # 保存边缘检测
            edges = cv2.Canny(gray, 50, 150)
            cv2.imwrite(str(debug_dir / '05_edges.png'), edges)

            # 保存主要颜色掩码
            color_masks = {
                'blue': ([90, 50, 50], [130, 255, 255]),
                'red': ([0, 100, 100], [10, 255, 255]),
                'green': ([40, 100, 100], [80, 255, 255]),
            }

            for idx, (color_name, (lower, upper)) in enumerate(color_masks.items()):
                lower = np.array(lower)
                upper = np.array(upper)
                mask = cv2.inRange(hsv, lower, upper)
                cv2.imwrite(str(debug_dir / f'06_mask_{color_name}.png'), mask)

            logger.info(f"调试图片已保存到 {debug_dir}")

        except Exception as e:
            logger.error(f"保存调试图片失败: {e}")

    def print_analysis_report(self, analysis: Dict):
        """打印详细的分析报告"""
        print("\n" + "=" * 70)
        print("🔍 游戏识别诊断报告")
        print("=" * 70)

        if 'error' in analysis:
            print(f"❌ 错误: {analysis['error']}")
            return

        # 图片信息
        print(f"\n📸 图片信息:")
        print(f"  分辨率: {analysis['image_size'][0]}x{analysis['image_size'][1]}")
        print(f"  通道数: {analysis['channels']}")

        # 颜色分析
        print(f"\n🎨 颜色分析:")
        colors = analysis['color_analysis']['color_distribution']
        for color_name, color_data in sorted(colors.items(), key=lambda x: x[1]['ratio'], reverse=True)[:5]:
            print(f"  {color_name:12} : {color_data['percentage']:>8} ({color_data['pixel_count']:>7} 像素)")

        # 亮度分析
        print(f"\n☀️  亮度分析:")
        brightness = analysis['color_analysis']['brightness']
        print(f"  平均亮度: {brightness['average']:.1f}")
        print(f"  暗色区域: {brightness['dark_ratio']*100:.1f}%")
        print(f"  亮色区域: {brightness['bright_ratio']*100:.1f}%")
        print(f"  中间色调: {brightness['mid_ratio']*100:.1f}%")

        # 特征分析
        print(f"\n📊 特征分析:")
        features = analysis['features']
        print(f"  边缘密度: {features['edge']['density']}")
        print(f"  颜色丰富度: {features['color_variance']['value']:.0f} ({features['color_variance']['level']})")
        print(f"  对比度: {features['contrast']['value']:.1f} ({features['contrast']['level']})")

        # 建议
        print(f"\n💡 诊断建议:")
        for rec in analysis['recommendations']:
            print(f"  {rec}")

        print("\n" + "=" * 70 + "\n")


def diagnose_game_recognition(screenshot_path: str = None, config_manager=None):
    """
    诊断游戏识别问题的快速函数

    Args:
        screenshot_path: 截图文件路径，如果为None则捕获当前屏幕
        config_manager: 配置管理器
    """
    detector = DebugDetector(config_manager)

    # 获取截图
    if screenshot_path and Path(screenshot_path).exists():
        image = cv2.imread(screenshot_path)
        print(f"分析文件: {screenshot_path}")
    else:
        # 捕获当前屏幕
        try:
            import mss
            with mss.mss() as sct:
                monitor = sct.monitors[1]
                screenshot = sct.grab(monitor)
                image = np.array(screenshot)
                image = cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)
                print("分析当前屏幕...")
        except Exception as e:
            print(f"❌ 无法获取屏幕截图: {e}")
            return

    if image is None:
        print("❌ 截图获取失败")
        return

    # 分析
    analysis = detector.analyze_screenshot(image)
    detector.print_analysis_report(analysis)

    return analysis
