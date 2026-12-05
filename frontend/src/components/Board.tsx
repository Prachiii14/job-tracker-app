import { useMemo, useState } from "react";
import {
  DndContext,
  DragOverlay,
  PointerSensor,
  KeyboardSensor,
  closestCorners,
  useDroppable,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import type { DragEndEvent, DragStartEvent, DragOverEvent } from "@dnd-kit/core";
import { SortableContext, sortableKeyboardCoordinates, verticalListSortingStrategy } from "@dnd-kit/sortable";
import { api } from "../api";
import Card, { CardBody } from "./Card";
import { STATUSES, STATUS_LABELS } from "../types";
import type { Application, Status } from "../types";

interface Props {
  apps: Application[];
  filter?: (a: Application) => boolean;
  onOpen: (app: Application) => void;
  onAdd: (status: Status) => void;
  onReload: () => Promise<void>;
  onError: (message: string) => void;
}

const colId = (s: Status) => `col-${s}`;

function Column({
  status,
  items,
  total,
  over,
  onOpen,
  onAdd,
}: {
  status: Status;
  items: Application[];
  total: number;
  over: boolean;
  onOpen: (a: Application) => void;
  onAdd: (s: Status) => void;
}) {
  const { setNodeRef } = useDroppable({ id: colId(status) });
  return (
    <section className={`column${over ? " over" : ""}`} aria-label={STATUS_LABELS[status]}>
      <div className="column-head">
        <h2>
          {STATUS_LABELS[status]}
          <span className="count">{items.length === total ? total : `${items.length}/${total}`}</span>
        </h2>
        <button type="button" onClick={() => onAdd(status)} aria-label={`Add to ${STATUS_LABELS[status]}`}>
          +
        </button>
      </div>
      <div ref={setNodeRef} className="column-body">
        <SortableContext items={items.map((a) => a.id)} strategy={verticalListSortingStrategy}>
          {items.map((a) => (
            <Card key={a.id} app={a} onOpen={onOpen} />
          ))}
        </SortableContext>
        {items.length === 0 && <p className="empty">Nothing here</p>}
      </div>
    </section>
  );
}

export default function Board({ apps, filter, onOpen, onAdd, onReload, onError }: Props) {
  const [activeId, setActiveId] = useState<number | null>(null);
  const [overStatus, setOverStatus] = useState<Status | null>(null);

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );

  // Full columns (used for drop positions) and the filtered view (what is shown).
  const columns = useMemo(() => {
    const out = {} as Record<Status, Application[]>;
    for (const s of STATUSES) out[s] = [];
    for (const a of apps) (out[a.status] ?? out.wishlist).push(a);
    for (const s of STATUSES) out[s].sort((x, y) => x.position - y.position || x.id - y.id);
    return out;
  }, [apps]);

  const active = activeId === null ? null : (apps.find((a) => a.id === activeId) ?? null);

  function statusOf(id: string | number): Status | null {
    if (typeof id === "string" && id.startsWith("col-")) {
      const s = id.slice(4) as Status;
      return STATUSES.includes(s) ? s : null;
    }
    return apps.find((a) => a.id === id)?.status ?? null;
  }

  function onDragStart(e: DragStartEvent) {
    setActiveId(Number(e.active.id));
  }

  function onDragOver(e: DragOverEvent) {
    setOverStatus(e.over ? statusOf(e.over.id) : null);
  }

  async function onDragEnd(e: DragEndEvent) {
    setActiveId(null);
    setOverStatus(null);
    const { active: a, over } = e;
    if (!over) return;
    const moving = apps.find((x) => x.id === a.id);
    const target = statusOf(over.id);
    if (!moving || !target) return;

    const column = columns[target];
    let position: number;
    if (typeof over.id === "string") {
      position = column.filter((x) => x.id !== moving.id).length; // dropped on the column: put it last
    } else {
      if (over.id === moving.id) return;
      position = Math.max(0, column.findIndex((x) => x.id === over.id));
    }
    if (target === moving.status && column[position]?.id === moving.id) return;

    try {
      await api.move(moving.id, target, position);
      await onReload();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not move the card");
      await onReload();
    }
  }

  const shown = filter ? apps.filter(filter).length : apps.length;

  return (
    <>
      {filter && (
        <p className="muted filter-note">
          Showing {shown} of {apps.length} applications. Clear the search or filter to drag cards into an exact spot.
        </p>
      )}
      <DndContext
        sensors={sensors}
        collisionDetection={closestCorners}
        onDragStart={onDragStart}
        onDragOver={onDragOver}
        onDragEnd={(e) => void onDragEnd(e)}
        onDragCancel={() => {
          setActiveId(null);
          setOverStatus(null);
        }}
      >
        <div className="board">
          {STATUSES.map((s) => (
            <Column
              key={s}
              status={s}
              items={filter ? columns[s].filter(filter) : columns[s]}
              total={columns[s].length}
              over={overStatus === s && active !== null && active.status !== s}
              onOpen={onOpen}
              onAdd={onAdd}
            />
          ))}
        </div>
        <DragOverlay>
          {active ? (
            <div className="card overlay">
              <CardBody app={active} />
            </div>
          ) : null}
        </DragOverlay>
      </DndContext>
    </>
  );
}