# -*- coding: utf-8 -*-
"""
GUI界面模块
使用tkinter创建图形界面
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import threading
import logging
from typing import Optional, Callable
from pathlib import Path


class LogHandler(logging.Handler):
    """自定义日志处理器，用于将日志输出到界面"""

    def __init__(self, text_widget: scrolledtext.ScrolledText):
        super().__init__()
        self.text_widget = text_widget
        self.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))

    def emit(self, record: logging.LogRecord) -> None:
        """输出日志到界面"""
        try:
            msg = self.format(record) + '\n'
            # 根据日志级别设置颜色
            tag = 'info'
            if record.levelno >= logging.ERROR:
                tag = 'error'
            elif record.levelno >= logging.WARNING:
                tag = 'warning'
            elif record.levelno >= logging.DEBUG:
                tag = 'debug'

            def append_text():
                self.text_widget.insert(tk.END, msg, tag)
                self.text_widget.see(tk.END)

            # 在主线程中更新界面
            self.text_widget.after(0, append_text)
        except Exception:
            self.handleError(record)


class AutoPlayUI:
    """自动挂机UI类"""

    def __init__(self, config_manager, battle_manager):
        """
        初始化UI

        Args:
            config_manager: 配置管理器
            battle_manager: 战斗管理器
        """
        self.config = config_manager
        self.battle_manager = battle_manager

        # 创建主窗口
        self.root = tk.Tk()
        self.root.title("逆战：未来 - 自动挂机工具")
        self.root.geometry(f"{config_manager.get('ui.window_width', 600)}x{config_manager.get('ui.window_height', 700)}")
        self.root.resizable(False, False)

        # 变量
        self.running = tk.BooleanVar(value=False)
        self.paused = tk.BooleanVar(value=False)
        self.auto_start = tk.BooleanVar(value=config_manager.get('auto_play.auto_start', True))
        self.auto_place = tk.BooleanVar(value=config_manager.get('auto_play.auto_place_turrets', True))
        self.auto_upgrade = tk.BooleanVar(value=config_manager.get('auto_play.auto_upgrade_turrets', True))
        self.auto_skill = tk.BooleanVar(value=config_manager.get('auto_play.auto_release_skills', True))
        self.auto_restart = tk.BooleanVar(value=config_manager.get('auto_play.auto_restart', True))

        # 创建界面
        self._create_widgets()

        # 绑定关闭事件
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _create_widgets(self) -> None:
        """创建界面组件"""
        # 主框架
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # ===== 标题 =====
        title_label = ttk.Label(
            main_frame,
            text="🎮 逆战：未来 自动挂机工具",
            font=("Microsoft YaHei", 16, "bold")
        )
        title_label.pack(pady=(0, 10))

        # ===== 状态显示 =====
        status_frame = ttk.LabelFrame(main_frame, text="运行状态", padding="5")
        status_frame.pack(fill=tk.X, pady=5)

        self.status_label = ttk.Label(
            status_frame,
            text="状态: 待机",
            font=("Microsoft YaHei", 12)
        )
        self.status_label.pack()

        self.round_label = ttk.Label(
            status_frame,
            text="当前回合: 0 / 总回合: 0",
            font=("Microsoft YaHei", 10)
        )
        self.round_label.pack()

        # ===== 控制按钮 =====
        control_frame = ttk.LabelFrame(main_frame, text="控制", padding="5")
        control_frame.pack(fill=tk.X, pady=5)

        btn_row = ttk.Frame(control_frame)
        btn_row.pack()

        self.start_btn = ttk.Button(
            btn_row,
            text="▶ 开始",
            command=self._on_start,
            width=10
        )
        self.start_btn.pack(side=tk.LEFT, padx=5)

        self.pause_btn = ttk.Button(
            btn_row,
            text="⏸ 暂停",
            command=self._on_pause,
            state=tk.DISABLED,
            width=10
        )
        self.pause_btn.pack(side=tk.LEFT, padx=5)

        self.stop_btn = ttk.Button(
            btn_row,
            text="⏹ 停止",
            command=self._on_stop,
            state=tk.DISABLED,
            width=10
        )
        self.stop_btn.pack(side=tk.LEFT, padx=5)

        # ===== 功能选项 =====
        option_frame = ttk.LabelFrame(main_frame, text="功能选项", padding="5")
        option_frame.pack(fill=tk.X, pady=5)

        ttk.Checkbutton(
            option_frame,
            text="自动开始战斗",
            variable=self.auto_start
        ).pack(anchor=tk.W)

        ttk.Checkbutton(
            option_frame,
            text="自动放置炮塔",
            variable=self.auto_place
        ).pack(anchor=tk.W)

        ttk.Checkbutton(
            option_frame,
            text="自动升级炮塔",
            variable=self.auto_upgrade
        ).pack(anchor=tk.W)

        ttk.Checkbutton(
            option_frame,
            text="自动释放技能",
            variable=self.auto_skill
        ).pack(anchor=tk.W)

        ttk.Checkbutton(
            option_frame,
            text="自动重新开始",
            variable=self.auto_restart
        ).pack(anchor=tk.W)

        # ===== 配置区域 =====
        config_frame = ttk.LabelFrame(main_frame, text="快捷配置", padding="5")
        config_frame.pack(fill=tk.X, pady=5)

        # 随机延迟范围
        delay_frame = ttk.Frame(config_frame)
        delay_frame.pack(fill=tk.X, pady=2)

        ttk.Label(delay_frame, text="点击延迟(秒):").pack(side=tk.LEFT)

        self.delay_min_var = tk.StringVar(value="0.1")
        self.delay_max_var = tk.StringVar(value="0.3")

        ttk.Entry(delay_frame, textvariable=self.delay_min_var, width=5).pack(side=tk.LEFT, padx=2)
        ttk.Label(delay_frame, text="~").pack(side=tk.LEFT)
        ttk.Entry(delay_frame, textvariable=self.delay_max_var, width=5).pack(side=tk.LEFT, padx=2)

        # 偏移范围
        offset_frame = ttk.Frame(config_frame)
        offset_frame.pack(fill=tk.X, pady=2)

        ttk.Label(offset_frame, text="点击偏移(像素):").pack(side=tk.LEFT)

        self.offset_min_var = tk.StringVar(value="5")
        self.offset_max_var = tk.StringVar(value="15")

        ttk.Entry(offset_frame, textvariable=self.offset_min_var, width=5).pack(side=tk.LEFT, padx=2)
        ttk.Label(offset_frame, text="~").pack(side=tk.LEFT)
        ttk.Entry(offset_frame, textvariable=self.offset_max_var, width=5).pack(side=tk.LEFT, padx=2)

        # 保存配置按钮
        ttk.Button(
            config_frame,
            text="💾 保存配置",
            command=self._save_config
        ).pack(pady=5)

        # ===== 日志区域 =====
        log_frame = ttk.LabelFrame(main_frame, text="运行日志", padding="5")
        log_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        # 创建日志文本框
        self.log_text = scrolledtext.ScrolledText(
            log_frame,
            height=15,
            font=("Consolas", 9),
            wrap=tk.WORD
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)

        # 配置日志标签颜色
        self.log_text.tag_config('info', foreground='white')
        self.log_text.tag_config('warning', foreground='orange')
        self.log_text.tag_config('error', foreground='red')
        self.log_text.tag_config('debug', foreground='gray')

        # ===== 底部提示 =====
        footer_label = ttk.Label(
            main_frame,
            text="提示: 请确保游戏窗口在屏幕可见区域",
            font=("Microsoft YaHei", 8),
            foreground="gray"
        )
        footer_label.pack(pady=(5, 0))

    def setup_logging(self, logger: logging.Logger) -> None:
        """
        设置日志处理器

        Args:
            logger: 日志记录器
        """
        # 添加UI日志处理器
        handler = LogHandler(self.log_text)
        logger.addHandler(handler)

        # 设置日志级别
        log_level = self.config.get('log.level', 'INFO')
        logger.setLevel(getattr(logging, log_level, logging.INFO))

    def _on_start(self) -> None:
        """开始按钮点击事件"""
        # 更新配置
        self._apply_config()

        # 启动战斗
        self.running.set(True)
        self.battle_manager.set_running(True)

        # 更新界面状态
        self.start_btn.config(state=tk.DISABLED)
        self.pause_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.NORMAL)
        self._update_status("运行中")

        # 在新线程中运行
        thread = threading.Thread(target=self.battle_manager.run_battle_loop, daemon=True)
        thread.start()

    def _on_pause(self) -> None:
        """暂停按钮点击事件"""
        if self.paused.get():
            # 继续
            self.paused.set(False)
            self.battle_manager.set_paused(False)
            self.pause_btn.config(text="⏸ 暂停")
            self._update_status("运行中")
        else:
            # 暂停
            self.paused.set(True)
            self.battle_manager.set_paused(True)
            self.pause_btn.config(text="▶ 继续")
            self._update_status("已暂停")

    def _on_stop(self) -> None:
        """停止按钮点击事件"""
        self.running.set(False)
        self.paused.set(False)
        self.battle_manager.stop()

        # 更新界面状态
        self.start_btn.config(state=tk.NORMAL)
        self.pause_btn.config(state=tk.DISABLED)
        self.pause_btn.config(text="⏸ 暂停")
        self.stop_btn.config(state=tk.DISABLED)
        self._update_status("已停止")

    def _on_close(self) -> None:
        """窗口关闭事件"""
        if messagebox.askokcancel("退出", "确定要退出吗？"):
            self.battle_manager.stop()
            self.root.destroy()

    def _apply_config(self) -> None:
        """应用界面配置到管理器"""
        # 更新自动播放配置
        self.config.set('auto_play.auto_start', self.auto_start.get())
        self.config.set('auto_play.auto_place_turrets', self.auto_place.get())
        self.config.set('auto_play.auto_upgrade_turrets', self.auto_upgrade.get())
        self.config.set('auto_play.auto_release_skills', self.auto_skill.get())
        self.config.set('auto_play.auto_restart', self.auto_restart.get())

        # 更新控制配置
        try:
            delay_min = float(self.delay_min_var.get())
            delay_max = float(self.delay_max_var.get())
            self.config.set('control.random_delay_range', [delay_min, delay_max])
        except ValueError:
            pass

        try:
            offset_min = int(self.offset_min_var.get())
            offset_max = int(self.offset_max_var.get())
            self.config.set('control.random_offset_range', [offset_min, offset_max])
        except ValueError:
            pass

        # 同步到战斗管理器
        self.battle_manager.auto_start = self.auto_start.get()
        self.battle_manager.auto_place_turrets = self.auto_place.get()
        self.battle_manager.auto_upgrade_turrets = self.auto_upgrade.get()
        self.battle_manager.auto_release_skills = self.auto_skill.get()
        self.battle_manager.auto_restart = self.auto_restart.get()

    def _save_config(self) -> None:
        """保存配置"""
        self._apply_config()
        self.config.save()
        messagebox.showinfo("保存成功", "配置已保存！")

    def _update_status(self, status: str) -> None:
        """
        更新状态显示

        Args:
            status: 状态文本
        """
        self.status_label.config(text=f"状态: {status}")

    def update_rounds(self, current: int, total: int) -> None:
        """
        更新回合显示

        Args:
            current: 当前回合
            total: 总回合数
        """
        self.round_label.config(text=f"当前回合: {current} / 总回合: {total}")

    def run(self) -> None:
        """运行UI"""
        self.root.mainloop()
