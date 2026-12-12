import { useEffect, useRef, useState, type DragEvent, type ReactElement } from "react";
import { absolute, createJob, getJob, getOptions, type Job, type Motion, type Style } from "./api";
import { forgetCreator, loadCreator, type Creator } from "./creator";
import {
  AuraIcon,
  CrayonIcon,
  Decorations,
  EyesIcon,
  PaintIcon,
  RibbonIcon,
  RingsIcon,
  SpiralsIcon,
  Squiggle,
  StarIcon,
  StickerIcon,
} from "./Doodles";
import Gate from "./Gate";
import { shrinkPhoto } from "./shrink";
import { visitorCount } from "./visitors";

const STYLES: { id: Style; name: string; blurb: string; Icon: () => ReactElement }[] = [
  { id: "crayon", name: "Crayon", blurb: "Rainbow outlines and stars. Best for one person.", Icon: CrayonIcon },
  { id: "paint", name: "Paint", blurb: "Wavy white outline and wall doodles. Best for groups.", Icon: PaintIcon },
  { id: "star", name: "Star", blurb: "A giant yellow star behind you, plus little stars and sparkles.", Icon: StarIcon },
  { id: "rings", name: "Rings", blurb: "Wobbly yellow rings around your head and red stamped stars.", Icon: RingsIcon },
  { id: "spirals", name: "Spirals", blurb: "Crayon spirals all over and a wavy aura line.", Icon: SpiralsIcon },
  { id: "sticker", name: "Sticker", blurb: "A pink paper cutout around you and little doodles.", Icon: StickerIcon },
  { id: "ribbon", name: "Ribbon", blurb: "A looping pink ribbon with a heart, stars and sparkles.", Icon: RibbonIcon },
  { id: "eyes", name: "Eyes", blurb: "Fish, leaf or flower line art around your eyes.", Icon: EyesIcon },
  { id: "aura", name: "Aura", blurb: "A striped pink halo, lime rays and heart sunglasses.", Icon: AuraIcon },
];

// What an older server (before the new styles) can draw, until it says otherwise.
const BASIC_STYLES = ["crayon", "paint"];

const MOTIONS: { id: Motion; name: string; blurb: string }[] = [
  { id: "push", name: "Push in", blurb: "Slowly moves closer" },
  { id: "orbit", name: "Orbit", blurb: "Circles around and loops" },
  { id: "sway", name: "Sway", blurb: "Drifts left and right" },
];

// The website only takes photos up to this size; bigger ones are shrunk in the browser first.
// (Set here, not on the server, so changing it only needs a website deploy.)
const MAX_UPLOAD_MB = 1;

const STEP_TEXT: Record<string, string> = {
  "Finding people": "Finding the people",
  "Measuring depth": "Working out what is near and far",
  "Building the 3D scene": "Building the 3D scene",
  "Drawing doodles": "Drawing the doodles",
};

export default function App() {
  const [me, setMe] = useState<Creator | null>(loadCreator);
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [style, setStyle] = useState<Style>("crayon");
  const [motion, setMotion] = useState<Motion>("push");
  const [available, setAvailable] = useState<string[]>(BASIC_STYLES);
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [visitors, setVisitors] = useState<number | null>(null);
  const [uploading, setUploading] = useState(false);
  const [preparing, setPreparing] = useState(false);
  const [shrunk, setShrunk] = useState(false);
  const [dragging, setDragging] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);

  // Which styles the server can draw (asking also wakes up a sleeping server early).
  useEffect(() => {
    getOptions()
      .then((o) => {
        if (o.styles?.length) setAvailable(o.styles);
      })
      .catch(() => undefined);
  }, []);

  const styles = STYLES.filter((s) => available.includes(s.id));

  useEffect(() => {
    visitorCount().then(setVisitors);
  }, []);

  useEffect(() => {
    if (!file) return setPreview(null);
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  // Check on the job every second until it is finished.
  useEffect(() => {
    if (!job || job.status === "done" || job.status === "error") return;
    const timer = setTimeout(async () => {
      try {
        setJob(await getJob(job.id));
      } catch (e) {
        setError((e as Error).message);
        setJob(null);
      }
    }, 1000);
    return () => clearTimeout(timer);
  }, [job]);


  // Photos only. Bigger photos are shrunk in the browser to fit the upload limit.
  async function pick(f: File | undefined) {
    if (!f) return;
    setError(null);
    if (/\.(heic|heif)$/i.test(f.name)) {
      return setError("iPhone HEIC photos aren't supported yet. Please save the photo as a JPG first.");
    }
    if (!["image/jpeg", "image/png", "image/webp"].includes(f.type)) {
      return setError("Please choose a photo (JPG, PNG or WEBP). Videos aren't supported.");
    }
    setPreparing(true);
    try {
      const small = await shrinkPhoto(f, MAX_UPLOAD_MB * 1024 * 1024);
      setShrunk(small !== f);
      setFile(small);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPreparing(false);
    }
  }

  function onDrop(e: DragEvent) {
    e.preventDefault();
    setDragging(false);
    pick(e.dataTransfer.files[0]);
  }

  async function start() {
    if (!file || !me) return;
    setUploading(true);
    setError(null);
    try {
      setJob(await createJob(file, style, motion, me));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setUploading(false);
    }
  }

  function notMe() {
    forgetCreator();
    setMe(null);
    reset();
  }

  function reset() {
    setJob(null);
    setError(null);
    setFile(null);
    setShrunk(false);
  }

  const working = job && (job.status === "queued" || job.status === "running");
  const failed = job?.status === "error";

  return (
    <div className="page">
      <Decorations />
      <header className="header">
        <h1 className="logo">
          Doodlify
          <Squiggle />
        </h1>
        <p className="tagline">Turn a photo into a 3D doodle video in about a minute.</p>
      </header>

      <main className="card">
        {me && !working && (
          <p className="whoami">
            Hi {me.name}!{" "}
            <button className="link" onClick={notMe}>
              Not you?
            </button>
          </p>
        )}

        {error && (
          <div className="alert" role="alert">
            {error}
          </div>
        )}

        {!me ? (
          <Gate onDone={setMe} />
        ) : job?.status === "done" && job.result_url ? (
          <section className="result">
            <h2>Your video is ready!</h2>
            <video src={absolute(job.result_url)} autoPlay loop muted playsInline controls />
            <div className="row">
              <a className="btn primary" href={absolute(job.download_url!)}>
                Download video
              </a>
              <button className="btn" onClick={reset}>
                Make another
              </button>
            </div>
          </section>
        ) : working ? (
          <section className="working">
            <h2>Making your video...</h2>
            <div className="bar" role="progressbar" aria-valuenow={Math.round(job.progress * 100)}>
              <div className="fill" style={{ width: `${Math.max(3, job.progress * 100)}%` }} />
            </div>
            <p className="status">
              {job.status === "queued"
                ? job.ahead
                  ? `Waiting in line: ${job.ahead} video${job.ahead > 1 ? "s" : ""} ahead of yours.`
                  : "Starting..."
                : `${STEP_TEXT[job.message] ?? job.message}... ${Math.round(job.progress * 100)}%`}
            </p>
            <p className="hint">Keep this page open. It usually takes under a minute.</p>
          </section>
        ) : (
          <>
            {failed && <div className="alert">{job.message}</div>}

            <section>
              <h2>
                <span className="num">1</span> Choose a photo
              </h2>
              <div
                className={`drop ${dragging ? "over" : ""} ${preview ? "has" : ""}`}
                onClick={() => fileInput.current?.click()}
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragging(true);
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={onDrop}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && fileInput.current?.click()}
              >
                {preparing ? (
                  <div className="drop-text">
                    <strong>Getting your photo ready...</strong>
                  </div>
                ) : preview ? (
                  <img src={preview} alt="Your photo" />
                ) : (
                  <div className="drop-text">
                    <strong>Tap to choose a photo</strong>
                    <span>or drag it here. JPG, PNG or WEBP.</span>
                  </div>
                )}
                <input
                  ref={fileInput}
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  hidden
                  onChange={(e) => {
                    pick(e.target.files?.[0]);
                    e.target.value = "";
                  }}
                />
              </div>
              {file && (
                <p className="filename">
                  {file.name} <button className="link" onClick={() => fileInput.current?.click()}>change</button>
                </p>
              )}
              {shrunk && <p className="hint">Your photo was made smaller to fit the {MAX_UPLOAD_MB} MB limit.</p>}
            </section>

            <section>
              <h2>
                <span className="num">2</span> Pick a style
              </h2>
              <div className="choices two">
                {styles.map(({ id, name, blurb, Icon }) => (
                  <button
                    key={id}
                    className={`choice ${style === id ? "on" : ""}`}
                    onClick={() => setStyle(id)}
                    aria-pressed={style === id}
                  >
                    <Icon />
                    <strong>{name}</strong>
                    <span>{blurb}</span>
                  </button>
                ))}
              </div>
            </section>

            <section>
                <h2>
                  <span className="num">3</span> How should the camera move?
                </h2>
                <div className="choices three">
                  {MOTIONS.map(({ id, name, blurb }) => (
                    <button
                      key={id}
                      className={`choice small ${motion === id ? "on" : ""}`}
                      onClick={() => setMotion(id)}
                      aria-pressed={motion === id}
                    >
                      <strong>{name}</strong>
                      <span>{blurb}</span>
                    </button>
                  ))}
                </div>
              </section>

            <button className="btn primary big" disabled={!file || uploading || preparing} onClick={start}>
              {uploading ? "Uploading..." : "Doodlify it!"}
            </button>
          </>
        )}
      </main>

      <footer className="footer">
        {visitors !== null && (
          <p className="visitors">
            👀 {visitors.toLocaleString()} {visitors === 1 ? "visitor" : "visitors"} so far
          </p>
        )}
        <p>Our AWS budget is tiny, so we don't store your photos</p>
      </footer>
    </div>
  );
}
