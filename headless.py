"""Statement Finder (headless): no window, no output, no report. Copies the statements it finds and exits.

    "Statement Finder Headless.exe"                          searches every fixed drive (C:, D: ...)
    "Statement Finder Headless.exe" <folder>                 searches that folder
    "Statement Finder Headless.exe" <folder> <copy into>     ... and copies into another folder

The copies go to Downloads\\Statement Finder unless a second folder is given.
Exit code: 0 done, 1 failed (details in %APPDATA%\\StatementFinder\\crash.log), 2 bad folders.
This file never loads the window library, so its exe stays small.
"""
import multiprocessing as mp
import os
import string
import sys
import threading
import time
import traceback

import finder_core as core

OUTPUT_NAME = 'Statement Finder'
SETTINGS_DIR = os.path.join(os.environ.get('APPDATA') or os.path.expanduser('~'), 'StatementFinder')
CRASH_FILE = os.path.join(SETTINGS_DIR, 'crash.log')


def downloads_folder():
    """The user's Downloads folder, where Windows really keeps it (it may have been moved), else ~/Downloads."""
    if os.name == 'nt':
        try:
            import ctypes
            from ctypes import wintypes

            class GUID(ctypes.Structure):
                _fields_ = [('d1', wintypes.DWORD), ('d2', wintypes.WORD), ('d3', wintypes.WORD), ('d4', ctypes.c_ubyte * 8)]

            downloads = GUID(0x374DE290, 0x123F, 0x4565, (ctypes.c_ubyte * 8)(0x91, 0x64, 0x39, 0xC4, 0x92, 0x5E, 0x46, 0x7B))
            p = ctypes.c_wchar_p()
            if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(downloads), 0, None, ctypes.byref(p)) == 0:
                path = p.value
                ctypes.windll.ole32.CoTaskMemFree(p)
                if path:
                    return path
        except Exception:
            pass
    return os.path.join(os.path.expanduser('~'), 'Downloads')


def default_output():
    return os.path.join(downloads_folder(), OUTPUT_NAME)


# cloud drives that call themselves "fixed" but download every file that is read (Google Drive for desktop's G:)
CLOUD_DRIVE_LABELS = ('google drive',)


def _volume_label(root):
    import ctypes
    label = ctypes.create_unicode_buffer(261)
    if ctypes.windll.kernel32.GetVolumeInformationW(root, label, 261, None, None, None, None, 0):
        return label.value
    return ''


def fixed_drives():
    """Every local hard drive / SSD (C:\\, D:\\ ...). Network, USB-removable, CD and cloud drives are left out."""
    if os.name != 'nt':
        return [os.path.expanduser('~')]
    import ctypes
    mask = ctypes.windll.kernel32.GetLogicalDrives()
    drives = []
    for i, letter in enumerate(string.ascii_uppercase):
        root = letter + ':\\'
        if not (mask >> i & 1) or ctypes.windll.kernel32.GetDriveTypeW(root) != 3:     # 3 = DRIVE_FIXED
            continue
        if any(c in _volume_label(root).lower() for c in CLOUD_DRIVE_LABELS):
            continue
        drives.append(root)
    return drives


def same_folder(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def log_crash(text):
    try:
        os.makedirs(SETTINGS_DIR, exist_ok=True)
        with open(CRASH_FILE, 'a', encoding='utf-8') as f:
            f.write(time.strftime('%Y-%m-%d %H:%M:%S') + '\n' + text + '\n')
    except OSError:
        pass


def headless(args):
    """[<folder to search> [<folder to copy into>]] -> exit code. With no folder, every fixed drive is searched."""
    folders = [a for a in args if not a.startswith('--')]
    dest = os.path.abspath(folders[1]) if len(folders) > 1 else default_output()
    if folders:
        if not os.path.isdir(folders[0]) or same_folder(folders[0], dest):
            return 2
        sources = os.path.abspath(folders[0])
    else:
        sources = fixed_drives()
        if not sources:
            return 2
    try:
        core.run(sources, dest, {'report': False}, lambda _ev: None, threading.Event())
    except Exception:
        log_crash(traceback.format_exc())
        return 1
    return 0


def main():
    mp.freeze_support()
    sys.exit(headless(sys.argv[1:]))


if __name__ == '__main__':
    main()
