# -*- coding: utf-8 -*-
"""捞鱼火花管家 —— 主程序
pywebview 窗口 + Python 后端桥接（前端通过 pywebview.api.* 调用）。
启动：software 下的 .venv/Scripts/python.exe main.py
"""
import json
import os
import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

def _remove_mark_of_the_web():
    """清除"来自互联网"标记（Zone.Identifier ADS）。
    浏览器下载的 zip 经资源管理器解压后，所有文件都带 MOTW，
    .NET Framework 会拒绝加载其中的 Python.Runtime.dll → pywebview 崩溃。
    exe 启动时自愈：逐文件删除 ADS，永久免疫。"""
    import ctypes
    import os as _os
    from backend.paths import FROZEN, SOFTWARE_DIR
    if not FROZEN:
        return
    k32 = ctypes.windll.kernel32
    internal = SOFTWARE_DIR / "_internal"
    targets = [SOFTWARE_DIR / "xuhuohua.exe"]
    if internal.exists():
        for root, dirs, files in _os.walk(internal):
            targets.extend(Path(root) / f for f in files)
    cleaned = 0
    for p in targets:
        try:
            if k32.DeleteFileW(str(p) + ":Zone.Identifier"):
                cleaned += 1
        except Exception:
            continue
    if cleaned:
        import logging
        print("已清除 {0} 个文件的网络下载标记".format(cleaned))


_remove_mark_of_the_web()

import webview  # noqa: E402

from backend import window_layout
from backend import cloud, douyin, feedback, logger, notify, pool, qq, scheduler, setup_env, updater  # noqa: E402
from backend.paths import (DOUYIN_RUNLOG, DOUYIN_STICKERS, FETCH_FRIENDS_SCRIPT,  # noqa: E402
                           LOG_DIR, NAPCAT_DIR, PROJECT_ROOT, UI_DIR,
                           UI_STICKER_DIR)

WINDOW_TITLE = "捞鱼火花管家"
INSTANCE_PORT = 0 if os.environ.get("XUHUOHUA_SMOKE") == "1" else 28099


class Api:
    _window = None
    _resize_native = None

    def window_action(self, action):
        if sys.platform != "win32" or self._window is None:
            return
        window = self._window
        if action == "minimize":
            window.minimize()
        elif action == "toggle_maximize":
            maximized = str(window.native.WindowState) == "Maximized"
            if maximized:
                window.restore()
            else:
                window.maximize()
            return {"maximized": not maximized}
        elif action == "close":
            window.destroy()

    def window_resize(self, width, height):
        if sys.platform == "win32" and self._window is not None:
            if self._resize_native:
                self._resize_native(int(width), int(height))
            else:
                self._window.resize(max(1, int(width)), max(1, int(height)))

    # ---------- 全局状态 ----------
    def get_state(self):
        plugin_cfg = qq.get_plugin_config()
        sched = scheduler.status()
        return {
            "version": updater.get_version(),
            "douyin": {
                "logged_in": douyin.logged_in(),
                "env_ready": douyin.env_ready(),
                "friends": douyin.friends(),
                "has_placeholder": douyin.has_placeholder(),
                "running": douyin.proc_status(),
            },
            "qq": {
                "running": qq.qq_running(),
                "quick_account": qq.qq_account(),
                "send_time": plugin_cfg.get("friendSpark_time", "10:00:00"),
                "targets": plugin_cfg.get("friendSpark_targets", ""),
            },
            "schedule": sched,
            "rotate": scheduler.rotation_status(),
            "pool": pool.get_pool(),
        }

    def get_events(self, since: int = 0):
        return {"events": logger.get_events(int(since))}

    # ---------- 共享话术库 ----------
    def pool_get(self):
        return {"ok": True, "pool": pool.get_pool()}

    def pool_save(self, texts, stickers):
        r = pool.save_pool(list(texts or []), list(stickers or []))
        if r.get("ok"):
            # 抖音 config.json 的 choices 同步重建（好友名单不动）
            rr = douyin.rebuild_from_pool()
            if not rr.get("ok"):
                return {"ok": False, "msg": rr.get("msg", "抖音配置重建失败")}
        return r

    def douyin_stickers(self):
        """表情镜像到 ui/assets/stickers，前端用稳定的相对路径展示。"""
        import shutil
        items = []
        if DOUYIN_STICKERS.exists():
            for p in sorted(DOUYIN_STICKERS.glob("*.png")):
                dst = UI_STICKER_DIR / p.name
                if not dst.exists() or dst.stat().st_mtime != p.stat().st_mtime:
                    shutil.copy2(p, dst)
                items.append({
                    "name": p.stem,
                    "file": "stickers-lb/" + p.name,
                    "rel": "assets/stickers/" + p.name,
                })
        return {"stickers": items}

    # ---------- 抖音 ----------
    def douyin_login(self):
        return douyin.start_login()

    def douyin_setup_env(self):
        return setup_env.start_async()

    def setup_env_status(self):
        return setup_env.status()

    def douyin_run(self, dry_run=False):
        return douyin.run(bool(dry_run))

    def douyin_fix_uncertain(self):
        return douyin.fix_uncertain()

    def douyin_get_config(self):
        return {"ok": True, "config": douyin.get_config()}

    def douyin_save_friends(self, names):
        return douyin.save_friends([str(n) for n in (names or [])])

    def douyin_fetch_friends(self):
        """打开无头浏览器抓取抖音最近会话名（约 20-40 秒）。"""
        if not douyin.env_ready():
            return {"ok": False, "msg": "运行环境尚未初始化完成，请等安装结束后再拉取会话"}
        if not douyin.logged_in():
            return {"ok": False, "msg": "请先扫码登录抖音"}
        from backend.winproc import run_cmd
        logger.info("[抖音] 正在拉取最近会话列表（约半分钟，请稍等）……", source="douyin")
        r = run_cmd([douyin.engine_python(), str(FETCH_FRIENDS_SCRIPT)],
                    timeout=240, cwd=douyin.DOUYIN_DIR,
                    env=douyin._engine_env())
        out = (r.stdout or "")
        if "FRIENDS_OK" in out:
            from backend.paths import PROJECT_ROOT
            f = PROJECT_ROOT / "douyin-auto-fire" / "artifacts" / "douyin_friends.json"
            try:
                names = json.loads(f.read_text(encoding="utf-8"))
                logger.ok("[抖音] 已拉取 {0} 个最近会话名".format(len(names)), source="douyin")
                return {"ok": True, "names": names}
            except (OSError, json.JSONDecodeError):
                pass
        logger.fail("[抖音] 拉取会话列表失败: {0}".format((r.stderr or out)[-150:]), source="douyin")
        return {"ok": False, "msg": "拉取失败（抖音页面可能改版了）。可以手动输入好友昵称，效果一样"}

    def douyin_runlog_tail(self, lines: int = 60):
        try:
            text = DOUYIN_RUNLOG.read_text(encoding="utf-8", errors="replace")
            return {"text": "\n".join(text.splitlines()[-int(lines):])}
        except OSError:
            return {"text": "暂无发送日志（还没运行过）"}

    # ---------- QQ ----------
    def qq_start(self):
        return qq.start()

    def qq_stop(self):
        return qq.stop()

    def qq_get_config(self):
        return {"ok": True, "config": qq.get_plugin_config(),
                "running": qq.qq_running()}

    def qq_save_config(self, config):
        return qq.save_plugin_config(dict(config))

    def qq_send_now(self):
        return qq.qq_send_now()

    def qq_friends(self):
        return qq.qq_friends()

    def qq_qrcode(self):
        return qq.get_qrcode()

    # ---------- 定时 ----------
    def schedule_register(self, time_str="08:30"):
        return scheduler.register(str(time_str))

    def schedule_remove(self):
        return scheduler.remove()

    def schedule_status(self):
        return scheduler.status()

    def schedule_repair(self):
        return scheduler.repair_all()

    def schedule_list(self):
        return scheduler.registered_tasks()

    def schedule_delete_selected(self, names):
        return scheduler.remove_tasks(names)

    def schedule_restore(self, name):
        return scheduler.restore_task(name)

    def cloud_library_export(self):
        window = self._window
        if window is None:
            return {"ok": False, "msg": "软件窗口尚未就绪。"}
        result = window.create_file_dialog(webview.FileDialog.SAVE, save_filename="xuhuohua-library.zip",
                                           file_types=("话术与表情同步包 (*.zip)",))
        if not result:
            return {"ok": False, "cancelled": True}
        destination = Path(result[0] if isinstance(result, (tuple, list)) else result)
        if destination.suffix.lower() != ".zip":
            destination = destination.with_suffix(".zip")
        settings = notify.get_settings()
        library = pool.get_pool()
        data = {"texts": library["texts"],
                "signature_enabled": settings.get("signature_enabled") is not False,
                "signature_text": settings.get("signature_text") or ""}
        try:
            return cloud.export_library(data, library["stickers"], destination)
        except ValueError as exc:
            return {"ok": False, "msg": str(exc)}
        except OSError:
            return {"ok": False, "msg": "无法写入文件，请换一个保存位置。"}

    def cloud_skill_export(self):
        return cloud.export_bundle()

    def cloud_skill_prompt(self):
        return cloud.latest_prompt()

    # ---------- 日志 ----------
    def logs_today(self):
        return {"text": logger.today_log_text()}

    def open_folder(self, which: str = "logs"):
        target = {"logs": LOG_DIR, "douyin": PROJECT_ROOT / "douyin-auto-fire",
                  "napcat": NAPCAT_DIR, "project": PROJECT_ROOT}.get(which, LOG_DIR)
        if not target.exists():
            logger.warn("文件夹不存在: " + str(target))
            return {"ok": False, "msg": "文件夹不存在"}
        import subprocess
        subprocess.Popen(["explorer", str(target)])
        logger.info("已打开文件夹：" + str(target))
        return {"ok": True}

    # ---------- 更新 ----------
    def get_version(self):
        return {"version": updater.get_version(),
                "changelog": updater.get_changelog()}

    def check_public_release(self):
        return updater.check_public_release()

    def check_updates(self):
        return updater.check_updates()

    # ---------- 设置 / 通知 ----------
    def signature_get(self):
        settings = notify.get_settings()
        return {"enabled": settings.get("signature_enabled") is not False,
                "text": settings.get("signature_text") or "", "default": pool.SIGNATURE}

    def signature_save(self, enabled, text):
        text = str(text or "").strip()
        if any(mark in text for mark in ("[CQ:", "\r", "\n")):
            return {"ok": False, "msg": "请输入一行普通文本"}
        notify.save_settings({"signature_enabled": bool(enabled), "signature_text": text})
        return {"ok": True}

    def feedback_info(self):
        return {"available": feedback.available(), "version": updater.get_version()}

    def feedback_send(self, category, message, include_logs):
        if not isinstance(category, str):
            return {"ok": False, "msg": "请选择有效的问题分类。"}
        return feedback.send(WINDOW_TITLE, updater.get_version(), category, message, include_logs)

    def notify_get(self):
        return {"ok": True, "settings": notify.get_settings()}

    def notify_set(self, patch):
        return {"ok": True, "settings": notify.save_settings(dict(patch))}

    def notify_test(self):
        return notify.send_text("这是一条测试消息：通知通道已打通 ✅", force=True)

    def apply_updates(self):
        return updater.apply_updates()


def _startup_housekeeping():
    """每次打开软件做的例行维护：注册话术轮换任务、清理过期二维码。"""
    if douyin.env_ready():
        douyin.engine_python()  # 修复旧便携包隔离运行时缺失的引擎源码路径
    try:
        scheduler.repair_all()
    except Exception as exc:
        logger.warn("[定时] 计划任务自检异常: {0}".format(exc), source="sched")
    try:
        qq.cleanup_qr_files()
    except Exception:
        pass


def main():
    if "--repair-schedules" in sys.argv:
        raise SystemExit(0 if scheduler.repair_all()["ok"] else 1)
    if "--rotate-qq-message" in sys.argv:
        from backend import rotate_qq_message
        raise SystemExit(rotate_qq_message.main())
    if "--qq-scheduled-run" in sys.argv:
        raise SystemExit(qq.scheduled_run())
    # 命令行自修复模式：xuhuohua.exe --setup（缺件时直接同步装完）
    if "--setup" in sys.argv:
        logger.info("[初始化] 命令行模式启动（xuhuohua.exe --setup）", source="setup")
        setup_env.run_install()
        return
    # ---- 单实例锁：绑定本地端口；重复启动快速弹窗退出（避免狂点出多窗口）----
    # 放在 main() 而非模块层：API 直调/测试不会触发弹窗阻塞
    try:
        _sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        _sock.bind(("127.0.0.1", INSTANCE_PORT))
    except OSError:
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                0, "捞鱼火花管家已经在运行啦，请看任务栏。", "捞鱼火花管家", 0x40)
        except Exception:
            pass
        return
    logger.info("软件启动：v{0}".format(updater.get_version()), source="app")
    if os.environ.get("XUHUOHUA_SMOKE") != "1":
        _startup_housekeeping()
    api = Api()
    check_layout = os.environ.get("XUHUOHUA_SMOKE") == "1" and "--check-layout" in sys.argv
    window = webview.create_window(WINDOW_TITLE, str(UI_DIR / "index.html"), hidden=check_layout, js_api=api,
                                   width=window_layout.DEFAULT[0], height=window_layout.DEFAULT[1],
                                   min_size=(1, 1) if sys.platform == "win32" else (900, 620),
                                   frameless=sys.platform == "win32", easy_drag=False,
                                   background_color="#24090e")
    api._window = window
    if sys.platform == "win32":
        def fit_window():
            try:
                api._resize_native = window_layout.attach(window, logger)
            except Exception as exc:
                logger.warn(f"[窗口] 工作区适配失败 {exc}", source="app")
        window.events.before_show += fit_window
    tray_state = {"icon": None, "exiting": False}

    def _show_pet(kind):
        if not window.events.loaded.wait(15):
            logger.warn("[托盘] 控制台页面尚未就绪", source="app")
            return False
        window.show()
        window.restore()
        window.evaluate_js("window.showSparkPet({0})".format(json.dumps(kind)))
        return True

    def _tray_douyin():
        if not _show_pet("douyin"):
            return
        result = douyin.run(False)
        if not result.get("started"):
            logger.warn("[托盘] 抖音未启动: " + result.get("msg", "未知原因"), source="app")
            window.evaluate_js("window.finishSparkPet(false, {0})".format(
                json.dumps(result.get("msg", "抖音未启动"), ensure_ascii=False)))

    def _tray_qq():
        if not _show_pet("qq"):
            return
        result = qq.send_from_tray()
        window.evaluate_js("window.finishSparkPet({0}, {1})".format(
            "true" if result.get("ok") and all(item.get("ok") for item in result.get("results", [])) else "false",
            json.dumps(result.get("msg", "QQ 任务结束"), ensure_ascii=False)))

    def _tray_quit():
        tray_state["exiting"] = True
        window.destroy()

    def _on_closing():
        if tray_state["icon"] and not tray_state["exiting"]:
            import threading
            threading.Thread(target=window.hide, daemon=True).start()
            logger.info("[托盘] 控制台已缩入托盘，定时任务仍由系统计划任务执行", source="app")
            return False
        return True

    if check_layout:
        def verify_layout():
            try:
                if not window.events.loaded.wait(18):
                    raise TimeoutError("页面加载超时")
                if sys.platform == "win32" and not api._resize_native:
                    raise RuntimeError("未连接原生窗口")
                api.window_resize(1, 1)
                small = (window.width, window.height)
                api.window_resize(5000, 5000)
                large = (window.width, window.height)
                ready = window.evaluate_js("!!document.querySelector('.window-close')")
                if not ready or min(small) < 2 or any(a > b for a, b in zip(small, large)):
                    raise RuntimeError("尺寸或页面异常")
                logger.info(f"LAYOUT_OK min={small} max={large}", source="app")
            except Exception as exc:
                logger.warn(f"LAYOUT_FAIL {exc}", source="app")
            finally:
                window.destroy()
        webview.start(verify_layout)
        return

    window.events.closing += _on_closing
    from backend import tray
    tray_state["icon"] = tray.start(window, _tray_douyin, _tray_qq, _tray_quit)
    try:
        webview.start()
    finally:
        if tray_state["icon"]:
            tray_state["icon"].stop()
    logger.info("软件退出", source="app")


if __name__ == "__main__":
    main()
