import { STATUS } from "../utils.js";

export default function StatusBadge({ status }) {
  const s = STATUS[status] ?? { label: status, tone: "neutral" };
  return <span className={`badge badge-${s.tone}`}>{s.label}</span>;
}
