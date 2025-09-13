import hashlib, time, requests, json, os, zipfile, re, threading, datetime, glob, psutil, sys
import flet as ft
from urllib.parse import unquote
import asyncio
import shutil
import logging
from pathlib import Path
from typing import List, Optional

# -------------------- Steam部署类 --------------------
class SteamDeploy:
    def __init__(self, steam_path: Optional[Path] = None):
        self.steam_path = steam_path
        self.stplug_path: Optional[Path] = None
        self.depotcache_path: Optional[Path] = None

    # 获取Steam安装路径
    def get_steam_path(self) -> Optional[Path]:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam') as key:
                return Path(winreg.QueryValueEx(key, 'SteamPath')[0])
        except Exception:
            # 尝试常见安装路径
            for p in map(Path, ["C:/Program Files (x86)/Steam", "D:/Steam", "E:/Steam"]):
                if p.exists():
                    return p
        return None

    # 初始化路径
    def init_paths(self) -> bool:
        if not self.steam_path:
            self.steam_path = self.get_steam_path()
        if not self.steam_path or not self.steam_path.exists():
            return False
        self.stplug_path = self.steam_path / 'config' / 'stplug-in'
        self.depotcache_path = self.steam_path / 'depotcache'
        self.stplug_path.mkdir(parents=True, exist_ok=True)
        self.depotcache_path.mkdir(parents=True, exist_ok=True)
        return True

    # 部署Lua文件
    async def deploy_lua(self, src: Path, add_log_func) -> bool:
        dst = self.stplug_path / f"{src.stem}.lua"
        try:
            shutil.copy2(src, dst)
            add_log_func(f"✅ 已部署Lua文件: {src.name} -> {dst.name}")
            return True
        except Exception as e:
            add_log_func(f"❌ Lua部署失败 {src.name}: {str(e)}")
            return False

    # 部署Manifest文件
    async def deploy_manifest(self, src: Path, add_log_func) -> bool:
        dst = self.depotcache_path / src.name
        try:
            shutil.copy2(src, dst)
            add_log_func(f"✅ 已部署Manifest文件: {src.name} -> {dst.name}")
            return True
        except Exception as e:
            add_log_func(f"❌ Manifest部署失败 {src.name}: {str(e)}")
            return False

    # 部署ZIP文件
    async def deploy_zip(self, src: Path, add_log_func) -> bool:
        temp = Path("temp_deploy") / src.stem
        temp.mkdir(parents=True, exist_ok=True)
        try:
            with zipfile.ZipFile(src, 'r') as zf:
                zf.extractall(temp)
            tasks: List[asyncio.Task] = []
            for lua in temp.rglob("*.lua"):
                tasks.append(asyncio.create_task(self.deploy_lua(lua, add_log_func)))
            for mf in temp.rglob("*.manifest"):
                tasks.append(asyncio.create_task(self.deploy_manifest(mf, add_log_func)))
            if tasks:
                await asyncio.gather(*tasks)
            add_log_func(f"✅ ZIP包处理完成: {src.name}")
            return True
        except Exception as e:
            add_log_func(f"❌ ZIP部署失败 {src.name}: {str(e)}")
            return False
        finally:
            shutil.rmtree(temp, ignore_errors=True)

    # 重启Steam
    def restart_steam(self, add_log_func) -> bool:
        exe = self.steam_path / "steam.exe"
        if not exe.exists():
            add_log_func("❌ 找不到Steam可执行文件")
            return False
        os.system("taskkill /f /im steam.exe 2>nul")
        os.startfile(str(exe))
        add_log_func("🔄 Steam已重启")
        return True

    # 统一部署入口
    async def deploy_folder(self, folder: Path, add_log_func) -> bool:
        if not self.init_paths():
            add_log_func("❌ 无法定位Steam安装目录")
            return False

        add_log_func(f"📁 开始处理下载目录: {folder}")

        lua_files = list(folder.rglob("*.lua"))
        manifest_files = list(folder.rglob("*.manifest"))
        zip_files = list(folder.rglob("*.zip"))

        add_log_func(f"📊 找到 {len(lua_files)} 个Lua文件, {len(manifest_files)} 个Manifest文件, {len(zip_files)} 个ZIP文件")

        tasks: List[asyncio.Task] = []
        for f in lua_files:
            tasks.append(asyncio.create_task(self.deploy_lua(f, add_log_func)))
        for f in manifest_files:
            tasks.append(asyncio.create_task(self.deploy_manifest(f, add_log_func)))
        for f in zip_files:
            tasks.append(asyncio.create_task(self.deploy_zip(f, add_log_func)))

        if not tasks:
            add_log_func("⚠️ 未找到任何 .lua / .manifest / .zip 文件")
            return False

        await asyncio.gather(*tasks)
        return True

# -------------------- 主程序 --------------------
def get_resource_path(relative_path):
    """获取资源绝对路径"""
    try:
        # PyInstaller创建临时文件夹，存储路径在_MEIPASS中
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    
    return os.path.join(base_path, relative_path)

def build_background():
    """构建背景容器"""
    try:
        # 获取资源路径
        image_path = get_resource_path("赛飞儿.jpg")
        
        # 检查文件是否存在
        if os.path.exists(image_path):
            return ft.Container(
                expand=True,
                bgcolor=ft.Colors.GREY_900,
                image=ft.DecorationImage(
                    src=image_path,
                    fit=ft.ImageFit.COVER,
                    alignment=ft.alignment.center,
                    opacity=0.25,
                ),
            )
        else:
            # 如果图片不存在，使用纯色背景
            print(f"背景图片未找到: {image_path}")
            return ft.Container(expand=True, bgcolor=ft.Colors.GREY_900)
    except Exception as e:
        print(f"背景图片加载失败: {e}")
        return ft.Container(expand=True, bgcolor=ft.Colors.GREY_900)

def main(page: ft.Page):
    # 设置窗口图标
    try:
        icon_path = get_resource_path("芙宁娜.ico")
        if os.path.exists(icon_path):
            page.window.icon = icon_path
    except Exception as e:
        print(f"图标加载失败: {e}")
    
    page.title = "STEAM清单下载程序"
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = "#1a1b1e"
    page.padding = 20
    page.vertical_alignment = ft.MainAxisAlignment.START
    page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
    page.window.min_width = 800  # 增大最小宽度，让界面更舒展
    page.window.min_height = 700
    background_container = build_background()

    # 系统信息组件
    cpu_usage = ft.Text("CPU: 0%", size=12, color=ft.Colors.GREY_400)
    memory_usage = ft.Text("内存: 0%", size=12, color=ft.Colors.GREY_400)
    disk_usage = ft.Text("磁盘: 0%", size=12, color=ft.Colors.GREY_400)
    
    # 时间显示组件
    current_time = ft.Text(
        "", 
        size=14, 
        color=ft.Colors.GREY_400, 
        weight=ft.FontWeight.BOLD,
        overflow=ft.TextOverflow.ELLIPSIS
    )

    # 日志相关变量
    log_entries = []
    log_visible = True
    # 优化进度条样式
    download_progress = ft.ProgressBar(
        width=600,  # 增加进度条宽度
        value=0,
        visible=False,
        height=8,
        color=ft.Colors.BLUE_500,
        bgcolor=ft.Colors.GREY_700
    )
    download_status = ft.Text("", color=ft.Colors.WHITE, visible=False)
    download_cancel = False

    # 重启确认对话框
    restart_dialog = ft.AlertDialog(
        modal=True,
        title=ft.Text("清单部署完成"),
        content=ft.Text("是否立即重启 Steam？"),
        actions=[
            ft.TextButton("是", on_click=lambda e: restart_steam_confirm(True)),
            ft.TextButton("否", on_click=lambda e: restart_steam_confirm(False)),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    )

    # 日志处理函数
    def add_log(message):
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        log_entry = f"[{timestamp}] {message}"
        log_entries.append(log_entry)
        # 显示更多日志条目
        log_display.value = "\n".join(log_entries[-15:])
        log_display.update()
        page.update()

    def ensure_download_dir():
        DOWNLOAD_DIR = "download"
        if not os.path.exists(DOWNLOAD_DIR):
            try:
                os.makedirs(DOWNLOAD_DIR)
                add_log(f"已创建下载目录: {DOWNLOAD_DIR}")
                return True
            except Exception as e:
                add_log(f"创建下载目录失败: {str(e)}")
                page.snack_bar = ft.SnackBar(ft.Text("创建下载目录失败，请检查权限"))
                page.snack_bar.open = True
                return False
        return True

    # 系统信息更新函数
    def update_system_info():
        while True:
            try:
                cpu_percent = psutil.cpu_percent()
                memory_percent = psutil.virtual_memory().percent
                disk_percent = psutil.disk_usage('/').percent
                cpu_usage.value = f"CPU: {cpu_percent}%"
                memory_usage.value = f"内存: {memory_percent}%"
                disk_usage.value = f"磁盘: {disk_percent}%"
                cpu_usage.update()
                memory_usage.update()
                disk_usage.update()
                time.sleep(2)
            except:
                pass

    # 时间更新函数
    def update_time():
        while True:
            try:
                now = datetime.datetime.now()
                if page.window.width < 650:
                    current_time.value = now.strftime("%m-%d %H:%M")
                elif page.window.width < 800:
                    current_time.value = now.strftime("%Y-%m-%d %H:%M")
                else:
                    current_time.value = now.strftime("%Y-%m-%d %H:%M:%S")
                current_time.update()
                time.sleep(1)
            except:
                pass

    # 日志控制函数
    def toggle_logs(e):
        nonlocal log_visible
        log_visible = not log_visible
        log_content_container.visible = log_visible
        toggle_logs_btn.text = "显示日志" if not log_visible else "隐藏日志"
        page.update()

    def clear_logs(e):
        log_entries.clear()
        log_display.value = ""
        log_display.update()
        page.update()

    # 按钮动画效果
    def animate_button_hover(e):
        is_red_button = e.control.data == "red"
        
        if e.data == "true":
            e.control.offset = ft.Offset(0, -0.1)
            e.control.scale = ft.Scale(1.05)
            e.control.elevation = 20
            
            if is_red_button:
                e.control.bgcolor = ft.Colors.RED_600
            else:
                e.control.bgcolor = ft.Colors.BLUE_600
        else:
            e.control.offset = ft.Offset(0, 0)
            e.control.scale = ft.Scale(1)
            e.control.elevation = 5
            
            if is_red_button:
                e.control.bgcolor = ft.Colors.RED_700
            else:
                e.control.bgcolor = ft.Colors.BLUE_700
        e.control.update()

    # 取消下载函数
    def cancel_download(e):
        nonlocal download_cancel
        download_cancel = True
        add_log("下载已取消")
        download_progress.visible = False
        download_status.visible = False
        cancel_btn.visible = False
        page.update()

    # 文件处理函数
    def delete_instruction_file():
        try:
            instruction_files = glob.glob(os.path.join("download", "**", "使用说明.txt"), recursive=True)
            for file_path in instruction_files:
                try:
                    os.remove(file_path)
                except Exception:
                    pass
            return len(instruction_files) > 0
        except Exception:
            return False

    def extract_zip(filepath, extract_to=None):
        if extract_to is None:
            extract_to = "download"
        try:
            with zipfile.ZipFile(filepath, 'r') as zip_ref:
                file_list = zip_ref.namelist()
                for file in file_list:
                    zip_ref.extract(file, extract_to)
            os.remove(filepath)
            add_log(f"已解压并删除源文件: {os.path.basename(filepath)}")
            delete_instruction_file()
            return True
        except zipfile.BadZipFile:
            add_log("错误: 文件不是有效的ZIP文件")
            return False
        except Exception as e:
            add_log(f"解压失败: {e}")
            return False

    # 签名生成函数
    def get_secret_key_parts():
        p1 = "89" + "32m"
        p2 = "fo" + "iOI#M"
        p3 = "Om" + "ff42m"
        p4 = "iog" + "poa"
        return ''.join([p1, p2, p3, p4])

    def generate_signature(app_id, timestamp):
        params = {
            "appId": app_id,
            "timestamp": timestamp,
        }
        sorted_params = {}
        for key in sorted(params.keys()):
            sorted_params[key] = params[key]
        sorted_params['key'] = get_secret_key_parts()
        sign_string = '&'.join([f"{k}={v}" for k, v in sorted_params.items()])
        return hashlib.md5(sign_string.encode()).hexdigest()

    # 重启Steam确认函数
    def restart_steam_confirm(restart):
        restart_dialog.open = False
        page.update()
        
        if restart:
            deployer = SteamDeploy()
            if deployer.restart_steam(add_log):
                add_log("Steam已重启")
            else:
                add_log("重启Steam失败，请手动重启")
        
        # 删除下载目录
        try:
            download_dir = Path("download")
            shutil.rmtree(download_dir)
            add_log("已删除下载目录")
        except Exception as e:
            add_log(f"删除下载目录失败: {e}")

    # 自动部署函数
    async def auto_deploy():
        add_log("开始自动部署清单文件...")
        download_dir = Path("download")
        
        if not download_dir.exists():
            add_log("错误: 下载目录不存在")
            return False
        
        deployer = SteamDeploy()
        success = await deployer.deploy_folder(download_dir, add_log)
        
        if success:
            add_log("清单文件部署成功!")
            
            # 显示重启确认对话框
            page.dialog = restart_dialog
            restart_dialog.open = True
            page.update()
            
            return True
        else:
            add_log("清单文件部署失败")
            
            # 即使部署失败，也删除下载目录
            try:
                shutil.rmtree(download_dir)
                add_log("已删除下载目录")
            except Exception as e:
                add_log(f"删除下载目录失败: {e}")
            
            return False

    # 下载函数 - Github下载
    def download_github(e):
        nonlocal download_cancel
        download_cancel = False
        if not ensure_download_dir():
            return
        
        def download_thread():
            nonlocal download_cancel
            steam_lua = game_id_input.value
            if not steam_lua:
                add_log("错误：请输入游戏ID")
                page.snack_bar = ft.SnackBar(ft.Text("请输入游戏ID"))
                page.snack_bar.open = True
                page.update()
                return
            
            # 清理文件名，移除非法字符
            steam_lua = re.sub(r'[<>:"/\\|?*&]', '', steam_lua).strip()
            if not steam_lua:
                add_log("错误：游戏ID包含非法字符或为空")
                page.snack_bar = ft.SnackBar(ft.Text("游戏ID包含非法字符或为空"))
                page.snack_bar.open = True
                page.update()
                return

            max_retries = 3
            retry_count = 0
            success = False
            
            while retry_count < max_retries and not download_cancel and not success:
                current_attempt = retry_count + 1
                if current_attempt > 1:
                    add_log(f"第 {current_attempt} 次重试下载游戏ID: {steam_lua} (Github下载)")
                else:
                    add_log(f"开始下载游戏ID: {steam_lua} (Github下载)")
                
                url = f'https://github.com/SteamAutoCracks/ManifestHub/archive/refs/heads/{steam_lua}.zip'
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3',
                    'referer': 'https://github.com/',
                }
                
                try:
                    download_progress.visible = True
                    download_status.visible = True
                    cancel_btn.visible = True
                    download_progress.value = 0
                    download_status.value = "连接中..."
                    page.update()
                    add_log("发送请求到GitHub...")
                    
                    response = requests.get(url=url, headers=headers, stream=True, timeout=30)
                    
                    if response.status_code == 200:
                        total_size = int(response.headers.get('content-length', 0))
                        block_size = 1024
                        downloaded = 0
                        add_log("下载中...")
                        filename = f'{steam_lua}.zip'
                        filepath = os.path.join("download", filename)
                        
                        with open(filepath, 'wb') as f:
                            for data in response.iter_content(block_size):
                                if download_cancel:
                                    add_log("下载已取消")
                                    break
                                downloaded += len(data)
                                f.write(data)
                                if total_size > 0:
                                    progress = downloaded / total_size
                                    download_progress.value = progress
                                    download_status.value = f"下载中: {downloaded//(1024*1024)}MB / {total_size//(1024*1024)}MB ({progress*100:.1f}%)"
                                else:
                                    download_status.value = f"下载中: {downloaded//(1024*1024)}MB"
                                page.update()
                        
                        if not download_cancel:
                            add_log("下载完成，开始解压...")
                            download_status.value = "解压中..."
                            page.update()
                            if extract_zip(filepath):
                                add_log("下载并解压完成!")
                                download_status.value = "下载并解压完成!"
                                page.snack_bar = ft.SnackBar(ft.Text("下载完成!"))
                                page.snack_bar.open = True
                                
                                # 下载完成后自动部署
                                page.run_task(auto_deploy)
                                
                                success = True
                        break  # 无论成功还是取消，都退出循环
                    
                    else:
                        add_log(f"下载失败，HTTP状态码: {response.status_code}")
                        retry_count += 1
                        if retry_count < max_retries:
                            wait_time = 3
                            download_status.value = f"下载失败，将在{wait_time}秒后重试({current_attempt}/{max_retries})"
                            add_log(f"将在{wait_time}秒后进行第 {retry_count+1} 次重试...")
                            page.update()
                            time.sleep(wait_time)
                        else:
                            # 最终失败处理
                            download_status.value = "多次下载失败"
                            if response.status_code == 404:
                                msg = "未找到该游戏ID的资源，请检查ID是否正确"
                            else:
                                msg = f"多次下载失败(状态码: {response.status_code})，请检查网络或开启VPN后重试"
                            add_log(msg)
                            page.snack_bar = ft.SnackBar(ft.Text(msg))
                            page.snack_bar.open = True
                
                except requests.exceptions.Timeout:
                    add_log("连接超时")
                    retry_count += 1
                    if retry_count < max_retries:
                        wait_time = 3
                        download_status.value = f"连接超时，将在{wait_time}秒后重试({current_attempt}/{max_retries})"
                        add_log(f"将在{wait_time}秒后进行第 {retry_count+1} 次重试...")
                        page.update()
                        time.sleep(wait_time)
                    else:
                        download_status.value = "多次连接超时"
                        msg = "多次连接超时，请检查网络连接或开启VPN后重试"
                        add_log(msg)
                        page.snack_bar = ft.SnackBar(ft.Text(msg))
                        page.snack_bar.open = True
                
                except requests.exceptions.ConnectionError:
                    add_log("网络连接错误")
                    retry_count += 1
                    if retry_count < max_retries:
                        wait_time = 3
                        download_status.value = f"网络错误，将在{wait_time}秒后重试({current_attempt}/{max_retries})"
                        add_log(f"将在{wait_time}秒后进行第 {retry_count+1} 次重试...")
                        page.update()
                        time.sleep(wait_time)
                    else:
                        download_status.value = "多次网络错误"
                        msg = "多次网络连接错误，请检查网络状态或开启VPN后重试"
                        add_log(msg)
                        page.snack_bar = ft.SnackBar(ft.Text(msg))
                        page.snack_bar.open = True
                
                except Exception as ex:
                    add_log(f"发生错误: {str(ex)}")
                    retry_count += 1
                    if retry_count < max_retries:
                        wait_time = 3
                        download_status.value = f"发生错误，将在{wait_time}秒后重试({current_attempt}/{max_retries})"
                        add_log(f"将在{wait_time}秒后进行第 {retry_count+1} 3重试...")
                        page.update()
                        time.sleep(wait_time)
                    else:
                        download_status.value = "多次下载出错"
                        msg = "多次下载出错，请3网络或开启VPN后重试"
                        add_log(msg)
                        page.snack_bar = ft.SnackBar(ft.Text(msg))
                        page.snack_bar.open = True
            
            # 清理状态
            time.sleep(2)
            download_progress.visible = False
            cancel_btn.visible = False
            page.update()
        
        threading.Thread(target=download_thread, daemon=True).start()

    # 下载函数 - 需要VPN
    def download_with_vpn(e):
        nonlocal download_cancel
        download_cancel = False
        if not ensure_download_dir():
            return
        
        def download_thread():
            nonlocal download_cancel
            app_id = game_id_input.value
            if not app_id:
                add_log("错误：请输入App ID")
                page.snack_bar = ft.SnackBar(ft.Text("请输入App ID"))
                page.snack_bar.open = True
                page.update()
                return
            
            # 清理文件名，移除非法字符
            app_id = re.sub(r'[<>:"/\\|?*&]', '', app_id).strip()
            if not app_id:
                add_log("错误：App ID包含非法字符或为空")
                page.snack_bar = ft.SnackBar(ft.Text("App ID包含非法字符或为空"))
                page.snack_bar.open = True
                page.update()
                return
            
            if not app_id.isdigit():
                add_log("错误: App ID 必须是数字")
                page.snack_bar = ft.SnackBar(ft.Text("App ID 必须是数字"))
                page.snack_bar.open = True
                page.update()
                return
            
            max_retries = 3
            retry_count = 0
            success = False
            
            while retry_count < max_retries and not download_cancel and not success:
                current_attempt = retry_count + 1
                if current_attempt > 1:
                    add_log(f"第 {current_attempt} 次重3下载App ID: {app_id} (需要VPN)")
                else:
                    add_log(f"开始下载App ID: {app_id} (需要VPN)")
                
                app_id_int = int(app_id)
                timestamp = int(time.time())
                signature = generate_signature(app_id_int, timestamp)
                params = {
                    "appId": app_id_int,
                    "timestamp": timestamp,
                    "signature": signature
                }
                
                try:
                    download_progress.visible = True
                    download_status.visible = True
                    cancel_btn.visible = True
                    download_progress.value = 0
                    download_status.value = "连接中..."
                    page.update()
                    add_log("发送请求到服务器...")
                    
                    response = requests.post(
                        'https://steam.assiw.xyz/api/download',
                        headers={
                            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                            'Referer': '3ttps://steam.assiw.xyz/',
                            'Content-Type': 'application/json',
                            'Origin': 'https://steam.assiw.xyz'
                        },
                        data=json.dumps(params),
                        timeout=30,
                        stream=True
                    )
                    
                    if response.status_code == 200:
                        if 'application/json' in response.headers.get('Content-Type', ''):
                            add_log(f"服务器响应: {response.json()}")
                            download_status.value = "服务器返回错误"
                            retry_count += 1
                            if retry_count < max_retries:
                                wait_time = 3
                                add_log(f"将在{wait_time}秒后进行第 {retry_count+1} 次重试...")
                                page.update()
                                time.sleep(wait_time)
                            else:
                                msg = "服务器返回错误，可能App ID不存在或服务器问题"
                                add_log(msg)
                                page.snack_bar = ft.SnackBar(ft.Text(msg))
                                page.snack_bar.open = True
                        else:
                            content_disposition = response.headers.get('Content-Disposition', '')
                            if 'filename=' in content_disposition:
                                match = re.search(r'filename=["\']?([^;"\']+)["\']?', content_disposition)
                                if match:
                                    filename = unquote(match.group(1).strip())
                                else:
                                    filename = f"{app_id}.zip"
                            else:
                                filename = f"{app_id}.zip"
                            
                            add_log(f"开始下载文件: {filename}")
                            filepath = os.path.join("download", filename)
                            total_size = int(response.headers.get('content-length', 0))
                            downloaded = 0
                            
                            with open(filepath, 'wb') as file:
                                for data in response.iter_content(chunk_size=1024):
                                    if download_cancel:
                                        add_log("下载已取消")
                                        break
                                    downloaded += len(data)
                                    file.write(data)
                                    if total_size > 0:
                                        progress = downloaded / total_size
                                        download_progress.value = progress
                                        download_status.value = f"下载中: {downloaded//(1024*1024)}MB / {total_size//(1024*1024)}MB ({progress*100:.1f}%)"
                                    else:
                                        download_status.value = f"下载中: {downloaded//(1024*1024)}MB"
                                    page.update()
                            
                            if not download_cancel:
                                add_log("下载完成，开始解压...")
                                download_status.value = "解压中..."
                                page.update()
                                if extract_zip(filepath):
                                    add_log("下载并解压完成!")
                                    download_status.value = "下载并解压完成!"
                                    page.snack_bar = ft.SnackBar(ft.Text("下载完成!"))
                                    page.snack_bar.open = True
                                    
                                    # 下载完成后自动部署
                                    page.run_task(auto_deploy)
                                    
                                    success = True
                            break  # 无论成功还是取消，都退出循环
                    
                    else:
                        add_log(f"请求失败，状态码: {response.status_code}")
                        retry_count += 1
                        if retry_count < max_retries:
                            wait_time = 3
                            download_status.value = f"下载失败，将在{wait_time}秒后重试({current_attempt}/{max_retries})"
                            add_log(f"将在{wait_time}秒后进行第 {retry_count+1} 次重试...")
                            page.update()
                            time.sleep(wait_time)
                        else:
                            download_status.value = "多次下载失败"
                            msg = f"多次下载失败(状态码: {response.status_code})，请检查App ID或确保VPN已连接"
                            add_log(msg)
                            page.snack_bar = ft.SnackBar(ft.Text(msg))
                            page.snack_bar.open = True
                
                except requests.exceptions.Timeout:
                    add_log("连接超时")
                    retry_count += 1
                    if retry_count < max_retries:
                        wait_time = 3
                        download_status.value = f"连接超时，将在{wait_time}秒后重试({current_attempt}/{max_retries})"
                        add_log(f"将在{wait_time}秒后进行第 {retry_count+1} 次重试...")
                        page.update()
                        time.sleep(wait_time)
                    else:
                        download_status.value = "多次连接超时"
                        msg = "多次连接超时，请确保VPN已连接并检查网络"
                        add_log(msg)
                        page.snack_bar = ft.SnackBar(ft.Text(msg))
                        page.snack_bar.open = True
                
                except requests.exceptions.ConnectionError:
                    add_log("网络连接错误")
                    retry_count += 1
                    if retry_count < max_retries:
                        wait_time = 3
                        download_status.value = f"网络错误，将在{wait_time}秒后重试({current_attempt}/{max_retries})"
                        add_log(f"将在{wait_time}秒后进行第 {retry_count+1} 次重试...")
                        page.update()
                        time.sleep(wait_time)
                    else:
                        download_status.value = "3次网络错误"
                        msg = "多次网络连接错误，请确保VPN已连接并检查网络"
                        add_log(msg)
                        page.snack_bar = ft.SnackBar(ft.Text(msg))
                        page.snack_bar.open = True
                
                except Exception as e:
                    add_log(f"发生错误: {e}")
                    retry_count += 1
                    if retry_count < max_retries:
                        wait_time = 3
                        download_status.value = f"发生错误，将在{wait_time}秒后重试({current_attempt}/{max_retries})"
                        add_log(f"将在{wait_time}秒后进行第 {retry_count+1} 次重试...")
                        page.update()
                        time.sleep(wait_time)
                    else:
                        download_status.value = "多次下载出错"
                        msg = "多次下载出错，请确保VPN已连接并检查网络"
                        add_log(msg)
                        page.snack_bar = ft.SnackBar(ft.Text(msg))
                        page.snack_bar.open = True
            
            # 清理状态
            time.sleep(2)
            download_progress.visible = False
            cancel_btn.visible = False
            page.update()
        
        threading.Thread(target=download_thread, daemon=True).start()

    # 下载函数 - 无需VPN
    def download_without_vpn(e):
        nonlocal download_cancel
        download_cancel = False
        page.snack_bar = ft.SnackBar(
            ft.Text("注意: 使用此选项时请不要使用VPN，否则可能会导致SSL证书握手错误!")
        )
        page.snack_bar.open = True
        page.update()
        if not ensure_download_dir():
            return
        
        def download_thread():
            nonlocal download_cancel
            app_id = game_id_input.value
            if not app_id:
                add_log("错误：请输入App ID")
                page.snack_bar = ft.SnackBar(ft.Text("请输入App ID"))
                page.snack_bar.open = True
                page.update()
                return
            
            # 清理文件名，移除非法字符
            app_id = re.sub(r'[<>:"/\\|?*&]', '', app_id).strip()
            if not app_id:
                add_log("错误：App ID包含非法字符或为空")
                page.snack_bar = ft.SnackBar(ft.Text("App ID包含非法字符或为空"))
                page.snack_bar.open = True
                page.update()
                return

            max_retries = 3
            retry_count = 0
            success = False
            
            while retry_count < max_retries and not download_cancel and not success:
                current_attempt = retry_count + 3
                if current_attempt > 1:
                    add_log(f"第 {current_attempt} 次重试下载App ID: {app_id} (无需VPN)")
                else:
                    add_log(f"开始下载App ID: {app_id} (无需VPN)")
                
                url = f'https://furcate.eu/FILES/{app_id}.zip'
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3',
                    'referer': 'https://furcate.eu/generator.html',
                }
                
                try:
                    download_progress.visible = True
                    download_status.visible = True
                    cancel_btn.visible = True
                    download_progress.value = 0
                    download_status.value = "连接中..."
                    page.update()
                    add_log("发送请求到服务器...")
                    
                    response = requests.get(url=url, headers=headers, stream=True, timeout=30)
                    
                    if response.status_code == 200:
                        total_size = int(response.headers.get('content-length', 0))
                        block_size = 1024
                        downloaded = 0
                        add_log("下载中...")
                        filename = f'{app_id}.zip'
                        filepath = os.path.join("download", filename)
                        
                        with open(filepath, 'wb') as f:
                            for data in response.iter_content(block_size):
                                if download_cancel:
                                    add_log("下载已取消")
                                    break
                                downloaded += len(data)
                                f.write(data)
                                if total_size > 0:
                                    progress = downloaded / total_size
                                    download_progress.value = progress
                                    download_status.value = f"下载3: {downloaded//(1024*1024)}MB / {total_size//(1024*1024)}MB ({progress*100:.1f}%)"
                                else:
                                    download_status.value = f"下载中: {downloaded//(1024*1024)}MB"
                                page.update()
                        
                        if not download_cancel:
                            add_log("下载完成，开始解压...")
                            download_status.value = "解压中..."
                            page.update()
                            if extract_zip(filepath):
                                add_log("下载并解压完成!")
                                download_status.value = "下载并解压完成!"
                                page.snack_bar = ft.SnackBar(ft.Text("下载完成!"))
                                page.snack_bar.open = True
                                
                                # 下载完成后自动部署
                                page.run_task(auto_deploy)
                                
                                success = True
                        break  # 无论成功还是取消，都退出循环
                    
                    else:
                        add_log(f"下载失败，HTTP状态码: {response.status_code}")
                        retry_count += 1
                        if retry_count < max_retries:
                            wait_time = 3
                            download_status.value = f"下载失败，将在{wait_time}秒后重试({current_attempt}/{max_retries})"
                            add_log(f"将在{wait_time}秒后进行第 {retry_count+1} 次重试...")
                            page.update()
                            time.sleep(wait_time)
                        else:
                            download_status.value = "多次下载失败"
                            if response.status_code == 404:
                                msg = "未找到该App ID的资源，请检查ID是否正确"
                            else:
                                msg = f"多次下载失败(状态码: {response.status_code})，请检查网络"
                            add_log(msg)
                            page.snack_bar = ft.SnackBar(ft.Text(msg))
                            page.snack_bar.open = True
                
                except requests.exceptions.Timeout:
                    add_log("连接超时")
                    retry_count += 1
                    if retry_count < max_retries:
                        wait_time = 3
                        download_status.value = f"连接超时，将在{wait_time}秒后重试({current_attempt}/{max_retries})"
                        add_log(f"将在3{wait_time}秒后进行第 {retry_count+1} 次重试...")
                        page.update()
                        time.sleep(wait_time)
                    else:
                        download_status.value = "多次连接超时"
                        msg = "多次连接超时，请检查网络连接"
                        add_log(msg)
                        page.snack_bar = ft.SnackBar(ft.Text(msg))
                        page.snack_bar.open = True
                
                except requests.exceptions.ConnectionError:
                    add_log("网络连接错误")
                    ret3_count += 1
                    if retry_count < max_retries:
                        wait_time = 3
                        download_status.value = f"网络错误，将在{wait_time}秒后重试({current_attempt}/{max_retries})"
                        add_log(f"将在{wait_time}秒后进行第 {retry_count+1} 次重试...")
                        page.update()
                        time.sleep(wait_time)
                    else:
                        download_status.value = "多次网络错误"
                        msg = "多次网络连接错误，请检查网络状态"
                        add_log(msg)
                        page.snack_bar = ft.SnackBar(ft.Text(msg))
                        page.snack_bar.open = True
                
                except Exception as ex:
                    add_log(f"发生错误: {str(ex)}")
                    retry_count += 1
                    if retry_count < max_retries:
                        wait_time = 3
                        download_status.value = f"发生错误，将在{wait_time}秒后重试({current_attempt}/{max_retries})"
                        add_log(f"将在{wait_time}秒后进行第 {retry_count+1} 次重试...")
                        page.update()
                        time.sleep(wait_time)
                    else:
                        download_status.value = "多次下载出错"
                        msg = "多次下载出错，请检查网络状态"
                        add_log(msg)
                        page.snack_bar = ft.SnackBar(ft.Text(msg))
                        page.snack_bar.open = True
            
            # 清理状态
            time.sleep(2)
            download_progress.visible = False
            cancel_btn.visible = False
            page.update()
        
        threading.Thread(target=download_thread, daemon=True).start()

    # 新增的第四个下载函数 - Github下载2
    def download_github2(e):
        nonlocal download_cancel
        download_cancel = False
        if not ensure_download_dir():
            return
        
        def download_thread():
            nonlocal download_cancel
            app_id = game_id_input.value
            if not app_id:
                add_log("错误：请输入App ID")
                page.snack_bar = ft.SnackBar(ft.Text("请输入App ID"))
                page.snack_bar.open = True
                page.update()
                return
            
            # 清理文件名，移除非法字符
            app_id = re.sub(r'[<>:"/\\|?*&]', '', app_id).strip()
            if not app_id:
                add_log("错误：App ID包含非法字符或为空")
                page.snack_bar = ft.SnackBar(ft.Text("App ID包含非法字符或为空"))
                page.snack_bar.open = True
                page.update()
                return

            max_retries = 3
            retry_count = 0
            success = False
            
            while retry_count < max_retries and not download_cancel and not success:
                current_attempt = retry_count + 1
                if current_attempt > 1:
                    add_log(f"第 {current_attempt} 次重试下载App ID: {app_id} (Github下载2)")
                else:
                    add_log(f"开始下载App ID: {app_id} (Github下载2)")
                
                url = f'https://github.com/hansaes/ManifestAutoUpdate/archive/refs/heads/{app_id}.zip'
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Safari/537.36 Edg/139.0.0.0',
                    'referer': 'https://github.com/',
                }
                
                try:
                    download_progress.visible = True
                    download_status.visible = True
                    cancel_btn.visible = True
                    download_progress.value = 0
                    download_status.value = "连接中..."
                    page.update()
                    add_log("发送请求到GitHub...")
                    
                    response = requests.get(url=url, headers=headers, stream=True, timeout=30)
                    
                    if response.status_code == 200:
                        total_size = int(response.headers.get('content-length', 0))
                        block_size = 1024
                        downloaded = 0
                        add_log("下载中...")
                        filename = f'{app_id}.zip'
                        filepath = os.path.join("download", filename)
                        
                        with open(filepath, 'wb') as f:
                            for data in response.iter_content(block_size):
                                if download_cancel:
                                    add_log("下载已取消")
                                    break
                                downloaded += len(data)
                                f.write(data)
                                if total_size > 0:
                                    progress = downloaded / total_size
                                    download_progress.value = progress
                                    download_status.value = f"下载中: {downloaded//(1024*1024)}MB / {total_size//(1024*1024)}MB ({progress*100:.1f}%)"
                                else:
                                    download_status.value = f"下载中: {downloaded//(1024*1024)}MB"
                                page.update()
                        
                        if not download_cancel:
                            add_log("下载完成，开始解压...")
                            download_status.value = "解压中..."
                            page.update()
                            if extract_zip(filepath):
                                add_log("下载并解压完成!")
                                download_status.value = "下载并解压完成!"
                                page.snack_bar = ft.SnackBar(ft.Text("下载完成!"))
                                page.snack_bar.open = True
                                
                                # 下载完成后自动部署
                                page.run_task(auto_deploy)
                                
                                success = True
                        break  # 无论成功还是取消，都退出循环
                    
                    else:
                        add_log(f"下载失败，HTTP状态码: {response.status_code}")
                        retry_count += 1
                        if retry_count < max_retries:
                            wait_time = 3
                            download_status.value = f"下载失败，将在{wait_time}秒后重试({current_attempt}/{max_retries})"
                            add_log(f"将在{wait_time}秒后进行第 {retry_count+1} 次重试...")
                            page.update()
                            time.sleep(wait_time)
                        else:
                            download_status.value = "多次下载失败"
                            if response.status_code == 404:
                                msg = "未找到该App ID的资源，请检查ID是否正确"
                            else:
                                msg = f"多次下载失败(状态码: {response.status_code})，请检查网络或开启VPN后重试"
                            add_log(msg)
                            page.snack_bar = ft.SnackBar(ft.Text(msg))
                            page.snack_bar.open = True
                
                except requests.exceptions.Timeout:
                    add_log("连接超时")
                    retry_count += 1
                    if retry_count < max_retries:
                        wait_time = 3
                        download_status.value = f"连接超时，将在{wait_time}秒后重试({current_attempt}/{max_retries})"
                        add_log(f"将在{wait_time}秒后进行第 {retry_count+1} 次重试...")
                        page.update()
                        time.sleep(wait_time)
                    else:
                        download_status.value = "多次连接超时"
                        msg = "多次连接超时，请检查网络连接或开启VPN后重试"
                        add_log(msg)
                        page.snack_bar = ft.SnackBar(ft.Text(msg))
                        page.snack_bar.open = True
                
                except requests.exceptions.ConnectionError:
                    add_log("网络连接错误")
                    retry_count += 1
                    if retry_count < max_retries:
                        wait_time = 3
                        download_status.value = f"网络错误，将在{wait_time}秒后重试({current_attempt}/{max_retries})"
                        add_log(f"将在{wait_time}秒后进行第 {retry_count+1} 次重试...")
                        page.update()
                        time.sleep(wait_time)
                    else:
                        download_status.value = "多次网络错误"
                        msg = "多次网络连接错误，请检查网络状态或开启VPN后重试"
                        add_log(msg)
                        page.snack_bar = ft.SnackBar(ft.Text(msg))
                        page.snack_bar.open = True
                
                except Exception as ex:
                    add_log(f"发生错误: {str(ex)}")
                    retry_count += 1
                    if retry_count < max_retries:
                        wait_time = 3
                        download_status.value = f"发生错误，将在{wait_time}秒后重试({current_attempt}/{max_retries})"
                        add_log(f"将在{wait_time}秒后进行第 {retry_count+1} 次重试...")
                        page.update()
                        time.sleep(wait_time)
                    else:
                        download_status.value = "多次下载出错"
                        msg = "多次下载出错，请检查网络或开启VPN后重试"
                        add_log(msg)
                        page.snack_bar = ft.SnackBar(ft.Text(msg))
                        page.snack_bar.open = True
            
            # 清理状态
            time.sleep(2)
            download_progress.visible = False
            cancel_btn.visible = False
            page.update()
        
        threading.Thread(target=download_thread, daemon=True).start()

    # UI组件定义
    title = ft.Text("STEAM清单下载程序", size=32, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE)
    subtitle_content = ft.Column([
        ft.Text("作者: 青宏不是红", size=14, color=ft.Colors.GREY_400),
        ft.Text("Author: Qinghongbushihong", size=12, color=ft.Colors.GREY_500),
        ft.Text("如果无法下载打开VPN", size=14, color=ft.Colors.GREY_400),
        ft.Text("If the download fails, please turn on VPN", size=12, color=ft.Colors.GREY_500),
        ft.Text("欢迎使用本程序！如果可以，请捐点钱给作者喝杯咖啡吧！", size=14, color=ft.Colors.GREY_400),
        ft.Text("Welcome to use this program! If possible, please donate to the author for a cup of coffee!", size=12, color=ft.Colors.GREY_500),
    ], alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER)
    subtitle = ft.Container(content=subtitle_content, padding=10, alignment=ft.alignment.center)

    game_id_input = ft.TextField(label="游戏ID / App ID", border_color=ft.Colors.BLUE_700, focused_border_color=ft.Colors.BLUE_400,
                                 color=ft.Colors.WHITE, width=600, expand=True)  # 加宽输入框

    system_info = ft.Row([cpu_usage, memory_usage, disk_usage], alignment=ft.MainAxisAlignment.CENTER, spacing=20)
    # 增大日志字体并调整高度
    log_display = ft.Text("", size=14, color=ft.Colors.WHITE, selectable=True, expand=True, height=200)

    # 按钮定义
    cancel_btn = ft.ElevatedButton(
        content=ft.Text("取消下载", size=14),
        style=ft.ButtonStyle(bgcolor=ft.Colors.RED_700, color=ft.Colors.WHITE, padding=10),
        on_click=cancel_download, 
        visible=False,
        on_hover=animate_button_hover,
        data="red"
    )
    
    clear_logs_btn = ft.ElevatedButton(
        content=ft.Text("清理日志", size=14),
        style=ft.ButtonStyle(bgcolor=ft.Colors.RED_700, color=ft.Colors.WHITE, padding=10),
        on_click=clear_logs,
        on_hover=animate_button_hover,
        data="red"
    )
    
    toggle_logs_btn = ft.ElevatedButton(
        content=ft.Text("隐藏日志", size=14),
        style=ft.ButtonStyle(bgcolor=ft.Colors.BLUE_700, color=ft.Colors.WHITE, padding=10),
        on_click=toggle_logs,
        on_hover=animate_button_hover
    )
    
    option1_btn = ft.ElevatedButton(
        content=ft.Text("Github下载", size=16, weight=ft.FontWeight.BOLD),
        style=ft.ButtonStyle(bgcolor=ft.Colors.BLUE_700, color=ft.Colors.WHITE, padding=20),
        on_click=download_github, 
        on_hover=animate_button_hover, 
        width=200
    )
    
    option2_btn = ft.ElevatedButton(
    content=ft.Text("浏览器下载(需要VPN)", size=16, weight=ft.FontWeight.BOLD),
        style=ft.ButtonStyle(bgcolor=ft.Colors.BLUE_700, color=ft.Colors.WHITE, padding=20),
        on_click=download_with_vpn, 
        on_hover=animate_button_hover, 
        width=200
    )
    
    option3_btn = ft.ElevatedButton(
        content=ft.Text("浏览器下载(无需VPN)", size=16, weight=ft.FontWeight.BOLD),
        style=ft.ButtonStyle(bgcolor=ft.Colors.BLUE_700, color=ft.Colors.WHITE, padding=20),
        on_click=download_without_vpn, 
        on_hover=animate_button_hover, 
        width=200
    )
    
    # 新增第四个按钮
    option4_btn = ft.ElevatedButton(
        content=ft.Text("Github下载2", size=16, weight=ft.FontWeight.BOLD),
        style=ft.ButtonStyle(bgcolor=ft.Colors.BLUE_700, color=ft.Colors.WHITE, padding=20),
        on_click=download_github2, 
        on_hover=animate_button_hover, 
        width=200
    )
    
    # 修改按钮容器，添加第四个按钮
    button_container = ft.Column([
        ft.Row([option1_btn, option2_btn], alignment=ft.MainAxisAlignment.CENTER, spacing=20, wrap=True),
        ft.Row([option3_btn, option4_btn], alignment=ft.MainAxisAlignment.CENTER, spacing=20, wrap=True)
    ], alignment=ft.MainAxisAlignment.CENTER, spacing=20)

    # 日志内容容器 - 确保居中并增大尺寸
    log_content_container = ft.Container(
        content=ft.Container(
            content=log_display, 
            border=ft.border.all(2, ft.Colors.BLUE_700), 
            border_radius=10,
            padding=10, 
            bgcolor=ft.Colors.with_opacity(0.5, ft.Colors.BLACK),
            height=200,  # 增加日志区域高度
            width=700    # 增加日志区域宽度
        ),
        visible=True,
        alignment=ft.alignment.center  # 确保日志容器居中
    )

    # 日志区域整体布局
    log_section = ft.Column([
        ft.Row([ft.Text("日志信息:", size=16, color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD)], 
               alignment=ft.MainAxisAlignment.CENTER),
        ft.Row([toggle_logs_btn, clear_logs_btn], 
               alignment=ft.MainAxisAlignment.CENTER, 
               spacing=20,
               height=40),
        log_content_container
    ], 
    alignment=ft.MainAxisAlignment.CENTER,
    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    spacing=5
    )

    # 时间显示容器
    time_container = ft.Container(
        content=current_time,
        alignment=ft.alignment.center,
        padding=ft.padding.symmetric(horizontal=10),
        width=600
    )

    # 进度条、状态文字、取消按钮整合容器
    progress_container = ft.Container(
        content=ft.Column([
            download_progress,  # 进度条
            # 状态文字和取消按钮紧凑排列
            ft.Row([
                download_status,  # 左侧状态文字
                cancel_btn        # 右侧取消按钮
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            spacing=10,
            width=600    # 与进度条同宽
            )
        ],
        spacing=5
        ),
        alignment=ft.alignment.center,
        padding=ft.padding.symmetric(horizontal=20)
    )

    def animate_start():
        buttons = [option1_btn, option2_btn, option3_btn, option4_btn, toggle_logs_btn, clear_logs_btn]
        for i, btn in enumerate(buttons):
            time.sleep(0.2)
            btn.opacity = 1
            btn.update()

    # 主内容布局
    main_content = ft.Column(
        [
            title,
            subtitle,
            ft.Divider(height=10, color=ft.Colors.TRANSPARENT),
            ft.Container(
                content=time_container,
                alignment=ft.alignment.center,
                padding=ft.padding.symmetric(horizontal=20)
            ),
            ft.Divider(height=5, color=ft.Colors.TRANSPARENT),
            ft.Container(content=game_id_input, alignment=ft.alignment.center, padding=ft.padding.symmetric(horizontal=20)),
            ft.Divider(height=20, color=ft.Colors.TRANSPARENT),
            button_container,
            ft.Divider(height=10, color=ft.Colors.TRANSPARENT),
            progress_container,
            ft.Divider(height=5, color=ft.Colors.TRANSPARENT),
            system_info,
            ft.Divider(height=5, color=ft.Colors.TRANSPARENT),
            ft.Container(
                content=log_section,
                margin=ft.margin.only(top=-20)
            ),
            ft.Divider(height=10, color=ft.Colors.TRANSPARENT),
        ],
        alignment=ft.MainAxisAlignment.START,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        scroll=ft.ScrollMode.AUTO,
        expand=True
    )

    # 页面布局 - 确保背景图能显示
    page.add(
        ft.Stack(
            [
                background_container,  # 背景图放在最底层
                main_content
            ],
            expand=True
        )
    )

    # 启动线程
    add_log("程序已启动，等待用户操作...")
    threading.Thread(target=animate_start, daemon=True).start()
    threading.Thread(target=update_system_info, daemon=True).start()
    threading.Thread(target=update_time, daemon=True).start()

    # 监听窗口大小变化
    def on_window_resize(e):
        update_time()
        page.update()
        
    page.on_resize = on_window_resize

if __name__ == "__main__":
    ft.app(target=main)