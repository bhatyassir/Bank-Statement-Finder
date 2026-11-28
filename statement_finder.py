"""Statement Finder: finds bank statements in a folder and copies them, bank by bank, into another folder.

    Window:   double-click "Statement Finder.exe" (or "Statement Finder.bat"), pick the folder to search, and it starts.
              The copies go to Downloads\\Statement Finder unless you choose another folder.
    Silent:   "Statement Finder Headless.exe" (see headless.py), or "Statement Finder.exe" --headless [<folder> [<copy into>]]

Your originals are never moved, renamed or changed: files are only copied.
The engine is in finder_core.py. This file is only the window and the silent mode.
"""
import json
import multiprocessing as mp
import os
import queue
import sys
import threading
import time
import traceback
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import finder_core as core
import headless as hl

APP_NAME = 'Statement Finder'
SETTINGS_DIR = hl.SETTINGS_DIR
SETTINGS_FILE = os.path.join(SETTINGS_DIR, 'settings.json')
# next to this file when run from source; unpacked into sys._MEIPASS inside the built exe
ICON_FILE = os.path.join(getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__))), 'assets', 'icon.ico')

C = {'bg': '#f4f5f7', 'card': '#ffffff', 'line': '#e3e5e8', 'text': '#1f2328', 'muted': '#6a737d',
     'accent': '#2563eb', 'accent_dark': '#1d4ed8', 'accent_off': '#a9bff0', 'sure': '#15803d', 'maybe': '#b45309',
     'error': '#b91c1c'}
FONT = 'Segoe UI'


def nice_time(seconds):
    seconds = int(seconds)
    if seconds < 60:
        return f'{seconds} second{"s" if seconds != 1 else ""}'
    m, s = divmod(seconds, 60)
    if m < 60:
        return f'{m} min {s:02d} s'
    h, m = divmod(m, 60)
    return f'{h} h {m:02d} min'


def short_path(path, n=64):
    """Shortens a long path in the middle so the start (drive) and the end (folder name) stay visible."""
    return path if len(path) <= n else path[:n // 2 - 2] + ' ... ' + path[-(n // 2 - 3):]


class App:
    def __init__(self, root, ask_on_start=True):
        self.root = root
        root.title(APP_NAME)
        root.configure(bg=C['bg'])
        try:                                                          # the logo in the title bar and taskbar
            root.iconbitmap(default=ICON_FILE)
        except tk.TclError:
            pass
        self.events = queue.Queue()
        self.stop = threading.Event()
        self.thread = None
        self.running = False
        self.result = None
        self.counts = {}
        self.sure = self.not_sure = self.copied = 0
        self.last_report = ''
        self.active_source = ''
        self.source = tk.StringVar()
        self.dest = tk.StringVar(value=hl.default_output())
        self._load_settings()
        self._style()
        self._build()
        self.root.protocol('WM_DELETE_WINDOW', self._close)
        root.update_idletasks()
        scale = root.winfo_fpixels('1i') / 96.0
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        w = min(max(root.winfo_reqwidth(), int(720 * scale)), sw - 20)
        h = min(max(root.winfo_reqheight(), int(540 * scale)), sh - int(90 * scale))
        root.minsize(min(w, int(620 * scale)), min(h, int(460 * scale)))
        root.geometry(f'{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h) // 4)}')
        self._poll()
        if ask_on_start:
            root.after(150, self._pick_and_start)

    # ------------------------------------------------------------------------------------------------- look
    def _style(self):
        st = ttk.Style()
        st.theme_use('clam')
        st.configure('.', background=C['bg'], foreground=C['text'], font=(FONT, 10))
        st.configure('TFrame', background=C['bg'])
        st.configure('Card.TFrame', background=C['card'])
        st.configure('Title.TLabel', font=(FONT, 17, 'bold'))
        st.configure('Sub.TLabel', foreground=C['muted'])
        st.configure('Status.TLabel', font=(FONT, 10))
        st.configure('Count.TLabel', foreground=C['muted'], font=(FONT, 9))
        st.configure('Key.TLabel', background=C['card'], foreground=C['muted'], font=(FONT, 9))
        st.configure('Path.TLabel', background=C['card'], font=(FONT, 10))
        flat = {'borderwidth': 0, 'relief': 'flat'}
        st.configure('Accent.TButton', background=C['accent'], foreground='#ffffff', font=(FONT, 11, 'bold'),
                     padding=(26, 9), bordercolor=C['accent'], lightcolor=C['accent'], darkcolor=C['accent'],
                     focuscolor=C['accent'], **flat)
        st.map('Accent.TButton', background=[('disabled', C['accent_off']), ('pressed', C['accent_dark']), ('active', C['accent_dark'])],
               foreground=[('disabled', '#ffffff')])
        st.configure('Plain.TButton', background=C['card'], foreground=C['text'], padding=(14, 7), bordercolor=C['line'],
                     lightcolor=C['card'], darkcolor=C['card'], focuscolor=C['card'])
        st.map('Plain.TButton', background=[('active', '#eef1f5')], foreground=[('disabled', '#b4b9bf')])
        st.configure('Link.TButton', background=C['card'], foreground=C['accent'], padding=(6, 0), bordercolor=C['card'],
                     lightcolor=C['card'], darkcolor=C['card'], focuscolor=C['card'], **flat)
        st.map('Link.TButton', background=[('active', C['card'])], foreground=[('active', C['accent_dark']), ('disabled', '#b4b9bf')])
        st.configure('Details.TButton', background=C['bg'], foreground=C['muted'], padding=(0, 0), bordercolor=C['bg'],
                     lightcolor=C['bg'], darkcolor=C['bg'], focuscolor=C['bg'], font=(FONT, 9), **flat)
        st.map('Details.TButton', background=[('active', C['bg'])], foreground=[('active', C['text'])])
        st.configure('Thin.Horizontal.TProgressbar', troughcolor=C['line'], background=C['accent'], bordercolor=C['line'],
                     lightcolor=C['accent'], darkcolor=C['accent'], thickness=6)
        st.configure('Treeview', background=C['card'], fieldbackground=C['card'], foreground=C['text'], rowheight=26,
                     bordercolor=C['card'], lightcolor=C['card'], darkcolor=C['card'], borderwidth=0)
        st.map('Treeview', background=[('selected', '#e8effd')], foreground=[('selected', C['text'])])
        st.configure('Treeview.Heading', background=C['card'], foreground=C['muted'], font=(FONT, 9, 'bold'), relief='flat',
                     bordercolor=C['line'], lightcolor=C['card'], darkcolor=C['card'])
        st.map('Treeview.Heading', background=[('active', C['card'])])
        st.configure('Vertical.TScrollbar', background=C['line'], troughcolor=C['card'], bordercolor=C['card'], arrowcolor=C['muted'],
                     lightcolor=C['line'], darkcolor=C['line'])

    def _card(self, parent, **pack):
        f = tk.Frame(parent, bg=C['card'], highlightbackground=C['line'], highlightcolor=C['line'], highlightthickness=1)
        f.pack(**pack)
        return f

    def _build(self):
        outer = ttk.Frame(self.root, padding=(20, 16, 20, 14))
        outer.pack(fill='both', expand=True)
        ttk.Label(outer, text=APP_NAME, style='Title.TLabel').pack(anchor='w')
        ttk.Label(outer, text='Finds bank statements and copies them into one folder per bank. Originals are never changed.',
                  style='Sub.TLabel').pack(anchor='w', pady=(0, 12))

        # the two folders
        card = self._card(outer, fill='x')
        card.columnconfigure(1, weight=1)
        self.source_lbl, self.dest_lbl = tk.StringVar(), tk.StringVar()
        self.source_btn = self.dest_btn = None
        for r, (key, var, cmd) in enumerate((('SEARCH', self.source_lbl, self._browse_source),
                                             ('COPY TO', self.dest_lbl, self._browse_dest))):
            ttk.Label(card, text=key, style='Key.TLabel', width=9).grid(row=r, column=0, sticky='w', padx=(14, 6), pady=(10 if r == 0 else 2, 10 if r else 2))
            ttk.Label(card, textvariable=var, style='Path.TLabel').grid(row=r, column=1, sticky='w', pady=(10 if r == 0 else 2, 10 if r else 2))
            btn = ttk.Button(card, text='Change', style='Link.TButton', command=cmd, cursor='hand2')
            btn.grid(row=r, column=2, padx=(6, 10))
            if r == 0:
                self.source_btn = btn
            else:
                self.dest_btn = btn
        self.source.trace_add('write', lambda *_: self.source_lbl.set(short_path(self.source.get()) or 'No folder chosen yet'))
        self.dest.trace_add('write', lambda *_: self.dest_lbl.set(short_path(self.dest.get())))
        self.source_lbl.set(short_path(self.source.get()) or 'No folder chosen yet')
        self.dest_lbl.set(short_path(self.dest.get()))

        # action row
        go = ttk.Frame(outer)
        go.pack(fill='x', pady=(14, 10))
        self.go_btn = ttk.Button(go, text='Start search', style='Accent.TButton', command=self._go, cursor='hand2')
        self.go_btn.pack(side='left')
        self.open_btn = ttk.Button(go, text='Open folder', style='Plain.TButton', command=self._open_dest, state='disabled')
        self.open_btn.pack(side='right')
        self.report_btn = ttk.Button(go, text='Open report', style='Plain.TButton', command=self._open_report, state='disabled')
        self.report_btn.pack(side='right', padx=8)

        self.bar = ttk.Progressbar(outer, mode='determinate', style='Thin.Horizontal.TProgressbar')
        self.bar.pack(fill='x')
        self.status = tk.StringVar(value='Choose the folder to search.')
        ttk.Label(outer, textvariable=self.status, style='Status.TLabel', wraplength=900, justify='left').pack(anchor='w', pady=(8, 0))
        self.counter = tk.StringVar(value='')
        ttk.Label(outer, textvariable=self.counter, style='Count.TLabel').pack(anchor='w')

        # results by bank
        res = self._card(outer, fill='both', expand=True, pady=(10, 0))
        self.tree = ttk.Treeview(res, columns=('bank', 'sure', 'maybe'), show='headings', height=6)
        scale = self.root.winfo_fpixels('1i') / 96.0
        for col, text, width, anchor in (('bank', 'BANK', 360, 'w'), ('sure', 'SURE', 110, 'e'), ('maybe', 'NOT SURE', 110, 'e')):
            self.tree.heading(col, text=text, anchor=anchor)
            self.tree.column(col, width=int(width * scale), minwidth=int(width * scale) if col != 'bank' else 120,
                             anchor=anchor, stretch=(col == 'bank'))
        self.tree.tag_configure('total', font=(FONT, 10, 'bold'))
        sb = ttk.Scrollbar(res, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side='left', fill='both', expand=True, padx=(10, 0), pady=8)
        sb.pack(side='left', fill='y', pady=8, padx=(0, 6))

        # details (each file found), folded away until asked for
        self.details_btn = ttk.Button(outer, text='Show details', style='Details.TButton', command=self._toggle_details, cursor='hand2')
        self.details_btn.pack(anchor='w', pady=(8, 0))
        self.details = self._card(outer, fill='both', expand=True, pady=(4, 0))
        self.log = tk.Text(self.details, height=8, wrap='none', state='disabled', font=('Consolas', 9), background=C['card'],
                           foreground=C['text'], relief='flat', borderwidth=0, padx=8, pady=6)
        ys = ttk.Scrollbar(self.details, orient='vertical', command=self.log.yview)
        self.log.configure(yscrollcommand=ys.set)
        self.log.pack(side='left', fill='both', expand=True)
        ys.pack(side='left', fill='y')
        for tag in ('sure', 'maybe', 'error'):
            self.log.tag_configure(tag, foreground=C[tag])
        self.log.tag_configure('note', foreground=C['muted'])
        self.details.pack_forget()

        readers = core.available_readers()
        missing = [k for k, v in readers.items() if not v]
        if missing:
            ttk.Label(outer, text='Not installed: ' + ', '.join(missing) + ' reader. Those files are skipped.',
                      foreground=C['error'], font=(FONT, 9)).pack(anchor='w', pady=(6, 0))

    def _toggle_details(self):
        if self.details.winfo_ismapped():
            self.details.pack_forget()
            self.details_btn.configure(text='Show details')
        else:
            self.details.pack(fill='both', expand=True, pady=(4, 0))
            self.details_btn.configure(text='Hide details')

    # ------------------------------------------------------------------------------------------------- settings
    def _load_settings(self):
        try:
            with open(SETTINGS_FILE, encoding='utf-8') as f:
                s = json.load(f)
        except (OSError, ValueError):
            return
        if isinstance(s.get('source'), str):
            self.source.set(s['source'])
        if isinstance(s.get('dest'), str) and s['dest'].strip():
            self.dest.set(s['dest'])

    def _save_settings(self):
        try:
            os.makedirs(SETTINGS_DIR, exist_ok=True)
            with open(SETTINGS_FILE, 'w', encoding='utf-8') as f:
                json.dump({'source': self.source.get(), 'dest': self.dest.get()}, f, indent=1)
        except OSError:
            pass

    # ------------------------------------------------------------------------------------------------- buttons
    def _ask_source(self):
        start = self.source.get() if os.path.isdir(self.source.get()) else os.path.expanduser('~')
        d = filedialog.askdirectory(parent=self.root, title='Choose the folder to search for statements', initialdir=start, mustexist=True)
        if d:
            self.source.set(os.path.normpath(d))
        return bool(d)

    def _pick_and_start(self):
        if not self.running and self._ask_source():
            self._start()

    def _browse_source(self):
        self._ask_source()

    def _browse_dest(self):
        start = self.dest.get() if os.path.isdir(self.dest.get()) else hl.downloads_folder()
        d = filedialog.askdirectory(parent=self.root, title='Folder to copy the statements into', initialdir=start)
        if d:
            self.dest.set(os.path.normpath(d))
            self._save_settings()

    def _go(self):
        if self.running:
            self._stop()
        elif not self.source.get().strip():
            self._pick_and_start()
        else:
            self._start()

    def _open(self, path):
        try:
            os.startfile(path)
        except (OSError, AttributeError):
            messagebox.showinfo(APP_NAME, f'Could not open:\n{path}')

    def _open_dest(self):
        if os.path.isdir(self.dest.get()):
            self._open(self.dest.get())

    def _open_report(self):
        if self.last_report and os.path.isfile(self.last_report):
            self._open(self.last_report)

    def _set_running(self, running):
        self.running = running
        self.go_btn.configure(text='Stop' if running else 'Start search', state='normal')
        for b in (self.source_btn, self.dest_btn):
            b.configure(state='disabled' if running else 'normal')

    def _start(self):
        source = self.source.get().strip().strip('"')
        dest = self.dest.get().strip().strip('"') or hl.default_output()
        if not source or not os.path.isdir(source):
            messagebox.showwarning(APP_NAME, 'Choose the folder to search.')
            return
        if hl.same_folder(source, dest):
            messagebox.showwarning(APP_NAME, 'The folder to search and the folder to copy into are the same. Choose another "Copy to" folder.')
            return
        source, dest = os.path.normpath(source), os.path.normpath(dest)
        self.source.set(source)
        self.dest.set(dest)
        self.active_source = source
        self._save_settings()
        self.stop.clear()
        self.result = None
        self.counts = {}
        self.sure = self.not_sure = self.copied = 0
        self.last_report = ''
        self.tree.delete(*self.tree.get_children())
        self._log_clear()
        self.report_btn.configure(state='disabled')
        self.open_btn.configure(state='disabled')
        self.bar.configure(mode='indeterminate', value=0)
        self.bar.start(12)
        self.status.set('Starting ...')
        self.counter.set('')
        self._set_running(True)
        self.thread = threading.Thread(target=self._work, args=(source, dest, {}), daemon=True)
        self.thread.start()

    def _work(self, source, dest, opts):
        try:
            core.run(source, dest, opts, self.events.put, self.stop)
        except Exception:
            self.events.put(('error', traceback.format_exc()))

    def _stop(self):
        self.stop.set()
        self.go_btn.configure(state='disabled', text='Stopping ...')
        self.status.set('Stopping ...')

    def _close(self):
        if self.running:
            if not messagebox.askyesno(APP_NAME, 'A search is still running. Stop it and close?'):
                return
            self.stop.set()
        self._save_settings()
        self.cancel_poll()
        self.root.destroy()

    # ------------------------------------------------------------------------------------------------- events
    def _poll(self):
        try:
            for _ in range(400):
                self._handle(self.events.get_nowait())
        except queue.Empty:
            pass
        self.poll_id = self.root.after(100, self._poll)

    def cancel_poll(self):
        try:
            self.root.after_cancel(self.poll_id)
        except (tk.TclError, AttributeError):
            pass

    def _log_clear(self):
        self.log.configure(state='normal')
        self.log.delete('1.0', 'end')
        self.log.configure(state='disabled')

    def _log(self, text, tag=''):
        self.log.configure(state='normal')
        self.log.insert('end', text + '\n', tag)
        if int(self.log.index('end-1c').split('.')[0]) > 5000:
            self.log.delete('1.0', '1001.0')
        self.log.configure(state='disabled')
        self.log.see('end')

    def _tree_update(self, bank, sure=0, maybe=0):
        c = self.counts.setdefault(bank, [0, 0])
        c[0] += sure
        c[1] += maybe
        if self.tree.exists(bank):
            self.tree.item(bank, values=(bank, c[0], c[1]))
        else:
            self.tree.insert('', 'end', iid=bank, values=(bank, c[0], c[1]))

    def _counter(self):
        self.counter.set(f'Statements {self.sure:,}   ·   Not sure {self.not_sure:,}   ·   Copied {self.copied:,}')

    def _handle(self, ev):
        kind = ev[0]
        if kind == 'phase':
            self.status.set(ev[1])
        elif kind == 'walk':
            self.status.set(f'Looking for files ... {ev[1]:,} found so far')
        elif kind == 'total':
            self.bar.stop()
            if ev[1]:
                self.bar.configure(mode='determinate', maximum=ev[1], value=0)
        elif kind == 'progress':
            _k, done, total, name = ev
            self.bar.configure(value=done)
            self.status.set(f'Reading {done:,} of {total:,}   {name}')
        elif kind == 'found':
            self._found(ev[1])
        elif kind == 'error':
            self._finish_ui()
            self._log(ev[1], 'error')
            hl.log_crash(ev[1])
            messagebox.showerror(APP_NAME, 'Something went wrong. The details are under "Show details" and in\n' + hl.CRASH_FILE)
        elif kind == 'done':
            self._done(ev[1])

    def _found(self, r):
        v = r['verdict']
        try:
            rel = os.path.relpath(r['path'], self.active_source or self.source.get())
        except ValueError:
            rel = r['path']
        act = r.get('action', '')
        if v in ('statement', 'likely'):
            bank = r['bank'] or 'Bank not identified'
            if v == 'statement':
                self.sure += 1
                self._tree_update(bank, sure=1)
            else:
                self.not_sure += 1
                self._tree_update(bank, maybe=1)
            if act == 'copied':
                self.copied += 1
            label = bank + (' (card)' if r.get('kind') == 'card' else '') + ('' if v == 'statement' else ' - not sure')
            note = '' if act in ('copied', '') else f'   [{act}]'
            self._log(f'{label:<38} {rel}{note}', 'sure' if v == 'statement' else 'maybe')
        else:
            self._log(f'{"Could not be read":<38} {rel}   [{r.get("error", "")}]', 'error')
        self._counter()

    def _finish_ui(self):
        self.bar.stop()
        self.bar.configure(mode='determinate')
        self._set_running(False)

    def _done(self, s):
        self._finish_ui()
        self.result = s
        self.last_report = s.get('report', '')
        total_bank = s['statements'] + s['not_sure']
        if s['files'] and not s['stopped']:
            self.bar.configure(value=self.bar['maximum'])
        head = 'Stopped.' if s['stopped'] else 'Done.'
        if not s['files']:
            self.status.set(f'{head} No PDF, Word or text files in that folder.')
        else:
            self.status.set(f'{head} {total_bank:,} statements found in {s["read"]:,} of {s["files"]:,} files '
                            f'({nice_time(s["seconds"])}); {s["copied"]:,} copied.'
                            + (f' {s["duplicates"]:,} identical files copied once.' if s['duplicates'] else ''))
        if self.counts:
            ts, tm = sum(c[0] for c in self.counts.values()), sum(c[1] for c in self.counts.values())
            self.tree.insert('', 'end', iid='__total__', values=('All banks', ts, tm), tags=('total',))
        extra = []
        if s['locked'] or s['scanned']:
            extra.append(f'skipped {s["locked"]:,} password-protected and {s["scanned"]:,} scanned PDFs')
        if s['unreadable']:
            extra.append(f'{s["unreadable"]:,} files could not be read')
        if s['folder_problems']:
            extra.append(f'{len(s["folder_problems"]):,} folders or files could not be opened')
        if extra:
            self._log('Also: ' + '; '.join(extra) + '.', 'note')
        self._counter()
        self.open_btn.configure(state='normal' if os.path.isdir(s['dest']) else 'disabled')
        self.report_btn.configure(state='normal' if self.last_report else 'disabled')


def main():
    mp.freeze_support()
    if len(sys.argv) >= 2 and sys.argv[1] in ('--headless', '--run'):
        sys.exit(hl.headless(sys.argv[2:]))
    try:                                                              # sharp text on a high-resolution screen
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    root = tk.Tk()
    try:
        App(root)
        root.mainloop()
    except Exception:
        text = traceback.format_exc()
        hl.log_crash(text)
        messagebox.showerror(APP_NAME, 'The program stopped unexpectedly.\n\n' + text[-900:])


if __name__ == '__main__':
    main()
