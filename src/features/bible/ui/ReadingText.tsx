import { useEffect, useRef } from 'react';
import type { ReactNode } from 'react';
import type { ChapterContent, Verse } from '../domain/edition';

export function ReadingText({ content, target, fontSize, language }: {
  content: ChapterContent;
  target: string | null;
  fontSize: number;
  language: string;
}) {
  const focusedVerse = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    focusedVerse.current?.focus();
  }, [content, target]);

  const paragraphs: ReactNode[] = [];
  const byPosition = new Map<number, ChapterContent['blocks'][number][]>();
  for (const block of content.blocks) {
    const group = byPosition.get(block.beforeVerse);
    if (group) group.push(block);
    else byPosition.set(block.beforeVerse, [block]);
  }
  let words: ReactNode[] = [];
  let paragraphId = '';
  function flush() {
    if (!words.length) return;
    paragraphs.push(<p className="verse-paragraph" key={paragraphId}>{words}</p>);
    words = [];
  }
  function insertBlocks(ordinal: number) {
    const blocks = byPosition.get(ordinal);
    if (!blocks) return;
    flush();
    for (const block of blocks) {
      paragraphs.push(<p key={'block-' + block.id} className="editorial">{block.text}</p>);
    }
    byPosition.delete(ordinal);
  }
  function appendVerse(verse: Verse) {
    insertBlocks(verse.ordinal);
    if (verse.paragraphStart) flush();
    if (!words.length) paragraphId = verse.sourceLocator;
    const selected = verse.sourceLabel === target;
    words.push(
      <span key={verse.sourceLocator} className={selected ? 'verse-target' : undefined}
        ref={selected ? focusedVerse : undefined} tabIndex={selected ? -1 : undefined}>
        <sup className="verse-number">{verse.sourceLabel}</sup>
        {verse.text ?? <span className="verse-note-marker">Consultar nota.</span>}{' '}
      </span>,
    );
  }
  content.verses.forEach(appendVerse);
  flush();
  for (const ordinal of byPosition.keys()) insertBlocks(ordinal);

  return (
    <>
      <div className={'reading-text reading-size-' + fontSize} lang={language}>{paragraphs}</div>
      {content.notes.length > 0 && (
        <details className="reader-details">
          <summary>Notas da edição</summary>
          <ul lang={language}>
            {content.notes.map((note) => {
              const label = content.verses.find((verse) => verse.ordinal === note.verseOrdinal)?.sourceLabel;
              return <li key={note.id}>{label && <strong>v. {label} · </strong>}{note.text}</li>;
            })}
          </ul>
        </details>
      )}
    </>
  );
}
