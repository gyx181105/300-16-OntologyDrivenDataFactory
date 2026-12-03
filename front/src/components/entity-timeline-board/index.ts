/**
 * Shared entity timeline board suite:
 * 01 Event · 02 State · 03 Observation · 04 Transition
 *
 * Usage:
 *   import { EntityTimelineBoard, courseEventsToBoardRecords } from "@/components/entity-timeline-board"
 */
export {
  EntityTimelineBoard,
  type EntityTimelineBoardProps,
  type TimelineBoardRecord,
  type BoardObservationInput,
} from "./EntityTimelineBoard"

export {
  courseEventsToBoardRecords,
  boardOriginFromEvents,
  type CourseBoardEvent,
} from "./adapters"
