import 'dotenv/config';

function required(name: string): string {
  const val = process.env[name];
  if (!val) throw new Error(`Missing required env var: ${name}`);
  return val;
}

function optional(name: string, fallback: string): string {
  return process.env[name] ?? fallback;
}

export const config = {
  port: parseInt(optional('PORT', '3000')),

  whatsapp: {
    phoneNumberId: required('WHATSAPP_PHONE_NUMBER_ID'),
    apiToken: required('WHATSAPP_API_TOKEN'),
    verifyToken: required('WHATSAPP_VERIFY_TOKEN'),
    appSecret: optional('WHATSAPP_APP_SECRET', ''),
    apiVersion: 'v21.0',
  },

  openai: {
    apiKey: required('OPENAI_API_KEY'),
    model: optional('OPENAI_MODEL', 'gpt-4o-mini'),
  },

  // Website backend — the single source of truth for appointments and patient logs
  website: {
    apiUrl: required('WEBSITE_API_URL'),   // e.g. http://localhost:8000
    apiToken: required('WEBSITE_API_TOKEN'), // must match AGENT_API_TOKEN in website .env
  },

  // Gmail is still used by the agent for sending confirmation emails to patients
  gmail: {
    clientId: required('GMAIL_CLIENT_ID'),
    clientSecret: required('GMAIL_CLIENT_SECRET'),
    refreshToken: required('GMAIL_REFRESH_TOKEN'),
    sender: required('GMAIL_SENDER'),
  },

  business: {
    timezone: optional('TIMEZONE', 'Asia/Beirut'),
    slotsToOffer: parseInt(optional('SLOTS_TO_OFFER', '5')),
  },
} as const;
