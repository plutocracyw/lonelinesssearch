"""Generate printable QR codes for the survey platform.

Usage:
    python -m pip install qrcode pillow
    python gen_qrcode.py
"""
import os
import qrcode

OUT_DIR = os.path.dirname(os.path.abspath(__file__))

ITEMS = [
    (
        "https://lonelinesssearch.netlify.app/web_survey/index.html",
        "qrcode-survey.png",
    ),
    (
        "https://lonelinesssearch.netlify.app/",
        "qrcode-home.png",
    ),
]

FILL = "#111827"
BACK = "white"


def make_qr(url: str, filename: str) -> None:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=12,
        border=4,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color=FILL, back_color=BACK)
    path = os.path.join(OUT_DIR, filename)
    img.save(path)
    print(f"{filename}  {url}  size={img.size}")


if __name__ == "__main__":
    for url, filename in ITEMS:
        make_qr(url, filename)
