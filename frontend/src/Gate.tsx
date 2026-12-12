import { useState, type FormEvent } from "react";
import { cleanName, isEmail, saveCreator, type Creator } from "./creator";

// Asked once before the tool opens. The tool stays closed until both are filled in.
export default function Gate({ onDone }: { onDone: (me: Creator) => void }) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);

  function submit(e: FormEvent) {
    e.preventDefault();
    const me = { name: cleanName(name), email: email.trim() };
    if (!me.name) return setError("Please enter your name.");
    if (!isEmail(me.email)) return setError("Please enter a valid email address.");
    saveCreator(me);
    onDone(me);
  }

  return (
    <form className="gate" onSubmit={submit} noValidate>
      <h2>Before you start</h2>
      <p className="hint">Tell us who you are, then make as many videos as you like.</p>

      {error && (
        <div className="alert" role="alert">
          {error}
        </div>
      )}

      <label className="field">
        <span>Your name</span>
        <input
          type="text"
          autoComplete="name"
          maxLength={80}
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Alex Doe"
          autoFocus
        />
      </label>
      <label className="field">
        <span>Your email</span>
        <input
          type="email"
          autoComplete="email"
          inputMode="email"
          maxLength={254}
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="alex@example.com"
        />
      </label>

      <button className="btn primary big" type="submit" disabled={!name.trim() || !email.trim()}>
        Let's go!
      </button>
      <p className="hint small">
        We save your name and email with each video you make, so we know who made it. We don't send you emails or share
        them.
      </p>
    </form>
  );
}
