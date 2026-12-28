import { useCallback, useEffect, useState } from "react";
import Apron, { onStand } from "./Apron";
import Gantt from "./Gantt";
import Timeline from "./Timeline";
import { STATUS, TASK_NAMES, time, type BoardData, type History } from "./types";

export default function App() {
  const [board, setBoard] = useState<BoardData | null>(null);
  const [selected, setSelected] = useState("");
  const [message, setMessage] = useState("");
  const [offline, setOffline] = useState(false);
  const [at, setAt] = useState<number | null>(null);
  const [past, setPast] = useState<History | null>(null);
  const [playing, setPlaying] = useState(false);
  const now = board?.now ?? 0;

  useEffect(() => {
    if (at === null) return setPast(null);
    const abort = new AbortController();
    fetch(`/api/history?at=${at}`, { signal: abort.signal })
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then(setPast)
      .catch(() => !abort.signal.aborted && setMessage("Could not rebuild that moment"));
    return () => abort.abort();
  }, [at]);

  useEffect(() => {
    if (!playing) return;
    const timer = window.setInterval(() => setAt((m) => (m === null ? 0 : m + 2)), 350);
    return () => window.clearInterval(timer);
  }, [playing]);

  useEffect(() => {
    if (playing && at !== null && at >= now) {
      setPlaying(false);
      setAt(null);
    }
  }, [at, now, playing]);

  const refresh = useCallback(async () => {
    try {
      const response = await fetch("/api/board", { signal: AbortSignal.timeout(8000) });
      if (!response.ok) throw new Error();
      setBoard(await response.json());
      setOffline(false);
    } catch {
      setOffline(true);
    }
  }, []);

  useEffect(() => {
    refresh();
    const timer = window.setInterval(refresh, 1500);
    return () => window.clearInterval(timer);
  }, [refresh]);

  const send = async (path: string) => {
    const response = await fetch(path, { method: "POST" }).catch(() => null);
    const body = await response?.json().catch(() => null);
    if (!response?.ok) setMessage(body?.detail ?? "That did not go through");
    else setMessage("");
    await refresh();
    return response?.ok ? body : null;
  };

  const replay = async () => {
    const result = await send("/api/replay");
    if (result) setMessage(`Replayed ${result.events} events twice, out of order. ${result.match ? "State matches" : "State differs"} (${result.rebuilt}).`);
  };

  if (!board) return <p className="loading">{offline ? "Server unreachable" : "Loading the board"}</p>;

  // While rewound, everything on screen comes from the rebuilt state and actions are off.
  const rewound = at !== null && past !== null;
  const flights = rewound ? past.flights : board.flights;
  const clock = rewound ? past.at : board.now;
  const gates = [...new Set(flights.map((f) => f.gate))].sort();
  const present = gates.map((g) => onStand(flights, g, clock)).filter((f) => f !== undefined && f.arrival <= clock).map((f) => f!);
  const flight = flights.find((f) => f.number === selected && (!rewound || f.arrival <= clock + 10))
    ?? present.find((f) => f.status === "delayed" || f.status === "at_risk")
    ?? present[0]
    ?? flights[0];
  const count = (...s: string[]) => present.filter((f) => s.includes(f.status)).length;

  return (
    <>
      <header className="top">
        <h1>Turnaround<span>OS</span></h1>
        <dl>
          <div><dt>Station time</dt><dd>{time(clock)}</dd></div>
          <div><dt>On time</dt><dd>{count("on_time", "ready")}</dd></div>
          <div><dt>At risk</dt><dd className="amber">{count("at_risk")}</dd></div>
          <div><dt>Delayed</dt><dd className="red">{count("delayed")}</dd></div>
        </dl>
      </header>
      <div className="pipeline">
        <span className={offline ? "off" : ""}>{offline ? "Connection lost" : `Streaming from ${board.bus}`}</span>
        <span><b>{board.stats.processed}</b> events processed</span>
        <span><b>{board.stats.duplicates}</b> duplicates dropped</span>
        <span><b>{board.stats.late}</b> late updates reconciled</span>
        <button onClick={replay}>Replay event log</button>
      </div>
      {message && <p className="message" role="status">{message}</p>}
      <main>
        <div className="map">
          <Apron flights={flights} now={clock} selected={flight.number} onSelect={(n) => { setSelected(n); setMessage(""); }} />
          <Timeline now={board.now} at={at} events={rewound ? past.events_applied : null} playing={playing}
            onScrub={(m) => { setPlaying(false); setAt(m); }}
            onPlay={() => { if (!playing && at === null) setAt(0); setPlaying(!playing); }} />
        </div>
        <section className="detail" key={flight.number}>
          <header>
            <div>
              <h2>{flight.number} <span>{flight.route}, gate {flight.gate}</span></h2>
              <p>
                {flight.late_by > 0
                  ? `Departure slips ${Math.ceil(flight.late_by)} min. Critical path: ${flight.critical.map((t) => TASK_NAMES[t].toLowerCase()).join(", then ")}.`
                  : `Holding schedule. Critical path: ${flight.critical.map((t) => TASK_NAMES[t].toLowerCase()).join(", then ")}.`}
              </p>
            </div>
            <em className={flight.status}>{STATUS[flight.status]}</em>
          </header>
          <Gantt flight={flight} now={clock} locked={at !== null} onDelay={(task) => send(`/api/flights/${flight.number}/disrupt/${task}`)} />
          <h3>Recovery options</h3>
          {flight.applied.length > 0 && <p className="applied">In effect: {flight.applied.join(", ")}</p>}
          {at !== null ? (
            <p className="quiet">You are looking at the past. Go back to live to act.</p>
          ) : flight.options.length === 0 ? (
            <p className="quiet">No remaining action would move this departure.</p>
          ) : (
            <div className="options">
              {flight.options.slice(0, 3).map((o) => (
                <button key={o.plan} onClick={() => send(`/api/flights/${flight.number}/plans/${o.plan}`)}>
                  <strong>{o.saves}<small> min</small></strong>
                  <span>{o.label}</span>
                  <em>Apply</em>
                </button>
              ))}
            </div>
          )}
        </section>
      </main>
    </>
  );
}
