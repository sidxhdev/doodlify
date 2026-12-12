# Doodlify

Doodlify turns a photo into a short, 3D-looking video and draws colourful, hand-drawn doodles around the people in it.

1. You give it a photo.
2. It works out what is near and what is far, and turns the photo into a **3-second clip** where the camera gently moves through the scene.
3. It finds the people and draws **wiggly outlines, stars, spirals and more** around them. The doodles stay behind the people.

It works on videos too: the doodles are added to every frame and the original sound is kept.

There are three ways to use it:

| Way | Who it is for |
|---|---|
| [The website](#use-the-website) | Anyone. Nothing to install. |
| [The folder tool on your computer](#use-it-on-your-computer) | Anyone with a Windows or Linux computer. Free, private, works offline. |
| [Run or deploy it yourself](#for-developers) | Developers |

---

## Use the website

1. Open the Doodlify website.
2. **Choose a photo** (or a video).
3. **Pick a style:** Crayon or Paint.
4. **Pick a camera move:** Push in, Orbit or Sway.
5. Press **Doodlify it!** and wait about a minute.
6. Watch your video and press **Download video**.

Your photo is deleted from the server within an hour.

---

## Use it on your computer

### The two folders

| Folder | What it is for |
|---|---|
| `input` | **Put your photos and videos here.** Doodlify never changes or deletes them. |
| `output` | **Your finished videos appear here.** Each one has the original name with `_doodled` added. |

Example: put `birthday.jpg` in `input` and you get `birthday_doodled.mp4` in `output`.

### Step 1: Install two free programs (one time only)

1. **Python** (version 3.10 or newer): download it from https://www.python.org/downloads/
   - On Windows, tick the box **"Add Python to PATH"** during the install.
2. **ffmpeg** (reads and writes videos):
   - Windows: open PowerShell and type `winget install ffmpeg`
   - Linux: open a terminal and type `sudo apt install ffmpeg python3-venv`

### Step 2: Add your photos

Copy one or more photos (or videos) into the `input` folder.

- Photos: `.jpg`, `.png`, `.webp`. iPhone `.heic` photos: save them as JPG first.
- Videos: `.mp4`, `.mov`, `.mkv`, `.webm`, `.avi`.

### Step 3: Run Doodlify

- **Windows:** double-click `run.bat`
- **Linux:** double-click `run.sh`, or open a terminal in the folder and type `./run.sh`

The **first time**, it sets itself up and downloads about 275 MB. This takes a few minutes, only once.

It then asks you two questions (type a number and press Enter):

- **Which style?**

  | Style | Best for | Looks like |
  |---|---|---|
  | **Crayon** | One person | Yellow, pink and orange outlines with stars and sparkles |
  | **Paint** | A group | A thick white wavy outline with bright painted doodles on the wall |

- **How should the camera move?**

  | Move | What it does |
  |---|---|
  | **Push in** | Slowly moves closer |
  | **Orbit** | Circles around. Loops nicely. |
  | **Sway** | Drifts left and right. Loops nicely. |

When it says **Done!**, open the `output` folder.

### How long does it take?

- A photo: about 15 seconds.
- A 1-minute video: a few minutes with an NVIDIA graphics card; 20 minutes or more without one.

### Something went wrong?

| Message or problem | What to do |
|---|---|
| "Python is not installed" | Install Python (Step 1). On Windows, tick "Add Python to PATH". |
| "ffmpeg is not installed" | Install ffmpeg (Step 1). |
| "No photos or videos found" | Put at least one photo or video in the `input` folder. |
| "Could not open the photo" | Use a JPG or PNG. Save iPhone HEIC photos as JPG first. |
| A file is skipped as "already done" | Its video is already in `output`. Delete it there to make it again. |
| The doodles go around an object, not a person | This happens when there is no person in the photo: Doodlify uses the closest object instead. |

---

## For developers

### What is in this project

```
doodlify/
  engine/                 the doodle engine (Python)
    pipeline.py           photo and video pipelines, Settings
    spatial.py            photo -> 3D layered scene and camera moves
    segment.py            finds people (U^2-Net human segmentation)
    depth.py              near/far map (Depth Anything V2 Small)
    styles/crayon.py      crayon style
    styles/paint.py       paint style
    helpers.py            drawing canvas, outlines, wobble, shapes, chalk grain
    media.py              ffmpeg: read frames, write mp4
    models.py             model download and ONNX Runtime sessions
  doodlify.py             folder tool (command line)
  run.sh, run.bat         double-click launchers
  backend/app.py          FastAPI web API
  frontend/               React + TypeScript website (Vite)
  Dockerfile              backend image for Render
  render.yaml             Render settings
  frontend/vercel.json    Vercel settings
  input/, output/         your files
  models/                 downloaded models (created on first run)
```

### Run it locally

You need Python 3.10+, ffmpeg and Node.js 20+.

**1. Install the Python packages** (from the project folder):

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
```

**2. Folder tool:**

```bash
python doodlify.py                                  # asks for style and camera move
python doodlify.py --style paint --motion orbit     # no questions
python doodlify.py --input me.jpg --style crayon    # one file
python doodlify.py --help                           # all options
```

| Option | Meaning |
|---|---|
| `--input PATH` | Folder or single file. Default: `input` |
| `--output PATH` | Folder for results. Default: `output` |
| `--style crayon\|paint` | Doodle style |
| `--motion push\|orbit\|sway` | Camera move for photos |
| `--duration 3` | Length of a photo clip in seconds |
| `--crowd` | Finds small people in groups better (4x slower person finding) |
| `--seconds N` | Videos: only the first N seconds |
| `--device auto\|cpu\|gpu` | `auto` uses an NVIDIA GPU when `onnxruntime-gpu` is installed |
| `--force` | Redo files that already have a result |
| `--keep` | Keep temporary video frames |

**3. Backend (API)**, in one terminal:

```bash
source .venv/bin/activate
uvicorn backend.app:app --reload --port 8000
```

Check it: http://localhost:8000/api/health should show `{"ok":true}`. API docs: http://localhost:8000/docs

**4. Website**, in a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. In development, the website forwards `/api` calls to `localhost:8000`, so no settings are needed.

**Optional: run the backend in Docker** (the same as on Render):

```bash
docker build -t doodlify-api .
docker run --rm -p 8000:8000 doodlify-api
```

**Use an NVIDIA GPU:** `pip uninstall onnxruntime && pip install onnxruntime-gpu` (needs CUDA 12 and cuDNN 9).

### Deploy

The backend goes on **Render** and the website on **Vercel**. Deploy the backend first, because the website needs its address.

First, push the project to GitHub (or GitLab):

```bash
git add .
git commit -m "Doodlify"
git remote add origin https://github.com/YOUR-NAME/doodlify.git
git push -u origin main
```

#### 1. Backend on Render

1. Go to https://dashboard.render.com and choose **New > Blueprint**.
2. Pick your repository. Render reads [render.yaml](render.yaml) and creates a web service called `doodlify-api` from the [Dockerfile](Dockerfile).
3. When it asks for `ALLOWED_ORIGINS`, type `*` for now. You will change it in step 3 below.
4. Press **Apply**. The first build takes about 10 minutes; it downloads the models into the image.
5. Copy the service address, for example `https://doodlify-api.onrender.com`, and check that `https://doodlify-api.onrender.com/api/health` shows `{"ok":true}`.

> **Memory:** making a video needs about 500 MB of memory. In testing, the server was stopped for running out of memory with a 512 MB limit, so Render's **Free and Starter plans (512 MB) are too small**. `render.yaml` uses the **Standard** plan (2 GB). Keep `WORKERS=1` unless you pick a bigger plan.

Without the Blueprint: choose **New > Web Service**, pick the repository, set **Language** to **Docker**, set **Health Check Path** to `/api/health`, and add the environment variables from the table below.

#### 2. Website on Vercel

1. Go to https://vercel.com/new and import the same repository.
2. Set **Root Directory** to `frontend`. Vercel detects Vite by itself.
3. Under **Environment Variables**, add `VITE_API_URL` = your Render address, for example `https://doodlify-api.onrender.com` (no `/` at the end).
4. Press **Deploy**. You get an address such as `https://doodlify.vercel.app`.

Or from a terminal:

```bash
cd frontend
npx vercel link
npx vercel env add VITE_API_URL production     # paste your Render address
npx vercel --prod
```

`VITE_API_URL` is built into the website, so after changing it, redeploy the website.

#### 3. Connect them

In Render, open `doodlify-api` > **Environment** and set `ALLOWED_ORIGINS` to your Vercel address, for example `https://doodlify.vercel.app`. Separate several addresses with commas. Save; Render restarts the service.

Open the Vercel address and make a video to check everything works.

### Backend settings (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `ALLOWED_ORIGINS` | `*` | Website addresses allowed to call the API, comma-separated |
| `MAX_UPLOAD_MB` | `50` | Largest upload |
| `MAX_VIDEO_SECONDS` | `10` | Longer videos are cut to this length |
| `WORKERS` | `1` | Jobs at the same time. Each needs about 500 MB of memory. |
| `JOB_TTL_SECONDS` | `3600` | Uploads and results are deleted after this |
| `DEVICE` | `auto` | `auto`, `cpu` or `gpu` |
| `JOBS_DIR` | system temp folder | Where uploads and results are stored |
| `DOODLIFY_MODELS` | `models/` | Where the model files are stored |

Website setting: `VITE_API_URL` (see [frontend/.env.example](frontend/.env.example)).

### API

| Request | What it does |
|---|---|
| `POST /api/jobs` | Form fields: `file`, `style` (`crayon`/`paint`), `motion` (`push`/`orbit`/`sway`), `crowd` (`true`/`false`). Returns a job. |
| `GET /api/jobs/{id}` | `status` (`queued`, `running`, `done`, `error`), `progress` (0 to 1), `message`, and `ahead` while queued |
| `GET /api/jobs/{id}/result` | The mp4. Add `?download=1` to download it as a file. |
| `GET /api/options` | Upload limits |
| `GET /api/health` | `{"ok": true}` |

Jobs run one at a time and are kept in memory, so they are lost when the server restarts.

### How it works

**Photo to 3D clip** ([engine/spatial.py](engine/spatial.py)):

1. The photo is scaled so its longest side is at most 1280 px.
2. **People:** U^2-Net human segmentation gives a soft mask. Paint style also runs the model on 3 overlapping tiles and keeps the per-pixel maximum, so small people in groups are found. If nobody is found, the closest object from the depth map is used instead.
3. **Depth:** Depth Anything V2 Small gives a near/far value for every pixel.
4. **Layers:** the person becomes one rigid layer, so faces never warp. They are cut out of the background, and the hole is filled by inpainting. The background depth behind the person is guessed from its surroundings.
5. **Camera:** for each frame, every background pixel moves and scales according to its depth, and the person layer moves as one piece at their own depth. Near things move more than far things, which gives the 3D look. The picture is zoomed in slightly so no empty edges show.
6. The result is 72 frames (3 s at 24 fps).

**Doodles** ([engine/styles/](engine/styles/)):

- **Outlines** come from a distance map around the mask. The shape is blurred to round it, then smoothed, resampled and wobbled.
- **Crayon:** three outlines (yellow, pink, orange) plus 12 stars, sparkles and dots. Each item sits just outside the outlines in its own direction, and items that would land off-screen are skipped.
- **Paint:** one white wavy outline with a grey shadow around the whole group, plus wall doodles: a sunburst, zigzags, spirals, arcs, dashes, a star, spirals with tails and a question mark. In photo mode, each wall doodle is pinned to the wall at its depth, so it moves with the 3D scene.
- **Boiling:** shapes are redrawn with small random changes every 2 frames, like hand-drawn animation.
- **Chalk grain:** a noise texture eats small bits out of the strokes.
- Doodles are always drawn **behind** the people.

**Video:** frames are extracted with ffmpeg at 24 fps (width at most 1280, or 1080 for portrait). People are found in each frame, and the masks are smoothed over time (`0.55 × current + 0.45 × previous`). Doodles are drawn, and ffmpeg encodes H.264 with the original audio.

**Models** (downloaded on first use into `models/`, about 275 MB):

| Model | Size | Use |
|---|---|---|
| `u2net_human_seg.onnx` | 176 MB | Finding people |
| `depth_anything_v2_small.onnx` | 99 MB | Depth |

Both run with ONNX Runtime in low-memory mode, one after the other.

### Known limits

- Hair and thin edges can show a light halo when the camera moves.
- The filled-in area behind a person is a blurry guess; that is why the camera moves stay small.
- In videos, doodles stay fixed on the screen and do not follow camera movement.
- In crowd mode on a CPU, people are found in every other frame and the frames in between are blended, so fast movement can lag slightly.

### Ideas for later

- `--doodles my_doodles.png`: use your own transparent doodle layer.
- Face doodles (crowns, bunny ears) using face landmarks.
- A halftone sticker style.
- Optional music for photo clips.
