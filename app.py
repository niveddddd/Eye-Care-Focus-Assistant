
import cv2
import os
import time
import urllib.request
import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk


# ==================================================
# CONFIGURATION
# ==================================================

BREAK_INTERVAL_SECONDS = 20 * 60
BREAK_DURATION_SECONDS = 20

CAMERA_INDEX = 0
CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480

DETECTION_INTERVAL = 0.4
CAMERA_UPDATE_INTERVAL = 30

MODEL_URL = (
    "https://raw.githubusercontent.com/opencv/opencv/"
    "4.x/data/haarcascades/"
    "haarcascade_frontalface_default.xml"
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_FOLDER = os.path.join(BASE_DIR, ".models")
MODEL_FILE = os.path.join(
    MODEL_FOLDER,
    "haarcascade_frontalface_default.xml"
)


# ==================================================
# LOAD FACE DETECTION MODEL
# ==================================================

def load_face_model():

    # First check OpenCV's built-in model folder
    try:
        built_in_path = os.path.join(
            cv2.data.haarcascades,
            "haarcascade_frontalface_default.xml"
        )

        if os.path.isfile(built_in_path):
            model = cv2.CascadeClassifier(built_in_path)

            if not model.empty():
                print("[SUCCESS] OpenCV face model loaded.")
                return model

    except (AttributeError, cv2.error):
        pass

    # Check our own model folder
    os.makedirs(MODEL_FOLDER, exist_ok=True)

    if not os.path.isfile(MODEL_FILE):
        print("[INFO] Face model missing. Downloading...")

        try:
            request = urllib.request.Request(
                MODEL_URL,
                headers={"User-Agent": "EyeCareAssistant"}
            )

            with urllib.request.urlopen(
                request,
                timeout=30
            ) as response:

                model_data = response.read()

            if not model_data.startswith(b"<?xml"):
                raise ValueError("Downloaded model is invalid.")

            with open(MODEL_FILE, "wb") as file:
                file.write(model_data)

            print("[SUCCESS] Face model downloaded.")

        except Exception as error:
            raise RuntimeError(
                "Could not download face detection model.\n"
                "Check your internet connection.\n"
                f"Details: {error}"
            )

    model = cv2.CascadeClassifier(MODEL_FILE)

    if model.empty():
        raise RuntimeError(
            "Face detection model exists but could not be loaded."
        )

    print("[SUCCESS] Face detection model ready.")

    return model


# ==================================================
# MAIN APPLICATION
# ==================================================

class EyeCareAssistant:

    def __init__(self, root):

        self.root = root

        self.root.title("Eye-Care Focus Assistant")
        self.root.geometry("950x720")
        self.root.minsize(750, 600)
        self.root.configure(bg="#101827")

        # Application state
        self.running = True
        self.break_active = False
        self.break_window = None

        # Timer
        self.focus_seconds = 0.0
        self.last_tick = time.monotonic()
        self.last_detection = 0

        # Face detection
        self.face_detected = False
        self.faces = []

        # Camera
        self.cap = None

        # Load model
        try:
            self.face_cascade = load_face_model()

        except Exception as error:
            messagebox.showerror(
                "Face Detection Error",
                str(error)
            )
            self.root.destroy()
            self.running = False
            return

        # Start webcam
        self.cap = cv2.VideoCapture(CAMERA_INDEX)

        if not self.cap.isOpened():

            messagebox.showerror(
                "Camera Error",
                "Cannot access webcam.\n\n"
                "Check camera permissions or camera connection."
            )

            self.root.destroy()
            self.running = False
            return

        self.cap.set(
            cv2.CAP_PROP_FRAME_WIDTH,
            CAMERA_WIDTH
        )

        self.cap.set(
            cv2.CAP_PROP_FRAME_HEIGHT,
            CAMERA_HEIGHT
        )

        # Build interface
        self.create_dashboard()

        self.root.protocol(
            "WM_DELETE_WINDOW",
            self.close_app
        )

        print("-----------------------------------")
        print(" EYE-CARE ASSISTANT STARTED")
        print("-----------------------------------")
        print("Camera monitoring active.")
        print("Press EXIT to close the application.")

        # Start camera monitoring
        self.update_camera()

    # ==================================================
    # DASHBOARD
    # ==================================================

    def create_dashboard(self):

        header = tk.Label(
            self.root,
            text="👁 EYE-CARE FOCUS ASSISTANT",
            font=("Segoe UI", 23, "bold"),
            fg="white",
            bg="#101827"
        )

        header.pack(pady=(20, 5))

        subtitle = tk.Label(
            self.root,
            text="Smart Focus Monitoring & Eye Break Reminder",
            font=("Segoe UI", 11),
            fg="#94a3b8",
            bg="#101827"
        )

        subtitle.pack(pady=(0, 18))

        # Camera container
        self.camera_frame = tk.Frame(
            self.root,
            bg="#1e293b",
            highlightbackground="#334155",
            highlightthickness=1
        )

        self.camera_frame.pack(
            padx=20,
            pady=5
        )

        self.camera_label = tk.Label(
            self.camera_frame,
            text="Starting webcam...",
            font=("Segoe UI", 15),
            fg="white",
            bg="#1e293b",
            width=75,
            height=22
        )

        self.camera_label.pack(padx=10, pady=10)

        # Status
        self.status_label = tk.Label(
            self.root,
            text="INITIALIZING...",
            font=("Segoe UI", 16, "bold"),
            fg="#38bdf8",
            bg="#101827"
        )

        self.status_label.pack(pady=(15, 5))

        # Timer
        self.timer_label = tk.Label(
            self.root,
            text="00:00",
            font=("Segoe UI", 44, "bold"),
            fg="#22c55e",
            bg="#101827"
        )

        self.timer_label.pack(pady=5)

        tk.Label(
            self.root,
            text="ACCUMULATED FOCUS TIME",
            font=("Segoe UI", 10, "bold"),
            fg="#94a3b8",
            bg="#101827"
        ).pack()

        # Progress
        self.progress_label = tk.Label(
            self.root,
            text="Progress: 0%",
            font=("Segoe UI", 12),
            fg="white",
            bg="#101827"
        )

        self.progress_label.pack(pady=15)

        # Exit button
        tk.Button(
            self.root,
            text="EXIT APPLICATION",
            command=self.close_app,
            font=("Segoe UI", 11, "bold"),
            bg="#ef4444",
            fg="white",
            activebackground="#dc2626",
            activeforeground="white",
            relief="flat",
            cursor="hand2",
            padx=25,
            pady=9
        ).pack(pady=10)

    # ==================================================
    # CAMERA MONITORING
    # ==================================================

    def update_camera(self):

        if not self.running:
            return

        if self.break_active:
            self.root.after(
                CAMERA_UPDATE_INTERVAL,
                self.update_camera
            )
            return

        ret, frame = self.cap.read()

        if not ret:

            self.status_label.config(
                text="CAMERA ERROR",
                fg="#ef4444"
            )

            self.root.after(500, self.update_camera)
            return

        frame = cv2.flip(frame, 1)

        current_time = time.monotonic()

        # Face detection
        if (
            current_time - self.last_detection
            >= DETECTION_INTERVAL
        ):

            gray = cv2.cvtColor(
                frame,
                cv2.COLOR_BGR2GRAY
            )

            self.faces = self.face_cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=5,
                minSize=(40, 40)
            )

            self.face_detected = len(self.faces) > 0

            self.last_detection = current_time

        # Accurate focus timing
        elapsed = current_time - self.last_tick
        self.last_tick = current_time

        if self.face_detected:
            self.focus_seconds += elapsed

        # Status
        if self.face_detected:

            status = "FOCUSING"
            status_color = "#22c55e"

        else:

            status = "AWAY - TIMER PAUSED"
            status_color = "#f97316"

        self.status_label.config(
            text=f"STATUS: {status}",
            fg=status_color
        )

        # Draw face rectangles
        for (x, y, w, h) in self.faces:

            cv2.rectangle(
                frame,
                (x, y),
                (x + w, y + h),
                (0, 255, 0),
                2
            )

        # Camera timer
        minutes = int(self.focus_seconds // 60)
        seconds = int(self.focus_seconds % 60)

        cv2.putText(
            frame,
            f"Focus: {minutes:02d}:{seconds:02d}",
            (15, 35),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (0, 255, 0),
            2
        )

        cv2.putText(
            frame,
            status,
            (15, 70),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 255, 255),
            2
        )

        # Convert camera frame for Tkinter
        rgb_frame = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        image = Image.fromarray(rgb_frame)

        image = ImageTk.PhotoImage(
            image=image
        )

        self.camera_label.config(
            image=image,
            text=""
        )

        self.camera_label.image = image

        # Update dashboard timer
        self.timer_label.config(
            text=f"{minutes:02d}:{seconds:02d}"
        )

        progress = min(
            100,
            int(
                self.focus_seconds
                / BREAK_INTERVAL_SECONDS
                * 100
            )
        )

        self.progress_label.config(
            text=f"Progress: {progress}%"
        )

        # Trigger eye break
        if self.focus_seconds >= BREAK_INTERVAL_SECONDS:

            self.start_break()
            return

        # Continue monitoring
        self.root.after(
            CAMERA_UPDATE_INTERVAL,
            self.update_camera
        )

    # ==================================================
    # BREAK REMINDER
    # ==================================================

    def start_break(self):

        if self.break_active:
            return

        print("[INFO] Eye break started.")

        self.break_active = True
        self.focus_seconds = 0

        self.break_end = (
            time.monotonic() + BREAK_DURATION_SECONDS
        )

        # Create break window
        self.break_window = tk.Toplevel(self.root)

        self.break_window.title("Eye Break Time")

        self.break_window.configure(
            bg="#111827"
        )

        self.break_window.attributes(
            "-fullscreen",
            True
        )

        self.break_window.attributes(
            "-topmost",
            True
        )

        self.break_window.protocol(
            "WM_DELETE_WINDOW",
            self.finish_break
        )

        tk.Label(
            self.break_window,
            text="👀",
            font=("Segoe UI", 75),
            fg="#22c55e",
            bg="#111827"
        ).pack(pady=(100, 15))

        tk.Label(
            self.break_window,
            text="TIME TO REST YOUR EYES!",
            font=("Segoe UI", 30, "bold"),
            fg="#22c55e",
            bg="#111827"
        ).pack(pady=15)

        tk.Label(
            self.break_window,
            text="Look at something approximately 20 feet away.",
            font=("Segoe UI", 18),
            fg="white",
            bg="#111827"
        ).pack(pady=10)

        tk.Label(
            self.break_window,
            text="Relax, blink naturally and rest.",
            font=("Segoe UI", 15),
            fg="#94a3b8",
            bg="#111827"
        ).pack(pady=5)

        self.countdown_label = tk.Label(
            self.break_window,
            text="20",
            font=("Segoe UI", 65, "bold"),
            fg="#facc15",
            bg="#111827"
        )

        self.countdown_label.pack(pady=25)

        self.update_break_countdown()

    # ==================================================
    # BREAK COUNTDOWN
    # ==================================================

    def update_break_countdown(self):

        if not self.running or not self.break_active:
            return

        remaining = max(
            0,
            int(self.break_end - time.monotonic() + 0.999)
        )

        self.countdown_label.config(
            text=str(remaining)
        )

        if remaining <= 0:

            self.finish_break()

        else:

            self.break_window.after(
                100,
                self.update_break_countdown
            )

    # ==================================================
    # FINISH BREAK
    # ==================================================

    def finish_break(self):

        if not self.break_active:
            return

        print("[SUCCESS] Eye break completed.")

        self.break_active = False

        if self.break_window is not None:

            self.break_window.destroy()
            self.break_window = None

        self.focus_seconds = 0
        self.last_tick = time.monotonic()

        self.last_detection = 0
        self.face_detected = False
        self.faces = []

        self.status_label.config(
            text="BREAK COMPLETED - RESTARTING",
            fg="#22c55e"
        )

        # Restart camera updates
        self.update_camera()

    # ==================================================
    # CLOSE APPLICATION
    # ==================================================

    def close_app(self):

        if not self.running:
            return

        print("[INFO] Closing Eye-Care Assistant...")

        self.running = False
        self.break_active = False

        # Close break window
        if self.break_window is not None:

            self.break_window.destroy()
            self.break_window = None

        # Release camera
        if self.cap is not None:

            self.cap.release()
            self.cap = None

        # Close OpenCV windows
        cv2.destroyAllWindows()

        self.root.destroy()

        print("[SUCCESS] Application closed.")


# ==================================================
# PROGRAM ENTRY POINT
# ==================================================

if __name__ == "__main__":

    root = tk.Tk()

    application = EyeCareAssistant(root)

    if application.running:
        root.mainloop()
