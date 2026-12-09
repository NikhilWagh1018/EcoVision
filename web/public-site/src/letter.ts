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

// ---- Escalation ladder -------------------------------------------------------------------------------------------
// Four steps, each unlocking after a number of days the spot has stayed open. The first is a call or WhatsApp message;
// the other three are letters. Nobody's email address is filled in: people take the current one from the office's own
// website, because addresses change and a wrong one would send a complaint nowhere.
export type StageId = "helpline" | "commissioner" | "state" | "mpcb";
export interface Stage {
  id: StageId; step: number; minDays: number; title: string; who: string; how: string;
  letter: boolean;
}
export const LADDER: Stage[] = [
  { id: "helpline", step: 1, minDays: 0, title: "Call or WhatsApp PMC", who: "PMC helpline and the ward office Health Inspector",
    how: "Quote the spot number and ask for a complaint number. Write the number down.", letter: false },
  { id: "commissioner", step: 2, minDays: 7, title: "Write to the Municipal Commissioner", who: "Municipal Commissioner, PMC, copy to the Additional Commissioner (Solid Waste Management)",
    how: "Send after 7 days without action. Attach the photo link and the complaint number from step 1.", letter: true },
  { id: "state", step: 3, minDays: 14, title: "Write to the state urban development authorities", who: "Divisional Commissioner, Pune, and the Urban Development Department, Maharashtra",
    how: "Send after 14 days. Say that the PMC Commissioner has already been written to, and give the date.", letter: true },
  { id: "mpcb", step: 4, minDays: 21, title: "Complain to the Pollution Control Board", who: "Maharashtra Pollution Control Board, Regional Officer, Pune",
    how: "Send after 21 days. Waste that is left uncleared falls under the Solid Waste Management Rules, 2016. This is not legal advice.", letter: true },
];

/** The step a spot that has been open this many days should be on now: the last one whose wait is over. */
export const currentStage = (days: number): Stage => [...LADDER].reverse().find((s) => days >= s.minDays) ?? LADDER[0];
export const daysToUnlock = (s: Stage, days: number) => Math.max(0, s.minDays - days);

const ADDRESS: Record<Exclude<StageId, "helpline">, string[]> = {
  commissioner: ["To,", `The Municipal Commissioner (${names.commissioner ?? "PMC"}),`, "Pune Municipal Corporation", "",
    `Copy: Additional Commissioner, Solid Waste Management (${names["addl-commissioner-swm"] ?? "PMC"}); Assistant Municipal Commissioner and Health Inspector of the ward office.`],
  state: ["To,", "The Divisional Commissioner, Pune Division,", "and", "The Principal Secretary, Urban Development Department, Government of Maharashtra", "",
    "Copy: Municipal Commissioner, Pune Municipal Corporation."],
  mpcb: ["To,", "The Regional Officer,", "Maharashtra Pollution Control Board, Pune", "",
    "Copy: Municipal Commissioner, Pune Municipal Corporation."],
};

const ASK: Record<Exclude<StageId, "helpline">, string> = {
  commissioner: "Please arrange for the spot to be cleared and for the cause of the repeated dumping to be addressed. Kindly share the complaint number and the date by which the work will be done.",
  state: "The Pune Municipal Corporation has not cleared this spot despite the complaint above. I request that you direct the corporation to clear it and report back on the action taken.",
  mpcb: "Uncleared waste on a public place is a failure to manage solid waste as the Solid Waste Management Rules, 2016 require of a local body. I request that the Board inspect the spot and take action against the responsible authority as the law allows.",
};

/** A letter for one step. `filedOn` are the dates (free text, e.g. "3 Dec 2026") the person already used for earlier steps. */
export function stageLetter(stage: Stage, s: LetterSpot, days: number, link: string, filedOn: Partial<Record<StageId, string>> = {}): { subject: string; body: string } | null {
  if (stage.id === "helpline") return null;
  const where = s.ward ? `, ${s.ward}` : "";
  const history = LADDER.filter((x) => x.step < stage.step).map((x) =>
    x.id === "helpline" ? `- Called or messaged the PMC helpline${filedOn.helpline ? ` on ${filedOn.helpline}` : ""}. Complaint number: [complaint number]`
      : `- Wrote to: ${x.who}${filedOn[x.id] ? ` on ${filedOn[x.id]}` : ""}`);
  return {
    subject: `Garbage spot ${s.id}${where}, Pune: unresolved for ${days} days${stage.step > 2 ? " (escalation)" : ""}`,
    body: [
      ...ADDRESS[stage.id], "",
      `Subject: Garbage spot ${s.id}${where} has been open for ${days} days`, "",
      "Sir/Madam,", "",
      `I am writing to report an uncleared garbage spot${s.ward ? ` in ${s.ward}` : ""}, Pune. It was first reported on EcoVision Pune and has stayed unresolved for ${days} days.`, "",
      `Location: ${mapLink(s)}`, `Photos and history: ${link}`, "",
      ...(history.length ? ["What I have already done:", ...history, ""] : []),
      ASK[stage.id], "",
      "Yours faithfully,", "[Your name and phone number]",
    ].join("\n"),
  };
}
