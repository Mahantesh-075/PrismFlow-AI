"use client";
import { useState, useEffect } from "react";
import { ShieldCheck, Trash2, KeyRound } from "lucide-react";
import { api, message, type Quota } from "@/lib/api";
import { Button } from "@/components/ui/button";

const providers = [
  ["google", "Google Gemini (AI Studio)"],
  ["cloudflare", "Cloudflare Workers AI"],
  ["huggingface", "Hugging Face"],
  ["together", "Together AI"],
  ["nvidia", "NVIDIA NIM"],
];

export default function Vault() {
  const [keys, set] = useState<string[]>([]);
  const [quota, setQuota] = useState<Quota | null>(null);
  const [busy, wait] = useState(true);
  const [alert, warn] = useState("");
  useEffect(() => {
    Promise.all([
      api<string[]>("vault/keys"),
      api<Quota>("credits").catch(() => null),
    ])
      .then(([saved, q]) => {
        set(saved);
        if (q) setQuota(q);
      })
      .catch((e) => warn(message(e)))
      .finally(() => wait(false));
  }, []);
  async function modify(id: string, form?: HTMLFormElement) {
    wait(true);
    warn("");
    try {
      if (form) {
        const value = new FormData(form).get("token");
        form.reset();
        await api("vault/keys", "POST", { provider: id, api_key: value });
      } else await api("vault/keys/" + id, "DELETE");
      set(await api<string[]>("vault/keys"));
    } catch (e) {
      warn(message(e));
    } finally {
      wait(false);
    }
  }
  return (
    <main className="narrow">
      <h1>Key vault</h1>
      <p>
        Personal keys are tried first. If unavailable, generation can use shared
        credits
        {quota && !quota.offline
          ? ` (${quota.remaining} of ${quota.limit} daily credits left)`
          : ""}
        .
      </p>
      <section className="card vault">
        <h2>
          <ShieldCheck size={19} />
          AES-256-GCM encryption
        </h2>
        {providers.map(([id, name]) => (
          <form
            key={id}
            onSubmit={(e) => {
              e.preventDefault();
              modify(id, e.currentTarget);
            }}
          >
            <span>
              <KeyRound size={16} />
              {name}
              {quota?.pool_providers.includes(id) && (
                <em className="pool-tag">Pool active</em>
              )}
            </span>
            {keys.includes(id) ? (
              <>
                <strong>•••••••• &nbsp; Saved</strong>
                <Button
                  type="button"
                  disabled={busy}
                  onClick={() => modify(id)}
                >
                  <Trash2 size={15} />
                  Delete
                </Button>
              </>
            ) : (
              <>
                <input
                  name="token"
                  type="password"
                  required
                  minLength={6}
                  maxLength={4096}
                  aria-label={name + " key"}
                  autoComplete="new-password"
                  placeholder={
                    id === "google"
                      ? "Paste Gemini API key (AIza...)"
                      : "Paste API key"
                  }
                />
                <Button disabled={busy}>Save</Button>
              </>
            )}
          </form>
        ))}
        {alert && <p role="alert">{alert}</p>}
      </section>
      <p>
        Saved keys cannot be viewed. Delete a key to replace it. Offline mode
        leaves all keys unused. Cloudflare also requires a server-configured
        account ID.
      </p>
    </main>
  );
}
