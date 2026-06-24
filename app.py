import tkinter as tk
from tkinter import ttk, filedialog, scrolledtext, messagebox
import threading
from pathlib import Path
import queue


class TrafficAnalyzerApp:
    BG = "#0f0f1a"
    SURFACE = "#1a1a2e"
    CARD = "#252538"
    ACCENT = "#6366f1"
    ACCENT_DARK = "#4f46e5"
    TEXT = "#f1f5f9"
    SUBTEXT = "#94a3b8"
    MUTED = "#475569"
    SUCCESS = "#22c55e"
    WARNING = "#f59e0b"
    ERROR = "#ef4444"
    BORDER = "#2e3050"

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Local Traffic Analyzer")
        self.root.geometry("920x660")
        self.root.minsize(720, 520)
        self.root.configure(bg=self.BG)

        self.selected_video = tk.StringVar()
        self.query_var = tk.StringVar()
        self.progress_queue = queue.Queue()
        self._analyzer = None
        self._analyzer_video = None
        self._analyzing = False

        self._setup_styles()
        self._build_header()
        self._build_main_area()
        self._show_video_selection()
        self._poll_progress()

    def _setup_styles(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background=self.BG)
        style.configure("Horizontal.TProgressbar",
                        background=self.ACCENT, troughcolor=self.SURFACE,
                        borderwidth=0, lightcolor=self.ACCENT, darkcolor=self.ACCENT)
        style.configure("Vertical.TScrollbar",
                        background=self.SURFACE, troughcolor=self.BG,
                        borderwidth=0, arrowcolor=self.SUBTEXT)

    def _build_header(self):
        header = tk.Frame(self.root, bg=self.SURFACE, height=58)
        header.pack(fill="x")
        header.pack_propagate(False)

        inner = tk.Frame(header, bg=self.SURFACE)
        inner.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(inner, text="\u25b6",
                 font=("Segoe UI", 16), bg=self.SURFACE, fg=self.ACCENT).pack(side="left", padx=(0, 8))
        tk.Label(inner, text="Local Traffic Analyzer",
                 font=("Segoe UI", 13, "bold"), bg=self.SURFACE, fg=self.TEXT).pack(side="left")

    def _build_main_area(self):
        self.main_area = tk.Frame(self.root, bg=self.BG)
        self.main_area.pack(fill="both", expand=True, padx=28, pady=22)

    def _clear_main(self):
        for w in self.main_area.winfo_children():
            w.destroy()

    def _label(self, parent, text, size=10, bold=False, color=None, bg=None):
        weight = "bold" if bold else "normal"
        return tk.Label(parent,
                        text=text,
                        font=("Segoe UI", size, weight),
                        bg=bg or self.BG,
                        fg=color or self.TEXT)

    def _card(self, parent, **kw):
        return tk.Frame(parent, bg=self.CARD,
                        highlightthickness=1,
                        highlightbackground=self.BORDER, **kw)

    def _btn(self, parent, text, command, primary=False, **kw):
        bg = self.ACCENT if primary else self.SURFACE
        abg = self.ACCENT_DARK if primary else self.CARD
        return tk.Button(parent, text=text, command=command,
                         font=("Segoe UI", 9, "bold" if primary else "normal"),
                         bg=bg, fg="white" if primary else self.TEXT,
                         activebackground=abg, activeforeground="white",
                         relief="flat", cursor="hand2",
                         padx=14, pady=7, **kw)

    # ──────────────────────────────────────────
    # VIEW 1: Video Selection
    # ──────────────────────────────────────────

    def _show_video_selection(self):
        self._clear_main()

        self._label(self.main_area, "Select a Video", size=17, bold=True).pack(anchor="w", pady=(0, 3))
        self._label(self.main_area, "Choose an MP4 video file to analyze",
                    color=self.SUBTEXT).pack(anchor="w", pady=(0, 18))

        # Browse card
        card = self._card(self.main_area)
        card.pack(fill="x", pady=(0, 14))
        inner = tk.Frame(card, bg=self.CARD)
        inner.pack(fill="x", padx=20, pady=16)

        self._label(inner, "Browse from filesystem", size=11, bold=True, bg=self.CARD).pack(anchor="w")
        self._label(inner, "Select any MP4 file from your computer",
                    color=self.SUBTEXT, bg=self.CARD).pack(anchor="w", pady=(2, 10))

        row = tk.Frame(inner, bg=self.CARD)
        row.pack(fill="x")

        self._path_lbl = tk.Label(row, text="No file selected",
                                   font=("Consolas", 9), bg=self.SURFACE,
                                   fg=self.MUTED, anchor="w", padx=10)
        self._path_lbl.pack(side="left", fill="x", expand=True, ipady=8)

        self._btn(row, "Browse...", self._browse_file, primary=True).pack(side="right", padx=(8, 0))

        # Videos folder listing
        videos_dir = Path("videos")
        mp4_files = sorted(videos_dir.glob("*.mp4")) if videos_dir.exists() else []

        if mp4_files:
            self._label(self.main_area, "Or pick from videos/ folder",
                        size=10, bold=True, color=self.SUBTEXT).pack(anchor="w", pady=(4, 8))

            list_card = self._card(self.main_area)
            list_card.pack(fill="x")

            for mp4 in mp4_files:
                self._video_row(list_card, mp4)
                tk.Frame(list_card, bg=self.BORDER, height=1).pack(fill="x")


    def _video_row(self, parent, mp4: Path):
        row = tk.Frame(parent, bg=self.CARD, cursor="hand2")
        row.pack(fill="x")
        row.bind("<Enter>", lambda e: row.configure(bg=self.SURFACE))
        row.bind("<Leave>", lambda e: row.configure(bg=self.CARD))

        tk.Label(row, text="\u25b6", font=("Segoe UI", 11),
                 bg=self.CARD, fg=self.ACCENT, padx=16, pady=12).pack(side="left")

        info = tk.Frame(row, bg=self.CARD)
        info.pack(side="left", fill="x", expand=True)
        tk.Label(info, text=mp4.name, font=("Segoe UI", 10, "bold"),
                 bg=self.CARD, fg=self.TEXT).pack(anchor="w")
        size_mb = mp4.stat().st_size / (1024 * 1024)
        tk.Label(info, text=f"{size_mb:.1f} MB",
                 font=("Segoe UI", 8), bg=self.CARD, fg=self.MUTED).pack(anchor="w")

        self._btn(row, "Select", lambda p=str(mp4): self._select_video(p)).pack(
            side="right", padx=16, pady=10)

    def _browse_file(self):
        path = filedialog.askopenfilename(
            title="Select Video File",
            filetypes=[("MP4 files", "*.mp4"), ("Video files", "*.mp4 *.avi *.mov"), ("All files", "*.*")]
        )
        if path:
            self._select_video(path)

    def _select_video(self, path):
        self.selected_video.set(path)
        self._path_lbl.configure(text=Path(path).name, fg=self.TEXT)
        self.root.after(250, self._show_query_input)

    # ──────────────────────────────────────────
    # VIEW 2: Query Input
    # ──────────────────────────────────────────

    def _show_query_input(self):
        if not self.selected_video.get():
            return
        self._clear_main()

        # Back link
        self._btn(self.main_area, "\u2190 Back", self._show_video_selection).pack(anchor="w", pady=(0, 6))

        self._label(self.main_area, "Ask a Question", size=17, bold=True).pack(anchor="w", pady=(0, 3))

        # Video badge
        badge = tk.Frame(self.main_area, bg=self.SURFACE)
        badge.pack(anchor="w", pady=(0, 18))
        tk.Label(badge, text="\u25b6", font=("Segoe UI", 9),
                 bg=self.SURFACE, fg=self.ACCENT, padx=8, pady=4).pack(side="left")
        tk.Label(badge, text=Path(self.selected_video.get()).name,
                 font=("Consolas", 9), bg=self.SURFACE, fg=self.TEXT,
                 padx=6, pady=4).pack(side="left")

        # Query card
        card = self._card(self.main_area)
        card.pack(fill="x", pady=(0, 14))
        inner = tk.Frame(card, bg=self.CARD)
        inner.pack(fill="x", padx=20, pady=20)

        self._label(inner, "Your Query", size=11, bold=True, bg=self.CARD).pack(anchor="w", pady=(0, 8))

        entry_wrap = tk.Frame(inner, bg=self.ACCENT, padx=2, pady=2)
        entry_wrap.pack(fill="x")
        self._query_entry = tk.Entry(entry_wrap,
                                      font=("Segoe UI", 11),
                                      bg=self.SURFACE, fg=self.TEXT,
                                      insertbackground=self.TEXT,
                                      relief="flat",
                                      textvariable=self.query_var)
        self._query_entry.pack(fill="x", ipady=10, padx=1)
        self._query_entry.focus_set()
        self._query_entry.bind("<Return>", lambda e: self._run_analysis())

        # Examples
        self._label(inner, "Example queries:", size=9, bold=True,
                    color=self.SUBTEXT, bg=self.CARD).pack(anchor="w", pady=(16, 6))

        examples = [
            "Find all licence plates detected between 00:10 and 00:30",
            "Get timestamps when a long-haired person was detected",
            "Show when motorcycles appear in the video",
            "List all vehicles detected after 00:45",
            "When was a person with a backpack seen?",
        ]
        for ex in examples:
            r = tk.Frame(inner, bg=self.CARD, cursor="hand2")
            r.pack(fill="x", pady=1)
            tk.Label(r, text="\u2192", font=("Segoe UI", 9),
                     bg=self.CARD, fg=self.ACCENT).pack(side="left", padx=(0, 6))
            lbl = tk.Label(r, text=ex, font=("Segoe UI", 9),
                           bg=self.CARD, fg=self.SUBTEXT, cursor="hand2")
            lbl.pack(side="left")
            lbl.bind("<Button-1>", lambda e, q=ex: self._fill_example(q))
            lbl.bind("<Enter>", lambda e, l=lbl: l.configure(fg=self.TEXT))
            lbl.bind("<Leave>", lambda e, l=lbl: l.configure(fg=self.SUBTEXT))

        # Bottom: progress + analyze button
        self._progress_frame = tk.Frame(self.main_area, bg=self.BG)
        self._progress_lbl = tk.Label(self._progress_frame,
                                       text="Starting...",
                                       font=("Segoe UI", 9),
                                       bg=self.BG, fg=self.SUBTEXT)
        self._progress_lbl.pack(anchor="w")
        self._progress_bar = ttk.Progressbar(self._progress_frame,
                                              mode="determinate", length=500)
        self._progress_bar.pack(fill="x", pady=(4, 0))

        bottom = tk.Frame(self.main_area, bg=self.BG)
        bottom.pack(fill="x", side="bottom", pady=(14, 0))

        self._analyze_btn = tk.Button(bottom,
                                       text="Analyze Video",
                                       font=("Segoe UI", 10, "bold"),
                                       bg=self.ACCENT, fg="white",
                                       activebackground=self.ACCENT_DARK,
                                       activeforeground="white",
                                       relief="flat", cursor="hand2",
                                       padx=22, pady=10,
                                       command=self._run_analysis)
        self._analyze_btn.pack(side="right")

    def _fill_example(self, query):
        self.query_var.set(query)
        self._query_entry.icursor("end")

    def _run_analysis(self):
        if self._analyzing:
            return
        query = self.query_var.get().strip()
        if not query:
            messagebox.showwarning("No Query", "Please enter a query before analyzing.")
            return

        self._analyzing = True
        self._analyze_btn.configure(state="disabled", text="Analyzing...")
        self._progress_frame.pack(fill="x", pady=(0, 10), before=self._analyze_btn.master)

        threading.Thread(
            target=self._analysis_thread,
            args=(self.selected_video.get(), query),
            daemon=True
        ).start()

    def _analysis_thread(self, video_path, query):
        try:
            from src.analyzer import VideoAnalyzer
            from src.query_handler import QueryHandler

            handler = QueryHandler()
            self.progress_queue.put(("progress", "Parsing query...", 5))
            parsed = handler.parse(query)

            self.progress_queue.put(("progress", "Loading detection models...", 8))
            progress_cb = lambda msg, pct: self.progress_queue.put(("progress", msg, pct))
            if self._analyzer is None or self._analyzer_video != video_path:
                self._analyzer = VideoAnalyzer(video_path=video_path, progress_cb=progress_cb)
                self._analyzer_video = video_path
            else:
                self._analyzer.video_path = video_path
                self._analyzer._progress = progress_cb

            raw = self._analyzer.analyze(parsed)
            self.progress_queue.put(("progress", "Filtering results...", 96))
            filtered = handler.filter_results(raw, parsed)

            self.progress_queue.put(("done", query, parsed, filtered))
        except Exception as exc:
            import traceback
            self.progress_queue.put(("error", str(exc), traceback.format_exc()))

    def _poll_progress(self):
        try:
            while True:
                msg = self.progress_queue.get_nowait()
                kind = msg[0]
                if kind == "progress":
                    try:
                        self._progress_lbl.configure(text=msg[1])
                        self._progress_bar["value"] = msg[2]
                    except (tk.TclError, AttributeError):
                        pass
                elif kind == "done":
                    _, query, parsed, results = msg
                    self._analyzing = False
                    self._show_results(query, parsed, results)
                elif kind == "error":
                    self._analyzing = False
                    self._show_error(msg[1], msg[2])
        except queue.Empty:
            pass
        self.root.after(120, self._poll_progress)

    # ──────────────────────────────────────────
    # VIEW 3: Results
    # ──────────────────────────────────────────

    def _show_results(self, query, parsed, results):
        self._clear_main()

        # Header
        header = tk.Frame(self.main_area, bg=self.BG)
        header.pack(fill="x", pady=(0, 14))
        self._label(header, "Results", size=17, bold=True).pack(side="left")

        btns = tk.Frame(header, bg=self.BG)
        btns.pack(side="right")
        self._btn(btns, "New Query", self._show_query_input).pack(side="right", padx=(6, 0))
        self._btn(btns, "Change Video", self._show_video_selection).pack(side="right")

        # Query pill
        q_card = self._card(self.main_area)
        q_card.pack(fill="x", pady=(0, 12))
        q_inner = tk.Frame(q_card, bg=self.CARD)
        q_inner.pack(fill="x", padx=18, pady=10)
        tk.Label(q_inner, text="Query:", font=("Segoe UI", 8, "bold"),
                 bg=self.CARD, fg=self.MUTED).pack(side="left")
        tk.Label(q_inner, text=query, font=("Segoe UI", 9),
                 bg=self.CARD, fg=self.TEXT).pack(side="left", padx=(8, 0))

        # Summary row
        count = len(results)
        color = self.SUCCESS if count > 0 else self.WARNING
        summary = tk.Frame(self.main_area, bg=self.BG)
        summary.pack(fill="x", pady=(0, 10))
        tk.Label(summary,
                 text=f"Found {count} result{'s' if count != 1 else ''}",
                 font=("Segoe UI", 11, "bold"), bg=self.BG, fg=color).pack(side="left")
        if parsed.get("time_range"):
            s, e = parsed["time_range"]
            tk.Label(summary,
                     text=f"   in  {self._fmt_ts(s)} \u2013 {self._fmt_ts(e)}",
                     font=("Segoe UI", 9), bg=self.BG, fg=self.SUBTEXT).pack(side="left")

        if not results:
            empty = self._card(self.main_area)
            empty.pack(fill="x", pady=8)
            tk.Label(empty,
                     text="No detections matched your query.\nTry adjusting the time range or description.",
                     font=("Segoe UI", 10), bg=self.CARD, fg=self.SUBTEXT,
                     justify="center", pady=28).pack()
            return

        # Scrollable list
        outer = tk.Frame(self.main_area, bg=self.BG)
        outer.pack(fill="both", expand=True)

        canvas = tk.Canvas(outer, bg=self.BG, highlightthickness=0)
        sb = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        scroll_frame = tk.Frame(canvas, bg=self.BG)

        scroll_frame.bind("<Configure>",
                          lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
        canvas.configure(yscrollcommand=sb.set)

        canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        canvas.bind_all("<MouseWheel>",
                        lambda e: canvas.yview_scroll(-1 * (e.delta // 120), "units"))

        for i, r in enumerate(results):
            self._result_row(scroll_frame, i, r)

    def _result_row(self, parent, idx, result):
        row = self._card(parent)
        row.pack(fill="x", pady=3, padx=2)
        inner = tk.Frame(row, bg=self.CARD)
        inner.pack(fill="x", padx=16, pady=10)

        # Left: index + timestamp
        left = tk.Frame(inner, bg=self.CARD, width=90)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)

        tk.Label(left, text=f"#{idx + 1}",
                 font=("Segoe UI", 8), bg=self.SURFACE, fg=self.MUTED,
                 padx=6, pady=2).pack(anchor="w")
        ts = result.get("timestamp_sec", 0)
        tk.Label(left, text=self._fmt_ts(ts),
                 font=("Consolas", 12, "bold"), bg=self.CARD, fg=self.ACCENT).pack(anchor="w", pady=(4, 2))
        tk.Label(left, text=f"frame {result.get('frame_num', '?')}",
                 font=("Segoe UI", 8), bg=self.CARD, fg=self.MUTED).pack(anchor="w")

        # Divider
        tk.Frame(inner, bg=self.BORDER, width=1).pack(side="left", fill="y", padx=14)

        # Right: detection details
        right = tk.Frame(inner, bg=self.CARD)
        right.pack(side="left", fill="both", expand=True)

        det_type = result.get("type", "unknown")
        style_map = {
            "license_plate": ("License Plate", self.SUCCESS),
            "person":        ("Person",         self.ACCENT),
            "motorcycle":    ("Motorcycle",     self.WARNING),
            "vehicle":       ("Vehicle",        "#06b6d4"),
        }
        label, badge_color = style_map.get(det_type, (det_type.title(), self.MUTED))

        top_row = tk.Frame(right, bg=self.CARD)
        top_row.pack(anchor="w")
        tk.Label(top_row, text=label,
                 font=("Segoe UI", 8, "bold"),
                 bg=badge_color, fg="white", padx=8, pady=2).pack(side="left")
        if result.get("confidence"):
            tk.Label(top_row, text=f"  {result['confidence']:.0%} conf",
                     font=("Segoe UI", 8), bg=self.CARD, fg=self.MUTED).pack(side="left")

        if result.get("text"):
            tk.Label(right, text=result["text"],
                     font=("Consolas", 11, "bold"), bg=self.CARD, fg=self.TEXT).pack(anchor="w", pady=(4, 0))

        if result.get("attributes"):
            tk.Label(right, text="  ".join(result["attributes"]),
                     font=("Segoe UI", 9), bg=self.CARD, fg=self.SUBTEXT).pack(anchor="w")

        if result.get("description"):
            tk.Label(right, text=result["description"],
                     font=("Segoe UI", 9), bg=self.CARD, fg=self.SUBTEXT).pack(anchor="w")

    def _show_error(self, msg, tb):
        self._clear_main()
        self._label(self.main_area, "Analysis Error", size=16, bold=True, color=self.ERROR).pack(anchor="w", pady=(0, 8))
        self._label(self.main_area, msg, color=self.TEXT).pack(anchor="w", pady=(0, 12))

        tb_box = scrolledtext.ScrolledText(self.main_area,
                                            font=("Consolas", 8),
                                            bg=self.CARD, fg=self.SUBTEXT,
                                            height=12, relief="flat")
        tb_box.pack(fill="both", expand=True)
        tb_box.insert("1.0", tb)
        tb_box.configure(state="disabled")

        self._btn(self.main_area, "\u2190 Back to Query", self._show_query_input).pack(
            side="bottom", anchor="w", pady=(14, 0))

    def _fmt_ts(self, seconds: float) -> str:
        m = int(seconds) // 60
        s = int(seconds) % 60
        ms = int((seconds - int(seconds)) * 10)
        return f"{m:02d}:{s:02d}.{ms}"

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    app = TrafficAnalyzerApp()
    app.run()
