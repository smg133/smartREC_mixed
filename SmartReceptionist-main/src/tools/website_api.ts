/**
 * HTTP client for the SmartRecep website backend.
 * All appointment and patient-log operations go through these functions.
 * Google Calendar and Google Sheets are no longer used.
 */

import { config } from '../config';

// ─── Types ────────────────────────────────────────────────────────────────────

export interface Doctor {
  id: number;
  name: string;
  email: string;
  specialties: string[];
  bio: string;
}

export interface Slot {
  id: number;
  start: string; // ISO 8601
  end: string;   // ISO 8601
}

export interface Appointment {
  id: number;
  doctor_id: number;
  doctor_name: string;
  status: string;
  reason: string;
  slot_start: string | null;
  slot_end: string | null;
}

export interface BookResult {
  ok: boolean;
  appointment_id: number;
  patient_id: number;
  status: string;
  slot_start: string;
  slot_end: string;
}

export interface PatientLog {
  blood_type: string;
  allergies: string;
  chronic_conditions: string;
  current_medications: string;
  general_notes: string;
}

export interface VisitEntry {
  visit_date: string;
  doctor: string;
  diagnosis: string;
  treatment: string;
  prescription: string;
  follow_up_notes: string;
}

export interface PatientLogResponse {
  log: PatientLog | null;
  visits: VisitEntry[];
}

// ─── Internal helper ─────────────────────────────────────────────────────────

async function apiRequest<T>(
  method: string,
  path: string,
  body?: unknown,
  params?: Record<string, string>,
): Promise<T> {
  const url = new URL(`${config.website.apiUrl}${path}`);
  if (params) {
    for (const [k, v] of Object.entries(params)) {
      url.searchParams.set(k, v);
    }
  }

  const res = await fetch(url.toString(), {
    method,
    headers: {
      'Authorization': `Bearer ${config.website.apiToken}`,
      'Content-Type': 'application/json',
    },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  const json = await res.json() as T & { error?: string };

  if (!res.ok) {
    const msg = (json as { error?: string }).error ?? `HTTP ${res.status}`;
    throw new Error(msg);
  }

  return json;
}

// ─── Public API ───────────────────────────────────────────────────────────────

/** List all doctors in the clinic. */
export async function getDoctors(): Promise<Doctor[]> {
  const data = await apiRequest<{ doctors: Doctor[] }>('GET', '/api/agent/doctors/');
  return data.doctors;
}

/**
 * Get available (unbooked, future) slots for a doctor.
 * Also triggers auto-generation of slots for the next 10 days.
 */
export async function getAvailableSlots(doctorId: number): Promise<Slot[]> {
  const data = await apiRequest<{ slots: Slot[] }>(
    'GET',
    '/api/agent/slots/',
    undefined,
    { doctor_id: String(doctorId) },
  );
  return data.slots;
}

/**
 * Book an appointment.
 * Creates the patient account automatically if no account exists for that email.
 * Returns the new appointment_id — store this in session for reschedule/cancel.
 */
export async function bookAppointment(params: {
  doctor_id: number;
  slot_id: number;
  patient_email: string;
  patient_name: string;
  reason?: string;
  phone?: string;
}): Promise<BookResult> {
  return apiRequest<BookResult>('POST', '/api/agent/book/', params);
}

/**
 * Move an existing appointment to a different slot.
 */
export async function rescheduleAppointment(
  appointmentId: number,
  newSlotId: number,
): Promise<{ ok: boolean; new_slot_start: string; new_slot_end: string }> {
  return apiRequest(
    'PATCH',
    `/api/agent/appointments/${appointmentId}/reschedule/`,
    { slot_id: newSlotId },
  );
}

/**
 * Cancel an appointment.
 */
export async function cancelAppointment(
  appointmentId: number,
): Promise<{ ok: boolean }> {
  return apiRequest('PATCH', `/api/agent/appointments/${appointmentId}/cancel/`);
}

/**
 * Look up active appointments for a patient by email.
 */
export async function lookupAppointments(email: string): Promise<Appointment[]> {
  const data = await apiRequest<{ appointments: Appointment[] }>(
    'GET',
    '/api/agent/appointments/',
    undefined,
    { email },
  );
  return data.appointments;
}

/**
 * Fetch a patient's medical log and full visit history.
 * Used by the AI agent to answer health questions on WhatsApp.
 */
export async function getPatientLog(email: string): Promise<PatientLogResponse> {
  return apiRequest<PatientLogResponse>(
    'GET',
    '/api/agent/patient-log/',
    undefined,
    { email },
  );
}
