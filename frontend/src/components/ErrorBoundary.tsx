import { Component } from "react";
import type { ErrorInfo, ReactNode } from "react";

interface State {
  hasError: boolean;
}

/** A render crash anywhere below shows a recovery screen instead of a blank page. */
export default class ErrorBoundary extends Component<
  { children: ReactNode },
  State
> {
  state: State = { hasError: false };

  static getDerivedStateFromError(): State {
    return { hasError: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("Unhandled render error", error, info.componentStack);
  }

  render() {
    if (!this.state.hasError) return this.props.children;
    return (
      <div className="h-screen flex flex-col items-center justify-center gap-4 text-gray-700">
        <h1 className="text-xl font-bold">Something went wrong</h1>
        <p className="text-sm text-gray-500">
          The page hit an unexpected error.
        </p>
        <button
          type="button"
          onClick={() => window.location.reload()}
          className="px-4 py-2 bg-[#1B5448] text-white rounded-lg hover:opacity-90"
        >
          Reload
        </button>
      </div>
    );
  }
}
