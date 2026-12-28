import { time } from "./types";

interface Props {
  now: number;
  at: number | null;
  events: number | null;
  playing: boolean;
  onScrub: (minute: number | null) => void;
  onPlay: () => void;
}

export default function Timeline({ now, at, events, playing, onScrub, onPlay }: Props) {
  const live = at === null;
  return (
    <div className={`timeline ${live ? "" : "past"}`}>
      <button onClick={onPlay}>{playing ? "Pause" : "Play the day"}</button>
      <div>
        <input type="range" min={0} max={Math.floor(now)} step={1} value={live ? Math.floor(now) : Math.floor(at)} aria-label="Rewind through the event log"
          onChange={(e) => onScrub(Number(e.target.value) >= Math.floor(now) ? null : Number(e.target.value))} />
        <p>
          <span>{time(0)}</span>
          <b>{live ? "Live" : `${time(at)}, rebuilt from ${events ?? "..."} logged events`}</b>
          <span>{time(now)}</span>
        </p>
      </div>
      <button className="golive" disabled={live} onClick={() => onScrub(null)}>Back to live</button>
    </div>
  );
}
