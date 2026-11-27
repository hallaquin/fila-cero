export const DOCUMENT_OPTIONS = [
  { value: "CEDULA:V", label: "Cédula V", placeholder: "12345678" },
  { value: "CEDULA:E", label: "Cédula E", placeholder: "81234567" },
  { value: "RIF:V", label: "RIF V", placeholder: "12345678-9" },
  { value: "RIF:E", label: "RIF E", placeholder: "81234567-9" },
  { value: "RIF:J", label: "RIF J", placeholder: "31234567-8" },
  { value: "RIF:G", label: "RIF G", placeholder: "20000123-4" },
];

export const EMPTY_DOCUMENT = { kind: "CEDULA:V", number: "" };

/** Converts the form value into the API fields. */
export function toApiDocument({ kind, number }) {
  const [document_type, document_prefix] = kind.split(":");
  return { document_type, document_prefix, document_number: number };
}

/** One dropdown (Cédula V/E, RIF V/E/J/G) plus the number field. */
export default function DocumentInput({ value, onChange }) {
  const option = DOCUMENT_OPTIONS.find((o) => o.value === value.kind);

  return (
    <label>
      Documento de identidad
      <span className="document-input">
        <select
          aria-label="Tipo de documento"
          value={value.kind}
          onChange={(e) => onChange({ ...value, kind: e.target.value })}
        >
          {DOCUMENT_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>{o.label}</option>
          ))}
        </select>
        <input
          aria-label="Número de documento"
          inputMode="numeric"
          required
          minLength={5}
          maxLength={14}
          placeholder={option.placeholder}
          value={value.number}
          onChange={(e) => onChange({ ...value, number: e.target.value.replace(/[^0-9.-]/g, "") })}
        />
      </span>
    </label>
  );
}
