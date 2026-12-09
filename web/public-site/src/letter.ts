// Text for the "formal complaint letter" and the "escalate" message. Plain text on purpose: people paste it into
// email or WhatsApp, and edit it before sending.
import { LEADERS } from "./data/pmc2026";

export interface LetterSpot { id: number; ward: string | null; lat: number; lon: number }

const names = Object.fromEntries(LEADERS.map((l) => [l.id, l.name]));
const mapLink = (s: LetterSpot) => `https://www.google.com/maps?q=${s.lat},${s.lon}`;

export function complaintLetter(s: LetterSpot, days: number, link: string): { subject: string; body: string } {
  const where = s.ward ? `, ${s.ward}` : "";
  return {
    subject: `Garbage spot ${s.id}${where}, Pune: unresolved for ${days} days`,
    body: [
      `To,`,
      `The Municipal Commissioner (${names.commissioner ?? "PMC"}),`,
      `Pune Municipal Corporation`,
      ``,
      `Copy: Additional Commissioner, Solid Waste Management; Assistant Municipal Commissioner and Health Inspector of the ward office; the corporators of the prabhag.`,
      ``,
      `Subject: Garbage spot ${s.id}${where} has been open for ${days} days`,
      ``,
      `Sir/Madam,`,
      ``,
      `I am writing to report an uncleared garbage spot${s.ward ? ` in ${s.ward}` : ""}, Pune. It was first reported on EcoVision Pune and has stayed unresolved for ${days} days.`,
      ``,
      `Location: ${mapLink(s)}`,
      `Photos and history: ${link}`,
      ``,
      `Please arrange for the spot to be cleared and for the cause of the repeated dumping to be addressed. Kindly share the complaint number and the date by which the work will be done.`,
      ``,
      `Yours faithfully,`,
      `[Your name and phone number]`,
    ].join("\n"),
  };
}

export function escalationText(s: LetterSpot, days: number, link: string): string {
  return `Escalation: garbage spot ${s.id}${s.ward ? ` in ${s.ward}` : ""}, Pune, still not cleared after ${days} days. Please escalate to the Health Inspector, Assistant Commissioner and Solid Waste Management. Location: ${mapLink(s)} Details: ${link}`;
}
