"""
app.py
------
Entry point for the Student Performance Dashboard.

Responsibilities:
    * Ensure a sample dataset exists (generate one if missing)
    * Show a brief animated splash / loading screen
    * Load & validate the CSV
    * Launch the main Dashboard with a fade-in animation
    * Provide top-level error handling for a friendly user experience
"""

import os
import sys
import tkinter as tk
from tkinter import messagebox

import utils
from dashboard import Dashboard, Theme

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(BASE_DIR, "data", "students.csv")
SETTINGS_PATH = os.path.join(BASE_DIR, "data", "view_state.json")


class SplashScreen(tk.Toplevel):
    """Small borderless loading window shown while the dataset is prepared."""

    def __init__(self, master):
        super().__init__(master)
        self.overrideredirect(True)
        width, height = 420, 220
        self.geometry(f"{width}x{height}+{self._center_x(width)}+{self._center_y(height)}")
        self.configure(bg=Theme.SIDEBAR)

        tk.Label(self, text="\U0001F393", bg=Theme.SIDEBAR, fg="white",
                  font=("Segoe UI", 36)).pack(pady=(30, 6))
        tk.Label(self, text="Student Performance Dashboard", bg=Theme.SIDEBAR, fg="white",
                  font=("Segoe UI", 14, "bold")).pack()
        self.status_var = tk.StringVar(value="Initializing...")
        tk.Label(self, textvariable=self.status_var, bg=Theme.SIDEBAR,
                  fg="#94A3B8", font=("Segoe UI", 9)).pack(pady=(10, 0))

        self.dots = tk.Label(self, text="", bg=Theme.SIDEBAR, fg=Theme.PRIMARY_GREEN,
                              font=("Segoe UI", 16, "bold"))
        self.dots.pack(pady=10)
        self._animate_dots()

    def _center_x(self, width):
        screen_w = self.winfo_screenwidth()
        return (screen_w - width) // 2

    def _center_y(self, height):
        screen_h = self.winfo_screenheight()
        return (screen_h - height) // 2

    def _animate_dots(self, count=0):
        self.dots.configure(text="\u25CF" * (count % 4))
        self.after(300, lambda: self._animate_dots(count + 1))

    def set_status(self, text):
        self.status_var.set(text)


def ensure_dataset():
    """Create the data folder / sample CSV if they do not already exist."""
    os.makedirs(os.path.join(BASE_DIR, "data"), exist_ok=True)
    os.makedirs(os.path.join(BASE_DIR, "charts"), exist_ok=True)
    os.makedirs(os.path.join(BASE_DIR, "exports"), exist_ok=True)

    if not os.path.exists(DATA_PATH):
        utils.generate_sample_dataset(DATA_PATH, num_students=1000)


def fade_in(window, alpha=0.0):
    """Gradually increase window opacity for a smooth fade-in effect."""
    alpha += 0.08
    if alpha >= 1.0:
        window.attributes("-alpha", 1.0)
        return
    window.attributes("-alpha", alpha)
    window.after(15, lambda: fade_in(window, alpha))


def launch():
    root = tk.Tk()
    root.withdraw()  # hide main window until data is ready
    root.title("Student Performance Dashboard")

    try:
        root.attributes("-alpha", 0.0)
    except tk.TclError:
        pass  # some platforms don't support window alpha

    splash = SplashScreen(root)
    splash.update()

    def boot():
        try:
            splash.set_status("Preparing sample dataset...")
            splash.update()
            ensure_dataset()

            splash.set_status("Loading & validating data...")
            splash.update()
            dataframe, warnings = utils.load_and_validate_csv(DATA_PATH)

            splash.set_status("Building dashboard...")
            splash.update()
            Dashboard(root, dataframe, DATA_PATH, SETTINGS_PATH)

            splash.destroy()
            root.deiconify()
            fade_in(root)

            if warnings:
                root.after(400, lambda: messagebox.showwarning(
                    "Data Cleaned on Load", "\n".join(warnings)))

        except utils.DataValidationError as exc:
            splash.destroy()
            root.deiconify()
            root.attributes("-alpha", 1.0)
            messagebox.showerror("Dataset Error", str(exc))
        except Exception as exc:  # pragma: no cover - top-level safety net
            splash.destroy()
            root.deiconify()
            root.attributes("-alpha", 1.0)
            messagebox.showerror("Unexpected Error",
                                  f"The application encountered a problem:\n{exc}")

    root.after(400, boot)
    root.mainloop()


if __name__ == "__main__":
    try:
        launch()
    except Exception as exc:  # final safety net if Tk itself fails to start
        print(f"Fatal error starting Student Performance Dashboard: {exc}", file=sys.stderr)
        sys.exit(1)
