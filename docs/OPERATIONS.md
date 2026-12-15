# Operations and security

## Identity and vault

Local mode is for a trusted single machine. It uses a random browser bearer token in local storage, its SHA-256 digest as an owner ID, and SQLite in backend/.data. Clearing site data loses access. A user who can create new device identities can reset local limits. Do not expose local mode or use it for a public pool.

Generate a stable master key once in a private terminal with the command in .env.example. Use standard base64 encoding of exactly 32 random bytes. In local mode only, a blank key creates .data/master.key with restrictive file permissions. Keep the production key in a secret manager separate from the database. Back it up securely. Replacing it without re-encrypting existing records makes them unreadable.

The API encrypts each personal token before SQLite or Postgres sees it. AES-256-GCM uses a fresh 12-byte nonce and owner plus provider as authenticated context. Only provider names are returned. The database stores base64 of the nonce and authenticated ciphertext. pgcrypto is enabled by the migration but encryption deliberately happens in the application so the database never needs the encryption key. Delete a stored key in the vault and separately revoke compromised credentials with the issuer. Enterprise deployments should use managed key rotation.

## Supabase and storage

1. Create a Supabase project, enable email magic links and allow the exact frontend /studio redirect URL. Run backend/schema.sql in a fresh database. The table has RLS enabled with client access revoked. The service role performs owner-scoped operations after the API validates the bearer token against Supabase Auth.
2. Set AUTH_MODE=supabase, SUPABASE_URL, SUPABASE_ANON_KEY, SUPABASE_SERVICE_ROLE_KEY, BYOK_ENCRYPTION_MASTER_KEY and REDIS_URL. Only the public URL and anon key are exposed for the frontend. Use TLS and a private Redis endpoint. All workers must have matching configuration. Local data is not migrated automatically.
3. Leave all R2 values empty for local files or provide all five. Use a dedicated bucket, least-privilege credentials and an HTTPS public base URL. Local image links also use public, random 160-bit names. Anyone with an image link can view it. Use private buckets and authenticated or signed downloads before handling confidential material. Deleting an identity does not purge image objects. Plan retention and deletion separately.
4. Keep credentials, request bodies and authorization headers out of logs. Do not use real secrets in tests. Use HTTPS, restricted origins, ingress request limits, isolated workers and tightly controlled admin access before hosting. The optional worker puts the user ID and prompt on Redis, never their provider API key. The cache holds prompts and metadata for up to one day. Gallery metadata persists independently.

## Routing contract

POST /api/v1/generate accepts the following example with an Authorization Bearer header.

~~~json
{"prompt":"Glass prism at dusk","template_id":"youtube_thumbnail","mode":"draft","seed":26,"smart_enhance":true,"color_palette":"lavender and gold","title_text":"Light"}
~~~

- A per-user sorted set and Lua script enforce the rolling minute limit. Local mode without an external Redis URL uses fakeredis with Lua in the API process. The exact-match cache hashes a whitespace-normalized prompt with model roster, render settings, aspect and seed. Keys are user scoped. This is deterministic hashing, not embedding similarity.
- A local safety gate runs even with Smart Enhance disabled. The optional compiler uses server Groq or Google credentials, separately from image credits. A configured compiler failure stops enhanced requests. With no compiler credential, local rules handle classification and expansion. Keyword rules are limited. Evaluate safety and add image moderation before opening a public service.
- Eligible personal keys are tried before server pool keys. A private cooldown is scoped to one owner. A community cooldown uses cooldown:{provider}. HTTP 429, server errors and transport timeouts skip that provider for 60 seconds. Each adapter has a 25-second budget. The first community attempt reserves one daily credit at UTC day boundaries, including unsuccessful requests. Additional attempts in the same render do not reserve another credit. Cache hits consume no provider credit. Authentication and missing-model errors can advance to the next available route. Explicit content rejections stop the request.
- The request_id field optionally accepts a UUID string for owner-only status polling at GET /api/v1/status/{request_id}. The frontend polls while rendering. Results include model, provider, tier, funding source and cache status. Only the latest 100 gallery records are listed.
- When configured, UPSCALER_URL and BG_REMOVER_URL must point to trusted services accepting a raw image/webp POST and returning an encoded image. These are integration hooks for Real-ESRGAN and rembg deployments. No weights are bundled. OFFLINE=true suppresses external AI and skill calls. Auth and R2 are independently configured.

## Provider compatibility

The requested google_imagen.py module uses Gemini image content parts following [Google's Imagen migration](https://ai.google.dev/gemini-api/docs/imagen). Model availability, geographic access, billing and seed support vary. The NVIDIA SDXL hosted free endpoint is [marked deprecated](https://build.nvidia.com/stabilityai/stable-diffusion-xl). Treat it as an optional compatibility adapter. Verify entitlement and current API paths before enabling any paid route. Check [Cloudflare](https://developers.cloudflare.com/workers-ai/models/flux-1-schnell/), [Hugging Face](https://huggingface.co/docs/inference-providers/tasks/text-to-image) and [Together](https://docs.together.ai/docs/images-overview) when updating model IDs. The PRD availability and savings percentages remain targets.

## Verification scope

Tested in local development with Python 3.12 and Node 24. The offline suite covers AES authentication and isolation, invalid access, sliding windows, daily credits, provider failover, Google response parsing with a mock, templates, dimensions, status, cache and export. Browser checks exercised the Next production server, FastAPI, real Redis and a Celery worker with generated sample art. No provider account, Supabase project or R2 bucket was contacted during those tests. Docker Compose startup awaits a Docker host.
