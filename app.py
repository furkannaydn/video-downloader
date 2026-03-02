from flask import Flask, request, jsonify, send_file, render_template
import os
import uuid
import shutil
import yt_dlp

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOWNLOADS_DIR = os.path.join(BASE_DIR, "downloads")
os.makedirs(DOWNLOADS_DIR, exist_ok=True)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/indir", methods=["POST"])
def indir():
    try:
        data = request.get_json(silent=True) or {}
        link = (data.get("link") or "").strip()

        if not link:
            return jsonify({"error": "Link boş olamaz."}), 400

        # Her istek için ayrı klasör (çakışma önler)
        job_id = str(uuid.uuid4())
        job_dir = os.path.join(DOWNLOADS_DIR, job_id)
        os.makedirs(job_dir, exist_ok=True)

        outtmpl = os.path.join(job_dir, "%(title)s.%(ext)s")

        ydl_opts = {
            # mp4 varsa mp4, yoksa best
            "'format': 'bestvideo[height<=1080]+bestaudio/best[height<=1080]',"
            "outtmpl": outtmpl,
            "noplaylist": True,
            'merge_output_format': 'mp4',
            "quiet": True,
            "no_warnings": True,
        }

        downloaded_path = None

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(link, download=True)

            # playlist gelirse ilkini al (noplaylist True ama yine de güvenli)
            if isinstance(info, dict) and info.get("_type") == "playlist" and info.get("entries"):
                first = info["entries"][0]
                downloaded_path = ydl.prepare_filename(first)
            else:
                downloaded_path = ydl.prepare_filename(info)

        if not downloaded_path or not os.path.exists(downloaded_path):
            # Klasörde dosya ara (bazı durumlarda prepare_filename farklı dönebilir)
            files = [os.path.join(job_dir, f) for f in os.listdir(job_dir)]
            files = [f for f in files if os.path.isfile(f)]
            if not files:
                shutil.rmtree(job_dir, ignore_errors=True)
                return jsonify({"error": "Dosya indirilemedi. Link veya site engeli olabilir."}), 500
            # en büyük dosyayı seç
            downloaded_path = max(files, key=os.path.getsize)

        filename = os.path.basename(downloaded_path)

        # Dosyayı gönder, iş bitince klasörü temizle
        response = send_file(
            downloaded_path,
            as_attachment=True,
            download_name=filename
        )

        @response.call_on_close
        def cleanup():
            shutil.rmtree(job_dir, ignore_errors=True)

        return response

    except Exception as e:
        print("Hata detayı:", str(e))
        return jsonify({"error": "İndirme sırasında hata oluştu.", "details": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True)