# Doodlify

Doodlify turns a photo into a short, 3D-looking video and draws colourful, hand-drawn doodles around the people in it.

1. You give it a photo.
2. It works out what is near and what is far, and turns the photo into a **3-second clip** where the camera gently moves through the scene.
3. It finds the people and draws **wiggly outlines, stars, spirals, ribbons, stickers and more** around them, in one of 9 styles. Most doodles stay behind the people; a couple of styles also draw on top, around the eyes.

The folder tool on your computer also works on videos: the doodles are added to every frame and the original sound is kept. The website takes photos only.

There are three ways to use it:

| Way | Who it is for |
|---|---|
| [The website](#use-the-website) | Anyone. Nothing to install. |
| [The folder tool on your computer](#use-it-on-your-computer) | Anyone with a Windows or Linux computer. Free, private, works offline. |
| [Run or deploy it yourself](#for-developers) | Developers |

---

## Use the website

1. Open the Doodlify website.
2. **Type your name and email** (asked once; the website remembers you).
3. **Choose a photo** (JPG, PNG or WEBP). Photos over 1 MB are made smaller automatically before uploading.
4. **Pick a style** (see the [list of styles](#styles)).
5. **Pick a camera move:** Push in, Orbit or Sway.
6. Press **Doodlify it!** and wait about a minute.
7. Watch your video and press **Download video**.

Your name, email and photo are kept on the server, so the site owner knows who made each video. The finished video is deleted within an hour.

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
  | **Star**, **Rings**, **Spirals**, **Sticker**, **Ribbon**, **Aura**, **Eyes** | One person | See the [list of styles](#styles) |

  (Eyes only shows up when the optional face landmarks are installed: see [Optional: face landmarks](#optional-face-landmarks-mediapipe).)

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
    styles/base.py        what all styles share: boil, draw-on, seed, intensity, sprites, film look
    styles/shapes.py      shared shapes (star, sparkle, heart, spiral, ...) and finding empty spots
    styles/<name>.py      one file per style: crayon, paint, star, rings, spirals, sticker, ribbon,
                          eyes, aura
    people.py             heads, eyes, shoulders and hands (MediaPipe if installed, else from the mask)
    assets/               SVG/PNG doodle loader; doodles/ holds spare shapes (not used by a style yet)
    helpers.py            drawing canvas, hand-drawn strokes (crayon/marker), outlines, wobble, chalk grain
    media.py              ffmpeg: read frames, write mp4
    models.py             model download and ONNX Runtime sessions
  doodlify.py             folder tool (command line)
  run.sh, run.bat         double-click launchers
  backend/app.py          FastAPI web API
  backend/creators.py     saves who made each video (name, email, photo) for the hidden /email page
  frontend/               React + TypeScript website (Vite)
  Dockerfile              backend image (AWS, Render, any Docker host)
  deploy/aws/             AWS EC2 setup script, Docker Compose and Caddy (HTTPS)
  render.yaml             Render settings (paid alternative)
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
| `--style NAME` | Doodle style: `crayon`, `paint`, `star`, `rings`, `spirals`, `sticker`, `ribbon`, `eyes`, `aura` (see [Styles](#styles)) |
| `--motion push\|orbit\|sway` | Camera move for photos |
| `--duration 3` | Length of a photo clip in seconds |
| `--crowd` | Finds small people in groups better (4x slower person finding) |
| `--seconds N` | Videos: only the first N seconds |
| `--device auto\|cpu\|gpu` | `auto` uses an NVIDIA GPU when `onnxruntime-gpu` is installed |
| `--force` | Redo files that already have a result |
| `--keep` | Keep temporary video frames |
| `--seed N` | Any whole number. The same seed gives the same doodles every time; a different one moves and reshapes them. Default: each style's own. |
| `--intensity low\|medium\|high` | How many shapes are drawn. Default: `medium` |
| `--boil-fps 12` | How many times a second the hand-drawn lines change ("boil"). Default 12 (every 2nd frame at 24 fps); `0` = still |
| `--draw-on` | The doodles draw themselves on at the start (then a photo clip no longer loops seamlessly) |
| `--film` | Black and white film photo with grain, a vignette and a rounded dark slide frame. The doodles stay in colour. Works with every style. |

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

**Optional: run the backend in Docker** (the same as on the server):

```bash
docker build -t doodlify-api .
docker run --rm -p 8000:8000 doodlify-api
```

**Use an NVIDIA GPU:** `pip uninstall onnxruntime && pip install onnxruntime-gpu` (needs CUDA 12 and cuDNN 9).

### Styles

Every style is drawn by hand-made lines with a crayon or chalk texture that boil (redraw slightly differently) every 2 frames, breathe a little and turn slightly. Everything goes **behind** the person unless it says **in front**. `paint` is made for groups; the others suit one person best.

| Style | What it draws | Example |
|---|---|---|
| `crayon` | Yellow, pink and orange outlines; stars, sparkles and dots next to the head, shoulders and hands | `python doodlify.py --input me.jpg --style crayon` |
| `paint` | A thick white wavy outline around a group, bright doodles pinned to the wall | `python doodlify.py --input team.jpg --style paint --crowd` |
| `star` | A giant flat yellow star with an off-register red outline behind the head and a shoulder; small stars, red sparkles, yellow dots | `python doodlify.py --input me.jpg --style star --motion orbit` |
| `rings` | Three wobbly yellow rings around the head that breathe and run off the frame; textured red stamped stars | `python doodlify.py --input me.jpg --style rings` |
| `spirals` | Yellow crayon spirals filling the background, a wavy aura line around head and shoulders, small stars and circles | `python doodlify.py --input me.jpg --style spirals --intensity high` |
| `sticker` | A pink scissor-cut paper shape around the person with a thin black edge; pale-yellow plus signs, crosses, asterisks, hearts, exclamation marks, smiles | `python doodlify.py --input me.jpg --style sticker --seed 3` |
| `ribbon` | One long pink crayon ribbon looping across the frame, with a heart loop, slowly waving; purple and yellow stars and sparkles, hearts | `python doodlify.py --input me.jpg --style ribbon` |
| `eyes` | **In front:** fish, leaf or flower line art around each eye in blue and orange, with bubbles. Needs [face landmarks](#optional-face-landmarks-mediapipe). The seed picks the motif. | `python doodlify.py --input me.jpg --style eyes --seed 11` |
| `aura` | A layered halo (white, pink halftone, red grid, candy stripes, white) with wavy edges, a lime line and rays; **in front** with face landmarks: pink heart sunglasses | `python doodlify.py --input me.jpg --style aura` |

The same options work for videos, for example `python doodlify.py --input clip.mp4 --style ribbon --seconds 3`.

**Speed and memory**, measured on a laptop (Ryzen 5 5600H, CPU only) with one 1280x852 photo and 72 frames, without face landmarks unless noted. A small cloud server is roughly 1.5x slower. The whole run (finding people, depth, 3D, doodles) peaks at about 470-500 MB for every style, because the two models use the most memory; the doodles themselves add at most about 100 MB (the giant star the most).

| Style | Doodles, per frame | Style | Doodles, per frame |
|---|---|---|---|
| crayon | 60 ms | sticker | 43 ms |
| paint | 49 ms | ribbon | 31 ms |
| star | 71 ms | aura | 55 ms (68 ms with landmarks, for the sunglasses) |
| rings | 40 ms | eyes | 25 ms (needs landmarks: about 50-90 ms more per photo to find them) |
| spirals | 49 ms | | |

`--film` adds about 27 ms per frame. The first frame of each style takes 0.1-0.25 s more, while its doodles are drawn for the first time.

A 3-second photo clip takes about 12-17 seconds in total on that laptop.

### Optional: face landmarks (MediaPipe)

Without them, every style still works: the head, eyes and shoulders are guessed from the person's outline. With them, doodles find the eyes, shoulders and hands exactly, and the **eyes** style and **aura**'s heart sunglasses become available.

```bash
pip install mediapipe
```

MediaPipe pulls in `opencv-contrib-python`, which clashes with the `opencv-python-headless` Doodlify uses. If OpenCV breaks after installing it, run `pip install --no-deps mediapipe` and then add only what it needs: `pip install absl-py flatbuffers matplotlib`. The two small landmark models (about 10 MB) download on first use. The server's Docker image does not include MediaPipe, so the website does not offer **Eyes**.

### Deploy

The backend goes on one **AWS EC2** server and the website on **Vercel** (free). Deploy the backend first, because the website needs its address.

First, push the project to GitHub. The server downloads the code from there, so the repository must be public, or set `REPO` to a URL the server can read.

```bash
git add .
git commit -m "Doodlify"
git push
```

#### 1. Backend on AWS EC2

**Launch a server** in the AWS console (https://console.aws.amazon.com/ec2) > **Launch instance**:

| Setting | Choose |
|---|---|
| Name | `doodlify-api` |
| Image (AMI) | **Ubuntu Server 24.04 LTS** (64-bit x86) |
| Instance type | **t3.small** (2 GB memory). `t3.micro` (1 GB) is cheaper but tight; the setup adds 2 GB of swap as a safety net. Check which types the Free Tier or your credits cover. |
| Key pair | **Create new key pair** > download the `.pem` file (you need it to log in) |
| Network settings | Tick **Allow SSH traffic**, **Allow HTTPS traffic** and **Allow HTTP traffic** from the internet |
| Storage | **20 GB** gp3 |

Press **Launch instance**.

**Give it a fixed address**, so it does not change when the server restarts: **EC2 > Elastic IPs > Allocate Elastic IP address**, then **Actions > Associate** it with `doodlify-api`. An Elastic IP is free while it is attached to a running server.

**Install Doodlify.** On the instance page, click **Connect > EC2 Instance Connect > Connect** to get a terminal in your browser. Or from your computer: `ssh -i doodlify.pem ubuntu@YOUR-ELASTIC-IP`. Then run:

```bash
curl -fsSL https://raw.githubusercontent.com/sidxhdev/doodlify/main/deploy/aws/setup.sh -o setup.sh
sudo bash setup.sh
```

The first run takes about 10-15 minutes. [deploy/aws/setup.sh](deploy/aws/setup.sh):

1. Adds swap.
2. Installs Docker.
3. Downloads the code to `/opt/doodlify`.
4. Builds the backend.
5. Starts it behind **Caddy**, which gets a free HTTPS certificate automatically.

At the end, it prints your backend address, for example:

```
https://3-110-25-7.sslip.io
```

The first time, it also prints your **admin key**: the password for the hidden `/email` page (see step 4). Save it somewhere safe.

([sslip.io](https://sslip.io) turns the server's IP into a free web name, so HTTPS works without buying a domain. To use your own domain, point it at the Elastic IP and run `sudo DOMAIN=api.example.com bash setup.sh`.)

Check that `https://YOUR-ADDRESS/api/health` shows `{"ok":true}`. The first time, HTTPS can take a minute to start.

**Update later:** commit and push your changes, then on the server run `sudo bash /opt/doodlify/deploy/aws/setup.sh https://YOUR-SITE.vercel.app`. Update the backend **before** the website when both changed: the website only offers the styles the backend says it has, so a new website on an old backend simply shows fewer styles.

**Useful commands** on the server:

```bash
cd /opt/doodlify/deploy/aws
sudo docker compose ps            # is it running?
sudo docker compose logs -f api   # live logs (Ctrl+C to stop watching)
sudo docker compose restart api   # restart the backend
```

Good to know:

- Videos are made one at a time (about 15-25 s per photo on a t3.small). Other visitors wait in line, and the website shows their place.
- To handle more traffic, stop the instance and change its **instance type** to a bigger one (more CPUs). Then add a line such as `WORKERS=2` to `/opt/doodlify/deploy/aws/.env` and run setup again (it keeps your extra lines).
- **Cost:** you pay while the server runs, unless the Free Tier or your credits cover it. **Stop** or **terminate** the instance when you do not need it, and release the Elastic IP after terminating, or it is charged.

#### 2. Website on Vercel

1. Go to https://vercel.com/new and import your GitHub repository.
2. Set **Root Directory** to `frontend`. Vercel detects Vite by itself.
3. Under **Environment Variables**, add `VITE_API_URL` = your backend address, for example `https://3-110-25-7.sslip.io` (no `/` at the end).
4. Press **Deploy**. You get an address such as `https://doodlify.vercel.app`.

Or from a terminal:

```bash
cd frontend
npx vercel link
npx vercel env add VITE_API_URL production     # paste your backend address
npx vercel --prod
```

`VITE_API_URL` is built into the website, so after changing it, redeploy the website.

#### 3. Connect them

Allow only your website to use the backend. On the server, run setup again with your Vercel address:

```bash
sudo bash /opt/doodlify/deploy/aws/setup.sh https://doodlify.vercel.app
```

Several addresses: separate them with commas, for example `https://a.vercel.app,https://b.com`.

Open the Vercel address and make a video to check everything works.

#### 4. See who made videos (hidden page)

Open `https://YOUR-SITE/email` (for example https://doodlify.sidxh.com/email). Nothing on the website links to it. Type your admin key to see everyone who made a video: when, name, email, style, camera move and a small picture of the photo they used (click it to open it full size). **Download CSV** saves the list for Excel or Google Sheets. The key is kept only until you close the tab, or press **Lock**.

- Forgot the key? On the server: `sudo grep ADMIN_KEY /opt/doodlify/deploy/aws/.env`
- Choose your own key: run setup with it, for example `sudo ADMIN_KEY=your-password bash /opt/doodlify/deploy/aws/setup.sh https://YOUR-SITE`. Later runs keep it. (Don't put the key in the code: the repository is public.)
- The list and the photos are saved on the server in a Docker volume (`doodlify_data`), so updates keep them. Photos are never deleted automatically, so they slowly fill the disk (about 0.2-1 MB each); check with `sudo docker system df -v`.
- Copy the list to your home folder with `cd /opt/doodlify/deploy/aws && sudo docker compose cp api:/app/data/creators.jsonl ~/`.

#### Other option: Render (paid)

[render.yaml](render.yaml) deploys the same backend on Render: **New > Blueprint** > pick the repository > set `ALLOWED_ORIGINS` > **Apply**. Render's Free and Starter plans (512 MB) are too small: in testing, the server ran out of memory at 512 MB. `render.yaml` uses the Standard plan (2 GB), which needs a card.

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
| `ADMIN_KEY` | none | Password for the hidden `/email` page. Without it, the list is turned off. `setup.sh` creates one. |
| `DATA_DIR` | `data/` | Where the list of who made videos (`creators.jsonl`) and their photos (`photos/`) are saved |

Website setting: `VITE_API_URL` (see [frontend/.env.example](frontend/.env.example)). The website's own photo limit (photos only, 1 MB, bigger photos shrunk in the browser) is `MAX_UPLOAD_MB` in [frontend/src/App.tsx](frontend/src/App.tsx).

### API

| Request | What it does |
|---|---|
| `POST /api/jobs` | Form fields: `file`, `name`, `email` (both required), `style` (one of the names `GET /api/options` lists), `motion` (`push`/`orbit`/`sway`), `crowd` (`true`/`false`). Returns a job. |
| `GET /api/jobs/{id}` | `status` (`queued`, `running`, `done`, `error`), `progress` (0 to 1), `message`, and `ahead` while queued |
| `GET /api/jobs/{id}/result` | The mp4. Add `?download=1` to download it as a file. |
| `GET /api/options` | Upload limits and the `styles` this server can draw (no `eyes` without MediaPipe) |
| `GET /api/health` | `{"ok": true}` |
| `GET /api/admin/creators` | Who made videos, newest first. Needs header `X-Admin-Key`. Used by the hidden `/email` page. |
| `GET /api/admin/photos/{name}` | A saved photo from that list (its `photo` field). Same header. |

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
- **Crayon:** three outlines (yellow, pink, orange) plus 12 stars, sparkles and dots. Each item starts at the head, a shoulder or a hand and walks outward until it is clear of the person, so none land on the face; items that would land off-screen use the old way (outward from the middle) or are skipped.
- **Paint:** one white wavy outline with a grey shadow around the whole group, plus wall doodles: a sunburst, zigzags, spirals, arcs, dashes, a star, spirals with tails and a question mark. In photo mode, each wall doodle is pinned to the wall at its depth, so it moves with the 3D scene.
- **Hand-drawn lines:** strokes taper at the ends, run on a little past their corners, vary in width with "pressure", and are stamped with a crayon or marker tip texture.
- **Boiling:** every doodle is drawn in 3 slightly different versions (from the seed), once, and kept as a small picture. The versions are cycled 12 times a second (every 2 frames), like hand-drawn animation, so nothing is redrawn from scratch each frame.
- **Chalk grain:** a noise texture eats small bits out of the strokes.
- **Layers:** doodles are drawn **behind** the people; a style can also draw a layer **in front** (the eyes art, aura's sunglasses). `--film` turns the photo black and white before the doodles go on and adds the slide frame at the end.
- **People:** with MediaPipe, face and pose landmarks give the head, eyes, shoulders and hands; without it they are guessed from the person mask. In videos, landmarks are found every 3rd frame and smoothed.
- **Empty space:** styles that scatter shapes pick spots with room around them, clear of the person, the face and each other.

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
- In videos, doodles stay fixed on the screen and do not follow camera movement (styles that follow the head do follow the person).
- In crowd mode on a CPU, people are found in every other frame and the frames in between are blended, so fast movement can lag slightly.

### Ideas for later

- `--doodles my_doodles.png`: use your own transparent doodle layer.
- More face doodles (crowns, bunny ears) using face landmarks.
- Reference pictures for each style (each style file has a line for their names).
- More film looks: `--film` is only on the command line for now.
- Optional music for photo clips.
