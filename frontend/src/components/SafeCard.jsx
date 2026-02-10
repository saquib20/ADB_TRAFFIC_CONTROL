import ErrorBoundary from "./ErrorBoundary";

export default function SafeCard({ title, children }) {
  return (
    <div style={{ margin: 16, padding: 16, border: "1px solid #2b2b2b", borderRadius: 14 }}>
      <h2 style={{ marginTop: 0, color: "white" }}>{title}</h2>
      <ErrorBoundary>{children}</ErrorBoundary>
    </div>
  );
}
