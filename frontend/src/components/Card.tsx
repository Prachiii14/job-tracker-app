import { useSortable } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import type { Application } from "../types";

export function formatDay(iso: string): string {
  return new Date(`${iso}T00:00:00`).toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

/** The visual card, also used inside the drag overlay. */
export function CardBody({ app }: { app: Application }) {
  return (
    <>
      <div className="card-company">{app.company}</div>
      <div className="card-role">{app.role}</div>
      {(app.location || app.salary) && (
        <div className="card-meta">{[app.location, app.salary].filter(Boolean).join(" · ")}</div>
      )}
      {app.reminder_date && app.reminder_state && (
        <span className={`badge ${app.reminder_state}`}>
          {app.reminder_state === "overdue" ? "Overdue" : app.reminder_state === "today" ? "Today" : "Follow up"}
          {" · "}
          {formatDay(app.reminder_date)}
        </span>
      )}
    </>
  );
}

interface CardProps {
  app: Application;
  onOpen: (app: Application) => void;
}

export default function Card({ app, onOpen }: CardProps) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({ id: app.id });
  return (
    <div
      ref={setNodeRef}
      className={`card${isDragging ? " dragging" : ""}`}
      style={{ transform: CSS.Transform.toString(transform), transition }}
      onClick={() => onOpen(app)}
      {...attributes}
      {...listeners}
    >
      <CardBody app={app} />
      {/* A real button so keyboard users can open a card (Space/Enter on the card itself starts a drag). */}
      <button
        type="button"
        className="card-edit"
        aria-label={`Edit ${app.company} - ${app.role}`}
        onPointerDown={(e) => e.stopPropagation()}
        onKeyDown={(e) => e.stopPropagation()}
        onClick={(e) => {
          e.stopPropagation();
          onOpen(app);
        }}
      >
        Edit
      </button>
    </div>
  );
}
