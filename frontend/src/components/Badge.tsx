// Owner: M2 (Data & Console)
import { Chip, urgencyTone } from "./ui";

export function UrgencyBadge({ urgency }: { urgency: string }) {
  return <Chip tone={urgencyTone(urgency)}>{urgency}</Chip>;
}
