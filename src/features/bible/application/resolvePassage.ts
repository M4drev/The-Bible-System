import type { BibleRepository } from './ports/BibleRepository';
import type { BibleEdition } from '../domain/edition';
import type { PassageReference, PassageResolution } from '../domain/passage';

export interface VerifiedMapping {
  readonly source: readonly PassageReference[];
  readonly target: readonly PassageReference[];
  readonly evidence: string;
}

function referenceKey(reference: PassageReference): string {
  const { versificationId, bookId, scope } = reference;
  const key: (string | number)[] = [versificationId, bookId, scope];
  switch (scope) {
    case 'chapter': key.push(reference.chapter); break;
    case 'verse': key.push(reference.position.chapter, reference.position.verseLabel); break;
    case 'verse_range': key.push(
      reference.start.chapter, reference.start.verseLabel, reference.end.chapter, reference.end.verseLabel,
    ); break;
  }
  return JSON.stringify(key);
}

export async function resolvePassage(
  reference: PassageReference,
  edition: Pick<BibleEdition, 'id' | 'snapshot' | 'versificationId'>,
  canon: string,
  repository: Pick<BibleRepository, 'referenceExists' | 'listChapters' | 'listCatalog'>,
  mappings: readonly VerifiedMapping[] = [],
): Promise<PassageResolution> {
  const sameSystem = reference.versificationId === edition.versificationId;
  let references: readonly PassageReference[] = [reference];
  let evidence: readonly string[] = [];
  if (!sameSystem) {
    const key = referenceKey(reference);
    const groups = new Map<string, { references: readonly PassageReference[]; evidence: Set<string> }>();
    for (const mapping of mappings) {
      if (!mapping.evidence.trim()) continue;
      for (const [from, to] of [[mapping.source, mapping.target], [mapping.target, mapping.source]] as const) {
        if (from.some((source) => referenceKey(source) === key) &&
          to.length && to.every((target) => target.versificationId === edition.versificationId)) {
          const distinct = new Map(to.map((target) => [referenceKey(target), target]));
          const groupKey = JSON.stringify([...distinct.keys()].sort());
          const group = groups.get(groupKey) ?? { references: [...distinct.values()], evidence: new Set<string>() };
          group.evidence.add(mapping.evidence);
          groups.set(groupKey, group);
        }
      }
    }
    const group = groups.values().next().value;
    if (!group) return { status: 'unresolved', reason: 'unknown_mapping' };
    if (groups.size > 1) return { status: 'unresolved', reason: 'ambiguous_mapping' };
    references = group.references;
    evidence = [...group.evidence];
  }

  const { books } = await repository.listCatalog(edition.snapshot, canon);
  for (const target of references) {
    const book = books.find((item) => item.sourceCode === target.bookId && item.title !== null);
    if (!book) return { status: 'unresolved', reason: 'missing_content' };
    const context = { snapshot: edition.snapshot, canon, bookId: book.id };
    let exists: boolean;
    switch (target.scope) {
      case 'book':
        exists = (await repository.listChapters(context)).length > 0;
        break;
      case 'chapter':
        exists = await repository.referenceExists({ ...context, chapter: target.chapter }, []);
        break;
      case 'verse':
        exists = await repository.referenceExists({ ...context, chapter: target.position.chapter }, [target.position.verseLabel]);
        break;
      case 'verse_range':
        exists = await repository.referenceExists({ ...context, chapter: target.start.chapter }, [target.start.verseLabel]) &&
          await repository.referenceExists({ ...context, chapter: target.end.chapter }, [target.end.verseLabel]);
        break;
    }
    if (!exists) return { status: 'unresolved', reason: 'missing_content' };
  }
  const resolved = { status: 'resolved', editionId: edition.id, references } as const;
  return sameSystem ? { ...resolved, mapping: 'same_versification' } :
    { ...resolved, mapping: 'verified_mapping', evidence };
}
