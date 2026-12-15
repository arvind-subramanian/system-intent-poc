import type { IntentEntity, IntentRelation } from "../api";

type Props = {
  entity: IntentEntity | null;
  relations: IntentRelation[];
  onOpenElementPrompts?: () => void;
};

export default function EntityDetail({
  entity,
  relations,
  onOpenElementPrompts,
}: Props) {
  if (!entity) {
    return (
      <aside className="detail-pane">
        <p className="empty">Select a node to inspect its accepted intent.</p>
      </aside>
    );
  }

  return (
    <aside className="detail-pane">
      <div className="key">{entity.entity_key}</div>
      <h2>{entity.title}</h2>
      <div className="type">{entity.entity_type}</div>
      <p className="meta">status: {entity.status}</p>
      <p className="canonical">{entity.canonical_text}</p>

      <h3>Attributes</h3>
      <pre>{JSON.stringify(entity.attributes ?? {}, null, 2)}</pre>

      <h3>Incident relations</h3>
      {relations.length === 0 ? (
        <p className="empty">No incident relations.</p>
      ) : (
        <ul className="relations">
          {relations.map((relation) => (
            <li key={relation.relation_key}>
              <code>{relation.source_entity_key}</code>{" "}
              <strong>{relation.relation_type}</strong>{" "}
              <code>{relation.target_entity_key}</code>
            </li>
          ))}
        </ul>
      )}

      {entity.entity_type === "SystemElement" && onOpenElementPrompts ? (
        <button
          type="button"
          className="legend-open-btn"
          onClick={onOpenElementPrompts}
        >
          Prompts for this element
        </button>
      ) : null}
    </aside>
  );
}
