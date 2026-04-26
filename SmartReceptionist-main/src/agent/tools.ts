import type OpenAI from 'openai';
import * as api from '../tools/website_api';
import * as gmail from '../tools/gmail';

// ─── Tool Definitions (OpenAI function-calling schema) ────────────────────────

export const TOOL_DEFINITIONS: OpenAI.Chat.Completions.ChatCompletionTool[] = [
  {
    type: 'function',
    function: {
      name: 'get_doctors',
      description:
        'List all doctors in the clinic with their ID, name, specialties, and bio. ' +
        'Call this first so the patient can choose who to book with.',
      parameters: { type: 'object', properties: {}, required: [] },
    },
  },
  {
    type: 'function',
    function: {
      name: 'get_available_slots',
      description:
        'Get the next available 30-minute time slots for a specific doctor. ' +
        'Always call this before offering times to the patient.',
      parameters: {
        type: 'object',
        properties: {
          doctor_id: {
            type: 'number',
            description: 'The ID of the doctor (from get_doctors).',
          },
        },
        required: ['doctor_id'],
      },
    },
  },
  {
    type: 'function',
    function: {
      name: 'book_appointment',
      description:
        'Book an appointment with a doctor for a patient. ' +
        'Creates the patient account automatically if they are new. ' +
        'Returns an appointment_id — store it for potential reschedule or cancel.',
      parameters: {
        type: 'object',
        properties: {
          doctor_id: { type: 'number', description: 'Doctor ID.' },
          slot_id: { type: 'number', description: 'Slot ID chosen by the patient.' },
          patient_email: { type: 'string', description: "Patient's email address." },
          patient_name: { type: 'string', description: "Patient's full name." },
          reason: { type: 'string', description: 'Reason or topic for the visit.' },
          phone: { type: 'string', description: "Patient's phone number (optional)." },
        },
        required: ['doctor_id', 'slot_id', 'patient_email', 'patient_name'],
      },
    },
  },
  {
    type: 'function',
    function: {
      name: 'lookup_appointments',
      description:
        "Look up a patient's active (pending or confirmed) appointments by email. " +
        'Use this before rescheduling or cancelling to find the appointment_id.',
      parameters: {
        type: 'object',
        properties: {
          email: { type: 'string', description: "Patient's email address." },
        },
        required: ['email'],
      },
    },
  },
  {
    type: 'function',
    function: {
      name: 'reschedule_appointment',
      description:
        'Move an existing appointment to a new slot. ' +
        'Call get_available_slots first, then call this with the chosen new slot.',
      parameters: {
        type: 'object',
        properties: {
          appointment_id: { type: 'number', description: 'ID of the appointment to move.' },
          new_slot_id: { type: 'number', description: 'ID of the new slot.' },
        },
        required: ['appointment_id', 'new_slot_id'],
      },
    },
  },
  {
    type: 'function',
    function: {
      name: 'cancel_appointment',
      description: 'Cancel an appointment and free its slot.',
      parameters: {
        type: 'object',
        properties: {
          appointment_id: { type: 'number', description: 'ID of the appointment to cancel.' },
        },
        required: ['appointment_id'],
      },
    },
  },
  {
    type: 'function',
    function: {
      name: 'get_patient_log',
      description:
        "Retrieve a patient's full medical log: blood type, allergies, chronic conditions, " +
        'current medications, general notes, and full visit history with diagnoses, ' +
        'treatments, and prescriptions. Use this to answer any health-related questions ' +
        'the patient asks about their own record.',
      parameters: {
        type: 'object',
        properties: {
          email: { type: 'string', description: "Patient's email address." },
        },
        required: ['email'],
      },
    },
  },
  {
    type: 'function',
    function: {
      name: 'gmail_send',
      description: 'Send a confirmation or update email to the patient.',
      parameters: {
        type: 'object',
        properties: {
          to: { type: 'string', description: "Recipient's email address." },
          subject: { type: 'string', description: 'Email subject line.' },
          message: { type: 'string', description: 'Email body with booking details.' },
        },
        required: ['to', 'subject', 'message'],
      },
    },
  },
];

// ─── Tool Executor ─────────────────────────────────────────────────────────────

type ToolArgs = Record<string, unknown>;

export async function executeTool(name: string, args: ToolArgs): Promise<string> {
  try {
    switch (name) {
      case 'get_doctors': {
        const doctors = await api.getDoctors();
        return JSON.stringify(doctors);
      }

      case 'get_available_slots': {
        const slots = await api.getAvailableSlots(args.doctor_id as number);
        return JSON.stringify(slots);
      }

      case 'book_appointment': {
        const result = await api.bookAppointment({
          doctor_id: args.doctor_id as number,
          slot_id: args.slot_id as number,
          patient_email: args.patient_email as string,
          patient_name: args.patient_name as string,
          reason: args.reason as string | undefined,
          phone: args.phone as string | undefined,
        });
        return JSON.stringify(result);
      }

      case 'lookup_appointments': {
        const appts = await api.lookupAppointments(args.email as string);
        return JSON.stringify(appts);
      }

      case 'reschedule_appointment': {
        const result = await api.rescheduleAppointment(
          args.appointment_id as number,
          args.new_slot_id as number,
        );
        return JSON.stringify(result);
      }

      case 'cancel_appointment': {
        const result = await api.cancelAppointment(args.appointment_id as number);
        return JSON.stringify(result);
      }

      case 'get_patient_log': {
        const log = await api.getPatientLog(args.email as string);
        return JSON.stringify(log);
      }

      case 'gmail_send': {
        const result = await gmail.sendConfirmationEmail(
          args.to as string,
          args.subject as string,
          args.message as string,
        );
        return JSON.stringify(result);
      }

      default:
        return JSON.stringify({ error: `Unknown tool: ${name}` });
    }
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    return JSON.stringify({ error: message });
  }
}
