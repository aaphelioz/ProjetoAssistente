// Renderizador de Markdown seguro (sem HTML do usuário, sem dependências externas).
import { escapeHtml } from './ui.js';

const CODE_OPEN = '\u2063CODE';
const CODE_CLOSE = '\u2064';

function inline(text) {
  let out = text;
  out = out.replace(/`([^`\n]+)`/g, (_, code) => `<code class="inline">${code}</code>`);
  out = out.replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>');
  out = out.replace(/(^|[^*])\*([^*\n]+)\*/g, '$1<em>$2</em>');
  out = out.replace(/\[([^\]\n]+)\]\(([^)\n]+)\)/g, (match, label, rawUrl) => {
    const url = rawUrl.replace(/&amp;/g, '&').trim();
    if (!/^(https?:\/\/|mailto:|\/)/i.test(url)) return label;
    return `<a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${label}</a>`;
  });
  return out;
}

function codeBlockHtml(lang, code) {
  const safe = escapeHtml(code);
  return `<div class="code-block">
    <div class="code-header"><span>${escapeHtml(lang || 'código')}</span><button class="copy-code" type="button">copiar</button></div>
    <pre><code>${safe}</code></pre>
  </div>`;
}

export function renderMarkdown(source) {
  const escaped = escapeHtml(source ?? '');
  const blocks = [];
  let text = escaped.replace(/```([\w+#.-]*)\n?([\s\S]*?)```/g, (_, lang, code) => {
    const index = blocks.push({ lang: lang.trim(), code: code.replace(/\n$/, '') }) - 1;
    return `${CODE_OPEN}${index}${CODE_CLOSE}`;
  });

  const lines = text.split('\n');
  const output = [];
  let listType = null;
  let paragraph = [];
  let quote = [];

  const flushParagraph = () => {
    if (paragraph.length) {
      output.push(`<p>${inline(paragraph.join('<br>'))}</p>`);
      paragraph = [];
    }
  };
  const flushList = () => {
    if (listType) { output.push(`</${listType}>`); listType = null; }
  };
  const flushQuote = () => {
    if (quote.length) { output.push(`<blockquote>${inline(quote.join('<br>'))}</blockquote>`); quote = []; }
  };

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].replace(/\s+$/, '');
    if (!line.trim()) {
      flushParagraph(); flushList(); flushQuote();
      continue;
    }
    const heading = line.match(/^(#{1,4})\s+(.+)$/);
    if (heading) {
      flushParagraph(); flushList(); flushQuote();
      const level = heading[1].length;
      output.push(`<h${level}>${inline(heading[2])}</h${level}>`);
      continue;
    }
    if (/^(|---|---|\*{3,}|-{3,})$/.test(line.replace(/\s/g, ''))) {
      flushParagraph(); flushList(); flushQuote();
      output.push('<hr>');
      continue;
    }
    const blockquote = line.match(/^&gt;\s?(.*)$/);
    if (blockquote) { flushParagraph(); flushList(); quote.push(blockquote[1]); continue; }
    flushQuote();

    // Tabelas: cabeçalho + linha separadora + linhas de dados.
    if (line.includes('|') && i + 1 < lines.length && /^\s*\|?[\s:-]+\|[\s|:-]*$/.test(lines[i + 1])) {
      flushParagraph(); flushList();
      const cells = (row) => row.replace(/^\||\|$/g, '').split('|').map((cell) => cell.trim());
      const head = cells(line);
      i += 2;
      const rows = [];
      while (i < lines.length && lines[i].includes('|') && lines[i].trim()) {
        rows.push(cells(lines[i]));
        i++;
      }
      i--;
      output.push(
        `<table><thead><tr>${head.map((c) => `<th>${inline(c)}</th>`).join('')}</tr></thead><tbody>` +
        rows.map((row) => `<tr>${row.map((c) => `<td>${inline(c)}</td>`).join('')}</tr>`).join('') +
        '</tbody></table>'
      );
      continue;
    }

    const bullet = line.match(/^\s*[-*+]\s+(.+)$/);
    const numbered = line.match(/^\s*\d+\.\s+(.+)$/);
    if (bullet || numbered) {
      flushParagraph();
      const type = bullet ? 'ul' : 'ol';
      if (listType !== type) { flushList(); output.push(`<${type}>`); listType = type; }
      output.push(`<li>${inline((bullet || numbered)[1])}</li>`);
      continue;
    }
    flushList();
    paragraph.push(line.trim());
  }
  flushParagraph(); flushList(); flushQuote();

  let html = output.join('\n');
  html = html.replace(new RegExp(`${CODE_OPEN}(\\d+)${CODE_CLOSE}`, 'g'), (_, index) => {
    const block = blocks[Number(index)];
    return block ? codeBlockHtml(block.lang, block.code) : '';
  });
  return html;
}
