import { TASK_NAMES, time, type Flight } from "./types";

export default function Gantt({ flight, now, locked, onDelay }: { flight: Flight; now: number; locked: boolean; onDelay: (task: string) => void }) {
  const from = flight.arrival;
  const to = Math.max(flight.predicted, flight.departure, ...Object.values(flight.tasks).map((t) => t.end)) + 4;
  const at = (minute: number) => `${(Math.min(Math.max(minute - from, 0), to - from) / (to - from)) * 100}%`;

  return (
    <div className="gantt">
      {Object.entries(flight.tasks).map(([name, task]) => (
        <div key={name} className={`row ${flight.critical.includes(name) ? "critical" : ""}`}>
          <span className="label">{TASK_NAMES[name]}</span>
          <div className="track">
            <div className={`bar ${task.status}`} style={{ left: at(task.start), width: `calc(${at(task.end)} - ${at(task.start)})` }} title={`${time(task.start)} to ${time(task.end)}`}>
              {Math.round(task.end - task.start)}m
            </div>
            <i className="std" style={{ left: at(flight.departure) }} />
            {now > from && now < to && <i className="now" style={{ left: at(now) }} />}
          </div>
          <button disabled={locked || task.status === "done"} onClick={() => onDelay(name)} aria-label={`Delay ${TASK_NAMES[name]} by 10 minutes`}>
            {task.delay ? `+${task.delay}m` : "Delay"}
          </button>
        </div>
      ))}
      <div className="scale">
        <span>Arrives {time(flight.arrival)}</span>
        <span className="key"><i className="std" />Scheduled departure {time(flight.departure)}</span>
        <span className="key"><i className="now" />Now</span>
      </div>
    </div>
  );
}
