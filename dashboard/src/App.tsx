import { useCallback, useEffect, useState } from "react";
import Gantt from "./Gantt";
import { STATUS, TASK_NAMES, time, type BoardData } from "./types";

export default function App() {
  const [board, setBoard] = useState<BoardData | null>(null);
  const [selected, setSelected] = useState("");
  const [message, setMessage] = useState("");
  const [offline, setOffline] = useState(false);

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

  const flight = board.flights.find((f) => f.number === selected)
    ?? board.flights.find((f) => f.status === "delayed" || f.status === "at_risk")
    ?? board.flights.find((f) => f.status === "on_time")
    ?? board.flights[0];
  const count = (...s: string[]) => board.flights.filter((f) => s.includes(f.status)).length;

  return (
    <>
      <header className="top">
        <h1>Turnaround<span>OS</span></h1>
        <dl>
          <div><dt>Station time</dt><dd>{time(board.now)}</dd></div>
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
        <section className="board" aria-label="Departures">
          <div className="head"><span>Flight</span><span>Route</span><span>Gate</span><span>Sched</span><span>Est</span><span>Status</span></div>
          {board.flights.map((f) => (
            <button key={f.number} className={f.number === flight.number ? "on" : ""} onClick={() => { setSelected(f.number); setMessage(""); }}>
              <b>{f.number}</b>
              <span>{f.route}</span>
              <span>{f.gate}</span>
              <span>{time(f.departure)}</span>
              <span className={f.late_by > 0 ? "slip" : ""}>{time(f.predicted)}</span>
              <em className={f.status}>{STATUS[f.status]}</em>
            </button>
          ))}
        </section>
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
          <Gantt flight={flight} now={board.now} onDelay={(task) => send(`/api/flights/${flight.number}/disrupt/${task}`)} />
          <h3>Recovery options</h3>
          {flight.applied.length > 0 && <p className="applied">In effect: {flight.applied.join(", ")}</p>}
          {flight.options.length === 0 ? (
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
