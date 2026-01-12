# ---------------- Flask App Config ----------------
from flask import Flask, render_template, request, redirect, session, flash, url_for
import os
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from tensorflow.keras.models import load_model
import numpy as np
import cv2
from keras.preprocessing import image
import moviepy.editor as mp
import scipy.io.wavfile as wav
from numpy.lib import stride_tricks
import matplotlib.pyplot as plt
from PIL import Image
import hashlib
import json
from datetime import datetime
from blockchain_utils import get_all_logs, append_to_chain, verify_chain, get_file_hash

app = Flask(__name__)
app.secret_key = "a2345djnuqegg783gfv"
app.config['UPLOAD_FOLDER'] = 'static/uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# ---------------- Database Connection ----------------
def get_db_connection():
    conn = sqlite3.connect('deepfake.db')
    conn.row_factory = sqlite3.Row
    return conn

# ---------------- Helper Functions ----------------
def stft(sig, frame_size, overlap_factor=0.5, window=np.hanning):
    win = window(frame_size)
    hop_size = int(frame_size - np.floor(overlap_factor * frame_size))
    samples = np.append(np.zeros(int(np.floor(frame_size / 2.0))), sig)
    cols = np.ceil((len(samples) - frame_size) / float(hop_size)) + 1
    samples = np.append(samples, np.zeros(frame_size))
    frames = stride_tricks.as_strided(
        samples,
        shape=(int(cols), frame_size),
        strides=(samples.strides[0] * hop_size, samples.strides[0])
    ).copy()
    frames *= win
    return np.fft.rfft(frames)

def log_scale_spec(spec, sr=44100, factor=1.0):
    time_bins, freq_bins = np.shape(spec)
    scale = np.linspace(0, 1, freq_bins) ** factor
    scale *= (freq_bins - 1) / max(scale)
    scale = np.unique(np.round(scale))
    new_spec = np.complex128(np.zeros([time_bins, len(scale)]))
    for i in range(len(scale)):
        if i == len(scale) - 1:
            new_spec[:, i] = np.sum(spec[:, int(scale[i]):], axis=1)
        else:
            new_spec[:, i] = np.sum(spec[:, int(scale[i]):int(scale[i+1])], axis=1)
    freqs = np.abs(np.fft.fftfreq(freq_bins * 2, 1. / sr)[:freq_bins+1])
    return new_spec, freqs

def plot_audio_spectrogram(audio_path, binsize=2**10):
    sample_rate, samples = wav.read(audio_path)
    s = stft(samples, binsize)
    new_spec, freq = log_scale_spec(s, sr=sample_rate)
    data = 20. * np.log10(np.abs(new_spec) / 10e+6)
    time_bins, freq_bins = np.shape(data)

    plt.figure(figsize=(time_bins / 100, freq_bins / 100))
    plt.imshow(np.transpose(data), origin="lower", aspect="auto", cmap="jet", interpolation="none")
    plt.axis('off')
    plt.subplots_adjust(left=0, right=1, top=1, bottom=0)

    plot_path = os.path.join(app.config['UPLOAD_FOLDER'], 'audio.png')
    plt.savefig(plot_path, dpi=100, bbox_inches='tight', pad_inches=0)
    plt.close()
    return plot_path

def extract_audio(video_path, output_path, start_time=0, end_time=3):
    video = mp.VideoFileClip(video_path)
    audio = video.audio.subclip(start_time, end_time)
    audio.write_audiofile(output_path, verbose=False, logger=None)
    video.close()

def path_to_tensor(img_path, width=224, height=224):
    img = image.load_img(img_path, target_size=(width, height))
    x = image.img_to_array(img)
    return np.expand_dims(x, axis=0)

# ---------------- Routes ----------------
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        phone = request.form["phone"]
        password = request.form["password"]
        hashed_password = generate_password_hash(password)
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO users (name, email, phone, password) VALUES (?, ?, ?, ?)",
                       (name, email, phone, hashed_password))
        conn.commit()
        conn.close()
        flash("Registration successful! Please login.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        # Admin shortcut
        if email == "admin@gmail.com" and password == "admin":
            session["user_email"] = email
            session["user_name"] = "Admin"
            session["user_id"] = 0  # Optional: ID 0 for admin
            flash("Admin login successful!", "success")
            return redirect(url_for("admin"))

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE email = ?", (email,))
        user = cursor.fetchone()
        conn.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]  
            session["user_email"] = user["email"]
            session["user_name"] = user["name"]
            flash("Login successful!", "success")
            return redirect(url_for("detection"))
        else:
            flash("Invalid email or password.", "danger")

    return render_template("login.html")


@app.route('/logout', methods=['GET', 'POST'])
def logout():
    session.clear()
    flash("Logged out successfully.", "info")
    return redirect(url_for("index"))

@app.route("/detection", methods=["GET", "POST"])
def detection():
    if "user_id" not in session:
        flash("Please log in to access the detection page.", "warning")
        return redirect(url_for("login"))

    if request.method == "POST":
        uploaded_file = request.files["video"]
        if uploaded_file.filename != "":
            video_path = os.path.join(app.config['UPLOAD_FOLDER'], uploaded_file.filename)
            uploaded_file.save(video_path)

            cap = cv2.VideoCapture(video_path)
            for i in range(20):
                ret, frame = cap.read()
            frame_filename = os.path.join(app.config['UPLOAD_FOLDER'], "frame.jpg")
            cv2.imwrite(frame_filename, frame)
            cap.release()

            model_video = load_model("trained_model_CNN.h5")
            tensor_video = path_to_tensor(frame_filename) / 255.0
            prediction_video = model_video.predict(tensor_video)
            video_classes = ['Real Video', 'Fake Video']
            predicted_video_class = video_classes[0 if np.argmax(prediction_video) < 2 else 1]

            audio_path = os.path.join(app.config['UPLOAD_FOLDER'], "audio.wav")
            extract_audio(video_path, audio_path)
            audio_img_path = plot_audio_spectrogram(audio_path)

            model_audio = load_model("trained_model_DNN.h5")
            tensor_audio = path_to_tensor(audio_img_path) / 255.0
            prediction_audio = model_audio.predict(tensor_audio)
            audio_classes = ['Real Audio', 'Fake Audio']
            predicted_audio_class = audio_classes[0 if np.argmax(prediction_audio) in [0, 3] else 1]

            final_result = f"Video: {predicted_video_class} | Audio: {predicted_audio_class}"

            append_to_chain(
                video_result=predicted_video_class,
                audio_result=predicted_audio_class,
                frame_hash=get_file_hash(frame_filename),
                audio_hash=get_file_hash(audio_path)
            )

            return render_template("detection.html", result=final_result, frame="frame.jpg")

    return render_template("detection.html")

@app.route("/verify")
def verify():
    result = verify_chain()
    return render_template("verify.html", result=result)

@app.route("/admin_logs")
def admin_logs():
    if session.get("user_email") != "admin@gmail.com":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("login"))

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM predictions ORDER BY timestamp DESC")
    logs = cursor.fetchall()
    conn.close()

    return render_template("admin_logs.html", logs=logs)


@app.route("/blockchain_logs")
def blockchain_logs():
    logs = get_all_logs()
    return render_template("logs.html", logs=logs)

@app.route("/clear_logs", methods=["POST"])
def clear_logs():
    try:
        with open("blockchain_log.json", "w") as f:
            json.dump([], f)
        flash("Blockchain logs cleared successfully.", "success")
    except Exception as e:
        flash(f"Error clearing logs: {str(e)}", "danger")
    return redirect(url_for("blockchain_logs"))

@app.route("/admin")
def admin():
    if session.get("user_email") != "admin@gmail.com":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("login"))

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name AS username, email, 'user' AS role, created_at FROM users")
    users = cursor.fetchall()
    conn.close()

    return render_template("admin.html", users=users)

@app.route("/delete_user/<int:user_id>", methods=["POST"])
def delete_user(user_id):
    if session.get("user_email") != "admin@gmail.com":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("admin"))

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM users WHERE id = ? AND email != ?", (user_id, "admin@gmail.com"))
    conn.commit()
    conn.close()

    flash("User deleted successfully.", "success")
    return redirect(url_for("admin"))

@app.route("/contact")
def contact():
    return render_template("contact.html")

@app.route("/about")
def about():
    return render_template("about.html")

# ---------------- Run ----------------
if __name__ == "__main__":
    app.run(debug=True)
