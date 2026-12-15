# Project Flow & System Architecture (`PROJECT_FLOW.md`)

## 1. End-to-End Request Lifecycle

```text
[User UI: Selects Template + Enters Raw Prompt]
                     │
                     ▼
        ┌─────────────────────────┐
        │   FastAPI Gateway       │
        │  (Auth & Rate Limiter)  │
        └────────────┬────────────┘
                     │
                     ▼
        ┌─────────────────────────┐
        │   Semantic Cache Check  │────(Cache Hit)────► [Return R2 URL Immediately]
        └────────────┬────────────┘
                     │ (Cache Miss)
                     ▼
        ┌─────────────────────────┐
        │   Prompt Compiler LLM   │
        │  (Groq / Gemini Flash)  │
        └────────────┬────────────┘
                     │ (Outputs: Enhanced Prompt + Complexity Tier 1/2/3)
                     ▼
        ┌─────────────────────────┐
        │   Key & Quota Resolver  │
        │ (User BYOK > Pool Key)  │
        └────────────┬────────────┘
                     │
                     ▼
        ┌─────────────────────────┐
        │  Complexity Router &    │
        │  Circuit-Breaker Queue  │
        └──┬─────────┬─────────┬──┘
           │         │         │
     (Tier 1)   (Tier 2)   (Tier 3)
           ▼         ▼         ▼
     [Cloudflare] [HF / NIM] [Google / Together]
           │         │         │
           └────┬────┴────┬────┘
                │ (On 429/Timeout -> Failover to Next Adapter)
                ▼
        ┌─────────────────────────┐
        │   Image Normalizer &    │
        │   Post-Process Skills   │
        └────────────┬────────────┘
                     │
                     ▼
        ┌─────────────────────────┐
        │ Upload to Cloudflare R2 │
        │  + Save Metadata to DB  │
        └────────────┬────────────┘
                     │
                     ▼
        [Return Final Image URL to UI]
```

---

## 2. Recommended Repository Structure

```text
prismflow-ai/
├── PRD.md
├── PROJECT_FLOW.md
├── docker-compose.yml              # Redis + FastAPI + Worker
├── frontend/                       # Next.js App Router
│   ├── app/
│   │   ├── studio/                 # Main canvas, template selector, draft/master toggle
│   │   ├── vault/                  # Encrypted BYOK API key management UI
│   │   └── gallery/                # User generation history & skill actions
│   └── components/
├── backend/                        # Python FastAPI
│   ├── app/
│   │   ├── main.py
│   │   ├── core/
│   │   │   ├── security.py         # AES-256 encryption for BYOK keys
│   │   │   └── rate_limiter.py     # Redis sliding-window limiter
│   │   ├── engine/
│   │   │   ├── prompt_compiler.py  # LLM prompt optimizer & safety gate
│   │   │   ├── router.py           # Complexity tier selector & failover logic
│   │   │   └── cache.py            # SHA-256 semantic prompt hashing
│   │   ├── adapters/               # Unified interface for all providers
│   │   │   ├── base.py             # Abstract BaseAdapter class
│   │   │   ├── cloudflare.py
│   │   │   ├── huggingface.py
│   │   │   ├── google_imagen.py
│   │   │   └── together_ai.py
│   │   ├── skills/                 # Post-processing pipelines
│   │   │   ├── upscaler.py
│   │   │   └── bg_remover.py
│   │   └── templates/              # Modular JSON prompt templates
│   │       ├── youtube_thumbnail.json
│   │       ├── album_cover_3000.json
│   │       └── vector_logo.json
│   └── requirements.txt
```

---

## 3. Step-by-Step User & Data Flow

### Step 1: Template & Mode Selection (Frontend)
1. User picks a template (e.g., **3000×3000 Album Cover**) or **Freeform Mode**.
2. User enters minimal text (e.g., *"cyberpunk rain street with neon samurai"*).
3. Mode defaults to **Draft Mode (Tier 1)** to save quota, with a toggle for **Master Render (Tier 3)**.

### Step 2: Prompt Compilation & Safety Guardrail (Backend)
1. `prompt_compiler.py` merges the user input with the JSON template schema.
2. Calls **Groq (`llama-3.3-70b`)** with a system prompt instructing it to:
   * Check for unsafe/banned terms (returns `400 Bad Request` if flagged).
   * Expand the prompt into rich visual descriptors optimized for the target model architecture.
   * Assign a complexity score (`1` to `3`) if the user selected `Auto-Route`.

### Step 3: Key Resolution & Failover Execution (Router)
1. `router.py` fetches the ordered list of adapters for the assigned Tier (e.g., `Tier 1 -> [CloudflareAdapter, HuggingFaceAdapter, PollinationsAdapter]`).
2. For each adapter, `security.py` checks if the user has a saved BYOK key in Supabase; if not, it injects the server's Community Pool key (if the user has remaining daily pool credits).
3. The adapter executes the HTTP request. If a `429 Rate Limit` occurs, `router.py` logs the cooldown in Redis (`SET cooldown:cloudflare 60`) and immediately invokes the next adapter in the list.

### Step 4: Normalization, Storage & Skills
1. Raw image bytes returned by the winning adapter are standardized via `Pillow` into `.webp` (or exact template dimensions), uploaded to **Cloudflare R2**, and logged in PostgreSQL.
2. On the frontend, the user sees the Draft image in ~2 seconds. From there, they can click:
   * **"Upgrade to Master (Tier 3)"** -> Re-runs the exact same seed/prompt on `FLUX.1-dev` or `Imagen 3`.
   * **"4x Upscale" / "Remove BG"** -> Triggers `skills/` endpoints without burning another generation token.
