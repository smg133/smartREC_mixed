# Project Context for Claude

## What This Is

AI receptionist for a medical clinic. Patients message via WhatsApp (text, audio, image, document). The AI agent handles appointment booking, rescheduling, and cancellation by calling the clinic's website backend (SmartRecep) as the single source of truth.

Originally migrated from an N8N workflow (`FYP.json`) into TypeScript/Node.js. Then integrated with SmartRecep so that all appointments and patient logs are stored in the website's PostgreSQL database — not Google Calendar or Sheets.

## Architecture

```
WhatsApp Webhook POST
  └─ Parse message type
       ├─ text     → pass through
       ├─ audio    → Whisper transcription
       ├─ image    → GPT-4o-mini vision
       └─ document → PDF/XLSX/CSV/text extraction
                          │
                          ▼
                   AI Agent (GPT-4o-mini)
                   Session memory (15 msgs, keyed by wa_id)
                   Tools: website API (doctors, slots, book, reschedule,
                          cancel, patient-log) + gmail send
                          │
                          ▼
              SmartRecep website backend (Django + PostgreSQL)
              → Appointments, Slots, Doctors, PatientLog, PatientVisitEntry
```

## Tech Stack

- **Runtime:** Node.js + TypeScript
- **Server:** Express
- **LLM:** OpenAI GPT-4o-mini (configurable)
- **Audio:** OpenAI Whisper
- **Image:** GPT-4o-mini vision
- **Booking backend:** SmartRecep Django app (HTTP calls via fetch)
- **Gmail:** OAuth2 (still used for sending confirmation emails)
- **Timezone:** Luxon

## Directory Structure

```
src/
├── config/index.ts        — env var loading + validation
├── whatsapp/
│   ├── types.ts           — IncomingMessage, webhook payload types
│   ├── webhook.ts         — GET verification + POST payload parsing
│   ├── sender.ts          — sendTextMessage(), markAsRead()
│   └── media.ts           — downloadMedia() via WhatsApp Cloud API
├── media/
│   ├── audio.ts           — Whisper transcription
│   ├── image.ts           — vision analysis
│   ├── document.ts        — PDF/XLSX/XLS/CSV/JSON/text extraction
│   └── router.ts          — routeMessageToText() dispatcher
├── tools/
│   ├── website_api.ts     — HTTP client for SmartRecep backend API
│   └── gmail.ts           — Gmail send via OAuth2
├── agent/
│   ├── memory.ts          — in-memory sliding window (15 msgs per session)
│   ├── tools.ts           — 8 tool definitions + executor
│   ├── prompt.ts          — system prompt with datetime injection
│   └── loop.ts            — agentic loop (LLM → tool calls → repeat → reply)
├── app.ts                 — orchestrator: webhook → media → agent → reply
└── server.ts              — Express server with /webhook, /health, /auth/callback
```

## Tool Mapping

| Tool | Backend endpoint |
|---|---|
| get_doctors | GET /api/agent/doctors/ |
| get_available_slots | GET /api/agent/slots/?doctor_id=X |
| book_appointment | POST /api/agent/book/ |
| lookup_appointments | GET /api/agent/appointments/?email=X |
| reschedule_appointment | PATCH /api/agent/appointments/<id>/reschedule/ |
| cancel_appointment | PATCH /api/agent/appointments/<id>/cancel/ |
| get_patient_log | GET /api/agent/patient-log/?email=X |
| gmail_send | Gmail OAuth2 directly |

## External Services

| Service | Auth Method | Config Keys |
|---|---|---|
| WhatsApp Cloud API | Bearer token | `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_API_TOKEN`, `WHATSAPP_VERIFY_TOKEN` |
| OpenAI | API key | `OPENAI_API_KEY`, `OPENAI_MODEL` |
| SmartRecep backend | Static token | `WEBSITE_API_URL`, `WEBSITE_API_TOKEN` |
| Gmail | OAuth2 refresh token | `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, `GMAIL_REFRESH_TOKEN`, `GMAIL_SENDER` |

## Key Decisions

- **Google Calendar removed** — SmartRecep Slot/Appointment models are the calendar
- **Google Sheets removed** — Patient accounts are created in SmartRecep's User model
- **Patient auto-creation** — if a patient emails from WhatsApp and has no account, the backend creates one (unusable password, resettable later)
- **Memory is in-memory Map** — survives within process but not restarts. Swap to Redis/DB later.
- **Gmail kept** — agent still sends confirmation emails directly (simpler than routing through Django)
