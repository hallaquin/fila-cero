export default function ConnectionDot({ connected }) {
  return (
    <span className={`conn ${connected ? "conn-on" : "conn-off"}`}>
      {connected ? "En vivo" : "Reconectando…"}
    </span>
  );
}
