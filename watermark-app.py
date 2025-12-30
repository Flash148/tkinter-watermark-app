import os
import tkinter as tk
from tkinter import filedialog, messagebox, colorchooser
from PIL import Image, ImageTk, ImageDraw, ImageFont

# ----------------------------
# Helpers
# ----------------------------

def clamp(n, lo, hi):
    return max(lo, min(hi, n))

def load_font(size: int) -> ImageFont.FreeTypeFont:
    """
    Attempts to load a TrueType font. Falls back to default bitmap font if not found.
    You can swap this to a known local .ttf if you want consistent styling.
    """
    # Try common fonts; if not found, fallback.
    candidates = [
        "arial.ttf",            # Windows often
        "DejaVuSans.ttf",       # Many Linux installs
        "/System/Library/Fonts/Supplemental/Arial.ttf"  # macOS sometimes
    ]
    for f in candidates:
        try:
            return ImageFont.truetype(f, size=size)
        except OSError:
            pass
    return ImageFont.load_default()

def position_xy(img_w, img_h, mark_w, mark_h, position: str, margin: int):
    if position == "Top-Left":
        return margin, margin
    if position == "Top-Right":
        return img_w - mark_w - margin, margin
    if position == "Bottom-Left":
        return margin, img_h - mark_h - margin
    if position == "Bottom-Right":
        return img_w - mark_w - margin, img_h - mark_h - margin
    # Center
    return (img_w - mark_w) // 2, (img_h - mark_h) // 2

def apply_text_watermark(base_rgba: Image.Image, text: str, color_hex: str,
                         opacity: int, font_size: int, position: str, margin: int):
    overlay = Image.new("RGBA", base_rgba.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = load_font(font_size)

    # Measure text
    bbox = draw.textbbox((0, 0), text, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]

    x, y = position_xy(base_rgba.width, base_rgba.height, text_w, text_h, position, margin)

    # Convert color + opacity into RGBA
    r = int(color_hex[1:3], 16)
    g = int(color_hex[3:5], 16)
    b = int(color_hex[5:7], 16)
    a = clamp(opacity, 0, 255)

    draw.text((x, y), text, font=font, fill=(r, g, b, a))
    return Image.alpha_composite(base_rgba, overlay)

def apply_logo_watermark(base_rgba: Image.Image, logo_rgba: Image.Image,
                         opacity: int, scale_pct: int, position: str, margin: int):
    # Scale logo relative to base image width (simple, predictable)
    scale_pct = clamp(scale_pct, 1, 100)
    target_w = int(base_rgba.width * (scale_pct / 100.0))
    if target_w < 1:
        target_w = 1
    ratio = target_w / logo_rgba.width
    target_h = max(1, int(logo_rgba.height * ratio))
    logo = logo_rgba.resize((target_w, target_h), Image.LANCZOS)

    # Apply opacity by adjusting alpha channel
    opacity = clamp(opacity, 0, 255)
    if logo.mode != "RGBA":
        logo = logo.convert("RGBA")

    alpha = logo.split()[3]
    alpha = alpha.point(lambda p: int(p * (opacity / 255.0)))
    logo.putalpha(alpha)

    x, y = position_xy(base_rgba.width, base_rgba.height, logo.width, logo.height, position, margin)

    overlay = Image.new("RGBA", base_rgba.size, (0, 0, 0, 0))
    overlay.paste(logo, (x, y), logo)
    return Image.alpha_composite(base_rgba, overlay)

def safe_save(image: Image.Image, out_path: str):
    # If saving as JPEG, must be RGB (no alpha)
    ext = os.path.splitext(out_path)[1].lower()
    if ext in [".jpg", ".jpeg"]:
        image.convert("RGB").save(out_path, quality=95)
    else:
        image.save(out_path)

# ----------------------------
# Tkinter App
# ----------------------------

class WatermarkApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Watermark App (Tkinter + Pillow)")
        self.geometry("1050x650")

        self.original_image = None    # PIL Image
        self.preview_image = None     # PIL Image (watermarked)
        self.logo_image = None        # PIL Image (RGBA)
        self.tk_preview = None        # ImageTk

        # Vars
        self.mode_var = tk.StringVar(value="Text")  # "Text" or "Logo"
        self.text_var = tk.StringVar(value="© Your Name")
        self.font_size_var = tk.IntVar(value=36)
        self.opacity_var = tk.IntVar(value=140)
        self.scale_var = tk.IntVar(value=20)  # logo scale % of base width
        self.margin_var = tk.IntVar(value=20)
        self.position_var = tk.StringVar(value="Bottom-Right")
        self.color_var = tk.StringVar(value="#FFFFFF")

        self._build_ui()

    def _build_ui(self):
        # Left controls
        left = tk.Frame(self, padx=12, pady=12)
        left.pack(side="left", fill="y")

        # Right preview
        right = tk.Frame(self, padx=12, pady=12)
        right.pack(side="right", expand=True, fill="both")

        # Buttons
        tk.Button(left, text="Upload Image", width=20, command=self.load_base_image).pack(pady=(0, 8))
        tk.Button(left, text="Load Logo (PNG)", width=20, command=self.load_logo).pack(pady=(0, 8))
        tk.Button(left, text="Apply Watermark", width=20, command=self.apply_watermark).pack(pady=(0, 8))
        tk.Button(left, text="Save Output", width=20, command=self.save_output).pack(pady=(0, 16))

        # Mode
        tk.Label(left, text="Watermark Type").pack(anchor="w")
        modes = tk.Frame(left)
        modes.pack(anchor="w", pady=(2, 10))
        tk.Radiobutton(modes, text="Text", variable=self.mode_var, value="Text", command=self._refresh_mode_ui).pack(side="left")
        tk.Radiobutton(modes, text="Logo", variable=self.mode_var, value="Logo", command=self._refresh_mode_ui).pack(side="left")

        # Text controls
        self.text_frame = tk.LabelFrame(left, text="Text Settings", padx=10, pady=10)
        self.text_frame.pack(fill="x", pady=(0, 10))

        tk.Label(self.text_frame, text="Text").grid(row=0, column=0, sticky="w")
        tk.Entry(self.text_frame, textvariable=self.text_var, width=22).grid(row=1, column=0, sticky="we", pady=(2, 8))

        tk.Label(self.text_frame, text="Font Size").grid(row=2, column=0, sticky="w")
        tk.Scale(self.text_frame, from_=10, to=200, orient="horizontal", variable=self.font_size_var).grid(row=3, column=0, sticky="we", pady=(0, 8))

        color_row = tk.Frame(self.text_frame)
        color_row.grid(row=4, column=0, sticky="we")
        tk.Label(color_row, text="Color").pack(side="left")
        tk.Button(color_row, text="Pick", command=self.pick_color).pack(side="left", padx=6)
        tk.Label(color_row, textvariable=self.color_var).pack(side="left")

        self.text_frame.columnconfigure(0, weight=1)

        # Logo controls
        self.logo_frame = tk.LabelFrame(left, text="Logo Settings", padx=10, pady=10)
        self.logo_frame.pack(fill="x", pady=(0, 10))

        tk.Label(self.logo_frame, text="Scale (% of image width)").grid(row=0, column=0, sticky="w")
        tk.Scale(self.logo_frame, from_=5, to=60, orient="horizontal", variable=self.scale_var).grid(row=1, column=0, sticky="we", pady=(0, 8))
        self.logo_frame.columnconfigure(0, weight=1)

        # Shared controls
        shared = tk.LabelFrame(left, text="Shared Settings", padx=10, pady=10)
        shared.pack(fill="x", pady=(0, 10))

        tk.Label(shared, text="Opacity").grid(row=0, column=0, sticky="w")
        tk.Scale(shared, from_=0, to=255, orient="horizontal", variable=self.opacity_var).grid(row=1, column=0, sticky="we", pady=(0, 8))

        tk.Label(shared, text="Position").grid(row=2, column=0, sticky="w")
        tk.OptionMenu(shared, self.position_var, "Bottom-Right", "Bottom-Left", "Top-Right", "Top-Left", "Center").grid(row=3, column=0, sticky="we", pady=(2, 8))

        tk.Label(shared, text="Margin (px)").grid(row=4, column=0, sticky="w")
        tk.Scale(shared, from_=0, to=200, orient="horizontal", variable=self.margin_var).grid(row=5, column=0, sticky="we")

        shared.columnconfigure(0, weight=1)

        # Preview area
        self.preview_label = tk.Label(right, text="Upload an image to start.", anchor="center")
        self.preview_label.pack(expand=True, fill="both")

        self._refresh_mode_ui()

    def _refresh_mode_ui(self):
        mode = self.mode_var.get()
        if mode == "Text":
            # Enable text frame widgets
            for child in self.text_frame.winfo_children():
                try:
                    child.configure(state="normal")
                except tk.TclError:
                    pass  # Some widgets don't support state
            
            # Disable logo frame widgets  
            for child in self.logo_frame.winfo_children():
                try:
                    child.configure(state="disabled")
                except tk.TclError:
                    pass
        else:
            # Enable logo frame widgets
            for child in self.logo_frame.winfo_children():
                try:
                    child.configure(state="normal")
                except tk.TclError:
                    pass
                    
            # Disable text frame widgets
            for child in self.text_frame.winfo_children():
                try:
                    child.configure(state="disabled")
                except tk.TclError:
                    pass

    def pick_color(self):
        chosen = colorchooser.askcolor(title="Choose watermark color")
        if chosen and chosen[1]:
            self.color_var.set(chosen[1])

    def load_base_image(self):
        path = filedialog.askopenfilename(
            title="Select an image",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff"), ("All files", "*.*")]
        )
        if not path:
            return
        try:
            img = Image.open(path)
            self.original_image = img.copy()
            self.preview_image = img.copy()
            self._update_preview(self.preview_image)
        except Exception as e:
            messagebox.showerror("Error", f"Could not load image:\n{e}")

    def load_logo(self):
        path = filedialog.askopenfilename(
            title="Select a logo (prefer PNG with transparency)",
            filetypes=[("PNG", "*.png"), ("Images", "*.png *.jpg *.jpeg *.webp *.bmp"), ("All files", "*.*")]
        )
        if not path:
            return
        try:
            logo = Image.open(path).convert("RGBA")
            self.logo_image = logo
            messagebox.showinfo("Logo Loaded", "Logo loaded successfully.")
        except Exception as e:
            messagebox.showerror("Error", f"Could not load logo:\n{e}")

    def apply_watermark(self):
        if self.original_image is None:
            messagebox.showwarning("No Image", "Upload a base image first.")
            return

        base = self.original_image.convert("RGBA")

        mode = self.mode_var.get()
        opacity = self.opacity_var.get()
        position = self.position_var.get()
        margin = self.margin_var.get()

        try:
            if mode == "Text":
                text = self.text_var.get().strip()
                if not text:
                    messagebox.showwarning("No Text", "Enter watermark text.")
                    return
                font_size = self.font_size_var.get()
                color_hex = self.color_var.get()
                out = apply_text_watermark(base, text, color_hex, opacity, font_size, position, margin)
            else:
                if self.logo_image is None:
                    messagebox.showwarning("No Logo", "Load a logo first (PNG recommended).")
                    return
                scale = self.scale_var.get()
                out = apply_logo_watermark(base, self.logo_image, opacity, scale, position, margin)

            self.preview_image = out
            self._update_preview(self.preview_image)

        except Exception as e:
            messagebox.showerror("Error", f"Could not apply watermark:\n{e}")

    def save_output(self):
        if self.preview_image is None:
            messagebox.showwarning("Nothing to Save", "Apply a watermark first.")
            return

        path = filedialog.asksaveasfilename(
            title="Save watermarked image",
            defaultextension=".png",
            filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg *.jpeg"), ("WEBP", "*.webp"), ("All files", "*.*")]
        )
        if not path:
            return

        try:
            safe_save(self.preview_image, path)
            messagebox.showinfo("Saved", f"Saved to:\n{path}")
        except Exception as e:
            messagebox.showerror("Error", f"Could not save image:\n{e}")

    def _update_preview(self, pil_img: Image.Image):
        # Fit image into preview pane
        max_w = self.preview_label.winfo_width() or 800
        max_h = self.preview_label.winfo_height() or 600

        img = pil_img.copy()
        img.thumbnail((max_w, max_h), Image.LANCZOS)

        self.tk_preview = ImageTk.PhotoImage(img)
        self.preview_label.configure(image=self.tk_preview, text="")

if __name__ == "__main__":
    app = WatermarkApp()
    app.mainloop()
