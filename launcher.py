import customtkinter as ctk
from tkinter import messagebox
import subprocess
import sys
import os

# Configure the modern visual theme
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

# Get the absolute path to the directory where this launcher is located
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def launch_game(script_name):
    script_path = os.path.join(BASE_DIR, script_name)
    
    if not os.path.exists(script_path):
        messagebox.showerror(
            "File Not Found", 
            f"Could not find the game file:\n'{script_name}'\n\nEnsure it is saved in the exact same directory as this launcher."
        )
        return

    try:
        print(f"Launching {script_name}...")
        subprocess.Popen([sys.executable, script_path], cwd=BASE_DIR)
    except Exception as e:
        messagebox.showerror("Launch Error", f"Failed to launch the game.\nError: {e}")

def exit_launcher():
    app.destroy()

# ==========================================
# GUI SETUP
# ==========================================
app = ctk.CTk()
app.title("Funf Master Protocol")
app.geometry("450x420")
app.resizable(False, False) 

# Center the window on screen
window_width = 450
window_height = 420
screen_width = app.winfo_screenwidth()
screen_height = app.winfo_screenheight()
x_cordinate = int((screen_width/2) - (window_width/2))
y_cordinate = int((screen_height/2) - (window_height/2))
app.geometry(f"{window_width}x{window_height}+{x_cordinate}+{y_cordinate}")

# ==========================================
# TYPOGRAPHY & WIDGETS
# ==========================================
title_font = ctk.CTkFont(family="Helvetica", size=26, weight="bold")
subtitle_font = ctk.CTkFont(family="Helvetica", size=14)
button_font = ctk.CTkFont(family="Helvetica", size=14, weight="bold")

title_label = ctk.CTkLabel(
    app, 
    text="FUNF VIDEOGAMES", 
    font=title_font, 
    text_color="#00FFFF" 
)
title_label.pack(pady=(45, 5))

subtitle_label = ctk.CTkLabel(
    app, 
    text="Select Protocol Payload", 
    font=subtitle_font, 
    text_color="#A0A0A0"
)
subtitle_label.pack(pady=(0, 35))

# Car Race Button
btn_car = ctk.CTkButton(
    app, 
    text="▶ INITIALIZE CAR RACE", 
    font=button_font, 
    fg_color="#0055FF", 
    hover_color="#0044CC",
    corner_radius=8,
    width=280,
    height=45,
    command=lambda: launch_game("akh.py")
)
btn_car.pack(pady=10)

# Co-op Shooter Button
btn_shooter = ctk.CTkButton(
    app, 
    text="▶ INITIALIZE CO-OP SHOOTER", 
    font=button_font, 
    fg_color="#FF3300", 
    hover_color="#CC2900",
    corner_radius=8,
    width=280,
    height=45,
    command=lambda: launch_game("coopsuccess.py")
)
btn_shooter.pack(pady=10)

# Exit Button
btn_exit = ctk.CTkButton(
    app, 
    text="DISCONNECT", 
    font=ctk.CTkFont(family="Helvetica", size=12, weight="bold"), 
    fg_color="#333333", 
    hover_color="#555555",
    corner_radius=8,
    width=150,
    height=35,
    command=exit_launcher
)
btn_exit.pack(pady=(35, 0))

# Start the GUI event loop
if __name__ == "__main__":
    app.mainloop()