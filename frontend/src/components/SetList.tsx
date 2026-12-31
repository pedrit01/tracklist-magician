import { Link } from "react-router";

import { type ArchivedSet, isActive } from "../api/types";
import { PLATFORM_NAMES, STATUS_NAMES, count, formatDate, formatDuration, formatTime, songText } from "../format";

/** Sesiones guardadas con su resultado, y las canciones que coinciden si vienen de una búsqueda. */
export function SetList({ sets, heading: Heading }: { sets: ArchivedSet[]; heading: "h2" | "h3" }) {
  return (
    <ul className="sets">
      {sets.map((set) => (
        <li key={set.id}>
          <Thumbnail url={set.thumbnail_url} />
          <div className="set-text">
            <Heading><Link to={`/sesiones/${set.id}`}>{set.title}</Link></Heading>
            <p>{[set.channel, PLATFORM_NAMES[set.platform], formatDuration(set.duration)].filter(Boolean).join(", ")}</p>
            {set.error_message && <p>{set.error_message}.</p>}
            {set.matches.length > 0 && (
              <ul className="matches">
                {set.matches.slice(0, 3).map((song) => (
                  <li key={song.entry_id}><span className="time">{formatTime(song.position)}</span> {songText(song)}</li>
                ))}
                {set.matches.length > 3 && <li>Y {count(set.matches.length - 3, "canción más", "canciones más")}</li>}
              </ul>
            )}
          </div>
          <div className="set-result">
            {set.status !== "completed" && (
              <p className={isActive(set.status) ? "status-active" : "status-stopped"}>{STATUS_NAMES[set.status]}</p>
            )}
            {set.analyzed_percent !== null && (
              <p>
                {count(set.track_count, "canción", "canciones")}, {set.analyzed_percent < 100
                  ? `${set.analyzed_percent} % analizado` : `${set.identified_percent} % identificado`}
              </p>
            )}
            <p>{formatDate(set.analyzed_at)}</p>
          </div>
        </li>
      ))}
    </ul>
  );
}

export function Thumbnail({ url }: { url: string | null }) {
  return url
    ? <img className="thumbnail" src={url} alt="" loading="lazy" />
    : <div className="thumbnail" aria-hidden="true" />;
}
