import ctypes
import os
import subprocess
from ctypes import wintypes
from pathlib import Path
from time import sleep

import requests

CWD_PATH = Path(os.getcwd())
URL = 'http://192.168.0.101:17580/pebble'

while True:
    data = requests.get(URL).json()
    filtered_data = data['bgs'][0]
    glucose_value, trend, iob = (
        filtered_data['sgv'],
        filtered_data['direction'],
        filtered_data['iob'],
    )

    icon_files = {
        'DoubleUp': 'up_fast.ico',
        'SingleUp': 'up_fast.ico',
        'FortyFiveUp': 'up.ico',
        'Flat': 'flat.ico',
        'FortyFiveDown': 'down.ico',
        'SingleDown': 'down_fast.ico',
        'DoubleDown': 'down_fast.ico',
    }

    icon = CWD_PATH / 'icons' / icon_files.get(trend, 'unknown.ico')

    def _ps_quote(value: str) -> str:
        return "'" + value.replace("'", "''") + "'"

    def notify_explorer(path: Path, is_folder=False) -> None:
        SHChangeNotify = ctypes.windll.shell32.SHChangeNotify
        SHChangeNotify.argtypes = [wintypes.LONG, wintypes.UINT, ctypes.c_void_p, ctypes.c_void_p]
        SHChangeNotify.restype = None

        buffer = ctypes.create_unicode_buffer(str(path))

        event = 0x00001000 if is_folder else 0x00002000
        SHChangeNotify(event, 0x0005, ctypes.cast(buffer, ctypes.c_void_p), None)  # SHCNF_PATHW

    def set_shortcut(
        target: str, name: str, comment: str = '', icon: Path = None, folder: Path = CWD_PATH
    ) -> Path:

        lnk_name = name if name.lower().endswith('.lnk') else f'{name}.lnk'
        lnk_path = Path(folder) / lnk_name

        # Якщо ярлик уже є — перейменовуємо його
        shortcuts = list(Path(folder).glob('*.lnk'))
        if not lnk_path.exists() and shortcuts:
            shortcuts[0].rename(lnk_path)

        # Перевіряємо наявність іконки
        if icon is not None:
            icon = Path(icon).resolve()
            if not icon.is_file():
                raise FileNotFoundError(f'Іконку не знайдено: {icon}')

        ps = (
            f'$s = (New-Object -ComObject WScript.Shell).CreateShortcut({_ps_quote(str(lnk_path))}); '
            f'$s.TargetPath = {_ps_quote(str(Path(target).resolve()))}; '
            f'$s.Description = {_ps_quote(comment)}; '
            f'$s.IconLocation = {_ps_quote(str(icon) + ',0')}; '
            f'$s.Save()'
        )

        subprocess.run(
            ['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', ps],
            check=True,
        )
        notify_explorer(lnk_path)
        notify_explorer(folder, is_folder=True)

        return lnk_path

    target_dir = CWD_PATH / 'GlucoseToolbar'
    target_dir.mkdir(exist_ok=True)

    lnk_path = set_shortcut(
        target=str(CWD_PATH / 'script.py'),
        name=glucose_value,
        comment=f'IOB: {iob}',
        icon=icon,
        folder=target_dir,
    )

    sleep(60)
