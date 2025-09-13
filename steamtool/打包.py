import os
import sys
import subprocess
import shutil
import platform

def check_dependencies():
    """检查必要的依赖包是否已安装"""
    required_packages = [
        "pyinstaller", 
        "flet>=0.219.0",
        "psutil", 
        "requests"
    ]
    missing_packages = []

    for package in required_packages:
        try:
            package_name = package.split('>=')[0].split('==')[0]
            __import__(package_name)
        except ImportError:
            missing_packages.append(package)

    return missing_packages

def install_packages(packages):
    """安装缺失的包"""
    for package in packages:
        print(f"正在安装 {package}...")
        try:
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", package],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
        except subprocess.CalledProcessError:
            print(f"安装 {package} 失败，尝试使用国内镜像...")
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", "-i", "https://pypi.tuna.tsinghua.edu.cn/simple", package]
            )

def copy_resource_files():
    """复制资源文件到当前目录"""
    # 定义资源文件的绝对路径
    icon_path = r"D:\打包\芙宁娜.ico"
    bg_image_path = r"D:\打包\赛飞儿.jpg"
    
    # 复制图标文件
    if os.path.exists(icon_path):
        try:
            shutil.copy2(icon_path, "芙宁娜.ico")
            print("已复制图标文件: 芙宁娜.ico")
        except PermissionError:
            print(f"警告: 图标文件被占用，无法复制: {icon_path}")
        except Exception as e:
            print(f"警告: 复制图标文件时出错: {e}")
    else:
        print(f"警告: 图标文件不存在: {icon_path}")
    
    # 复制背景图片文件
    if os.path.exists(bg_image_path):
        try:
            shutil.copy2(bg_image_path, "赛飞儿.jpg")
            print("已复制背景图片文件: 赛飞儿.jpg")
        except PermissionError:
            print(f"警告: 背景图片文件被占用，无法复制: {bg_image_path}")
        except Exception as e:
            print(f"警告: 复制背景图片文件时出错: {e}")
    else:
        print(f"警告: 背景图片文件不存在: {bg_image_path}")

def create_spec_file(script_name, icon_path=None):
    """创建PyInstaller spec文件，优化单文件打包（包含.pyd文件）"""
    current_dir = os.path.abspath('.')
    
    # 资源文件（与打包脚本同目录）
    image_files = [
        "赛飞儿.jpg",
        "芙宁娜.ico"
    ]
    
    # 收集资源文件
    data_files = []
    for file_name in image_files:
        file_path = os.path.join(current_dir, file_name)
        if os.path.exists(file_path):
            data_files.append((file_path, '.'))
            print(f"已添加资源文件: {file_path}")
        else:
            print(f"警告: 资源文件不存在: {file_path}")
    
    # 收集.pyd文件（关键：确保编译后的扩展被包含）
    pyd_files = [f for f in os.listdir(current_dir) if f.endswith('.pyd')]
    binaries = []
    for pyd in pyd_files:
        pyd_path = os.path.join(current_dir, pyd)
        binaries.append((pyd_path, '.'))
        print(f"已添加扩展文件: {pyd_path}")
    
    # Flet完整隐藏导入
    hidden_imports = [
        'flet', 'flet.runtime', 'flet.core', 'flet.canvas',
        'flet.control', 'flet.text', 'flet.container', 'flet.button',
        'flet.progress_bar', 'flet.text_field', 'flet.stack',
        'flet.column', 'flet.row', 'flet.divider', 'flet.snack_bar',
        'flet.theme', 'flet.colors', 'flet.alignment', 'flet.image',
        'flet.scroll', 'flet.border', 'flet.padding', 'flet.margin',
        'flet.font', 'flet.scale', 'flet.offset', 'flet.elevation',
        'psutil', 'requests', 'threading', 'json', 'zipfile', 'glob',
        'hashlib', 'time', 'os', 'datetime', 're', 'urllib.parse', 'sys',
        'asyncio', 'shutil', 'logging', 'pathlib', 'typing', 'winreg'
    ]
    
    # 单文件模式配置
    spec_content = f"""
# -*- mode: python ; coding: utf-8 -*-

import os
block_cipher = None

a = Analysis(
    ['{script_name}'],
    pathex=[os.path.abspath('.')],
    binaries={binaries},  # 包含所有.pyd文件
    datas={data_files},  # 包含所有资源
    hiddenimports={hidden_imports},
    hookspath=[],
    hooksconfig={{}},
    runtime_hooks=[],
    excludes=['tkinter', 'PyQt5', 'wxPython'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='{script_name.replace(".py", "")}',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # 无控制台窗口
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon={f"'{icon_path}'" if icon_path and os.path.exists(icon_path) else None},
)
"""

    spec_filename = f"{script_name.replace('.py', '')}.spec"
    with open(spec_filename, "w", encoding="utf-8") as f:
        f.write(spec_content)

    return spec_filename

def package_app(script_name, icon_path=None):
    """打包为单文件EXE"""
    if not os.path.exists(script_name):
        print(f"错误：未找到脚本文件 {script_name}")
        return False

    missing_packages = check_dependencies()
    if missing_packages:
        print("发现缺失的依赖包:", missing_packages)
        install_packages(missing_packages)

    # 复制资源文件到当前目录
    copy_resource_files()

    # 验证必要文件是否存在
    required_files = ["赛飞儿.jpg", "芙宁娜.ico"]
    missing_files = []
    for file in required_files:
        file_path = os.path.join(os.path.abspath('.'), file)
        if not os.path.exists(file_path):
            missing_files.append(file)
    
    if missing_files:
        print(f"警告: 以下必要文件不存在: {missing_files}")
        print("程序可能无法正常显示背景和图标")

    spec_file = create_spec_file(script_name, icon_path)

    print("开始打包单文件应用程序...")
    try:
        # 清理之前的构建
        shutil.rmtree("dist", ignore_errors=True)
        shutil.rmtree("build", ignore_errors=True)
        
        # 执行打包
        subprocess.check_call(
            [sys.executable, "-m", "PyInstaller", spec_file, "--clean"]
        )
        
        # 检查打包结果
        exe_name = f"{script_name.replace('.py', '.exe')}"
        exe_path = os.path.join("dist", exe_name)
        if os.path.exists(exe_path):
            print("单文件打包成功完成!")
            print(f"EXE文件位于: {exe_path}")
            return True
        else:
            print("打包失败：未生成EXE文件")
            return False
            
    except subprocess.CalledProcessError as e:
        print(f"打包过程中出错: {e}")
        return False
    except Exception as e:
        print(f"打包过程中出现未预期的错误: {e}")
        return False

def cleanup(keep_spec=False):
    """清理临时文件"""
    temp_dirs = ["build", "__pycache__"]
    for dir_name in temp_dirs:
        if os.path.exists(dir_name):
            try:
                shutil.rmtree(dir_name)
                print(f"已删除临时目录: {dir_name}")
            except Exception as e:
                print(f"删除目录 {dir_name} 失败: {e}")
    
    if not keep_spec:
        spec_files = [f for f in os.listdir('.') if f.endswith('.spec')]
        for spec_file in spec_files:
            try:
                os.remove(spec_file)
                print(f"已删除spec文件: {spec_file}")
            except Exception as e:
                print(f"删除spec文件 {spec_file} 失败: {e}")

if __name__ == "__main__":
    if platform.system() != "Windows":
        print("错误：此打包脚本仅支持Windows系统")
        sys.exit(1)

    # 使用test3.py作为入口脚本
    script_to_package = "test3.py"
    icon_file = "芙宁娜.ico" if os.path.exists("芙宁娜.ico") else None

    # 检查入口脚本是否存在
    if not os.path.exists(script_to_package):
        print(f"错误：未找到入口脚本 {script_to_package}")
        sys.exit(1)

    print("清理之前的构建文件...")
    cleanup(keep_spec=False)

    success = package_app(script_to_package, icon_file)

    if success:
        print("\n单文件打包完成!")
        print(f"可执行文件位置: dist/{script_to_package.replace('.py', '.exe')}")
        print("注意: 首次运行可能会稍慢（需要解压资源）")
        print("程序可独立运行，无需任何额外文件")
    else:
        print("\n打包失败，请检查错误信息并重试")

    try:
        response = input("\n是否清理打包临时文件? (y/n): ")
        if response.lower() == "y":
            cleanup(keep_spec=True)
            print("临时文件已清理")
    except KeyboardInterrupt:
        print("\n用户中断，退出程序")