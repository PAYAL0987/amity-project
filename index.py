# meditation_app.py
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import time
import json
import threading
import os

# Optional modules
try:
    import pyttsx3
except Exception:
    pyttsx3 = None

try:
    import simpleaudio as sa
except Exception:
    sa = None

HISTORY_FILE = "sessions.json"

GUIDED_SCRIPT = {
    "start": "Welcome. Sit comfortably. Close your eyes and breathe slowly.",
    "halfway": "You are halfway through. Keep breathing gently and relax all muscles.",
    "end": "Gently open your eyes. Take this calm with you. Session complete."
}

class MeditationApp:
    def _init_(self, root):
        self.root = root
        root.title("Meditation App")
        root.geometry("420x320")
        root.resizable(False, False)

        self.engine = None
        if pyttsx3:
            try:
                self.engine = pyttsx3.init()
            except Exception:
                self.engine = None

        self.bg_wave_obj = None
        self.bg_play_obj = None
        self.bg_loop = False

        self.create_widgets()
        self.reset_timer_state()
        self.load_history()

    def create_widgets(self):
        pad = 8
        frm = ttk.Frame(self.root, padding=pad)
        frm.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frm, text="Meditation Session", font=("Helvetica", 16, "bold")).pack(pady=(0,10))

        presets_frame = ttk.Frame(frm)
        presets_frame.pack(fill=tk.X, pady=(0,10))
        ttk.Label(presets_frame, text="Presets:").pack(side=tk.LEFT, padx=(0,8))
        for m in (5,10,15,20,30):
            btn = ttk.Button(presets_frame, text=f"{m} min", command=lambda m=m: self.set_minutes(m))
            btn.pack(side=tk.LEFT, padx=3)

        custom_frame = ttk.Frame(frm)
        custom_frame.pack(fill=tk.X, pady=(0,10))
        ttk.Label(custom_frame, text="Custom (min):").pack(side=tk.LEFT)
        self.custom_var = tk.StringVar()
        ttk.Entry(custom_frame, width=6, textvariable=self.custom_var).pack(side=tk.LEFT, padx=6)
        ttk.Button(custom_frame, text="Set", command=self.set_custom).pack(side=tk.LEFT)

        # Background sound selection
        bg_frame = ttk.Frame(frm)
        bg_frame.pack(fill=tk.X, pady=(0,10))
        ttk.Label(bg_frame, text="Background (optional):").pack(side=tk.LEFT)
        ttk.Button(bg_frame, text="Choose WAV", command=self.choose_bg).pack(side=tk.LEFT, padx=6)
        self.bg_label = ttk.Label(bg_frame, text="No file")
        self.bg_label.pack(side=tk.LEFT, padx=6)

        # Timer display
        self.time_label = ttk.Label(frm, text="00:00", font=("Helvetica", 32))
        self.time_label.pack(pady=(6,6))

        # Controls
        controls = ttk.Frame(frm)
        controls.pack(pady=(6,6))
        self.start_btn = ttk.Button(controls, text="Start", command=self.start_session)
        self.start_btn.grid(row=0, column=0, padx=6)
        self.pause_btn = ttk.Button(controls, text="Pause", command=self.pause, state=tk.DISABLED)
        self.pause_btn.grid(row=0, column=1, padx=6)
        self.resume_btn = ttk.Button(controls, text="Resume", command=self.resume, state=tk.DISABLED)
        self.resume_btn.grid(row=0, column=2, padx=6)
        self.stop_btn = ttk.Button(controls, text="Stop", command=self.stop, state=tk.DISABLED)
        self.stop_btn.grid(row=0, column=3, padx=6)

        # Session info
        bottom = ttk.Frame(frm)
        bottom.pack(fill=tk.BOTH, expand=True, pady=(8,0))
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(bottom, textvariable=self.status_var).pack()

        # History button
        ttk.Button(frm, text="Show History", command=self.show_history).pack(pady=(6,0))

    def set_minutes(self, minutes):
        self.total_seconds = minutes * 60
        self.remaining_seconds = self.total_seconds
        self.update_time_label()
        self.status_var.set(f"Set {minutes} minutes")

    def set_custom(self):
        s = self.custom_var.get().strip()
        try:
            m = float(s)
            if m <= 0:
                raise ValueError
            self.set_minutes(m)
        except Exception:
            messagebox.showerror("Invalid", "Please enter a positive number for minutes.")

    def choose_bg(self):
        path = filedialog.askopenfilename(filetypes=[("WAV files", ".wav"), ("All files", ".*")])
        if path:
            self.bg_label.config(text=os.path.basename(path))
            if sa:
                try:
                    self.bg_wave_obj = sa.WaveObject.from_wave_file(path)
                    self.status_var.set("Background loaded")
                except Exception as e:
                    messagebox.showwarning("Background", f"Could not load WAV: {e}")
                    self.bg_wave_obj = None
            else:
                self.bg_wave_obj = path  # store path but playback won't work without simpleaudio
                self.status_var.set("Background selected (install simpleaudio for playback)")

    def reset_timer_state(self):
        self.total_seconds = 0
        self.remaining_seconds = 0
        self._running = False
        self._paused = False
        self._session_start_time = None
        self._guidance_flags = {"start": False, "halfway": False, "end": False}
        self.update_time_label()

    def update_time_label(self):
        s = int(self.remaining_seconds)
        mins = s // 60
        secs = s % 60
        self.time_label.config(text=f"{mins:02d}:{secs:02d}")

    def start_session(self):
        if self.total_seconds <= 0:
            messagebox.showinfo("Set session", "Please choose a preset or set a custom duration first.")
            return
        if self._running:
            return
        self._running = True
        self._paused = False
        self._session_start_time = time.time()
        self._guidance_flags = {"start": False, "halfway": False, "end": False}
        self.start_btn.config(state=tk.DISABLED)
        self.pause_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.NORMAL)
        self.resume_btn.config(state=tk.DISABLED)
        self.status_var.set("Session running")
        # start background playback if available
        if sa and self.bg_wave_obj:
            self.bg_loop = True
            threading.Thread(target=self._bg_play_loop, daemon=True).start()
        # speak start guidance
        self._maybe_speak("start")
        self._tick()

    def _bg_play_loop(self):
        # loops the loaded WaveObject until stopped
        try:
            while self.bg_loop and self._running:
                play_obj = self.bg_wave_obj.play()
                play_obj.wait_done()
        except Exception:
            pass

    def _maybe_speak(self, key):
        if self.engine and key in GUIDED_SCRIPT:
            text = GUIDED_SCRIPT[key]
            # run TTS in separate thread
            def speak_text(t):
                try:
                    self.engine.say(t)
                    self.engine.runAndWait()
                except Exception:
                    pass
            threading.Thread(target=speak_text, args=(text,), daemon=True).start()

    def _tick(self):
        if not self._running or self._paused:
            return
        if self.remaining_seconds <= 0:
            self.update_time_label()
            self.finish_session()
            return
        # guidance checks
        elapsed = self.total_seconds - self.remaining_seconds
        if not self._guidance_flags["start"] and elapsed >= 0:
            self._guidance_flags["start"] = True  # start guidance already triggered at session start
        if not self._guidance_flags["halfway"] and elapsed >= self.total_seconds / 2:
            self._guidance_flags["halfway"] = True
            self._maybe_speak("halfway")
        # decrement
        self.remaining_seconds -= 1
        self.update_time_label()
        # schedule next tick in 1 second
        self.root.after(1000, self._tick)

    def pause(self):
        if not self._running or self._paused:
            return
        self._paused = True
        self.pause_btn.config(state=tk.DISABLED)
        self.resume_btn.config(state=tk.NORMAL)
        self.status_var.set("Paused")
        # stop background loop temporarily
        self.bg_loop = False

    def resume(self):
        if not self._running or not self._paused:
            return
        self._paused = False
        self.pause_btn.config(state=tk.NORMAL)
        self.resume_btn.config(state=tk.DISABLED)
        self.status_var.set("Resumed")
        # resume background
        if sa and self.bg_wave_obj:
            self.bg_loop = True
            threading.Thread(target=self._bg_play_loop, daemon=True).start()
        self._tick()

    def stop(self):
        if not self._running:
            return
        if messagebox.askyesno("Stop", "Are you sure you want to stop the session?"):
            self._running = False
            self._paused = False
            self.bg_loop = False
            self.start_btn.config(state=tk.NORMAL)
            self.pause_btn.config(state=tk.DISABLED)
            self.resume_btn.config(state=tk.DISABLED)
            self.stop_btn.config(state=tk.DISABLED)
            self.status_var.set("Stopped")
            # reset remaining to total (or leave as 0?) We'll leave current remaining
            self.save_session(finished=False)
            # do not reset UI timer so user sees where they stopped

    def finish_session(self):
        self._running = False
        self.bg_loop = False
        self.pause_btn.config(state=tk.DISABLED)
        self.resume_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.DISABLED)
        self.start_btn.config(state=tk.NORMAL)
        self.status_var.set("Complete")
        self.update_time_label()
        self._maybe_speak("end")
        # mark end guidance
        self._guidance_flags["end"] = True
        self.save_session(finished=True)
        messagebox.showinfo("Session complete", "Well done — your meditation session is complete.")

    def save_session(self, finished=True):
        start = self._session_start_time or time.time()
        end = time.time()
        duration_done = (self.total_seconds - self.remaining_seconds) if self.total_seconds else 0
        entry = {
            "start_time": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(start)),
            "end_time": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(end)),
            "intended_seconds": int(self.total_seconds),
            "completed_seconds": int(duration_done),
            "finished": bool(finished)
        }
        history = []
        if os.path.exists(HISTORY_FILE):
            try:
                with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                    history = json.load(f)
            except Exception:
                history = []
        history.append(entry)
        try:
            with open(HISTORY_FILE, "w", encoding="utf-8") as f:
                json.dump(history, f, indent=2)
            self.status_var.set("Session saved")
        except Exception as e:
            self.status_var.set(f"Save failed: {e}")

    def load_history(self):
        self.history = []
        if os.path.exists(HISTORY_FILE):
            try:
                with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                    self.history = json.load(f)
            except Exception:
                self.history = []

    def show_history(self):
        self.load_history()
        if not self.history:
            messagebox.showinfo("History", "No session history found.")
            return
        win = tk.Toplevel(self.root)
        win.title("Session History")
        win.geometry("500x300")
        txt = tk.Text(win, wrap=tk.NONE)
        txt.pack(fill=tk.BOTH, expand=True)
        for entry in reversed(self.history[-200:]):  # show last 200 entries
            txt.insert(tk.END, f"Start: {entry['start_time']}\n")
            txt.insert(tk.END, f"End:   {entry['end_time']}\n")
            txt.insert(tk.END, f"Intended (s): {entry['intended_seconds']}, Completed (s): {entry['completed_seconds']}, Finished: {entry['finished']}\n")
            txt.insert(tk.END, "-"*60 + "\n")
        txt.config(state=tk.DISABLED)

if _name_ == "_main_":
    root = tk.Tk()
    app = MeditationApp(root)
    root.mainloop()