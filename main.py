import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import subprocess
import shutil
import json
import os
import re
import threading
import uuid
import sys


SUPPORTED_EXTENSIONS = (".mp4", ".mkv", ".avi", ".mov", ".webm", ".flv", ".wmv")
FILETYPES = [("Video files", " ".join(f"*{e}" for e in SUPPORTED_EXTENSIONS)), ("All files", "*.*")]


def get_bundled_path():
    """Return the path where bundled FFmpeg binaries live (PyInstaller or dev)."""
    if getattr(sys, "frozen", False):
        return sys._MEIPASS
    return None


def get_ffmpeg_cmd(name):
    """Return the full path to ffmpeg/ffprobe, preferring bundled version."""
    bundled = get_bundled_path()
    if bundled:
        path = os.path.join(bundled, f"{name}.exe")
        if os.path.isfile(path):
            return path
    return name  # fall back to PATH


# ── FFmpeg helpers ───────────────────────────────────────────────

def check_ffmpeg():
    """Return (ok, version_or_error) for both ffmpeg and ffprobe."""
    for name in ("ffmpeg", "ffprobe"):
        cmd = get_ffmpeg_cmd(name)
        if cmd == name and not shutil.which(name):
            return False, f"{name} bulunamadı. Lütfen https://ffmpeg.org adresinden yükleyip PATH'e ekleyin."
    try:
        r = subprocess.run([get_ffmpeg_cmd("ffmpeg"), "-version"], capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
        version = r.stdout.split("\n")[0] if r.stdout else "unknown"
        return True, version
    except Exception as e:
        return False, str(e)


def read_metadata(filepath):
    """Read metadata via ffprobe, return dict with format and stream info."""
    cmd = [
        get_ffmpeg_cmd("ffprobe"), "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", filepath,
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
    if r.returncode != 0:
        raise RuntimeError(f"ffprobe hatası: {r.stderr.strip()}")
    data = json.loads(r.stdout)
    fmt = data.get("format", {})
    streams = data.get("streams", [])
    duration = float(fmt.get("duration", 0))
    return {
        "format_name": fmt.get("format_long_name", fmt.get("format_name", "?")),
        "duration": duration,
        "size": int(fmt.get("size", 0)),
        "format_tags": fmt.get("tags", {}),
        "streams": [
            {
                "index": s.get("index"),
                "codec_type": s.get("codec_type", "?"),
                "codec_name": s.get("codec_name", "?"),
                "tags": s.get("tags", {}),
            }
            for s in streams
        ],
    }


def remove_metadata(input_path, output_path, progress_cb, duration):
    """Strip all metadata using ffmpeg -c copy. Calls progress_cb(0-100)."""
    cmd = [
        get_ffmpeg_cmd("ffmpeg"), "-y", "-i", input_path,
        "-map", "0",
        "-c", "copy",
        "-map_metadata", "-1",
        "-map_chapters", "-1",
        "-fflags", "+bitexact",
        output_path,
    ]
    proc = subprocess.Popen(
        cmd, stderr=subprocess.PIPE, stdout=subprocess.DEVNULL,
        text=True, creationflags=subprocess.CREATE_NO_WINDOW,
    )

    time_re = re.compile(r"time=(\d+):(\d+):(\d+(?:\.\d+)?)")
    buf = ""
    for ch in iter(lambda: proc.stderr.read(1), ""):
        if ch in ("\r", "\n"):
            m = time_re.search(buf)
            if m and duration > 0:
                secs = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
                progress_cb(min(100, secs / duration * 100))
            buf = ""
        else:
            buf += ch

    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError("FFmpeg işlemi başarısız oldu.")
    progress_cb(100)


# ── GUI ──────────────────────────────────────────────────────────

class MetadataRemoverApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Video Metadata Remover")
        self.root.geometry("700x580")
        self.root.minsize(650, 520)
        self.metadata = None
        self.duration = 0
        self._build_gui()

    # ── layout ──

    def _build_gui(self):
        style = ttk.Style()
        style.theme_use("clam")
        pad = {"padx": 10, "pady": 5}

        # ─ File selection ─
        frm_file = ttk.LabelFrame(self.root, text="Dosya Seçimi")
        frm_file.pack(fill="x", **pad)

        self.var_input = tk.StringVar()
        ttk.Entry(frm_file, textvariable=self.var_input, state="readonly").pack(
            side="left", fill="x", expand=True, padx=(10, 5), pady=8
        )
        ttk.Button(frm_file, text="Gözat...", command=self._browse_input).pack(side="right", padx=(0, 10), pady=8)

        # ─ Metadata preview ─
        frm_meta = ttk.LabelFrame(self.root, text="Metadata Önizleme")
        frm_meta.pack(fill="both", expand=True, **pad)

        self.txt_meta = tk.Text(frm_meta, height=12, state="disabled", wrap="word", font=("Consolas", 9))
        sb = ttk.Scrollbar(frm_meta, command=self.txt_meta.yview)
        self.txt_meta.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y", pady=5)
        self.txt_meta.pack(fill="both", expand=True, padx=10, pady=5)

        # ─ Output options ─
        frm_out = ttk.LabelFrame(self.root, text="Çıktı Seçenekleri")
        frm_out.pack(fill="x", **pad)

        self.var_mode = tk.StringVar(value="new")
        row_mode = ttk.Frame(frm_out)
        row_mode.pack(fill="x", padx=10, pady=(8, 2))
        ttk.Radiobutton(row_mode, text="Yeni dosyaya kaydet", variable=self.var_mode, value="new", command=self._toggle_output).pack(side="left")
        ttk.Radiobutton(row_mode, text="Orijinalin üzerine yaz", variable=self.var_mode, value="overwrite", command=self._toggle_output).pack(side="left", padx=(20, 0))

        row_path = ttk.Frame(frm_out)
        row_path.pack(fill="x", padx=10, pady=(2, 8))
        self.var_output = tk.StringVar()
        self.ent_output = ttk.Entry(row_path, textvariable=self.var_output)
        self.ent_output.pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.btn_out_browse = ttk.Button(row_path, text="Gözat...", command=self._browse_output)
        self.btn_out_browse.pack(side="right")

        # ─ Progress ─
        frm_prog = ttk.Frame(self.root)
        frm_prog.pack(fill="x", **pad)

        self.progress = ttk.Progressbar(frm_prog, mode="determinate", maximum=100)
        self.progress.pack(fill="x", padx=10)
        self.lbl_status = ttk.Label(frm_prog, text="Hazır.", anchor="w")
        self.lbl_status.pack(fill="x", padx=10, pady=(3, 0))

        # ─ Action button ─
        self.btn_remove = ttk.Button(self.root, text="Metadata'yı Sil", command=self._start_removal)
        self.btn_remove.pack(pady=10)

    # ── actions ──

    def _browse_input(self):
        path = filedialog.askopenfilename(filetypes=FILETYPES)
        if not path:
            return
        self.var_input.set(path)
        self._set_default_output(path)
        self._load_metadata(path)

    def _browse_output(self):
        path = filedialog.asksaveasfilename(filetypes=FILETYPES, defaultextension=".mp4")
        if path:
            self.var_output.set(path)

    def _set_default_output(self, path):
        base, ext = os.path.splitext(path)
        self.var_output.set(f"{base}_clean{ext}")

    def _toggle_output(self):
        state = "disabled" if self.var_mode.get() == "overwrite" else "normal"
        self.ent_output.configure(state=state)
        self.btn_out_browse.configure(state=state)

    # ── metadata ──

    def _load_metadata(self, path):
        self._set_status("Metadata okunuyor...")
        self._set_meta_text("Yükleniyor...")

        def worker():
            try:
                meta = read_metadata(path)
                self.root.after(0, lambda: self._display_metadata(meta))
            except Exception as e:
                self.root.after(0, lambda: self._on_meta_error(str(e)))

        threading.Thread(target=worker, daemon=True).start()

    def _display_metadata(self, meta):
        self.metadata = meta
        self.duration = meta["duration"]
        lines = []
        lines.append(f"Format  : {meta['format_name']}")
        mins, secs = divmod(meta["duration"], 60)
        hrs, mins = divmod(int(mins), 60)
        lines.append(f"Süre    : {int(hrs):02d}:{int(mins):02d}:{secs:05.2f}")
        size_mb = meta["size"] / (1024 * 1024)
        lines.append(f"Boyut   : {size_mb:.1f} MB")
        lines.append("")

        tags = meta["format_tags"]
        if tags:
            lines.append("── Format Metadata ──")
            for k, v in tags.items():
                lines.append(f"  {k}: {v}")
            lines.append("")
        else:
            lines.append("── Format Metadata: yok ──")
            lines.append("")

        for s in meta["streams"]:
            label = f"Stream {s['index']} ({s['codec_type']}: {s['codec_name']})"
            stags = s["tags"]
            if stags:
                lines.append(f"── {label} ──")
                for k, v in stags.items():
                    lines.append(f"  {k}: {v}")
            else:
                lines.append(f"── {label}: metadata yok ──")
            lines.append("")

        has_any = bool(tags) or any(s["tags"] for s in meta["streams"])
        if not has_any:
            lines.append("Bu dosyada herhangi bir metadata bulunamadı.")

        self._set_meta_text("\n".join(lines))
        self._set_status("Metadata okundu." if has_any else "Metadata bulunamadı.")

    def _on_meta_error(self, msg):
        self._set_meta_text(f"Hata: {msg}")
        self._set_status("Dosya okunamadı.")
        self.metadata = None

    # ── removal ──

    def _start_removal(self):
        input_path = self.var_input.get()
        if not input_path or not os.path.isfile(input_path):
            messagebox.showwarning("Uyarı", "Lütfen geçerli bir video dosyası seçin.")
            return

        overwrite = self.var_mode.get() == "overwrite"
        if overwrite:
            if not messagebox.askyesno("Onay", "Orijinal dosyanın üzerine yazılacak. Devam etmek istiyor musunuz?"):
                return
            output_path = input_path  # handled via temp file
        else:
            output_path = self.var_output.get()
            if not output_path:
                messagebox.showwarning("Uyarı", "Lütfen bir çıktı yolu belirleyin.")
                return

        self.btn_remove.configure(state="disabled")
        self.progress["value"] = 0
        self._set_status("Metadata siliniyor...")

        def worker():
            try:
                if overwrite:
                    d = os.path.dirname(input_path)
                    ext = os.path.splitext(input_path)[1]
                    tmp = os.path.join(d, f"_tmp_{uuid.uuid4().hex}{ext}")
                    remove_metadata(input_path, tmp, self._update_progress, self.duration)
                    os.replace(tmp, input_path)
                else:
                    remove_metadata(input_path, output_path, self._update_progress, self.duration)
                self.root.after(0, lambda: self._on_removal_done(True, overwrite, input_path))
            except Exception as e:
                # clean up temp file on failure
                if overwrite:
                    try:
                        os.remove(tmp)
                    except OSError:
                        pass
                self.root.after(0, lambda: self._on_removal_done(False, overwrite, str(e)))

        threading.Thread(target=worker, daemon=True).start()

    def _update_progress(self, pct):
        self.root.after(0, lambda: self.progress.configure(value=pct))

    def _on_removal_done(self, success, overwrite, detail):
        self.btn_remove.configure(state="normal")
        if success:
            self.progress["value"] = 100
            self._set_status("Metadata başarıyla silindi!")
            messagebox.showinfo("Başarılı", "Metadata başarıyla silindi!")
            # Reload metadata to show the clean state
            path = self.var_input.get() if overwrite else self.var_output.get()
            if path and os.path.isfile(path):
                self._load_metadata(self.var_input.get() if overwrite else self.var_output.get())
        else:
            self.progress["value"] = 0
            self._set_status(f"Hata: {detail}")
            messagebox.showerror("Hata", f"Metadata silinemedi:\n{detail}")

    # ── helpers ──

    def _set_meta_text(self, text):
        self.txt_meta.configure(state="normal")
        self.txt_meta.delete("1.0", "end")
        self.txt_meta.insert("1.0", text)
        self.txt_meta.configure(state="disabled")

    def _set_status(self, text):
        self.lbl_status.configure(text=text)

    def check_ffmpeg_availability(self):
        ok, msg = check_ffmpeg()
        if not ok:
            self._set_status(f"FFmpeg bulunamadı!")
            self.btn_remove.configure(state="disabled")
            messagebox.showerror("FFmpeg Bulunamadı", msg)
        else:
            self._set_status(f"Hazır. ({msg})")


def main():
    root = tk.Tk()
    app = MetadataRemoverApp(root)
    root.after(100, app.check_ffmpeg_availability)
    root.mainloop()


if __name__ == "__main__":
    main()
