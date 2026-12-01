# Deep-fake
# Deepfake Video Detection

A Flask application for inspecting short videos for signs of manipulated or AI-generated content. It runs separate image and audio classifiers and reports a video result and an audio result. The project also includes scripts for model training and media preprocessing, plus a desktop testing interface.

> **Intended input:** short clips up to 10 seconds. This is an experimental classifier, not proof that a video is authentic or manipulated. See [Limitations](#limitations) for what the current implementation actually analyzes.

## What it does

- Provides a browser-based interface to register, sign in, upload a video, and view a result.
- Uses the saved CNN model to classify a frame from the uploaded video.
- Extracts a short audio segment, converts it to a spectrogram, and classifies it with the saved DNN model.
- Displays the two predictions independently (for example, `Video: Fake Video | Audio: Real Audio`).
- Records prediction metadata and media hashes in a local, signed hash-linked log that can be checked in the app.
- Includes a SQLite database initializer, preprocessing scripts, training code, and a separate Tkinter test client.

## How detection works

The web app in `app.py` loads `trained_model_CNN.h5` and `trained_model_DNN.h5`. It resizes image inputs to 224 × 224 pixels and normalizes them before prediction.

For each upload, the current implementation:

1. Decodes video frames and saves one early frame (the 20th frame read) for the video model.
2. Extracts audio from the first **3 seconds** of the clip and turns it into a spectrogram for the audio model.
3. Shows the two model outputs separately and appends the results and SHA-256 hashes to `blockchain_log.json`.

The log is a local integrity chain with hashes and RSA signatures; it is not a decentralized blockchain.

## Requirements

- Python with a version supported by the installed TensorFlow release
- FFmpeg and media codecs compatible with MoviePy for reading video and audio
- The model files `trained_model_CNN.h5` and `trained_model_DNN.h5` in the project root
- An `AES_SECRET_KEY` environment variable for encrypting log fields
- RSA key files (`private.pem` and `public.pem`) for signing and verifying log entries

## Run locally

From the repository root, create and activate a virtual environment.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
python -m venv .venv
source .venv/bin/activate
```

Install the project dependencies. `python-dotenv` is used by the application but is not currently listed in `requirements.txt`, so install it explicitly:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt python-dotenv
```

Configure a private AES key in a local `.env` file:

```text
AES_SECRET_KEY=your_private_16_24_or_32_byte_key
```

Use your own valid 16-, 24-, or 32-byte key. Keep it private and do not commit it. The RSA key pair must also be present in the project root; keep the private key private. If creating a new key pair, `keygen.py` can generate one, but replacing keys will prevent verification of logs signed with an earlier key.

Initialize the local SQLite database, then start the Flask development server:

```bash
python init_sqlite_db.py
python app.py
```

Open the local address printed by Flask, create an account, sign in, and upload a short video. The included `.h5` model files are needed to make predictions; training is not required for a basic run.

## Repository guide

| Path | Purpose |
| --- | --- |
| `app.py` | Flask routes, video/audio inference, and upload handling |
| `templates/` | HTML pages for registration, login, detection, logs, and verification |
| `trained_model_CNN.h5` | Saved image/frame classifier |
| `trained_model_DNN.h5` | Saved audio-spectrogram classifier |
| `Main_training.py` | Model training code; expects prepared datasets |
| `Feature Extraction.py` | Video frame extraction utilities |
| `Audio_spectro.py` | Audio spectrogram generation utilities |
| `main_testing.py` | Separate Tkinter-based testing interface |
| `init_sqlite_db.py` | Initializes the SQLite users and predictions tables |
| `blockchain_utils.py`, `aes_utils.py` | Local log hashing, signing, and encryption helpers |
| `img/`, `audio/`, `audio_output/`, `data/` | Dataset and preprocessing directories used by the scripts |

The training and preprocessing scripts are research/demo utilities and expect datasets arranged into class-specific folders. There is no single automated command that downloads and prepares the training data.

## Limitations

- **The 10-second duration is not enforced by the current web app.** The upload page displays a 100 MB size note, but the server does not validate file size or duration.
- **The video prediction uses one early frame**, not a scan of all frames or a temporal analysis of the entire clip.
- **The audio prediction uses only the first 3 seconds.** A clip may therefore have portions that are not represented in either prediction.
- Results depend on the training data and saved model artifacts. The app does not expose calibrated confidence scores or explain why a prediction was made.
- A “real” or “fake” prediction can be wrong. Do not use this output alone for identity, moderation, legal, or other high-impact decisions.
- `python app.py` starts Flask's development server; it is not configured as a production deployment.

## License

No license is currently specified in this repository. Check with the repository owner before redistributing or reusing the code or model files.
