import { BibleLibraryEmpty } from '@/features/bible/ui/BibleLibraryEmpty';

export function App() {
  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">Ir para o conteúdo</a>
      <header className="app-header">
        <p className="app-name">The Bible System</p>
      </header>
      <main id="main-content" className="app-main" tabIndex={-1}>
        <h1>Sua Bíblia</h1>
        <BibleLibraryEmpty />
      </main>
    </div>
  );
}
