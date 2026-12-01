# Ontology Visualization Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add entity-board + simplified relation-graph views above the existing field-mapping table, with click-to-filter linkage and dual rule display.

**Architecture:** Derive a pure `OntologyViewModel` from the draft JSON on the client; render `OntologyEntityBoard` (default) and `OntologyRelationGraph` (`@xyflow/react`); lift selection state in `TableOntologyPanel` to filter the mapping table.

**Tech Stack:** React 19, Vitest, `@xyflow/react` (already in `front/package.json`)

---

### Task 1: View-model builder + tests

**Files:**
- Create: `front/src/features/semantics/ontologyViewModel.ts`
- Create: `front/src/features/semantics/ontologyViewModel.test.ts`

**Step 1:** Write tests for attribute folding, cross edges, field membership, orphan entities.

**Step 2:** Implement `buildOntologyViewModel` with attribute-predicate heuristics.

**Step 3:** `pnpm test ontologyViewModel` — expect PASS.

---

### Task 2: Entity board + relation graph components

**Files:**
- Create: `front/src/features/semantics/OntologyEntityBoard.tsx`
- Create: `front/src/features/semantics/OntologyRelationGraph.tsx`

Board: cards with entity label, attribute chips, rule badge, field count.  
Graph: entity nodes + cross-entity edges only; reuse LineagePage ReactFlow patterns.

---

### Task 3: Wire into TableOntologyPanel

**Files:**
- Modify: `front/src/features/semantics/TableOntologyPanel.tsx`

Add view toggle, selection → filter mappings, collapse progress when succeeded, rules on cards + bottom list, clear filter control.

---

### Task 4: Typecheck / smoke

**Step:** `pnpm typecheck` in `front/`; manual smoke on restored draft page.
