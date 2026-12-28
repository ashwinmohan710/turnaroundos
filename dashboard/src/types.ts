export interface Task { start: number; end: number; status: "done" | "active" | "waiting"; delay: number }
export interface Flight {
  number: string;
  route: string;
  gate: string;
  arrival: number;
  departure: number;
  predicted: number;
  late_by: number;
  status: "inbound" | "ready" | "on_time" | "at_risk" | "delayed";
  tasks: Record<string, Task>;
  critical: string[];
  options: { plan: string; label: string; saves: number }[];
  applied: string[];
}
export interface BoardData {
  now: number;
  bus: string;
  stats: { processed: number; duplicates: number; late: number };
  flights: Flight[];
}

export interface History { at: number; now: number; events_applied: number; flights: Flight[] }

export const TASK_NAMES: Record<string, string> = {
  deboarding: "Deboarding",
  unload_bags: "Unload bags",
  cleaning: "Cleaning",
  catering: "Catering",
  fueling: "Fueling",
  crew_ready: "Crew ready",
  load_bags: "Load bags",
  boarding: "Boarding",
};
export const STATUS = { inbound: "Inbound", ready: "Ready", on_time: "On time", at_risk: "At risk", delayed: "Delayed" };

/** The simulated day starts at 06:00. */
export const time = (minute: number) => {
  const total = 360 + Math.round(minute);
  return `${String(Math.floor(total / 60) % 24).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
};
