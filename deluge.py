from __future__ import annotations

import base64
import sys
from pathlib import Path
from typing import List
from deluge_client import DelugeRPCClient


DELUGE_HOST: str = "localhost"
DELUGE_PORT: int = 58846
DELUGE_USERNAME: str = "localclient"
DELUGE_PASSWORD: str = ""


def get_torrent_files(folder: Path) -> List[Path]:
    if not folder.exists() or not folder.is_dir():
        raise ValueError(f"La carpeta {folder} no existe o no es válida")

    return [f for f in folder.iterdir() if f.suffix.lower() == ".torrent"]


def connect() -> DelugeRPCClient:
    client: DelugeRPCClient = DelugeRPCClient(
        DELUGE_HOST,
        DELUGE_PORT,
        DELUGE_USERNAME,
        DELUGE_PASSWORD,
    )

    client.connect()

    if not client.connected:
        raise ConnectionError("No se pudo conectar al daemon RPC de Deluge")

    return client


def upload_torrent(
    client: DelugeRPCClient,
    torrent_path: Path,
    download_location: str,
) -> None:
    with torrent_path.open("rb") as f:
        torrent_bytes: bytes = f.read()

    torrent_base64: str = base64.b64encode(torrent_bytes).decode("utf-8")

    options: dict[str, str | bool] = {
        "download_location": download_location,
        "add_paused": False,
    }

    torrent_id: str | None = client.call(
        "core.add_torrent_file",
        torrent_path.name,
        torrent_base64,
        options,
    )

    if torrent_id is None:
        print(f"[SKIP] Ya existe: {torrent_path.name}")
    else:
        print(f"[OK] Añadido: {torrent_path.name}")

def main() -> None:
    if len(sys.argv) != 3:
        print("Uso:")
        print("python script.py <carpeta_torrents> <carpeta_descarga>")
        sys.exit(1)

    torrents_folder: Path = Path(sys.argv[1])
    download_folder: str = sys.argv[2]

    torrent_files: List[Path] = get_torrent_files(torrents_folder)

    if not torrent_files:
        print("No se encontraron torrents.")
        return

    client: DelugeRPCClient = connect()

    try:
        for torrent_file in torrent_files:
            upload_torrent(client, torrent_file, download_folder)
    finally:
        client.disconnect()


if __name__ == "__main__":
    main()
