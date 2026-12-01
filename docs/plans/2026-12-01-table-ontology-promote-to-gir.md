# Table Ontology → GIR Promote Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Promote confirmed table-ontology mappings into MappingFeedback + default ConceptPolicy so GirV2 can compile.

**Architecture:** Service merges draft concepts into the local OntologySnapshot, writes Feedback rows, returns policy seed; UI CTA saves draft then navigates to `/gir-v2` with seed state.

**Tech Stack:** FastAPI, SQLAlchemy MappingFeedback, OntologySnapshot JSON, React Router location state

---

### Task 1: Backend promote service + save_ontology
### Task 2: API endpoint + unit test
### Task 3: Frontend CTA + GirV2 seed
### Task 4: Typecheck / smoke
