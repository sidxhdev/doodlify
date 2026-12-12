import { useEffect, useRef, useState, type FormEvent } from "react";
import { getCreators, getPhoto, type CreatorRow } from "./api";

// The hidden /email page: who made videos. Only for the owner. Nothing links here, and the list
// only loads with the admin key (ADMIN_KEY on the server), which is kept for this browser tab only.
const KEY_STORAGE = "doodlify-admin-key";

function readKey() {
  try {
    return sessionStorage.getItem(KEY_STORAGE) ?? "";
  } catch {
    return "";
  }
}

function writeKey(key: string) {
  try {
    if (key) sessionStorage.setItem(KEY_STORAGE, key);
    else sessionStorage.removeItem(KEY_STORAGE);
  } catch {
    /* storage blocked */
  }
}

// One CSV cell. A leading = + - @ is defused so a spreadsheet won't run a name as a formula.
function cell(value: string) {
  const safe = /^[=+\-@\t\r]/.test(value) ? `'${value}` : value;
  return `"${safe.replace(/"/g, '""')}"`;
}

function downloadCsv(rows: CreatorRow[]) {
  const lines = [["When (UTC)", "Name", "Email", "Style", "Camera"].map(cell).join(",")];
  for (const r of rows) lines.push([r.time, r.name, r.email, r.style, r.motion].map(cell).join(","));
  const url = URL.createObjectURL(new Blob([lines.join("\r\n")], { type: "text/csv" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: "doodlify-creators.csv" });
  a.click();
  URL.revokeObjectURL(url);
}

// A photo thumbnail. It loads when it scrolls into view; click it to open the photo full size.
function Thumb({ name, adminKey }: { name: string; adminKey: string }) {
  const box = useRef<HTMLSpanElement>(null);
  const [visible, setVisible] = useState(false);
  const [url, setUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const seen = new IntersectionObserver(([e]) => e.isIntersecting && setVisible(true), { rootMargin: "200px" });
    seen.observe(el);
    return () => seen.disconnect();
  }, []);

  useEffect(() => {
    if (!visible) return;
    let gone = false;
    let made: string | null = null;
    getPhoto(adminKey, name).then(
      (u) => (gone ? URL.revokeObjectURL(u) : ((made = u), setUrl(u))),
      () => !gone && setFailed(true),
    );
    return () => {
      gone = true;
      if (made) URL.revokeObjectURL(made);
    };
  }, [visible, name, adminKey]);

  if (failed) return <span className="thumb empty">gone</span>;
  return (
    <span ref={box} className="thumb-box">
      {url ? (
        <a href={url} target="_blank" rel="noreferrer" title="Open full size">
          <img className="thumb" src={url} alt="Uploaded photo" />
        </a>
      ) : (
        <span className="thumb empty" />
      )}
    </span>
  );
}

const when = (iso: string) => {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString();
};

export default function Admin() {
  const [key, setKey] = useState(readKey);
  const [typed, setTyped] = useState("");
  const [rows, setRows] = useState<CreatorRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [round, setRound] = useState(0); // bump to load the list again

  useEffect(() => {
    document.title = "Doodlify: who made videos";
  }, []);

  useEffect(() => {
    if (!key) return;
    let stale = false;
    setLoading(true);
    setError(null);
    getCreators(key)
      .then((list) => !stale && setRows(list))
      .catch((e: Error) => {
        if (stale) return;
        setError(e.message);
        if (e.message === "Wrong admin key.") {
          writeKey("");
          setKey("");
        }
      })
      .finally(() => !stale && setLoading(false));
    return () => {
      stale = true;
    };
  }, [key, round]);

  function unlock(e: FormEvent) {
    e.preventDefault();
    const k = typed.trim();
    if (!k) return;
    writeKey(k);
    setTyped("");
    setRows(null);
    setKey(k);
  }

  function lock() {
    writeKey("");
    setKey("");
    setRows(null);
    setError(null);
  }


  return (
    <div className="page admin">
      <header className="header">
        <h1 className="logo small">Who made videos</h1>
      </header>

      <main className="card">
        {error && (
          <div className="alert" role="alert">
            {error}
          </div>
        )}

        {!key ? (
          <form className="gate" onSubmit={unlock}>
            <label className="field">
              <span>Admin key</span>
              <input
                type="password"
                autoComplete="current-password"
                value={typed}
                onChange={(e) => setTyped(e.target.value)}
                autoFocus
              />
            </label>
            <button className="btn primary big" type="submit" disabled={!typed.trim()}>
              Open the list
            </button>
          </form>
        ) : loading && !rows ? (
          <p className="status">Loading...</p>
        ) : rows ? (
          <>
            <div className="row admin-bar">
              <p className="count">
                {rows.length} {rows.length === 1 ? "video" : "videos"}
              </p>
              <button className="btn" onClick={() => setRound((n) => n + 1)} disabled={loading}>
                {loading ? "Loading..." : "Refresh"}
              </button>
              <button className="btn" onClick={() => downloadCsv(rows)} disabled={!rows.length}>
                Download CSV
              </button>
              <button className="btn" onClick={lock}>
                Lock
              </button>
            </div>
            {rows.length ? (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Photo</th>
                      <th>When</th>
                      <th>Name</th>
                      <th>Email</th>
                      <th>Style</th>
                      <th>Camera</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((r, i) => (
                      <tr key={i}>
                        <td>{r.photo ? <Thumb name={r.photo} adminKey={key} /> : <span className="thumb empty">none</span>}</td>
                        <td>{when(r.time)}</td>
                        <td>{r.name}</td>
                        <td>
                          <a href={`mailto:${r.email}`}>{r.email}</a>
                        </td>
                        <td>{r.style}</td>
                        <td>{r.motion}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="hint">No videos yet.</p>
            )}
          </>
        ) : (
          <button className="btn" onClick={lock}>
            Try another key
          </button>
        )}
      </main>
    </div>
  );
}
