"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowUpRight,
  Download,
  Expand,
  Images,
  LoaderCircle,
  PanelsTopLeft,
  Scissors,
  Trash2,
} from "lucide-react";
import { api, src, message, download, type Asset } from "@/lib/api";
import { useStudio } from "@/lib/store";
import { Button } from "@/components/ui/button";

export default function Gallery() {
  const router = useRouter();
  const { loadIntoStudio } = useStudio();
  const [items, set] = useState<Asset[]>();
  const [busyId, setBusyId] = useState("");
  const [formats, setFormats] = useState<Record<string, string>>({});
  const [error, warn] = useState("");

  useEffect(() => {
    api<Asset[]>("gallery")
      .then(set)
      .catch((e) => warn(message(e)));
  }, []);

  async function runAction(id: string, op: () => Promise<void>) {
    setBusyId(id);
    warn("");
    try {
      await op();
    } catch (e) {
      warn(message(e));
    } finally {
      setBusyId("");
    }
  }

  return (
    <main>
      <div className="heading">
        <h1>Gallery</h1>
        <Link href="/studio">Open studio ↗</Link>
      </div>
      {error && <p role="alert">{error}</p>}
      {!items && !error && <p>Loading images…</p>}
      {items?.length === 0 && (
        <section className="card empty">
          <Images size={36} />
          <h2>Your gallery is empty</h2>
          <Link href="/studio">Generate your first image →</Link>
        </section>
      )}
      <div className="gallery">
        {items?.map((a) => {
          const fmt = formats[a.id] || "webp";
          const working = busyId === a.id;
          return (
            <article className="card" key={a.id}>
              <img loading="lazy" src={src(a)} alt={a.prompt} />
              <div className="row">
                <span className="badge">
                  Tier {a.tier} · {a.provider}
                  {a.skill ? ` · ${a.skill}` : ""}
                </span>
                <span className="meta">
                  {a.width} × {a.height}
                </span>
              </div>
              <p>{a.prompt}</p>
              <div className="meta row">
                <span>
                  {a.source} · Seed {a.seed}
                </span>
                <span>{a.template_id}</span>
              </div>
              <div className="gallery-actions">
                <Button
                  disabled={!!busyId}
                  onClick={() => {
                    loadIntoStudio(a);
                    router.push("/studio");
                  }}
                >
                  <PanelsTopLeft size={14} />
                  Studio
                </Button>
                {a.tier < 3 && (
                  <Button
                    disabled={!!busyId}
                    onClick={() =>
                      runAction(a.id, async () => {
                        const created = await api<Asset>("generate", "POST", {
                          prompt: a.prompt,
                          template_id: a.template_id,
                          smart_enhance: a.smart_enhance,
                          mode: "master",
                          seed: a.seed,
                          title_text: a.title_text,
                          color_palette: a.color_palette,
                        });
                        set((prev) => (prev ? [created, ...prev] : [created]));
                      })
                    }
                  >
                    {working ? (
                      <LoaderCircle size={14} className="animate-spin" />
                    ) : (
                      <ArrowUpRight size={14} />
                    )}
                    Master
                  </Button>
                )}
                <Button
                  disabled={!!busyId}
                  onClick={() =>
                    runAction(a.id, async () => {
                      const created = await api<Asset>(
                        "skills/" + a.id + "/upscale",
                        "POST",
                      );
                      set((prev) => (prev ? [created, ...prev] : [created]));
                    })
                  }
                >
                  {working ? (
                    <LoaderCircle size={14} className="animate-spin" />
                  ) : (
                    <Expand size={14} />
                  )}
                  4x
                </Button>
                <Button
                  disabled={!!busyId}
                  onClick={() =>
                    runAction(a.id, async () => {
                      const created = await api<Asset>(
                        "skills/" + a.id + "/remove-bg",
                        "POST",
                      );
                      set((prev) => (prev ? [created, ...prev] : [created]));
                    })
                  }
                >
                  {working ? (
                    <LoaderCircle size={14} className="animate-spin" />
                  ) : (
                    <Scissors size={14} />
                  )}
                  BG
                </Button>
                <div className="export">
                  <select
                    aria-label="Export format"
                    value={fmt}
                    onChange={(e) =>
                      setFormats((prev) => ({
                        ...prev,
                        [a.id]: e.target.value,
                      }))
                    }
                  >
                    {["webp", "png", "jpeg"].map((x) => (
                      <option key={x}>{x}</option>
                    ))}
                  </select>
                  <Button
                    aria-label="Download image"
                    disabled={!!busyId}
                    onClick={() => runAction(a.id, () => download(a, fmt))}
                  >
                    <Download size={14} />
                  </Button>
                </div>
                <Button
                  aria-label="Delete image"
                  disabled={!!busyId}
                  onClick={() =>
                    runAction(a.id, async () => {
                      await api("gallery/" + a.id, "DELETE");
                      set((prev) => prev?.filter((x) => x.id !== a.id));
                    })
                  }
                >
                  <Trash2 size={14} />
                </Button>
              </div>
            </article>
          );
        })}
      </div>
    </main>
  );
}
