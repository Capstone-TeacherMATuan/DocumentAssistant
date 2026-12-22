import React, { Suspense, useState } from 'react';

const LibraryWidget = React.lazy(() => import('remoteLibrary/LibraryWidget'));
const ReaderWidget = React.lazy(() => import('remoteReader/ReaderWidget'));

class ModuleBoundary extends React.Component<{ name: string; children: React.ReactNode }, { hasError: boolean }> {
  state = { hasError: false };
  static getDerivedStateFromError() { return { hasError: true }; }
  render() {
    if (this.state.hasError) {
      return <div style={{ padding: 12, border: '1px solid #dc2626', color: '#dc2626', borderRadius: 8 }}>
        Module <b>{this.props.name}</b> hiện không khả dụng (Fault Isolated).
      </div>;
    }
    return this.props.children;
  }
}

export default function App() {
  const [lang, setLang] = useState<'vi' | 'en'>('vi');
  return (
    <main style={{ maxWidth: 1200, margin: '0 auto', padding: 16, fontFamily: 'system-ui' }}>
      <header style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8, marginBottom: 16 }}>
        <h2>{lang === 'vi' ? 'DocumentAssistant — Shell MFE' : 'DocumentAssistant — MFE Shell'}</h2>
        <button onClick={() => setLang(lang === 'vi' ? 'en' : 'vi')}>
          {lang === 'vi' ? 'Switch to English' : 'Chuyển sang Tiếng Việt'}
        </button>
      </header>
      <section style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: 16 }}>
        <ModuleBoundary name="remote-library">
          <Suspense fallback={<p>Loading Library...</p>}><LibraryWidget lang={lang} /></Suspense>
        </ModuleBoundary>
        <ModuleBoundary name="remote-reader">
          <Suspense fallback={<p>Loading Reader...</p>}><ReaderWidget lang={lang} /></Suspense>
        </ModuleBoundary>
      </section>
    </main>
  );
}