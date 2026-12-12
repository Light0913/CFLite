"""由「立即更新 / 重启」调用（非 run.bat 守护时）：
等待旧进程退出、端口释放后，重新启动 main.py，输出写到 temp/restart.log。
"""
import os
import socket
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("CFLITE_PORT", "8000"))
FLAGS = 0
if os.name == "nt":
    FLAGS = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP

# 旧进程还在监听时连接会成功；连不上说明端口已释放
for _ in range(240):
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=0.3):
            time.sleep(0.25)
            continue
    except OSError:
        break
else:
    sys.exit(1)

os.makedirs(os.path.join(ROOT, "temp"), exist_ok=True)
log = open(os.path.join(ROOT, "temp", "restart.log"), "ab", buffering=0)
try:
    subprocess.Popen([sys.executable, "main.py"], cwd=ROOT, creationflags=FLAGS,
                     stdout=log, stderr=log)
finally:
    log.close()
