"""仅由修复脚本在 WSL 中调用：原子备份 Docker Secrets Engine 通信目录。"""
import os
import re
import sys
from pathlib import Path


def move_ipc_directory(source_text, destination_text):
    source = Path(source_text)
    destination = Path(destination_text)
    # 拒绝任意目录搬迁、重解析路径和已有备份覆盖。
    if not re.fullmatch(r"/mnt/[a-z]/Users/[^/]+/AppData/Local/docker-secrets-engine", str(source)):
        raise ValueError("Unexpected Docker IPC source")
    if destination.parent != source.parent or not re.fullmatch(
        r"docker-secrets-engine\.stale-\d{8}-\d{6}-[a-f0-9]{8}", destination.name
    ):
        raise ValueError("Unexpected IPC backup destination")
    if source.resolve(strict=True) != source or not source.is_dir():
        raise ValueError("IPC source is not an ordinary directory")
    if os.path.lexists(destination):
        raise FileExistsError("IPC backup already exists")
    os.rename(source, destination)
    print("IPC backup:", destination)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Expected source and destination paths")
    move_ipc_directory(*sys.argv[1:])
