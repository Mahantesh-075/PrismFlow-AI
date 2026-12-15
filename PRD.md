# Product Requirements Document (PRD): PrismFlow AI
**Version:** 1.0  
**Target Architecture:** Multi-Provider AI Image Aggregator & Smart Routing Studio  

---

## 1. Executive Summary
**PrismFlow AI** is a web-based creative studio that aggregates free and free-tier AI image generation APIs behind a unified interface. By combining an **LLM-powered Prompt Compiler**, a **Layered Complexity Router**, and **Modular JSON Templates**, PrismFlow minimizes token waste, eliminates prompt-engineering friction, and provides zero-cost or near-zero-cost studio-grade image generation.

---

## 2. Core Objectives
1. **Zero-Friction Onboarding:** Allow immediate image generation via a shared Free Community Pool before requiring users to link personal API keys.
2. **Quota Optimization:** Reduce wasted generations by >60% using two-stage rendering (Low-Cost Draft -> High-Quality Master) and automated prompt expansion.
3. **High Availability:** Achieve 99.5% generation success across free-tier rate limits via automatic multi-provider failover.
4. **Actionable Templates & Skills:** Provide pre-configured templates (Thumbnails, Album Art, Logos, Mockups) paired with post-processing skills (Upscaling, Background Removal).

---

## 3. System Architecture & Tech Stack
* **Frontend:** Next.js (App Router), Tailwind CSS, Shadcn UI, Zustand (state management).
* **Backend API & Router:** Python 3.11+ with FastAPI (async execution) + Celery/Redis (background job queue).
* **Database & Auth:** Supabase (PostgreSQL + Auth) with `pgcrypto` for AES-256 BYOK key encryption.
* **Object Storage:** Cloudflare R2 (zero-egress storage for generated `.webp` assets).
* **Prompt Compiler LLM:** Groq API (`llama-3.3-70b-versatile`) or Google AI Studio (`gemini-2.5-flash`) free tier.

---

## 4. Functional Requirements

### 4.1 Authentication & Key Management (BYOK Vault)
* **FR-1.1:** Users authenticate via OAuth (Google/GitHub) or Email Magic Link.
* **FR-1.2:** Users can optionally add personal free-tier API keys (Hugging Face, Cloudflare, Together AI, Google AI Studio, NVIDIA NIM) in a secure Vault UI.
* **FR-1.3:** All user API keys must be encrypted at rest using AES-256 and never exposed back to the client UI after saving.
* **FR-1.4:** Key Priority Logic: Use the user's personal BYOK key for a target tier first; if unavailable or rate-limited, fall back to the platform's Shared Community Pool (subject to daily user credit caps).

### 4.2 Layered Complexity Router
Every generation request is classified into one of three tiers based on user selection or automatic complexity detection:
* **Tier 1 (Draft / Fast):** 4–8 inference steps, 512px–768px.
  * *Models:* `FLUX.1-schnell`, `SDXL-Turbo`.
  * *Providers:* Cloudflare Workers AI, Hugging Face Serverless, Pollinations.
* **Tier 2 (Standard / Balanced):** 20–25 steps, 1024px.
  * *Models:* `Stable Diffusion XL`, `Playground v2.5`, `Kolors`.
  * *Providers:* Hugging Face, Together AI, NVIDIA NIM.
* **Tier 3 (Master / High-Complexity & Typography):** 28–40 steps, 1024px+ with strict prompt/text adherence.
  * *Models:* `FLUX.1-dev`, `Imagen 3`, `Stable Diffusion 3.5 Large`.
  * *Providers:* Google AI Studio, Together AI, Fireworks AI.

### 4.3 Efficient Prompting & Token-Saving Engine
* **FR-3.1 (Prompt Compiler):** When "Smart Enhance" is active, route the user's raw prompt + selected Template style to the Prompt Compiler LLM to generate:
  * `optimized_positive_prompt` (tailored to target model syntax)
  * `negative_prompt` (artifact suppression)
  * `recommended_aspect_ratio`
* **FR-3.2 (Semantic Cache):** Hash `(normalized_prompt + model_id + aspect_ratio + seed)`. If an exact match exists in Redis/DB, return the existing R2 image URL immediately without calling an upstream API.

### 4.4 Templates & Post-Processing Skills
* **FR-4.1 (Templates):** Store templates as JSON objects defining `base_prompt`, `negative_prompt`, `default_tier`, `aspect_ratio`, and `ui_variables` (e.g., `{subject}`, `{color_palette}`, `{title_text}`).
* **FR-4.2 (Post-Processing Skills):** Provide one-click post-generation actions using lightweight open-source models/APIs:
  * *4x Upscale:* Real-ESRGAN endpoint.
  * *Remove Background:* `rembg` (U2-Net) microservice.
  * *Resize & Format Export:* Server-side Pillow/Sharp conversion (PNG, JPG, WebP, exact pixel dimensions like `3000x3000` or `1280x720`).

---

## 5. Non-Functional Requirements & Guardrails
* **Rate Limiting:** Implement sliding-window rate limits per user via Redis to prevent abuse of the Shared Community Pool.
* **NSFW / Safety Filtering:** Run lightweight keyword + prompt classifier checks in the Prompt Compiler step to block prohibited content before hitting upstream APIs (protecting developer API keys from suspension).
* **Timeout Handling:** Enforce a strict 25-second timeout per provider adapter; trigger automatic failover to the next provider in the tier list upon timeout or HTTP `429/5xx`.
