import { TASK_NAMES, time, type Flight } from "./types";

const COLS = 4;
const CELL_W = 250;
const CELL_H = 250;

/** Each ground task has a vehicle with its own parking spot and working position by the aircraft. */
const VEHICLES: { task: string; label: string; color: string; park: [number, number]; work: [number, number] }[] = [
  { task: "fueling", label: "Fuel", color: "#e07a5f", park: [6, 196], work: [50, 122] },
  { task: "catering", label: "Catering", color: "#81b29a", park: [204, 196], work: [147, 72] },
  { task: "cleaning", label: "Cleaning", color: "#a9c6ea", park: [204, 168], work: [147, 110] },
  { task: "unload_bags", label: "Bags off", color: "#c9ada7", park: [6, 168], work: [58, 160] },
  { task: "load_bags", label: "Bags on", color: "#d4ac4a", park: [105, 214], work: [142, 160] },
  { task: "crew_ready", label: "Crew", color: "#e8e6df", park: [6, 140], work: [62, 62] },
];

function Plane({ status }: { status: string }) {
  return (
    <path
      className={`plane ${status}`}
      d="M125 40c8 0 11 14 11 26v34l72 42v13l-72-20v42l22 17v10l-33-9-33 9v-10l22-17v-42l-72 20v-13l72-42V66c0-12 3-26 11-26z"
    />
  );
}

function Stand({ gate, flight, now, selected, onSelect }: { gate: string; flight?: Flight; now: number; selected: boolean; onSelect: () => void }) {
  const next = flight && flight.arrival > now;
  const here = flight && !next;
  return (
    <g className={`stand ${selected ? "picked" : ""} ${here ? flight.status : "empty"}`} onClick={flight && onSelect} role={flight && "button"} tabIndex={flight ? 0 : undefined}
      onKeyDown={(e) => e.key === "Enter" && flight && onSelect()} aria-label={flight ? `Gate ${gate}, flight ${flight.number}` : `Gate ${gate}, empty`}>
      <rect className="pad" x="4" y="4" width={CELL_W - 8} height={CELL_H - 8} rx="8" />
      <path className="lead" d="M125 4V235" />
      <text className="gate" x="16" y="30">{gate}</text>
      {flight && (
        <>
          <text className="flight" x={CELL_W - 16} y="28">{flight.number}</text>
          <text className="meta" x={CELL_W - 16} y="46">{next ? `lands ${time(flight.arrival)}` : `${flight.route} ${time(flight.predicted)}`}</text>
        </>
      )}
      {here && (
        <>
          <Plane status={flight.status} />
          <g className={`bridge ${flight.tasks.deboarding.status === "active" || flight.tasks.boarding.status === "active" ? "docked" : ""}`}>
            <rect x="14" y="66" width="34" height="13" rx="3" />
            <rect className="arm" x="40" y="68" width="73" height="9" rx="2" />
          </g>
          {VEHICLES.map((v) => {
            const task = flight.tasks[v.task];
            const working = task.status === "active";
            const [x, y] = working ? v.work : v.park;
            return (
              <g key={v.task} className={`vehicle ${task.status} ${flight.critical.includes(v.task) && working ? "critical" : ""}`} style={{ transform: `translate(${x}px, ${y}px)` }}>
                <title>{`${TASK_NAMES[v.task]}: ${task.status}${task.delay ? `, delayed ${task.delay} min` : ""}`}</title>
                <rect width="40" height="22" rx="4" fill={v.color} />
                <rect className="cab" x="29" y="4" width="8" height="14" rx="2" />
                {task.delay > 0 && working && <text className="warn" x="20" y="-4">+{task.delay}m</text>}
              </g>
            );
          })}
        </>
      )}
    </g>
  );
}

/** A flight holds its stand from 10 minutes before landing until it has left. */
export function onStand(flights: Flight[], gate: string, now: number) {
  return flights
    .filter((f) => f.gate === gate && f.arrival - 10 <= now && !(f.status === "ready" && now >= f.predicted))
    .sort((a, b) => a.arrival - b.arrival)[0];
}

export default function Apron({ flights, now, selected, onSelect }: { flights: Flight[]; now: number; selected: string; onSelect: (n: string) => void }) {
  const gates = [...new Set(flights.map((f) => f.gate))].sort();
  return (
    <div className="apron">
      <svg viewBox={`0 0 ${COLS * CELL_W} ${Math.ceil(gates.length / COLS) * CELL_H}`} aria-label="Gate map">
        {gates.map((gate, i) => {
          const flight = onStand(flights, gate, now);
          return (
            <g key={gate} transform={`translate(${(i % COLS) * CELL_W},${Math.floor(i / COLS) * CELL_H})`}>
              <Stand gate={gate} flight={flight} now={now} selected={flight?.number === selected} onSelect={() => flight && onSelect(flight.number)} />
            </g>
          );
        })}
      </svg>
      <ul className="key">
        {VEHICLES.map((v) => <li key={v.task}><i style={{ background: v.color }} />{v.label}</li>)}
      </ul>
    </div>
  );
}
