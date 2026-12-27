import React from 'react';

interface Props {
  children: React.ReactNode;
}

interface State {
  error: Error | null;
}

/**
 * Keeps one section's failure inside that section. Without it, a section chunk that
 * fails to load (the server was rebuilt while the tab was open, or the network
 * dropped) or a render error unmounted the whole app and left a blank page.
 * Give it a `key` per section so switching sections clears the error.
 */
export class SectionErrorBoundary extends React.Component<Props, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error) {
    console.error('Section failed:', error);
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div role="alert" className="bg-white border border-red-200 rounded-lg p-5 space-y-3">
        <div className="text-sm font-semibold text-red-700">This section could not be shown.</div>
        <p className="text-sm text-slate-700">
          {this.state.error.message}. If the workbench was rebuilt or restarted, reload the page; the
          other sections still work.
        </p>
        <button
          type="button"
          onClick={() => window.location.reload()}
          className="px-3.5 py-1.5 text-xs font-medium text-white bg-slate-900 hover:bg-slate-800 rounded-md cursor-pointer"
        >
          Reload page
        </button>
      </div>
    );
  }
}
