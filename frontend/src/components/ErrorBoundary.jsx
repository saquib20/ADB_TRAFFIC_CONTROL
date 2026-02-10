import React from "react";

export default class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, info) {
    console.error("Component crashed:", error, info);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div style={{ padding: 12, border: "1px solid #ff4d4f", borderRadius: 10 }}>
          <div style={{ fontWeight: 700, marginBottom: 8 }}>Component crashed ❌</div>
          <pre style={{ whiteSpace: "pre-wrap", margin: 0 }}>
            {String(this.state.error?.message || this.state.error)}
          </pre>
        </div>
      );
    }
    return this.props.children;
  }
}
