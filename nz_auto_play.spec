# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[
         ('config/config.json', 'config'),
    ],
hiddenimports=[
        # 核心依赖
        'cv2',
        'numpy',
        'mss',
        'pyautogui',
        'tkinter',
        'logging',
        'threading',
        'json',
        'time',
        'random',
        'pathlib',
        'math',
        'enum',
        # 核心模块
        'core',
        'core.config_manager',
        'core.screenshot',
        'core.recognizer',
        'core.controller',
        'core.scene_recognizer',
        'core.anti_detect',
        'core.auto_scanner',
        'core.smart_placement',
        'core.window_manager',
        'core.coordinate_scaler',
        'core.resource_manager',
        'core.game_detector',
        # 游戏逻辑模块
        'game_logic',
        'game_logic.turret_manager',
        'game_logic.skill_manager',
        'game_logic.battle_manager',
        'game_logic.enhanced_battle',
        'game_logic.auto_battle',
        # UI模块
        'ui',
        'ui.gui',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

# 打包为单文件
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='逆战自动挂机',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,  # 无控制台窗口
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='逆战自动挂机',
)