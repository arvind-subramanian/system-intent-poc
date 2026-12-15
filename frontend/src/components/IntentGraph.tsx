import { useEffect, useMemo, useState } from "react";
import {
  Background,
  Controls,
  Handle,
  MarkerType,
  Panel,
  Position,
  ReactFlow,
  useEdgesState,
  useNodesState,
  useReactFlow,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";

import type { IntentEntity, IntentRelation } from "../api";
import {
  COLUMN_WIDTH,
  LANE_HEADERS,
  RELATION_STYLES,
  ROW_HEIGHT,
  SUBGROUP_GAP,
  TYPE_COLORS,
  TYPE_COLUMNS,
  TYPE_ROW_ORDER,
  laneForEntityType,
} from "../graphMeta";
import type { LaneExtent } from "../proposalExtent";
import { extentSummary } from "../proposalExtent";

type IntentNodeData = {
  entity: IntentEntity;
  selected: boolean;
  operated: boolean;
  impacted: boolean;
  validationFail: boolean;
  dimmed: boolean;
  focused: boolean;
};

function IntentNode({ data }: NodeProps) {
  const nodeData = data as IntentNodeData;
  const color = TYPE_COLORS[nodeData.entity.entity_type] ?? "var(--ink)";
  const classes = [
    "intent-node",
    nodeData.selected ? "selected" : "",
    nodeData.operated ? "operated" : "",
    nodeData.impacted ? "impacted" : "",
    nodeData.validationFail ? "validation-fail-node" : "",
    nodeData.dimmed ? "dimmed" : "",
    nodeData.focused ? "focused" : "",
  ]
    .filter(Boolean)
    .join(" ");
  return (
    <div className={classes} style={{ color }}>
      <Handle type="target" position={Position.Left} />
      <div className="node-type-chip">{nodeData.entity.entity_type}</div>
      <div className="node-key">{nodeData.entity.entity_key}</div>
      <div className="node-title">{nodeData.entity.title}</div>
      <Handle type="source" position={Position.Right} />
    </div>
  );
}

const nodeTypes = { intent: IntentNode };

type Props = {
  entities: IntentEntity[];
  relations: IntentRelation[];
  selectedKey: string | null;
  operatedKeys?: string[];
  impactedKeys?: string[];
  validationFailKeys?: string[];
  extentByLane?: LaneExtent[];
  /** Default on when a proposal awaits review. */
  impactDiffDefault?: boolean;
  onSelect: (entityKey: string | null) => void;
  expanded?: boolean;
  onExpand?: () => void;
  onCollapse?: () => void;
};

/** Fit the viewport when entering inspect mode (must render inside ReactFlow). */
function FitViewOnExpand({ expanded }: { expanded: boolean }) {
  const { fitView } = useReactFlow();
  useEffect(() => {
    if (!expanded) return;
    const id = window.setTimeout(() => {
      void fitView({ padding: 0.12, duration: 200 });
    }, 50);
    return () => window.clearTimeout(id);
  }, [expanded, fitView]);
  return null;
}

function sortForLayout(entities: IntentEntity[]): IntentEntity[] {
  return [...entities].sort((a, b) => {
    const colA = TYPE_COLUMNS[a.entity_type] ?? 2;
    const colB = TYPE_COLUMNS[b.entity_type] ?? 2;
    if (colA !== colB) return colA - colB;
    const orderA = TYPE_ROW_ORDER[a.entity_type] ?? 0;
    const orderB = TYPE_ROW_ORDER[b.entity_type] ?? 0;
    if (orderA !== orderB) return orderA - orderB;
    return a.entity_key.localeCompare(b.entity_key);
  });
}

function buildPositions(entities: IntentEntity[]): Map<string, { x: number; y: number }> {
  const sorted = sortForLayout(entities);
  const positions = new Map<string, { x: number; y: number }>();
  const counters: Record<number, number> = {};
  const lastSubgroup: Record<number, number | undefined> = {};

  for (const entity of sorted) {
    const column = TYPE_COLUMNS[entity.entity_type] ?? 2;
    const subgroup = TYPE_ROW_ORDER[entity.entity_type] ?? 0;
    let row = counters[column] ?? 0;
    if (
      lastSubgroup[column] !== undefined &&
      lastSubgroup[column] !== subgroup &&
      row > 0
    ) {
      row += 0;
    }
    lastSubgroup[column] = subgroup;
    positions.set(entity.entity_key, {
      x: column * COLUMN_WIDTH,
      y: row * ROW_HEIGHT + subgroup * SUBGROUP_GAP,
    });
    counters[column] = row + 1;
  }
  return positions;
}

function neighborhood(
  selectedKey: string | null,
  relations: IntentRelation[],
): { nodes: Set<string>; edges: Set<string> } {
  if (!selectedKey) {
    return { nodes: new Set(), edges: new Set() };
  }
  const nodes = new Set<string>([selectedKey]);
  const edges = new Set<string>();
  for (const relation of relations) {
    if (
      relation.source_entity_key === selectedKey ||
      relation.target_entity_key === selectedKey
    ) {
      edges.add(relation.relation_key);
      nodes.add(relation.source_entity_key);
      nodes.add(relation.target_entity_key);
    }
  }
  return { nodes, edges };
}

function laneNeighborhood(
  focusedLane: number | null,
  entities: IntentEntity[],
  relations: IntentRelation[],
): { nodes: Set<string>; edges: Set<string> } {
  if (focusedLane === null) {
    return { nodes: new Set(), edges: new Set() };
  }
  const nodes = new Set(
    entities
      .filter((e) => laneForEntityType(e.entity_type) === focusedLane)
      .map((e) => e.entity_key),
  );
  const edges = new Set<string>();
  for (const relation of relations) {
    if (
      nodes.has(relation.source_entity_key) &&
      nodes.has(relation.target_entity_key)
    ) {
      edges.add(relation.relation_key);
    }
  }
  return { nodes, edges };
}

function buildNodes(
  entities: IntentEntity[],
  positions: Map<string, { x: number; y: number }>,
  selectedKey: string | null,
  operatedKeys: Set<string>,
  impactedKeys: Set<string>,
  validationFailKeys: Set<string>,
  touchKeys: Set<string>,
  focusNodes: Set<string>,
  focusing: boolean,
  impactDiff: boolean,
  preservePositions?: Map<string, { x: number; y: number }>,
): Node[] {
  return entities.map((entity) => {
    const laidOut = positions.get(entity.entity_key) ?? { x: 0, y: 0 };
    const position = preservePositions?.get(entity.entity_key) ?? laidOut;
    const inFocus = !focusing || focusNodes.has(entity.entity_key);
    const touched = touchKeys.has(entity.entity_key);
    const dimmedByFocus = focusing && !inFocus;
    const dimmedByDiff = impactDiff && touchKeys.size > 0 && !touched;
    return {
      id: entity.entity_key,
      type: "intent",
      position,
      data: {
        entity,
        selected: selectedKey === entity.entity_key,
        operated: operatedKeys.has(entity.entity_key),
        impacted:
          impactedKeys.has(entity.entity_key) &&
          !operatedKeys.has(entity.entity_key),
        validationFail: validationFailKeys.has(entity.entity_key),
        dimmed: dimmedByFocus || dimmedByDiff,
        focused: focusing && inFocus,
      },
    };
  });
}

function buildEdges(
  relations: IntentRelation[],
  focusEdges: Set<string>,
  focusing: boolean,
): Edge[] {
  return relations.map((relation) => {
    const styleMeta = RELATION_STYLES[relation.relation_type] ?? {
      stroke: "#8a8174",
    };
    const highlighted = focusing && focusEdges.has(relation.relation_key);
    const dimmed = focusing && !highlighted;
    return {
      id: relation.relation_key,
      source: relation.source_entity_key,
      target: relation.target_entity_key,
      label: highlighted || !focusing ? relation.relation_type : undefined,
      markerEnd: {
        type: MarkerType.ArrowClosed,
        color: dimmed ? "#cfc8bc" : styleMeta.stroke,
      },
      style: {
        stroke: dimmed ? "#cfc8bc" : styleMeta.stroke,
        strokeWidth: highlighted ? 2.5 : 1.5,
        strokeDasharray: styleMeta.strokeDasharray,
        opacity: dimmed ? 0.25 : 1,
      },
      labelStyle: {
        fontSize: 10,
        fill: highlighted ? "#2c2824" : "#5f584e",
        fontWeight: highlighted ? 600 : 400,
      },
      labelBgStyle: {
        fill: "#fffdf8",
        fillOpacity: highlighted ? 0.92 : 0.7,
      },
      labelBgPadding: [4, 2] as [number, number],
      labelShowBg: Boolean(highlighted || !focusing),
      zIndex: highlighted ? 10 : 0,
    };
  });
}

export default function IntentGraph({
  entities,
  relations,
  selectedKey,
  operatedKeys = [],
  impactedKeys = [],
  validationFailKeys = [],
  extentByLane = [],
  impactDiffDefault = false,
  onSelect,
  expanded = false,
  onExpand,
  onCollapse,
}: Props) {
  const [focusedLane, setFocusedLane] = useState<number | null>(null);
  const [impactDiff, setImpactDiff] = useState(impactDiffDefault);

  useEffect(() => {
    setImpactDiff(impactDiffDefault);
  }, [impactDiffDefault]);

  const operatedSet = useMemo(() => new Set(operatedKeys), [operatedKeys]);
  const impactedSet = useMemo(() => new Set(impactedKeys), [impactedKeys]);
  const validationFailSet = useMemo(
    () => new Set(validationFailKeys),
    [validationFailKeys],
  );
  const touchSet = useMemo(() => {
    const keys = new Set<string>();
    for (const key of operatedKeys) keys.add(key);
    for (const key of impactedKeys) keys.add(key);
    for (const key of validationFailKeys) keys.add(key);
    return keys;
  }, [operatedKeys, impactedKeys, validationFailKeys]);

  const positions = useMemo(() => buildPositions(entities), [entities]);

  // Node selection focus wins over lane focus.
  const nodeFocus = useMemo(
    () => neighborhood(selectedKey, relations),
    [selectedKey, relations],
  );
  const laneFocus = useMemo(
    () => laneNeighborhood(focusedLane, entities, relations),
    [focusedLane, entities, relations],
  );

  const usingNodeFocus = selectedKey !== null;
  const usingLaneFocus = !usingNodeFocus && focusedLane !== null;
  const focusing = usingNodeFocus || usingLaneFocus;
  const focusNodes = usingNodeFocus ? nodeFocus.nodes : laneFocus.nodes;
  const focusEdges = usingNodeFocus ? nodeFocus.edges : laneFocus.edges;

  const entityKeys = useMemo(
    () => entities.map((e) => `${e.entity_key}:${e.status}`).join("|"),
    [entities],
  );

  const summary = useMemo(() => extentSummary(extentByLane), [extentByLane]);
  const hasExtent = extentByLane.some((lane) => lane.count > 0);
  const hasTouch = touchSet.size > 0;

  const [nodes, setNodes, onNodesChange] = useNodesState(
    buildNodes(
      entities,
      positions,
      selectedKey,
      operatedSet,
      impactedSet,
      validationFailSet,
      touchSet,
      focusNodes,
      focusing,
      impactDiff && hasTouch,
    ),
  );
  const [edges, setEdges, onEdgesChange] = useEdgesState(
    buildEdges(relations, focusEdges, focusing),
  );

  useEffect(() => {
    setNodes((current) => {
      const preserved = new Map(current.map((n) => [n.id, n.position] as const));
      const entityIds = new Set(entities.map((e) => e.entity_key));
      const sameSet =
        current.length === entities.length &&
        current.every((n) => entityIds.has(n.id));
      return buildNodes(
        entities,
        positions,
        selectedKey,
        operatedSet,
        impactedSet,
        validationFailSet,
        touchSet,
        focusNodes,
        focusing,
        impactDiff && hasTouch,
        sameSet ? preserved : undefined,
      );
    });
  }, [
    entityKeys,
    selectedKey,
    operatedSet,
    impactedSet,
    validationFailSet,
    touchSet,
    focusNodes,
    focusing,
    impactDiff,
    hasTouch,
    entities,
    positions,
    setNodes,
  ]);

  useEffect(() => {
    setEdges(buildEdges(relations, focusEdges, focusing));
  }, [relations, focusEdges, focusing, setEdges]);

  function handleLaneClick(column: number) {
    onSelect(null);
    setFocusedLane((current) => (current === column ? null : column));
  }

  function handlePaneClick() {
    onSelect(null);
    setFocusedLane(null);
  }

  function handleNodeClick(nodeId: string) {
    setFocusedLane(null);
    onSelect(nodeId);
  }

  return (
    <div className={`graph-pane ${expanded ? "expanded" : ""}`}>
      <div className="graph-toolbar">
        {expanded ? (
          <button
            type="button"
            className="graph-inspect-btn"
            onClick={onCollapse}
            title="Close inspect (Esc)"
          >
            Close inspect
          </button>
        ) : (
          <button
            type="button"
            className="graph-inspect-btn"
            onClick={onExpand}
            title="Inspect System Intent (F)"
          >
            Inspect System Intent
          </button>
        )}
        {hasTouch ? (
          <button
            type="button"
            className={`legend-open-btn ${impactDiff ? "active-toggle" : ""}`}
            onClick={() => setImpactDiff((value) => !value)}
            title="Dim untouched nodes; show operated / impact / validation marks"
          >
            Impact diff {impactDiff ? "on" : "off"}
          </button>
        ) : null}
        {expanded ? (
          <span className="graph-inspect-hint">
            Lane headers and Change extent still work here · Esc to close
          </span>
        ) : null}
      </div>
      {hasExtent ? (
        <div className="change-extent-bar">
          <span className="change-extent-label">Change extent</span>
          <div className="change-extent-chips">
            {extentByLane.map((lane) => (
              <button
                key={lane.column}
                type="button"
                className={`extent-chip ${lane.count > 0 ? "touched" : ""} ${
                  focusedLane === lane.column ? "active" : ""
                }`}
                onClick={() => handleLaneClick(lane.column)}
              >
                {lane.label} {lane.count}
              </button>
            ))}
          </div>
          {summary ? <p className="change-extent-summary">{summary}</p> : null}
          {impactDiff && hasTouch ? (
            <p className="change-extent-legend meta">
              Impact diff — solid teal = operated · dashed orange = derived impact ·
              red = validation fail. Toggle off to see full baseline.
            </p>
          ) : null}
        </div>
      ) : null}
      <div className="lane-headers-row" aria-label="System Intent layers">
        <div className="lane-headers">
          {LANE_HEADERS.map((lane) => {
            const extent = extentByLane.find((e) => e.column === lane.column);
            const touched = (extent?.count ?? 0) > 0;
            return (
              <button
                key={lane.column}
                type="button"
                title={lane.subtitle}
                className={`lane-header ${
                  focusedLane === lane.column ? "active" : ""
                } ${touched ? "touched" : ""}`}
                onClick={() => handleLaneClick(lane.column)}
              >
                <strong>{lane.label}</strong>
                <span>{lane.shortSubtitle}</span>
              </button>
            );
          })}
        </div>
      </div>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        fitView
        onNodeClick={(_, node) => handleNodeClick(node.id)}
        onPaneClick={handlePaneClick}
        nodesConnectable={false}
        proOptions={{ hideAttribution: true }}
      >
        <FitViewOnExpand expanded={expanded} />
        <Background gap={18} color="#d7d0c4" />
        <Controls showInteractive={false} />
        {usingNodeFocus ? (
          <Panel position="top-right" className="focus-hint-panel">
            <span className="focus-hint">Focus: neighbors of {selectedKey}</span>
          </Panel>
        ) : null}
        {usingLaneFocus ? (
          <Panel position="top-right" className="focus-hint-panel">
            <span className="focus-hint">
              Focus: {LANE_HEADERS.find((l) => l.column === focusedLane)?.label} layer
            </span>
          </Panel>
        ) : null}
      </ReactFlow>
    </div>
  );
}
