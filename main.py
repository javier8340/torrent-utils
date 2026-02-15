from __future__ import annotations

import os
import sys
import time
from dataclasses import dataclass
from time import sleep
from typing import List
from urllib.parse import urljoin, urlencode
from InquirerPy import inquirer

import requests
from bs4 import BeautifulSoup
from rich.console import Console
from rich.table import Table
from rich.prompt import Prompt
from rich.progress import Progress, BarColumn, DownloadColumn, TransferSpeedColumn


BASE_SEARCH_URL: str = "https://www40.mejortorrent.eu/busqueda"
HEADERS: dict[str, str] = {
    "User-Agent": "Mozilla/5.0 (compatible; AutomationScript/1.0)"
}
REQUEST_DELAY_SECONDS: float = 5.0

console: Console = Console()


@dataclass
class SearchResult:
    title: str
    url: str


def build_search_url(query: str) -> str:
    params: str = urlencode({"q": query})
    return f"{BASE_SEARCH_URL}?{params}"


def search(query: str) -> List[SearchResult]:
    url: str = build_search_url(query)

    response: requests.Response = requests.get(
        url,
        headers=HEADERS,
        timeout=15
    )
    response.raise_for_status()

    soup: BeautifulSoup = BeautifulSoup(response.text, "html.parser")

    results: List[SearchResult] = []

    # Ajusta el selector a tu HTML real
    for link in soup.select("div.flex-row"):
        lnk = link.select("a")[0]
        title: str = lnk.get_text(strip=True)
        href: str | None = lnk.get("href")

        if not href:
            continue

        full_url: str = urljoin(BASE_SEARCH_URL, href)

        results.append(SearchResult(title=title, url=full_url))

    return results

def show_selector(results: List[SearchResult]) -> List[SearchResult]:
    if not results:
        print("No se encontraron resultados.")
        return []

    # Construimos la lista de opciones para InquirerPy
    choices = [{"name": f"{r.title}", "value": r} for r in results]

    selected_results: List[SearchResult] = inquirer.checkbox(
        message="Selecciona los resultados con espacio:",
        choices=choices,
        instruction="Usa la barra espaciadora para seleccionar, Enter para confirmar"
    ).execute()

    return selected_results


def extract_filename(response: requests.Response, fallback_url: str) -> str:
    content_disposition: str | None = response.headers.get("Content-Disposition")

    if content_disposition and "filename=" in content_disposition:
        return content_disposition.split("filename=")[-1].strip('"')

    return fallback_url.rstrip("/").split("/")[-1] or "downloaded_file"

def get_torrent_url(page_url: str) -> None:
    response: requests.Response = requests.get(
        page_url,
        headers=HEADERS,
        timeout=15
    )
    response.raise_for_status()

    soup: BeautifulSoup = BeautifulSoup(response.text, "html.parser")

    # Ajusta el selector a tu HTML real
    torrent_link = soup.select("a")
    # por cada uno call to download_file(link.get("href"))
    for link in torrent_link:
        href: str | None = link.get("href")
        if href and href.endswith(".torrent"):
            download_file(urljoin(page_url, href))


def download_file(url: str, output_dir: str = "downloads") -> None:
    os.makedirs(output_dir, exist_ok=True)

    response: requests.Response = requests.get(
        url,
        headers=HEADERS,
        stream=True,
        timeout=30
    )
    response.raise_for_status()
    if response.status_code != 200:
        console.print(f"[red]Error al descargar {url}:[/red] Código {response.status_code}")
        time.sleep(30)
        download_file(url)

    filename: str = extract_filename(response, url)
    filepath: str = os.path.join(output_dir, filename)

    total_size: int = int(response.headers.get("content-length", 0))

    with Progress(
        "[progress.description]{task.description}",
        BarColumn(),
        DownloadColumn(),
        TransferSpeedColumn(),
        console=console,
    ) as progress:

        task_id: int = progress.add_task(
            f"Descargando {filename}",
            total=total_size if total_size > 0 else None
        )

        with open(filepath, "wb") as file:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    file.write(chunk)
                    progress.update(task_id, advance=len(chunk))

    console.print(f"[green]Descargado:[/green] {filepath}")
    time.sleep(REQUEST_DELAY_SECONDS)


def main() -> None:
    console.print("[bold cyan]Buscador automatizado[/bold cyan]\n")

    query: str = Prompt.ask("Introduce término de búsqueda")

    if not query.strip():
        console.print("[red]Búsqueda vacía.[/red]")
        sys.exit(1)

    try:
        results: List[SearchResult] = search(query)
    except requests.RequestException as e:
        console.print(f"[red]Error en búsqueda:[/red] {e}")
        sys.exit(1)

    selected: List[SearchResult] = show_selector(results)

    if not selected:
        console.print("[yellow]Nada seleccionado.[/yellow]")
        sys.exit(0)

    for result in selected:
        console.print(f"\n[blue]Procesando:[/blue] {result.title}")
        try:
            get_torrent_url(result.url)
            time.sleep(5)
        except requests.RequestException as e:
            console.print(f"[red]Error descargando {result.title}:[/red] {e}")


if __name__ == "__main__":
    main()
