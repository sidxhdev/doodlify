import { useEffect, useRef, useState, type DragEvent, type ReactElement } from "react";
import { absolute, createJob, getJob, getOptions, type Job, type Motion, type Options, type Style } from "./api";
import { CrayonIcon, Decorations, PaintIcon, Squiggle } from "./Doodles";

const STYLES: { id: Style; name: string; blurb: string; Icon: () => ReactElement }[] = [
  { id: "crayon", name: "Crayon", blurb: "Rainbow outlines and stars. Best for one person.", Icon: CrayonIcon },
  { id: "paint", name: "Paint", blurb: "Wavy white outline and wall doodles. Best for groups.", Icon: PaintIcon },
];

const MOTIONS: { id: Motion; name: string; blurb: string }[] = [
  { id: "push", name: "Push in", blurb: "Slowly moves closer" },
  { id: "orbit", name: "Orbit", blurb: "Circles around and loops" },
  { id: "sway", name: "Sway", blurb: "Drifts left and right" },
];

const STEP_TEXT: Record<string, string> = {
  "Finding people": "Finding the people",
  "Measuring depth": "Working out what is near and far",
  "Building the 3D scene": "Building the 3D scene",
  "Drawing doodles": "Drawing the doodles",
  "Reading the video": "Reading your video",
};

export default function App() {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [style, setStyle] = useState<Style>("crayon");
  const [motion, setMotion] = useState<Motion>("push");
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [opts, setOpts] = useState<Options | null>(null);
  const [dragging, setDragging] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);

  // Asking for the options also wakes up a sleeping server early.
  useEffect(() => {
    getOptions().then(setOpts).catch(() => undefined);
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

  const isVideo = !!file && file.type.startsWith("video/");
  const maxMb = opts?.max_upload_mb ?? 50;

  function pick(f: File | undefined) {
    if (!f) return;
    setError(null);
    if (/\.(heic|heif)$/i.test(f.name)) {
      return setError("iPhone HEIC photos aren't supported yet. Please save the photo as a JPG first.");
    }
    if (!f.type.startsWith("image/") && !f.type.startsWith("video/")) {
      return setError("That doesn't look like a photo or a video. Try a JPG, PNG or MP4.");
    }
    if (f.size > maxMb * 1024 * 1024) {
      return setError(`That file is too big. The limit is ${maxMb} MB.`);
    }
    setFile(f);
  }

  function onDrop(e: DragEvent) {
    e.preventDefault();
    setDragging(false);
    pick(e.dataTransfer.files[0]);
  }

  async function start() {
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      setJob(await createJob(file, style, motion));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setUploading(false);
    }
  }

  function reset() {
    setJob(null);
    setError(null);
    setFile(null);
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
        {error && (
          <div className="alert" role="alert">
            {error}
          </div>
        )}

        {job?.status === "done" && job.result_url ? (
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
                {preview ? (
                  isVideo ? (
                    <video src={preview} muted playsInline autoPlay loop />
                  ) : (
                    <img src={preview} alt="Your photo" />
                  )
                ) : (
                  <div className="drop-text">
                    <strong>Tap to choose a photo</strong>
                    <span>or drag it here. Videos work too.</span>
                  </div>
                )}
                <input
                  ref={fileInput}
                  type="file"
                  accept="image/jpeg,image/png,image/webp,video/*"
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
              {isVideo && opts && (
                <p className="hint">Videos are cut to the first {opts.max_video_seconds} seconds.</p>
              )}
            </section>

            <section>
              <h2>
                <span className="num">2</span> Pick a style
              </h2>
              <div className="choices two">
                {STYLES.map(({ id, name, blurb, Icon }) => (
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

            {!isVideo && (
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
            )}

            <button className="btn primary big" disabled={!file || uploading} onClick={start}>
              {uploading ? "Uploading..." : "Doodlify it!"}
            </button>
          </>
        )}
      </main>

      <footer className="footer">Your photo is deleted from the server within an hour.</footer>
    </div>
  );
}
