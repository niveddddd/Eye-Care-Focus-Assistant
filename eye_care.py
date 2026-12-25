
import cv2
import time
import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk


# ==========================================
# CONFIGURATION
# ==========================================

BREAK_INTERVAL_SECONDS = 20 * 60  # 20 minutes
BREAK_DURATION_SECONDS = 20        # 20 seconds
CAMERA_INDEX = 0
FRAME_WIDTH = 640
FRAME_HEIGHT = 480
DETECTION_INTERVAL = 0.4

# For testing, change to:
# BREAK_INTERVAL_SECONDS = 10


# ==========================================
# APPLICATION
# ==========================================

class EyeCareAssistant:

    def __init__(self, root):
        self.root = root
        self.root.title("Eye-Care Focus Assistant")
        self.root.geometry("950x700")
        self.root.minsize(750, 600)
        self.root.configure(bg="#101827")

        # Timer variables
        self.focus_seconds = 0.0
        self.last_tick = time.monotonic()
        self.last_detection = 0
        self.face_detected = False

        # Application state
        self.running = True
        self.break_active = False
        self.break_end = 0
        self.break_window = None

        # Load face detection model
        cascade_path = (
            cv2.data.haarcascades
            + "haarcascade_frontalface_default.xml"
        )

        self.face_cascade = cv2.CascadeClassifier(cascade_path)

        if self.face_cascade.empty():
            messagebox.showerror(
                "Error",
                "Face detection model could not be loaded."
            )
            self.root.destroy()
            return

        # Open webcam
        self.cap = cv2.VideoCapture(CAMERA_INDEX)

        if not self.cap.isOpened():
            messagebox.showerror(
                "Camera Error",
                "Could not access webcam. Check camera permissions."
            )
            self.root.destroy()
            return

        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)

        self.create_dashboard()

        self.root.protocol("WM_DELETE_WINDOW", self.close_app)

        # Start monitoring
        self.update_camera()

    # ======================================
    # DASHBOARD UI
    # ======================================

    def create_dashboard(self):

        title = tk.Label(
            self.root,
            text="👁 Eye-Care Focus Assistant",
            font=("Segoe UI", 24, "bold"),
            fg="white",
            bg="#101827"
        )
        title.pack(pady=(20, 5))

        subtitle = tk.Label(
            self.root,
            text="Smart screen-time monitoring and eye-break reminders",
            font=("Segoe UI", 11),
            fg="#94a3b8",
            bg="#101827"
        )
        subtitle.pack(pady=(0, 20))

        # Camera preview
        self.camera_frame = tk.Frame(
            self.root,
            bg="#1e293b",
            highlightbackground="#334155",
            highlightthickness=1
        )
        self.camera_frame.pack(padx=25, pady=5)

        self.camera_label = tk.Label(
            self.camera_frame,
            text="Starting camera...",
            font=("Segoe UI", 14),
            fg="white",
            bg="#1e293b",
            width=70,
            height=20
        )
        self.camera_label.pack(padx=10, pady=10)

        # Status
        self.status_label = tk.Label(
            self.root,
            text="Status: Initializing...",
            font=("Segoe UI", 15, "bold"),
            fg="#38bdf8",
            bg="#101827"
        )
        self.status_label.pack(pady=15)

        # Timer
        self.timer_label = tk.Label(
            self.root,
            text="00:00",
            font=("Segoe UI", 42, "bold"),
            fg="#22c55e",
            bg="#101827"
        )
        self.timer_label.pack(pady=5)

        self.timer_description = tk.Label(
            self.root,
            text="Time accumulated while your face is detected",
            font=("Segoe UI", 10),
            fg="#94a3b8",
            bg="#101827"
        )
        self.timer_description.pack()

        # Progress
        self.progress_label = tk.Label(
            self.root,
            text="Progress: 0%",
            font=("Segoe UI", 12),
            fg="white",
            bg="#101827"
        )
        self.progress_label.pack(pady=12)

        # Footer
        footer = tk.Label(
            self.root,
            text="Press EXIT to close the assistant",
            font=("Segoe UI", 9),
            fg="#64748b",
            bg="#101827"
        )
        footer.pack(pady=5)

        exit_button = tk.Button(
            self.root,
            text="EXIT",
            command=self.close_app,
            font=("Segoe UI", 11, "bold"),
            bg="#ef4444",
            fg="white",
            activebackground="#dc2626",
            activeforeground="white",
            relief="flat",
            padx=25,
            pady=8,
            cursor="hand2"
        )
        exit_button.pack(pady=10)

    # ======================================
    # CAMERA AND FACE DETECTION
    # ======================================

    def update_camera(self):

        if not self.running:
            return

        ret, frame = self.cap.read()

        if not ret:
            self.status_label.config(
                text="Camera Error",
                fg="#ef4444"
            )
            self.root.after(500, self.update_camera)
            return

        frame = cv2.flip(frame, 1)

        current_time = time.monotonic()

        # Detect faces periodically
        if current_time - self.last_detection >= DETECTION_INTERVAL:

            gray = cv2.cvtColor(
                frame,
                cv2.COLOR_BGR2GRAY
            )

            faces = self.face_cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=5,
                minSize=(40, 40)
            )

            self.face_detected = len(faces) > 0
            self.last_detection = current_time

            # Draw rectangles
            for (x, y, w, h) in faces:

                cv2.rectangle(
                    frame,
                    (x, y),
                    (x + w, y + h),
                    (0, 255, 0),
                    2
                )

        # Accurate timer calculation
        elapsed = current_time - self.last_tick
        self.last_tick = current_time

        if self.face_detected and not self.break_active:
            self.focus_seconds += elapsed

        # Update status
        if self.break_active:
            status = "BREAK TIME"
            color = "#facc15"

        elif self.face_detected:
            status = "FOCUSING"
            color = "#22c55e"

        else:
            status = "AWAY - TIMER PAUSED"
            color = "#f97316"

        self.status_label.config(
            text=f"Status: {status}",
            fg=color
        )

        # Draw timer on camera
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

        # Display camera frame
        rgb_frame = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )

        image = Image.fromarray(rgb_frame)
        image = ImageTk.PhotoImage(image=image)

        self.camera_label.config(image=image, text="")
        self.camera_label.image = image

        # Update timer and progress
        self.timer_label.config(
            text=f"{minutes:02d}:{seconds:02d}"
        )

        progress = min(
            100,
            int(
                self.focus_seconds
                / BREAK_INTERVAL_SECONDS * 100
            )
        )

        self.progress_label.config(
            text=f"Progress: {progress}%"
        )

        # Trigger break
        if (
            self.focus_seconds >= BREAK_INTERVAL_SECONDS
            and not self.break_active
        ):
            self.start_break()

        self.root.after(30, self.update_camera)

    # ======================================
    # EYE BREAK WINDOW
    # ======================================

    def start_break(self):

        self.break_active = True
        self.focus_seconds = 0

        self.break_end = (
            time.monotonic() + BREAK_DURATION_SECONDS
        )

        self.break_window = tk.Toplevel(self.root)

        self.break_window.title("Eye Break Time")
        self.break_window.configure(bg="#111827")

        self.break_window.attributes("-fullscreen", True)
        self.break_window.attributes("-topmost", True)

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
            text="Relax and blink naturally.",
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

    def update_break_countdown(self):

        if not self.break_active:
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

    def finish_break(self):

        if not self.break_active:
            return

        self.break_active = False

        if self.break_window is not None:
            self.break_window.destroy()
            self.break_window = None

        self.focus_seconds = 0
        self.last_tick = time.monotonic()

        print("Eye break completed. Timer restarted.")

    # ======================================
    # CLOSE APPLICATION
    # ======================================

    def close_app(self):

        self.running = False

        if self.break_window is not None:
            self.break_window.destroy()
            self.break_window = None

        if self.cap is not None:
            self.cap.release()

        self.root.destroy()

        print("Eye-Care Assistant closed.")


# ==========================================
# MAIN PROGRAM
# ==========================================

if __name__ == "__main__":

    root = tk.Tk()

    app = EyeCareAssistant(root)

    root.mainloop()
