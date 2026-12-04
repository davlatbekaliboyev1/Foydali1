import io
import os
import subprocess
import tempfile

import qrcode
from flask import Flask, request, send_file, render_template, jsonify
from PIL import Image
from pdf2docx import Converter

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024  # 20 MB limit


def fail(message, code=400):
    return jsonify({"error": message}), code


def send_bytes(data, mimetype, filename):
    return send_file(
        io.BytesIO(data),
        mimetype=mimetype,
        as_attachment=True,
        download_name=filename,
    )


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/healthz")
def healthz():
    # UptimeRobot shu manzilni tekshiradi
    return "ok", 200


@app.post("/qr")
def make_qr():
    text = request.form.get("text", "").strip()
    if not text:
        return fail("Matn yoki havolani kiriting")
    try:
        size = int(request.form.get("size", 10))
    except ValueError:
        size = 10
    size = max(1, min(size, 30))

    qr = qrcode.QRCode(box_size=size, border=4)
    qr.add_data(text)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return send_bytes(buf.getvalue(), "image/png", "qrcode.png")


@app.post("/img2pdf")
def images_to_pdf():
    files = request.files.getlist("files")
    if not files:
        return fail("Kamida bitta rasm yuklang")

    images = []
    try:
        for f in files:
            img = Image.open(f.stream).convert("RGB")
            images.append(img)
    except Exception:
        return fail("Rasm faylini o'qib bo'lmadi. JPG, PNG yoki WEBP yuklang.")

    buf = io.BytesIO()
    images[0].save(buf, format="PDF", save_all=True, append_images=images[1:])
    return send_bytes(buf.getvalue(), "application/pdf", "rasmlar.pdf")


@app.post("/pdf2word")
def pdf_to_word():
    f = request.files.get("file")
    if not f or not f.filename.lower().endswith(".pdf"):
        return fail("PDF fayl yuklang")

    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "input.pdf")
        dst = os.path.join(d, "output.docx")
        f.save(src)

        cv = Converter(src)
        try:
            cv.convert(dst)
        except Exception:
            return fail("PDF'ni aylantirib bo'lmadi. Fayl buzilgan yoki himoyalangan bo'lishi mumkin.")
        finally:
            cv.close()

        with open(dst, "rb") as fh:
            data = fh.read()

    name = os.path.splitext(f.filename)[0] + ".docx"
    return send_bytes(
        data,
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        name,
    )


@app.post("/word2pdf")
def word_to_pdf():
    f = request.files.get("file")
    if not f or not f.filename.lower().endswith((".doc", ".docx")):
        return fail("Word fayl (.doc yoki .docx) yuklang")

    ext = os.path.splitext(f.filename)[1].lower()
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "input" + ext)
        f.save(src)

        try:
            subprocess.run(
                ["soffice", "--headless", "--convert-to", "pdf", "--outdir", d, src],
                check=True,
                timeout=180,
                capture_output=True,
                env={**os.environ, "HOME": d},
            )
        except subprocess.TimeoutExpired:
            return fail("Fayl juda katta yoki murakkab. Kichikroq fayl bilan urinib ko'ring.")
        except subprocess.CalledProcessError:
            return fail("Word faylni PDF'ga aylantirib bo'lmadi.")

        out = os.path.join(d, "input.pdf")
        if not os.path.exists(out):
            return fail("Konvertatsiya muvaffaqiyatsiz tugadi.")
        with open(out, "rb") as fh:
            data = fh.read()

    name = os.path.splitext(f.filename)[0] + ".pdf"
    return send_bytes(data, "application/pdf", name)


@app.errorhandler(413)
def too_large(e):
    return fail("Fayl juda katta. Maksimal hajm: 20 MB", 413)


@app.errorhandler(500)
def server_error(e):
    return fail("Serverda xatolik yuz berdi. Qayta urinib ko'ring.", 500)


if __name__ == "__main__":
    app.run(debug=True)
