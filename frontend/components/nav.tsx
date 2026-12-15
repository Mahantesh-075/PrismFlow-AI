"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import {
  PanelsTopLeft,
  Images,
  KeyRound,
  Triangle,
  LogOut,
} from "lucide-react";
import {
  config,
  signIn,
  signInWithOAuth,
  onAuthChange,
  logout,
  signedIn,
  message,
} from "@/lib/api";

export default function Nav() {
  const route = usePathname();
  const [mode, set] = useState("Connecting");
  const [login, show] = useState(false);
  const [connected, auth] = useState(false);
  const [notice, say] = useState("");
  useEffect(() => {
    let cleanup = () => {};
    config()
      .then(async (h) => {
        set(h.offline ? "Offline studio" : "Live routing");
        if (h.auth === "supabase") {
          const ok = await signedIn();
          show(!ok);
          auth(ok);
          cleanup = onAuthChange((isAuthed) => {
            show(!isAuthed);
            auth(isAuthed);
          });
        }
      })
      .catch(() => set("API unavailable"));
    return () => cleanup();
  }, []);
  async function oauth(provider: "google" | "github") {
    say("");
    try {
      await signInWithOAuth(provider);
    } catch (e) {
      say(message(e));
    }
  }
  return (
    <>
      <header>
        <Link href="/" className="brand">
          <Triangle fill="currentColor" size={24} />
          PrismFlow <small>AI</small>
        </Link>
        <nav>
          {[
            ["Studio", "/studio", PanelsTopLeft],
            ["Gallery", "/gallery", Images],
            ["Vault", "/vault", KeyRound],
          ].map(([label, path, Icon]) => (
            <Link
              key={String(path)}
              href={String(path)}
              className={
                route === path || (route === "/" && label === "Studio")
                  ? "current"
                  : ""
              }
            >
              <Icon size={16} />
              {String(label)}
            </Link>
          ))}
        </nav>
        <div className="connection">
          <i />
          {mode}
          {connected && (
            <button aria-label="Sign out" onClick={logout}>
              <LogOut size={15} />
            </button>
          )}
        </div>
      </header>
      {login && (
        <form
          className="login"
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              await signIn(String(new FormData(e.currentTarget).get("email")));
              say("Check your inbox for the sign-in link.");
            } catch (e) {
              say(message(e));
            }
          }}
        >
          <input
            type="email"
            required
            name="email"
            placeholder="Email address"
          />
          <button>Send sign-in link</button>
          <button
            type="button"
            className="oauth"
            onClick={() => oauth("google")}
          >
            Google
          </button>
          <button
            type="button"
            className="oauth"
            onClick={() => oauth("github")}
          >
            GitHub
          </button>
          {notice}
        </form>
      )}
    </>
  );
}
