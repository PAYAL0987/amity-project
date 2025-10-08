import tkinter as tk
import time
import threading

# Optional libraries
try:
    import pyttsx3   # For voice
except:
    pyttsx3 = None

try:
    import simpleaudio as sa   # For bell sound
except:
    sa = None


class MeditationApp:
    def _init_(self, root):
        self.root = root
        root.title("Meditation Timer")
        root.geometry("300x200")

        self.time_var = tk.StringVar(value="05:00")
        self.running = False

        # UI
        tk.Label(root, text="Meditation Timer", font=("Arial", 16)).pack(pady=10)
        self.label = tk.Label(root, textvariable=self.time_var, font=("Arial", 28))
        self.label.pack(pady=10)

        self.start_btn = tk.Button(root, text="Start 5 min", command=lambda: self.start_timer(5))
        self.start_btn.pack(pady=5)

        self.stop_btn = tk.Button(root, text="Stop", command=self.stop_timer)
        self.stop_btn.pack(pady=5)

    def start_timer(self, minutes):
        if self.running:
            return
        self.running = True
        seconds = minutes * 60
        threading.Thread(target=self.run_timer, args=(seconds,), daemon=True).start()

    def run_timer(self, seconds):
        if pyttsx3:
            self.speak("Start your meditation. Sit comfortably and relax.")

        while seconds >= 0 and self.running:
            mins, secs = divmod(seconds, 60)
            self.time_var.set(f"{mins:02d}:{secs:02d}")
            time.sleep(1)
            seconds -= 1

        if self.running:  # finished normally
            if sa:
                try:
                    wave_obj = sa.WaveObject.from_wave_file("bell.wav")  # put a bell.wav in same folder
                    wave_obj.play()
                except:
                    pass
            if pyttsx3:
                self.speak("Meditation complete. Slowly open your eyes.")

        self.running = False

    def stop_timer(self):
        self.running = False
        self.time_var.set("00:00")

    def speak(self, text):
        try:
            engine = pyttsx3.init()
            engine.say(text)
            engine.runAndWait()
        except:
            pass


if _name_ == "_main_":
    root = tk.Tk()
    app = MeditationApp(root)
    root.mainloop()