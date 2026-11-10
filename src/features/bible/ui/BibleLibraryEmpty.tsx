import { EmptyState } from '@/shared/ui/EmptyState';

/** Estado inicial do esqueleto; será substituído pelo leitor na etapa da biblioteca. */
export function BibleLibraryEmpty() {
  return (
    <EmptyState
      title="Nenhuma edição disponível"
      description="As edições da sua biblioteca aparecerão aqui para leitura offline."
    />
  );
}
