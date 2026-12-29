# Vercel-Only Serverless Integration Guide (Zero Render / Zero Cold Starts)

Copy the `vercel-serverless/` contents straight into your `nithingj.vercel.app` Next.js App Router repository.

## 1. Files to Copy
- `vercel-serverless/data/` → `data/` (or adjust relative imports to match your `tsconfig.json`)
- `vercel-serverless/lib/assistant/` → `lib/assistant/`
- `vercel-serverless/src/app/api/assistant/` → `src/app/api/assistant/`
- `vercel-serverless/src/components/PortfolioAssistant.tsx` → `src/components/PortfolioAssistant.tsx`
- *(Optional after running `python backend/scripts/generate_static_audio.py`)* `vercel-serverless/public/audio/` → `public/audio/`

## 2. Environment Variables (Vercel Project Settings)
Copy keys from `vercel-serverless/.env.example` into Vercel (all **server-only** — zero `NEXT_PUBLIC_*` secrets required!).

## 3. Mount in `src/app/layout.tsx`
```tsx
import { PortfolioAssistant } from "@/components/PortfolioAssistant";

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        {children}
        <PortfolioAssistant />
      </body>
    </html>
  );
}
```

## 4. Architecture Comparison
| Dimension | Vercel-Only Serverless (`vercel-serverless/`) | FastAPI + Render Free (`backend/`) |
|-----------|----------------------------------------------|------------------------------------|
| Cold start | Near-instant (0 background server) | ~60 s after 15 min idle |
| Cross-origin CORS / `PROXY_SHARED_SECRET` | None (same-origin!) | Required |
| Voice transport | Turn-based push-to-talk (`MediaRecorder` / Web Speech) | Full-duplex Realtime WebSocket (`AudioWorklet`) |
| GeoIP EEA/CH/UK routing | Native `req.headers.get("x-vercel-ip-country")` | Needs Vercel proxy route → signed JWT |
| Best for | **₹0 permanent portfolio launch** | Optional full-duplex streaming upgrade |

## 5. Verify on a Node.js Machine
```bash
npx tsc --noEmit && npm run build
```
