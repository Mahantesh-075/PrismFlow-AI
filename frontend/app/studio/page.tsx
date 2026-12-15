"use client";
import { useState, useEffect } from "react";
import {
  Aperture,
  ArrowUpRight,
  Check,
  Clapperboard,
  Disc3,
  Download,
  Expand,
  KeyRound,
  Layers,
  LoaderCircle,
  PenTool,
  ScanLine,
  Scissors,
  Shuffle,
  SlidersHorizontal,
  Sparkles,
  Trash2,
  WandSparkles,
  Zap,
} from "lucide-react";
import {
  api,
  base,
  download,
  src,
  message,
  type Asset,
  type Quota,
  type Template,
} from "@/lib/api";
import { useStudio } from "@/lib/store";
import { Button } from "@/components/ui/button";

const defaultTemplates: Template[] = [
  {
    id: "youtube_thumbnail",
    name: "YouTube thumbnail",
    width: 1280,
    height: 720,
    aspect_ratio: "16:9",
  },
  {
    id: "album_cover_3000",
    name: "Album cover",
    width: 3000,
    height: 3000,
    aspect_ratio: "1:1",
  },
  {
    id: "vector_logo",
    name: "Vector-style logo",
    width: 1024,
    height: 1024,
    aspect_ratio: "1:1",
  },
  {
    id: "freeform",
    name: "Freeform",
    width: 1024,
    height: 1024,
    aspect_ratio: "1:1",
  },
];
const iconById: Record<string, typeof Aperture> = {
  youtube_thumbnail: Clapperboard,
  album_cover_3000: Disc3,
  vector_logo: PenTool,
  freeform: Aperture,
};
const modes = ["draft", "standard", "master", "auto"];

export default function Studio() {
  const {
    asset,
    save,
    template,
    setTemplate,
    prompt,
    setPrompt,
    smart,
    toggleSmart: toggle,
    mode,
    setMode: choose,
    color,
    setColor: palette,
    title,
    setTitle: caption,
    seed,
    setSeed,
  } = useStudio();
  const [list, setList] = useState<Template[]>([]);
  const [quota, setQuota] = useState<Quota | null>(null);
  const [busy, status] = useState("");
  const [keyBusy, setKeyBusy] = useState(false);
  const [geminiKey, setGeminiKey] = useState("");
  const [error, warn] = useState("");
  const [fmt, format] = useState("webp");

  useEffect(() => {
    fetch(base + "/api/v1/templates")
      .then((r) => r.json())
      .then(setList)
      .catch(() => warn("Cannot reach the API on port 8000."));
    api<Quota>("credits")
      .then(setQuota)
      .catch(() => {});
  }, []);

  async function perform(label: string, op: () => Promise<Asset | void>) {
    status(label);
    warn("");
    try {
      const a = await op();
      if (a) {
        save(a);
        api<Quota>("credits")
          .then(setQuota)
          .catch(() => {});
      }
    } catch (e) {
      warn(message(e));
    } finally {
      status("");
    }
  }

  function generate(upgrade = false) {
    const parsedSeed = Number.parseInt(seed, 10);
    const safeSeed =
      Number.isFinite(parsedSeed) && parsedSeed >= 0 && parsedSeed < 2147483648
        ? parsedSeed
        : 26;
    const data =
      upgrade && asset
        ? {
            prompt: asset.prompt,
            template_id: asset.template_id,
            smart_enhance: asset.smart_enhance,
            mode: "master",
            seed: asset.seed,
            title_text: asset.title_text,
            color_palette: asset.color_palette,
          }
        : {
            prompt,
            template_id: template,
            smart_enhance: smart,
            mode,
            seed: safeSeed,
            title_text: title,
            color_palette: color,
          };
    if (upgrade && asset) {
      setPrompt(asset.prompt);
      setTemplate(asset.template_id);
      toggle(asset.smart_enhance);
      setSeed(String(asset.seed));
      caption(asset.title_text);
      palette(asset.color_palette);
      choose("master");
    }
    perform(
      "Routing · " +
        (data.mode === "auto"
          ? "Auto"
          : "Tier " + (modes.indexOf(data.mode) + 1)),
      async () => {
        const request_id = crypto.randomUUID();
        let active = true;
        const interval = setInterval(async () => {
          try {
            const progress = await api<{ stage: string | null }>(
              "status/" + request_id,
            );
            if (active && progress.stage) status(progress.stage);
          } catch {
            /* The main request reports errors. */
          }
        }, 1200);
        try {
          return await api<Asset>("generate", "POST", { ...data, request_id });
        } finally {
          active = false;
          clearInterval(interval);
        }
      },
    );
  }

  async function saveGeminiKey(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = geminiKey.trim();
    if (trimmed.length < 6) return;
    setKeyBusy(true);
    warn("");
    try {
      await api("vault/keys", "POST", { provider: "google", api_key: trimmed });
      setGeminiKey("");
      setQuota(await api<Quota>("credits"));
    } catch (err) {
      warn(message(err));
    } finally {
      setKeyBusy(false);
    }
  }

  async function removeGeminiKey() {
    setKeyBusy(true);
    warn("");
    try {
      await api("vault/keys/google", "DELETE");
      setQuota(await api<Quota>("credits"));
    } catch (err) {
      warn(message(err));
    } finally {
      setKeyBusy(false);
    }
  }

  const hasGemini = Boolean(quota?.personal_providers.includes("google"));
  const displayedTemplates = list.length ? list : defaultTemplates;
  const active = list.find((t) => t.id === template);
  return (
    <main>
      <div className="heading">
        <h1>Image studio</h1>
        <span>
          Workspace &nbsp; / &nbsp; Create
          {quota &&
            (quota.offline
              ? "  ·  Offline preview"
              : `  ·  Pool ${quota.remaining}/${quota.limit} left`)}
        </span>
      </div>
      <div className="workspace">
        <aside className="card">
          <h2>
            <Layers size={16} />
            Template
          </h2>
          <div className="options">
            {displayedTemplates.map((t) => {
              const Icon = iconById[t.id] || Aperture;
              const loaded = list.some((item) => item.id === t.id);
              return (
                <button
                  key={t.id}
                  aria-pressed={template === t.id}
                  className={template === t.id ? "chosen" : ""}
                  onClick={() => setTemplate(t.id)}
                >
                  <Icon size={18} />
                  <span>
                    {t.name}
                    <small>
                      {loaded
                        ? `${t.width} × ${t.height} · ${t.aspect_ratio}`
                        : "…"}
                    </small>
                  </span>
                  {template === t.id && <Check size={15} />}
                </button>
              );
            })}
          </div>
          <div className="line" />
          <label htmlFor="prompt">
            Prompt <small>{prompt.length} / 1600</small>
          </label>
          <textarea
            id="prompt"
            maxLength={1600}
            value={prompt}
            placeholder="Describe your scene…"
            onChange={(e) => setPrompt(e.target.value)}
          />
          <div className="row">
            <span>
              <Sparkles size={16} />
              Smart Enhance
            </span>
            <button
              role="switch"
              aria-label="Smart Enhance"
              aria-checked={smart}
              onClick={() => toggle(!smart)}
            >
              <i />
            </button>
          </div>
          <details>
            <summary>
              <SlidersHorizontal size={14} />
              Prompt settings
            </summary>
            <input
              placeholder="Color palette"
              aria-label="Color palette"
              maxLength={120}
              value={color}
              onChange={(e) => palette(e.target.value)}
            />
            <input
              placeholder="Title text"
              aria-label="Title text"
              maxLength={120}
              value={title}
              onChange={(e) => caption(e.target.value)}
            />
            <div className="row">
              <input
                type="number"
                min="0"
                max="2147483647"
                aria-label="Seed"
                value={seed}
                onChange={(e) => setSeed(e.target.value)}
              />
              <button
                aria-label="Random seed"
                onClick={() =>
                  setSeed(String(Math.floor(Math.random() * 2147483647)))
                }
              >
                <Shuffle size={15} />
              </button>
            </div>
          </details>
          <h2>Render mode</h2>
          <div className="modes">
            {modes.map((m) => (
              <button
                key={m}
                aria-pressed={mode === m}
                className={mode === m ? "active" : ""}
                onClick={() => choose(m)}
              >
                {m}
              </button>
            ))}
          </div>
          <div className="gemini-box">
            <div className="row">
              <span>
                <KeyRound size={15} />
                Google Gemini Key
              </span>
              <small className={hasGemini ? "key-on" : ""}>
                {hasGemini ? "Live ready" : "Optional"}
              </small>
            </div>
            {hasGemini ? (
              <div className="row gemini-saved">
                <span>•••••••• &nbsp; Encrypted in vault</span>
                <Button
                  type="button"
                  disabled={keyBusy || !!busy}
                  onClick={removeGeminiKey}
                >
                  <Trash2 size={14} />
                  Remove
                </Button>
              </div>
            ) : (
              <form className="gemini-form" onSubmit={saveGeminiKey}>
                <input
                  type="password"
                  required
                  minLength={6}
                  maxLength={4096}
                  autoComplete="new-password"
                  aria-label="Google Gemini API key"
                  placeholder="Paste Gemini API key (AIza...)"
                  value={geminiKey}
                  onChange={(e) => setGeminiKey(e.target.value)}
                />
                <Button type="submit" disabled={keyBusy || !!busy || geminiKey.trim().length < 6}>
                  Save
                </Button>
              </form>
            )}
          </div>
          <Button
            variant="default"
            className="w-full"
            disabled={!!busy || !prompt.trim() || !active}
            onClick={() => generate()}
          >
            {busy ? (
              <LoaderCircle className="animate-spin" size={17} />
            ) : (
              <WandSparkles size={17} />
            )}
            Generate image
          </Button>
        </aside>
        <section className="card canvas">
          <div className="row">
            <h2>
              <ScanLine size={17} />
              Preview
            </h2>
            <span className="badge" role="status">
              <i />
              {busy ||
                (asset
                  ? "Tier " +
                    asset.tier +
                    " · " +
                    asset.provider +
                    (asset.skill ? " · " + asset.skill : "") +
                    (asset.cached ? " · Cached" : "")
                  : "Sample artwork")}
            </span>
          </div>
          <div className="stage">
            <img
              src={asset ? src(asset) : base + "/api/v1/sample"}
              alt={asset?.prompt || "Offline sample of a mountain sunset"}
            />
            {busy && (
              <div className="busy">
                <LoaderCircle size={28} className="animate-spin" />
                {busy}
              </div>
            )}
          </div>
          <div className="meta row">
            <span>
              {asset
                ? asset.width + " × " + asset.height + "  /  WebP"
                : "Sample  /  16:9"}
            </span>
            <span>
              {asset
                ? asset.source + " · Seed " + asset.seed
                : "Generate to enable editing"}
            </span>
          </div>
          <div className="actions">
            <Button
              disabled={!asset || !!busy || asset.tier === 3}
              onClick={() => generate(true)}
            >
              <ArrowUpRight size={16} />
              Upgrade to Master
            </Button>
            <Button
              disabled={!asset || !!busy}
              onClick={() =>
                perform("Upscaling", () =>
                  api<Asset>("skills/" + asset?.id + "/upscale", "POST"),
                )
              }
            >
              <Expand size={15} />
              4x Upscale
            </Button>
            <Button
              disabled={!asset || !!busy}
              onClick={() =>
                perform("Removing background", () =>
                  api<Asset>("skills/" + asset?.id + "/remove-bg", "POST"),
                )
              }
            >
              <Scissors size={15} />
              Remove BG
            </Button>
            <div className="export">
              <select
                aria-label="Export format"
                value={fmt}
                onChange={(e) => format(e.target.value)}
              >
                {["webp", "png", "jpeg"].map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
              <Button
                disabled={!asset || !!busy}
                onClick={() =>
                  asset && perform("Exporting", () => download(asset, fmt))
                }
              >
                <Download size={15} />
                Export
              </Button>
            </div>
          </div>
          {error && <p role="alert">{error}</p>}
          <div className="hint">
            <Zap size={15} />
            {asset
              ? asset.model +
                " · " +
                (asset.provider === "mock"
                  ? "Procedural preview, no AI credits used"
                  : "Rendered via " + asset.source)
              : "Draft first, then reuse the prompt and seed for a Master render."}
          </div>
          {asset?.compiled && (
            <p className="compiled">
              <strong>Compiled prompt:</strong> {asset.compiled}
            </p>
          )}
        </section>
      </div>
    </main>
  );
}
