import React from 'react';

interface MarkdownRendererProps {
  content: string;
}

const INLINE_REGEX =
  /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`|\[[^\]]+\]\(https?:\/\/[^\s)]+\))/g;

function renderInline(text: string): React.ReactNode[] {
  const parts = text.split(INLINE_REGEX);

  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return (
        <strong key={idx} className="font-semibold text-slate-900">
          {renderInline(part.slice(2, -2))}
        </strong>
      );
    }
    if (part.startsWith('*') && part.endsWith('*') && part.length > 2) {
      return (
        <em key={idx} className="italic text-slate-600">
          {renderInline(part.slice(1, -1))}
        </em>
      );
    }
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return (
        <code
          key={idx}
          className="rounded bg-slate-200/70 px-1 py-0.5 font-mono text-[11px] text-slate-800"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    const linkMatch = part.match(/^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/);
    if (linkMatch) {
      return (
        <a
          key={idx}
          href={linkMatch[2]}
          target="_blank"
          rel="noreferrer"
          className="font-medium text-[#0F6B5D] underline underline-offset-2 hover:text-[#0C574B]"
        >
          {linkMatch[1]}
        </a>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

function isTableSeparator(line: string): boolean {
  const cleaned = line.trim().replace(/^\|/, '').replace(/\|$/, '');
  if (!cleaned.includes('|')) return false;
  const cells = cleaned.split('|');
  return cells.every((cell) => /^\s*:?-{2,}:?\s*$/.test(cell));
}

function splitTableRow(line: string): string[] {
  return line
    .trim()
    .replace(/^\|/, '')
    .replace(/\|$/, '')
    .split('|')
    .map((cell) => cell.trim());
}

function alignClass(cell: string): string {
  const trimmed = cell.trim();
  if (trimmed.endsWith(':') && trimmed.startsWith(':')) return 'text-center';
  if (trimmed.endsWith(':')) return 'text-right';
  return 'text-left';
}

export const MarkdownRenderer: React.FC<MarkdownRendererProps> = ({ content }) => {
  const lines = content.split('\n');
  const elements: React.ReactNode[] = [];
  let listItems: React.ReactNode[] = [];
  let listOrdered = false;

  const flushList = (keyPrefix: number) => {
    if (listItems.length === 0) return;
    const ListTag = listOrdered ? 'ol' : 'ul';
    elements.push(
      <ListTag
        key={`list-${keyPrefix}`}
        className={`my-1.5 space-y-1 pl-4 text-xs leading-relaxed text-slate-700 ${
          listOrdered ? 'list-decimal' : 'list-disc'
        }`}
      >
        {listItems}
      </ListTag>
    );
    listItems = [];
  };

  for (let idx = 0; idx < lines.length; idx += 1) {
    const line = lines[idx].trim();

    if (!line) {
      flushList(idx);
      continue;
    }

    // Table: header row followed by a separator row like |---|---|
    if (line.includes('|') && idx + 1 < lines.length && isTableSeparator(lines[idx + 1])) {
      flushList(idx);
      const headers = splitTableRow(line);
      const sepCells = splitTableRow(lines[idx + 1]);
      const aligns = headers.map((_, i) => alignClass(sepCells[i] ?? ''));

      const rows: string[][] = [];
      let next = idx + 2;
      while (next < lines.length) {
        const rowLine = lines[next].trim();
        if (!rowLine || !rowLine.includes('|')) break;
        rows.push(splitTableRow(rowLine));
        next += 1;
      }
      idx = next - 1;

      elements.push(
        <div
          key={`table-${idx}`}
          className="thin-scrollbar my-2 max-w-full overflow-x-auto rounded-xl border border-slate-200"
        >
          <table className="w-full border-collapse text-left text-[11px]">
            <thead className="bg-slate-100">
              <tr>
                {headers.map((header, i) => (
                  <th
                    key={i}
                    className={`whitespace-nowrap border-b border-slate-200 px-2.5 py-1.5 font-semibold text-slate-700 ${aligns[i]}`}
                  >
                    {renderInline(header)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, rowIdx) => (
                <tr key={rowIdx} className={rowIdx % 2 === 1 ? 'bg-slate-50/70' : 'bg-white'}>
                  {headers.map((_, cellIdx) => (
                    <td
                      key={cellIdx}
                      className={`border-b border-slate-100 px-2.5 py-1.5 align-top text-slate-700 ${
                        aligns[cellIdx] ?? 'text-left'
                      }`}
                    >
                      {renderInline(row[cellIdx] ?? '')}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      continue;
    }

    if (/^#{1,6}\s+/.test(line)) {
      flushList(idx);
      const level = line.match(/^#+/)?.[0].length ?? 1;
      const headingText = line.replace(/^#{1,6}\s+/, '');
      const headingClass =
        level <= 1
          ? 'mb-1.5 mt-2 text-sm font-bold text-slate-900 first:mt-0'
          : level === 2
            ? 'mb-1.5 mt-2 text-[13px] font-bold text-slate-900 first:mt-0'
            : 'mb-1 mt-2 text-xs font-bold text-slate-900 first:mt-0';
      elements.push(
        <h4 key={idx} className={headingClass}>
          {renderInline(headingText)}
        </h4>
      );
      continue;
    }

    if (/^(-{3,}|\*{3,}|_{3,})$/.test(line)) {
      flushList(idx);
      elements.push(<hr key={idx} className="my-2 border-slate-200" />);
      continue;
    }

    if (line.startsWith('> ')) {
      flushList(idx);
      elements.push(
        <blockquote
          key={idx}
          className="my-1 border-l-2 border-[#0F6B5D]/50 pl-2.5 text-xs italic leading-relaxed text-slate-600"
        >
          {renderInline(line.slice(2))}
        </blockquote>
      );
      continue;
    }

    const orderedMatch = line.match(/^(\d+)[.)]\s+(.*)$/);
    const bulletMatch = line.match(/^[-*+]\s+(.*)$/);

    if (orderedMatch || bulletMatch) {
      const ordered = Boolean(orderedMatch);
      if (listItems.length > 0 && ordered !== listOrdered) {
        flushList(idx);
      }
      listOrdered = ordered;
      const itemText = ordered ? orderedMatch![2] : bulletMatch![1];
      listItems.push(
        <li key={idx} className="text-xs leading-relaxed text-slate-700">
          {renderInline(itemText)}
        </li>
      );
      continue;
    }

    flushList(idx);
    elements.push(
      <p key={idx} className="text-xs leading-relaxed text-slate-700">
        {renderInline(line)}
      </p>
    );
  }

  flushList(lines.length);

  return <div className="min-w-0 space-y-1 [&>*:first-child]:mt-0">{elements}</div>;
};
